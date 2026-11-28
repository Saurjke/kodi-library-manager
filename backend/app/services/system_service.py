from sqlalchemy.exc import SQLAlchemyError
from app.services.analytics_helpers import rating_group_index
from app.services.hdr_analytics import hdr_bucket
from app.repositories.kodi_repository import KodiRepository
from app.db.sqlite import sqlite_engine
from app.services import duplicates
from sqlalchemy import text
from datetime import datetime, timezone

class SystemService:
    def __init__(self): self.kodi = KodiRepository()
    def kodi_status(self):
        try:
            info=self.kodi.database_info()
            return {"connected":True, **info, "movie_count":self.kodi.movie_count(), "error":None}
        except Exception as e:
            return {"connected":False,"database":None,"mariadb_version":None,"movie_count":None,"error":str(e)}
    def sync_status(self):
        with sqlite_engine.connect() as c:
            row=c.execute(text("SELECT source_db, source_count, synced_at FROM sync_state WHERE id=1")).mappings().first()
            count=c.execute(text("SELECT COUNT(*) FROM movies")).scalar_one()
        return {"synced":bool(row),"local_count":count,"last_sync":row['synced_at'] if row else None,"source_db":row['source_db'] if row else None}
    def sync(self):
        info=self.kodi.database_info(); rows=self.kodi.fetch_movies(); now=datetime.now(timezone.utc).isoformat()
        # Explicit tags / video editions enrich the local snapshot. An optional
        # metadata query must never block the primary movie synchronization.
        try:
            open_matte_ids=self.kodi.fetch_open_matte_movie_ids()
        except Exception:
            open_matte_ids=set()
        with sqlite_engine.begin() as c:
            c.execute(text("DELETE FROM movies"))
            for r in rows:
                h=(r.get('video_height') or 0); resolution=('4K' if h>=2160 else ('1080p' if h>=1080 else (f'{h}p' if h else None)))
                year=None
                try: year=int(str(r.get('premiered') or '')[:4])
                except: pass
                c.execute(text("""INSERT INTO movies(id,title,year,plot,premiered,runtime,genres,rating,votes,poster,fanart,resolution,video_codec,hdr,file_path,date_added,play_count,imdb_id,tmdb_id,synced_at,set_id,resume_seconds) VALUES(:id,:title,:year,:plot,:premiered,:runtime,:genres,:rating,:votes,:poster,:fanart,:resolution,:video_codec,:hdr,:file_path,:date_added,:play_count,:imdb_id,:tmdb_id,:synced_at,:set_id,:resume_seconds)"""), {"id":r['idMovie'],"title":r.get('title'),"year":year,"plot":r.get('plot'),"premiered":r.get('premiered'),"runtime":r.get('runtime'),"genres":r.get('genres'),"rating":r.get('rating'),"votes":r.get('votes'),"poster":r.get('poster'),"fanart":r.get('fanart'),"resolution":resolution,"video_codec":r.get('video_codec'),"hdr":r.get('hdr'),"file_path":(r.get('strPath') or '')+(r.get('strFilename') or ''),"date_added":r.get('dateAdded'),"play_count":r.get('playCount'),"imdb_id":r.get('imdb_id'),"tmdb_id":r.get('tmdb_id'),"synced_at":now,"set_id":r.get('set_id'),"resume_seconds":r.get('resume_seconds')})
                c.execute(text('UPDATE movies SET last_played=:played WHERE id=:id'),{'played':r.get('last_played'),'id':r['idMovie']})
                c.execute(text('UPDATE movies SET hdr_detail=:detail,age_rating=:age WHERE id=:id'),{'detail':r.get('hdr_detail'),'age':r.get('age_rating'),'id':r['idMovie']})
                c.execute(text('UPDATE movies SET open_matte=:flag WHERE id=:id'),{'flag':int(r['idMovie'] in open_matte_ids),'id':r['idMovie']})
            c.execute(text("INSERT OR REPLACE INTO sync_state(id,source_db,source_count,synced_at) VALUES(1,:db,:n,:t)"),{"db":info['database'],"n":len(rows),"t":now})
            duplicates.index_table(c, 'movies')
        from app.services.catalog_v4 import sync_extended
        extra=sync_extended()
        duplicates.schedule_scan()
        return {"extended":extra,"success":True,"synced_count":len(rows),"database":info['database'],"synced_at":now}
    def list_movies(self,q=None,page=1,per_page=50,sort='title',filters=None,collection_id=None,year='',genre='',desc=False):
        allowed={'title':'title','year':'year','rating':'rating'}
        resolution_rank="CASE WHEN resolution='4K' THEN 4 WHEN resolution='1080p' THEN 3 WHEN resolution='720p' THEN 2 WHEN resolution IS NULL OR TRIM(resolution)='' THEN 0 ELSE 1 END"
        order=(resolution_rank if sort=='resolution' else allowed.get(sort,'title'))+(' DESC' if desc else ' ASC')+', title COLLATE NOCASE ASC, id ASC'
        where="WHERE instr(klm_casefold(COALESCE(title,'')), klm_casefold(:q)) > 0" if q else ''
        params={'q':q} if q else {}
        conditions=[]
        if year and str(year).isdigit(): conditions.append('year = :year'); params['year']=int(year)
        if genre: conditions.append('genres LIKE :genre'); params['genre']='%'+genre+'%'
        filters=set((filters or '').lower().split(','))
        duplicate_filter = 'duplicates' in filters
        if duplicate_filter:
            conditions.append(duplicates.duplicate_clause('movies'))
        if '1080p' in filters: conditions.append("resolution = '1080p'")
        if 'lc' in filters: conditions.append("resolution NOT IN ('4K','1080p') AND resolution IS NOT NULL")
        if '4k' in filters: conditions.append("resolution = '4K'")
        if 'sdr' in filters: conditions.append("LOWER(TRIM(COALESCE(hdr,''))) IN ('','sdr','unknown','неизвестно','none','null','-','—')")
        if 'hdr' in filters: conditions.append("(LOWER(COALESCE(hdr,'')) LIKE '%hdr%' OR LOWER(COALESCE(hdr,'')) LIKE '%hlg%')")
        if 'dolbyvision' in filters: conditions.append("(LOWER(COALESCE(hdr,'')) LIKE '%dolby%' OR LOWER(COALESCE(hdr,'')) LIKE '%dovi%')")
        tech={'hdr10':"LOWER(COALESCE(hdr,'')) LIKE '%hdr10%' AND LOWER(COALESCE(hdr,'')) NOT LIKE '%hdr10+%' AND LOWER(COALESCE(hdr,'')) NOT LIKE '%hdr10plus%'",'hdr10plus':"(LOWER(COALESCE(hdr,'')) LIKE '%hdr10+%' OR LOWER(COALESCE(hdr,'')) LIKE '%hdr10plus%')",'hevc':"(LOWER(COALESCE(video_codec,'')) LIKE '%hevc%' OR LOWER(COALESCE(video_codec,'')) LIKE '%h265%')",'h264':"(LOWER(COALESCE(video_codec,'')) LIKE '%h264%' OR LOWER(COALESCE(video_codec,'')) LIKE '%avc%')",'h265':"(LOWER(COALESCE(video_codec,'')) LIKE '%hevc%' OR LOWER(COALESCE(video_codec,'')) LIKE '%h265%')",'vc1':"(LOWER(COALESCE(video_codec,'')) LIKE '%vc1%' OR LOWER(COALESCE(video_codec,'')) LIKE '%vc-1%')",'av1':"LOWER(COALESCE(video_codec,'')) LIKE '%av1%'",'vp9':"LOWER(COALESCE(video_codec,'')) LIKE '%vp9%'",'mpeg2':"LOWER(COALESCE(video_codec,'')) LIKE '%mpeg2%'",'mpeg4':"(LOWER(COALESCE(video_codec,'')) LIKE '%mpeg4%' OR LOWER(COALESCE(video_codec,'')) LIKE '%xvid%' OR LOWER(COALESCE(video_codec,'')) LIKE '%divx%')"}
        for token,expression in tech.items():
            if token in filters:conditions.append(expression)
        import re
        for i,token in enumerate(sorted(filters)):
            if token.startswith('raw:') and re.fullmatch(r'[a-z0-9]{1,48}',token[4:]):
                param=f'rare_codec_{i}'
                conditions.append(f"LOWER(REPLACE(REPLACE(REPLACE(COALESCE(video_codec,''),'-',''),'.',''),'_','')) LIKE :{param}")
                params[param]='%'+token[4:]+'%'
        if 'anime' in filters: conditions.append("(LOWER(COALESCE(genres,'')) LIKE '%аниме%' OR LOWER(COALESCE(genres,'')) LIKE '%anime%')")
        if 'new' in filters: conditions.append("date_added IS NOT NULL AND TRIM(date_added) != ''")
        if 'watching' in filters: conditions.append("COALESCE(resume_seconds,0)>0 AND COALESCE(play_count,0)=0")
        if 'cartoons' in filters: conditions.append("(LOWER(COALESCE(genres,'')) LIKE '%мульт%' OR LOWER(COALESCE(genres,'')) LIKE '%animation%' OR LOWER(COALESCE(genres,'')) LIKE '%анимац%')")
        if 'collection' in filters: conditions.append('set_id IS NOT NULL AND set_id>0')
        if collection_id is not None:
            conditions.append('set_id = :collection_id')
            params['collection_id'] = collection_id
        if conditions: where += (' AND ' if where else 'WHERE ') + ' AND '.join(conditions)

        if 'new' in filters and sort!='resolution': order='datetime(date_added) DESC, id DESC'
        if 'watching' in filters and sort=='title' and not desc: order='datetime(last_played) DESC, id DESC'
        with sqlite_engine.connect() as c:
            if duplicate_filter:
                c.execute(text('BEGIN'))
            scanning = duplicate_filter and duplicates.scan_pending()
            total=c.execute(text(f"SELECT COUNT(*) FROM movies {where}"),params).scalar_one()
            if 'new' in filters: total=min(total,35)
            items=[dict(x) for x in c.execute(text(duplicates.page_sql('movies', where, order, duplicate_filter)),{**params,'limit':max(0,min(per_page,total-(page-1)*per_page)),'offset':(page-1)*per_page}).mappings()]
        with sqlite_engine.connect() as c:
            for item in items:
                item['dubbing_count']=c.execute(text("SELECT COUNT(*) FROM dubbings WHERE media_type='movie' AND media_id=:id"),{'id':item['id']}).scalar_one()
        return {"items":items,"total":total,"page":page,"per_page":per_page,"pages":(total+per_page-1)//per_page,"duplicates_scanning":scanning}
    def related_movies(self,movie_id,limit=12):
        with sqlite_engine.connect() as c:
            current=c.execute(text('SELECT id,set_id,genres FROM movies WHERE id=:id'),{'id':movie_id}).mappings().first()
            if not current:return []
            genres=[g.strip().lower() for g in (current['genres'] or '').replace('/',',').split(',') if g.strip()]
            candidates=[dict(x) for x in c.execute(text('SELECT id,title,year,poster,rating,genres,set_id FROM movies WHERE id!=:id'),{'id':movie_id}).mappings()]
        def score(m):
            shared=sum(1 for g in genres if g in (m.get('genres') or '').lower())
            same_set=bool(current['set_id'] and m.get('set_id')==current['set_id'])
            return (100 if same_set else 0)+shared*10
        ranked=sorted((m for m in candidates if score(m)>0),key=lambda m:(-score(m),-(m.get('rating') or 0),m.get('title') or ''))
        return ranked[:limit]

    def movie_detail(self,movie_id):
        with sqlite_engine.connect() as c: row=c.execute(text("SELECT * FROM movies WHERE id=:id"),{"id":movie_id}).mappings().first()
        return dict(row) if row else None

    def dashboard(self):
        from collections import Counter
        from datetime import datetime
        # Counts come from live Kodi, while media characteristics come from the last SQLite sync.
        live = None
        live_error = None
        try:
            live = self.kodi.library_counts()
        except Exception as exc:
            live_error = str(exc)
        with sqlite_engine.connect() as c:
            rows = [dict(r) for r in c.execute(text("SELECT id,title,poster,year,genres,resolution,video_codec,hdr,hdr_detail,rating,play_count,date_added,set_id FROM movies")).mappings()]
            state = c.execute(text("SELECT source_db,synced_at FROM sync_state WHERE id=1")).mappings().first()
            show_ratings = [dict(r) for r in c.execute(text("SELECT id,genres,rating FROM shows")).mappings()]
            movies_with_dubbings = c.execute(text("SELECT COUNT(*) FROM movies m WHERE EXISTS (SELECT 1 FROM dubbings d WHERE d.media_type='movie' AND d.media_id=m.id)")).scalar_one()
        resolutions=Counter(); codecs=Counter(); hdr=Counter(); decades=Counter(); genres=Counter(); ratings=Counter()
        watched=0; unrated=0; release_years=Counter()
        for r in rows:
            res=r['resolution'] or 'Неизвестно'
            resolutions['4K' if res=='4K' else '1080p' if res=='1080p' else '720p' if res=='720p' else 'Другое / неизвестно']+=1
            raw=(r['video_codec'] or '').lower()
            codec='HEVC / H.265' if 'hevc' in raw or 'h265' in raw else 'H.264' if 'h264' in raw or 'avc' in raw else 'AV1' if 'av1' in raw else 'VC-1' if 'vc1' in raw else 'Другое / неизвестно'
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
        for source, items in (('movies', rows), ('series', show_ratings)):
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
        candidates=[]
        for row in rows:
            reasons=[]
            resolution=(row.get('resolution') or '').lower()
            codec=(row.get('video_codec') or '').lower()
            if resolution and resolution not in ('4k','1080p'):
                reasons.append('Разрешение ниже 1080p')
            elif not resolution:
                reasons.append('Нет данных о разрешении')
            if any(x in codec for x in ('mpeg2','mpeg-2','mpeg4','mpeg-4','vc1','vc-1','xvid','divx')):
                reasons.append('Устаревший видеокодек')
            elif not codec:
                reasons.append('Не указан видеокодек')
            if reasons:
                candidates.append({'id':row['id'],'title':row.get('title'),'poster':row.get('poster'),
                    'year':row.get('year'),'resolution':row.get('resolution'),'video_codec':row.get('video_codec'),
                    'reasons':reasons,'priority':len(reasons)})
        candidates.sort(key=lambda x:(-x['priority'],str(x['title'] or '').casefold()))
        def points(counter, limit=None):
            values=counter.most_common(limit) if limit else sorted(counter.items())
            return [{'name':k,'value':v} for k,v in values]
        return {
            'source':'Kodi MariaDB + SQLite snapshot', 'live':live, 'live_error':live_error,
            'synced_at':state['synced_at'] if state else None,
            'source_db':state['source_db'] if state else None,
            'cached_movies':len(rows), 'movies_with_dubbings':movies_with_dubbings, 'movies_without_dubbings':len(rows)-movies_with_dubbings,
            'movies_in_collections':sum(1 for row in rows if row.get('set_id') and int(row['set_id'])>0),
            'movies_without_collections':sum(1 for row in rows if not row.get('set_id') or int(row['set_id'])<=0),
            'resolution':points(resolutions), 'codecs':points(codecs), 'hdr':points(hdr),
            'hdr_dv_total':sum(count for name,count in hdr.items() if name.startswith('Dolby Vision')),
            'decades':points(decades), 'genres':points(genres,10),
            'ratings':points(ratings), 'rating_comparison':rating_groups, 'release_years':points(release_years), 'watched':watched, 'unwatched':len(rows)-watched,
            'missing_rating':unrated,
            'replacement_total':len(candidates), 'replacement_candidates':candidates,
            'has_cached_data':bool(state),
            **__import__('app.services.catalog_v4',fromlist=['audio_dashboard']).audio_dashboard(),
        }
