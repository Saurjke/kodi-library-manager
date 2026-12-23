import json
from collections import Counter, defaultdict
from itertools import batched
from datetime import datetime, timezone
from sqlalchemy import bindparam, text
from app.db.kodi import kodi_engine
from app.db.sqlite import sqlite_engine
from app.repositories.kodi_repository import catalog_statement
from app.services import duplicates
from app.services.audio_probe import DUBBING_TYPES, excluded_dubbing_name, name_key
from app.services.catalog_filters import SHOW_DUB_COUNT, catalog_facets, catalog_order, video_filter_clauses
from app.services.english_titles import title_search_clause

def year(v):
    try:
        y=int(str(v or '')[:4]); return y if 1888<=y<=datetime.now().year+2 else None
    except (ValueError,TypeError): return None

def res(h):
    return '4K' if (h or 0)>=2160 else '1080p' if (h or 0)>=1080 else '720p' if (h or 0)>=720 else 'Другое'

def episode_runtime_seconds(value):
    try:
        seconds = int(str(value or '').strip())
    except ValueError:
        return None
    return seconds if 0 < seconds < 1 << 63 else None

def season_resolutions(rows):
    return _season_qualities((season, quality, 1) for season, quality in rows)


def _season_qualities(rows):
    """Use the recorded format closest to the mean episode height for each season."""
    heights = {'4K': 2160, '1080p': 1080, '720p': 720}
    seasons = defaultdict(Counter)
    for season, quality, count in rows:
        if season is not None and quality in (*heights, 'Другое'):
            seasons[int(season)][quality] += count
    result = {}
    for number, counts in seasons.items():
        # Kodi also uses the catch-all for missing heights. Never treat those as zero.
        counts.pop('Другое', None)
        if not counts:
            result[number] = 'Другое'
            continue
        mean = sum(heights[q] * n for q, n in counts.items()) / counts.total()
        # Prefer the higher format on a tie, without inventing a format absent from the season.
        result[number] = min(counts, key=lambda q: (abs(heights[q] - mean), -heights[q]))
    return result


def summarize_seasons(qualities):
    return ' / '.join(dict.fromkeys(qualities[n] for n in sorted(qualities) if n > 0))


def season_resolution_summary(rows):
    return summarize_seasons(season_resolutions(rows))


def setup():
    with sqlite_engine.begin() as c:
        duplicates.setup_index(c)
        c.execute(text('CREATE TABLE IF NOT EXISTS shows (id INTEGER PRIMARY KEY,title TEXT,year INTEGER,plot TEXT,genres TEXT,rating REAL,poster TEXT,fanart TEXT,seasons_count INTEGER,episodes_count INTEGER,resolution TEXT,audio_count INTEGER DEFAULT 0)'))
        c.execute(text('CREATE TABLE IF NOT EXISTS seasons_local (id INTEGER PRIMARY KEY,show_id INTEGER,number INTEGER,name TEXT,plot TEXT,poster TEXT)'))
        c.execute(text('CREATE TABLE IF NOT EXISTS episodes_local (id INTEGER PRIMARY KEY,show_id INTEGER,season_id INTEGER,season_number INTEGER,number INTEGER,title TEXT,plot TEXT,premiered TEXT,rating REAL,thumb TEXT,file_path TEXT,resolution TEXT,audio_count INTEGER DEFAULT 0)'))
        c.execute(text('CREATE INDEX IF NOT EXISTS idx_episode_order ON episodes_local(show_id,season_number,number)'))
        c.execute(text('CREATE INDEX IF NOT EXISTS idx_episode_quality ON episodes_local(show_id,season_number,resolution)'))
        c.execute(text('CREATE TABLE IF NOT EXISTS audio_tracks (media_type TEXT,media_id INTEGER,track_index INTEGER,codec TEXT,channels INTEGER,language TEXT,source TEXT DEFAULT \'kodi\',title TEXT,PRIMARY KEY(media_type,media_id,track_index))'))
        c.exec_driver_sql("""CREATE INDEX IF NOT EXISTS idx_audio_kodi_stats
            ON audio_tracks(codec, language, channels) WHERE source='kodi'""")
        c.execute(text("CREATE TABLE IF NOT EXISTS dubbings (id INTEGER PRIMARY KEY AUTOINCREMENT,media_type TEXT NOT NULL CHECK(media_type IN ('movie','episode')),media_id INTEGER NOT NULL,name TEXT NOT NULL,created_at TEXT DEFAULT CURRENT_TIMESTAMP)"))
        c.execute(text('CREATE INDEX IF NOT EXISTS idx_dubbings_media ON dubbings(media_type,media_id)'))
        c.execute(text('CREATE TABLE IF NOT EXISTS season_dubbings (id INTEGER PRIMARY KEY AUTOINCREMENT,show_id INTEGER NOT NULL,season_number INTEGER NOT NULL,name TEXT NOT NULL,position INTEGER NOT NULL DEFAULT 0)'))
        columns={r[1] for r in c.execute(text('PRAGMA table_info(season_dubbings)'))}
        if 'dubbing_type' not in columns:
            c.execute(text('ALTER TABLE season_dubbings ADD COLUMN dubbing_type TEXT'))
        c.execute(text('CREATE INDEX IF NOT EXISTS idx_season_dubbings ON season_dubbings(show_id,season_number,position)'))
        c.execute(text("""CREATE TABLE IF NOT EXISTS dubbing_order (
            media_type TEXT NOT NULL, media_id INTEGER NOT NULL, track_key TEXT NOT NULL, position INTEGER NOT NULL,
            PRIMARY KEY(media_type,media_id,track_key))"""))
        c.execute(text('CREATE TABLE IF NOT EXISTS season_dubbing_migrations (show_id INTEGER PRIMARY KEY,migrated_at TEXT DEFAULT CURRENT_TIMESTAMP)'))
        c.execute(text('CREATE TABLE IF NOT EXISTS scan_info (media_type TEXT,media_id INTEGER,scanned_at TEXT,status TEXT,message TEXT,PRIMARY KEY(media_type,media_id))'))
        cols={x[1] for x in c.execute(text('PRAGMA table_info(movies)'))}
        if 'audio_count' not in cols:c.execute(text('ALTER TABLE movies ADD COLUMN audio_count INTEGER DEFAULT 0'))
        if 'set_id' not in cols:c.execute(text('ALTER TABLE movies ADD COLUMN set_id INTEGER'))
        if 'resume_seconds' not in cols:c.execute(text('ALTER TABLE movies ADD COLUMN resume_seconds REAL DEFAULT 0'))
        for table,extra in [('movies',{'kodi_file_id':'INTEGER','version_of':'INTEGER','edition_group':'INTEGER','version_name':'TEXT',
                              'version_count':'INTEGER NOT NULL DEFAULT 1','hdr_detail':'TEXT','age_rating':'TEXT','cast_json':'TEXT','original_title':'TEXT','open_matte':'INTEGER DEFAULT 0'}),('shows',{'age_rating':'TEXT','cast_json':'TEXT','video_codec':'TEXT','hdr':'TEXT','hdr_detail':'TEXT','imdb_id':'TEXT','tmdb_id':'TEXT','original_title':'TEXT','premiered':'TEXT'})]:
            present={x[1] for x in c.execute(text(f'PRAGMA table_info({table})'))}
            for column,kind in extra.items():
                if column not in present:c.execute(text(f'ALTER TABLE {table} ADD COLUMN {column} {kind}'))
        c.execute(text('CREATE INDEX IF NOT EXISTS idx_movie_editions ON movies(edition_group)'))
        c.execute(text('CREATE INDEX IF NOT EXISTS idx_movie_versions ON movies(version_of)'))
        c.execute(text('CREATE TABLE IF NOT EXISTS collections_local (id INTEGER PRIMARY KEY,title TEXT,overview TEXT,poster TEXT,fanart TEXT)'))
        c.execute(text('CREATE TABLE IF NOT EXISTS collection_expectations (collection_id INTEGER PRIMARY KEY, expected_count INTEGER NOT NULL CHECK(expected_count > 0))'))
        cols={x[1] for x in c.execute(text('PRAGMA table_info(shows)'))}
        if 'date_added' not in cols:c.execute(text('ALTER TABLE shows ADD COLUMN date_added TEXT'))
        if 'last_played' not in cols:c.execute(text('ALTER TABLE shows ADD COLUMN last_played TEXT'))
        if 'in_progress' not in cols:c.execute(text('ALTER TABLE shows ADD COLUMN in_progress INTEGER DEFAULT 0'))
        cols={x[1] for x in c.execute(text('PRAGMA table_info(episodes_local)'))}
        if 'resume_seconds' not in cols:c.execute(text('ALTER TABLE episodes_local ADD COLUMN resume_seconds REAL DEFAULT 0'))
        if 'date_added' not in cols:c.execute(text('ALTER TABLE episodes_local ADD COLUMN date_added TEXT'))
        if 'last_played' not in cols:c.execute(text('ALTER TABLE episodes_local ADD COLUMN last_played TEXT'))
        if 'runtime_seconds' not in cols:c.execute(text('ALTER TABLE episodes_local ADD COLUMN runtime_seconds INTEGER'))
        movie_cols={x[1] for x in c.execute(text('PRAGMA table_info(movies)'))}
        if 'last_played' not in movie_cols:c.execute(text('ALTER TABLE movies ADD COLUMN last_played TEXT'))

def query_all(sql):
    with kodi_engine.connect() as c:
        return [dict(x) for x in c.execute(catalog_statement(c, sql)).mappings()]

def read_extended_catalog():
    # Fetch first; no local data is changed if MariaDB fails.
    collections=query_all("""SELECT s.idSet id,s.strSet title,s.strOverview overview,
       (SELECT a.url FROM art a WHERE a.media_type='set' AND a.media_id=s.idSet AND a.type='poster' LIMIT 1) poster,
       (SELECT a.url FROM art a WHERE a.media_type='set' AND a.media_id=s.idSet AND a.type='fanart' LIMIT 1) fanart
       FROM sets s WHERE EXISTS(SELECT 1 FROM movie m WHERE m.idSet=s.idSet)""")
    shows=query_all("""SELECT t.idShow id,t.c00 title,t.c09 original_title,t.c01 plot,t.c05 premiered,t.c13 age_rating,
       (SELECT MAX(f.dateAdded) FROM episode e JOIN files f ON f.idFile=e.idFile WHERE e.idShow=t.idShow) date_added,
       (SELECT MAX(f.lastPlayed) FROM episode e JOIN files f ON f.idFile=e.idFile WHERE e.idShow=t.idShow) last_played,
       (SELECT COUNT(*) FROM episode e JOIN bookmark b ON b.idFile=e.idFile AND b.type=1 AND b.timeInSeconds>0 JOIN files f ON f.idFile=e.idFile WHERE e.idShow=t.idShow AND COALESCE(f.playCount,0)=0) in_progress,
       (SELECT GROUP_CONCAT(g.name SEPARATOR ', ') FROM genre_link gl JOIN genre g ON g.genre_id=gl.genre_id WHERE gl.media_type='tvshow' AND gl.media_id=t.idShow) genres,
       (SELECT r.rating FROM rating r WHERE r.media_type='tvshow' AND r.media_id=t.idShow ORDER BY r.rating DESC LIMIT 1) rating,
       (SELECT a.url FROM art a WHERE a.media_type='tvshow' AND a.media_id=t.idShow AND a.type='poster' LIMIT 1) poster,
       (SELECT a.url FROM art a WHERE a.media_type='tvshow' AND a.media_id=t.idShow AND a.type='fanart' LIMIT 1) fanart,
       (SELECT u.value FROM uniqueid u WHERE u.media_type='tvshow' AND u.media_id=t.idShow AND LOWER(u.type)='imdb' LIMIT 1) imdb_id,
       (SELECT u.value FROM uniqueid u WHERE u.media_type='tvshow' AND u.media_id=t.idShow AND LOWER(u.type)='tmdb' LIMIT 1) tmdb_id
       FROM tvshow t""")
    seasons=query_all("""SELECT s.idSeason id,s.idShow show_id,s.season number,s.name,{season_plot} AS plot,
       (SELECT a.url FROM art a WHERE a.media_type='season' AND a.media_id=s.idSeason AND a.type='poster' LIMIT 1) poster FROM seasons s""")
    episodes=query_all("""SELECT e.idEpisode id,e.idShow show_id,e.idSeason season_id,e.c12 season_number,e.c13 number,e.c00 title,e.c01 plot,e.c05 premiered,e.c09 kodi_runtime,e.idFile,f.dateAdded date_added, f.lastPlayed last_played,
       (SELECT MAX(b.timeInSeconds) FROM bookmark b WHERE b.idFile=e.idFile AND b.type=1 AND b.timeInSeconds>0) resume_seconds,
       (SELECT r.rating FROM rating r WHERE r.media_type='episode' AND r.media_id=e.idEpisode ORDER BY r.rating DESC LIMIT 1) rating,
       (SELECT a.url FROM art a WHERE a.media_type='episode' AND a.media_id=e.idEpisode AND a.type='thumb' LIMIT 1) thumb,
       CONCAT(COALESCE(p.strPath,''),COALESCE(f.strFilename,'')) file_path,
       (SELECT MAX(sd.iVideoHeight) FROM streamdetails sd WHERE sd.idFile=e.idFile AND sd.iStreamType=0) height,
       (SELECT sd.strVideoCodec FROM streamdetails sd WHERE sd.idFile=e.idFile AND sd.iStreamType=0 LIMIT 1) video_codec,
       (SELECT GROUP_CONCAT(DISTINCT {hdr}) FROM streamdetails sd WHERE sd.idFile=e.idFile AND sd.iStreamType=0) hdr
       FROM episode e LEFT JOIN files f ON f.idFile=e.idFile LEFT JOIN path p ON p.idPath=f.idPath""")
    tracks=query_all("""SELECT 'movie' media_type,m.idMovie media_id,sd.strAudioCodec codec,sd.iAudioChannels channels,sd.strAudioLanguage language
       FROM movie m JOIN streamdetails sd ON sd.idFile=m.idFile AND sd.iStreamType=1
       UNION ALL SELECT 'episode',e.idEpisode,sd.strAudioCodec,sd.iAudioChannels,sd.strAudioLanguage
       FROM episode e JOIN streamdetails sd ON sd.idFile=e.idFile AND sd.iStreamType=1""")
    # Cast is read from Kodi actor_link, not guessed from TMDB.
    cast_rows=query_all("""SELECT al.media_type,al.media_id,a.name,al.role,al.cast_order,
      (SELECT art.url FROM art WHERE art.media_type='actor' AND art.media_id=a.actor_id AND art.type IN ('thumb','poster') ORDER BY art.type='thumb' DESC LIMIT 1) photo
      FROM actor_link al JOIN actor a ON a.actor_id=al.actor_id
      WHERE al.media_type IN ('movie','tvshow') ORDER BY al.media_type,al.media_id,al.cast_order""")
    return collections, shows, seasons, episodes, tracks, cast_rows


def write_batches(connection, sql, rows):
    # Bound temporary memory on NAS systems. The caller owns the snapshot transaction.
    statement = text(sql)
    for batch in batched(rows, 500):
        connection.execute(statement, list(batch))


def write_extended_catalog(connection, snapshot):
    collections, shows, seasons, episodes, tracks, cast_rows = snapshot
    casts={}
    for actor in cast_rows:
        key=(actor['media_type'],actor['media_id'])
        if len(casts.setdefault(key,[]))<16:
            casts[key].append({'name':actor['name'],'role':actor['role'],'photo':actor['photo']})
    counts=Counter((x['media_type'],x['media_id']) for x in tracks)
    episode_counts = Counter()
    season_numbers = defaultdict(set)
    heights = {}
    show_codecs = defaultdict(set)
    show_hdr = defaultdict(set)
    for episode in episodes:
        show_id = episode['show_id']
        number = int(episode['season_number'] or 0)
        if number > 0:
            episode_counts[show_id] += 1
            season_numbers[show_id].add(number)
        if episode.get('video_codec'):
            show_codecs[show_id].add(episode['video_codec'])
        if episode.get('hdr'):
            show_hdr[show_id].add(episode['hdr'])
        if episode['height']:
            heights[show_id] = max(heights.get(show_id, 0), episode['height'])

    for table in ('shows','seasons_local','episodes_local','collections_local'):
        connection.execute(text(f'DELETE FROM {table}'))
    write_batches(connection, 'UPDATE movies SET cast_json=:cast WHERE id=:id', (
        {'cast': json.dumps(actors, ensure_ascii=False), 'id': media_id}
        for (kind, media_id), actors in casts.items() if kind == 'movie'
    ))
    write_batches(connection, """INSERT INTO collections_local(id,title,overview,poster,fanart)
        VALUES(:id,:title,:overview,:poster,:fanart)""", collections)
    connection.execute(text("DELETE FROM audio_tracks WHERE source='kodi'"))
    write_batches(connection, """INSERT INTO shows
        (id,title,year,plot,genres,rating,poster,fanart,seasons_count,episodes_count,resolution,
         audio_count,date_added,in_progress,last_played,imdb_id,tmdb_id,age_rating,cast_json,
         video_codec,hdr,original_title,premiered)
        VALUES (:id,:title,:year,:plot,:genres,:rating,:poster,:fanart,:sc,:ec,:resolution,
                0,:date_added,:in_progress,:played,:imdb,:tmdb,:age,:cast,:codec,:hdr,:original,:premiered)""", (
        {**s, 'year':year(s['premiered']), 'sc':len(season_numbers[s['id']]), 'ec':episode_counts[s['id']],
         'resolution':res(heights.get(s['id'])), 'played':s.get('last_played'), 'imdb':s.get('imdb_id'),
         'tmdb':s.get('tmdb_id'), 'age':s.get('age_rating'), 'original':s.get('original_title'),
         'cast':json.dumps(casts.get(('tvshow',s['id']),[]), ensure_ascii=False),
         'codec':', '.join(sorted(show_codecs[s['id']])), 'hdr':', '.join(sorted(show_hdr[s['id']]))}
        for s in shows
    ))
    write_batches(connection, """INSERT INTO seasons_local(id,show_id,number,name,plot,poster)
        VALUES (:id,:show_id,:number,:name,:plot,:poster)""", seasons)
    write_batches(connection, """INSERT INTO episodes_local
        (id,show_id,season_id,season_number,number,title,plot,premiered,rating,thumb,file_path,resolution,
         audio_count,resume_seconds,date_added,runtime_seconds,last_played)
        VALUES (:id,:show_id,:season_id,:sn,:number,:title,:plot,:premiered,:rating,:thumb,:file_path,
                :resolution,:audio_count,:resume_seconds,:date_added,:runtime_seconds,:played)""", (
        {**e, 'sn':int(e['season_number'] or 0), 'number':int(e['number'] or 0), 'resolution':res(e['height']),
         'audio_count':counts[('episode',e['id'])], 'runtime_seconds':episode_runtime_seconds(e.get('kodi_runtime')),
         'played':e.get('last_played')}
        for e in episodes
    ))
    # v1.0: Purge orphaned user metadata after a successful Kodi refresh.
    # Kodi remains authoritative for media existence; preserve manual metadata
    # for items that are still in the current movie/episode/show catalog.
    connection.execute(text("DELETE FROM dubbings WHERE media_type='movie' AND NOT EXISTS (SELECT 1 FROM movies m WHERE m.id=dubbings.media_id)"))
    connection.execute(text("DELETE FROM dubbings WHERE media_type='episode' AND NOT EXISTS (SELECT 1 FROM episodes_local e WHERE e.id=dubbings.media_id)"))
    connection.execute(text("DELETE FROM audio_tracks WHERE media_type='movie' AND NOT EXISTS (SELECT 1 FROM movies m WHERE m.id=audio_tracks.media_id)"))
    connection.execute(text("DELETE FROM audio_tracks WHERE media_type='episode' AND NOT EXISTS (SELECT 1 FROM episodes_local e WHERE e.id=audio_tracks.media_id)"))
    connection.execute(text("DELETE FROM scan_info WHERE media_type='movie' AND NOT EXISTS (SELECT 1 FROM movies m WHERE m.id=scan_info.media_id)"))
    connection.execute(text("DELETE FROM scan_info WHERE media_type='episode' AND NOT EXISTS (SELECT 1 FROM episodes_local e WHERE e.id=scan_info.media_id)"))
    connection.execute(text("DELETE FROM season_dubbings WHERE NOT EXISTS (SELECT 1 FROM shows s WHERE s.id=season_dubbings.show_id) OR NOT EXISTS (SELECT 1 FROM seasons_local s WHERE s.show_id=season_dubbings.show_id AND s.number=season_dubbings.season_number)"))
    connection.execute(text("DELETE FROM season_dubbing_migrations WHERE NOT EXISTS (SELECT 1 FROM shows s WHERE s.id=season_dubbing_migrations.show_id)"))
    for table in ("audio_import_names", "audio_dubbing_overrides"):
        connection.execute(text(f"""DELETE FROM {table} WHERE
            (kind='movies' AND NOT EXISTS (SELECT 1 FROM movies m WHERE m.id={table}.owner))
            OR (kind='series' AND NOT EXISTS (SELECT 1 FROM episodes_local e
                WHERE e.show_id={table}.owner AND COALESCE(e.season_number,0)={table}.season))"""))
    # Episode counts were included in the insert above.
    write_batches(connection, 'UPDATE movies SET audio_count=:n WHERE id=:id', (
        {'n':count, 'id':media_id} for (kind,media_id),count in counts.items() if kind=='movie'
    ))

    def indexed_tracks():
        indexes = Counter()
        for track in tracks:
            key = track['media_type'], track['media_id']
            yield {**track, 'i':indexes[key]}
            indexes[key] += 1

    write_batches(connection, """INSERT OR REPLACE INTO audio_tracks
        (media_type,media_id,track_index,codec,channels,language,source,title)
        VALUES (:media_type,:media_id,:i,:codec,:channels,:language,'kodi',NULL)""", indexed_tracks())
    duplicates.index_table(connection, 'shows')
    return {'shows':len(shows),'seasons':len(seasons),'episodes':len(episodes),'collections':len(collections),'audio_tracks':len(tracks)}

def list_shows(q='',page=1,per_page=50,filters='',year_filter='',genre='',sort='title',desc=False):
    filters=set((filters or '').lower().split(','));clauses=[];args={'limit':per_page,'offset':(page-1)*per_page}
    duplicate_filter = 'duplicates' in filters
    if duplicate_filter:
        clauses.append(duplicates.duplicate_clause('shows'))
    if q:
        clauses.append(title_search_clause('series', q, args))
    if year_filter:
        try:args['year']=int(year_filter);clauses.append('year=:year')
        except (ValueError,TypeError):pass
    if genre:clauses.append("COALESCE(genres,'') LIKE :genre");args['genre']='%'+genre.strip()+'%'
    if '1080p' in filters:clauses.append("resolution='1080p'")
    if '4k' in filters:clauses.append("resolution='4K'")
    if 'lc' in filters:clauses.append("resolution NOT IN ('4K','1080p') AND resolution IS NOT NULL")
    if 'hdr' in filters:clauses.append("LOWER(COALESCE(hdr,'')) LIKE '%hdr%'")
    clauses.extend(video_filter_clauses(filters, args))
    if 'animated' in filters:clauses.append("(LOWER(COALESCE(genres,'')) LIKE '%мульт%' OR LOWER(COALESCE(genres,'')) LIKE '%animation%' OR LOWER(COALESCE(genres,'')) LIKE '%анимац%' OR LOWER(COALESCE(genres,'')) LIKE '%anime%' OR LOWER(COALESCE(genres,'')) LIKE '%аниме%')")
    if 'anime' in filters:clauses.append("(LOWER(COALESCE(genres,'')) LIKE '%anime%' OR LOWER(COALESCE(genres,'')) LIKE '%аниме%')")
    if 'new' in filters:clauses.append("date_added IS NOT NULL AND TRIM(date_added) != ''")
    if 'watching' in filters:clauses.append('in_progress > 0')
    if 'cartoons' in filters:clauses.append("(LOWER(COALESCE(genres,'')) LIKE '%мульт%' OR LOWER(COALESCE(genres,'')) LIKE '%animation%' OR LOWER(COALESCE(genres,'')) LIKE '%анимац%')")
    where='WHERE '+' AND '.join(clauses) if clauses else ''
    # Migrate only shows with legacy episode entries, before taking the page snapshot.
    migrate_pending_season_dubbings()
    order = catalog_order(sort, desc, filters, SHOW_DUB_COUNT)
    with sqlite_engine.connect() as c:
        c.execute(text('BEGIN'))
        scanning = duplicate_filter and duplicates.scan_pending()
        years, genres = catalog_facets(c, "shows")
        total=c.execute(text(f'SELECT COUNT(*) FROM shows {where}'),args).scalar_one()
        if 'new' in filters:
            total=min(total,35)
            args['limit']=max(0,min(per_page,total-(page-1)*per_page))
        rows=[dict(r) for r in c.execute(text(duplicates.page_sql('shows', where, order, duplicate_filter)),args).mappings()]
        ids = {'ids':[show['id'] for show in rows]}
        resolutions = defaultdict(list)
        names = defaultdict(list)
        if rows:
            episodes = text("""SELECT show_id,season_number,resolution,COUNT(*) FROM episodes_local
                WHERE show_id IN :ids AND season_number > 0
                GROUP BY show_id,season_number,resolution""").bindparams(bindparam('ids', expanding=True))
            for show_id, season, quality, count in c.execute(episodes, ids):
                resolutions[show_id].append((season, quality, count))
            dubbings = text("""SELECT show_id,name FROM season_dubbings_visible
                WHERE show_id IN :ids GROUP BY show_id,klm_dub_key(name)
                ORDER BY show_id,MIN(season_number),MIN(position)""").bindparams(bindparam('ids', expanding=True))
            for show_id, name in c.execute(dubbings, ids):
                names[show_id].append(name)
    for show in rows:
        show['resolution_summary'] = summarize_seasons(_season_qualities(resolutions[show['id']])) or show.get('resolution')
        show['dubbing_names'] = names[show['id']]
        show['dubbing_count'] = len(show['dubbing_names'])
    return {'items':rows,'total':total,'page':page,'per_page':per_page,'pages':(total+per_page-1)//per_page,'years':years,'genres':genres,'duplicates_scanning':scanning}

def show_detail(id):
    with sqlite_engine.connect() as c:
        show=c.execute(text('SELECT * FROM shows WHERE id=:id'),{'id':id}).mappings().first()
        if not show:return None
        seasons=[dict(r) for r in c.execute(text('SELECT * FROM seasons_local WHERE show_id=:id ORDER BY number'),{'id':id}).mappings()]
        episodes=[dict(r) for r in c.execute(text('SELECT * FROM episodes_local WHERE show_id=:id ORDER BY season_number,number'),{'id':id}).mappings()]
    migrate_season_dubbings(id)
    with sqlite_engine.connect() as c:
        dub_counts=dict(c.execute(text('SELECT season_number,COUNT(*) FROM season_dubbings_visible WHERE show_id=:id GROUP BY season_number'),{'id':id}).all())
    for e in episodes:e['dubbing_count']=dub_counts.get(e['season_number'],0)
    qualities = season_resolutions((e['season_number'], e['resolution']) for e in episodes)
    return {**dict(show), 'resolution_summary': summarize_seasons(qualities) or show['resolution'],
            'season_resolutions': qualities, 'seasons': seasons, 'episodes': episodes}

def tracks_for(media_type,id):
    with sqlite_engine.connect() as c:
        return [dict(r) for r in c.execute(text('SELECT track_index,codec,channels,language,source,title FROM audio_tracks WHERE media_type=:t AND media_id=:id ORDER BY source DESC,track_index'),{'t':media_type,'id':id}).mappings()]

def audio_dashboard(connection=None):
    if connection is None:
        with sqlite_engine.connect() as db:
            return audio_dashboard(db)
    codecs, langs, channels = Counter(), Counter(), Counter()
    # Keep Unicode case conversion in Python and retain first-seen order for ties.
    for codec, language, channel_count, count in connection.exec_driver_sql("""
        SELECT codec, language, channels, COUNT(*) FROM audio_tracks
        WHERE source='kodi' GROUP BY codec, language, channels ORDER BY MIN(rowid)
    """):
        codecs[(codec or 'Неизвестно').upper()] += count
        langs[(language or 'Неизвестно').lower()] += count
        channels[f'{channel_count} каналов' if channel_count else 'Неизвестно'] += count
    return {
        'audio_codecs': [{'name': k, 'value': v} for k, v in codecs.most_common()],
        'audio_languages': [{'name': k, 'value': v} for k, v in langs.most_common()],
        'audio_channels': [{'name': k, 'value': v} for k, v in channels.most_common()],
        'audio_tracks_total': codecs.total(),
    }


def migrate_pending_season_dubbings():
    with sqlite_engine.connect() as connection:
        legacy_shows = connection.execute(text("""SELECT DISTINCT e.show_id
            FROM dubbings d JOIN episodes_local e ON e.id=d.media_id JOIN shows s ON s.id=e.show_id
            LEFT JOIN season_dubbing_migrations m ON m.show_id=e.show_id
            WHERE d.media_type='episode' AND m.show_id IS NULL AND NOT klm_dub_excluded(d.name)""")).scalars().all()
    for show_id in legacy_shows:
        migrate_season_dubbings(show_id)


def top_dubbings(connection=None):
    if connection is None:
        migrate_pending_season_dubbings()
        with sqlite_engine.connect() as db:
            return top_dubbings(db)
    return {
        kind: [dict(row) for row in connection.execute(text(f"""
            SELECT MIN(d.name) AS name, COUNT(DISTINCT {"COALESCE(media.version_of,media.id)" if kind == "movies" else "media.id"}) AS value
            FROM {view} d JOIN {table} media ON media.id=d.{owner}
            GROUP BY klm_dub_key(d.name)
            ORDER BY value DESC, klm_dub_key(d.name) LIMIT 10
        """)).mappings()]
        for kind, view, table, owner in (
            ("series", "season_dubbings_visible", "shows", "show_id"),
            ("movies", "movie_dubbings_visible", "movies", "media_id"),
        )
    }

COLLECTION_SEARCH = "WHERE instr(klm_casefold(COALESCE(c.title,'')), klm_casefold(:q)) > 0"


def collection_order(sort, desc):
    # The paginated list and both navigation arrows must agree, including ties.
    direction = 'DESC' if desc else 'ASC'
    title = "klm_casefold(COALESCE(c.title,''))"
    if sort == 'count':
        return f"COUNT(m.id) {direction}, {title}, c.id"
    if sort == 'added':
        return f"MAX(m.latest_added) IS NULL, MAX(m.latest_added) {direction}, {title}, c.id"
    return f"{title} {direction}, c.id"


# One representative per film and set. Adding any edition updates the set's date.
def collection_movies(group_movies):
    return f"""(SELECT film.*, grouped.latest_added FROM movies film JOIN (
    SELECT MIN(id) AS representative, MAX(datetime(date_added)) AS latest_added
    FROM movies WHERE set_id IS NOT NULL
    GROUP BY set_id,{duplicates.movie_group_key(group_movies)}
) grouped ON film.id=grouped.representative)"""


def list_collections(q='', page=1, per_page=50, sort='title', desc=False, group_movies=True):
    members = collection_movies(group_movies)
    args={'q':q,'limit':per_page,'offset':(page-1)*per_page}
    where=COLLECTION_SEARCH if q else ''
    with sqlite_engine.connect() as conn:
        total=conn.execute(text(f'SELECT COUNT(*) FROM (SELECT c.id FROM collections_local c JOIN {members} m ON m.set_id=c.id {where} GROUP BY c.id HAVING COUNT(m.id)>=2) x'),args).scalar_one()
        rows=[dict(r) for r in conn.execute(text(f"""SELECT c.*,ce.expected_count,COUNT(m.id) movie_count,
            COALESCE((SELECT poster FROM movies WHERE set_id=c.id AND version_of IS NULL AND poster IS NOT NULL ORDER BY year LIMIT 1),NULL) fallback_poster,
            GROUP_CONCAT(DISTINCT m.resolution) resolutions, GROUP_CONCAT(DISTINCT m.hdr) hdr_values,
            SUM(CASE WHEN m.resolution='4K' THEN 1 ELSE 0 END) count_4k,
            SUM(CASE WHEN m.resolution='1080p' THEN 1 ELSE 0 END) count_1080p,
            SUM(CASE WHEN m.resolution IS NULL OR m.resolution NOT IN ('4K','1080p') THEN 1 ELSE 0 END) low_quality_count
            FROM collections_local c LEFT JOIN collection_expectations ce ON ce.collection_id=c.id LEFT JOIN {members} m ON m.set_id=c.id {where}
            GROUP BY c.id HAVING COUNT(m.id)>=2 ORDER BY {collection_order(sort, desc)} LIMIT :limit OFFSET :offset"""),args).mappings()]
    for r in rows:r['poster']=r['poster'] or r.pop('fallback_poster')

    return {'items':rows,'total':total,'page':page,'per_page':per_page,'pages':(total+per_page-1)//per_page}

def collection_detail(id, q='', sort='title', desc=False, group_movies=True):
    members = collection_movies(group_movies)
    where=COLLECTION_SEARCH if q else ''
    with sqlite_engine.connect() as conn:
        c=conn.execute(text('SELECT * FROM collections_local WHERE id=:id'),{'id':id}).mappings().first()
        if not c:return None
        movies=[dict(r) for r in conn.execute(text(f"""SELECT m.*,
            (SELECT COUNT(*) FROM movie_dubbings_visible d WHERE d.media_id=m.id) AS dubbing_count
            FROM {members} m WHERE m.set_id=:id AND m.version_of IS NULL ORDER BY m.year,m.title COLLATE NOCASE"""),{'id':id}).mappings()]
        if not group_movies:
            duplicates.use_kodi_counts(conn, movies)
        expected=conn.execute(text('SELECT expected_count FROM collection_expectations WHERE collection_id=:id'),{'id':id}).scalar()
        neighbors=conn.execute(text(f"""
            SELECT previous_id, next_id FROM (
                SELECT c.id, LAG(c.id) OVER collection_order AS previous_id,
                    LEAD(c.id) OVER collection_order AS next_id
                FROM collections_local c JOIN {members} m ON m.set_id=c.id {where}
                GROUP BY c.id HAVING COUNT(m.id)>=2
                WINDOW collection_order AS (ORDER BY {collection_order(sort, desc)})
            ) WHERE id=:id
        """), {'id':id,'q':q}).mappings().first()
    return {**dict(c),'movies':movies,'movie_count':len(movies),'expected_count':expected,
            'previous_id':neighbors['previous_id'] if neighbors else None,
            'next_id':neighbors['next_id'] if neighbors else None}


def set_collection_expected_count(id:int, expected_count:int|None):
    # Do not modify Kodi's source-of-truth; user metadata survives catalog synchronization.
    with sqlite_engine.begin() as conn:
        exists=conn.execute(text('SELECT 1 FROM collections_local WHERE id=:id'),{'id':id}).first()
        if not exists:return None
        if expected_count is None:
            conn.execute(text('DELETE FROM collection_expectations WHERE collection_id=:id'),{'id':id})
        else:
            if expected_count<1 or expected_count>10000:raise ValueError('Недопустимое количество фильмов')
            conn.execute(text('INSERT INTO collection_expectations(collection_id,expected_count) VALUES(:id,:n) ON CONFLICT(collection_id) DO UPDATE SET expected_count=excluded.expected_count'),{'id':id,'n':expected_count})
    return {'collection_id':id,'expected_count':expected_count}



def migrate_season_dubbings(show_id:int):
    """One-time, lossless migration: use the most common episode dubbing lineup per season.

    Legacy episode records are retained for rollback, but no longer displayed/edited.
    """
    check = text('SELECT 1 FROM season_dubbing_migrations WHERE show_id=:sid')
    params = {'sid':show_id}
    with sqlite_engine.connect() as c:
        if c.execute(check, params).first():
            return
    with sqlite_engine.begin() as c:
        c.exec_driver_sql("BEGIN IMMEDIATE")
        if c.execute(check, params).first():
            return
        rows=c.execute(text("""SELECT e.season_number,e.id episode_id,d.name,d.id dubbing_id
            FROM episodes_local e LEFT JOIN dubbings d ON d.media_type='episode' AND d.media_id=e.id AND NOT klm_dub_excluded(d.name)
            WHERE e.show_id=:sid ORDER BY e.season_number,e.number,e.id,d.id"""),{'sid':show_id}).mappings().all()
        episode_lists={}
        for r in rows:
            key=(int(r['season_number']),int(r['episode_id']))
            episode_lists.setdefault(key,[])
            if r['name'] is not None:episode_lists[key].append(r['name'])
        season_lists={}
        for (season,episode),names in episode_lists.items():
            if names:season_lists.setdefault(season,[]).append(tuple(names))
        for season,lineups in season_lists.items():
            # most frequent lineup; on ties, first episode's lineup wins
            lineup=Counter(lineups).most_common(1)[0][0]
            existing=c.execute(text('SELECT 1 FROM season_dubbings WHERE show_id=:sid AND season_number=:sn LIMIT 1'),{'sid':show_id,'sn':season}).first()
            if not existing:
                for i,name in enumerate(lineup):
                    c.execute(text('INSERT INTO season_dubbings(show_id,season_number,name,position) VALUES (:sid,:sn,:name,:pos)'),{'sid':show_id,'sn':season,'name':name,'pos':i})
        c.execute(text('INSERT INTO season_dubbing_migrations(show_id) VALUES (:sid)'),{'sid':show_id})

def season_dubbings_for_show(show_id:int):
    migrate_season_dubbings(show_id)
    with sqlite_engine.connect() as c:
        return [row for row, _ in ordered_dubbings(c, 'show', show_id)]

MOVIE_DUBBING_ORDER = {kind: index for index, kind in enumerate(DUBBING_TYPES)}


def ordered_dubbings(connection, media_type, media_id):
    params = {"media_type": media_type, "id": media_id}
    if media_type == "movie":
        rows = connection.execute(text("""SELECT * FROM movie_dubbings_visible
            WHERE media_id=:id ORDER BY source='file',id"""), params).mappings()
        movies = sorted(map(dict, rows), key=lambda row: MOVIE_DUBBING_ORDER.get(row["dubbing_type"], len(DUBBING_TYPES)))
        keyed = [(row, f"manual:{row['id']}" if row["source"] == "manual" else f"file:{row['name_key']}")
                 for row in movies]
        for row in movies:
            row.pop("name_key")
    else:
        rows = connection.execute(text("""SELECT * FROM season_dubbings_visible
            WHERE show_id=:id ORDER BY season_number,position,id"""), params).mappings()
        occurrences = Counter()
        keyed = []
        for row in rows:
            label = name_key(row["name"])
            occurrence = (row["season_number"], label)
            keyed.append((dict(row), f"{occurrences[occurrence]}:{label}"))
            occurrences[occurrence] += 1
    order = dict(connection.execute(text("""SELECT track_key,position FROM dubbing_order
        WHERE media_type=:media_type AND media_id=:id"""), params).all())
    keyed.sort(key=lambda item: (item[0].get("season_number", 0), order.get(item[1], len(order))))
    if order and media_type == "show":
        positions = Counter()
        for row, _ in keyed:
            season = row["season_number"]
            row["position"] = positions[season]
            positions[season] += 1
    return keyed


def reorder_dubbings(media_id, ids, season_number=None):
    media_type = "movie" if season_number is None else "show"
    if media_type == "show":
        migrate_season_dubbings(media_id)
    with sqlite_engine.begin() as connection:
        connection.exec_driver_sql("BEGIN IMMEDIATE")
        entries = ordered_dubbings(connection, media_type, media_id)
        scope = {row["id"]: key for row, key in entries
                 if season_number is None or row["season_number"] == season_number}
        if len(ids) != len(scope) or set(ids) != scope.keys():
            raise ValueError("Список озвучек изменился. Откройте редактирование заново.")
        all_keys = dict.fromkeys(key for _, key in entries)
        # Replace only the slots occupied by tracks from this season.
        rank = dict(connection.execute(text("""SELECT track_key,position FROM dubbing_order
            WHERE media_type=:media_type AND media_id=:id"""),
                                       {"media_type": media_type, "id": media_id}).all())
        keys = sorted(all_keys, key=lambda key: rank.get(key, len(rank)))
        scope_keys = set(scope.values())
        moved = iter(scope[track_id] for track_id in ids)
        params = {"media_type": media_type, "id": media_id}
        connection.execute(text("DELETE FROM dubbing_order WHERE media_type=:media_type AND media_id=:id"), params)
        connection.execute(text("""INSERT INTO dubbing_order(media_type,media_id,track_key,position)
            VALUES(:media_type,:id,:key,:position)"""),
                           [dict(params, key=next(moved) if key in scope_keys else key, position=index)
                            for index, key in enumerate(keys)])
        return [row for row, _ in ordered_dubbings(connection, media_type, media_id)]


def validate_dubbing(name, dubbing_type=None):
    if excluded_dubbing_name(name):
        raise ValueError('Оригинальные дорожки, дорожки с китайским языком и комментарии исключаются из озвучек.')
    if dubbing_type is not None and dubbing_type not in DUBBING_TYPES:
        raise ValueError('Недопустимый тип озвучки')

def save_season_dubbings(show_id:int,season_number:int,entries:list,*,replace_all=False,expected_ids=None):
    migrate_season_dubbings(show_id)
    by_name={}
    for entry in entries:
        if isinstance(entry,str): entry={'name':entry,'dubbing_type':None}
        if not isinstance(entry,dict): raise ValueError('Некорректная озвучка')
        name=str(entry.get('name') or '').strip()
        dubbing_type=entry.get('dubbing_type') or None
        if not name: continue
        if len(name)>200: raise ValueError('Название озвучки слишком длинное')
        validate_dubbing(name,dubbing_type)
        key = name_key(name)
        entry_id = entry.get("id")
        previous = by_name.get(key)
        if previous is None or (entry_id is not None and entry_id > 0 and (previous[0] or 0) <= 0):
            by_name[key] = (entry_id,name,dubbing_type)
    cleaned = list(by_name.values())
    if len(cleaned)>100: raise ValueError('Не более 100 озвучек на сезон')
    with sqlite_engine.begin() as c:
        c.exec_driver_sql("BEGIN IMMEDIATE")
        exists=c.execute(text('SELECT 1 FROM episodes_local WHERE show_id=:sid AND season_number=:sn LIMIT 1'),{'sid':show_id,'sn':season_number}).first()
        if not exists:raise LookupError('Сезон не найден')
        scope = {"kind": "series", "owner": show_id, "season": season_number}
        current = {row["id"]: row for row, _ in ordered_dubbings(c, "show", show_id)
                   if row["season_number"] == season_number}
        if replace_all and (expected_ids is not None and set(expected_ids) != current.keys()
                            or any(i is not None and i not in current for i, _, _ in cleaned)):
            raise ValueError("Список озвучек изменился. Откройте редактирование заново.")
        if replace_all:
            kept = {i for i, _, _ in cleaned}
            for i, row in current.items():
                if i not in kept and name_key(row["name"]) not in by_name:
                    hide_file_dubbings(c, scope, row["name"])
            to_delete = set(i for i in current if i > 0) - kept
            for i in to_delete:
                c.execute(text("DELETE FROM season_dubbings WHERE id=:id"), {"id": i})
        else:
            c.execute(text("""DELETE FROM season_dubbings WHERE show_id=:owner AND season_number=:season
                AND NOT klm_dub_excluded(name)"""), scope)
        for pos,(i,name,dubbing_type) in enumerate(cleaned):
            params = dict(scope, id=i, name=name, pos=pos, type=dubbing_type)
            if replace_all and i is not None:
                row = current[i]
                if i < 0:
                    if (name, dubbing_type) != (row["name"], row["dubbing_type"]):
                        edit_file_dubbing(c, scope, -i, row["name"], name, dubbing_type)
                else:
                    if name_key(row["name"]) not in by_name:
                        hide_file_dubbings(c, scope, row["name"])
                    c.execute(text("""UPDATE season_dubbings SET name=:name,position=:pos,dubbing_type=:type
                        WHERE id=:id"""), params)
            else:
                c.execute(text("""INSERT INTO season_dubbings(show_id,season_number,name,position,dubbing_type)
                    VALUES (:owner,:season,:name,:pos,:type)"""), params)
    return {'items':season_dubbings_for_show(show_id)}

def related_shows(show_id:int,limit:int=12):
    """Similar shows by overlapping Kodi genres, excluding the current show."""
    with sqlite_engine.connect() as c:
        current=c.execute(text('SELECT genres FROM shows WHERE id=:id'),{'id':show_id}).mappings().first()
        if not current:return []
        tokens={g.strip().casefold() for g in (current['genres'] or '').split(',') if g.strip()}
        if not tokens:return []
        candidates=[dict(r) for r in c.execute(text('SELECT id,title,year,poster,rating,genres,resolution FROM shows WHERE id!=:id'),{'id':show_id}).mappings()]
    def score(item):
        other={g.strip().casefold() for g in (item['genres'] or '').split(',') if g.strip()}
        return len(tokens & other)
    return sorted((item for item in candidates if score(item)>0),key=lambda item:(-score(item),-(item.get('rating') or 0),item.get('title') or ''))[:limit]

def dubbings_for(media_type, media_id):
    with sqlite_engine.connect() as c:
        if media_type == 'movie':
            return [row for row, _ in ordered_dubbings(c, 'movie', media_id)]
        return [dict(row) for row in c.execute(text("""SELECT id,media_type,media_id,name FROM dubbings
            WHERE media_type=:t AND media_id=:id AND NOT klm_dub_excluded(name) ORDER BY id"""),{'t':media_type,'id':media_id}).mappings()]

def add_dubbing(media_type,media_id,name,dubbing_type=None):
    name=(name or '').strip()
    if not name or len(name)>200:raise ValueError('Укажи название озвучки (до 200 символов)')
    validate_dubbing(name,dubbing_type)
    table='movies' if media_type=='movie' else 'episodes_local'
    with sqlite_engine.begin() as c:
        c.exec_driver_sql("BEGIN IMMEDIATE")
        if not c.execute(text(f'SELECT id FROM {table} WHERE id=:id'),{'id':media_id}).first():raise LookupError('Медиафайл не найден')
        params = {'t':media_type,'id':media_id,'name':name,'type':dubbing_type}
        c.execute(text("""INSERT INTO dubbings(media_type,media_id,name,dubbing_type)
            SELECT :t,:id,:name,:type WHERE NOT EXISTS (SELECT 1 FROM dubbings WHERE media_type=:t
                  AND media_id=:id AND klm_dub_key(name)=klm_dub_key(:name))"""), params)
    return dubbings_for(media_type,media_id)


def put_file_override(connection, scope, key, name, dubbing_type):
    connection.execute(text("""INSERT INTO audio_dubbing_overrides(kind,owner,season,name_key,name,dubbing_type)
        VALUES(:kind,:owner,:season,:key,:name,:type) ON CONFLICT(kind,owner,season,name_key)
        DO UPDATE SET name=excluded.name,dubbing_type=excluded.dubbing_type"""),
                       dict(scope, key=key, name=name, type=dubbing_type))


def hide_file_dubbings(connection, scope, name):
    raw_keys = connection.execute(text("""SELECT name_key FROM audio_import_display
        WHERE kind=:kind AND owner=:owner AND season=:season AND klm_dub_key(name)=:key"""),
                                  dict(scope, key=name_key(name))).scalars().all()
    for key in raw_keys:
        put_file_override(connection, scope, key, None, None)


def edit_file_dubbing(connection, scope, import_id, old_name, name, dubbing_type):
    key = connection.execute(text("SELECT name_key FROM audio_import_names WHERE id=:id"),
                             {"id": import_id}).scalar_one()
    if name_key(old_name) != name_key(name):
        hide_file_dubbings(connection, scope, old_name)
    put_file_override(connection, scope, key, name, dubbing_type)


def movie_file_dubbing(connection, dubbing_id, media_id):
    row = connection.execute(text("""SELECT owner,name,dubbing_type FROM audio_import_display
        WHERE kind='movies' AND id=:id AND (:owner IS NULL OR owner=:owner)"""),
                             {"id": -dubbing_id, "owner": media_id}).mappings().first()
    if not row:
        raise LookupError('Запись не найдена')
    return row, {"kind": "movies", "owner": row["owner"], "season": -1}


def update_dubbing(dubbing_id,name,dubbing_type=None,*,set_type=False,media_id=None):
    name=(name or '').strip()
    if not name or len(name)>200:raise ValueError('Укажи название озвучки (до 200 символов)')
    validate_dubbing(name,dubbing_type)
    with sqlite_engine.begin() as c:
        c.exec_driver_sql("BEGIN IMMEDIATE")
        if dubbing_id < 0:
            row, scope = movie_file_dubbing(c, dubbing_id, media_id)
            edit_file_dubbing(c, scope, -dubbing_id, row["name"], name,
                              dubbing_type if set_type else row["dubbing_type"])
            return
        entry = c.execute(text("SELECT * FROM dubbings WHERE id=:id"), {"id": dubbing_id}).mappings().first()
        if not entry:
            raise LookupError('Запись не найдена')
        if name_key(entry["name"]) != name_key(name):
            duplicate = c.execute(text("""SELECT 1 FROM dubbings WHERE media_type=:media_type AND media_id=:media_id
                AND klm_dub_key(name)=:key"""), dict(entry, key=name_key(name))).first()
            if entry["media_type"] == "movie":
                hide_file_dubbings(c, {"kind":"movies", "owner":entry["media_id"], "season":-1}, entry["name"])
            if duplicate:
                c.execute(text("DELETE FROM dubbings WHERE id=:id"), {"id": dubbing_id})
                return
        result=c.execute(text('UPDATE dubbings SET name=:name,dubbing_type=CASE WHEN :set_type THEN :type ELSE dubbing_type END WHERE id=:id'),
                         {'id':dubbing_id,'name':name,'type':dubbing_type,'set_type':set_type})
        if not result.rowcount:raise LookupError('Запись не найдена')

def delete_dubbing(dubbing_id,*,media_id=None):
    with sqlite_engine.begin() as c:
        c.exec_driver_sql("BEGIN IMMEDIATE")
        if dubbing_id < 0:
            row, scope = movie_file_dubbing(c, dubbing_id, media_id)
            hide_file_dubbings(c, scope, row["name"])
            return
        row = c.execute(text("SELECT media_id,name FROM dubbings WHERE id=:id AND media_type='movie'"),
                        {"id": dubbing_id}).mappings().first()
        if row:
            hide_file_dubbings(c, {"kind":"movies", "owner":row["media_id"], "season":-1}, row["name"])
        result=c.execute(text('DELETE FROM dubbings WHERE id=:id'),{'id':dubbing_id})
        if not result.rowcount:raise LookupError('Запись не найдена')

def show_dubbings(show_id):
    with sqlite_engine.connect() as c:
        return [dict(r) for r in c.execute(text("""SELECT e.id episode_id,e.season_number,e.number episode_number,e.title episode_title,d.id id,d.name name
            FROM episodes_local e LEFT JOIN dubbings d ON d.media_type='episode' AND d.media_id=e.id AND NOT klm_dub_excluded(d.name)
            WHERE e.show_id=:id ORDER BY e.season_number,e.number,d.id"""),{'id':show_id}).mappings()]


def apply_dubbings_to_all_episodes(show_id:int, source_episode_id:int, names:list[str]):
    """Atomically replace manually maintained dubbings on every episode of a show."""
    names=[x.strip() for x in names]
    if not names or len(names)>100 or any(not x or len(x)>200 for x in names):
        raise ValueError('Укажи от 1 до 100 непустых названий озвучек (до 200 символов)')
    if len(set(x.casefold() for x in names))!=len(names):
        raise ValueError('Названия озвучек не должны повторяться')
    for name in names:
        validate_dubbing(name)
    with sqlite_engine.begin() as c:
        source=c.execute(text('SELECT id FROM episodes_local WHERE id=:eid AND show_id=:sid'),{'eid':source_episode_id,'sid':show_id}).first()
        if not source:raise LookupError('Исходная серия не найдена в этом сериале')
        episode_ids=[r[0] for r in c.execute(text('SELECT id FROM episodes_local WHERE show_id=:sid ORDER BY season_number,number,id'),{'sid':show_id})]
        for eid in episode_ids:
            c.execute(text("DELETE FROM dubbings WHERE media_type='episode' AND media_id=:eid"),{'eid':eid})
            for name in names:
                c.execute(text("INSERT INTO dubbings(media_type,media_id,name) VALUES('episode',:eid,:name)"),{'eid':eid,'name':name})
    return {'ok':True,'episodes_updated':len(episode_ids),'dubbings_per_episode':len(names)}
