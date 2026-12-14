import pytest
from sqlalchemy import create_engine, text

from app.db import sqlite
from app.services import english_titles


@pytest.fixture
def library(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'titles.sqlite'}")
    monkeypatch.setattr(sqlite, "sqlite_engine", engine)
    monkeypatch.setattr(english_titles, "_refresh_status", {"state": "idle", "checked": 0, "total": 0})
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


def test_caches_both_localized_titles_and_keeps_confirmed_kodi_title(library, monkeypatch):
    calls = []

    def fetch(batch):
        calls.append(batch)
        return [
            ("Wikidata film", "Русское название", True),
            ("Wikidata series", "Русский сериал", False),
        ]

    monkeypatch.setattr(english_titles, "_fetch_batch", fetch)
    assert english_titles.read("movie", 1)["title"] is None
    assert not calls
    pending = english_titles.begin_refresh()
    assert len(pending) == 2
    assert not english_titles.begin_refresh()
    english_titles.refresh(pending)
    assert english_titles.refresh_status() == {"state": "completed", "checked": 2, "total": 2}
    result = english_titles.read("movie", 1)
    assert result["title"] == "Original English"
    assert result["russian_title"] == "Русское название"
    assert result["source"] == "kodi"
    assert english_titles.read("series", 1)["title"] == "Wikidata series"
    assert english_titles.begin_refresh() == []
    assert english_titles.refresh_status() == {"state": "completed", "checked": 0, "total": 0}
    assert calls == [[("movie:tt1234:42", "movie", "tt1234", "42"), ("series::42", "series", "", "42")]]


def test_namespace_and_negative_cache(library, monkeypatch):
    calls = []
    monkeypatch.setattr(english_titles, "_fetch_batch", lambda batch: calls.append(batch) or [(None, None, False)])
    with library.begin() as db:
        db.execute(text("UPDATE movies SET imdb_id=NULL WHERE id=1"))
        db.execute(text("""INSERT INTO wikidata_title_cache(lookup_key,title,original_english,russian_title)
            VALUES ('movie::42','Film',0,'')"""))
    pending = english_titles.begin_refresh()
    assert len(pending) == 1
    english_titles.refresh(pending)
    assert english_titles.read("series", 1)["title"] is None
    assert english_titles.begin_refresh() == []
    assert english_titles.refresh_status()["state"] == "completed"
    assert english_titles.read("movie", 1)["title"] == "Film"
    assert calls == [[("series::42", "series", "", "42")]]


def test_upgrades_old_cache_and_checks_russian_only_once(library, monkeypatch):
    with library.begin() as db:
        db.exec_driver_sql("ALTER TABLE wikidata_title_cache DROP COLUMN russian_title")
        db.exec_driver_sql("ALTER TABLE wikidata_title_cache DROP COLUMN english_retry_after")
        db.execute(text("INSERT INTO wikidata_title_cache VALUES ('movie:tt1234:42','English name',0,NULL)"))
        db.execute(text("UPDATE movies SET title='English name' WHERE id=1"))
        english_titles.setup(db)
    assert english_titles.read("movie", 1)["title"] == "English name"
    assert english_titles.read("movie", 1)["primary_is_english"]
    monkeypatch.setattr(english_titles, "_fetch_batch", lambda batch: [(None, None, False) for _ in batch])
    pending = english_titles.begin_refresh()
    assert len(pending) == 2
    english_titles.refresh(pending)
    result = english_titles.read("movie", 1)
    assert result["title"] == "English name"
    assert result["russian_title"] is None
    assert not english_titles._pending()


def test_lookup_failure_can_retry_and_disabled_mode_is_local(library, monkeypatch):
    def offline(*_):
        raise TimeoutError

    monkeypatch.setattr(english_titles, "_fetch_batch", offline)
    pending = english_titles.begin_refresh()
    assert len(pending) == 2
    english_titles.refresh(pending)
    assert english_titles.refresh_status() == {"state": "error", "checked": 0, "total": 2}
    assert english_titles.read("series", 1)["title"] is None
    assert len(english_titles._pending()) == 2
    monkeypatch.setattr(english_titles.settings, "klm_wikidata_enabled", False)
    assert not english_titles.begin_refresh()
    assert english_titles.refresh_status()["state"] == "completed"


def test_ambiguous_matches_and_english_title_priority():
    def row(item, title=None, label=None, language="en", original_language=None):
        result = {"item": {"value": item}}
        if title:
            result["title"] = {"value": title, "xml:lang": language}
        if label:
            result["label"] = {"value": label, "xml:lang": language}
        if original_language:
            result["lang"] = {"value": original_language}
        return result

    good = row("Q1", title="English title", label="Other label", original_language=english_titles.ENGLISH)
    russian = row("Q1", label="Русское название", language="ru")
    assert english_titles._match([good, russian]) == ("English title", "Русское название", True)
    assert english_titles._match([good, row("Q2")]) == (None, None, False)
    assert english_titles._match([row("Q1", title="A"), row("Q1", title="B")]) == (None, None, False)
    multilingual = row("Q1", original_language="http://www.wikidata.org/entity/Q150")
    assert english_titles._match([good, multilingual]) == ("English title", None, False)
    assert english_titles._match([
        row("Q1", title="A", label="English label"), row("Q1", title="B", label="English label"),
    ]) == ("English label", None, False)


def test_localized_movie_uses_kodi_original_when_english_lookup_is_incomplete(library, monkeypatch):
    with library.begin() as db:
        db.execute(text("""UPDATE movies SET title='Человек-паук: Новый день',
            original_title='Spider-Man: Brand New Day' WHERE id=1"""))
        db.execute(text("""INSERT INTO wikidata_title_cache(lookup_key,original_english,russian_title)
            VALUES ('movie:tt1234:42',0,'Русское название')"""))
    result = english_titles.read("movie", 1)
    assert result["title"] == "Spider-Man: Brand New Day"
    assert result["source"] == "kodi"
    assert not result["primary_is_english"]
    assert "movie:tt1234:42" in {key for key, *_ in english_titles._pending()}

    monkeypatch.setattr(english_titles, "_fetch_batch", lambda batch: [(None, None, False) for _ in batch])
    english_titles.refresh(english_titles.begin_refresh())
    assert english_titles.read("movie", 1)["russian_title"] == "Русское название"
    assert not english_titles._pending()
