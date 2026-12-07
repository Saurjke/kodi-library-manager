from threading import Event, Lock
from time import monotonic, sleep
from urllib.parse import quote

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


def test_auto_apply_saves_good_tracks_and_keeps_problem_files_in_report(library, monkeypatch):
    engine, _, folder_id = library

    def probe_file(media, stop):
        if media.path.name == "two.mkv":
            raise ProbeError("unreadable")
        return [track("Detected studio")]

    monkeypatch.setattr(audio_scan, "probe", probe_file)
    started = audio_scan.start([folder_id], "all", auto_apply=True)
    result = wait_job(started["id"], "applied")
    assert result["summary"]["movies"] == 1
    assert result["summary"]["seasons"] == 1
    assert result["pending"] == 0
    assert audio_scan.report(started["id"], 1, warnings=True)["total"] == 1
    with engine.connect() as connection:
        assert connection.execute(text("SELECT COUNT(*) FROM audio_import_names")).scalar_one() == 2


def test_auto_apply_skips_file_changed_after_probe_and_preserves_prior_dubs(library, monkeypatch):
    engine, folder, folder_id = library
    with engine.begin() as connection:
        connection.execute(text("""INSERT INTO audio_import_names(kind,owner,season,name,name_key)
            VALUES ('series',20,1,'Prior studio','prior studio')"""))

    original_save = audio_scan.save

    def save_after_file_change(*args, **kwargs):
        (folder / "one.mkv").write_text("Changed after scanning")
        original_save(*args, **kwargs)

    monkeypatch.setattr(audio_scan, "probe", lambda media, stop: [track(f"Studio {media.path.stem}")])
    monkeypatch.setattr(audio_scan, "save", save_after_file_change)
    started = audio_scan.start([folder_id], "series", auto_apply=True)
    wait_job(started["id"], "applied")
    issues = audio_scan.report(started["id"], 1, warnings=True)["items"]
    assert [(item["code"], item["episode"]) for item in issues] == [("changed", 1)]
    with engine.connect() as connection:
        assert set(connection.execute(text("SELECT name FROM audio_import_names")).scalars()) == {"Prior studio", "Studio two"}

def test_series_dubbing_badge_counts_unique_names_across_seasons(library):
    engine, _, _ = library
    with engine.begin() as connection:
        connection.execute(text(
            "INSERT INTO episodes_local(id,show_id,season_number,number) VALUES (23,20,2,1)"
        ))
        connection.execute(text("""INSERT INTO season_dubbings(show_id,season_number,name) VALUES
            (20,2,'MANUAL SERIES'),(20,2,'Other studio')"""))
    show = catalog_v4.list_shows()["items"][0]
    assert show["dubbing_count"] == 2


def test_wall_sorts_dubbing_totals_before_pagination(library, monkeypatch):
    from app.services import system_service

    engine, _, _ = library
    monkeypatch.setattr(system_service, "sqlite_engine", engine)
    with engine.begin() as connection:
        connection.execute(text("INSERT INTO movies(id,title,year,premiered) VALUES (11,'Z',2024,'2024-01-01'),(12,'A',2024,'2024-12-01')"))
        connection.execute(text("INSERT INTO dubbings(media_type,media_id,name) VALUES ('movie',12,'One'),('movie',12,'Two')"))
        connection.execute(text("INSERT INTO shows(id,title,year) VALUES (30,'A',2024),(40,'Z',2024)"))
        connection.execute(text("""INSERT INTO season_dubbings(show_id,season_number,name) VALUES
            (30,1,'One'),(30,2,'ONE'),(30,3,'One'),(40,1,'One'),(40,2,'Two')"""))
    service = system_service.SystemService()
    for desc, movie_ids, show_ids in [(True, [12, 10, 11], [40, 30, 20]), (False, [11, 10, 12], [30, 20, 40])]:
        for page, movie_id in enumerate(movie_ids, start=1):
            assert service.list_movies(sort="dubbings",desc=desc,page=page,per_page=1)["items"][0]["id"] == movie_id
        for page, show_id in enumerate(show_ids, start=1):
            assert catalog_v4.list_shows(sort="dubbings",desc=desc,page=page,per_page=1)["items"][0]["id"] == show_id
    assert [row["id"] for row in service.list_movies(sort="premiered",desc=True)["items"]][:2] == [12,11]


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
    assert not season["comparison"]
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
    assert difference["comparison"]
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
    monkeypatch.setattr(audio_scan, "probe",
                        lambda media, stop: [track("Added dub"), dict(track(None), language="und")])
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


def test_russian_metadata_without_studio_is_reported_and_imported(library, monkeypatch):
    _, _, source_id = library

    def fake_probe(media, stop):
        tags = {"title": "Russian (audio 1)"} if media.path.name == "one.mkv" else {"language": "ru-RU"}
        return [audio_probe.audio_track({"index": 0, "tags": tags}), dict(track(None), index=1, language="eng")]

    monkeypatch.setattr(audio_scan, "probe", fake_probe)
    scan = run_scan(source_id, "series")
    assert scan["warnings"] == 0
    result = audio_scan.report(scan["id"], 1)["items"][0]
    assert not result["comparison"] and result["reliable"]
    assert result["added"] == ["Русская дорожка"]
    assert result["coverage"] == [{"name": "Русская дорожка", "files": 2}]
    assert audio_scan.report(scan["id"], 1, warnings=True)["total"] == 0
    apply_scan(scan)
    assert {row["name"] for row in catalog_v4.season_dubbings_for_show(20)} == {"Manual series", "Русская дорожка"}


def test_legacy_cache_rechecks_only_tracks_with_lost_metadata(library, monkeypatch):
    engine, _, source_id = library
    monkeypatch.setattr(audio_scan, "probe", lambda media, stop: [
        track("Named studio") if media.path.name == "one.mkv" else dict(track(None), language="und")
    ])
    run_scan(source_id, "series")
    with engine.begin() as connection:
        connection.execute(text("UPDATE audio_probe_cache SET metadata_revision=1"))

    calls = []

    def fake_probe(media, stop):
        calls.append(media.path.name)
        return [audio_probe.audio_track({"index": 0, "tags": {"title": "Russian"}})]

    monkeypatch.setattr(audio_scan, "probe", fake_probe)
    scan = run_scan(source_id, "series")
    assert calls == ["two.mkv"] and scan["cached"] == 1 and scan["warnings"] == 0
    assert run_scan(source_id, "series")["cached"] == 2 and calls == ["two.mkv"]


def test_changed_file_invalidates_report_before_apply(library, monkeypatch):
    _, folder, source_id = library
    monkeypatch.setattr(audio_scan, "probe", lambda media, stop: [track("Studio")])
    scan = run_scan(source_id, "movies")
    revision = audio_scan.report(scan["id"], 1)["revision"]
    (folder / "movie.mkv").write_text("changed since review")
    audio_scan.apply(scan["id"], False, revision)
    assert wait_job(scan["id"], "ready")["error"] == "stale_report"
    assert [row["name"] for row in catalog_v4.dubbings_for("movie", 10)] == ["Manual movie"]
    assert not any(row.get("pending") for row in audio_scan.recent_jobs(source_id))
    with pytest.raises(ProbeError, match="stale_report"):
        audio_scan.apply(scan["id"], True, revision)


def test_edit_file_dubbings_merges_names_and_survives_rescan(library, monkeypatch):
    engine, _, folder_id = library
    monkeypatch.setattr(audio_scan, "probe", lambda media, stop: [track("Raw title"), track("Another raw title")])
    apply_scan(run_scan(folder_id))
    movie = {row["name"]: row for row in catalog_v4.dubbings_for("movie", 10)}
    catalog_v4.update_dubbing(movie["Raw title"]["id"], " manual MOVIE ")
    catalog_v4.delete_dubbing(movie["Another raw title"]["id"])
    season = {row["name"]: row for row in catalog_v4.season_dubbings_for_show(20)}
    items = catalog_v4.save_season_dubbings(20, 1, [
        {"id": season["Manual series"]["id"], "name": "Manual series", "dubbing_type": "Дубляж"},
        {"id": season["Raw title"]["id"], "name": "New studio", "dubbing_type": "Дубляж"},
    ], replace_all=True)["items"]
    assert {(row["name"], row["source"]) for row in items} == {("Manual series", "manual"), ("New studio", "file")}
    next_scan = run_scan(folder_id, force=True)
    assert audio_scan.report(next_scan["id"], 1)["changed"] == 0
    assert [row["name"] for row in catalog_v4.dubbings_for("movie", 10)] == ["Manual movie"]
    with engine.begin() as connection:
        connection.execute(text("INSERT INTO episodes_local(id,show_id,season_number,number) VALUES (23,20,2,1)"))
        connection.execute(text("INSERT INTO season_dubbings(show_id,season_number,name) VALUES (20,2,'new STUDIO')"))
    assert next(row for row in catalog_v4.top_dubbings()["series"] if row["name"] == "New studio")["value"] == 1
    assert catalog_v4.top_dubbings()["movies"] == [{"name": "Manual movie", "value": 1}]


def test_unapplied_report_is_recoverable_after_restart_and_newer_checks(library, monkeypatch):
    engine, _, source_id = library
    monkeypatch.setattr(audio_scan, "probe", lambda media, stop: [track("Saved result")])
    original = run_scan(source_id)
    with engine.begin() as connection:
        connection.execute(text("UPDATE audio_scan_jobs SET pending=NULL WHERE id=:id"), {"id": original["id"]})
        connection.execute(text("""INSERT INTO audio_scan_jobs(id,status,folders,kind,total,pending)
            VALUES(:id,'failed',json_array(:folder),'all',0,0)"""),
                           [{"id": f"later{index}", "folder": source_id} for index in range(11)])
    sqlite.init_local_db()
    audio_scan.mark_interrupted()
    assert audio_scan.recent_jobs(source_id)[-1]["pending"]
    retry = audio_scan.start([source_id], "series", False, 21)
    wait_job(retry["id"], "ready")
    assert audio_scan.job(original["id"])["status"] == "ready"
    assert audio_scan.report(original["id"], 1)["changed"] == 2
    apply_scan(original)
    assert audio_scan.job(original["id"])["status"] == "applied"
    assert not any(row.get("pending") for row in audio_scan.recent_jobs(source_id))


def test_scan_history_keeps_old_runs_and_lists_folder_paths(library, monkeypatch):
    engine, _, source_id = library
    with engine.begin() as connection:
        connection.execute(text("""INSERT INTO audio_scan_jobs(id,status,folders,kind,total,pending)
            VALUES(:id,'failed',json_array(:folder),'all',0,0)"""),
                           [{"id": f"old{index}", "folder": source_id} for index in range(21)])
    monkeypatch.setattr(audio_scan, "probe", lambda media, stop: [track("Studio")])
    scan = run_scan(source_id)
    page = audio_scan.history_page(1)
    assert page["total"] == 22 and len(page["items"]) == 20
    assert page["items"][0]["id"] == scan["id"]
    assert page["items"][0]["folders"] == [{"id": source_id, "path": "nfs://fixture/media/"}]
    assert [row["id"] for row in audio_scan.history_page(2)["items"]] == ["old1", "old0"]
    assert audio_scan.job("old0")["status"] == "failed"
    apply_scan(scan)
    cached = run_scan(source_id)
    changes = audio_scan.report(cached["id"], 1)
    review = audio_scan.report(cached["id"], 1, review=True)
    assert changes["total"] == 0 and review["total"] == 2
    assert changes["revision"] == review["revision"]


def test_collection_counts_only_visible_dubbings(library):
    engine, _, _ = library
    with engine.begin() as connection:
        connection.execute(text("INSERT INTO collections_local(id,title) VALUES(230,'Collection')"))
        connection.execute(text("UPDATE movies SET set_id=230 WHERE id=10"))
        connection.execute(text("""INSERT INTO audio_import_names(kind,owner,season,name,name_key) VALUES
            ('movies',10,-1,'Studio','studio'),('movies',10,-1,'Commentary','commentary')"""))
    assert catalog_v4.collection_detail(230)["movies"][0]["dubbing_count"] == 2


def test_collection_neighbors_follow_filtered_order_across_pages(library):
    engine, _, _ = library
    with engine.begin() as connection:
        connection.execute(text("""INSERT INTO collections_local(id,title) VALUES
            (100,'Set A'),(200,'SET A'),(300,'Series A'),(400,'Set Z'),(500,'Set B')"""))
        connection.execute(text("""INSERT INTO movies(id,title,set_id) VALUES
            (101,'Film 1',100),(102,'Film 2',100),(201,'Film 1',200),(202,'Film 2',200),
            (301,'Film 1',300),(302,'Film 2',300),(401,'Film 1',400),(402,'Film 2',400),
            (501,'Standalone',500)"""))

    pages = [catalog_v4.list_collections("set", page=page, per_page=1) for page in (1, 2, 3)]
    assert [page["items"][0]["id"] for page in pages] == [100, 200, 400]
    for collection_id, previous_id, next_id in ((100, None, 200), (200, 100, 400), (400, 200, None)):
        detail = catalog_v4.collection_detail(collection_id, "set")
        assert (detail["previous_id"], detail["next_id"]) == (previous_id, next_id)
    assert catalog_v4.collection_detail(100)["previous_id"] == 300


def test_duplicate_start_and_stop_do_not_apply_partial_results(library, monkeypatch):
    _, _, source_id = library
    entered = Event()

    def blocking_probe(media, stop):
        entered.set()
        assert stop.wait(3)
        raise ProbeError("stopped")

    monkeypatch.setattr(audio_scan, "probe", blocking_probe)
    scan = audio_scan.start([source_id], "series", auto_apply=True)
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
    calls = []

    def fake_probe(media, stop):
        calls.append(media.path.name)
        return [track("Studio")]

    monkeypatch.setattr(audio_scan, "probe", fake_probe)
    first = run_scan(source_id)
    calls.clear()
    cached = run_scan(source_id)
    assert cached["cached"] == 3 and not calls

    def recovered_probe(media, stop):
        calls.append(media.path.name)
        return [track("Recovered Studio")]

    monkeypatch.setattr(audio_scan, "probe", recovered_probe)
    retry = audio_scan.start([source_id], "series", True, 21)
    result = wait_job(retry["id"], "ready")
    assert result["total"] == result["probed"] == 1
    assert calls == ["one.mkv"]
    report = audio_scan.report(retry["id"], 1)
    assert report["partial"] and report["items"][0]["total"] == 2
    assert report["items"][0]["added"] == ["Recovered Studio"]
    assert {job["id"] for job in audio_scan.recent_jobs()} == {first["id"], cached["id"], retry["id"]}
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
    scanned = audio_scan.folders()
    assert all(item["last_scan_at"] for item in scanned)
    assert [dict(item, last_scan_at=None) for item in scanned] == automatic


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


def test_folder_counts_match_mixed_scan_and_respect_folder_boundaries(library, monkeypatch):
    engine, _, _ = library
    monkeypatch.delenv("KLM_AUDIO_SOURCES")
    root = "nfs://192.168.1.10/volume1/HDD 1/"
    mixed = root + "Видео/"
    sibling = root + "Видео архив/"
    with engine.begin() as connection:
        connection.execute(text("UPDATE movies SET file_path=:path"), {"path": quote(mixed + "Фильм.mkv", safe=":/")})
        connection.execute(text("UPDATE episodes_local SET file_path=:path WHERE id=21"), {"path": mixed + "Сериал.mkv"})
        connection.execute(text("UPDATE episodes_local SET file_path=:path WHERE id=22"), {"path": sibling + "Сериал.mkv"})
    folders = {item["path"]: item for item in audio_scan.folders()}
    assert (folders[mixed]["movies"], folders[mixed]["episodes"]) == (1, 1)
    assert (folders[sibling]["movies"], folders[sibling]["episodes"]) == (0, 1)
    assert folders[mixed]["content_kind"] == "mixed"
    assert folders[sibling]["content_kind"] == "series"
    with engine.begin() as connection:
        connection.execute(text("""INSERT INTO audio_scan_folder_history(prefix,finished_at) VALUES
            (:mixed,'2026-11-01 11:00:00'),(:series,'2026-11-03 12:00:00')"""),
                           {"mixed": mixed, "series": sibling})
    assert [item["path"] for item in audio_scan.folders()] == [sibling, mixed]

    calls = []

    def fake_probe(item, stop):
        calls.append(item.remote.path)
        return [track("Studio")]

    def locate(host, path, folder):
        return RemoteFile(host, path, folder, 3, (path,), 512)

    monkeypatch.setattr(audio_probe, "locate", locate)
    monkeypatch.setattr(audio_scan, "probe", fake_probe)
    parent = audio_scan.save_folder(root, "HDD 1")
    value = run_scan(folders[mixed]["id"], "all")
    assert value["total"] == 2
    assert sorted(calls) == ["/volume1/HDD 1/Видео/Сериал.mkv", "/volume1/HDD 1/Видео/Фильм.mkv"]
    value = wait_job(audio_scan.start([folders[mixed]["id"], parent], "all")["id"], "ready")
    assert value["total"] == 3


def test_original_audio_is_excluded_from_cached_results_and_catalog(library, monkeypatch):
    engine, _, folder_id = library
    calls = []

    def fake_probe(item, stop):
        calls.append(item.path.name)
        return [
            dict(track("English original"), index=0, language="ENG"),
            dict(track(None), index=1, language="ja-JP"),
            dict(track("JAP"), index=2, language="und"),
            dict(track("Russian studio"), index=3),
            dict(track("Original_audio 5.1"), index=4),
            dict(track("Director's commentary"), index=5),
            dict(track("Mandarin 5.1"), index=6, language="und"),
            dict(track(None), index=7, language="zh-Hans"),
        ] if item.path.name == "movie.mkv" else [dict(track("Japanese original"), language="jpn")]

    monkeypatch.setattr(audio_scan, "probe", fake_probe)
    first = run_scan(folder_id)
    assert first["warnings"] == 0 and first["tracks"] == 1
    assert first["finished_at"] and first["elapsed_seconds"] is not None
    assert first["folder_progress"][0]["processed"] == first["total"] == 3
    assert audio_scan.folders()[0]["last_scan_at"] == first["finished_at"]
    assert [job["id"] for job in audio_scan.recent_jobs(folder_id)] == [first["id"]]
    cached = run_scan(folder_id)
    assert cached["cached"] == len(calls) == 3 and cached["tracks"] == 1
    apply_scan(cached)
    with engine.connect() as connection:
        assert connection.execute(text("SELECT name FROM audio_import_names")).scalars().all() == ["Russian studio"]
        assert connection.execute(text("SELECT name FROM dubbings WHERE media_id=10")).scalar_one() == "Manual movie"


def test_existing_originals_are_hidden_and_movies_sort_by_dubbing_type(library):
    engine, _, _ = library
    with engine.begin() as connection:
        connection.execute(text("UPDATE dubbings SET dubbing_type='Дубляж' WHERE media_type='movie' AND media_id=10"))
        connection.execute(text("""INSERT INTO dubbings(media_type,media_id,name) VALUES
            ('movie',10,'Original_audio 5.1'),('movie',10,'Авторский одноголосый'),
            ('movie',10,'Одноголосый'),('movie',10,'Многоголосый'),('movie',10,'Studio without type')"""))
        connection.execute(text("""INSERT INTO season_dubbings(show_id,season_number,name) VALUES
            (20,1,'Комментарии режиссёра')"""))
        connection.execute(text("""INSERT INTO audio_import_names(kind,owner,season,name,name_key) VALUES
            ('movies',10,-1,'Cast commentary','cast commentary'),
            ('movies',10,-1,'Двухголосый','двухголосый'),
            ('series',20,1,'Original soundtrack','original soundtrack'),
            ('series',20,1,'Китайский (audio 1)','китайский (audio 1)')"""))
    items = catalog_v4.dubbings_for("movie", 10)
    assert [item["dubbing_type"] for item in items] == [
        "Дубляж", "Многоголосный", "Двухголосый", "Одноголосый", "Авторский одноголосый", None,
    ]
    assert [item["name"] for item in catalog_v4.season_dubbings_for_show(20)] == ["Manual series"]
    with pytest.raises(ValueError, match="исключаются"):
        catalog_v4.add_dubbing("movie", 10, "Commentaries")
    with pytest.raises(ValueError, match="китайским языком"):
        catalog_v4.add_dubbing("movie", 10, "Китайский")
    items = catalog_v4.add_dubbing("movie", 10, "New studio", "Многоголосный")
    new = next(item for item in items if item["name"] == "New studio")
    catalog_v4.update_dubbing(new["id"], "Renamed studio")
    assert next(item for item in catalog_v4.dubbings_for("movie", 10) if item["id"] == new["id"])["dubbing_type"] == "Многоголосный"
    with engine.connect() as connection:
        assert connection.execute(text("SELECT COUNT(*) FROM audio_import_names WHERE klm_dub_excluded(name)")).scalar_one() == 3


def test_movie_order_holds_for_manual_and_imported_dubs(library):
    engine, _, _ = library
    with engine.begin() as connection:
        connection.execute(text("""INSERT INTO audio_import_names(kind,owner,season,name,name_key)
            VALUES('movies',10,-1,'Imported studio','imported studio')"""))
    manual, imported = catalog_v4.dubbings_for("movie", 10)
    sorted_dubs = catalog_v4.reorder_dubbings(10, [imported["id"], manual["id"]])
    assert [row["source"] for row in sorted_dubs] == ["file", "manual"]
    with pytest.raises(ValueError, match="Список озвучек изменился"):
        catalog_v4.reorder_dubbings(10, [imported["id"], 500])
    catalog_v4.update_dubbing(manual["id"], "Renamed studio")
    sqlite.init_local_db()
    assert [row["name"] for row in catalog_v4.dubbings_for("movie", 10)] == ["Imported studio", "Renamed studio"]


def test_series_order_aligns_shared_dubs_and_keeps_each_show_separate(library):
    engine, _, _ = library
    with engine.begin() as connection:
        connection.execute(text("INSERT INTO shows (id,title) VALUES (30,'Other series')"))
        connection.execute(text("""INSERT INTO episodes_local(id,show_id,season_number,number) VALUES
            (23,20,2,1),(31,30,1,1)"""))
        connection.execute(text("""INSERT INTO audio_import_names(kind,owner,season,name,name_key)
            VALUES('series',20,2,'Shared B','shared b')"""))
    catalog_v4.save_season_dubbings(20, 1, ["Shared A", "Only in season 1", "Shared B"])
    catalog_v4.save_season_dubbings(20, 2, ["Shared A", "Only in season 2"])
    catalog_v4.save_season_dubbings(30, 1, ["Shared A", "Shared B"])

    season1 = [row for row in catalog_v4.season_dubbings_for_show(20) if row["season_number"] == 1]
    catalog_v4.reorder_dubbings(20, [row["id"] for row in reversed(season1)], 1)
    sqlite.init_local_db()
    result = catalog_v4.season_dubbings_for_show(20)
    assert [row["name"] for row in result if row["season_number"] == 1] == [
        "Shared B", "Only in season 1", "Shared A",
    ]
    assert [row["name"] for row in result if row["season_number"] == 2] == [
        "Shared B", "Shared A", "Only in season 2",
    ]
    assert [row["name"] for row in catalog_v4.season_dubbings_for_show(30)] == ["Shared A", "Shared B"]
    assert next(row for row in result if row["season_number"] == 2)["source"] == "file"


def test_four_probe_workers_share_two_slots_per_volume(library, monkeypatch):
    engine, _, _ = library
    monkeypatch.delenv("KLM_AUDIO_SOURCES")
    current, maximum = {1: 0, 2: 0}, {1: 0, 2: 0}
    four, release, lock = Event(), Event(), Lock()
    with engine.begin() as connection:
        connection.execute(text("DELETE FROM movies"))
        connection.execute(text("DELETE FROM episodes_local"))
        for i in range(8):
            volume = i // 4 + 1
            connection.execute(text("INSERT INTO movies(id,title,file_path) VALUES (:id,:title,:path)"),
                               {"id": 100+i, "title": f"Movie {i}", "path": f"nfs://192.168.1.10/volume{volume}/HDD/Movies/{i}.mkv"})

    def locate(host, path, folder):
        return RemoteFile(host, path, folder, 3, (path,), 512)

    def fake_probe(media, stop):
        volume = int(media.remote.path[7])
        with lock:
            current[volume] += 1
            maximum[volume] = max(maximum[volume], current[volume])
            if sum(current.values()) == 4:
                four.set()
        try:
            release.wait(5)
            return [track(media.path.stem)]
        finally:
            with lock:
                current[volume] -= 1

    monkeypatch.setattr(audio_probe, "locate", locate)
    monkeypatch.setattr(audio_scan, "probe", fake_probe)
    folders = audio_scan.folders()
    job = audio_scan.start([item["id"] for item in folders], "all")
    try:
        assert four.wait(3)
    finally:
        release.set()
    result = wait_job(job["id"], "ready")
    assert maximum == {1: 2, 2: 2}
    assert [item["processed"] for item in result["folder_progress"]] == [4, 4]
    assert audio_scan.report(job["id"], 1)["total"] == 8
    for folder in folders:
        assert audio_scan.report(job["id"], 1, folder_id=folder["id"])["total"] == 4


def test_removed_kodi_source_stays_hidden_until_explicitly_added(library, monkeypatch):
    engine, _, _ = library
    monkeypatch.delenv("KLM_AUDIO_SOURCES")
    prefix = "nfs://192.168.1.10/volume1/HDD 1/Films/"
    with engine.begin() as connection:
        connection.execute(text("UPDATE movies SET file_path=:path"), {"path": prefix + "movie.mkv"})
    [original] = audio_scan.folders()
    assert original["origin"] == "kodi"

    assert audio_scan.remove_folder(original["id"])
    assert not audio_scan.remove_folder(original["id"])
    with engine.begin() as connection:
        connection.execute(text("UPDATE movies SET file_path=:path"), {"path": prefix + "new.mkv"})
    sqlite.init_local_db()
    assert not audio_scan.folders()
    with pytest.raises(ProbeError, match="choose_folders"):
        audio_scan.start([original["id"]], "movies")

    assert audio_scan.save_folder(prefix, "Films") == original["id"]
    [restored] = audio_scan.folders()
    assert restored["origin"] == "manual"
    assert audio_scan.remove_folder(restored["id"])
    assert not audio_scan.folders()

    xml = f"<sources><video><source><path>{prefix}</path></source></video></sources>"
    assert audio_scan.import_folders(xml) == {"added": 1, "skipped": 0}
    assert audio_scan.folders()[0]["origin"] == "xml"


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
