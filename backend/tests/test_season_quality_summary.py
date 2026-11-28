from app.services.catalog_v4 import season_resolution_summary


def test_mixed_seasons_follow_season_order():
    assert season_resolution_summary([(1, '4K'), (2, '1080p'), (3, '1080p'), (4, '1080p'), (5, '1080p'), (6, '1080p')]) == '4K / 1080p'
    assert season_resolution_summary([(1, '1080p'), (2, '4K'), (3, '1080p'), (4, '1080p'), (5, '1080p'), (6, '1080p')]) == '1080p / 4K'


def test_mixed_episodes_pick_max_quality_per_season():
    assert season_resolution_summary([(1, '1080p'), (1, '4K'), (2, '1080p')]) == '4K / 1080p'


def test_uniform_seasons_avoid_redundant_count_and_skip_specials():
    assert season_resolution_summary([(0, '4K'), (1, '1080p'), (2, '1080p')]) == '1080p'
    assert season_resolution_summary([]) == ''
