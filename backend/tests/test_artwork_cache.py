from io import BytesIO
import os

from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine, event

from app.api import artwork
from app.db import sqlite
from app.services import artwork_cache, catalog_v4


def image_bytes(color):
    with BytesIO() as data:
        Image.new("RGB", (800, 1200), color).save(data, "JPEG")
        return data.getvalue()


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
            assert client.get(path + "?v=updated").headers["etag"] != replaced.headers["etag"]
    finally:
        engine.dispose()
