"""Persistent, bounded cache for artwork referenced by the Kodi catalog."""
from hashlib import sha256
from http.client import HTTPException
from io import BytesIO
import logging
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from threading import Lock
from time import time

from PIL import Image

from app.core.config import settings
from app.services.duplicate_art import download_art, poster_reference

logger = logging.getLogger(__name__)
FRESH_SECONDS = 86400
RETRY_SECONDS = 15
MAX_CACHE_BYTES = 512 * 1024 * 1024
MAX_FILE_BYTES = 1024 * 1024


def tmdb_preview(source: str, width: int) -> str | None:
    # This URL can be sent to a browser. Never forward a catalog URL verbatim,
    # including credentials, arbitrary hosts, paths or query parameters.
    match = re.fullmatch(
        r"https?://image\.tmdb\.org/t/p/(?:original|w[0-9]+)/([A-Za-z0-9_-]+\.(?:jpg|jpeg|png|webp))",
        poster_reference(source), re.IGNORECASE | re.ASCII,
    )
    if not match:
        return None
    size = "w500" if width <= 640 else "w1280"
    return f"https://image.tmdb.org/t/p/{size}/{match[1]}"


class ArtworkCache:
    def __init__(self, directory: Path):
        self.directory = directory
        self.locks = [Lock() for _ in range(64)]
        self.prune_lock = Lock()
        self.next_prune = 0
        self.retry_after = {}

    def path(self, key: str) -> Path:
        return self.directory / (sha256(key.encode()).hexdigest() + ".art")

    def read(self, key: str):
        try:
            with self.path(key).open("rb") as file:
                reference = file.readline(66).strip()
                if len(reference) != 64:
                    return None
                timestamp = os.fstat(file.fileno()).st_mtime
                payload = file.read(MAX_FILE_BYTES + 1)
                if payload and len(payload) <= MAX_FILE_BYTES:
                    return reference, timestamp, payload
        except OSError:
            pass
        return None

    def get(self, key: str, source: str, width: int):
        reference = self.reference(source)
        path = self.path(key)
        with self.locks[int(path.stem[:2], 16) % len(self.locks)]:
            cached = self.read(key)
            if cached and self.is_fresh(cached, source):
                return cached[2]
            with self.prune_lock:
                if self.retry_after.get((key, reference), 0) > time():
                    return cached[2] if cached else None
            failure = "no usable image"
            try:
                payload = _optimized_image(source, width)
            except (OSError, ValueError, HTTPException, Image.DecompressionBombError) as error:
                # Log the failure type, never the source URL or credentials.
                failure = type(error).__name__
                payload = None
            if not payload:
                logger.info("Artwork unavailable for %s (%s)", key, failure)
                with self.prune_lock:
                    if len(self.retry_after) >= 4096:
                        self.retry_after.pop(next(iter(self.retry_after)))
                    self.retry_after[key, reference] = time() + RETRY_SECONDS
                return cached[2] if cached else None
            self.save(path, reference, payload)
            return payload

    @staticmethod
    def reference(source: str) -> bytes:
        return sha256(poster_reference(source).encode()).hexdigest().encode()

    def is_fresh(self, cached, source: str) -> bool:
        return cached[0] == self.reference(source) and time() - cached[1] < FRESH_SECONDS

    def save(self, path: Path, reference: bytes, payload: bytes):
        temp = None
        try:
            self.directory.mkdir(parents=True, exist_ok=True)
            with NamedTemporaryFile(dir=self.directory, suffix=".tmp", delete=False) as file:
                temp = Path(file.name)
                file.write(reference + b"\n" + payload)
            temp.replace(path)
            self.prune()
        except OSError:
            logger.warning("Could not save artwork in the local cache", exc_info=True)
        finally:
            if temp is not None:
                try:
                    temp.unlink(missing_ok=True)
                except OSError:
                    logger.debug("Could not remove temporary artwork file", exc_info=True)

    def prune(self):
        with self.prune_lock:
            if time() < self.next_prune:
                return
            self.next_prune = time() + 60
            entries = []
            for path in self.directory.glob("*.art"):
                try:
                    info = path.stat()
                    entries.append((info.st_mtime, info.st_size, path))
                except FileNotFoundError:
                    continue
            total = sum(size for _, size, _ in entries)
            for _, size, path in sorted(entries):
                if total <= MAX_CACHE_BYTES:
                    break
                path.unlink(missing_ok=True)
                total -= size


def _optimized_image(source: str, width: int) -> bytes | None:
    original = poster_reference(source)
    preview = tmdb_preview(source, width)
    payload = download_art(preview or original)
    if not payload and preview and preview != original:
        payload = download_art(original)
    if not payload:
        return None
    with Image.open(BytesIO(payload), formats=("JPEG", "PNG", "WEBP")) as art:
        if art.width * art.height > 16_000_000:
            return None
        art.thumbnail((width, int(width * 1.5)), Image.Resampling.LANCZOS)
        result = BytesIO()
        art.convert("RGBA" if "A" in art.getbands() or "transparency" in art.info else "RGB").save(
            result, "WEBP", quality=83, method=3
        )
        return result.getvalue() if result.tell() <= MAX_FILE_BYTES else None


artwork_cache = ArtworkCache(Path(settings.sqlite_database).parent.parent / "images" / "artwork")
