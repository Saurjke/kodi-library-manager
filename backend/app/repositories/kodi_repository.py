from collections import Counter
from itertools import batched

from sqlalchemy import bindparam, text, inspect
from app.db.kodi import kodi_engine


def catalog_statement(connection, template):
    """Resolve optional fields against this database, including upgraded schemas."""
    # Only SQL literals defined here may fill these slots. Kodi 20/21 have
    # the HDR type, but no detailed profile or season synopsis.
    fields = {}
    if "{hdr}" in template:
        columns = {c["name"].lower() for c in inspect(connection).get_columns("streamdetails")}
        hdr = "sd.strHdrType" if "strhdrtype" in columns else "NULL"
        detail = "NULL"
        if "strhdrdetail" in columns:
            hdr = f"CONCAT(COALESCE({hdr},''),' ',COALESCE(sd.strHdrDetail,''))"
            detail = """(SELECT GROUP_CONCAT(DISTINCT sd.strHdrDetail SEPARATOR ', ')
                         FROM streamdetails sd WHERE sd.idFile=f.idFile AND sd.iStreamType=0)"""
        fields.update(hdr=hdr, hdr_detail=detail)
    if "{season_plot}" in template:
        columns = {c["name"].lower() for c in inspect(connection).get_columns("seasons")}
        fields["season_plot"] = "s.plot" if "plot" in columns else "NULL"
    return text(template.format_map(fields))


class KodiRepository:
    def database_info(self):
        with kodi_engine.connect() as c:
            return {"database": c.execute(text("SELECT DATABASE()")).scalar_one(), "mariadb_version": c.execute(text("SELECT VERSION()")).scalar_one()}

    def movie_count(self):
        with kodi_engine.connect() as c: return int(c.execute(text("SELECT COUNT(*) FROM movie")).scalar_one())

    @staticmethod
    def movie_files(connection):
        # Kodi stores exactly one default file on movie. Versions and extras share
        # videoversion, so only include VERSION rows belonging to that movie.
        schema = inspect(connection)
        tables = {name.lower() for name in schema.get_table_names()}
        default = "SELECT idMovie, idFile FROM movie"
        fallback = "SELECT idMovie, idFile, NULL AS edition FROM movie"
        if 'videoversion' not in tables:
            return fallback
        columns = {col['name'].lower() for col in schema.get_columns('videoversion')}
        media = next((key for key in ('media_type', 'mediatype') if key in columns), None)
        if not media or not {'idfile', 'idmedia', 'itemtype'} <= columns:
            return fallback
        # Kodi's schema 134 migration renumbered VERSION / EXTRA from 0 / 1
        # to 1 / 2. Accepting both codes would turn trailers into movies on Omega.
        revision = None
        if 'version' in tables:
            revision = connection.execute(text("SELECT MAX(idVersion) FROM version")).scalar()
        if revision is not None:
            version_type = 1 if int(revision) >= 134 else 0
        else:
            # Partial exports can lack the version table. A default movie file
            # is always a version, so use that link to infer the encoding.
            version_type = connection.execute(text(f"""
                SELECT v.itemType FROM videoversion v JOIN movie m
                  ON m.idMovie=v.idMedia AND m.idFile=v.idFile
                WHERE v.{media}='movie' AND v.itemType IN (0,1)
                GROUP BY v.itemType ORDER BY COUNT(*) DESC LIMIT 1
            """)).scalar()
            if version_type is None:
                return fallback
            version_type = int(version_type)
        # Use the file identity even for editions with identical display names.
        label, types = "NULL", ""
        if 'videoversiontype' in tables:
            names = {col['name'].lower() for col in schema.get_columns('videoversiontype')}
            keys = ('idtype', 'idversiontype', 'idvideoversiontype')
            fk = next((key for key in keys if key in columns), None)
            pk = next((key for key in ('id', *keys) if key in names), None)
            name = next((key for key in ('name', 'strname') if key in names), None)
            if fk and pk and name:
                label = f"t.{name}"
                types = f"LEFT JOIN videoversiontype t ON t.{pk}=v.{fk}"
        return f"""SELECT links.idMovie, links.idFile, {label} AS edition
            FROM ({default} UNION
                  SELECT vv.idMedia, vv.idFile FROM videoversion vv
                  JOIN files vf ON vf.idFile=vv.idFile
                  WHERE vv.{media}='movie' AND vv.itemType={version_type}) links
            LEFT JOIN videoversion v ON v.idFile=links.idFile AND v.idMedia=links.idMovie
                AND v.{media}='movie' AND v.itemType={version_type}
            {types}"""

    def fetch_movies(self):
        with kodi_engine.connect() as c:
            files = self.movie_files(c)
            sql = catalog_statement(c, f"""SELECT m.idMovie, m.c00 AS title, m.c16 AS original_title, m.c01 AS plot, m.c05 AS year_text, m.premiered, m.c12 AS age_rating, COALESCE((SELECT MAX(sd.iVideoDuration) FROM streamdetails sd WHERE sd.idFile=f.idFile AND sd.iStreamType=0 AND sd.iVideoDuration>0), CASE WHEN f.idFile=m.idFile THEN NULLIF(m.c09, '') END) AS runtime,
          f.strFilename, f.dateAdded, f.lastPlayed AS last_played, f.playCount, p.strPath, m.idSet AS set_id,
          (SELECT MAX(b.timeInSeconds) FROM bookmark b WHERE b.idFile=f.idFile AND b.type=1 AND b.timeInSeconds>0) AS resume_seconds,
          (SELECT GROUP_CONCAT(g.name ORDER BY g.name SEPARATOR ', ') FROM genre_link gl JOIN genre g ON g.genre_id=gl.genre_id WHERE gl.media_id=m.idMovie AND gl.media_type='movie') AS genres,
          (SELECT r.rating FROM rating r WHERE r.media_id=m.idMovie AND r.media_type='movie' ORDER BY r.rating DESC LIMIT 1) AS rating,
          (SELECT r.votes FROM rating r WHERE r.media_id=m.idMovie AND r.media_type='movie' ORDER BY r.rating DESC LIMIT 1) AS votes,
          (SELECT a.url FROM art a WHERE a.media_id=m.idMovie AND a.media_type='movie' AND a.type='poster' LIMIT 1) AS poster,
          (SELECT a.url FROM art a WHERE a.media_id=m.idMovie AND a.media_type='movie' AND a.type='fanart' LIMIT 1) AS fanart,
          (SELECT MAX(sd.iVideoHeight) FROM streamdetails sd WHERE sd.idFile=f.idFile AND sd.iStreamType=0) AS video_height,
          (SELECT sd.strVideoCodec FROM streamdetails sd WHERE sd.idFile=f.idFile AND sd.iStreamType=0 LIMIT 1) AS video_codec,
          (SELECT GROUP_CONCAT(DISTINCT {{hdr}}) FROM streamdetails sd WHERE sd.idFile=f.idFile AND sd.iStreamType=0) AS hdr,
          {{hdr_detail}} AS hdr_detail,
          (SELECT u.value FROM uniqueid u WHERE u.media_id=m.idMovie AND u.media_type='movie' AND LOWER(u.type)='imdb' LIMIT 1) AS imdb_id,
          (SELECT u.value FROM uniqueid u WHERE u.media_id=m.idMovie AND u.media_type='movie' AND LOWER(u.type)='tmdb' LIMIT 1) AS tmdb_id,
          linked.idFile AS kodi_file_id, linked.edition AS version_name,
          CASE WHEN linked.idFile<>m.idFile THEN m.idMovie END AS version_of,
          (SELECT a.url FROM art a WHERE a.media_type='videoversion' AND a.media_id=linked.idFile
             AND a.type='poster' LIMIT 1) AS file_poster
          FROM movie m JOIN ({files}) linked ON linked.idMovie=m.idMovie
          LEFT JOIN files f ON f.idFile=linked.idFile LEFT JOIN path p ON p.idPath=f.idPath
          ORDER BY m.c00,m.idMovie,version_of,linked.idFile""")
            rows = [dict(row) for row in c.execute(sql).mappings()]
            counts = Counter(row['idMovie'] for row in rows)
            extra = {}
            for row in rows:
                row['version_count'] = counts[row['idMovie']]
                row['poster'] = row.pop('file_poster') or row['poster']
                if row['version_of'] is not None:
                    # Keep Kodi movie IDs for default files. Additional files use
                    # a disjoint range above Kodi's 32-bit IDs, safe in JS and SQLite.
                    row['local_id'] = (1 << 32) + row['kodi_file_id']
                    row['version_tracks'] = []
                    extra[row['kodi_file_id']] = row
            tracks = text("""SELECT idFile AS file_id,strAudioCodec AS codec,
                iAudioChannels AS channels,strAudioLanguage AS language
                FROM streamdetails WHERE iStreamType=1 AND idFile IN :ids
                ORDER BY idFile""").bindparams(bindparam('ids', expanding=True))
            for ids in batched(extra, 500):
                for track in c.execute(tracks, {'ids': ids}).mappings():
                    movie = extra[track['file_id']]
                    movie['version_tracks'].append({**track, 'media_id': movie['local_id'], 'media_type':'movie'})
            return rows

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

    def library_counts(self, *, include_database_info=False):
        database_info = ", DATABASE() AS database_name, VERSION() AS mariadb_version" if include_database_info else ""
        with kodi_engine.connect() as c:
            row = c.execute(text(f"""SELECT
                (SELECT COUNT(*) FROM movie) AS movies,
                (SELECT COUNT(*) FROM tvshow) AS shows,
                (SELECT COUNT(*) FROM episode) AS episodes{database_info}""")).mappings().one()
        return dict(row)
