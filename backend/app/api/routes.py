import logging
from threading import Lock

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api import schemas
from app.db.sqlite import sqlite_engine
from app.services import english_titles
from app.services.system_service import SystemService

router=APIRouter(); system=SystemService()
logger = logging.getLogger("uvicorn.error")
sync_lock = Lock()

@router.get('/health')
def health():
    try:
        with sqlite_engine.connect() as connection:
            connection.execute(text("SELECT id FROM sync_state LIMIT 1")).first()
    except SQLAlchemyError:
        logger.exception("Could not read the local SQLite catalog")
        raise HTTPException(503, "catalog_unavailable") from None
    return {"status": "ok"}
@router.get('/system/status')
def system_status(): return system.kodi_status()

@router.get('/system/runtime')
def runtime_info():
    """Read-only platform characteristics visible to the backend container."""
    import os
    import platform
    from pathlib import Path
    cpu_model = None
    memory_gib = None
    hardware_model = None
    try:
        for line in Path('/proc/cpuinfo').read_text(errors='replace').splitlines():
            if line.lower().startswith(('model name', 'hardware', 'processor')) and ':' in line:
                candidate = line.split(':', 1)[1].strip()
                if candidate and not candidate.isdigit():
                    cpu_model = candidate[:100]
                    break
    except OSError:
        pass
    try:
        for line in Path('/proc/meminfo').read_text().splitlines():
            if line.startswith('MemTotal:'):
                memory_gib = round(int(line.split()[1]) / (1024 * 1024), 1)
                break
    except (OSError, ValueError, IndexError):
        pass
    try:
        name = Path('/sys/class/dmi/id/product_name').read_text().strip()
        if name and name.lower() not in ('none', 'default string', 'to be filled by o.e.m.'):
            hardware_model = name[:80]
    except OSError:
        pass
    return {
        'architecture': platform.machine(),
        'cpu_model': cpu_model,
        'logical_cpus': os.cpu_count(),
        'memory_gib': memory_gib,
        'hardware_model': hardware_model,
    }

@router.get('/sync/status')
def sync_status(): return system.sync_status()
@router.post('/sync')
def sync():
    if not sync_lock.acquire(blocking=False):
        raise HTTPException(409, "sync_in_progress")
    try:
        return system.sync()
    except Exception:
        logger.exception("Kodi library synchronization failed")
        raise HTTPException(500, "sync_failed") from None
    finally:
        sync_lock.release()
@router.get('/catalog/available-codecs')
def available_codecs():
    """Read codec chips from the actual synced SQLite snapshot, not a hardcoded shortlist."""
    import re
    from collections import Counter
    from app.db.sqlite import sqlite_engine
    from sqlalchemy import text

    known = {
        'hevc': 'HEVC', 'h264': 'H.264', 'vc1': 'VC-1',
        'av1': 'AV1', 'vp9': 'VP9', 'mpeg2': 'MPEG-2', 'mpeg4': 'MPEG-4',
    }
    def canonical(raw):
        compact = re.sub(r'[^a-z0-9]', '', raw.lower())
        if not compact: return None
        if 'hevc' in compact or 'h265' in compact or compact in ('hev1','hvc1'):return 'hevc'
        if 'h264' in compact or 'avc' in compact:return 'h264'
        if 'vc1' in compact or compact=='wmv3':return 'vc1'
        if 'av1' in compact or compact=='av01':return 'av1'
        if 'vp9' in compact:return 'vp9'
        if 'mpeg2' in compact:return 'mpeg2'
        if 'mpeg4' in compact or 'xvid' in compact or 'divx' in compact:return 'mpeg4'
        # Rare codec names are still searchable. IDs are validated before SQL use.
        return 'raw:'+compact[:48]
    def describe(values):
        counts=Counter()
        display={}
        for value in values:
            for raw in re.split(r'[,;/]',str(value or '')):
                raw=raw.strip()
                token=canonical(raw)
                if not token:continue
                counts[token]+=1
                display.setdefault(token,known.get(token,raw.upper()))
        ordered=sorted(counts,key=lambda k:(list(known).index(k) if k in known else len(known),display[k]))
        return [{'id':k,'label':display[k],'count':counts[k]} for k in ordered]
    with sqlite_engine.connect() as conn:
        movies=[row[0] for row in conn.execute(text('SELECT video_codec FROM movies WHERE video_codec IS NOT NULL'))]
        shows=[row[0] for row in conn.execute(text('SELECT video_codec FROM shows WHERE video_codec IS NOT NULL'))]
    movie_items=describe(movies)
    series_items=describe(shows)
    return {'movies':[v['id'] for v in movie_items], 'series':[v['id'] for v in series_items],
            'movies_details':movie_items, 'series_details':series_items}

@router.get('/movies', response_model=schemas.MediaPage, response_model_exclude_unset=True)
def movies(q:str|None=None,page:int=Query(1,ge=1),per_page:int=Query(50,ge=1,le=200),sort:str='title',filters:str='',collection_id:int|None=None,year:str='',genre:str='',desc:bool=False): return system.list_movies(q,page,per_page,sort,filters,collection_id,year,genre,desc)
@router.get('/movies/{movie_id}/related', response_model=schemas.Items[schemas.MediaSummary], response_model_exclude_unset=True)
def related_movies(movie_id:int):
    return {'items':system.related_movies(movie_id)}

@router.get('/movies/{movie_id}', response_model=schemas.MovieDetail, response_model_exclude_unset=True)
def movie_detail(movie_id:int):
    item=system.movie_detail(movie_id)
    if not item: raise HTTPException(status_code=404,detail='Movie not found')
    item["english_title"] = english_titles.read("movie", movie_id)
    return item

@router.get('/dashboard')
def dashboard():
    return system.dashboard()

from app.services import catalog_v4
@router.get('/shows', response_model=schemas.MediaPage, response_model_exclude_unset=True)
def shows(q:str='',page:int=Query(1,ge=1),per_page:int=Query(50,ge=1,le=200),filters:str='',year:str='',genre:str='',sort:str='title',desc:bool=False):
    return catalog_v4.list_shows(q,page,per_page,filters,year,genre,sort,desc)
@router.get('/shows/{show_id}/related', response_model=schemas.Items[schemas.MediaSummary], response_model_exclude_unset=True)
def related_shows(show_id:int):
    return {'items':catalog_v4.related_shows(show_id)}

@router.get('/shows/{show_id}', response_model=schemas.ShowDetail, response_model_exclude_unset=True)
def show_detail(show_id:int):
    result=catalog_v4.show_detail(show_id)
    if result is None:raise HTTPException(404,'Show not found')
    result["english_title"] = english_titles.read("series", show_id)
    return result


class EnglishTitleInput(BaseModel):
    title: str | None = Field(max_length=300)


@router.post("/media/{kind}/{media_id}/english-title/lookup", response_model=schemas.EnglishTitle)
def lookup_english_title(kind: english_titles.MediaType, media_id: int):
    result = english_titles.lookup(kind, media_id)
    if result is None:
        raise HTTPException(404, "media_not_found")
    return result


@router.put("/media/{kind}/{media_id}/english-title", response_model=schemas.EnglishTitle)
def set_english_title(kind: english_titles.MediaType, media_id: int, payload: EnglishTitleInput):
    result = english_titles.set_manual(kind, media_id, payload.title)
    if result is None:
        raise HTTPException(404, "media_not_found")
    return result


@router.get('/audio/{media_type}/{media_id}')
def audio_tracks(media_type:str,media_id:int):
    if media_type not in ('movie','episode'):raise HTTPException(400,'Unsupported type')
    return {'tracks':catalog_v4.tracks_for(media_type,media_id)}
@router.get('/collections', response_model=schemas.CatalogPage[schemas.Collection], response_model_exclude_unset=True)
def collections(q:str='',page:int=Query(1,ge=1),per_page:int=Query(50,ge=1,le=200)):
    return catalog_v4.list_collections(q,page,per_page)

@router.get('/collections/{collection_id}', response_model=schemas.CollectionDetail, response_model_exclude_unset=True)
def collection_detail(collection_id:int):
    result=catalog_v4.collection_detail(collection_id)
    if result is None:raise HTTPException(404,'Collection not found')
    return result

class CollectionExpectedCountInput(BaseModel):
    expected_count:int|None=Field(default=None,ge=1,le=10000)

@router.put('/collections/{collection_id}/expected-count')
def collection_expected_count(collection_id:int, payload:CollectionExpectedCountInput):
    result=catalog_v4.set_collection_expected_count(collection_id,payload.expected_count)
    if result is None:raise HTTPException(404,'Collection not found')
    return result

class DubbingInput(BaseModel):
    name:str=Field(min_length=1,max_length=200)
    dubbing_type:str|None=None

def check_media(media_type):
    if media_type not in ('movie','episode'):raise HTTPException(400,'Unsupported media type')

class ApplyDubbingsInput(BaseModel):
    source_episode_id:int=Field(gt=0)
    names:list[str]=Field(min_length=1,max_length=100)

@router.post('/dubbings/shows/{show_id}/apply-all')
def apply_show_dubbings(show_id:int,data:ApplyDubbingsInput):
    try:return catalog_v4.apply_dubbings_to_all_episodes(show_id,data.source_episode_id,data.names)
    except (ValueError,LookupError) as e:raise HTTPException(400,str(e))

class SeasonDubbingEntry(BaseModel):
    id:int|None=None
    name:str=Field(min_length=1,max_length=200)
    dubbing_type:str|None=None

class SeasonDubbingsInput(BaseModel):
    entries:list[SeasonDubbingEntry]|None=None
    names:list[str]|None=None  # Compatibility with earlier clients
    expected_ids:list[int]|None=None


class DubbingOrderInput(BaseModel):
    ids: list[int] = Field(min_length=2)


@router.put('/dubbings/shows/{show_id}/seasons/{season_number}/order', response_model=schemas.Items[schemas.SeasonDubbing])
def reorder_season_dubbings(show_id: int, season_number: int, data: DubbingOrderInput):
    try:
        return {"items": catalog_v4.reorder_dubbings(show_id, data.ids, season_number)}
    except ValueError as error:
        raise HTTPException(409, str(error)) from error


@router.put('/dubbings/movie/{media_id}/order', response_model=schemas.Items[schemas.Dubbing])
def reorder_movie_dubbings(media_id: int, data: DubbingOrderInput):
    try:
        return {"items": catalog_v4.reorder_dubbings(media_id, data.ids)}
    except ValueError as error:
        raise HTTPException(409, str(error)) from error


@router.get('/dubbings/shows/{show_id}/seasons', response_model=schemas.Items[schemas.SeasonDubbing], response_model_exclude_unset=True)
def get_season_dubbings(show_id:int):
    return {'items':catalog_v4.season_dubbings_for_show(show_id)}

@router.put('/dubbings/shows/{show_id}/seasons/{season_number}', response_model=schemas.Items[schemas.SeasonDubbing], response_model_exclude_unset=True)
def put_season_dubbings(show_id:int,season_number:int,data:SeasonDubbingsInput):
    try:
        entries = [entry.model_dump() for entry in data.entries] if data.entries is not None else (data.names or [])
        return catalog_v4.save_season_dubbings(show_id, season_number, entries,
            replace_all=data.expected_ids is not None, expected_ids=data.expected_ids)
    except (ValueError,LookupError) as e:raise HTTPException(400,str(e))

@router.get('/dubbings/shows/{show_id}', response_model=schemas.Items[schemas.EpisodeDubbing], response_model_exclude_unset=True)
def get_show_dubbings(show_id:int):return {'items':catalog_v4.show_dubbings(show_id)}

@router.get('/dubbings/{media_type}/{media_id}', response_model=schemas.Items[schemas.Dubbing], response_model_exclude_unset=True)
def get_dubbings(media_type:str,media_id:int):
    check_media(media_type)
    return {'items':catalog_v4.dubbings_for(media_type,media_id)}

@router.post('/dubbings/{media_type}/{media_id}', response_model=schemas.Items[schemas.Dubbing], response_model_exclude_unset=True)
def create_dubbing(media_type:str,media_id:int,data:DubbingInput):
    check_media(media_type)
    try:return {'items':catalog_v4.add_dubbing(media_type,media_id,data.name,data.dubbing_type)}
    except (ValueError,LookupError) as e:raise HTTPException(400,str(e))

@router.put('/dubbings/{dubbing_id}')
def edit_dubbing(dubbing_id:int,data:DubbingInput,media_id:int|None=None):
    try:
        catalog_v4.update_dubbing(dubbing_id,data.name,data.dubbing_type,
                                  set_type='dubbing_type' in data.model_fields_set,media_id=media_id)
        return {'ok':True}
    except (ValueError,LookupError) as e:raise HTTPException(400,str(e))

@router.delete('/dubbings/{dubbing_id}')
def remove_dubbing(dubbing_id:int,media_id:int|None=None):
    try:catalog_v4.delete_dubbing(dubbing_id,media_id=media_id);return {'ok':True}
    except LookupError as e:raise HTTPException(404,str(e))
