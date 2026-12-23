"""Kodi stores versions by file. Labels are not unique, and extras are not movies."""
import pytest
from sqlalchemy import create_engine, event, text

from app.db import sqlite
from app.repositories import kodi_repository
from app.services import catalog_v4, duplicates, system_service

read_full_catalog = catalog_v4.read_extended_catalog


@pytest.fixture
def library(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'local.sqlite'}")
    event.listen(engine, "connect", sqlite._register_unicode_search)
    for service in (sqlite, catalog_v4, system_service):
        monkeypatch.setattr(service, "sqlite_engine", engine)
    monkeypatch.setattr(duplicates, "schedule_scan", lambda: None)
    sqlite.init_local_db()
    source = create_engine('sqlite://')
    monkeypatch.setattr(kodi_repository, 'kodi_engine', source)
    # Adapt only the two MariaDB GROUP_CONCAT spellings for this SQLite fixture.
    @event.listens_for(source, 'before_cursor_execute', retval=True)
    def dialect(conn, cursor, statement, params, context, many):
        return statement.replace(" ORDER BY g.name SEPARATOR ', '", "").replace(" SEPARATOR ', '", ""), params

    with source.begin() as c:
        c.connection.driver_connection.create_function('CONCAT', -1, lambda *args: ''.join(args))
        c.connection.driver_connection.executescript("""
            CREATE TABLE movie(idMovie INTEGER PRIMARY KEY,idFile INTEGER,c00,c01,c05,c09,c12,c16,premiered,idSet);
            CREATE TABLE files(idFile INTEGER PRIMARY KEY,idPath,strFilename,dateAdded,lastPlayed,playCount);
            CREATE TABLE path(idPath INTEGER PRIMARY KEY,strPath);
            CREATE TABLE bookmark(idFile,timeInSeconds,type);
            CREATE TABLE videoversion(idFile INTEGER PRIMARY KEY,idMedia,media_type,itemType,idType);
            CREATE TABLE videoversiontype(id INTEGER PRIMARY KEY,name);
            CREATE TABLE art(media_id,media_type,type,url);
            CREATE TABLE rating(media_id,media_type,rating,votes);
            CREATE TABLE uniqueid(media_id,media_type,type,value);
            CREATE TABLE genre_link(genre_id,media_id,media_type);
            CREATE TABLE genre(genre_id,name);
            CREATE TABLE streamdetails(idFile,iStreamType,iVideoDuration,iVideoHeight,strVideoCodec,
                strHdrType,strHdrDetail,strAudioCodec,iAudioChannels,strAudioLanguage);
            INSERT INTO movie(idMovie,idFile,c00,c16,premiered,idSet)
                VALUES (11,102,'Кикбоксёр','Kickboxer','1989-01-01',3),(12,201,'Другой фильм',NULL,'1990-01-01',3);
            INSERT INTO files(idFile,idPath,strFilename) VALUES
                (101,1,'Kickboxer.1989.1080p.mkv'),(102,2,'Kickboxer.1989.2160p.mkv'),
                (103,1,'Trailer.mkv'),(104,1,'Episode.mkv'),(201,2,'Other.mkv');
            INSERT INTO path VALUES (1,'nfs://nas/HDD1/'),(2,'nfs://nas/HDD2/');
            INSERT INTO videoversion VALUES (101,11,'movie',0,1),(102,11,'movie',0,1),
                (103,11,'movie',1,1),(104,11,'episode',0,1);
            INSERT INTO videoversiontype VALUES (1,'Стандартное издание');
            INSERT INTO bookmark VALUES (101,550,1);
            INSERT INTO streamdetails VALUES
                (101,0,5880,1080,'h264',NULL,NULL,NULL,NULL,NULL),
                (102,0,5950,2160,'hevc','HDR10',NULL,NULL,NULL,NULL),
                (101,1,NULL,NULL,NULL,NULL,NULL,'ac3',6,'rus');
        """)
    svc = system_service.SystemService()
    monkeypatch.setattr(svc.kodi, "database_info", lambda: {"database":"test"})
    monkeypatch.setattr(catalog_v4, "read_extended_catalog", lambda: (
        [dict(id=3,title='Collection',overview=None,poster=None,fanart=None)], [], [], [], [], []))
    yield svc, source, engine
    engine.dispose()
    source.dispose()


@pytest.mark.parametrize("revision", [121, 131, 150])
def test_full_catalog_sync_uses_available_kodi_columns(library, monkeypatch, revision):
    svc, source, engine = library
    monkeypatch.setattr(catalog_v4, 'kodi_engine', source)
    monkeypatch.setattr(catalog_v4, 'read_extended_catalog', read_full_catalog)
    with source.begin() as c:
        c.connection.driver_connection.executescript("""
            CREATE TABLE version(idVersion);
            CREATE TABLE sets(idSet,strSet,strOverview);
            CREATE TABLE tvshow(idShow,c00,c09,c01,c05,c13);
            CREATE TABLE seasons(idSeason,idShow,season,name);
            CREATE TABLE episode(idEpisode,idShow,idSeason,c12,c13,c00,c01,c05,c09,idFile);
            CREATE TABLE actor_link(media_type,media_id,actor_id,role,cast_order);
            CREATE TABLE actor(actor_id,name);
            INSERT INTO tvshow VALUES (1,'Series',NULL,NULL,'2024',NULL);
            INSERT INTO seasons VALUES (3,1,1,'Season 1');
            INSERT INTO episode VALUES (2,1,3,1,1,'Pilot',NULL,'2024','1800',104);
            INSERT INTO streamdetails(idFile,iStreamType,iVideoHeight,strHdrType)
              VALUES(104,0,1080,'HDR10');
        """)
        c.exec_driver_sql("INSERT INTO version VALUES (?)", (revision,))
        if revision == 121:
            c.exec_driver_sql("DROP TABLE videoversion")
            c.exec_driver_sql("DROP TABLE videoversiontype")
        if revision < 150:
            c.exec_driver_sql("ALTER TABLE streamdetails DROP COLUMN strHdrDetail")
        else:
            c.exec_driver_sql("UPDATE videoversion SET itemType=itemType+1")
            c.exec_driver_sql("ALTER TABLE seasons ADD plot TEXT DEFAULT 'Synopsis'")
            c.exec_driver_sql("UPDATE streamdetails SET strHdrDetail='Profile' WHERE iStreamType=0")
        c.exec_driver_sql("PRAGMA query_only=ON")
    assert svc.sync()['synced_count'] == 2
    with engine.connect() as c:
        hdr = 'HDR10 Profile' if revision == 150 else 'HDR10'
        assert c.exec_driver_sql("SELECT hdr FROM shows").scalar_one() == hdr
        assert c.exec_driver_sql("SELECT hdr, hdr_detail, version_count FROM movies WHERE id=11").one() == (
            hdr, 'Profile' if revision == 150 else None, 1 if revision == 121 else 2)
        assert c.exec_driver_sql("SELECT plot FROM seasons_local").scalar_one() == (
            'Synopsis' if revision == 150 else None)


def test_kodi_versions_are_grouped_except_in_duplicates(library):
    svc, source, engine = library
    assert svc.sync()['synced_count'] == 2
    assert svc.sync_status(True)['local_count'] == 2
    assert svc.dashboard(False)['cached_movies'] == 2
    assert catalog_v4.collection_detail(3)['movie_count'] == 2
    assert svc.list_movies()['total'] == 2
    assert svc.list_movies(q='Kickboxer')['total'] == 1
    main, other = svc.movie_detail(11)['versions']
    assert main['version_name'] == other['version_name'] == 'Стандартное издание'
    assert main['id'] == 11 and main['resolution'] == '4K'
    assert other['resolution'] == '1080p' and other['video_codec'] == 'h264'
    assert other['file_path'] == 'nfs://nas/HDD1/Kickboxer.1989.1080p.mkv'
    assert other['resume_seconds'] == 550 and other['audio_count'] == 1
    assert catalog_v4.tracks_for('movie', other['id'])[0]['codec'] == 'ac3'
    assert svc.movie_detail(other['id'])['runtime'] == '5880'
    assert svc.list_movies(filters='1080p')['items'][0]['id'] == other['id']
    assert svc.list_movies(filters='duplicates,4k')['total'] == 1
    for page, file in enumerate([main, other], start=1):
        result = svc.list_movies(filters='duplicates', page=page, per_page=1)
        assert result['total'] == 2 and result['items'][0]['id'] == file['id']
    assert [r['id'] for r in svc.related_movies(other['id'])] == [12]
    sqlite.init_local_db()
    assert svc.list_movies(filters='duplicates')['total'] == 2
    with source.begin() as c:
        c.exec_driver_sql("DELETE FROM videoversion WHERE idFile=101")
    svc.sync()
    assert svc.list_movies(filters='duplicates')['total'] == 0
    assert not svc.movie_detail(11).get('versions')
    assert svc.movie_detail(other['id']) is None


@pytest.mark.parametrize("remove_old", [False, True])
def test_default_switch_preserves_edits_by_file(library, remove_old):
    svc, source, engine = library
    svc.sync()
    a, b = svc.movie_detail(11)['versions']
    with engine.begin() as c:
        c.execute(text("INSERT INTO dubbings(media_type,media_id,name) VALUES ('movie',:id,:name)"),
                  [{'id':a['id'],'name':'Studio A'},{'id':b['id'],'name':'Studio B'}])
    with source.begin() as c:
        c.exec_driver_sql("UPDATE movie SET idFile=101 WHERE idMovie=11")
        if remove_old:
            c.exec_driver_sql("DELETE FROM videoversion WHERE idFile=102")
    svc.sync()
    svc.sync()
    if remove_old:
        assert [d['name'] for d in catalog_v4.dubbings_for('movie',11)] == ['Studio B']
        return
    main, other = svc.movie_detail(11)['versions']
    assert main['kodi_file_id'] == 101 and other['kodi_file_id'] == 102
    assert catalog_v4.dubbings_for('movie',main['id'])[0]['name'] == 'Studio B'
    assert catalog_v4.dubbings_for('movie',other['id'])[0]['name'] == 'Studio A'


def test_legacy_kodi_without_version_tables(library):
    svc, source, engine = library
    with source.begin() as c:
        c.exec_driver_sql("DROP TABLE videoversion")
        c.exec_driver_sql("DROP TABLE videoversiontype")
    svc.sync()
    assert svc.list_movies()['total'] == 2
    assert svc.movie_detail(11)['version_count'] == 1


@pytest.mark.parametrize("schema,version_type", [(131, 0), (133, 0), (134, 1), (150, 1), (None, 1)])
def test_schema_version_codes_and_smart_filters(library, schema, version_type):
    svc, source, engine = library
    with source.begin() as c:
        if schema:
            c.exec_driver_sql("CREATE TABLE version (idVersion INTEGER)")
            c.exec_driver_sql("INSERT INTO version VALUES (?)", (schema,))
        # Both editions have the same label. The trailer must never be treated as an edition.
        c.exec_driver_sql("UPDATE videoversion SET itemType=itemType+?", (version_type,))
        c.exec_driver_sql("UPDATE files SET dateAdded='2024-01-01' WHERE idFile=102")
        c.exec_driver_sql("UPDATE files SET dateAdded='2026-12-01',lastPlayed='2026-12-10' WHERE idFile=101")
        c.exec_driver_sql("UPDATE files SET dateAdded='2026-11-01' WHERE idFile=201")
        c.exec_driver_sql("INSERT INTO genre VALUES (1,'Animation')")
        c.exec_driver_sql("INSERT INTO genre_link VALUES (1,11,'movie')")
    svc.sync()
    assert [v['kodi_file_id'] for v in svc.movie_detail(11).get('versions', [])] == [102, 101]
    assert svc.list_movies(filters='new')['items'][0]['kodi_file_id'] == 101
    for smart in ('', 'new', 'watching', 'cartoons'):
        grouped = svc.list_movies(filters=smart + ',versions')
        assert grouped['total'] == 1
        assert grouped['items'][0]['version_count'] == 2
        separate = svc.list_movies(filters=smart + ',duplicates')
        assert sorted(item['kodi_file_id'] for item in separate['items']) == [101, 102]
        assert separate['total'] == 2
        for item in separate['items']:
            assert svc.movie_detail(item['id'])['file_path'] == item['file_path']


def test_modern_kodi_without_default_link(library):
    svc, source, engine = library
    with source.begin() as c:
        c.exec_driver_sql("CREATE TABLE version (idVersion INTEGER)")
        c.exec_driver_sql("INSERT INTO version VALUES (150)")
        c.exec_driver_sql("UPDATE videoversion SET itemType=itemType+1")
        c.exec_driver_sql("DELETE FROM videoversion WHERE idFile=102")
    svc.sync()
    assert [v['kodi_file_id'] for v in svc.movie_detail(11)['versions']] == [102, 101]

def test_same_film_separate_kodi_entries(library):
    svc, source, engine = library
    with source.begin() as c:
        c.exec_driver_sql("DELETE FROM videoversion")
        c.exec_driver_sql("UPDATE movie SET c00='Стражи Галактики', c16=NULL, premiered='2014-08-01'")
        c.exec_driver_sql("UPDATE files SET strFilename='Guardians.IMAX.mkv' WHERE idFile=102")
        c.exec_driver_sql("UPDATE files SET strFilename='Guardians.HDR.mkv' WHERE idFile=201")
        c.exec_driver_sql("INSERT INTO bookmark VALUES (201,100,1)")
        for movie_id in (11, 12):
            c.exec_driver_sql("INSERT INTO uniqueid VALUES (?, 'movie','tmdb','118340'), (?, 'movie','imdb','tt2015381')",
                              (movie_id, movie_id))
    assert svc.sync()['synced_count'] == 2
    sqlite.init_local_db()
    assert svc.list_movies(q='Стражи')['total'] == 1
    separate = svc.list_movies(group_movies=False)
    assert separate['total'] == 2 and all(r['version_count'] == 1 for r in separate['items'])
    assert svc.list_movies(filters='versions',group_movies=False)['total'] == 0
    assert svc.list_movies(filters='duplicates',group_movies=False)['total'] == 2
    assert svc.movie_detail(11,group_movies=False).get('versions') is None
    assert catalog_v4.collection_detail(3,group_movies=False)['movie_count'] == 2
    assert catalog_v4.collection_detail(3)['movie_count'] == 1
    assert svc.list_movies()['total'] == 1
    assert svc.list_movies(filters='versions')['items'][0]['version_count'] == 2
    assert svc.list_movies(filters='watching')['items'][0]['id'] == 12
    assert svc.list_movies(filters='watching,duplicates')['total'] == 2
    assert svc.list_movies(filters='duplicates')['total'] == 2
    for movie_id in (11, 12):
        detail = svc.movie_detail(movie_id)
        assert [v['id'] for v in detail['versions']] == [11, 12]
        assert detail['version_of'] is None
        assert svc.related_movies(movie_id) == []
    with source.begin() as c:
        c.exec_driver_sql("UPDATE uniqueid SET value='12345' WHERE media_id=12 AND type='tmdb'")
    svc.sync()
    assert svc.list_movies()['total'] == 2
    assert svc.list_movies(filters='versions')['total'] == 0


def test_similar_titles_alone_do_not_create_versions(library):
    svc, source, _ = library
    with source.begin() as c:
        c.exec_driver_sql("DELETE FROM videoversion")
        c.exec_driver_sql("UPDATE movie SET c00='Same', premiered='2014-08-01'")
    svc.sync()
    assert svc.list_movies(filters='duplicates')['total'] == 2
    assert svc.list_movies(filters='versions')['total'] == 0
    assert svc.list_movies()['total'] == 2


def test_grouping_setting_keeps_native_editions(library):
    svc, source, _ = library
    with source.begin() as c:
        c.exec_driver_sql("UPDATE movie SET premiered='1989-01-01'")
        c.exec_driver_sql("INSERT INTO uniqueid VALUES (11,'movie','tmdb','12'), (12,'movie','tmdb','12')")
    svc.sync()
    assert len(svc.movie_detail(12)['versions']) == 3
    assert svc.list_movies(group_movies=False)['total'] == 2
    assert svc.list_movies(filters='versions',group_movies=False)['total'] == 1
    assert len(svc.movie_detail(11, group_movies=False)['versions']) == 2
    assert svc.movie_detail(12, group_movies=False)['version_count'] == 1
    assert svc.list_movies(filters='duplicates',group_movies=False)['total'] == 3
    assert len(svc.movie_detail(12)['versions']) == 3
