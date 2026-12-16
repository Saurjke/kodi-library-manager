"""Sync removes metadata for deleted movies without touching retained media."""

from sqlalchemy import create_engine, event, text

from app.db import sqlite
from app.services import catalog_v4


def test_sync_cleans_up_deleted_movies(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'klm.db'}")
    event.listen(engine, "connect", sqlite._register_unicode_search)
    monkeypatch.setattr(sqlite, 'sqlite_engine', engine)
    monkeypatch.setattr(catalog_v4, 'sqlite_engine', engine)

    def query_kodi(sql):
        # Kodi still contains the original series, season and episode.
        if 'FROM tvshow t' in sql:
            return [{'id': 7, 'title': 'Series', 'premiered': '2020-01-01',
                     'plot': '', 'age_rating': '', 'date_added': None, 'in_progress': 0,
                     'genres': '', 'rating': None, 'poster': None, 'fanart': None}]
        if 'FROM seasons s' in sql:
            return [{'id': 8, 'show_id': 7, 'number': 1, 'name': 'S1',
                     'plot': '', 'poster': None}]
        if 'FROM episode e LEFT JOIN files' in sql:
            return [{'id': 9, 'show_id': 7, 'season_id': 8, 'season_number': 1,
                     'number': 1, 'title': 'E1', 'plot': '', 'premiered': '2020-01-01',
                     'idFile': 1, 'date_added': None, 'resume_seconds': None,
                     'rating': None, 'thumb': None, 'file_path': 'test.mkv',
                     'height': 1080, 'video_codec': 'h264', 'hdr': None}]
        return []

    monkeypatch.setattr(catalog_v4, 'query_all', query_kodi)
    try:
        sqlite.init_local_db()
        with engine.begin() as connection:
            connection.execute(text("INSERT INTO movies(id,title) VALUES (711,'Removed'),(712,'Retained')"))
            connection.execute(text("INSERT INTO shows(id,title) VALUES (7,'Series')"))
            connection.execute(text('INSERT INTO seasons_local(id,show_id,number) VALUES (8,7,1)'))
            connection.execute(text('INSERT INTO episodes_local(id,show_id,season_id,season_number) VALUES (9,7,8,1)'))
            connection.execute(text("INSERT INTO dubbings(media_type,media_id,name) VALUES ('movie',711,'Dub'),('movie',712,'Dub')"))
            connection.execute(text("INSERT INTO audio_tracks(media_type,media_id,track_index,source) VALUES ('movie',711,0,'manual'),('movie',712,0,'manual')"))
            connection.execute(text("INSERT INTO scan_info(media_type,media_id) VALUES ('movie',711),('movie',712)"))
            connection.execute(text("INSERT INTO season_dubbings(show_id,season_number,name) VALUES (7,1,'Series dub')"))
            connection.execute(text('INSERT INTO season_dubbing_migrations(show_id) VALUES (7)'))
            # The main sync has already replaced the movies from Kodi.
            connection.execute(text('DELETE FROM movies WHERE id=711'))

        snapshot = catalog_v4.read_extended_catalog()
        with engine.begin() as connection:
            catalog_v4.write_extended_catalog(connection, snapshot)

        with engine.connect() as connection:
            for table in ('dubbings', 'audio_tracks', 'scan_info'):
                media_ids = connection.execute(text(f"SELECT media_id FROM {table} WHERE media_type='movie'")).scalars()
                assert list(media_ids) == [712], table
            assert connection.execute(text('SELECT COUNT(*) FROM season_dubbings')).scalar_one() == 1
            assert connection.execute(text('SELECT COUNT(*) FROM season_dubbing_migrations')).scalar_one() == 1
            assert connection.execute(text('SELECT id FROM movies')).scalars().all() == [712]
    finally:
        engine.dispose()
