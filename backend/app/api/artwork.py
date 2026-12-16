import asyncio
from hashlib import sha256
import logging

from anyio import CapacityLimiter, to_thread
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import RedirectResponse

from app.db import sqlite
from app.services.artwork_cache import artwork_cache, tmdb_preview

router = APIRouter()
download_slots = CapacityLimiter(6)
PREVIEW_WAIT = 1.0
MAX_PENDING = 24
pending: dict[tuple[str, str], asyncio.Task] = {}
logger = logging.getLogger(__name__)
CATALOG_ART = {
    ("movie", "poster"): ("movies", "poster", 640),
    ("movie", "fanart"): ("movies", "fanart", 1280),
    ("series", "poster"): ("shows", "poster", 640),
    ("series", "fanart"): ("shows", "fanart", 1280),
    ("collection", "poster"): ("collections_local", "poster", 640),
    ("collection", "fanart"): ("collections_local", "fanart", 1280),
    ("episode", "thumb"): ("episodes_local", "thumb", 640),
}


def artwork_source(kind, media_id, field):
    table, column, width = CATALOG_ART[kind, field]
    with sqlite.sqlite_engine.connect() as db:
        source = db.exec_driver_sql(f"SELECT {column} FROM {table} WHERE id=?", (media_id,)).scalar()
        if not source and kind == "collection" and field == "poster":
            source = db.exec_driver_sql("""SELECT poster FROM movies
                WHERE set_id=? AND version_of IS NULL AND poster IS NOT NULL ORDER BY year LIMIT 1""", (media_id,)).scalar()
    return source, width


def refresh(key, source, width):
    # Keep one bounded job per revision even if the browser switches to TMDB
    # before the NAS finishes. Slow downloads must not block local cache hits.
    entry = (key, source)
    if entry in pending:
        return pending[entry]
    if len(pending) >= MAX_PENDING:
        return None

    def finished(task):
        pending.pop(entry, None)
        if not task.cancelled() and task.exception():
            logger.error("Artwork refresh failed for %s", key, exc_info=task.exception())

    task = asyncio.create_task(to_thread.run_sync(artwork_cache.get, key, source, width, limiter=download_slots))
    pending[entry] = task
    task.add_done_callback(finished)
    return task


@router.get("/artwork/{kind}/{media_id}/{field}")
async def artwork(kind: str, media_id: int, field: str, request: Request):
    if (kind, field) not in CATALOG_ART or not -(1 << 63) <= media_id < 1 << 63:
        raise HTTPException(404)
    source, width = await to_thread.run_sync(artwork_source, kind, media_id, field)
    if not source:
        raise HTTPException(404)
    # Only catalog records can choose the remote source. Query parameters may
    # invalidate browser cache entries but never influence the download target.
    key = f"{kind}/{media_id}/{field}"
    cached = await to_thread.run_sync(artwork_cache.read, key)
    payload = cached[2] if cached else None
    cache_control = "private, max-age=300"
    if not cached or not artwork_cache.is_fresh(cached, source):
        preview = tmdb_preview(source, width)
        job = refresh(key, source, width)
        # An expired copy is still useful offline. Revalidate it after sending
        # the response. Give a changed Kodi URL a chance to replace it first.
        if cached:
            cache_control = "private, no-cache"
        if job and (not cached or cached[0] != artwork_cache.reference(source)):
            done, _ = await asyncio.wait({job}, timeout=PREVIEW_WAIT if preview or cached else None)
            if done:
                payload = job.result() or payload
        if not payload and preview:
            return RedirectResponse(preview, headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})
    if not payload:
        raise HTTPException(503, headers={"Cache-Control": "no-store", "Retry-After": "15"})
    etag = '"' + sha256(payload).hexdigest() + '"'
    headers = {"Cache-Control": cache_control, "ETag": etag}
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers=headers)
    return Response(payload, media_type="image/webp", headers=headers)
