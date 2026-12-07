from time import time

import pytest
from sqlalchemy import create_engine, event, text

from app.db import sqlite
from app.services import catalog_v4, system_service


@pytest.fixture
def catalog(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'catalog.sqlite'}")
    event.listen(engine, "connect", sqlite._register_unicode_search)
    for service in (sqlite, catalog_v4, system_service):
        monkeypatch.setattr(service, "sqlite_engine", engine)
    sqlite.init_local_db()
    with engine.begin() as db:
        db.execute(text("""INSERT INTO movies (id, title, original_title, imdb_id, tmdb_id, year)
            VALUES (1, 'Добро пожаловать в рай', 'Into the Blue', ' TT0042 ', '42', 2005),
                   (2, 'Другой фильм', 'Into the Blue', NULL, NULL, 2009),
                   (3, 'Unrelated movie', NULL, 'invalid', '9', 2025)"""))
        db.execute(text("""INSERT INTO shows (id, title, original_title, imdb_id, tmdb_id, year)
            VALUES (1, 'Имя сериала', 'Le titre original', 'tt0042', '42', 2024),
                   (2, 'Another show', NULL, NULL, '24', 2022)"""))
        db.execute(text("""INSERT INTO wikidata_title_cache
            (lookup_key, title, russian_title, original_english, retry_after)
            VALUES ('movie:tt0042:42', 'Blue Ocean', 'Синее море', 1, NULL),
                   ('series:tt0042:42', 'The Series', 'Название сериала', 0, NULL),
                   ('movie::9', 'Other alias', NULL, 0, NULL),
                   ('series::24', 'Expired alias', NULL, 0, :expired)"""), {"expired": time() - 60})
    yield
    engine.dispose()


@pytest.mark.parametrize(("kind", "query", "ids"), [
    ("movie", "ДОБРО ПОЖАЛОВАТЬ", [1]),
    ("movie", "into the BLUE", [1, 2]),
    ("movie", "blue", [1, 2]),
    ("movie", "blue ocean", [1]),
    ("movie", "СИНЕЕ море", [1]),
    ("movie", "other alias", [3]),
    ("movie", "THE SERIES", []),
    ("series", "titre ORIGINAL", [1]),
    ("series", "THE SERIES", [1]),
    ("series", "НАЗВАНИЕ СЕРИАЛА", [1]),
    ("series", "blue ocean", []),
    ("series", "Expired alias", []),
])
def test_catalog_searches_local_titles(catalog, kind, query, ids):
    search = system_service.SystemService().list_movies if kind == "movie" else catalog_v4.list_shows
    result = search(q=query)
    assert sorted(item["id"] for item in result["items"]) == ids
    assert result["total"] == len(ids)


def test_movie_alias_search_keeps_filters_and_pagination(catalog):
    search = system_service.SystemService().list_movies
    page = search(q="Into the Blue", per_page=1, page=2, sort="year")
    assert [item["id"] for item in page["items"]] == [2]
    assert page["total"] == 2 and page["pages"] == 2
    filtered = search(q="Into the Blue", year="2005")
    assert [item["id"] for item in filtered["items"]] == [1]
    assert filtered["total"] == 1
