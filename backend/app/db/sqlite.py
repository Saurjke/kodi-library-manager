from functools import lru_cache
from sqlalchemy import create_engine, text, event
from app.core.config import settings
from pathlib import Path
Path(settings.sqlite_database).parent.mkdir(parents=True, exist_ok=True)
sqlite_engine = create_engine(f"sqlite:///{settings.sqlite_database}", connect_args={"check_same_thread": False}, future=True)

# SQLite LIKE is case-insensitive for ASCII only. Cyrillic titles need Unicode casefold.
def _unicode_casefold(value):
    return str(value or '').casefold()

@event.listens_for(sqlite_engine, 'connect')
def _register_unicode_search(dbapi_connection, connection_record):
    from app.services.audio_probe import dubbing_type_for_name, excluded_dubbing_name, name_key
    from app.services.english_titles import cache_key
    dbapi_connection.create_function('klm_casefold', 1, _unicode_casefold, deterministic=True)
    dbapi_connection.create_function('klm_title_cache_key', 3, cache_key, deterministic=True)
    # Studio names repeat across movies and seasons. Cache only the pure text
    # transformations, never a user's edited track list.
    dbapi_connection.create_function('klm_dub_key', 1, lru_cache(512)(name_key), deterministic=True)
    dbapi_connection.create_function('klm_dub_excluded', 1, lru_cache(512)(excluded_dubbing_name), deterministic=True)
    dbapi_connection.create_function('klm_dub_type', 1, lru_cache(512)(dubbing_type_for_name), deterministic=True)


def init_local_db():
    with sqlite_engine.begin() as c:
        c.execute(text("""CREATE TABLE IF NOT EXISTS movies (id INTEGER PRIMARY KEY, title TEXT, year INTEGER, plot TEXT, premiered TEXT, runtime TEXT, genres TEXT, rating REAL, votes INTEGER, poster TEXT, fanart TEXT, resolution TEXT, video_codec TEXT, hdr TEXT, file_path TEXT, date_added TEXT, play_count INTEGER, imdb_id TEXT, tmdb_id TEXT, synced_at TEXT)"""))
        c.execute(text("CREATE TABLE IF NOT EXISTS sync_state (id INTEGER PRIMARY KEY CHECK(id=1), source_db TEXT, source_count INTEGER, synced_at TEXT)"))

    # New columns/tables are added incrementally; existing user metadata remains intact.
    from app.services.catalog_v4 import setup
    from app.services.audio_scan import setup as setup_audio_scan
    from app.services.english_titles import setup as setup_english_titles, setup_search_indexes
    from app.services.duplicates import index_table
    setup()
    with sqlite_engine.begin() as connection:
        connection.execute(text('BEGIN IMMEDIATE'))
        setup_audio_scan(connection)
        setup_english_titles(connection)
        setup_search_indexes(connection)
        for table in ('movies', 'shows'):
            index_table(connection, table)
