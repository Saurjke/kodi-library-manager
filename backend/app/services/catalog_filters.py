import re


RESOLUTION_RANK = """CASE
    WHEN resolution='4K' THEN 4
    WHEN resolution='1080p' THEN 3
    WHEN resolution='720p' THEN 2
    WHEN resolution IS NULL OR TRIM(resolution)='' THEN 0
    ELSE 1
END"""

_HDR = "LOWER(COALESCE(hdr,''))"
_CODEC = "LOWER(COALESCE(video_codec,''))"
_HEVC = f"({_CODEC} LIKE '%hevc%' OR {_CODEC} LIKE '%h265%')"
_VIDEO_FILTERS = {
    'sdr': "LOWER(TRIM(COALESCE(hdr,''))) IN ('','sdr','unknown','неизвестно','none','null','-','—')",
    'dolbyvision': f"({_HDR} LIKE '%dolby%' OR {_HDR} LIKE '%dovi%')",
    'hdr10': f"{_HDR} LIKE '%hdr10%' AND {_HDR} NOT LIKE '%hdr10+%' AND {_HDR} NOT LIKE '%hdr10plus%'",
    'hdr10plus': f"({_HDR} LIKE '%hdr10+%' OR {_HDR} LIKE '%hdr10plus%')",
    'hevc': _HEVC,
    'h264': f"({_CODEC} LIKE '%h264%' OR {_CODEC} LIKE '%avc%')",
    'h265': _HEVC,
    'vc1': f"({_CODEC} LIKE '%vc1%' OR {_CODEC} LIKE '%vc-1%')",
    'av1': f"{_CODEC} LIKE '%av1%'",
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
                f"LOWER(REPLACE(REPLACE(REPLACE(COALESCE(video_codec,''),'-',''),'.',''),'_','')) LIKE :{param}"
            )
            params[param] = '%' + token[4:] + '%'
    return clauses
