import json

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event

from app.api import routes
from app.db import kodi, sqlite


def test_connection_settings_without_kodi_and_failed_update_keeps_previous_database(monkeypatch, tmp_path):
    configuration = tmp_path / "kodi-connection.json"
    monkeypatch.setattr(kodi, "connection_file", configuration)
    monkeypatch.setattr(kodi.settings, "kodi_db_host", "")
    library = create_engine(f"sqlite:///{tmp_path / 'kodi.db'}")
    bad_library = create_engine(f"sqlite:///{tmp_path / 'bad.db'}")
    catalog = create_engine(f"sqlite:///{tmp_path / 'klm.db'}")
    with library.begin() as connection:
        for table, key in (("movie", "idMovie"), ("tvshow", "idShow"),
                           ("episode", "idEpisode"), ("files", "idFile"), ("path", "idPath")):
            connection.exec_driver_sql(f"CREATE TABLE {table} ({key} INTEGER)")
        connection.exec_driver_sql("CREATE TABLE seasons (idSeason, season, name)")
        connection.exec_driver_sql("CREATE TABLE streamdetails (idFile, iStreamType, strVideoCodec)")
    with catalog.begin() as connection:
        connection.exec_driver_sql("CREATE TABLE sync_state (id INTEGER)")
    monkeypatch.setattr(routes, "sqlite_engine", catalog)
    monkeypatch.setattr(sqlite, "sqlite_engine", catalog)

    def substitute_engine(credentials, **_):
        return library if credentials.database == "MyVideos150" else bad_library

    monkeypatch.setattr(kodi, "_engine", substitute_engine)
    connection = kodi.KodiConnection(kodi._settings_credentials())
    monkeypatch.setattr(routes, "kodi_engine", connection)
    from app.repositories import kodi_repository
    monkeypatch.setattr(kodi_repository, "kodi_engine", connection)
    app = FastAPI()
    app.include_router(routes.router, prefix="/api")
    endpoint = "/api/system/connection"
    password = " test-password +*@:% "
    candidate = dict(host="nas.local", port=3306, database="MyVideos150", username="kodi", password=password)

    with TestClient(app) as client:
        assert client.get("/api/health").status_code == 200
        assert client.get(endpoint).json() == {"configured": False}
        assert client.get("/api/system/status").json()["error"] == "kodi_not_configured"
        assert client.post("/api/sync").status_code == 409

        invalid = client.put(endpoint, json={**candidate, "host": "nfs://nas/somewhere"})
        assert invalid.status_code == 422
        assert password not in invalid.text

        saved = client.put(endpoint, json=candidate)
        assert saved.status_code == 200
        assert "password" not in saved.json()
        assert saved.json()["has_password"] is True
        assert client.get(endpoint).json()["database"] == "MyVideos150"
        assert json.loads(configuration.read_text())["password"] == password
        assert kodi._settings_credentials().database == "MyVideos150"

        unavailable = client.put(endpoint, json={**candidate, "database": "NotKodi"})
        assert unavailable.status_code == 422
        assert password not in unavailable.text
        assert client.get(endpoint).json()["database"] == "MyVideos150"
        assert json.loads(configuration.read_text())["database"] == "MyVideos150"
        with connection.connect() as db:
            assert db.exec_driver_sql("SELECT COUNT(*) FROM movie").scalar_one() == 0

        retained = client.put(endpoint, json={**candidate, "password": None})
        assert retained.status_code == 200
        assert json.loads(configuration.read_text())["password"] == password

        with routes.sync_lock:
            assert client.put(endpoint, json=candidate).status_code == 409


def test_environment_without_a_database_name_uses_setup(monkeypatch, tmp_path):
    monkeypatch.setattr(kodi, "connection_file", tmp_path / "kodi-connection.json")
    settings = kodi.settings.model_copy(update={
        "kodi_db_host": "nas", "kodi_db_user": "kodi", "kodi_db_password": "test",
        "kodi_db_name": type(kodi.settings).model_fields["kodi_db_name"].default,
    })
    monkeypatch.setattr(kodi, "settings", settings)
    assert kodi._settings_credentials() is None
    settings.kodi_db_name = "MyVideos121"
    assert kodi._settings_credentials().database == "MyVideos121"


def test_database_discovery_and_live_switch(monkeypatch, tmp_path):
    monkeypatch.setattr(kodi, "connection_file", tmp_path / "kodi-connection.json")
    names = ["mysql", "MyVideos131", "MyVideos121", "MyVideosBackup"]

    def engine_for(credentials, **kwargs):
        engine = create_engine("sqlite://")

        @event.listens_for(engine, "connect")
        def schema(db, _):
            db.executescript("""
                CREATE TABLE movie(idMovie);
                CREATE TABLE tvshow(idShow);
                CREATE TABLE episode(idEpisode);
                CREATE TABLE files(idFile);
                CREATE TABLE path(idPath);
                CREATE TABLE streamdetails(idFile,iStreamType,strVideoCodec);
                CREATE TABLE seasons(idSeason,season,name);
                CREATE TABLE available(name);
            """)
            db.executemany("INSERT INTO available VALUES (?)", [(name,) for name in names])
            db.create_function("DATABASE", 0, lambda: credentials.database)

        @event.listens_for(engine, "before_cursor_execute", retval=True)
        def adapt(conn, cursor, statement, params, context, many):
            return statement.replace("SHOW DATABASES", "SELECT name FROM available"), params

        return engine

    monkeypatch.setattr(kodi, "_engine", engine_for)
    candidate = dict(host="nas", database="MyVideos150", username="kodi", password=" secret ")
    current = kodi.KodiConnection(kodi.KodiCredentials(**candidate))
    monkeypatch.setattr(routes, "kodi_engine", current)
    app = FastAPI()
    app.include_router(routes.router)
    endpoint = "/system/connection"
    with TestClient(app) as client:
        assert client.get(endpoint).json()["source"] == "environment"
        request = {**candidate, "database": "", "password": None}
        lookup = endpoint + "/databases"
        # The wizard checks the supplied account without replacing the active connection.
        assert client.post(lookup, json=request).json()["detail"] == "kodi_password_required"
        result = client.post(lookup, json=candidate)
        assert result.json() == {"databases": ["MyVideos121", "MyVideos131"]}
        assert not kodi.connection_file.exists()
        assert client.get(endpoint).json()["database"] == "MyVideos150"
        choice = client.put(endpoint, json=request)
        assert choice.status_code == 422
        assert choice.json()["databases"] == ["MyVideos121", "MyVideos131"]
        assert "secret" not in choice.text
        assert not kodi.connection_file.exists()
        assert client.get(endpoint).json()["database"] == "MyVideos150"
        assert client.put(endpoint, json={**request, "host": "other"}).json()["detail"] == "kodi_password_required"
        assert client.put(endpoint, json={**request, "database": "MyVideos121"}).is_success
        with current.connect() as db:
            assert db.exec_driver_sql("SELECT DATABASE()").scalar_one() == "MyVideos121"
        names.remove("MyVideos121")
        assert client.post(lookup, json=candidate).json() == {"databases": ["MyVideos131"]}
        assert kodi._settings_credentials().database == "MyVideos121"
        saved = client.put(endpoint, json=request).json()
        assert saved["database"] == "MyVideos131" and saved["source"] == "settings"
        assert kodi._settings_credentials().password.get_secret_value() == " secret "
        with current.connect() as db:
            assert db.exec_driver_sql("SELECT DATABASE()").scalar_one() == "MyVideos131"
        names.remove("MyVideos131")
        assert client.post(lookup, json=candidate).json() == {"databases": []}
        assert client.put(endpoint, json=request).json()["detail"] == "kodi_database_not_found"
        assert kodi._settings_credentials().database == "MyVideos131"
