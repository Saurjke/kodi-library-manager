import pytest
from sqlalchemy import create_engine, event, text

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


def test_sync_preserves_original_titles_for_movie_and_show_details(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'klm.db'}")
    event.listen(engine, "connect", sqlite._register_unicode_search)
    for service in (sqlite, catalog_v4, system_service):
        monkeypatch.setattr(service, "sqlite_engine", engine)
    monkeypatch.setattr(duplicates, "schedule_scan", lambda: None)
    app = system_service.SystemService()
    monkeypatch.setattr(app.kodi, "database_info", lambda: {"database": "test"})
    monkeypatch.setattr(app.kodi, "fetch_open_matte_movie_ids", set)
    monkeypatch.setattr(app.kodi, "fetch_movies", lambda: [
        {"idMovie": 2, "title": "Local movie", "original_title": "Original movie"},
        {"idMovie": 3, "title": "Movie without original title"},
    ])
    show = {"id": 4, "title": "Local show", "original_title": "Original show", "premiered": "2024-01-01",
            "plot": None, "genres": None, "rating": None, "poster": None, "fanart": None,
            "date_added": None, "in_progress": 0}
    monkeypatch.setattr(catalog_v4, "read_extended_catalog", lambda: ([], [show], [], [], [], []))
    try:
        sqlite.init_local_db()
        app.sync()
        assert app.movie_detail(2)["original_title"] == "Original movie"
        assert app.movie_detail(3)["original_title"] is None
        detail = catalog_v4.show_detail(4)
        assert detail["original_title"] == "Original show"
        assert detail["premiered"] == "2024-01-01"
    finally:
        engine.dispose()
