import pytest
from sqlalchemy import create_engine, text

from app.db import sqlite
from app.services import catalog_v4, duplicates, system_service


@pytest.mark.parametrize("fail_during_write", [False, True])
def test_failed_sync_keeps_previous_snapshot(tmp_path, monkeypatch, fail_during_write):
    engine = create_engine(f"sqlite:///{tmp_path / 'klm.db'}")
    monkeypatch.setattr(sqlite, "sqlite_engine", engine)
    monkeypatch.setattr(catalog_v4, "sqlite_engine", engine)
    monkeypatch.setattr(system_service, "sqlite_engine", engine)
    monkeypatch.setattr(duplicates, "schedule_scan", lambda: None)
    service = system_service.SystemService()
    monkeypatch.setattr(service.kodi, "database_info", lambda: {"database": "test"})
    monkeypatch.setattr(service.kodi, "fetch_movies", lambda: [{"idMovie": 2, "title": "New"}])
    monkeypatch.setattr(service.kodi, "fetch_open_matte_movie_ids", set)
    try:
        sqlite.init_local_db()
        with engine.begin() as connection:
            connection.execute(text("INSERT INTO movies(id,title) VALUES (1,'Previous')"))
            connection.execute(text("INSERT INTO shows(id,title) VALUES (1,'Previous show')"))
            connection.execute(text("INSERT INTO sync_state VALUES (1,'test',1,'previous sync')"))
            connection.execute(text("INSERT INTO dubbings(media_type,media_id,name) VALUES ('movie',1,'Manual dub')"))

        def fail(*args):
            raise RuntimeError("Injected sync failure")

        index_table = duplicates.index_table

        def index_unless_shows(connection, table):
            if table == "shows":
                fail()
            return index_table(connection, table)

        monkeypatch.setattr(catalog_v4, "query_all", (lambda sql: []) if fail_during_write else fail)
        if fail_during_write:
            monkeypatch.setattr(duplicates, "index_table", index_unless_shows)

        with pytest.raises(RuntimeError, match="Injected sync failure"):
            service.sync()
        with engine.connect() as connection:
            assert connection.execute(text("SELECT title FROM movies")).scalar_one() == "Previous"
            assert connection.execute(text("SELECT title FROM shows")).scalar_one() == "Previous show"
            assert connection.execute(text("SELECT synced_at FROM sync_state")).scalar_one() == "previous sync"
            assert connection.execute(text("SELECT name FROM dubbings")).scalar_one() == "Manual dub"
    finally:
        engine.dispose()
