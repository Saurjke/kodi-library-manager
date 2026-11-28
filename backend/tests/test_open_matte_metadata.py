"""Explicit Kodi edition markers; aspect ratio must never be used as a proxy."""
from sqlalchemy import create_engine, text
import sys, types
sys.modules.setdefault("app.db.kodi", types.SimpleNamespace(kodi_engine=None))
from app.repositories import kodi_repository


def test_tags_and_video_versions(monkeypatch):
    engine=create_engine('sqlite:///:memory:')
    with engine.begin() as c:
        for sql in [
            'CREATE TABLE movie (idMovie INTEGER, idFile INTEGER)',
            'CREATE TABLE tag (tag_id INTEGER, name TEXT)',
            'CREATE TABLE tag_link (tag_id INTEGER, media_id INTEGER, media_type TEXT)',
            'CREATE TABLE videoversion (idFile INTEGER, idType INTEGER)',
            'CREATE TABLE videoversiontype (id INTEGER, name TEXT)',
            'INSERT INTO movie VALUES (11,111),(22,222),(33,333)',
            "INSERT INTO tag VALUES (1,'Open Matte'),(2,'16:9')",
            "INSERT INTO tag_link VALUES (1,11,'movie'),(2,33,'movie')",
            'INSERT INTO videoversion VALUES (222,5)',
            "INSERT INTO videoversiontype VALUES (5,'Open.Matte')",
        ]: c.execute(text(sql))
    monkeypatch.setattr(kodi_repository,'kodi_engine',engine)
    assert kodi_repository.KodiRepository().fetch_open_matte_movie_ids()=={11,22}


def test_no_optional_metadata_tables(monkeypatch):
    engine=create_engine('sqlite:///:memory:')
    monkeypatch.setattr(kodi_repository,'kodi_engine',engine)
    assert kodi_repository.KodiRepository().fetch_open_matte_movie_ids()==set()
