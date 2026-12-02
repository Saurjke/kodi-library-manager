"""Persist scan results separately from user-entered dubbings."""

import json
import logging
import re
import uuid
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event, Lock, Thread
from xml.etree import ElementTree

from sqlalchemy import text

from app.db.sqlite import sqlite_engine
from app.services.audio_nfs import lan_path
from app.services.audio_probe import ProbeError, Source, clean_path, display_path, input_for, name_key, probe, signature, source_for, source_id, sources


log = logging.getLogger("uvicorn.error")
gate = Lock()
stop_event: Event | None = None
file_lock = Lock()
current_files: dict[str, dict] = {}
BATCH_SIZE = 12
PROBE_REVISION = 1
ACTIVE = {"scanning", "stopping", "applying"}


def setup(connection):
    connection.exec_driver_sql("""CREATE TABLE IF NOT EXISTS audio_user_folders (
        id TEXT PRIMARY KEY, title TEXT NOT NULL, prefix TEXT NOT NULL UNIQUE,
        origin TEXT NOT NULL DEFAULT 'manual')""")
    if "origin" not in {row[1] for row in connection.exec_driver_sql("PRAGMA table_info(audio_user_folders)")}:
        connection.exec_driver_sql("ALTER TABLE audio_user_folders ADD COLUMN origin TEXT NOT NULL DEFAULT 'manual'")
    connection.exec_driver_sql("""CREATE TABLE IF NOT EXISTS audio_scan_jobs (
        id TEXT PRIMARY KEY, status TEXT NOT NULL, folders TEXT NOT NULL, kind TEXT NOT NULL,
        total INTEGER NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        summary TEXT, error TEXT)""")
    connection.exec_driver_sql("""CREATE TABLE IF NOT EXISTS audio_scan_results (
        job TEXT NOT NULL, kind TEXT NOT NULL, file_id INTEGER NOT NULL, owner INTEGER NOT NULL,
        season INTEGER NOT NULL, episode INTEGER, title TEXT NOT NULL, path TEXT NOT NULL,
        code TEXT NOT NULL, tracks TEXT NOT NULL, stamp TEXT, reused INTEGER NOT NULL,
        PRIMARY KEY(job, kind, file_id))""")
    connection.exec_driver_sql("""CREATE TABLE IF NOT EXISTS audio_probe_cache (
        path TEXT PRIMARY KEY, stamp TEXT NOT NULL, tracks TEXT NOT NULL,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
    connection.exec_driver_sql("""CREATE TABLE IF NOT EXISTS audio_import_names (
        id INTEGER PRIMARY KEY, kind TEXT NOT NULL, owner INTEGER NOT NULL, season INTEGER NOT NULL,
        name TEXT NOT NULL, name_key TEXT NOT NULL, UNIQUE(kind,owner,season,name_key))""")
    connection.exec_driver_sql("""CREATE VIEW IF NOT EXISTS movie_dubbings_display AS
        SELECT id,media_type,media_id,name,'manual' AS source FROM dubbings WHERE media_type='movie'
        UNION ALL
        SELECT -a.id,'movie',a.owner,a.name,'file' FROM audio_import_names a WHERE a.kind='movies'
        AND NOT EXISTS (SELECT 1 FROM dubbings d WHERE d.media_type='movie' AND d.media_id=a.owner
                        AND klm_dub_key(d.name)=a.name_key)""")
    connection.exec_driver_sql("""CREATE VIEW IF NOT EXISTS season_dubbings_display AS
        SELECT id,show_id,season_number,name,position,dubbing_type,'manual' AS source FROM season_dubbings
        UNION ALL
        SELECT -a.id,a.owner,a.season,a.name,1000,NULL,'file' FROM audio_import_names a WHERE a.kind='series'
        AND NOT EXISTS (SELECT 1 FROM season_dubbings d WHERE d.show_id=a.owner AND d.season_number=a.season
                        AND klm_dub_key(d.name)=a.name_key)""")


def mark_interrupted():
    with sqlite_engine.begin() as connection:
        connection.execute(text("""UPDATE audio_scan_jobs SET status='stopped'
            WHERE status IN ('scanning','stopping','applying')"""))


def catalog(connection):
    return [dict(row) for row in connection.execute(text("""
        SELECT 'movies' kind,id file_id,id owner,-1 season,NULL episode,COALESCE(title,'') title,COALESCE(file_path,'') path FROM movies
        UNION ALL
        SELECT 'series',e.id,e.show_id,COALESCE(e.season_number,0),e.number,COALESCE(s.title,''),COALESCE(e.file_path,'')
        FROM episodes_local e JOIN shows s ON s.id=e.show_id
        ORDER BY kind,owner,season,episode,file_id""")).mappings()]


def group(row):
    return row["kind"], row["owner"], row["season"]


def kodi_folders(rows):
    result = {}
    for row in rows:
        parsed = lan_path(clean_path(row["path"]))
        if not parsed:
            continue
        host, path = parsed
        parts = path.strip("/").split("/")
        if len(parts) < 2:
            continue
        # A Synology volume and share can contain separate video sources.
        depth = min(3, len(parts) - 1) if re.fullmatch(r"volume\d+", parts[0], re.IGNORECASE) else 1
        prefix = f"nfs://{host}/" + "/".join(parts[:depth]) + "/"
        key = source_id(prefix)
        if key not in result:
            label = f"{parts[2]} · {parts[1]}" if depth == 3 else parts[depth - 1]
            result[key] = Source(key, label, prefix, None, "kodi")
    return result


def backing_directory(prefix, mounted):
    source = next((item for item in mounted if item.available and prefix.startswith(item.prefix)), None)
    if not source:
        return None
    try:
        directory = (source.directory / prefix.removeprefix(source.prefix)).resolve()
        return directory if directory.is_relative_to(source.directory) else None
    except (OSError, RuntimeError, ValueError):
        return None


def scan_sources(connection, rows):
    combined = kodi_folders(rows)
    mounted = sources()
    saved = [dict(row) for row in connection.execute(text("SELECT * FROM audio_user_folders ORDER BY rowid")).mappings()]
    imported_hosts = {address[0] for item in saved if item["origin"] == "xml"
                      if (address := lan_path(item["prefix"]))}
    for key, item in list(combined.items()):
        host, _ = lan_path(item.prefix)
        if host in imported_hosts:
            del combined[key]
    saved_prefixes = {item["prefix"] for item in saved}
    combined = {key: item for key, item in combined.items() if item.prefix not in saved_prefixes}
    for item in saved:
        combined[item["id"]] = Source(item["id"], item["title"], item["prefix"], None, item["origin"])
    for item in mounted:
        if not any(other.prefix.startswith(item.prefix) for other in combined.values()):
            combined[item.id] = item
    for key, item in list(combined.items()):
        if item.directory is None:
            directory = backing_directory(item.prefix, mounted)
            if directory and directory.is_dir():
                combined[key] = Source(item.id, item.title, item.prefix, directory, item.origin)
    return sorted(combined.values(), key=lambda item: (not item.available, item.directory is None, -len(item.prefix)))


def folders():
    with sqlite_engine.connect() as connection:
        rows = catalog(connection)
        configured = scan_sources(connection, rows)
    paths = [(row["kind"], clean_path(row["path"])) for row in rows]
    return [{"id": item.id, "title": item.title, "path": display_path(item.prefix),
             "available": item.available, "origin": item.origin,
             "movies": sum(kind == "movies" and path.startswith(item.prefix) for kind, path in paths),
             "episodes": sum(kind == "series" and path.startswith(item.prefix) for kind, path in paths)}
            for item in configured]


def validate_folder(address, known_hosts, mounted):
    cleaned = clean_path(address.strip()).rstrip("/") + "/"
    if len(cleaned) > 2048 or any(ord(char) < 32 for char in cleaned) or any(
        part in {".", ".."} for part in cleaned.split("/")
    ):
        raise ProbeError("invalid_nfs_folder")
    parsed = lan_path(cleaned)
    if parsed:
        host, path = parsed
        if host not in known_hosts and backing_directory(cleaned, mounted) is None:
            raise ProbeError("unknown_nfs_host")
        return f"nfs://{host}{path}/"
    if backing_directory(cleaned, mounted) is not None:
        return cleaned
    raise ProbeError("invalid_nfs_folder")


def catalog_hosts(rows):
    return {parsed[0] for row in rows if (parsed := lan_path(clean_path(row["path"])))}


def save_folder(address, title=None, folder_id=None):
    with sqlite_engine.begin() as connection:
        connection.exec_driver_sql("BEGIN IMMEDIATE")
        rows = catalog(connection)
        prefix = validate_folder(address, catalog_hosts(rows), sources())
        configured = scan_sources(connection, rows)
        current = next((item for item in configured if item.id == folder_id), None)
        if folder_id and current is None:
            raise ProbeError("folder_not_found")
        duplicate = next((item for item in configured if item.prefix == prefix and item.id != folder_id), None)
        if duplicate:
            if folder_id:
                raise ProbeError("folder_exists")
            return duplicate.id
        key = folder_id or source_id(prefix)
        existing = connection.execute(text("SELECT prefix FROM audio_user_folders WHERE id=:id"), {"id": key}).scalar()
        if not folder_id and existing and existing != prefix:
            key = uuid.uuid4().hex
            existing = None
        if existing is None and connection.execute(text("SELECT COUNT(*) FROM audio_user_folders")).scalar_one() >= 100:
            raise ProbeError("folder_limit")
        origin = "xml" if current and current.origin == "xml" else "manual"
        connection.execute(text("""INSERT INTO audio_user_folders(id,title,prefix,origin)
            VALUES(:id,:title,:prefix,:origin)
            ON CONFLICT(id) DO UPDATE SET title=excluded.title,prefix=excluded.prefix,origin=excluded.origin"""),
                           {"id": key, "title": (title or "").strip() or Path(prefix.rstrip("/")).name,
                            "prefix": prefix, "origin": origin})
        return key


def import_folders(payload):
    if re.search(r"<!\s*(?:DOCTYPE|ENTITY)\b", payload, re.IGNORECASE):
        raise ProbeError("invalid_sources_xml")
    try:
        document = ElementTree.fromstring(payload)
    except (ElementTree.ParseError, ValueError) as error:
        raise ProbeError("invalid_sources_xml") from error
    video = document.find("video") if document.tag == "sources" else None
    if video is None:
        raise ProbeError("invalid_sources_xml")
    with sqlite_engine.begin() as connection:
        connection.exec_driver_sql("BEGIN IMMEDIATE")
        rows = catalog(connection)
        hosts, mounted = catalog_hosts(rows), sources()
        saved = list(connection.execute(text("SELECT id,prefix FROM audio_user_folders")).mappings())
        ids = {row["id"] for row in saved}
        prefixes = {row["prefix"] for row in saved}
        added = skipped = 0
        for source in video.findall("source"):
            title = (source.findtext("name") or "").strip()[:100]
            for path in source.findall("path"):
                try:
                    prefix = validate_folder(path.text or "", hosts, mounted)
                except ProbeError:
                    skipped += 1
                    continue
                key = source_id(prefix)
                if key in ids or prefix in prefixes:
                    continue
                if len(ids) >= 100:
                    skipped += 1
                    continue
                connection.execute(text("""INSERT INTO audio_user_folders(id,title,prefix,origin)
                    VALUES(:id,:title,:prefix,'xml')"""),
                                   {"id": key, "title": title or Path(prefix.rstrip("/")).name, "prefix": prefix})
                ids.add(key)
                prefixes.add(prefix)
                added += 1
        return {"added": added, "skipped": skipped}


def remove_folder(folder_id):
    with sqlite_engine.begin() as connection:
        result = connection.execute(text("DELETE FROM audio_user_folders WHERE id=:id"), {"id": folder_id})
        return bool(result.rowcount)


def read_job(connection, job_id=None):
    query = "WHERE id=:id" if job_id else "ORDER BY rowid DESC LIMIT 1"
    row = connection.execute(text(f"SELECT * FROM audio_scan_jobs {query}"), {"id": job_id}).mappings().first()
    if not row:
        return None
    result = dict(row)
    result["folders"] = json.loads(row["folders"])
    result["summary"] = json.loads(row["summary"]) if row["summary"] else None
    result.update(connection.execute(text("""SELECT COUNT(*) processed,COALESCE(SUM(reused),0) cached,
        COUNT(CASE WHEN code<>'ok' THEN 1 END) warnings,
        COALESCE(SUM(json_array_length(tracks)),0) tracks,
        COUNT(CASE WHEN reused=0 AND stamp IS NOT NULL THEN 1 END) probed
        FROM audio_scan_results WHERE job=:job"""), {"job": row["id"]}).mappings().one())
    with file_lock:
        result["current"] = list(current_files.get(row["id"], {}).values())
    return result


def job(job_id=None):
    with sqlite_engine.connect() as connection:
        return read_job(connection, job_id)


def recent_jobs():
    with sqlite_engine.connect() as connection:
        return [dict(row) for row in connection.execute(text(
            "SELECT id,status,total,created_at FROM audio_scan_jobs ORDER BY rowid DESC LIMIT 10"
        )).mappings()]


def update(job_id, status, *, summary=None, error=None):
    with sqlite_engine.begin() as connection:
        connection.execute(text("UPDATE audio_scan_jobs SET status=:status,summary=:summary,error=:error WHERE id=:id"),
                           {"id": job_id, "status": status, "summary": json.dumps(summary) if summary is not None else None,
                            "error": error})


def start(folder_ids, kind, force=False, file_id=None):
    global stop_event
    with gate:
        previous = job()
        if previous and previous["status"] in ACTIVE:
            return previous
        with sqlite_engine.connect() as connection:
            all_rows = catalog(connection)
            configured = scan_sources(connection, all_rows)
        prefixes = [source.prefix for source in configured if source.id in folder_ids]
        if len(prefixes) != len(set(folder_ids)) or not prefixes:
            raise ProbeError("choose_folders")
        if any(not source.available for source in configured if source.id in folder_ids):
            raise ProbeError("choose_folders")
        rows = [row for row in all_rows if kind == "all" or row["kind"] == kind]
        selected = [row for row in rows if any(clean_path(row["path"]).startswith(prefix) for prefix in prefixes)]
        selected_groups = {group(row) for row in selected}
        selected.extend(row for row in rows if not row["path"] and group(row) in selected_groups)
        if file_id is not None:
            selected = [row for row in selected if row["file_id"] == file_id and row["kind"] == kind]
            if not selected:
                raise ProbeError("choose_folders")
        job_id = uuid.uuid4().hex
        with sqlite_engine.begin() as connection:
            connection.execute(text("INSERT INTO audio_scan_jobs(id,status,folders,kind,total) VALUES(:id,'scanning',:folders,:kind,:total)"),
                               {"id": job_id, "folders": json.dumps(folder_ids), "kind": kind, "total": len(selected)})
            connection.execute(text("""DELETE FROM audio_scan_results WHERE job IN
                (SELECT id FROM audio_scan_jobs ORDER BY rowid DESC LIMIT -1 OFFSET 10)"""))
            connection.execute(text("DELETE FROM audio_scan_jobs WHERE id IN (SELECT id FROM audio_scan_jobs ORDER BY rowid DESC LIMIT -1 OFFSET 10)"))
        stop_event = Event()
        Thread(target=run, args=(job_id, selected, configured, force, stop_event), daemon=True).start()
        return job(job_id)


def stop(job_id):
    with gate:
        current = job(job_id)
        if current and current["status"] == "scanning" and stop_event:
            update(job_id, "stopping")
            stop_event.set()
        return job(job_id)


def stamp_for(media):
    return signature([PROBE_REVISION, media.fingerprint])


def inspect(raw_path, configured, cache, force, event):
    media = None
    stamp = None
    try:
        if event.is_set():
            return None
        source = source_for(raw_path, configured)
        if not source:
            raise ProbeError("no_path")
        media = input_for(raw_path, source)
        stamp = stamp_for(media)
        key = media.cache_key
        prior = cache.get(key)
        reused = not force and prior is not None and prior["stamp"] == stamp
        tracks = json.loads(prior["tracks"]) if reused else probe(media, event)
        if not reused and input_for(raw_path, source).fingerprint != media.fingerprint:
            raise ProbeError("changed")
        code = "ok" if tracks and all(track["name"] for track in tracks) else ("unnamed" if tracks else "no_audio")
        return code, tracks, stamp, bool(reused), key
    except ProbeError as error:
        if error.code == "stopped":
            return None
        return error.code, [], stamp, False, None


def inspect_current(job_id, row, configured, cache, force, event):
    with file_lock:
        current_files.setdefault(job_id, {})[row["path"]] = {
            "title": row["title"], "season": row["season"], "episode": row["episode"]}
    try:
        return inspect(row["path"], configured, cache, force, event)
    finally:
        with file_lock:
            del current_files[job_id][row["path"]]
            if not current_files[job_id]:
                del current_files[job_id]


def run(job_id, rows, configured, force, event):
    try:
        with sqlite_engine.connect() as connection:
            cache = {row["path"]: dict(row) for row in connection.execute(text("SELECT * FROM audio_probe_cache")).mappings()}
        done = {}
        with ThreadPoolExecutor(max_workers=2) as pool:
            for offset in range(0, len(rows), BATCH_SIZE):
                if event.is_set():
                    break
                batch = rows[offset:offset + BATCH_SIZE]
                unique = {row["path"]: row for row in batch if row["path"] not in done}
                futures = {path: pool.submit(inspect_current, job_id, row, configured, cache, force, event)
                           for path, row in unique.items()}
                results, saves = [], []
                for row in batch:
                    path = row["path"]
                    previous = path in done
                    if not previous:
                        done[path] = futures[path].result()
                    result = done[path]
                    if result is None:
                        continue
                    code, tracks, stamp, reused, cache_key = result
                    encoded = json.dumps(tracks, ensure_ascii=False)
                    results.append(dict(row, job=job_id, code=code, tracks=encoded, stamp=stamp,
                                        reused=int(bool(cache_key) and (reused or previous))))
                    if cache_key and not (reused or previous):
                        saves.append({"path": cache_key, "stamp": stamp, "tracks": encoded})
                with sqlite_engine.begin() as connection:
                    if results:
                        connection.execute(text("""INSERT INTO audio_scan_results
                            (job,kind,file_id,owner,season,episode,title,path,code,tracks,stamp,reused)
                            VALUES (:job,:kind,:file_id,:owner,:season,:episode,:title,:path,:code,:tracks,:stamp,:reused)"""), results)
                    if saves:
                        connection.execute(text("""INSERT INTO audio_probe_cache(path,stamp,tracks) VALUES(:path,:stamp,:tracks)
                            ON CONFLICT(path) DO UPDATE SET stamp=excluded.stamp,tracks=excluded.tracks,updated_at=CURRENT_TIMESTAMP"""), saves)
        with gate:
            update(job_id, "stopped" if event.is_set() else "ready")
    except Exception:
        log.exception("Audio scan could not finish")
        with gate:
            update(job_id, "failed", error="scan_failed")


def evidence(connection, job_id):
    found = defaultdict(list)
    for row in connection.execute(text("SELECT * FROM audio_scan_results WHERE job=:job ORDER BY episode,file_id"),
                                  {"job": job_id}).mappings():
        found[group(row)].append(dict(row, tracks=json.loads(row["tracks"])))
    return found


def differences(connection, found):
    active = defaultdict(dict)
    for row in catalog(connection):
        if group(row) in found:
            active[group(row)][row["file_id"]] = row["path"]
    imported = defaultdict(dict)
    for row in connection.execute(text("SELECT * FROM audio_import_names")).mappings():
        imported[group(row)][row["name_key"]] = row["name"]
    manual = defaultdict(dict)
    for row in connection.execute(text("""SELECT 'movies' kind,media_id owner,-1 season,name FROM dubbings WHERE media_type='movie'
        UNION ALL SELECT 'series',show_id,season_number,name FROM season_dubbings""")).mappings():
        manual[group(row)][name_key(row["name"])] = row["name"]
    groups = []
    for key, rows in found.items():
        kind, owner, season = key
        current = [row for row in rows if active[key].get(row["file_id"]) == row["path"]]
        if not current:
            continue
        reliable = len(current) == len(active[key]) and all(row["code"] == "ok" for row in current)
        names, coverage = {}, defaultdict(int)
        for row in current:
            file_names = {name_key(track["name"]): track["name"] for track in row["tracks"] if track["name"]}
            names.update({k: imported[key].get(k, v) for k, v in file_names.items()})
            for name in file_names:
                coverage[name] += 1
        after = names if reliable else imported[key] | names
        before_view = manual[key] | {k: name for k, name in imported[key].items() if k not in manual[key]}
        after_view = manual[key] | {k: name for k, name in after.items() if k not in manual[key]}
        added = [name for k, name in after_view.items() if k not in before_view]
        removed = [name for k, name in before_view.items() if k not in after_view]
        groups.append({"kind": kind, "owner": owner, "season": season, "title": current[0]["title"],
                       "reliable": reliable, "total": len(active[key]), "checked": len(current),
                       "before": list(before_view.values()), "after": list(after_view.values()),
                       "added": added, "removed": removed, "next": after,
                       "changes": after != imported[key],
                       "coverage": [{"name": after_view[k], "files": n} for k, n in coverage.items()]})
    return groups


def report(job_id, page, warnings=False):
    with sqlite_engine.connect() as connection:
        current = read_job(connection, job_id)
        if not current:
            return None
        offset = (page - 1) * 30
        if warnings:
            rows = connection.execute(text("""SELECT kind,file_id,owner,season,episode,title,path,code,tracks FROM audio_scan_results
                WHERE job=:job AND code<>'ok' ORDER BY title,season,episode LIMIT 30 OFFSET :offset"""),
                                      {"job": job_id, "offset": offset}).mappings()
            return {"total": current["warnings"], "items": [dict(row, path=display_path(row["path"]),
                                                                 tracks=json.loads(row["tracks"])) for row in rows]}
        if current["status"] == "applied":
            groups = current["summary"]["groups"]
        else:
            groups = differences(connection, evidence(connection, job_id))
        groups = [row for row in groups if row["changes"] or not row["reliable"]]
        groups.sort(key=lambda row: (row["title"].casefold(), row["season"]))
        return {"total": len(groups), "changed": sum(row["changes"] for row in groups),
                "partial": any(not row["reliable"] for row in groups),
                "revision": signature(groups),
                "items": [public_diff(row) for row in groups[offset:offset + 30]]}


def public_diff(row):
    return {key: value for key, value in row.items() if key != "next"}


def apply(job_id, skip_warnings, revision):
    with gate:
        current = job(job_id)
        if not current:
            return None
        if current["status"] in {"applied", "applying"}:
            return current
        if current["status"] not in {"ready", "stopped"}:
            raise ProbeError("not_ready")
        if (current["warnings"] or current["processed"] < current["total"]) and not skip_warnings:
            raise ProbeError("confirm_partial")
        latest = job()
        if latest["status"] in ACTIVE:
            raise ProbeError("not_ready")
        update(job_id, "applying")
        Thread(target=save, args=(job_id, current["status"], skip_warnings, revision), daemon=True).start()
        return job(job_id)


def save(job_id, previous_status, skip_warnings, revision):
    try:
        with sqlite_engine.connect() as connection:
            configured = scan_sources(connection, catalog(connection))
            found = evidence(connection, job_id)
            preview = differences(connection, found)
        preview_rows = [row for row in preview if row["changes"] or not row["reliable"]]
        preview_rows.sort(key=lambda row: (row["title"].casefold(), row["season"]))
        if signature(preview_rows) != revision:
            raise ProbeError("stale_report")
        if not skip_warnings and any(not row["reliable"] for row in preview):
            raise ProbeError("confirm_partial")
        stamps = {}
        for change in preview:
            if not change["changes"]:
                continue
            for row in found[group(change)]:
                if not row["tracks"]:
                    continue
                path = row["path"]
                mapped = source_for(path, configured)
                try:
                    if path not in stamps:
                        stamps[path] = stamp_for(input_for(path, mapped)) if mapped else None
                except ProbeError:
                    stamps[path] = None
                if stamps[path] != row["stamp"]:
                    raise ProbeError("stale_report")
        with sqlite_engine.begin() as connection:
            connection.exec_driver_sql("BEGIN IMMEDIATE")
            changes = differences(connection, found)
            if changes != preview:
                raise ProbeError("stale_report")
            for row in changes:
                if not row["changes"]:
                    continue
                params = {"kind": row["kind"], "owner": row["owner"], "season": row["season"]}
                existing = connection.execute(text("""SELECT name_key FROM audio_import_names
                    WHERE kind=:kind AND owner=:owner AND season=:season"""), params).scalars()
                removed = [dict(params, name_key=key) for key in existing if key not in row["next"]]
                if removed:
                    connection.execute(text("""DELETE FROM audio_import_names
                        WHERE kind=:kind AND owner=:owner AND season=:season AND name_key=:name_key"""), removed)
                if row["next"]:
                    connection.execute(text("""INSERT INTO audio_import_names(kind,owner,season,name,name_key)
                        VALUES(:kind,:owner,:season,:name,:name_key) ON CONFLICT(kind,owner,season,name_key) DO NOTHING"""),
                                       [dict(params, name=value, name_key=key) for key, value in row["next"].items()])
            visible = [row for row in changes if row["added"] or row["removed"]]
            summary = {"movies": sum(row["kind"] == "movies" for row in visible),
                       "shows": len({row["owner"] for row in visible if row["kind"] == "series"}),
                       "seasons": sum(row["kind"] == "series" for row in visible),
                       "added": sum(len(row["added"]) for row in visible), "removed": sum(len(row["removed"]) for row in visible),
                       "groups": [public_diff(row) for row in changes if row["changes"] or not row["reliable"]]}
            connection.execute(text("UPDATE audio_scan_jobs SET status='applied',summary=:summary WHERE id=:id"),
                               {"id": job_id, "summary": json.dumps(summary, ensure_ascii=False)})
    except ProbeError as error:
        update(job_id, previous_status, error=error.code)
    except Exception:
        log.exception("Audio scan import could not be saved")
        update(job_id, previous_status, error="apply_failed")
