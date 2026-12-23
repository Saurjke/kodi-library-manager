import json
import logging
import os
import re
from pathlib import Path
from tempfile import NamedTemporaryFile

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import settings

logger = logging.getLogger("uvicorn.error")
connection_file = Path(settings.sqlite_database).with_name("kodi-connection.json")


class KodiCredentials(BaseModel):
    model_config = ConfigDict(hide_input_in_errors=True)
    host: str = Field(min_length=1, max_length=253, pattern=r"^[a-zA-Z0-9._:\-]+$")
    port: int = Field(default=3306, ge=1, le=65535)
    database: str = Field(max_length=64)
    username: str = Field(min_length=1, max_length=128)
    # Null keeps the current password for the same server and user. An empty
    # string explicitly selects a passwordless MariaDB account.
    password: SecretStr | None = Field(default=None, max_length=1024)

    @field_validator("host", "database", "username", mode="before")
    @classmethod
    def trim_fields(cls, value):
        # Whitespace is significant in passwords, including the saved one.
        return value.strip() if isinstance(value, str) else value

    def public_fields(self):
        return self.model_dump(exclude={"password"})


class KodiUnavailable(RuntimeError):
    pass


class DatabaseChoiceRequired(KodiUnavailable):
    def __init__(self, names):
        super().__init__("kodi_choose_database")
        self.names = names


def _settings_credentials():
    if connection_file.exists():
        try:
            saved = KodiCredentials.model_validate_json(connection_file.read_text(encoding="utf-8"))
            return saved if saved.database else None
        except (OSError, ValueError):
            logger.warning("Could not read saved Kodi connection settings")
            return None

    if not settings.kodi_db_host or settings.kodi_db_host == "kodi-db.example.local" or not settings.kodi_db_user or not settings.kodi_db_name.strip() or settings.kodi_db_password == "CHANGE_ME":
        return None
    try:
        return KodiCredentials(
            host=settings.kodi_db_host, port=settings.kodi_db_port, database=settings.kodi_db_name,
            username=settings.kodi_db_user, password=SecretStr(settings.kodi_db_password),
        )
    except ValueError:
        logger.warning("Kodi connection settings from the environment are invalid")
        return None


def _engine(credentials: KodiCredentials, *, read_timeout: int = 60):
    return create_engine(
        URL.create(
            "mysql+pymysql",
            username=credentials.username,
            password=credentials.password.get_secret_value() if credentials.password is not None else "",
            host=credentials.host,
            port=credentials.port,
            database=credentials.database or None,
            query={"charset": "utf8mb4"},
        ),
        pool_pre_ping=True,
        pool_recycle=1800,
        connect_args={"connect_timeout": 5, "read_timeout": read_timeout},
    )


def connection_error(error):
    args = getattr(getattr(error, "orig", None), "args", ())
    code = args[0] if args and isinstance(args[0], int) else None
    return {
        1044: "kodi_access_denied", 1045: "kodi_access_denied", 1142: "kodi_access_denied",
        1130: "kodi_host_denied",
        1049: "kodi_schema_invalid", 1054: "kodi_schema_invalid", 1146: "kodi_schema_invalid",
    }.get(code, "kodi_unavailable")


def available_databases(credentials: KodiCredentials) -> list[str]:
    # Do not silently switch a NAS to the newest schema. Old libraries often
    # coexist with the one that is actively used by the Kodi clients.
    # Discovery must never select or persist a database, even if a stale
    # name was sent by the client. Only use the credentials in this request.
    if credentials.password is None:
        raise KodiUnavailable("kodi_password_required")
    probe = _engine(credentials.model_copy(update={"database": ""}), read_timeout=5)
    try:
        with probe.connect() as connection:
            return sorted(name for name in connection.execute(text("SHOW DATABASES")).scalars()
                           if re.fullmatch(r"MyVideos[0-9]{1,6}", name, re.I))
    except SQLAlchemyError as error:
        raise KodiUnavailable(connection_error(error)) from None
    finally:
        probe.dispose()


def discover_database(credentials):
    names = available_databases(credentials)
    if not names:
        raise KodiUnavailable("kodi_database_not_found")
    if len(names) != 1:
        raise DatabaseChoiceRequired(names)
    return credentials.model_copy(update={"database": names[0]})


class KodiConnection:
    def __init__(self, credentials: KodiCredentials | None):
        self._current = (credentials, _engine(credentials) if credentials else None)
        self._source = "settings" if connection_file.exists() else "environment"

    def connect(self):
        _, engine = self._current
        if engine is None:
            raise KodiUnavailable("kodi_not_configured")
        return engine.connect()

    def describe(self):
        credentials, _ = self._current
        if credentials is None:
            return {"configured": False}
        return {
            "configured": True,
            "source": self._source,
            "has_password": bool(credentials.password and credentials.password.get_secret_value()),
            **credentials.public_fields(),
        }

    def save(self, credentials: KodiCredentials):
        current, previous_engine = self._current
        if credentials.password is None:
            endpoint = ("host", "port", "username")
            if current is None or any(getattr(current, key) != getattr(credentials, key) for key in endpoint):
                raise KodiUnavailable("kodi_password_required")
            credentials = credentials.model_copy(update={"password": current.password})

        # Validate permissions and the database shape without scanning any tables.
        try:
            if not credentials.database:
                credentials = discover_database(credentials)
            probe = _engine(credentials, read_timeout=5)
            try:
                with probe.connect() as connection:
                    for query in (
                        "SELECT idMovie FROM movie LIMIT 0",
                        "SELECT idShow FROM tvshow LIMIT 0",
                        "SELECT idEpisode FROM episode LIMIT 0",
                        "SELECT idFile FROM files LIMIT 0",
                        "SELECT idPath FROM path LIMIT 0",
                        "SELECT idSeason, season, name FROM seasons LIMIT 0",
                        "SELECT idFile, iStreamType, strVideoCodec FROM streamdetails LIMIT 0",
                    ):
                        connection.execute(text(query))
            finally:
                probe.dispose()
        except SQLAlchemyError as error:
            raise KodiUnavailable(connection_error(error)) from None

        engine = _engine(credentials)
        try:
            self._write(credentials)
        except OSError:
            engine.dispose()
            logger.warning("Could not save Kodi connection settings")
            raise KodiUnavailable("kodi_settings_write_failed") from None
        self._current = credentials, engine
        self._source = "settings"
        if previous_engine is not None:
            previous_engine.dispose()

    @staticmethod
    def _write(credentials: KodiCredentials):
        # The temporary file is private and only replaces the old configuration
        # after a successful write. It lives outside Nginx's document root.
        connection_file.parent.mkdir(parents=True, exist_ok=True)
        payload = credentials.public_fields()
        payload["password"] = credentials.password.get_secret_value() if credentials.password is not None else ""
        temporary = None
        try:
            with NamedTemporaryFile(
                mode="w", dir=connection_file.parent, encoding="utf-8", delete=False,
                prefix=".kodi-connection-", suffix=".tmp",
            ) as handle:
                temporary = Path(handle.name)
                json.dump(payload, handle, ensure_ascii=False)
                handle.flush()
                os.fsync(handle.fileno())
            temporary.replace(connection_file)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)


kodi_engine = KodiConnection(_settings_credentials())
