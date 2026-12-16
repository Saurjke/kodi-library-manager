from hashlib import sha256

from anyio import CapacityLimiter, to_thread
from fastapi import APIRouter, HTTPException, Request, Response

from app.db import sqlite
from app.services.artwork_cache import artwork_cache

router = APIRouter()
download_slots = CapacityLimiter(6)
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
    payload = await to_thread.run_sync(artwork_cache.fresh, key, source)
    if payload is None:
        payload = await to_thread.run_sync(artwork_cache.get, key, source, width, limiter=download_slots)
    if not payload:
        raise HTTPException(404, headers={"Cache-Control": "no-store"})
    etag = '"' + sha256(payload).hexdigest() + '"'
    headers = {"Cache-Control": "private, max-age=300", "ETag": etag}
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers=headers)
    return Response(payload, media_type="image/webp", headers=headers)
