"""Persist scan results separately from user-entered dubbings."""

import json
import logging
import re
import uuid
from collections import defaultdict, deque
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from threading import BoundedSemaphore, Event, Lock, Thread
from xml.etree import ElementTree

from sqlalchemy import text

from app.db.sqlite import sqlite_engine
from app.services.audio_nfs import lan_path
from app.services.audio_probe import (
    ProbeError, Source, clean_path, display_path, dubbed_tracks, excluded_dubbing_name, input_for, name_key, probe, signature,
    source_contains, source_for, source_id, sources,
)


log = logging.getLogger("uvicorn.error")
gate = Lock()
stop_event: Event | None = None
file_lock = Lock()
current_files: dict[str, dict] = {}
BATCH_SIZE = 12
PROBE_REVISION = 1
TRACK_METADATA_REVISION = 2
ACTIVE = {"scanning", "stopping", "applying"}


def setup(connection):
    if "dubbing_type" not in {row[1] for row in connection.exec_driver_sql("PRAGMA table_info(dubbings)")}:
        connection.exec_driver_sql("ALTER TABLE dubbings ADD COLUMN dubbing_type TEXT")
    connection.exec_driver_sql("""CREATE TABLE IF NOT EXISTS audio_user_folders (
        id TEXT PRIMARY KEY, title TEXT NOT NULL, prefix TEXT NOT NULL UNIQUE,
        origin TEXT NOT NULL DEFAULT 'manual')""")
    if "origin" not in {row[1] for row in connection.exec_driver_sql("PRAGMA table_info(audio_user_folders)")}:
        connection.exec_driver_sql("ALTER TABLE audio_user_folders ADD COLUMN origin TEXT NOT NULL DEFAULT 'manual'")
    connection.exec_driver_sql("CREATE TABLE IF NOT EXISTS audio_hidden_folders (prefix TEXT PRIMARY KEY)")
    connection.exec_driver_sql("""CREATE TABLE IF NOT EXISTS audio_scan_jobs (
        id TEXT PRIMARY KEY, status TEXT NOT NULL, folders TEXT NOT NULL, kind TEXT NOT NULL,
        total INTEGER NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        summary TEXT, error TEXT, finished_at TEXT, pending INTEGER)""")
    job_columns = {row[1] for row in connection.exec_driver_sql("PRAGMA table_info(audio_scan_jobs)")}
    if "finished_at" not in job_columns:
        connection.exec_driver_sql("ALTER TABLE audio_scan_jobs ADD COLUMN finished_at TEXT")
    if "pending" not in job_columns:
        connection.exec_driver_sql("ALTER TABLE audio_scan_jobs ADD COLUMN pending INTEGER")
    connection.exec_driver_sql("""CREATE TABLE IF NOT EXISTS audio_scan_folder_runs (
        job TEXT NOT NULL, folder TEXT NOT NULL, prefix TEXT NOT NULL, total INTEGER NOT NULL,
        PRIMARY KEY(job, folder))""")
    connection.exec_driver_sql("""CREATE TABLE IF NOT EXISTS audio_scan_folder_history (
        prefix TEXT PRIMARY KEY, finished_at TEXT NOT NULL)""")
    connection.exec_driver_sql("""CREATE TABLE IF NOT EXISTS audio_scan_results (
        job TEXT NOT NULL, kind TEXT NOT NULL, file_id INTEGER NOT NULL, owner INTEGER NOT NULL,
        season INTEGER NOT NULL, episode INTEGER, title TEXT NOT NULL, path TEXT NOT NULL,
        code TEXT NOT NULL, tracks TEXT NOT NULL, stamp TEXT, reused INTEGER NOT NULL, folders TEXT NOT NULL DEFAULT '[]',
        PRIMARY KEY(job, kind, file_id))""")
    if "folders" not in {row[1] for row in connection.exec_driver_sql("PRAGMA table_info(audio_scan_results)")}:
        connection.exec_driver_sql("ALTER TABLE audio_scan_results ADD COLUMN folders TEXT NOT NULL DEFAULT '[]'")
    connection.exec_driver_sql("""CREATE TABLE IF NOT EXISTS audio_probe_cache (
        path TEXT PRIMARY KEY, stamp TEXT NOT NULL, tracks TEXT NOT NULL,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, metadata_revision INTEGER NOT NULL DEFAULT 1)""")
    if "metadata_revision" not in {row[1] for row in connection.exec_driver_sql("PRAGMA table_info(audio_probe_cache)")}:
        connection.exec_driver_sql("ALTER TABLE audio_probe_cache ADD COLUMN metadata_revision INTEGER NOT NULL DEFAULT 1")
    connection.exec_driver_sql("""CREATE TABLE IF NOT EXISTS audio_import_names (
        id INTEGER PRIMARY KEY, kind TEXT NOT NULL, owner INTEGER NOT NULL, season INTEGER NOT NULL,
        name TEXT NOT NULL, name_key TEXT NOT NULL, UNIQUE(kind,owner,season,name_key))""")
    connection.exec_driver_sql("""CREATE TABLE IF NOT EXISTS audio_dubbing_overrides (
        kind TEXT NOT NULL, owner INTEGER NOT NULL, season INTEGER NOT NULL, name_key TEXT NOT NULL,
        name TEXT, dubbing_type TEXT, PRIMARY KEY(kind,owner,season,name_key))""")
    connection.exec_driver_sql("""CREATE TABLE IF NOT EXISTS audio_applied_file_stamps (
        kind TEXT NOT NULL, file_id INTEGER NOT NULL, path TEXT NOT NULL, stamp TEXT NOT NULL,
        PRIMARY KEY(kind,file_id))""")
    # Expand the summary once per job instead of walking its groups again for every file.
    connection.exec_driver_sql("""WITH changed_groups AS MATERIALIZED (
        SELECT j.id job,j.rowid job_order,json_extract(g.value,'$.kind') kind,
               json_extract(g.value,'$.owner') owner,json_extract(g.value,'$.season') season
        FROM audio_scan_jobs j, json_each(j.summary,'$.groups') g
        WHERE j.status='applied' AND json_extract(g.value,'$.changes') = 1
    )
        INSERT OR IGNORE INTO audio_applied_file_stamps(kind,file_id,path,stamp)
        SELECT r.kind,r.file_id,r.path,r.stamp FROM audio_scan_results r
        JOIN changed_groups g ON g.job=r.job AND g.kind=r.kind AND g.owner=r.owner AND g.season=r.season
        WHERE r.stamp IS NOT NULL AND r.code IN ('ok','unnamed')
        ORDER BY g.job_order DESC""")
    connection.exec_driver_sql("""CREATE VIEW IF NOT EXISTS audio_import_display AS
        SELECT a.id,a.kind,a.owner,a.season,a.name_key,
               CASE WHEN o.name_key IS NULL THEN a.name ELSE o.name END name,o.dubbing_type
        FROM audio_import_names a LEFT JOIN audio_dubbing_overrides o USING(kind,owner,season,name_key)
        WHERE (o.name_key IS NULL OR o.name IS NOT NULL) AND NOT klm_dub_excluded(a.name)""")
    connection.exec_driver_sql("DROP VIEW IF EXISTS movie_dubbings_visible")
    connection.exec_driver_sql("DROP VIEW IF EXISTS season_dubbings_visible")
    connection.exec_driver_sql("""CREATE VIEW movie_dubbings_visible AS
        SELECT id,media_type,media_id,name,'manual' AS source,COALESCE(dubbing_type,klm_dub_type(name)) dubbing_type,
               klm_dub_key(name) AS name_key
        FROM dubbings WHERE media_type='movie' AND NOT klm_dub_excluded(name)
        UNION ALL
        SELECT -a.id,'movie',a.owner,a.name,'file',COALESCE(a.dubbing_type,klm_dub_type(a.name)),a.name_key
        FROM audio_import_display a WHERE a.kind='movies'
        AND NOT EXISTS (SELECT 1 FROM dubbings d WHERE d.media_type='movie' AND d.media_id=a.owner
                        AND klm_dub_key(d.name)=klm_dub_key(a.name))
        AND NOT EXISTS (SELECT 1 FROM audio_import_display b WHERE b.kind=a.kind AND b.owner=a.owner
                        AND b.season=a.season AND b.id<a.id AND klm_dub_key(b.name)=klm_dub_key(a.name))""")
    connection.exec_driver_sql("""CREATE VIEW season_dubbings_visible AS
        SELECT id,show_id,season_number,name,position,dubbing_type,'manual' AS source FROM season_dubbings
        WHERE NOT klm_dub_excluded(name)
        UNION ALL
        SELECT -a.id,a.owner,a.season,a.name,1000,a.dubbing_type,'file'
        FROM audio_import_display a WHERE a.kind='series'
        AND NOT EXISTS (SELECT 1 FROM season_dubbings d WHERE d.show_id=a.owner AND d.season_number=a.season
                        AND klm_dub_key(d.name)=klm_dub_key(a.name))
        AND NOT EXISTS (SELECT 1 FROM audio_import_display b WHERE b.kind=a.kind AND b.owner=a.owner
                        AND b.season=a.season AND b.id<a.id AND klm_dub_key(b.name)=klm_dub_key(a.name))""")


def mark_interrupted():
    with sqlite_engine.begin() as connection:
        connection.execute(text("""UPDATE audio_scan_jobs SET status='stopped', finished_at=COALESCE(finished_at,CURRENT_TIMESTAMP)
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
    hidden = set(connection.execute(text("SELECT prefix FROM audio_hidden_folders")).scalars())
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
    return sorted((item for item in combined.values() if item.prefix not in hidden),
                  key=lambda item: (not item.available, item.directory is None, -len(item.prefix)))


def folders():
    with sqlite_engine.connect() as connection:
        rows = catalog(connection)
        configured = scan_sources(connection, rows)
        history = dict(connection.execute(text("SELECT prefix,finished_at FROM audio_scan_folder_history")).all())
        legacy = dict(connection.execute(text("""SELECT f.value,MAX(j.created_at)
            FROM audio_scan_jobs j, json_each(j.folders) f
            WHERE j.finished_at IS NULL AND j.status IN ('ready','applied')
            GROUP BY f.value""")).all())
    paths = [(row["kind"], clean_path(row["path"])) for row in rows]
    items = []
    for item in configured:
        movies = episodes = 0
        for kind, path in paths:
            if source_contains(path, item.prefix):
                movies += kind == "movies"
                episodes += kind == "series"
        content_kind = "mixed" if movies and episodes else "movies" if movies else "series" if episodes else None
        items.append({"id": item.id, "title": item.title, "path": display_path(item.prefix),
                      "available": item.available, "origin": item.origin, "content_kind": content_kind,
                      "last_scan_at": history.get(item.prefix) or legacy.get(item.id),
                      "movies": movies, "episodes": episodes})
    return sorted(items, key=lambda item: item["last_scan_at"] or "", reverse=True)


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
        connection.execute(text("DELETE FROM audio_hidden_folders WHERE prefix=:prefix"), {"prefix": prefix})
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
                connection.execute(text("DELETE FROM audio_hidden_folders WHERE prefix=:prefix"), {"prefix": prefix})
                ids.add(key)
                prefixes.add(prefix)
                added += 1
        return {"added": added, "skipped": skipped}


def remove_folder(folder_id):
    with sqlite_engine.begin() as connection:
        connection.exec_driver_sql("BEGIN IMMEDIATE")
        rows = catalog(connection)
        current = next((item for item in scan_sources(connection, rows) if item.id == folder_id), None)
        if current is None:
            return False
        connection.execute(text("DELETE FROM audio_user_folders WHERE id=:id"), {"id": folder_id})
        # If an auto-detected folder was narrowed by editing it, hide its original path too.
        generated = kodi_folders(rows).get(folder_id)
        mounted = (item.prefix for item in sources() if item.id == folder_id)
        prefixes = {current.prefix, *mounted}
        if generated:
            prefixes.add(generated.prefix)
        connection.execute(text("INSERT OR IGNORE INTO audio_hidden_folders(prefix) VALUES(:prefix)"),
                           [{"prefix": prefix} for prefix in prefixes])
        return True


def read_job(connection, job_id=None):
    query = ("WHERE id=:id" if job_id else
             "ORDER BY CASE WHEN status IN ('scanning','stopping','applying') THEN 0 ELSE 1 END,rowid DESC LIMIT 1")
    row = connection.execute(text(f"SELECT * FROM audio_scan_jobs {query}"), {"id": job_id}).mappings().first()
    if not row:
        return None
    result = dict(row)
    result["folders"] = json.loads(row["folders"])
    result["summary"] = json.loads(row["summary"]) if row["summary"] else None
    ended = row["finished_at"]
    start = datetime.fromisoformat(row["created_at"]).replace(tzinfo=timezone.utc)
    if ended or row["status"] in {"scanning", "stopping"}:
        stop_time = datetime.fromisoformat(ended).replace(tzinfo=timezone.utc) if ended else datetime.now(timezone.utc)
        result["elapsed_seconds"] = max(0, int((stop_time - start).total_seconds()))
    else:
        result["elapsed_seconds"] = None
    result.update(connection.execute(text("""SELECT COUNT(*) processed,COALESCE(SUM(reused),0) cached,
        COUNT(CASE WHEN code<>'ok' THEN 1 END) warnings,
        COALESCE(SUM(json_array_length(tracks)),0) tracks,
        COUNT(CASE WHEN reused=0 AND stamp IS NOT NULL THEN 1 END) probed
        FROM audio_scan_results WHERE job=:job"""), {"job": row["id"]}).mappings().one())
    result["folder_progress"] = [dict(scope, path=display_path(scope["path"])) for scope in connection.execute(text("""SELECT run.folder AS id,run.prefix AS path,
        run.total, COALESCE(counts.processed,0) processed, COALESCE(counts.warnings,0) warnings,
        COALESCE(counts.probed,0) probed, COALESCE(counts.cached,0) cached, COALESCE(counts.tracks,0) tracks
        FROM audio_scan_folder_runs run LEFT JOIN (
            SELECT f.value folder, COUNT(*) processed, COUNT(CASE WHEN r.code<>'ok' THEN 1 END) warnings,
                COUNT(CASE WHEN r.reused=0 AND r.stamp IS NOT NULL THEN 1 END) probed,
                SUM(r.reused) cached, SUM(json_array_length(r.tracks)) tracks
            FROM audio_scan_results r, json_each(r.folders) f WHERE r.job=:job GROUP BY f.value
        ) counts ON counts.folder=run.folder WHERE run.job=:job"""), {"job": row["id"]}).mappings()]
    with file_lock:
        result["current"] = list(current_files.get(row["id"], {}).values())
    return result


def job(job_id=None):
    with sqlite_engine.connect() as connection:
        return read_job(connection, job_id)


def recent_jobs(folder_id=None):
    with sqlite_engine.connect() as connection:
        source = None
        if folder_id:
            source = next((item for item in scan_sources(connection, catalog(connection)) if item.id == folder_id), None)
            if source is None:
                return []
        scoped_jobs = """SELECT j.id,j.status,j.total,j.created_at FROM audio_scan_jobs j
            WHERE (:folder IS NULL OR (
                EXISTS (SELECT 1 FROM json_each(j.folders) WHERE value=:folder)
                AND NOT EXISTS (SELECT 1 FROM audio_scan_folder_runs r
                                WHERE r.job=j.id AND r.folder=:folder AND r.prefix<>:prefix)
            ))"""
        params = {"folder": folder_id, "prefix": source.prefix if source else None}
        recent = [dict(row) for row in connection.execute(text(
            scoped_jobs + " ORDER BY j.rowid DESC LIMIT 10"), params).mappings()]
        if source:
            candidates = connection.execute(text(scoped_jobs + """
                AND j.status IN ('ready','stopped') AND j.pending IS NOT 0
                AND j.error IS NOT 'stale_report' ORDER BY j.rowid DESC"""), params).mappings()
            pending = next((dict(row) for row in candidates if has_pending_changes(connection, row["id"])), None)
            if pending:
                match = next((row for row in recent if row["id"] == pending["id"]), None)
                if match is None:
                    recent.append(dict(pending, pending=True))
                else:
                    match["pending"] = True
        return recent


def history_page(page):
    with sqlite_engine.connect() as connection:
        total = connection.scalar(text("SELECT COUNT(*) FROM audio_scan_jobs"))
        jobs = [dict(row) for row in connection.execute(text("""SELECT j.id,j.status,j.total,j.folders,j.created_at,j.finished_at,
            (SELECT COUNT(*) FROM audio_scan_results AS r WHERE r.job=j.id) AS processed
            FROM audio_scan_jobs AS j ORDER BY j.rowid DESC LIMIT 20 OFFSET :offset"""),
                                                        {"offset": (page - 1) * 20}).mappings()]
        scopes = defaultdict(dict)
        for row in connection.execute(text("""SELECT job,folder,prefix FROM audio_scan_folder_runs
            WHERE job IN (SELECT value FROM json_each(:ids))"""),
                                      {"ids": json.dumps([job["id"] for job in jobs])}).mappings():
            scopes[row["job"]][row["folder"]] = display_path(row["prefix"])
        for job in jobs:
            job["folders"] = [{"id": folder, "path": scopes[job["id"]].get(folder)}
                              for folder in json.loads(job["folders"])]
    return {"items": jobs, "total": total, "per_page": 20}


def update(job_id, status, *, summary=None, error=None):
    with sqlite_engine.begin() as connection:
        connection.execute(text("""UPDATE audio_scan_jobs SET status=:status,summary=:summary,error=:error,
            pending=CASE WHEN :error='stale_report' THEN 0 ELSE pending END,
            finished_at=CASE WHEN :status IN ('ready','stopped','failed','applying') THEN COALESCE(finished_at,CURRENT_TIMESTAMP)
                             ELSE finished_at END WHERE id=:id"""),
                           {"id": job_id, "status": status, "summary": json.dumps(summary) if summary is not None else None,
                            "error": error})
        if status in {"ready", "stopped", "applying"} and error is None:
            if status != "applying":
                connection.execute(text("UPDATE audio_scan_jobs SET pending=:pending WHERE id=:id"),
                                   {"pending": has_pending_changes(connection, job_id), "id": job_id})
            connection.execute(text("""INSERT INTO audio_scan_folder_history(prefix,finished_at)
                SELECT r.prefix,j.finished_at FROM audio_scan_folder_runs r
                JOIN audio_scan_jobs j ON j.id=r.job WHERE r.job=:id AND EXISTS (
                    SELECT 1 FROM audio_scan_results s, json_each(s.folders) f
                    WHERE s.job=r.job AND f.value=r.folder
                )
                ON CONFLICT(prefix) DO UPDATE SET finished_at=MAX(finished_at,excluded.finished_at)"""), {"id": job_id})


def start(folder_ids, kind, force=False, file_id=None, *, auto_apply=False):
    global stop_event
    with gate:
        previous = job()
        if previous and previous["status"] in ACTIVE:
            return previous
        with sqlite_engine.connect() as connection:
            all_rows = catalog(connection)
            configured = scan_sources(connection, all_rows)
        chosen = [source for source in configured if source.id in folder_ids]
        if not chosen or len(chosen) != len(set(folder_ids)) or any(not source.available for source in chosen):
            raise ProbeError("choose_folders")
        rows = [row for row in all_rows if kind == "all" or row["kind"] == kind]
        selected, groups = [], defaultdict(set)
        for row in rows:
            path = clean_path(row["path"])
            matches = [source.id for source in chosen if source_contains(path, source.prefix)]
            if matches:
                selected.append(dict(row, folders=matches))
                groups[group(row)].update(matches)
        selected.extend(dict(row, folders=sorted(groups[group(row)]))
                        for row in rows if not row["path"] and group(row) in groups)
        if file_id is not None:
            selected = [row for row in selected if row["file_id"] == file_id and row["kind"] == kind]
            if not selected:
                raise ProbeError("choose_folders")
        job_id = uuid.uuid4().hex
        with sqlite_engine.begin() as connection:
            connection.execute(text("INSERT INTO audio_scan_jobs(id,status,folders,kind,total) VALUES(:id,'scanning',:folders,:kind,:total)"),
                               {"id": job_id, "folders": json.dumps(folder_ids), "kind": kind, "total": len(selected)})
            totals = defaultdict(int)
            for row in selected:
                for folder in row["folders"]:
                    totals[folder] += 1
            connection.execute(text("""INSERT INTO audio_scan_folder_runs(job,folder,prefix,total)
                VALUES (:job,:folder,:prefix,:total)"""),
                [{"job":job_id,"folder":source.id,"prefix":source.prefix,"total":totals[source.id]} for source in chosen])
        stop_event = Event()
        Thread(target=run, args=(job_id, selected, configured, force, stop_event, auto_apply), daemon=True).start()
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


def inspect(job_id, row, configured, cache, force, event):
    raw_path = row["path"]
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
        raw_tracks = json.loads(prior["tracks"]) if reused else []
        if reused and prior["metadata_revision"] < TRACK_METADATA_REVISION:
            reused = all(track["name"] for track in dubbed_tracks(raw_tracks))
        if not reused:
            with file_lock:
                current_files.setdefault(job_id, {})[raw_path] = {
                    "title": row["title"], "season": row["season"], "episode": row["episode"], "folders": row["folders"]}
            try:
                raw_tracks = probe(media, event)
                if input_for(raw_path, source).fingerprint != media.fingerprint:
                    raise ProbeError("changed")
            finally:
                with file_lock:
                    del current_files[job_id][raw_path]
                    if not current_files[job_id]:
                        del current_files[job_id]
        tracks = dubbed_tracks(raw_tracks)
        code = "ok" if raw_tracks and all(track["name"] for track in tracks) else ("unnamed" if tracks else "no_audio")
        return code, tracks, stamp, bool(reused), key, raw_tracks
    except ProbeError as error:
        if error.code == "stopped":
            return None
        return error.code, [], stamp, False, None, []


def inspect_current(job_id, row, configured, cache, force, event, slots):
    with slots:
        if event.is_set():
            return None
        return inspect(job_id, row, configured, cache, force, event)


def disk_order(rows, configured):
    pending = defaultdict(deque)
    keys = {}
    for row in rows:
        raw_path = row["path"]
        if raw_path not in keys:
            source = source_for(raw_path, configured)
            remote = lan_path(source.prefix) if source else None
            volume = remote[1].split("/")[1].casefold() if remote else ""
            keys[raw_path] = (remote[0], volume if re.fullmatch(r"volume\d+", volume) else "") if remote else ("mounted", "")
        pending[keys[raw_path]].append(row)
    active_disks = deque(pending)
    scheduled = []
    while active_disks:
        disk = active_disks.popleft()
        scheduled.append(pending[disk].popleft())
        if pending[disk]:
            active_disks.append(disk)
    return scheduled, keys, {disk: BoundedSemaphore(2) for disk in pending}


def run(job_id, rows, configured, force, event, auto_apply=False):
    try:
        with sqlite_engine.connect() as connection:
            cache = {row["path"]: dict(row) for row in connection.execute(text("SELECT * FROM audio_probe_cache")).mappings()}
        done = {}
        rows, disk_keys, disk_slots = disk_order(rows, configured)
        with ThreadPoolExecutor(max_workers=4) as pool:
            for offset in range(0, len(rows), BATCH_SIZE):
                if event.is_set():
                    break
                batch = rows[offset:offset + BATCH_SIZE]
                unique = {row["path"]: row for row in batch if row["path"] not in done}
                futures = {path: pool.submit(inspect_current, job_id, row, configured, cache, force, event,
                                             disk_slots[disk_keys[path]])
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
                    code, tracks, stamp, reused, cache_key, raw_tracks = result
                    encoded = json.dumps(tracks, ensure_ascii=False)
                    results.append(dict(row, job=job_id, code=code, tracks=encoded, stamp=stamp,
                                        folders=json.dumps(row["folders"]),
                                        reused=int(bool(cache_key) and (reused or previous))))
                    if cache_key and not (reused or previous):
                        saves.append({"path": cache_key, "stamp": stamp, "tracks": json.dumps(raw_tracks, ensure_ascii=False),
                                      "metadata_revision": TRACK_METADATA_REVISION})
                with sqlite_engine.begin() as connection:
                    if results:
                        connection.execute(text("""INSERT INTO audio_scan_results
                            (job,kind,file_id,owner,season,episode,title,path,code,tracks,stamp,reused,folders)
                            VALUES (:job,:kind,:file_id,:owner,:season,:episode,:title,:path,:code,:tracks,:stamp,:reused,:folders)"""), results)
                    if saves:
                        connection.execute(text("""INSERT INTO audio_probe_cache(path,stamp,tracks,metadata_revision)
                            VALUES(:path,:stamp,:tracks,:metadata_revision) ON CONFLICT(path) DO UPDATE SET
                            stamp=excluded.stamp, tracks=excluded.tracks, metadata_revision=excluded.metadata_revision,
                            updated_at=CURRENT_TIMESTAMP"""), saves)
        with gate:
            status = "stopped" if event.is_set() else "applying" if auto_apply else "ready"
            update(job_id, status)
        if status == "applying":
            save(job_id, "ready", skip_warnings=True, revision=None)
    except Exception:
        log.exception("Audio scan could not finish")
        with gate:
            update(job_id, "failed", error="scan_failed")


def evidence(connection, job_id):
    found = defaultdict(list)
    for row in connection.execute(text("SELECT * FROM audio_scan_results WHERE job=:job ORDER BY episode,file_id"),
                                  {"job": job_id}).mappings():
        tracks = dubbed_tracks(json.loads(row["tracks"]))
        code = "ok" if row["code"] == "unnamed" and all(track["name"] for track in tracks) else row["code"]
        found[group(row)].append(dict(row, tracks=tracks, code=code))
    return found


def differences(connection, found):
    active = defaultdict(dict)
    for row in catalog(connection):
        if group(row) in found:
            active[group(row)][row["file_id"]] = row["path"]
    imported = defaultdict(dict)
    for row in connection.execute(text("SELECT * FROM audio_import_names WHERE NOT klm_dub_excluded(name)")).mappings():
        imported[group(row)][row["name_key"]] = row["name"]
    overrides = defaultdict(dict)
    for row in connection.execute(text("SELECT * FROM audio_dubbing_overrides")).mappings():
        overrides[group(row)][row["name_key"]] = row["name"]
    manual = defaultdict(dict)
    for row in connection.execute(text("""SELECT 'movies' kind,media_id owner,-1 season,name FROM dubbings
        WHERE media_type='movie' AND NOT klm_dub_excluded(name)
        UNION ALL SELECT 'series',show_id,season_number,name FROM season_dubbings WHERE NOT klm_dub_excluded(name)""")).mappings():
        manual[group(row)][name_key(row["name"])] = row["name"]
    applied_stamps = {(row["kind"], row["file_id"]): (row["path"], row["stamp"])
                      for row in connection.execute(text("SELECT * FROM audio_applied_file_stamps")).mappings()}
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
            labels = {name_key(label) for k, raw in file_names.items() if (label := overrides[key].get(k, raw))}
            for label_key in labels:
                coverage[label_key] += 1
        after = names if reliable else imported[key] | names
        before_view = visible_names(imported[key], overrides[key], manual[key])
        after_view = visible_names(after, overrides[key], manual[key])
        added = [name for k, name in after_view.items() if k not in before_view]
        removed = [name for k, name in before_view.items() if k not in after_view]
        comparison = bool(imported[key] and (added or removed) and any(
            (prior := applied_stamps.get((kind, row["file_id"]))) is not None
            and prior != (row["path"], row["stamp"])
            for row in current if row["code"] in {"ok", "unnamed"} and row["stamp"]
        ))
        groups.append({"kind": kind, "owner": owner, "season": season, "title": current[0]["title"],
                       "reliable": reliable, "total": len(active[key]), "checked": len(current),
                       "before": list(before_view.values()), "after": list(after_view.values()),
                       "added": added, "removed": removed, "next": after,
                       "changes": after != imported[key], "comparison": comparison,
                       "coverage": [{"name": after_view[k], "files": n} for k, n in coverage.items() if k in after_view]})
    return groups


def visible_names(imported, overrides, manual):
    names = manual.copy()
    for key, raw in imported.items():
        if label := overrides.get(key, raw):
            names.setdefault(name_key(label), label)
    return names


def has_pending_changes(connection, job_id):
    found = evidence(connection, job_id)
    return bool(found) and any(row["changes"] for row in differences(connection, found))


def in_report_folder(row, folder_id, legacy_prefix):
    return (not folder_id or folder_id in json.loads(row["folders"])
            or bool(legacy_prefix and source_contains(clean_path(row["path"]), legacy_prefix)))


def change_counts(groups):
    visible = [row for row in groups if row["added"] or row["removed"]]
    return {"movies": sum(row["kind"] == "movies" for row in visible),
            "shows": len({row["owner"] for row in visible if row["kind"] == "series"}),
            "seasons": sum(row["kind"] == "series" for row in visible),
            "added": sum(len(row["added"]) for row in visible),
            "removed": sum(len(row["removed"]) for row in visible)}


def report(job_id, page, warnings=False, folder_id=None, *, review=False):
    with sqlite_engine.connect() as connection:
        current = read_job(connection, job_id)
        if not current or (folder_id and folder_id not in current["folders"]):
            return None
        legacy_prefix = None
        if folder_id and not current["folder_progress"]:
            sources_in_use = scan_sources(connection, catalog(connection))
            legacy_prefix = next((source.prefix for source in sources_in_use if source.id == folder_id), None)
        offset = (page - 1) * 30
        if warnings:
            rows = connection.execute(text("""SELECT kind,file_id,owner,season,episode,title,path,code,tracks,folders
                FROM audio_scan_results WHERE job=:job AND code<>'ok' ORDER BY title,season,episode"""),
                                      {"job": job_id}).mappings()
            items = []
            total = 0
            for row in rows:
                if not in_report_folder(row, folder_id, legacy_prefix):
                    continue
                tracks = dubbed_tracks(json.loads(row["tracks"]))
                if row["code"] == "unnamed" and all(track["name"] for track in tracks):
                    continue
                if offset <= total < offset + 30:
                    item = dict(row, path=display_path(row["path"]), tracks=tracks, folders=json.loads(row["folders"]))
                    items.append(item)
                total += 1
            return {"total": total, "items": items}
        if current["status"] == "applied":
            groups = [public_diff(row) for row in current["summary"]["groups"]]
            for row in groups:
                row["changes"] = bool(row["added"] or row["removed"] or row["before"] != row["after"])
        else:
            groups = differences(connection, evidence(connection, job_id))
        if folder_id:
            scoped = {group(row) for row in connection.execute(text(
                "SELECT kind,owner,season,path,folders FROM audio_scan_results WHERE job=:job"
            ), {"job": job_id}).mappings() if in_report_folder(row, folder_id, legacy_prefix)}
            groups = [row for row in groups if group(row) in scoped]
        groups.sort(key=lambda row: (row["title"].casefold(), row["season"]))
        changes = [row for row in groups if row["changes"] or not row["reliable"]]
        if not review:
            groups = changes
        changed = 0 if current["error"] == "stale_report" else sum(row["changes"] for row in groups)
        # A multi-folder run has one shared job summary. Count this folder's
        # saved changes across all pages before slicing the displayed rows.
        summary = change_counts(changes) if folder_id and current["status"] == "applied" else None
        return {"total": len(groups), "changed": changed, "summary": summary,
                "partial": any(not row["reliable"] for row in groups),
                "revision": signature(changes),
                "items": [public_diff(row) for row in groups[offset:offset + 30]]}


def public_diff(row):
    result = {key: value for key, value in row.items() if key != "next"}
    result.setdefault("comparison", False)
    for key in ("before", "after", "added", "removed"):
        result[key] = [name for name in row[key] if not excluded_dubbing_name(name)]
    result["coverage"] = [entry for entry in row["coverage"] if not excluded_dubbing_name(entry["name"])]
    return result


def apply(job_id, skip_warnings, revision):
    with gate:
        current = job(job_id)
        if not current:
            return None
        if current["status"] in {"applied", "applying"}:
            return current
        if current["error"] == "stale_report":
            raise ProbeError("stale_report")
        if current["status"] not in {"ready", "stopped"}:
            raise ProbeError("not_ready")
        if not skip_warnings and (current["processed"] < current["total"]
                                  or (current["warnings"] and report(job_id, 1, warnings=True)["total"])):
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
        if revision is not None and signature(preview_rows) != revision:
            raise ProbeError("stale_report")
        if not skip_warnings and any(not row["reliable"] for row in preview):
            raise ProbeError("confirm_partial")
        stamps = {}
        changed_files = []
        for change in preview:
            if not change["changes"]:
                continue
            for row in found[group(change)]:
                if not row["tracks"] and row["code"] != "ok":
                    continue
                path = row["path"]
                mapped = source_for(path, configured)
                try:
                    if path not in stamps:
                        stamps[path] = stamp_for(input_for(path, mapped)) if mapped else None
                except ProbeError:
                    stamps[path] = None
                if stamps[path] != row["stamp"]:
                    if revision is not None:
                        raise ProbeError("stale_report")
                    changed_files.append({"job": job_id, "kind": row["kind"], "file_id": row["file_id"]})
        with sqlite_engine.begin() as connection:
            connection.exec_driver_sql("BEGIN IMMEDIATE")
            changes = differences(connection, found)
            if changes != preview:
                raise ProbeError("stale_report")
            if changed_files:
                connection.execute(text("""UPDATE audio_scan_results SET code='changed', tracks='[]'
                    WHERE job=:job AND kind=:kind AND file_id=:file_id"""), changed_files)
                found = evidence(connection, job_id)
                changes = differences(connection, found)
            current_paths = {(row["kind"], row["file_id"]): row["path"] for row in catalog(connection)}
            for row in changes:
                if not row["changes"]:
                    continue
                params = {"kind": row["kind"], "owner": row["owner"], "season": row["season"]}
                existing = connection.execute(text("""SELECT name_key FROM audio_import_names
                    WHERE kind=:kind AND owner=:owner AND season=:season AND NOT klm_dub_excluded(name)"""), params).scalars()
                removed = [dict(params, name_key=key) for key in existing if key not in row["next"]]
                if removed:
                    connection.execute(text("""DELETE FROM audio_import_names
                        WHERE kind=:kind AND owner=:owner AND season=:season AND name_key=:name_key"""), removed)
                if row["next"]:
                    connection.execute(text("""INSERT INTO audio_import_names(kind,owner,season,name,name_key)
                        VALUES(:kind,:owner,:season,:name,:name_key) ON CONFLICT(kind,owner,season,name_key) DO NOTHING"""),
                                       [dict(params, name=value, name_key=key) for key, value in row["next"].items()])
                verified = [file for file in found[group(row)] if file["stamp"] and file["code"] in {"ok", "unnamed"}
                            and stamps.get(file["path"]) == file["stamp"]
                            and current_paths.get((file["kind"], file["file_id"])) == file["path"]]
                if verified:
                    connection.execute(text("""INSERT INTO audio_applied_file_stamps(kind,file_id,path,stamp)
                        VALUES(:kind,:file_id,:path,:stamp) ON CONFLICT(kind,file_id)
                        DO UPDATE SET path=excluded.path,stamp=excluded.stamp"""), verified)
            summary = {**change_counts(changes), "groups": [public_diff(row) for row in changes]}
            connection.execute(text("UPDATE audio_scan_jobs SET status='applied',pending=0,summary=:summary WHERE id=:id"),
                               {"id": job_id, "summary": json.dumps(summary, ensure_ascii=False)})
    except ProbeError as error:
        update(job_id, previous_status, error=error.code)
    except Exception:
        log.exception("Audio scan import could not be saved")
        update(job_id, previous_status, error="apply_failed")
