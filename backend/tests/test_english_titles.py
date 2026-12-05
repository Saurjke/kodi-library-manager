import pytest
from sqlalchemy import create_engine, text

from app.db import sqlite
from app.services import english_titles


@pytest.fixture
def library(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'titles.sqlite'}")
    monkeypatch.setattr(sqlite, "sqlite_engine", engine)
    monkeypatch.setattr(english_titles, "_next_lookup", 0)
    monkeypatch.setattr(english_titles.settings, "klm_wikidata_enabled", True)
    with engine.begin() as db:
        for table in ("movies", "shows"):
            db.execute(text(f"""CREATE TABLE {table} (
                id INTEGER PRIMARY KEY, title TEXT, original_title TEXT, year INTEGER,
                imdb_id TEXT, tmdb_id TEXT
            )"""))
        db.execute(text("INSERT INTO movies VALUES (1,'Localized','Original English',2024,'tt1234','42')"))
        db.execute(text("INSERT INTO shows VALUES (1,'Localized','Le titre original',2024,NULL,'42')"))
        english_titles.setup(db)
    yield engine
    engine.dispose()


def test_manual_priorities_and_reset(library, monkeypatch):
    calls = []

    def fetch(kind, imdb, tmdb):
        calls.append((kind, imdb, tmdb))
        return "Wikidata label", True

    monkeypatch.setattr(english_titles, "_fetch", fetch)
    assert english_titles.read("movie", 1)["lookup_available"]
    assert english_titles.lookup("movie", 1)["title"] == "Original English"
    assert english_titles.read("movie", 1)["source"] == "kodi"
    english_titles.set_manual("movie", 1, "  Corrected   English  ")
    assert english_titles.lookup("movie", 1)["title"] == "Corrected English"
    english_titles.set_manual("movie", 1, None)
    assert english_titles.lookup("movie", 1)["title"] == "Original English"
    assert calls == [("movie", "tt1234", "42")]


def test_namespace_and_negative_cache(library, monkeypatch):
    calls = []
    monkeypatch.setattr(english_titles, "_fetch", lambda *args: calls.append(args) or (None, False))
    english_titles.set_manual("movie", 1, "Manual film title")
    assert english_titles.lookup("series", 1)["title"] is None
    assert not english_titles.read("series", 1)["lookup_available"]
    assert english_titles.lookup("series", 1)["title"] is None
    assert english_titles.read("movie", 1)["source"] == "manual"
    assert calls == [("series", "", "42")]


def test_manual_title_survives_snapshot_replacement(library):
    english_titles.set_manual("movie", 1, "Manual film title")
    with library.begin() as db:
        db.execute(text("DELETE FROM movies"))
        db.execute(text("INSERT INTO movies VALUES (1,'Updated','Original',2024,'tt1234','42')"))
    assert english_titles.read("movie", 1)["title"] == "Manual film title"
    with library.begin() as db:
        db.execute(text("UPDATE movies SET imdb_id='tt9999',tmdb_id='88' WHERE id=1"))
    assert english_titles.read("movie", 1)["title"] is None


def test_lookup_failure_can_retry_and_disabled_mode_is_local(library, monkeypatch):
    def offline(*_):
        raise TimeoutError

    monkeypatch.setattr(english_titles, "_fetch", offline)
    assert english_titles.lookup("series", 1)["title"] is None
    assert english_titles.read("series", 1)["lookup_available"]
    monkeypatch.setattr(english_titles.settings, "klm_wikidata_enabled", False)
    assert not english_titles.read("series", 1)["lookup_available"]
    assert english_titles.set_manual("series", 1, "My English title")["source"] == "manual"


def test_ambiguous_matches_and_english_title_priority():
    def row(item, **fields):
        return {"item": {"value": item}, **{key: {"value": value} for key, value in fields.items()}}

    good = row("Q1", title="English title", label="Other label", lang="http://www.wikidata.org/entity/Q1860")
    assert english_titles._match([good]) == ("English title", True)
    assert english_titles._match([good, row("Q2")]) == (None, False)
    assert english_titles._match([row("Q1", title="A"), row("Q1", title="B")]) == (None, False)
    assert english_titles._match([good, row("Q1", lang="http://www.wikidata.org/entity/Q150")]) == ("English title", False)
