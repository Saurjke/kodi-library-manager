from sqlalchemy import text, inspect
from app.db.kodi import kodi_engine

class KodiRepository:
    def database_info(self):
        with kodi_engine.connect() as c:
            return {"database": c.execute(text("SELECT DATABASE()")).scalar_one(), "mariadb_version": c.execute(text("SELECT VERSION()")).scalar_one()}

    def movie_count(self):
        with kodi_engine.connect() as c: return int(c.execute(text("SELECT COUNT(*) FROM movie")).scalar_one())

    def fetch_movies(self):
        # Kodi video DB schema (MyVideos*): c00=title, c01=plot, c05=year, c09=runtime.
        sql = text("""SELECT m.idMovie, m.c00 AS title, m.c16 AS original_title, m.c01 AS plot, m.c05 AS year_text, m.premiered, m.c12 AS age_rating, COALESCE((SELECT MAX(sd.iVideoDuration) FROM streamdetails sd WHERE sd.idFile=m.idFile AND sd.iStreamType=0 AND sd.iVideoDuration>0), NULLIF(m.c09, '')) AS runtime,
          f.strFilename, f.dateAdded, f.lastPlayed AS last_played, f.playCount, p.strPath, m.idSet AS set_id,
          (SELECT MAX(b.timeInSeconds) FROM bookmark b WHERE b.idFile=m.idFile AND b.type=1 AND b.timeInSeconds>0) AS resume_seconds,
          (SELECT GROUP_CONCAT(g.name ORDER BY g.name SEPARATOR ', ') FROM genre_link gl JOIN genre g ON g.genre_id=gl.genre_id WHERE gl.media_id=m.idMovie AND gl.media_type='movie') AS genres,
          (SELECT r.rating FROM rating r WHERE r.media_id=m.idMovie AND r.media_type='movie' ORDER BY r.rating DESC LIMIT 1) AS rating,
          (SELECT r.votes FROM rating r WHERE r.media_id=m.idMovie AND r.media_type='movie' ORDER BY r.rating DESC LIMIT 1) AS votes,
          (SELECT a.url FROM art a WHERE a.media_id=m.idMovie AND a.media_type='movie' AND a.type='poster' LIMIT 1) AS poster,
          (SELECT a.url FROM art a WHERE a.media_id=m.idMovie AND a.media_type='movie' AND a.type='fanart' LIMIT 1) AS fanart,
          (SELECT MAX(sd.iVideoHeight) FROM streamdetails sd WHERE sd.idFile=m.idFile AND sd.iStreamType=0) AS video_height,
          (SELECT sd.strVideoCodec FROM streamdetails sd WHERE sd.idFile=m.idFile AND sd.iStreamType=0 LIMIT 1) AS video_codec,
          (SELECT GROUP_CONCAT(DISTINCT CONCAT(COALESCE(sd.strHdrType,''),' ',COALESCE(sd.strHdrDetail,''))) FROM streamdetails sd WHERE sd.idFile=m.idFile AND sd.iStreamType=0) AS hdr,
          (SELECT GROUP_CONCAT(DISTINCT sd.strHdrDetail SEPARATOR ', ') FROM streamdetails sd WHERE sd.idFile=m.idFile AND sd.iStreamType=0 AND sd.strHdrDetail IS NOT NULL) AS hdr_detail,
          (SELECT u.value FROM uniqueid u WHERE u.media_id=m.idMovie AND u.media_type='movie' AND LOWER(u.type)='imdb' LIMIT 1) AS imdb_id,
          (SELECT u.value FROM uniqueid u WHERE u.media_id=m.idMovie AND u.media_type='movie' AND LOWER(u.type)='tmdb' LIMIT 1) AS tmdb_id
          FROM movie m LEFT JOIN files f ON f.idFile=m.idFile LEFT JOIN path p ON p.idPath=f.idPath ORDER BY m.c00""")
        with kodi_engine.connect() as c: return [dict(r._mapping) for r in c.execute(sql)]

    def fetch_open_matte_movie_ids(self):
        """Explicit Kodi metadata only; never infer an edition from aspect ratio.

        Kodi 21/22 schemas can vary in videoversion column names. Inspect the
        actual MariaDB schema and only join when keys are unambiguous.
        """
        import re
        matches = set()
        with kodi_engine.connect() as c:
            schema = inspect(c)
            tables = set(schema.get_table_names())
            def cols(table):
                return {column['name'] for column in schema.get_columns(table)}
            if {'tag', 'tag_link'} <= tables:
                tags, links = cols('tag'), cols('tag_link')
                if {'tag_id', 'name'} <= tags and {'tag_id', 'media_id', 'media_type'} <= links:
                    rows = c.execute(text("""SELECT DISTINCT tl.media_id
                      FROM tag_link tl JOIN tag t ON t.tag_id=tl.tag_id
                      WHERE tl.media_type='movie' AND LOWER(t.name) REGEXP 'open[ ._-]*matte'"""))
                    matches.update(int(row[0]) for row in rows)
            if {'videoversion', 'videoversiontype'} <= tables:
                vv, vt = cols('videoversion'), cols('videoversiontype')
                # Prefer an exact file link; don't join editions to unrelated movies.
                file_col = next((x for x in ('idFile',) if x in vv), None)
                type_fk = next((x for x in ('idType', 'idVersionType', 'idVideoVersionType') if x in vv), None)
                type_pk = next((x for x in ('id', 'idType', 'idVersionType', 'idVideoVersionType') if x in vt), None)
                name_col = next((x for x in ('name', 'strName') if x in vt), None)
                media_col = 'idMedia' if 'idMedia' in vv else None
                if type_fk and type_pk and name_col and (file_col or (media_col and 'media_type' in vv)):
                    # Every identifier is allowlisted and verified in the live schema.
                    # A version linked by idMedia is accepted only for media_type=movie.
                    join = (f'v.{file_col}=m.idFile' if file_col else f'v.{media_col}=m.idMovie')
                    media_filter = "AND v.media_type='movie'" if 'media_type' in vv else ''
                    q = f"""SELECT DISTINCT m.idMovie FROM movie m
                      JOIN videoversion v ON {join}
                      JOIN videoversiontype t ON t.{type_pk}=v.{type_fk}
                      WHERE LOWER(t.{name_col}) REGEXP 'open[ ._-]*matte' {media_filter}"""
                    matches.update(int(row[0]) for row in c.execute(text(q)))
        return matches

    def library_counts(self):
        # Query only aggregate counts; never modify Kodi tables.
        with kodi_engine.connect() as c:
            return {
                "movies": int(c.execute(text("SELECT COUNT(*) FROM movie")).scalar_one()),
                "shows": int(c.execute(text("SELECT COUNT(*) FROM tvshow")).scalar_one()),
                "episodes": int(c.execute(text("SELECT COUNT(*) FROM episode")).scalar_one()),
            }
