import re


VIDEO_CODEC_LABELS = {
    'hevc': 'HEVC', 'h264': 'H.264', 'vc1': 'VC-1',
    'av1': 'AV1', 'vp9': 'VP9', 'mpeg2': 'MPEG-2', 'mpeg4': 'MPEG-4',
}


def canonical_video_codec(raw):
    compact = re.sub(r'[^a-z0-9]', '', raw.lower())
    if not compact:
        return None
    if 'hevc' in compact or 'h265' in compact or compact in ('hev1', 'hvc1'):
        return 'hevc'
    if 'h264' in compact or 'avc' in compact:
        return 'h264'
    if 'vc1' in compact or compact == 'wmv3':
        return 'vc1'
    if 'av1' in compact or compact == 'av01':
        return 'av1'
    if 'vp9' in compact:
        return 'vp9'
    if 'mpeg2' in compact:
        return 'mpeg2'
    if 'mpeg4' in compact or 'xvid' in compact or 'divx' in compact:
        return 'mpeg4'
    return 'raw:'+compact[:48]


RESOLUTION_RANK = """CASE
    WHEN resolution='4K' THEN 4
    WHEN resolution='1080p' THEN 3
    WHEN resolution='720p' THEN 2
    WHEN resolution IS NULL OR TRIM(resolution)='' THEN 0
    ELSE 1
END"""

MOVIE_DUB_COUNT = "(SELECT COUNT(*) FROM movie_dubbings_visible d WHERE d.media_id=movies.id)"
SHOW_DUB_COUNT = """(SELECT COUNT(DISTINCT klm_dub_key(d.name)) FROM season_dubbings_visible d
    WHERE d.show_id=shows.id)"""


def catalog_order(sort, desc, filters, dubbing_count):
    if "new" in filters and sort in {"title", "new"} and not desc:
        return "datetime(date_added) DESC, id DESC"
    if "watching" in filters and sort == "title" and not desc:
        return "datetime(last_played) DESC, id DESC"
    fields = {
        "title": "title COLLATE NOCASE", "name": "klm_casefold(COALESCE(title,''))",
        "year": "year", "rating": "rating", "resolution": RESOLUTION_RANK,
        "premiered": "COALESCE(NULLIF(premiered,''), CAST(year AS TEXT))",
        "dubbings": dubbing_count, "new": "datetime(date_added)",
    }
    value = fields.get(sort, fields["title"])
    direction = "DESC" if desc else "ASC"
    missing_last = f"({value}) IS NULL, " if sort in {"rating", "premiered"} else ""
    return f"{missing_last}{value} {direction}, title COLLATE NOCASE ASC, id ASC"


def catalog_facets(connection, table):
    years = connection.exec_driver_sql(f"SELECT DISTINCT year FROM {table} WHERE year IS NOT NULL ORDER BY year DESC").scalars().all()
    rows = connection.exec_driver_sql(f"SELECT DISTINCT genres FROM {table} WHERE genres IS NOT NULL").scalars()
    genres = sorted({genre.strip() for line in rows for genre in line.split(",") if genre.strip()},
                    key=str.casefold)
    return years, genres

_HDR = "LOWER(COALESCE(hdr,''))"
_CODEC = "LOWER(REPLACE(COALESCE(video_codec,''),'.',''))"
_HEVC = f"({_CODEC} LIKE '%hevc%' OR {_CODEC} LIKE '%h265%' OR {_CODEC} LIKE '%hvc1%' OR {_CODEC} LIKE '%hev1%')"
_VIDEO_FILTERS = {
    'sdr': "LOWER(TRIM(COALESCE(hdr,''))) IN ('','sdr','unknown','неизвестно','none','null','-','—')",
    'dolbyvision': f"({_HDR} LIKE '%dolby%' OR {_HDR} LIKE '%dovi%')",
    'hdr10': f"{_HDR} LIKE '%hdr10%' AND {_HDR} NOT LIKE '%hdr10+%' AND {_HDR} NOT LIKE '%hdr10plus%'",
    'hdr10plus': f"({_HDR} LIKE '%hdr10+%' OR {_HDR} LIKE '%hdr10plus%')",
    'hevc': _HEVC,
    'h264': f"({_CODEC} LIKE '%h264%' OR {_CODEC} LIKE '%avc%')",
    'h265': _HEVC,
    'vc1': f"({_CODEC} LIKE '%vc1%' OR {_CODEC} LIKE '%vc-1%' OR {_CODEC} LIKE '%wmv3%')",
    'av1': f"({_CODEC} LIKE '%av1%' OR {_CODEC} LIKE '%av01%')",
    'vp9': f"{_CODEC} LIKE '%vp9%'",
    'mpeg2': f"{_CODEC} LIKE '%mpeg2%'",
    'mpeg4': f"({_CODEC} LIKE '%mpeg4%' OR {_CODEC} LIKE '%xvid%' OR {_CODEC} LIKE '%divx%')",
}


def video_filter_clauses(filters, params):
    clauses = [expression for token, expression in _VIDEO_FILTERS.items() if token in filters]
    for index, token in enumerate(sorted(filters)):
        if token.startswith('raw:') and re.fullmatch(r'[a-z0-9]{1,48}', token[4:]):
            param = f'rare_codec_{index}'
            clauses.append(
                f"LOWER(REPLACE(REPLACE(REPLACE(REPLACE(COALESCE(video_codec,''),'-',''),'.',''),'_',''),' ','')) LIKE :{param}"
            )
            params[param] = '%' + token[4:] + '%'
    return clauses
