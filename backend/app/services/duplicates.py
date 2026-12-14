"""Index duplicate catalogue records without reading or modifying media files."""
from collections import defaultdict
from difflib import SequenceMatcher
from itertools import combinations
import logging
import re
from threading import Lock, Thread
from time import time
from unicodedata import normalize

from sqlalchemy import text

from app.db.sqlite import sqlite_engine
from app.services.duplicate_art import poster_reference, read_poster_hash


_TABLES = ('movies', 'shows')
_TECH = re.compile(r'\b(?:\d{3,4}p|4k|uhd|hdr10|hdr|sdr|web[ ._-]?(?:dl|rip)|blu[ ._-]?ray|remux|[hx][ ._-]?26[45]|hevc|av1)\b')
_lock = Lock()
_revision = 0
_running = False
_log = logging.getLogger(__name__)


def normalize_title(value):
    value = normalize('NFKC', value or '').casefold().replace('ё', 'е')
    return ' '.join(re.findall(r'[^\W_]+', _TECH.sub(' ', value)))


def valid_id(provider, value):
    value = str(value or '').strip().lower()
    pattern = r'tt0*[1-9][0-9]*' if provider == 'imdb_id' else r'[1-9][0-9]*'
    return value if re.fullmatch(pattern, value) else None


def candidate_pairs(rows):
    buckets = defaultdict(list)
    for row in rows:
        for provider in ('imdb_id', 'tmdb_id'):
            if value := valid_id(provider, row[provider]):
                buckets[provider, value].append(row)
        if row['year']:
            buckets['year', row['year']].append(row)
        if row['poster'] and (title := normalize_title(row['title'])):
            buckets['poster', poster_reference(row['poster']), title].append(row)
    seen = set()
    for bucket in buckets.values():
        for left, right in combinations(bucket, 2):
            pair = left['id'], right['id']
            if pair not in seen:
                seen.add(pair)
                yield left, right


def evidence(left, right, hashes):
    matches = []
    for provider in ('imdb_id', 'tmdb_id'):
        a, b = valid_id(provider, left[provider]), valid_id(provider, right[provider])
        if a and b:
            if a != b:
                return 0
            matches.append(provider)
    if matches:
        return 3
    a, b = normalize_title(left['title']), normalize_title(right['title'])
    if not a or not b:
        return 0
    same_year = left['year'] and left['year'] == right['year']
    p, q = poster_reference(left['poster']), poster_reference(right['poster'])
    same_poster = bool(p and p == q)
    if a == b and (same_year or (same_poster and (not left['year'] or not right['year']))):
        return 2
    if not same_year or min(len(a), len(b)) < 5 or SequenceMatcher(None, a, b, autojunk=False).ratio() < .78:
        return 0
    if same_poster:
        return 1
    if p in hashes and q in hashes and (hashes[p] ^ hashes[q]).bit_count() <= 6:
        return 1
    # Only fetch images for pairs that could qualify with supporting artwork.
    return -1 if p and q else 0


def find_groups(rows, hashes):
    edges, posters = [], set()
    for a, b in candidate_pairs(rows):
        score = evidence(a, b, hashes)
        if score > 0:
            edges.append((score, a['id'], b['id']))
        elif score == -1:
            posters.update(poster_reference(row['poster']) for row in (a, b))
    leaders = {row['id']: row['id'] for row in rows}
    members = {row['id']: [row] for row in rows}
    for score, left, right in sorted(edges, key=lambda edge: (-edge[0], *edge[1:])):
        a, b = sorted((leaders[left], leaders[right]))
        if a == b:
            continue
        # Prevent a record with missing IDs from linking two incompatible groups.
        if any((score < 3 and evidence(x, y, hashes) <= 0) or
               any(valid_id(key, x[key]) and valid_id(key, y[key]) and
                   valid_id(key, x[key]) != valid_id(key, y[key]) for key in ('imdb_id','tmdb_id'))
               for x in members[a] for y in members[b]):
            continue
        for row in members.pop(b):
            leaders[row['id']] = a
            members[a].append(row)
    return [(media_id, group_id) for media_id, group_id in leaders.items() if len(members[group_id]) > 1], posters


def setup_index(connection):
    connection.execute(text('CREATE TABLE IF NOT EXISTS catalog_duplicates (media_type TEXT, media_id INTEGER, group_id INTEGER, PRIMARY KEY(media_type, media_id))'))
    connection.execute(text('CREATE TABLE IF NOT EXISTS duplicate_art_cache (url TEXT PRIMARY KEY, hash INTEGER, checked_at INTEGER NOT NULL)'))


def read_rows(connection, table):
    # Compare titles only. Expand Kodi's authoritative file links after matching.
    where = 'WHERE version_of IS NULL' if table == 'movies' else ''
    return [dict(row) for row in connection.execute(
        text(f'SELECT id,title,year,poster,imdb_id,tmdb_id FROM {table} {where} ORDER BY id')).mappings()]


def publish(connection, table, groups):
    connection.execute(text('DELETE FROM catalog_duplicates WHERE media_type=:kind'), {'kind': table})
    if groups:
        connection.execute(text('INSERT INTO catalog_duplicates(media_type,media_id,group_id) VALUES(:kind,:id,:group)'),
                           [{'kind': table, 'id': media_id, 'group': group} for media_id, group in groups])


def publish_catalog(connection, table, groups):
    publish(connection, table, groups)
    if table == 'movies':
        # Include every version even without art, a year or an external ID.
        connection.execute(text("""INSERT OR IGNORE INTO catalog_duplicates(media_type,media_id,group_id)
            SELECT 'movies',id,id FROM movies WHERE version_of IS NULL AND version_count>1"""))
        connection.execute(text("""INSERT INTO catalog_duplicates(media_type,media_id,group_id)
            SELECT 'movies',m.id,d.group_id FROM movies m JOIN catalog_duplicates d
                ON d.media_type='movies' AND d.media_id=m.version_of"""))


def index_editions(connection, rows, groups):
    # Keep version_of intact: it owns Kodi file links and per-file metadata.
    # Only exact provider matches qualify. Poster/title similarity is for Duplicates only.
    by_id = {row['id']: row for row in rows}
    candidates = defaultdict(list)
    for movie_id, group in groups:
        candidates[group].append(by_id[movie_id])
    links = {}
    files = defaultdict(list)
    for row in connection.execute(text("""
        SELECT id,COALESCE(version_of,id) AS owner,file_path,kodi_file_id,edition_group,version_count
        FROM movies ORDER BY id
    """)).mappings():
        files[row['owner']].append(row)
    for candidates_in_group in candidates.values():
        clusters = []
        for movie in candidates_in_group:
            for cluster in clusters:
                if all(evidence(movie, other, {}) == 3 and
                       not (movie['year'] and other['year'] and movie['year'] != other['year'])
                       for other in cluster):
                    cluster.append(movie)
                    break
            else:
                clusters.append([movie])
        for cluster in clusters:
            if len(cluster) < 2:
                continue
            members = [f for m in cluster for f in files[m['id']]]
            paths = {f['file_path'] for f in members if f['file_path']}
            ids = [f['kodi_file_id'] for f in members if f['kodi_file_id'] is not None]
            if len(paths) != len(members) or len(set(ids)) != len(ids):
                continue
            group_id = min(m['id'] for m in cluster)
            for m in cluster:
                links[m['id']] = (group_id, len(members))
    changes = []
    for owner, editions in files.items():
        group_id, count = links.get(owner, (None, len(editions)))
        for row in editions:
            if (row['edition_group'], row['version_count']) != (group_id, count):
                changes.append({'id': row['id'], 'group_id': group_id, 'count': count})
    if changes:
        connection.execute(text('UPDATE movies SET edition_group=:group_id,version_count=:count WHERE id=:id'), changes)


def index_table(connection, table):
    hashes = dict(connection.execute(text('SELECT url,hash FROM duplicate_art_cache WHERE hash IS NOT NULL')).all())
    rows = read_rows(connection, table)
    groups, _ = find_groups(rows, hashes)
    if table == 'movies':
        index_editions(connection, rows, groups)
    publish_catalog(connection, table, groups)


def movie_group_key(group_movies):
    # The preference affects only inferred groups. Kodi's file links stay intact.
    return 'COALESCE(edition_group,version_of,id)' if group_movies else 'COALESCE(version_of,id)'


def use_kodi_counts(connection, rows):
    """Replace inferred counts in one batch, without changing the shared snapshot."""
    owners = {r.get('version_of') or r['id'] for r in rows if r.get('edition_group') is not None}
    if not owners:
        return
    counts = dict(connection.execute(text("""
        SELECT version_of, COUNT(*)+1 FROM movies WHERE version_of IS NOT NULL GROUP BY version_of
    """)).all())
    for row in rows:
        if row.get('edition_group') is not None:
            row['edition_group'] = None
            row['version_count'] = counts.get(row.get('version_of') or row['id'], 1)


def duplicate_clause(table):
    return f"id IN (SELECT media_id FROM catalog_duplicates WHERE media_type='{table}')"


def page_sql(table, where, order, duplicates):
    if not duplicates:
        return f'SELECT * FROM {table} {where} ORDER BY {order} LIMIT :limit OFFSET :offset'
    return f"""WITH ranked AS (
        SELECT id, ROW_NUMBER() OVER(ORDER BY {order}) AS duplicate_position,
            (SELECT group_id FROM catalog_duplicates WHERE media_type='{table}' AND media_id={table}.id) AS duplicate_group
        FROM {table} {where}
    ) SELECT {table}.* FROM ranked JOIN {table} ON {table}.id=ranked.id
    ORDER BY MIN(duplicate_position) OVER(PARTITION BY duplicate_group),
        duplicate_position LIMIT :limit OFFSET :offset"""


def _scan_artwork(revision):
    with sqlite_engine.connect() as connection:
        snapshots = {table: read_rows(connection, table) for table in _TABLES}
        cached = {url: (fingerprint, checked) for url, fingerprint, checked in connection.execute(
            text('SELECT url,hash,checked_at FROM duplicate_art_cache'))}
    hashes = {url: pair[0] for url, pair in cached.items() if pair[0] is not None}
    needed = set()
    for rows in snapshots.values():
        _, candidates = find_groups(rows, {})
        needed.update(candidates)
    updates = []
    for url in sorted(needed):
        with _lock:
            if revision != _revision:
                return
        timestamp = int(time())
        if url in cached and timestamp - cached[url][1] < (30 if url in hashes else 1)*86400:
            continue
        fingerprint = read_poster_hash(url)
        if fingerprint is not None:
            hashes[url] = fingerprint
        updates.append({'url':url, 'hash':hashes.get(url), 'checked':timestamp})
    results = {table: find_groups(rows, hashes)[0] for table, rows in snapshots.items()}
    with sqlite_engine.begin() as connection:
        connection.execute(text('BEGIN IMMEDIATE'))
        if updates:
            connection.execute(text('INSERT OR REPLACE INTO duplicate_art_cache VALUES(:url,:hash,:checked)'), updates)
        for table, rows in snapshots.items():
            if rows == read_rows(connection, table):
                publish_catalog(connection, table, results[table])


def _run_scans():
    global _running
    while True:
        with _lock:
            revision = _revision
        try:
            _scan_artwork(revision)
        except Exception:
            _log.exception('Unable to refresh duplicate artwork index')
        with _lock:
            if revision == _revision:
                _running = False
                return


def schedule_scan():
    global _revision, _running
    # In-memory SQLite databases are used by tests; worker threads need shared storage.
    if sqlite_engine.url.database in (None, '', ':memory:'):
        return
    with _lock:
        _revision += 1
        if not _running:
            _running = True
            try:
                Thread(target=_run_scans, name='duplicate-artwork', daemon=True).start()
            except RuntimeError:
                _running = False
                raise


def scan_pending():
    with _lock:
        return _running
