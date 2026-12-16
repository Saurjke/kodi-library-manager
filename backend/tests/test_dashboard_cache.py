from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Event
from unittest.mock import Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event

from app.api import routes
from app.db import sqlite
from app.services import catalog_v4, system_service
from app.services.dashboard_cache import DashboardCache


@pytest.fixture
def library(tmp_path, monkeypatch):
    database = str(tmp_path / "dashboard.db")
    engine = create_engine(f"sqlite:///{database}")
    event.listen(engine, "connect", sqlite._register_unicode_search)
    for module in (routes, sqlite, catalog_v4, system_service):
        monkeypatch.setattr(module, "sqlite_engine", engine)
    sqlite.init_local_db()
    cache = DashboardCache(database)
    monkeypatch.setattr(routes, "dashboard_cache", cache)
    try:
        yield engine, cache
    finally:
        cache.close()
        engine.dispose()


def test_concurrent_reads_share_one_build_and_reopen_cleanly(library):
    _, cache = library
    gate = Barrier(4)
    build = Mock(return_value=b"snapshot")

    def request():
        gate.wait(5)
        return cache.read(build)

    with ThreadPoolExecutor(4) as pool:
        replies = [pool.submit(request) for _ in range(4)]
        assert [reply.result(5) for reply in replies] == [b"snapshot"] * 4
    build.assert_called_once_with()
    cache.close()
    assert cache.read(lambda: b"reopened") == b"reopened"


def test_commit_while_encoding_and_failed_build_do_not_poison_cache(library):
    engine, cache = library
    encoding, resume = Event(), Event()

    def encode():
        encoding.set()
        assert resume.wait(5)
        return b"before commit"

    with ThreadPoolExecutor(1) as pool:
        reply = pool.submit(cache.read, encode)
        assert encoding.wait(5)
        with engine.begin() as db:
            db.exec_driver_sql("INSERT INTO movies(id,title) VALUES(1,'Film')")
        resume.set()
        assert reply.result(5) == b"before commit"
    with pytest.raises(ValueError):
        cache.read(Mock(side_effect=ValueError))
    assert cache.read(lambda: b"after commit") == b"after commit"
    with engine.connect() as db:
        db.exec_driver_sql("DELETE FROM movies")
        db.rollback()
    assert cache.read(lambda: b"uncommitted") == b"after commit"


def test_local_dashboard_refreshes_after_writes_and_never_caches_live_status(library, monkeypatch):
    engine, _ = library
    app = FastAPI()
    app.include_router(routes.router, prefix="/api")
    live = Mock(side_effect=[{"movies": 5}, {"movies": 6}])
    monkeypatch.setattr(routes.system.kodi, "library_counts", live)
    build = Mock(wraps=routes.system.dashboard)
    monkeypatch.setattr(routes.system, "dashboard", build)
    local = "/api/dashboard?include_live=false"
    with TestClient(app) as client:
        empty = client.get(local)
        assert empty.json()["cached_movies"] == 0
        assert empty.content == client.get(local).content
        build.assert_called_once_with(False)
        with engine.begin() as db:
            db.exec_driver_sql("INSERT INTO movies(id,title) VALUES(1,'Film')")
            db.exec_driver_sql("INSERT INTO sync_state VALUES (1,'Fixture',1,'new sync')")
        refreshed = client.get(local).json()
        assert refreshed["cached_movies"] == 1 and refreshed["synced_at"] == "new sync"
        with engine.begin() as db:
            db.exec_driver_sql("INSERT INTO dubbings(media_type,media_id,name) VALUES ('movie',1,'Studio')")
        assert client.get(local).json()["movies_with_dubbings"] == 1
        with engine.begin() as db:
            db.exec_driver_sql("INSERT INTO audio_import_names(kind,owner,season,name,name_key) VALUES('movies',1,0,'Dub','dub')")
        assert len(client.get(local).json()["top_dubbings"]["movies"]) == 2
        live.assert_not_called()
        assert client.get("/api/dashboard").json()["live"]["movies"] == 5
        assert client.get("/api/dashboard").json()["live"]["movies"] == 6
        assert client.get(local).json()["live"] is None


def test_grouped_audio_keeps_unicode_case_missing_values_and_first_seen_ties(library):
    engine, _ = library
    with engine.begin() as db:
        db.exec_driver_sql("""INSERT INTO audio_tracks
            (media_type,media_id,track_index,codec,channels,language,source)
            VALUES ('movie',1,?,?,?,?,?)""", [
            (0, "flac", 6, "РУС", "kodi"), (1, "AAC", 2, "Eng", "kodi"),
            (2, "aac", 6, "ENG", "kodi"), (3, "FLAC", 2, "рус", "kodi"),
            (4, None, 0, None, "kodi"), (5, "", None, "", "kodi"),
            (6, "vorbis", 8, "jpn", "manual"),
        ])
    results = catalog_v4.audio_dashboard()
    assert results["audio_tracks_total"] == 6
    for key, names in [
        ("audio_codecs", ["FLAC", "AAC", "НЕИЗВЕСТНО"]),
        ("audio_languages", ["рус", "eng", "неизвестно"]),
        ("audio_channels", ["6 каналов", "2 каналов", "Неизвестно"]),
    ]:
        assert results[key] == [{"name": name, "value": 2} for name in names]
