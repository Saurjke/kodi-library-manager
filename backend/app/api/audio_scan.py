from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from app.services import audio_scan
from app.services.audio_probe import ProbeError


router = APIRouter(prefix="/audio-scan")


class ScanInput(BaseModel):
    folders: list[str] = Field(min_length=1, max_length=100)
    kind: Literal["series", "movies", "all"] = "series"
    force: bool = False
    file_id: int | None = Field(default=None, gt=0)
    auto_apply: bool = False


class ApplyInput(BaseModel):
    skip_warnings: bool = False
    revision: str = Field(pattern=r"^[a-f0-9]{64}$")


class FolderInput(BaseModel):
    address: str = Field(min_length=1, max_length=2048)
    title: str | None = Field(default=None, max_length=100)


class SourcesInput(BaseModel):
    xml: str = Field(min_length=1, max_length=512 * 1024)


def job_response(value):
    if value is None:
        raise HTTPException(404, "scan_not_found")
    if value["summary"] is not None:
        value["summary"].pop("groups", None)
    return value


@router.get("/folders")
def folders():
    try:
        return {"items": audio_scan.folders()}
    except ProbeError as error:
        raise HTTPException(422, error.code) from None


@router.post("/folders")
def add_folder(payload: FolderInput):
    try:
        return {"id": audio_scan.save_folder(payload.address, payload.title)}
    except ProbeError as error:
        raise HTTPException(422, error.code) from None


@router.post("/folders/import")
def import_folders(payload: SourcesInput):
    try:
        return audio_scan.import_folders(payload.xml)
    except ProbeError as error:
        raise HTTPException(422, error.code) from None


@router.put("/folders/{folder_id}")
def edit_folder(folder_id: str, payload: FolderInput):
    try:
        return {"id": audio_scan.save_folder(payload.address, payload.title, folder_id)}
    except ProbeError as error:
        raise HTTPException(404 if error.code == "folder_not_found" else 422, error.code) from None


@router.delete("/folders/{folder_id}")
def remove_folder(folder_id: str):
    try:
        removed = audio_scan.remove_folder(folder_id)
    except ProbeError as error:
        raise HTTPException(422, error.code) from None
    if not removed:
        raise HTTPException(404, "folder_not_found")
    return {"ok": True}


@router.get("/latest")
def latest():
    value = audio_scan.job()
    return job_response(value) if value else None


@router.post("/jobs")
def start(payload: ScanInput):
    try:
        return job_response(audio_scan.start(
            payload.folders, payload.kind, payload.force, payload.file_id, auto_apply=payload.auto_apply,
        ))
    except ProbeError as error:
        raise HTTPException(422, error.code) from None


@router.get("/jobs")
def recent(folder_id: str | None = None):
    return {"items": audio_scan.recent_jobs(folder_id)}


@router.get("/history")
def history(page: int = Query(1, ge=1)):
    return audio_scan.history_page(page)

@router.get("/jobs/{job_id}")
def status(job_id: str):
    return job_response(audio_scan.job(job_id))


@router.post("/jobs/{job_id}/stop")
def stop(job_id: str):
    return job_response(audio_scan.stop(job_id))


@router.get("/jobs/{job_id}/report")
def report(job_id: str, page: int = Query(1, ge=1), issues: bool = False, folder_id: str | None = None, review: bool = False):
    value = audio_scan.report(job_id, page, issues, folder_id, review=review)
    if value is None:
        raise HTTPException(404, "scan_not_found")
    return value


@router.post("/jobs/{job_id}/apply")
def apply(job_id: str, payload: ApplyInput):
    try:
        return job_response(audio_scan.apply(job_id, payload.skip_warnings, payload.revision))
    except ProbeError as error:
        raise HTTPException(409, error.code) from None
