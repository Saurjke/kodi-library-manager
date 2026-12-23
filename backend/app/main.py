from contextlib import asynccontextmanager
import logging
from time import monotonic
from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api.routes import dashboard_cache, router
from app.api.audio_scan import router as audio_scan_router
from app.api.artwork import router as artwork_router
from app.db.sqlite import init_local_db
from app.services.audio_scan import mark_interrupted
from app.services.duplicates import schedule_scan


logger = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def lifespan(app: FastAPI):
    started = monotonic()
    init_local_db()
    logger.info("Local SQLite catalog initialized in %.2fs", monotonic() - started)
    mark_interrupted()
    schedule_scan()
    try:
        yield
    finally:
        dashboard_cache.close()


app = FastAPI(title="Kodi Library Manager API", version="1.19.12", lifespan=lifespan)
app.include_router(router, prefix="/api")
app.include_router(audio_scan_router, prefix="/api")
app.include_router(artwork_router, prefix="/api")


@app.middleware("http")
async def protect_writes(request: Request, call_next):
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        origin = request.headers.get("origin")
        # Nginx is the only published service and normalizes the forwarded scheme.
        scheme = request.headers.get("x-forwarded-proto") or request.url.scheme
        same_origin = True
        if origin is not None:
            try:
                parsed = urlsplit(origin)
                same_origin = (
                    parsed.scheme == scheme
                    and bool(parsed.netloc)
                    and parsed.netloc.lower() == request.headers.get("host", "").lower()
                    and not (parsed.path or parsed.query or parsed.fragment)
                )
            except ValueError:
                same_origin = False
        if not same_origin or request.headers.get("sec-fetch-site") in {"cross-site", "same-site"}:
            return JSONResponse({"detail": "cross_origin_write"}, status_code=403)
    return await call_next(request)


@app.get("/")
def root():
    return {"application": "Kodi Library Manager", "version": app.version, "status": "ok"}
