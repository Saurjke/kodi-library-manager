from threading import Event
from time import monotonic, sleep

import pytest
from sqlalchemy import create_engine, event, text

from app.db import sqlite
from app.services import audio_probe, audio_scan, catalog_v4
from app.services.audio_nfs import RemoteFile
from app.services.audio_probe import ProbeError, input_for, sources, track_name


def track(name):
    return {"index": 0, "name": name, "language": "rus", "codec": "aac", "channels": 2}


def wait_job(job_id, status):
    until = monotonic() + 6
    while monotonic() < until:
        value = audio_scan.job(job_id)
        if value["status"] == status:
            return value
        if value["status"] == "failed":
            raise AssertionError(value)
        sleep(0.01)
    raise AssertionError(audio_scan.job(job_id))


@pytest.fixture
def library(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'fixture.sqlite'}")
    event.listen(engine, "connect", sqlite._register_unicode_search)
    for service in (sqlite, catalog_v4, audio_scan):
        monkeypatch.setattr(service, "sqlite_engine", engine)
    monkeypatch.setenv("KLM_AUDIO_MOUNT", str(tmp_path))
    monkeypatch.setenv("KLM_AUDIO_SOURCES", '[{"name":"NAS","kodi":"nfs://fixture/media","folder":"media"}]')
    folder = tmp_path / "media"
    folder.mkdir()
    for filename in ("movie.mkv", "one.mkv", "two.mkv"):
        (folder / filename).write_text(filename)
    sqlite.init_local_db()
    with engine.begin() as connection:
        for statement in (
            "INSERT INTO movies(id,title,file_path) VALUES (10,'Movie','nfs://fixture/media/movie.mkv')",
            "INSERT INTO shows (id,title) VALUES (20,'Series')",
            "INSERT INTO episodes_local(id,show_id,season_number,number,file_path) VALUES"
            " (21,20,1,1,'nfs://fixture/media/one.mkv'),(22,20,1,2,'nfs://fixture/media/two.mkv')",
            "INSERT INTO dubbings(media_type,media_id,name) VALUES ('movie',10,'Manual movie')",
            "INSERT INTO season_dubbings(show_id,season_number,name,dubbing_type) VALUES (20,1,'Manual series','Дубляж')",
        ):
            connection.execute(text(statement))
    yield engine, folder, sources()[0].id
    engine.dispose()


def run_scan(folder_id, kind="all", force=False):
    started = audio_scan.start([folder_id], kind, force)
    return wait_job(started["id"], "ready")


def apply_scan(value, skip=False):
    report = audio_scan.report(value["id"], 1)
    audio_scan.apply(value["id"], skip, report["revision"])
    return wait_job(value["id"], "applied")


def test_audio_scan_uses_cache_and_only_rechecks_changed_file(library, monkeypatch):
    _, folder, source_id = library
    calls = []

    def fake_probe(item, stop):
        calls.append(item.path.name)
        labels = {"one.mkv": "Series one", "two.mkv": "Series two"}
        return [track(labels.get(item.path.name, item.path.read_text()))]

    monkeypatch.setattr(audio_scan, "probe", fake_probe)
    first = run_scan(source_id)
    assert first["processed"] == first["probed"] == 3
    report = audio_scan.report(first["id"], 1)
    season = next(row for row in report["items"] if row["kind"] == "series")
    assert season["before"] == ["Manual series"]
    assert set(season["added"]) == {"Series one", "Series two"}
    assert {item["files"] for item in season["coverage"]} == {1}
    applied = apply_scan(first)
    assert (applied["summary"]["movies"], applied["summary"]["shows"], applied["summary"]["added"]) == (1, 1, 3)
    assert audio_scan.apply(first["id"], False, report["revision"])["status"] == "applied"
    assert {row["name"] for row in catalog_v4.season_dubbings_for_show(20)} == {"Manual series", "Series one", "Series two"}

    calls.clear()
    cached = run_scan(source_id)
    assert cached["cached"] == 3 and not calls
    assert audio_scan.report(cached["id"], 1)["changed"] == 0
    (folder / "movie.mkv").write_text("Replacement Studio")
    changed = run_scan(source_id)
    assert changed["cached"] == 2 and calls == ["movie.mkv"]
    difference = audio_scan.report(changed["id"], 1)["items"][0]
    assert difference["removed"] == ["movie.mkv"] and difference["added"] == ["Replacement Studio"]
    apply_scan(changed)
    assert {row["name"]: row["source"] for row in catalog_v4.dubbings_for("movie", 10)} == {
        "Manual movie": "manual", "Replacement Studio": "file",
    }


def test_incomplete_season_adds_names_without_erasing_previous_results(library, monkeypatch):
    _, folder, source_id = library
    monkeypatch.setattr(audio_scan, "probe", lambda media, stop: [track(media.path.stem)])
    apply_scan(run_scan(source_id, "series"))
    (folder / "two.mkv").unlink()
    monkeypatch.setattr(audio_scan, "probe", lambda media, stop: [track("Added dub"), track(None)])
    scan = run_scan(source_id, "series", force=True)
    assert scan["warnings"] == 2
    report = audio_scan.report(scan["id"], 1)
    assert not report["items"][0]["reliable"] and not report["items"][0]["removed"]
    assert {row["code"] for row in audio_scan.report(scan["id"], 1, True)["items"]} == {"missing", "unnamed"}
    with pytest.raises(ProbeError) as error:
        audio_scan.apply(scan["id"], False, report["revision"])
    assert error.value.code == "confirm_partial"
    apply_scan(scan, True)
    assert {row["name"] for row in catalog_v4.season_dubbings_for_show(20)} == {"Manual series", "one", "two", "Added dub"}
    catalog_v4.save_season_dubbings(20, 1, [{"name":"ADDED DUB","dubbing_type":"Дубляж"}])
    matching = [row for row in catalog_v4.season_dubbings_for_show(20) if row["name"].casefold() == "added dub"]
    assert len(matching) == 1 and matching[0]["source"] == "manual"


def test_changed_file_invalidates_report_before_apply(library, monkeypatch):
    _, folder, source_id = library
    monkeypatch.setattr(audio_scan, "probe", lambda media, stop: [track("Studio")])
    scan = run_scan(source_id, "movies")
    revision = audio_scan.report(scan["id"], 1)["revision"]
    (folder / "movie.mkv").write_text("changed since review")
    audio_scan.apply(scan["id"], False, revision)
    assert wait_job(scan["id"], "ready")["error"] == "stale_report"
    assert [row["name"] for row in catalog_v4.dubbings_for("movie", 10)] == ["Manual movie"]


def test_duplicate_start_and_stop_do_not_apply_partial_results(library, monkeypatch):
    _, _, source_id = library
    entered = Event()

    def blocking_probe(media, stop):
        entered.set()
        assert stop.wait(3)
        raise ProbeError("stopped")

    monkeypatch.setattr(audio_scan, "probe", blocking_probe)
    scan = audio_scan.start([source_id], "series")
    assert entered.wait(3)
    assert audio_scan.start([source_id], "series")["id"] == scan["id"]
    audio_scan.stop(scan["id"])
    stopped = wait_job(scan["id"], "stopped")
    assert not stopped["processed"]
    assert [row["name"] for row in catalog_v4.season_dubbings_for_show(20)] == ["Manual series"]


def test_paths_stay_inside_mount_and_service_metadata_is_ignored(library):
    source = sources()[0]
    with pytest.raises(ProbeError):
        input_for("nfs://fixture/media/%2e%2e/movie.mkv", source)
    assert track_name("SoundHandler") is None
    assert track_name("DTS-HD MA 5.1") is None
    assert track_name("JAM") == "JAM"


def test_targeted_retry_preserves_previous_report(library, monkeypatch):
    _, _, source_id = library
    monkeypatch.setattr(audio_scan, "probe", lambda media, stop: [track("Studio")])
    first = run_scan(source_id)
    retry = audio_scan.start([source_id], "series", True, 21)
    result = wait_job(retry["id"], "ready")
    assert result["total"] == result["probed"] == 1
    report = audio_scan.report(retry["id"], 1)
    assert report["partial"] and report["items"][0]["total"] == 2
    assert {job["id"] for job in audio_scan.recent_jobs()} == {first["id"], retry["id"]}
    assert audio_scan.report(first["id"], 1)["changed"] == 2


def test_discovers_kodi_nfs_roots_without_configuration_and_keeps_cache(library, monkeypatch):
    engine, _, _ = library
    monkeypatch.delenv("KLM_AUDIO_SOURCES")
    with engine.begin() as connection:
        connection.execute(text("UPDATE movies SET file_path='nfs://192.168.1.10/volume1/HDD%201/Movies/movie.mkv'"))
        connection.execute(text("""UPDATE episodes_local SET file_path='nfs://192.168.1.10/volume1/HDD 1/Shows/' ||
            CASE id WHEN 21 THEN 'one.mkv' ELSE 'two.mkv' END"""))
    automatic = audio_scan.folders()
    assert {row["path"]: (row["origin"], row["movies"], row["episodes"]) for row in automatic} == {
        "nfs://192.168.1.10/volume1/HDD 1/Movies/": ("kodi", 1, 0),
        "nfs://192.168.1.10/volume1/HDD 1/Shows/": ("kodi", 0, 2),
    }

    custom = audio_scan.save_folder("nfs://192.168.1.10/volume1/HDD 1/Shows/Special/", "Special")
    assert any(item["id"] == custom and item["origin"] == "manual" for item in audio_scan.folders())
    with pytest.raises(ProbeError, match="unknown_nfs_host"):
        audio_scan.save_folder("nfs://192.168.1.11/other/")
    with pytest.raises(ProbeError, match="invalid_nfs_folder"):
        audio_scan.save_folder("nfs://192.168.1.10/volume1/%2e%2e/")

    calls = []

    def locate(host, path, folder):
        return RemoteFile(host, path, folder, 3, (len(path),), 512)

    def probe(media, stop):
        calls.append(media.remote.path)
        return [track("Studio")]

    monkeypatch.setattr(audio_probe, "locate", locate)
    monkeypatch.setattr(audio_scan, "probe", probe)
    monkeypatch.setenv("KLM_AUDIO_SOURCES", '[{"name":"Old mount","kodi":"nfs://192.168.1.10/volume1/","folder":"absent"}]')
    folder_ids = [folder["id"] for folder in automatic]
    scan = wait_job(audio_scan.start(folder_ids, "all")["id"], "ready")
    assert scan["total"] == len(calls) == 3
    assert wait_job(audio_scan.start(folder_ids, "all")["id"], "ready")["cached"] == len(calls) == 3
    assert audio_scan.remove_folder(custom)
    monkeypatch.delenv("KLM_AUDIO_SOURCES")
    assert audio_scan.folders() == automatic


def test_sources_xml_and_folder_edit_restrict_scan_to_exact_kodi_paths(library, monkeypatch):
    engine, _, _ = library
    monkeypatch.delenv("KLM_AUDIO_SOURCES")
    root = "nfs://192.168.1.10/volume4/HDD 4/"
    with engine.begin() as connection:
        connection.execute(text("UPDATE movies SET file_path=:path"), {"path": root + "Фильмы/movie.mkv"})
        for episode_id, name in [(21, "Сезон 1"), (22, "Сезон 2")]:
            connection.execute(text("UPDATE episodes_local SET file_path=:path WHERE id=:id"),
                               {"path": root+"Сериалы/"+name+"/episode.mkv", "id": episode_id})

    xml = f"""<sources><video><source><name>Сериалы HDD 4</name>
      <path>{root.replace(' ', '%20')}Сериалы/</path><path>{root}Аниме/</path></source>
      <source><name>Другая сеть</name><path>nfs://192.168.1.70/new/</path></source>
      </video><music><source><name>Music</name><path>{root}Music/</path></source></music></sources>"""
    assert audio_scan.import_folders(xml) == {"added": 2, "skipped": 1}
    folders = audio_scan.folders()
    assert {item["path"] for item in folders} == {root+"Сериалы/", root+"Аниме/"}
    series = next(row for row in folders if row["path"].endswith("Сериалы/"))
    assert series["title"] == "Сериалы HDD 4" and series["episodes"] == 2
    assert audio_scan.save_folder(root+"Сериалы/Сезон 1/", "Сезон 1", series["id"]) == series["id"]
    assert audio_scan.import_folders(xml) == {"added": 0, "skipped": 1}
    assert next(item for item in audio_scan.folders() if item["id"] == series["id"])["episodes"] == 1

    calls = []

    def locate(host, path, folder):
        return RemoteFile(host, path, folder, 3, (len(path),), 512)

    def probe(media, stop):
        calls.append(media.remote.path)
        return [track("Studio")]

    monkeypatch.setattr(audio_probe, "locate", locate)
    monkeypatch.setattr(audio_scan, "probe", probe)
    first = run_scan(series["id"])
    assert first["total"] == 1 and calls == ["/volume4/HDD 4/Сериалы/Сезон 1/episode.mkv"]
    assert run_scan(series["id"])["cached"] == len(calls) == 1
    assert audio_scan.report(first["id"], 1)["partial"]
    with pytest.raises(ProbeError, match="invalid_sources_xml"):
        audio_scan.import_folders("<!DOCTYPE sources><sources><video/></sources>")


def test_scan_flags_deleted_movie_without_erasing_imported_names(library, monkeypatch):
    _, folder, source_id = library
    monkeypatch.setattr(audio_scan, "probe", lambda media, stop: [track("Studio")])
    apply_scan(run_scan(source_id, "movies"))
    (folder / "movie.mkv").unlink()
    scan = run_scan(source_id, "movies")
    assert scan["warnings"] == 1 and scan["cached"] == 0
    assert audio_scan.report(scan["id"], 1, True)["items"][0]["code"] == "missing"
    assert audio_scan.report(scan["id"], 1)["changed"] == 0
    assert [row["name"] for row in catalog_v4.dubbings_for("movie", 10)] == ["Manual movie", "Studio"]
