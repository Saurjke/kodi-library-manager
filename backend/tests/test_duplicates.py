from io import BytesIO

from PIL import Image, ImageDraw
from sqlalchemy import create_engine, text

from app.services.duplicate_art import perceptual_hash
from app.services.duplicates import duplicate_clause, find_groups, page_sql, publish, setup_index


def movie(id, title, year=2022, imdb_id=None, tmdb_id=None, poster=None):
    return dict(id=id, title=title, year=year, imdb_id=imdb_id, tmdb_id=tmdb_id, poster=poster)


def test_ids_and_normalized_titles_find_copies_without_merging_remakes():
    rows = [
        movie(1, 'Первый фильм', imdb_id='tt1000'),
        movie(2, 'Alternate title', imdb_id='tt1000'),
        movie(3, 'Первый фильм', imdb_id='tt2000'),
        movie(4, 'Первый фильм', year=1982),
        movie(5, 'Ёлки (1080p WEB-DL)'),
        movie(6, 'елки'),
    ]
    assert find_groups(rows, {})[0] == [(1, 1), (2, 1), (5, 5), (6, 5)]


def test_perceptual_hash_matches_resized_art_for_partial_titles():
    image = Image.new('RGB', (200, 300), 'white')
    draw = ImageDraw.Draw(image)
    draw.polygon([(4, 270), (150, 60), (100, 290)], fill='navy')
    draw.ellipse((15, 12, 130, 95), fill='red')
    original, resized = BytesIO(), BytesIO()
    image.save(original, format='PNG')
    image.resize((90, 135)).save(resized, format='JPEG', quality=72)
    rows = [
        movie(1, 'The Long Film Title', poster='https://example.com/a.png'),
        movie(2, 'Long Film Title', poster='https://example.com/b.jpg'),
        movie(3, 'Long Film Title', poster='https://example.com/b.jpg', year=1982),
    ]
    first, second = rows[0]['poster'], rows[1]['poster']
    assert find_groups(rows, {}) == ([], {first, second})
    hashes = {first: perceptual_hash(original.getvalue()), second: perceptual_hash(resized.getvalue())}
    assert find_groups(rows, hashes)[0] == [(1, 1), (2, 1)]


def test_conflicting_identifiers_do_not_merge_via_an_untagged_record():
    rows = [movie(1, 'Same title', tmdb_id='100'), movie(2, 'Same title'), movie(3, 'Same title', tmdb_id='200')]
    assert find_groups(rows, {})[0] == [(1, 1), (2, 1)]


def test_group_order_is_applied_before_pagination():
    engine = create_engine('sqlite://')
    try:
        with engine.begin() as connection:
            setup_index(connection)
            connection.execute(text('CREATE TABLE movies (id INTEGER, rating REAL)'))
            connection.execute(text('INSERT INTO movies VALUES (1, 6), (2, 9), (3, 8), (4, 7), (5, 10)'))
            publish(connection, 'movies', [(1, 1), (2, 2), (3, 1), (4, 2)])
            query = page_sql('movies', 'WHERE ' + duplicate_clause('movies'), 'rating DESC, id', True)
            first = connection.execute(text(query), {'limit':2,'offset':0}).all()
            second = connection.execute(text(query), {'limit':2,'offset':2}).all()
            assert [row.id for row in first] == [2, 4]
            assert [row.id for row in second] == [3, 1]
    finally:
        engine.dispose()
