import pytest

from app.services.replacements import replacement_candidates


@pytest.mark.parametrize(
    ("path", "reason"),
    [
        ("nfs://nas/movies/Film/BDMV/index.bdmv", "bdmv"),
        (r"\\nas\movies\Film\BDMV\STREAM\00001.M2TS", "bdmv"),
        ("bluray://nfs%253A%252F%252Fnas%252Fdisc/BDMV/PLAYLIST/00001.mpls", "bdmv"),
        ("smb://nas/Film/BDVM/", "bdmv"),
        ("smb://nas/Film.MP4?stream=1", "mp4"),
        ("nfs://nas/Film%20A.AVI", "legacy_container"),
        ("stack://nfs://nas/Film/Part1.mkv , nfs://nas/Film/Part2.mp4", "mp4"),
        ("nfs://nas/Film/1080p.BluRay.Remux.mkv", None),
        ("nfs://nas/Film/00001.m2ts", None),
        ("bluray://udf%3A%2F%2FDiscs%2FFilm.iso/BDMV/PLAYLIST/00001.mpls", None),
        ("nfs://nas/BDMV Collector.mkv", None),
        ("nfs://nas/BDMV/Archived movie.mkv", None),
        ("nfs://nas/Film.mp4?name=trailer.mkv", "mp4"),
        ("nfs://nas/Film.avi%23copy.mkv", "legacy_container"),
        ("bluray://nas/Disc/Extra.mkv", "bdmv"),
        ("stack://nfs://nas/Part1.mp4 , nfs://nas/Part2.mkv", "mp4"),
    ],
)
def test_disc_structure_and_container_reasons(path, reason):
    movie = {"id": 5, "file_path": path, "resolution": "1080p", "video_codec": "hevc"}
    result = replacement_candidates([movie], [], [])
    assert [issue["code"] for item in result for issue in item["issues"]] == ([reason] if reason else [])


def test_replacement_queue_uses_priority_and_counts_affected_episodes_once():
    movies = [
        {"id": 1, "title": "Portable copy", "file_path": "Film.MP4", "resolution": "1080p", "video_codec": "H.264"},
        {"id": 2, "title": "Low resolution", "file_path": "Film.AVI", "resolution": "1000p", "video_codec": "VC-1"},
        {"id": 3, "title": "Missing details", "file_path": "Film.mkv", "resolution": None, "video_codec": None},
    ]
    shows = [{"id": 1, "title": "Mixed series"}]
    episodes = [
        {"show_id": 1, "file_path": "Episode 1/BDMV/index.bdmv", "resolution": "720p"},
        {"show_id": 1, "file_path": "Episode 2.MP4", "resolution": "720p"},
        {"show_id": 1, "file_path": "Episode 3.MP4", "resolution": "Другое"},
        {"show_id": 1, "file_path": "Episode 4.mkv", "resolution": "1080p"},
    ]
    result = replacement_candidates(movies, shows, episodes)
    assert [(item["media_type"], item["id"]) for item in result] == [
        ("series", 1), ("movie", 2), ("movie", 1), ("movie", 3),
    ]
    series, old_copy, mp4, missing = result
    assert (series["affected_episodes"], series["episodes_total"]) == (3, 4)
    assert {issue["code"]: issue["count"] for issue in series["issues"]} == {
        "bdmv": 1, "mp4": 2, "low_resolution": 2, "missing_resolution": 1,
    }
    assert old_copy["legacy_containers"] == ["AVI"]
    assert [issue["code"] for issue in mp4["issues"]] == ["mp4"]
    assert {issue["group"] for issue in missing["issues"]} == {"missing"}
