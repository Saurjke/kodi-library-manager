"""Regression tests for SQL rank used in movie/show resolution sorting."""
import sqlite3

RANK = "CASE WHEN resolution='4K' THEN 4 WHEN resolution='1080p' THEN 3 WHEN resolution='720p' THEN 2 WHEN resolution IS NULL OR TRIM(resolution)='' THEN 0 ELSE 1 END"


def test_resolution_sort_descending_and_ascending():
    con = sqlite3.connect(':memory:')
    con.execute('CREATE TABLE items (id INTEGER PRIMARY KEY, title TEXT, resolution TEXT)')
    rows = [(1, 'Unknown', None), (2, 'Full HD', '1080p'), (3, 'SD', '720p'), (4, 'Ultra HD', '4K'), (5, 'Low', 'LC')]
    con.executemany('INSERT INTO items VALUES (?, ?, ?)', rows)
    for direction, expected in [('DESC', [4, 2, 3, 5, 1]), ('ASC', [1, 5, 3, 2, 4])]:
        ids = [r[0] for r in con.execute(f'SELECT id FROM items ORDER BY {RANK} {direction}, title COLLATE NOCASE ASC, id ASC')]
        assert ids == expected


def test_resolution_sort_stable_across_pages():
    con = sqlite3.connect(':memory:')
    con.execute('CREATE TABLE items (id INTEGER PRIMARY KEY, title TEXT, resolution TEXT)')
    con.executemany('INSERT INTO items VALUES (?, ?, ?)', [(i, f'Film {i:02}', '4K' if i % 2 else '1080p') for i in range(1, 21)])
    full = [r[0] for r in con.execute(f'SELECT id FROM items ORDER BY {RANK} DESC, title COLLATE NOCASE ASC, id ASC')]
    paged = []
    for offset in range(0, 20, 6):
        paged.extend(r[0] for r in con.execute(f'SELECT id FROM items ORDER BY {RANK} DESC, title COLLATE NOCASE ASC, id ASC LIMIT 6 OFFSET {offset}'))
    assert full == paged
