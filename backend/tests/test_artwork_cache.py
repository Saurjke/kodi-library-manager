from io import BytesIO
import os
from threading import Event

from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine, event

from app.api import artwork
from app.db import sqlite
from app.services import artwork_cache, catalog_v4, duplicate_art


def image_bytes(color):
    with BytesIO() as data:
        Image.new("RGB", (800, 1200), color).save(data, "JPEG")
        return data.getvalue()


def test_tmdb_preview_only_for_public_image_paths():
    preview = artwork_cache.tmdb_preview
    for source in ("https://image.tmdb.org.evil.example/t/p/original/a.jpg",
                   "https://user:pass@image.tmdb.org/t/p/original/a.jpg",
                   "https://image.tmdb.org/t/p/original/a.jpg?token=secret",
                   "https://image.tmdb.org/t/p/original/../a.jpg", "file:///poster.jpg"):
        assert preview(source, 640) is None
    assert preview("image://https%3A%2F%2Fimage.tmdb.org%2Ft%2Fp%2Foriginal%2Fa.jpg/", 640) == (
        "https://image.tmdb.org/t/p/w500/a.jpg")
    assert preview("https://image.tmdb.org/t/p/original/b.jpg", 1280) == (
        "https://image.tmdb.org/t/p/w1280/b.jpg")


def test_download_can_use_second_public_address(monkeypatch):
    from unittest.mock import MagicMock
    addresses = ["8.8.8.8", "192.168.1.1", "1.1.1.1"]
    attempts = []

    def connect(target, *_):
        attempts.append(target)
        if len(attempts) == 1:
            raise TimeoutError

    def connection(*args, **kwargs):
        client = MagicMock()
        client.connect.side_effect = lambda: client._create_connection(None)
        response = client.getresponse.return_value.__enter__.return_value
        response.status = 200
        response.getheader.return_value = "image/jpeg"
        response.read1.side_effect = [b"jpeg", b""]
        return client

    monkeypatch.setattr(duplicate_art.socket, "getaddrinfo", lambda *a, **kw: [(0, 0, 0, "", (ip, 443)) for ip in addresses])
    monkeypatch.setattr(duplicate_art.socket, "create_connection", connect)
    monkeypatch.setattr(duplicate_art, "HTTPSConnection", connection)
    assert duplicate_art.download_art("https://image.tmdb.org/t/p/w500/a.jpg") == b"jpeg"
    assert attempts == [("8.8.8.8", 443), ("1.1.1.1", 443)]


def test_slow_tmdb_miss_can_display_while_one_download_fills_cache(tmp_path, monkeypatch):
    source = "https://image.tmdb.org/t/p/original/abc.jpg"
    preview = "https://image.tmdb.org/t/p/w500/abc.jpg"
    cache = artwork_cache.ArtworkCache(tmp_path)
    calls = []
    release = Event()
    saved = Event()
    save = cache.save

    def download(url):
        calls.append(url)
        release.wait(3)
        return image_bytes("red")

    def record_save(*args):
        save(*args)
        saved.set()

    monkeypatch.setattr(cache, "save", record_save)
    monkeypatch.setattr(artwork_cache, "download_art", download)
    monkeypatch.setattr(artwork, "artwork_cache", cache)
    monkeypatch.setattr(artwork, "artwork_source", lambda *_: (source, 640))
    monkeypatch.setattr(artwork, "PREVIEW_WAIT", 0.05, raising=False)
    app = FastAPI()
    app.include_router(artwork.router)
    with TestClient(app, follow_redirects=False) as client:
        try:
            for _ in range(2):
                result = client.get("/artwork/movie/9/poster")
                assert result.status_code == 307 and result.headers["location"] == preview
                assert result.headers["cache-control"] == "no-store"
        finally:
            release.set()
        assert saved.wait(2)
        assert client.get("/artwork/movie/9/poster").headers["content-type"] == "image/webp"
        assert calls == [preview]


def test_catalog_artwork_survives_restart_and_a_failed_refresh(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'catalog.db'}")
    event.listen(engine, "connect", sqlite._register_unicode_search)
    monkeypatch.setattr(sqlite, "sqlite_engine", engine)
    monkeypatch.setattr(catalog_v4, "sqlite_engine", engine)
    sqlite.init_local_db()
    old = "https://image.tmdb.org/old.jpg"
    new = "https://image.tmdb.org/new.jpg"
    with engine.begin() as db:
        db.exec_driver_sql("INSERT INTO movies (id,poster,set_id) VALUES (9,?,3)", (old,))
        db.exec_driver_sql("INSERT INTO collections_local (id,title) VALUES (3,'Collection')")
    available = {old: image_bytes("blue")}
    downloads = []

    def download(url):
        downloads.append(url)
        return available.get(url)

    monkeypatch.setattr(artwork_cache, "download_art", download)
    directory = tmp_path / "images"
    cache = artwork_cache.ArtworkCache(directory)
    monkeypatch.setattr(artwork, "artwork_cache", cache)
    app = FastAPI()
    app.include_router(artwork.router, prefix="/api")
    path = "/api/artwork/movie/9/poster"
    try:
        with TestClient(app) as client:
            assert client.get("/api/artwork/movie/404/poster?url=" + old).status_code == 404
            assert not downloads
            first = client.get(path + "?url=https://ignored.example/image.jpg")
            assert first.status_code == 200 and first.headers["content-type"] == "image/webp"
            with Image.open(BytesIO(first.content)) as output:
                assert output.size == (640, 960)
            assert client.get(path, headers={"If-None-Match": first.headers["etag"]}).status_code == 304
            assert downloads == [old]
            assert client.get("/api/artwork/collection/3/poster").content == first.content
            assert downloads == [old, old]

            available.clear()
            cache = artwork_cache.ArtworkCache(directory)
            monkeypatch.setattr(artwork, "artwork_cache", cache)
            assert client.get(path).content == first.content
            assert downloads == [old, old]
            with engine.begin() as db:
                db.exec_driver_sql("UPDATE movies SET poster=? WHERE id=9", (new,))
            assert client.get(path + "?v=updated").content == first.content
            assert client.get(path + "?v=updated").content == first.content
            assert downloads == [old, old, new]

            available[new] = image_bytes("red")
            monkeypatch.setattr(artwork_cache, "RETRY_SECONDS", 0)
            cache.retry_after.clear()
            replaced = client.get(path + "?v=updated")
            assert replaced.status_code == 200 and replaced.headers["etag"] != first.headers["etag"]
            os.utime(cache.path("movie/9/poster"), (1, 1))
            available[new] = image_bytes("green")
            refreshed = Event()
            monkeypatch.setattr(cache, "prune", refreshed.set)
            stale = client.get(path + "?v=updated")
            assert stale.content == replaced.content and stale.headers["cache-control"] == "private, no-cache"
            assert refreshed.wait(2)
            assert client.get(path + "?v=updated").headers["etag"] != replaced.headers["etag"]
    finally:
        engine.dispose()
