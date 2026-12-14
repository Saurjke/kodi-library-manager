"""Regression: default Watching sort uses Kodi lastPlayed, not added/title order."""
from sqlalchemy import create_engine, event, text
from sqlalchemy.pool import StaticPool
from app.services import audio_scan, system_service
from app.db.sqlite import _register_unicode_search


def test_watching_movies_sort_by_kodi_last_played(monkeypatch):
    engine = create_engine('sqlite://', connect_args={'check_same_thread': False}, poolclass=StaticPool)
    event.listen(engine, 'connect', _register_unicode_search)
    with engine.begin() as conn:
        conn.execute(text('CREATE TABLE movies (id INTEGER PRIMARY KEY, title TEXT, version_of INTEGER, edition_group INTEGER, last_played TEXT, resume_seconds REAL, play_count INTEGER, year INTEGER, genres TEXT)'))
        conn.execute(text('CREATE TABLE dubbings (id INTEGER, media_type TEXT, media_id INTEGER, name TEXT)'))
        audio_scan.setup(conn)
        conn.execute(text("INSERT INTO movies (id,title,last_played,resume_seconds,play_count) VALUES (1,'А — старый','2026-11-02 10:00:00',35,0),(2,'Б — новый','2026-11-16 12:00:00',60,0),(3,'В — дата отсутствует',NULL,15,0),(4,'Г — просмотрен','2026-11-17 12:00:00',0,1)"))
    monkeypatch.setattr(system_service, 'sqlite_engine', engine)
    result = system_service.SystemService().list_movies(filters='watching', per_page=20)
    assert [r['id'] for r in result['items']] == [2,1,3]
    assert result['total'] == 3


def test_watching_movies_custom_title_sort_is_still_available(monkeypatch):
    engine = create_engine('sqlite://', connect_args={'check_same_thread': False}, poolclass=StaticPool)
    event.listen(engine, 'connect', _register_unicode_search)
    with engine.begin() as conn:
        conn.execute(text('CREATE TABLE movies (id INTEGER PRIMARY KEY, title TEXT, version_of INTEGER, edition_group INTEGER, last_played TEXT, resume_seconds REAL, play_count INTEGER, year INTEGER, genres TEXT)'))
        conn.execute(text('CREATE TABLE dubbings (id INTEGER, media_type TEXT, media_id INTEGER, name TEXT)'))
        audio_scan.setup(conn)
        conn.execute(text("INSERT INTO movies (id,title,last_played,resume_seconds,play_count) VALUES (1,'А','2026-11-01',20,0),(2,'Я','2026-11-16',40,0)"))
    monkeypatch.setattr(system_service, 'sqlite_engine', engine)
    result = system_service.SystemService().list_movies(filters='watching', sort='title', desc=True, per_page=20)
    assert [r['id'] for r in result['items']] == [2,1]
