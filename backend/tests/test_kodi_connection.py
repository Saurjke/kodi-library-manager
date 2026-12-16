import json

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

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
    password = "test-password +*@:%"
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
