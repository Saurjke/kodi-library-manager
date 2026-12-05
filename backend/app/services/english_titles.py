import json
import re
import unicodedata
from threading import Lock
from time import monotonic, time
from typing import Literal
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from sqlalchemy import text

from app.core.config import settings
from app.db import sqlite

MediaType = Literal["movie", "series"]
TABLES = {"movie": "movies", "series": "shows"}
TMDB_PROPERTIES = {"movie": "P4947", "series": "P4983"}
WIKIDATA_ENDPOINT = "https://query-next.wikidata.org/sparql"
ENGLISH = "http://www.wikidata.org/entity/Q1860"
_lookup_lock = Lock()
_next_lookup = 0.0


def setup(db):
    db.execute(text("""CREATE TABLE IF NOT EXISTS english_title_overrides (
        media_type TEXT NOT NULL, media_id INTEGER NOT NULL, identity TEXT NOT NULL,
        title TEXT NOT NULL, PRIMARY KEY (media_type, media_id)
    )"""))
    db.execute(text("""CREATE TABLE IF NOT EXISTS wikidata_title_cache (
        lookup_key TEXT PRIMARY KEY, title TEXT, original_english INTEGER NOT NULL, retry_after REAL
    )"""))


def _normalize(value):
    return " ".join(unicodedata.normalize("NFKC", value or "").split()).casefold()


def _identifiers(item):
    imdb = str(item["imdb_id"] or "").strip().lower()
    tmdb = str(item["tmdb_id"] or "").strip()
    return (imdb if re.fullmatch(r"tt[0-9]{1,14}", imdb) else "",
            tmdb if re.fullmatch(r"[1-9][0-9]{0,9}", tmdb) else "")


def _media(db, kind: MediaType, media_id):
    return db.execute(text(f"""SELECT title, original_title, year, imdb_id, tmdb_id
        FROM {TABLES[kind]} WHERE id=:id"""), {"id": media_id}).mappings().first()


def _identity(item):
    imdb, tmdb = _identifiers(item)
    return f"imdb:{imdb}" if imdb else f"tmdb:{tmdb}" if tmdb else json.dumps(
        [_normalize(item["title"]), item["year"]]
    )


def _state(db, kind, media_id, item):
    imdb, tmdb = _identifiers(item)
    key = f"{kind}:{imdb}:{tmdb}" if imdb or tmdb else None
    override = db.execute(text("""SELECT title FROM english_title_overrides
        WHERE media_type=:kind AND media_id=:id AND identity=:identity"""),
        {"kind": kind, "id": media_id, "identity": _identity(item)}).scalar()
    if override is not None:
        return {"title": override, "source": "manual", "lookup_available": False}, key

    cache = db.execute(text("""SELECT title, original_english FROM wikidata_title_cache
        WHERE lookup_key=:key AND (retry_after IS NULL OR retry_after>:now)"""),
        {"key": key, "now": time()}).mappings().first() if key else None
    title = cache["title"] if cache else None
    source = "wikidata" if title else None
    original = (item["original_title"] or "").strip()
    latin_original = all("LATIN" in unicodedata.name(char, "") for char in original if char.isalpha())
    if cache and original and (
        (title and _normalize(title) == _normalize(original))
        or (cache["original_english"] and latin_original)
    ):
        title, source = original, "kodi"
    return {"title": title, "source": source,
            "lookup_available": bool(key and cache is None and settings.klm_wikidata_enabled)}, key


def read(kind: MediaType, media_id: int):
    with sqlite.sqlite_engine.connect() as db:
        item = _media(db, kind, media_id)
        return _state(db, kind, media_id, item)[0] if item is not None else None


def set_manual(kind: MediaType, media_id: int, title: str | None):
    title = " ".join((title or "").split())
    with sqlite.sqlite_engine.begin() as db:
        db.execute(text("BEGIN IMMEDIATE"))
        item = _media(db, kind, media_id)
        if item is None:
            return None
        params = {"kind": kind, "id": media_id, "identity": _identity(item), "title": title}
        if title:
            db.execute(text("""INSERT INTO english_title_overrides(media_type, media_id, identity, title)
                VALUES (:kind,:id,:identity,:title)
                ON CONFLICT(media_type,media_id) DO UPDATE SET identity=excluded.identity,title=excluded.title"""),
                params)
        else:
            db.execute(text("DELETE FROM english_title_overrides WHERE media_type=:kind AND media_id=:id"), params)
        return _state(db, kind, media_id, item)[0]


def _match(rows):
    if len({row["item"]["value"] for row in rows}) != 1:
        return None, False
    titles = {row["title"]["value"].strip() for row in rows if row.get("title", {}).get("value", "").strip()}
    labels = {row["label"]["value"].strip() for row in rows if row.get("label", {}).get("value", "").strip()}
    languages = {row["lang"]["value"] for row in rows if "lang" in row}
    candidates = titles or labels
    title = next(iter(candidates)) if len(candidates) == 1 else None
    if len(candidates) > 1:
        return None, False
    return title if title and len(title) <= 300 else None, languages == {ENGLISH}


def _fetch(kind: MediaType, imdb: str, tmdb: str):
    # Identifiers are restricted to digits (and the IMDb tt prefix) before interpolation.
    matches = []
    if imdb:
        matches.append(f'{{ ?item wdt:P345 "{imdb}" . }}')
    if tmdb:
        matches.append(f'{{ ?item wdt:{TMDB_PROPERTIES[kind]} "{tmdb}" . }}')
    query = f"""PREFIX wdt: <http://www.wikidata.org/prop/direct/>
    PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
    SELECT DISTINCT ?item ?title ?label ?lang WHERE {{
        {{ SELECT DISTINCT ?item WHERE {{ {" UNION ".join(matches)} }} LIMIT 2 }}
        OPTIONAL {{ ?item wdt:P1476 ?title . FILTER(LANG(?title) = "en") }}
        OPTIONAL {{ ?item rdfs:label ?label . FILTER(LANG(?label) = "en") }}
        OPTIONAL {{ ?item wdt:P364 ?lang . }}
    }} LIMIT 50"""
    params = urlencode({"query": query, "timeout": "4s"})
    request = Request(f"{WIKIDATA_ENDPOINT}?{params}", headers={
        "Accept": "application/sparql-results+json",
        "User-Agent": "KodiLibraryManager/1.12 (https://github.com/Saurjke/kodi-library-manager)",
    })
    with urlopen(request, timeout=8) as response:
        rows = json.loads(response.read(131_072))["results"]["bindings"]
    return _match(rows) if len(rows) < 50 else (None, False)


def lookup(kind: MediaType, media_id: int):
    global _next_lookup
    if not _lookup_lock.acquire(blocking=False):
        return read(kind, media_id)
    try:
        with sqlite.sqlite_engine.connect() as db:
            item = _media(db, kind, media_id)
            if item is None:
                return None
            state, key = _state(db, kind, media_id, item)
        if not state["lookup_available"] or monotonic() < _next_lookup:
            return state
        try:
            title, original_english = _fetch(kind, *_identifiers(item))
        except (OSError, ValueError, KeyError, TypeError):
            # A network or response error is temporary. Keep the previous local state.
            _next_lookup = monotonic() + 60
            return state
        _next_lookup = monotonic() + 0.5
        retry_after = None if title or original_english else time() + 7 * 86400
        with sqlite.sqlite_engine.begin() as db:
            db.execute(text("""INSERT OR REPLACE INTO wikidata_title_cache
                (lookup_key,title,original_english,retry_after) VALUES (:key,:title,:english,:retry_after)"""),
                {"key": key, "title": title, "english": int(original_english), "retry_after": retry_after})
        return read(kind, media_id)
    finally:
        _lookup_lock.release()
