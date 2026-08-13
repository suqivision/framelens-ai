from __future__ import annotations

import tempfile
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app.core.ffmpeg import safe_filename
from app.core.pipeline import AnalysisPipeline
from app.jobs.store import JobStatus, JobStore
from app.models.analysis import VideoAnalysis

MAX_UPLOAD_BYTES = 2 * 1024 * 1024 * 1024
_CHUNK_BYTES = 1024 * 1024

_router = APIRouter(prefix="/api/analysis", tags=["analysis"])
_store = JobStore()
_pipeline = AnalysisPipeline(Path(tempfile.gettempdir()) / "framelens-analysis")


class CreateJobResponse(BaseModel):
    job_id: str


def get_job_store() -> JobStore:
    return _store


def get_pipeline() -> AnalysisPipeline:
    return _pipeline


def get_upload_root() -> Path:
    return Path(tempfile.gettempdir()) / "framelens-uploads"


def get_analysis_root() -> Path:
    return Path(tempfile.gettempdir()) / "framelens-analysis"


def _run_job(
    job_id: str,
    video_path: Path,
    workspace: Path,
    pipeline: AnalysisPipeline,
    store: JobStore,
) -> None:
    store.set_running(job_id, "analyzing")
    try:
        result = pipeline.analyze(video_path, workspace=workspace)
    except Exception as exc:
        store.set_failed(job_id, str(exc))
        return
    store.set_completed(job_id, result)


@_router.post("", response_model=CreateJobResponse, status_code=status.HTTP_202_ACCEPTED)
async def create_analysis(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    store: JobStore = Depends(get_job_store),
    pipeline: AnalysisPipeline = Depends(get_pipeline),
    upload_root: Path = Depends(get_upload_root),
    analysis_root: Path = Depends(get_analysis_root),
) -> CreateJobResponse:
    filename = safe_filename(file.filename or "video")
    record = store.create()
    upload_workspace = upload_root / record.job_id
    upload_workspace.mkdir(parents=True, exist_ok=False)
    destination = upload_workspace / filename
    analysis_workspace = analysis_root / record.job_id
    store.set_workspace(record.job_id, analysis_workspace)

    total = 0
    try:
        with destination.open("wb") as handle:
            while True:
                chunk = await file.read(_CHUNK_BYTES)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_UPLOAD_BYTES:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail="Upload exceeds the 2 GiB limit",
                    )
                handle.write(chunk)
    except Exception:
        destination.unlink(missing_ok=True)
        try:
            upload_workspace.rmdir()
        except OSError:
            pass
        raise
    finally:
        await file.close()

    background_tasks.add_task(
        _run_job, record.job_id, destination, analysis_workspace, pipeline, store
    )
    return CreateJobResponse(job_id=record.job_id)


@_router.get("/{job_id}", response_model=JobStatus)
def get_analysis_status(job_id: str, store: JobStore = Depends(get_job_store)) -> JobStatus:
    record = store.get(job_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Analysis job not found")
    return JobStatus(
        job_id=record.job_id,
        status=record.status,
        stage=record.stage,
        error=record.error,
    )


@_router.get("/{job_id}/result", response_model=VideoAnalysis)
def get_analysis_result(job_id: str, store: JobStore = Depends(get_job_store)) -> VideoAnalysis:
    record = store.get(job_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Analysis job not found")
    if record.status != "completed" or record.result is None:
        raise HTTPException(status_code=409, detail="Analysis is not completed")
    return record.result


router = _router


@_router.get("/{job_id}/artifacts/{artifact_path:path}")
def get_analysis_artifact(
    job_id: str, artifact_path: str, store: JobStore = Depends(get_job_store)
) -> FileResponse:
    record = store.get(job_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Analysis job not found")
    if record.workspace is None:
        raise HTTPException(status_code=404, detail="Analysis artifacts are unavailable")

    root = record.workspace.resolve()
    candidate = (root / artifact_path).resolve()
    if candidate == root or root not in candidate.parents:
        raise HTTPException(status_code=400, detail="Invalid artifact path")
    if not candidate.is_file():
        raise HTTPException(status_code=404, detail="Artifact not found")
    return FileResponse(candidate)
