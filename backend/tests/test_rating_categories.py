from app.services.analytics_helpers import rating_group_index


def test_series_including_anime_are_series():
    assert rating_group_index('series', 'Anime, Animation') == 1
    assert rating_group_index('series', 'Аниме, Драма') == 1
    assert rating_group_index('series', 'Драма') == 1


def test_animation_movies_are_separate():
    assert rating_group_index('movies', 'Мультфильм, Семейный') == 2
    assert rating_group_index('movies', 'Animation') == 2
    assert rating_group_index('movies', 'Драма') == 0
