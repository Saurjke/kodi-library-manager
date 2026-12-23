import logging
import re

from app.services.analytics_helpers import rating_group_index
from app.services.hdr_analytics import hdr_bucket
from app.services.replacements import replacement_candidates
from app.repositories.kodi_repository import KodiRepository
from app.db.kodi import KodiUnavailable
from app.db.sqlite import sqlite_engine
from app.services import duplicates
from app.services.catalog_filters import MOVIE_DUB_COUNT, VIDEO_CODEC_LABELS, canonical_video_codec, catalog_facets, catalog_order, video_filter_clauses
from app.services.english_titles import title_search_clause
from sqlalchemy import bindparam, text
from datetime import datetime, timezone

logger = logging.getLogger("uvicorn.error")

def move_version_metadata(c, rows):
    """Keep local edits with their physical file if Kodi switches the default edition."""
    files = {r['kodi_file_id']: r.get('local_id', r['idMovie']) for r in rows if r.get('kodi_file_id')}
    paths = {(r.get('strPath') or '') + r['strFilename']: r.get('local_id', r['idMovie'])
             for r in rows if r.get('version_count', 1) > 1 and r.get('strFilename')}
    changes = []
    previous = c.execute(text('SELECT id,kodi_file_id,file_path,version_count FROM movies'))
    for old, file_id, path, count in previous:
        # Older KLM snapshots have only the path, including any previous default.
        if count == 1 and path not in paths:
            continue
        new = files.get(file_id) if file_id else paths.get(path)
        if new is not None and new != old:
            changes.append({'old':old, 'new':new})
    if not changes:
        return
    # Stage keys first so exchanging the two files cannot violate unique indexes.
    for table, field, scope in (
        ('dubbings','media_id',"media_type='movie'"),
        ('dubbing_order','media_id',"media_type='movie'"),
        ('scan_info','media_id',"media_type='movie'"),
        ('audio_tracks','media_id',"media_type='movie' AND source<>'kodi'"),
        ('audio_import_names','owner',"kind='movies'"),
        ('audio_dubbing_overrides','owner',"kind='movies'"),
        ('audio_applied_file_stamps','file_id',"kind='movies'"),
    ):
        c.execute(text(f'UPDATE {table} SET {field}=-:old WHERE {scope} AND {field}=:old'), changes)
        # A removed default may still own the destination key. Its file-specific
        # records must not leak into the surviving edition when Kodi promotes it.
        c.execute(text(f'DELETE FROM {table} WHERE {scope} AND {field}=:new'), changes)
        c.execute(text(f'UPDATE {table} SET {field}=:new WHERE {scope} AND {field}=-:old'), changes)


class SystemService:
    def __init__(self): self.kodi = KodiRepository()
    def kodi_status(self, include_library=False):
        try:
            if include_library:
                info = self.kodi.library_counts(include_database_info=True)
                library = {field: info[field] for field in ("movies", "shows", "episodes")}
                return {
                    "connected": True, "database": info["database_name"],
                    "mariadb_version": info["mariadb_version"], "movie_count": library["movies"],
                    "library": library, "error": None,
                }
            info=self.kodi.database_info()
            return {"connected":True, **info, "movie_count":self.kodi.movie_count(), "error":None}
        except KodiUnavailable:
            error = "kodi_not_configured"
        except Exception:
            error = "kodi_unavailable"
        return {"connected":False,"database":None,"mariadb_version":None,"movie_count":None,"error":error}
    def sync_status(self, include_overview=False):
        with sqlite_engine.connect() as c:
            c.exec_driver_sql("BEGIN")
            row=c.execute(text("SELECT source_db, source_count, synced_at FROM sync_state WHERE id=1")).mappings().first()
            if include_overview:
                overview = c.execute(text("""SELECT
                    COUNT(*) AS cached_movies,
                    COUNT(CASE WHEN play_count > 0 THEN 1 END) AS watched,
                    COUNT(*) - COUNT(CASE WHEN play_count > 0 THEN 1 END) AS unwatched,
                    COUNT(CASE WHEN set_id > 0 THEN 1 END) AS movies_in_collections,
                    COUNT(*) - COUNT(CASE WHEN set_id > 0 THEN 1 END) AS movies_without_collections,
                    (SELECT COUNT(*) FROM shows) AS cached_shows,
                    (SELECT COUNT(*) FROM episodes_local) AS cached_episodes,
                    (SELECT COUNT(*) FROM audio_tracks WHERE source='kodi') AS audio_tracks_total
                    FROM movies WHERE version_of IS NULL""")).mappings().one()
                count = overview["cached_movies"]
            else:
                count = c.execute(text("SELECT COUNT(*) FROM movies WHERE version_of IS NULL")).scalar_one()
        status = {"synced":bool(row),"local_count":count,"last_sync":row['synced_at'] if row else None,"source_db":row['source_db'] if row else None}
        if include_overview:
            status.update(overview=dict(overview), source_count=row["source_count"] if row else None)
        return status
    def sync(self):
        from app.services.catalog_v4 import read_extended_catalog, write_extended_catalog, write_batches

        info=self.kodi.database_info(); rows=self.kodi.fetch_movies()
        # Explicit tags / video editions enrich the local snapshot. An optional
        # metadata query must never block the primary movie synchronization.
        try:
            open_matte_ids=self.kodi.fetch_open_matte_movie_ids()
        except Exception:
            open_matte_ids=set()
        extended_catalog = read_extended_catalog()
        source_count = sum(r.get('version_of') is None for r in rows)
        for row in rows:
            extended_catalog[4].extend(row.get('version_tracks', ()))
        with sqlite_engine.begin() as c:
            now = datetime.now(timezone.utc).isoformat()
            c.execute(text("BEGIN IMMEDIATE"))
            move_version_metadata(c, rows)
            c.execute(text("DELETE FROM movies"))
            def movie_values(row):
                height = row.get('video_height') or 0
                resolution = '4K' if height >= 2160 else '1080p' if height >= 1080 else f'{height}p' if height else None
                try:
                    year = int(str(row.get('premiered') or '')[:4])
                except ValueError:
                    year = None
                fields = ('title','plot','premiered','runtime','genres','rating','votes','poster','fanart',
                          'video_codec','hdr','imdb_id','tmdb_id','set_id','resume_seconds','last_played',
                          'hdr_detail','age_rating','original_title')
                return {
                    **{field:row.get(field) for field in fields},
                    'id':row.get('local_id',row['idMovie']), 'year':year,
                    'kodi_file_id':row.get('kodi_file_id'), 'version_of':row.get('version_of'),
                    'version_name':row.get('version_name'), 'version_count':row.get('version_count',1), 'resolution':resolution, 'synced_at':now,
                    'file_path':(row.get('strPath') or '') + (row.get('strFilename') or ''),
                    'date_added':row.get('dateAdded'), 'play_count':row.get('playCount'),
                    'open_matte':int(row['idMovie'] in open_matte_ids if row.get('version_of') is None
                                     else bool(re.search(r'open[ ._-]*matte', row.get('version_name') or '', re.I))),
                }

            write_batches(c, """INSERT INTO movies
                (id,title,year,plot,premiered,runtime,genres,rating,votes,poster,fanart,resolution,
                 video_codec,hdr,file_path,date_added,play_count,imdb_id,tmdb_id,synced_at,set_id,
                 resume_seconds,last_played,hdr_detail,age_rating,original_title,open_matte,
                 kodi_file_id,version_of,version_name,version_count)
                VALUES (:id,:title,:year,:plot,:premiered,:runtime,:genres,:rating,:votes,:poster,:fanart,:resolution,
                 :video_codec,:hdr,:file_path,:date_added,:play_count,:imdb_id,:tmdb_id,:synced_at,:set_id,
                 :resume_seconds,:last_played,:hdr_detail,:age_rating,:original_title,:open_matte,
                 :kodi_file_id,:version_of,:version_name,:version_count)""",
                (movie_values(row) for row in rows))
            extra = write_extended_catalog(c, extended_catalog)
            if source_count != len(rows):
                c.execute(text("""UPDATE movies AS edition SET cast_json=(
                    SELECT main.cast_json FROM movies main WHERE main.id=edition.version_of)
                    WHERE version_of IS NOT NULL"""))
            duplicates.index_table(c, 'movies')
            c.execute(text("INSERT OR REPLACE INTO sync_state(id,source_db,source_count,synced_at) VALUES(1,:db,:n,:t)"),{"db":info['database'],"n":source_count,"t":now})
        try:
            duplicates.schedule_scan()
        except RuntimeError:
            logger.exception("Could not start the poster scan after synchronization")
        return {"extended":extra,"success":True,"synced_count":source_count,"database":info['database'],"synced_at":now}
    def list_movies(self,q=None,page=1,per_page=50,sort='title',filters=None,collection_id=None,year='',genre='',desc=False,group_movies=True):
        group_key = duplicates.movie_group_key(group_movies)
        params={}
        conditions=[]
        if q:
            conditions.append(title_search_clause('movie', q, params))
        if year and str(year).isdigit():
            conditions.append('year = :year')
            params['year'] = int(year)
        elif period := re.fullmatch(r'([0-9]{3}0)-([0-9]{3}9)', str(year)):
            start, end = map(int, period.groups())
            if end == start + 9:
                conditions.append('year BETWEEN :start_year AND :end_year')
                params.update(start_year=start, end_year=end)
        if genre: conditions.append('genres LIKE :genre'); params['genre']='%'+genre+'%'
        filters=set((filters or '').lower().split(',')) - {''}
        duplicate_filter = 'duplicates' in filters
        if duplicate_filter:
            conditions.append(duplicates.duplicate_clause('movies'))
        elif 'versions' in filters:
            conditions.append('version_count > 1' if group_movies else
                              '(version_of IS NOT NULL OR id IN (SELECT version_of FROM movies WHERE version_of IS NOT NULL))')
        if '1080p' in filters: conditions.append("resolution = '1080p'")
        if 'lc' in filters: conditions.append("resolution NOT IN ('4K','1080p') AND resolution IS NOT NULL")
        if '4k' in filters: conditions.append("resolution = '4K'")
        if 'hdr' in filters: conditions.append("(LOWER(COALESCE(hdr,'')) LIKE '%hdr%' OR LOWER(COALESCE(hdr,'')) LIKE '%hlg%')")
        conditions.extend(video_filter_clauses(filters, params))
        if 'anime' in filters: conditions.append("(LOWER(COALESCE(genres,'')) LIKE '%аниме%' OR LOWER(COALESCE(genres,'')) LIKE '%anime%')")
        # Smart lists select titles. In Duplicates, include their other files too,
        # even if only one file has a resume point or a recent date.
        smart_date = None
        if 'new' in filters or 'watching' in filters:
            watching = 'watching' in filters
            smart_date = 'last_played' if watching else 'date_added'
            eligible = ("COALESCE(resume_seconds,0)>0 AND COALESCE(play_count,0)=0" if watching
                        else "date_added IS NOT NULL AND TRIM(date_added) != ''")
            if duplicate_filter:
                recent = "" if watching else "ORDER BY MAX(datetime(date_added)) DESC, MAX(id) DESC LIMIT 35"
                conditions.append(f"""{group_key} IN (
                    SELECT {group_key} FROM movies WHERE {eligible}
                    GROUP BY {group_key} {recent})""")
            else:
                conditions.append(eligible)
        if 'cartoons' in filters: conditions.append("(LOWER(COALESCE(genres,'')) LIKE '%мульт%' OR LOWER(COALESCE(genres,'')) LIKE '%animation%' OR LOWER(COALESCE(genres,'')) LIKE '%анимац%')")
        if 'collection' in filters: conditions.append('set_id IS NOT NULL AND set_id>0')
        if collection_id is not None:
            conditions.append('set_id = :collection_id')
            params['collection_id'] = collection_id
        where = 'WHERE ' + ' AND '.join(conditions) if conditions else ''

        if not duplicate_filter:
            # Filter actual files first. Prefer the default when several versions match.
            if smart_date:
                # The last added / played file may not be the default in Kodi.
                where = f"""WHERE id IN (SELECT id FROM (
                    SELECT id,ROW_NUMBER() OVER (PARTITION BY {group_key}
                        ORDER BY datetime({smart_date}) DESC,id) AS pos FROM movies {where}
                ) WHERE pos=1)"""
            elif conditions:
                where = f"WHERE id IN (SELECT MIN(id) FROM movies {where} GROUP BY {group_key})"
            else:
                where = "WHERE version_of IS NULL"
                if group_movies:
                    where += " AND (edition_group IS NULL OR edition_group=id)"
        order = catalog_order(sort, desc, filters, MOVIE_DUB_COUNT)
        with sqlite_engine.connect() as c:
            c.execute(text('BEGIN'))
            scanning = duplicate_filter and duplicates.scan_pending()
            years, genres = catalog_facets(c, "movies")
            total=c.execute(text(f"SELECT COUNT(*) FROM movies {where}"),params).scalar_one()
            if 'new' in filters and not duplicate_filter: total=min(total,35)
            items=[dict(x) for x in c.execute(text(duplicates.page_sql('movies', where, order, duplicate_filter)),{**params,'limit':max(0,min(per_page,total-(page-1)*per_page)),'offset':(page-1)*per_page}).mappings()]
            if not group_movies:
                duplicates.use_kodi_counts(c, items)
            if items:
                counts = text("""SELECT media_id,COUNT(*) FROM movie_dubbings_visible
                    WHERE media_id IN :ids GROUP BY media_id""").bindparams(bindparam('ids', expanding=True))
                by_movie = dict(c.execute(counts, {'ids':[item['id'] for item in items]}).all())
                for item in items:
                    item['dubbing_count'] = by_movie.get(item['id'], 0)
        return {"items":items,"total":total,"page":page,"per_page":per_page,"pages":(total+per_page-1)//per_page,
                "duplicates_scanning":scanning,"years":years,"genres":genres}
    def related_movies(self,movie_id,limit=12,group_movies=True):
        group_key = duplicates.movie_group_key(group_movies)
        representative = 'AND (edition_group IS NULL OR edition_group=id)' if group_movies else ''
        with sqlite_engine.connect() as c:
            current=c.execute(text(f'SELECT {group_key} AS id,set_id,genres FROM movies WHERE id=:id'),{'id':movie_id}).mappings().first()
            if not current:return []
            genres=[g.strip().lower() for g in (current['genres'] or '').replace('/',',').split(',') if g.strip()]
            candidates=[dict(x) for x in c.execute(text(f'SELECT id,title,year,poster,rating,genres,set_id,version_count,edition_group FROM movies WHERE version_of IS NULL {representative} AND id!=:id'),{'id':current['id']}).mappings()]
            if not group_movies:
                duplicates.use_kodi_counts(c, candidates)
        def score(m):
            shared=sum(1 for g in genres if g in (m.get('genres') or '').lower())
            same_set=bool(current['set_id'] and m.get('set_id')==current['set_id'])
            return (100 if same_set else 0)+shared*10
        ranked=sorted((m for m in candidates if score(m)>0),key=lambda m:(-score(m),-(m.get('rating') or 0),m.get('title') or ''))
        return ranked[:limit]

    def movie_detail(self,movie_id,group_movies=True):
        with sqlite_engine.connect() as c:
            c.execute(text('BEGIN'))
            row=c.execute(text("SELECT * FROM movies WHERE id=:id"),{"id":movie_id}).mappings().first()
            if not row:
                return None
            detail = dict(row)
            if not group_movies:
                duplicates.use_kodi_counts(c, [detail])
            if detail['version_count'] > 1:
                detail['versions'] = [dict(item) for item in c.execute(text("""
                    SELECT id,version_name,version_of,kodi_file_id,file_path,poster,resolution,video_codec,
                           hdr,hdr_detail,runtime,audio_count,open_matte,resume_seconds,play_count
                    FROM movies WHERE (:group_movies AND edition_group=:main) OR id=:main OR version_of=:main
                    ORDER BY version_of, id
                """), {'group_movies':group_movies, 'main':detail['edition_group'] or row['version_of'] or movie_id}).mappings()]
            return detail

    def dashboard(self, include_live=True):
        from collections import Counter
        from datetime import datetime
        from app.services.catalog_v4 import audio_dashboard, migrate_pending_season_dubbings, top_dubbings
        live = None
        live_error = None
        if include_live:
            try:
                live = self.kodi.library_counts()
            except Exception:
                logger.exception("Could not load live Kodi library counts")
                live_error = "kodi_unavailable"
        # Migrate before the read transaction. All counts and charts must refer
        # to one catalog even when a sync commits during a dashboard request.
        migrate_pending_season_dubbings()
        with sqlite_engine.connect() as c:
            c.exec_driver_sql("BEGIN")
            rows = [dict(r) for r in c.execute(text("SELECT id,title,poster,year,genres,resolution,video_codec,hdr,hdr_detail,rating,play_count,date_added,set_id,file_path FROM movies WHERE version_of IS NULL")).mappings()]
            state = c.execute(text("SELECT source_db,synced_at FROM sync_state WHERE id=1")).mappings().first()
            shows = [dict(r) for r in c.execute(text("SELECT id,title,poster,year,genres,rating,resolution FROM shows")).mappings()]
            episode_count = c.exec_driver_sql("SELECT COUNT(*) FROM episodes_local").scalar_one()
            episodes = c.exec_driver_sql("SELECT show_id,file_path,resolution FROM episodes_local").mappings()
            candidates = replacement_candidates(rows, shows, episodes)
            audio = audio_dashboard(c)
            dubbings = top_dubbings(c)
            movies_with_dubbings = c.execute(text("SELECT COUNT(DISTINCT COALESCE(m.version_of,m.id)) FROM movie_dubbings_visible d JOIN movies m ON m.id=d.media_id")).scalar_one()
        resolutions=Counter(); codecs=Counter(); hdr=Counter(); decades=Counter(); genres=Counter(); ratings=Counter()
        codec_labels = {**VIDEO_CODEC_LABELS, 'hevc': 'HEVC / H.265', None: 'Неизвестно'}
        watched=0; unrated=0; release_years=Counter()
        for r in rows:
            res=r['resolution'] or 'Неизвестно'
            resolutions['4K' if res=='4K' else '1080p' if res=='1080p' else '720p' if res=='720p' else 'Другое / неизвестно']+=1
            raw = next((part.strip() for part in re.split(r'[,;/]', r['video_codec'] or '') if part.strip()), '')
            codec = canonical_video_codec(raw)
            codec_labels.setdefault(codec, raw.upper())
            codecs[codec]+=1
            hdr[hdr_bucket(r.get('hdr'), r.get('hdr_detail'))] += 1
            year=r['year']
            if isinstance(year,int) and 1888<=year<=datetime.now().year+2:
                decades[f'{year//10*10}-е']+=1
                release_years[year]+=1
            else: decades['Неизвестно']+=1
            for g in (r['genres'] or '').split(','):
                if g.strip(): genres[g.strip()]+=1
            rating=r['rating']
            if rating is None: unrated+=1
            else:
                try: ratings[f'{min(9,int(float(rating)))+1 if float(rating)>=9 else int(float(rating))}–{min(10,int(float(rating))+1)}']+=1
                except (TypeError,ValueError): unrated+=1
            if (r['play_count'] or 0)>0: watched+=1
        # Exclusive groups: animation is counted separately, not again as films/series.
        # Rating buckets represent scores [0,1), ... [9,10], and omit unrated entries.
        rating_groups = [
            {'key':'movies','label':'Фильмы','count':0,'rated':0,'buckets':[0]*10},
            {'key':'series','label':'Сериалы','count':0,'rated':0,'buckets':[0]*10},
            {'key':'animation','label':'Мультфильмы / аниме','count':0,'rated':0,'buckets':[0]*10},
        ]
        for source, items in (('movies', rows), ('series', shows)):
            for item in items:
                # Series are always counted as series, including anime; only animated movies
                # are split out into the animation category. This matches catalog counts.
                group = rating_groups[rating_group_index(source, item.get('genres'))]
                group['count'] += 1
                try:
                    score = float(item.get('rating')) if item.get('rating') is not None else None
                    if score is not None and 0 <= score <= 10:
                        group['buckets'][min(9,int(score))] += 1
                        group['rated'] += 1
                except (ValueError,TypeError):
                    pass
        def points(counter, limit=None):
            values=counter.most_common(limit) if limit else sorted(counter.items())
            return [{'name':k,'value':v} for k,v in values]
        return {
            'source':'Kodi MariaDB + SQLite snapshot' if include_live else 'SQLite snapshot',
            'live':live, 'live_error':live_error,
            'synced_at':state['synced_at'] if state else None,
            'source_db':state['source_db'] if state else None,
            'cached_movies':len(rows), 'cached_shows':len(shows), 'cached_episodes':episode_count,
            'movies_with_dubbings':movies_with_dubbings, 'movies_without_dubbings':len(rows)-movies_with_dubbings,
            'movies_in_collections':sum(1 for row in rows if row.get('set_id') and int(row['set_id'])>0),
            'movies_without_collections':sum(1 for row in rows if not row.get('set_id') or int(row['set_id'])<=0),
            'resolution':points(resolutions), 'hdr':points(hdr),
            'codecs':[{'name':codec_labels[key],'value':count,'filter':key} for key,count in codecs.most_common()],
            'hdr_dv_total':sum(count for name,count in hdr.items() if name.startswith('Dolby Vision')),
            'decades':points(decades), 'genres':points(genres,10),
            'ratings':points(ratings), 'rating_comparison':rating_groups, 'release_years':points(release_years), 'watched':watched, 'unwatched':len(rows)-watched,
            'missing_rating':unrated,
            'replacement_total':len(candidates), 'replacement_candidates':candidates,
            'has_cached_data':bool(state),
            'top_dubbings':dubbings,
            **audio,
        }
