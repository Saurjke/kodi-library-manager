import json
import logging
import re
import unicodedata
from threading import Lock
from time import sleep, time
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
logger = logging.getLogger("uvicorn.error")
_refresh_lock = Lock()
_refresh_status = {"state": "idle", "checked": 0, "total": 0}


def setup(db):
    db.execute(text("""CREATE TABLE IF NOT EXISTS wikidata_title_cache (
        lookup_key TEXT PRIMARY KEY, title TEXT, original_english INTEGER NOT NULL, retry_after REAL,
        russian_title TEXT, english_retry_after REAL
    )"""))
    columns = {row[1] for row in db.exec_driver_sql("PRAGMA table_info(wikidata_title_cache)")}
    if "russian_title" not in columns:
        db.exec_driver_sql("ALTER TABLE wikidata_title_cache ADD COLUMN russian_title TEXT")
    if "english_retry_after" not in columns:
        db.exec_driver_sql("ALTER TABLE wikidata_title_cache ADD COLUMN english_retry_after REAL")


def _normalize(value):
    return " ".join(unicodedata.normalize("NFKC", value or "").split()).casefold()


def _lookup_identity(kind, imdb_id, tmdb_id):
    imdb = str(imdb_id or "").strip().lower()
    tmdb = str(tmdb_id or "").strip()
    imdb = imdb if re.fullmatch(r"tt[0-9]{1,14}", imdb) else ""
    tmdb = tmdb if re.fullmatch(r"[1-9][0-9]{0,9}", tmdb) else ""
    return (f"{kind}:{imdb}:{tmdb}" if imdb or tmdb else None, imdb, tmdb)


def cache_key(kind, imdb_id, tmdb_id):
    return _lookup_identity(kind, imdb_id, tmdb_id)[0]


def setup_search_indexes(db):
    # Store normalized values on write. Substring searches still scan, but only
    # the compact index, without converting every title and provider ID in Python.
    for kind, table in TABLES.items():
        db.exec_driver_sql(f"""CREATE INDEX IF NOT EXISTS idx_{table}_search ON {table}(
            klm_casefold(title), klm_casefold(original_title),
            klm_title_cache_key('{kind}', imdb_id, tmdb_id))""")
    db.exec_driver_sql("""CREATE INDEX IF NOT EXISTS idx_alias_search ON wikidata_title_cache(
        klm_casefold(title), klm_casefold(russian_title), retry_after, lookup_key)""")


def title_search_clause(kind: MediaType, query: str, params: dict) -> str:
    table = TABLES[kind]
    params.update(q=query.casefold(), title_cache_now=time())
    return f"""id IN (
        SELECT id FROM {table} INDEXED BY idx_{table}_search
        WHERE instr(klm_casefold(title), :q) > 0
        OR instr(klm_casefold(original_title), :q) > 0
        OR klm_title_cache_key('{kind}', imdb_id, tmdb_id) IN (
            SELECT lookup_key FROM wikidata_title_cache INDEXED BY idx_alias_search
            WHERE (retry_after IS NULL OR retry_after > :title_cache_now)
              AND (instr(klm_casefold(title), :q) > 0 OR instr(klm_casefold(russian_title), :q) > 0)
        )
    )"""


def _media(db, kind: MediaType, media_id):
    return db.execute(text(f"""SELECT title, original_title, imdb_id, tmdb_id
        FROM {TABLES[kind]} WHERE id=:id"""), {"id": media_id}).mappings().first()


def _state(db, kind, item):
    key = cache_key(kind, item["imdb_id"], item["tmdb_id"])
    cache = db.execute(text("""SELECT title, original_english, russian_title FROM wikidata_title_cache
        WHERE lookup_key=:key AND (retry_after IS NULL OR retry_after>:now)"""),
        {"key": key, "now": time()}).mappings().first() if key else None
    wikidata_title = cache["title"] if cache else None
    title = wikidata_title
    source = "wikidata" if title else None
    original = (item["original_title"] or "").strip()
    original_letters = [char for char in original if char.isalpha()]
    latin_original = bool(original_letters) and all("LATIN" in unicodedata.name(char, "") for char in original_letters)
    if cache and original and (
        (title and _normalize(title) == _normalize(original))
        or (cache["original_english"] and latin_original)
    ):
        title, source = original, "kodi"
    primary = _normalize(item["title"])
    primary_is_english = bool(primary and primary in {_normalize(title), _normalize(wikidata_title)})
    if not title and latin_original and any("CYRILLIC" in unicodedata.name(char, "") for char in primary):
        # A local fallback still comes from Kodi and must satisfy the detail API schema.
        title, source = original, "kodi"
    russian_title = cache["russian_title"] if cache else None
    return {"title": title, "source": source,
            "russian_title": russian_title or None,
            "primary_is_english": primary_is_english}


def read(kind: MediaType, media_id: int):
    with sqlite.sqlite_engine.connect() as db:
        item = _media(db, kind, media_id)
        return _state(db, kind, item) if item is not None else None


def _localized_title(rows, language):
    for field in ("title", "label"):
        candidates = {
            entry["value"].strip() for row in rows
            if (entry := row.get(field)) and entry.get("xml:lang") == language and entry["value"].strip()
        }
        if len(candidates) == 1:
            title = next(iter(candidates))
            if len(title) <= 300:
                return title
    return None


def _match(rows):
    if len({row["item"]["value"] for row in rows}) != 1:
        return None, None, False
    languages = {row["lang"]["value"] for row in rows if "lang" in row}
    return _localized_title(rows, "en"), _localized_title(rows, "ru"), languages == {ENGLISH}


def _fetch_batch(batch):
    # Identifiers are restricted to digits (and the IMDb tt prefix) before interpolation.
    values = {"P345": [], "P4947": [], "P4983": []}
    for index, (_, kind, imdb, tmdb) in enumerate(batch):
        if imdb:
            values["P345"].append(f'("{index}" "{imdb}")')
        if tmdb:
            values[TMDB_PROPERTIES[kind]].append(f'("{index}" "{tmdb}")')
    matches = [
        f'{{ VALUES (?key ?externalId) {{ {" ".join(ids)} }} ?item wdt:{prop} ?externalId . }}'
        for prop, ids in values.items() if ids
    ]
    query = f"""PREFIX wdt: <http://www.wikidata.org/prop/direct/>
    PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
    SELECT DISTINCT ?key ?item ?title ?label ?lang WHERE {{
        {{ SELECT DISTINCT ?key ?item WHERE {{ {" UNION ".join(matches)} }} }}
        OPTIONAL {{ ?item wdt:P1476 ?title . FILTER(LANG(?title) IN ("en", "ru")) }}
        OPTIONAL {{ ?item rdfs:label ?label . FILTER(LANG(?label) IN ("en", "ru")) }}
        OPTIONAL {{ ?item wdt:P364 ?lang . }}
    }}"""
    params = urlencode({"query": query, "timeout": "4s"})
    request = Request(f"{WIKIDATA_ENDPOINT}?{params}", headers={
        "Accept": "application/sparql-results+json",
        "User-Agent": "KodiLibraryManager/1.12 (https://github.com/Saurjke/kodi-library-manager)",
    })
    with urlopen(request, timeout=8) as response:
        rows = json.loads(response.read(524_288))["results"]["bindings"]
    grouped = [[] for _ in batch]
    for row in rows:
        grouped[int(row["key"]["value"])].append(row)
    return [_match(group) for group in grouped]


def _pending():
    pending = {}
    with sqlite.sqlite_engine.connect() as db:
        cached = set(db.execute(text("""SELECT lookup_key FROM wikidata_title_cache
            WHERE russian_title IS NOT NULL AND (retry_after IS NULL OR retry_after>:now)
              AND (title IS NOT NULL OR original_english=1 OR retry_after IS NOT NULL OR english_retry_after>:now)"""),
            {"now": time()}).scalars())
        for kind, table in TABLES.items():
            for item in db.execute(text(f"SELECT imdb_id,tmdb_id FROM {table}")).mappings():
                key, imdb, tmdb = _lookup_identity(kind, item["imdb_id"], item["tmdb_id"])
                if key and key not in cached:
                    pending[key] = (key, kind, imdb, tmdb)
    return list(pending.values())


def refresh_status():
    return _refresh_status


def begin_refresh():
    global _refresh_status
    with _refresh_lock:
        if _refresh_status["state"] == "running":
            return None
        pending = _pending() if settings.klm_wikidata_enabled else []
        _refresh_status = {
            "state": "running" if pending else "completed",
            "checked": 0,
            "total": len(pending),
        }
        return pending


def refresh(pending):
    global _refresh_status
    checked = 0
    total = len(pending)
    try:
        for start in range(0, total, 20):
            batch = pending[start:start + 20]
            if start:
                sleep(0.5)
            results = _fetch_batch(batch)
            retry_at = time() + 7 * 86400
            rows = [
                {"key": key, "title": title, "russian_title": russian or "", "english": int(original_english),
                 "retry_after": None if title or russian or original_english else retry_at,
                 "english_retry_after": None if title or original_english else retry_at}
                for (key, *_), (title, russian, original_english) in zip(batch, results, strict=True)
            ]
            with sqlite.sqlite_engine.begin() as db:
                db.execute(text("""INSERT INTO wikidata_title_cache
                    (lookup_key,title,russian_title,original_english,retry_after,english_retry_after)
                    VALUES (:key,:title,:russian_title,:english,:retry_after,:english_retry_after)
                    ON CONFLICT(lookup_key) DO UPDATE SET
                        title=COALESCE(excluded.title,wikidata_title_cache.title),
                        russian_title=COALESCE(NULLIF(excluded.russian_title,''),wikidata_title_cache.russian_title,''),
                        original_english=CASE WHEN excluded.title IS NULL AND excluded.original_english=0
                            THEN wikidata_title_cache.original_english ELSE excluded.original_english END,
                        retry_after=CASE WHEN wikidata_title_cache.retry_after IS NULL THEN NULL ELSE excluded.retry_after END,
                        english_retry_after=excluded.english_retry_after"""), rows)
            checked += len(batch)
            _refresh_status = {"state": "running", "checked": checked, "total": total}
    except Exception:
        logger.exception("Could not refresh localized Wikidata titles")
        _refresh_status = {"state": "error", "checked": checked, "total": total}
    else:
        _refresh_status = {"state": "completed", "checked": checked, "total": total}
