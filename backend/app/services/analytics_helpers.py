def rating_group_index(source: str, genres_text: str) -> int:
    """Exclusive analytics categories: series (including anime), animated movies, other movies."""
    if source == 'series':
        return 1
    import re
    genres = str(genres_text or '').split(',')
    return 2 if any(re.search(r'анимац|мульт|anime|аниме|animation|cartoon', g, re.I) for g in genres) else 0
