from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path
from urllib.parse import quote

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import FileResponse, PlainTextResponse, Response
from pydantic import BaseModel

from app.core.ffmpeg import safe_filename
from app.core.pipeline import AnalysisPipeline
from app.exporters.blueprint_export import render_blueprint
from app.exporters.markdown_export import render_markdown
from app.exporters.prompts import render_universal_prompt
from app.jobs.store import JobStatus, JobStore
from app.models.analysis import VideoAnalysis

MAX_UPLOAD_BYTES = 2 * 1024 * 1024 * 1024
_CHUNK_BYTES = 1024 * 1024

_router = APIRouter(prefix="/api/analysis", tags=["analysis"])
_store = JobStore()
_pipeline = AnalysisPipeline(Path(tempfile.gettempdir()) / "framelens-analysis")


class CreateJobResponse(BaseModel):
    job_id: str


def _make_private_directory(path: Path, *, parents: bool = False) -> None:
    path.mkdir(parents=parents, exist_ok=False, mode=0o700)
    if os.name != "nt":
        path.chmod(0o700)


def _attachment_header(filename: str) -> str:
    suffix = Path(filename).suffix
    ascii_name = "".join(
        char if 32 <= ord(char) < 127 and char not in {'"', '\\', '/', ';'} else "_"
        for char in filename
    ).strip(" ._")
    if not ascii_name:
        ascii_name = f"framelens{suffix}" if suffix else "framelens-export"
    encoded = quote(filename, safe="")
    return f'attachment; filename="{ascii_name}"; filename*=UTF-8\'\'{encoded}'


def _cleanup_upload_workspace(upload_workspace: Path) -> None:
    if upload_workspace.exists():
        shutil.rmtree(upload_workspace, ignore_errors=True)


def _completed_result(job_id: str, store: JobStore) -> VideoAnalysis:
    record = store.get(job_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Analysis job not found")
    if record.status != "completed" or record.result is None:
        raise HTTPException(status_code=409, detail="Analysis is not completed")
    return record.result


def get_job_store() -> JobStore:
    return _store


def get_pipeline() -> AnalysisPipeline:
    return _pipeline


def get_upload_root() -> Path:
    return Path(tempfile.gettempdir()) / "framelens-uploads"


def get_analysis_root() -> Path:
    return Path(tempfile.gettempdir()) / "framelens-analysis"


def _remove_job_directory(root: Path, candidate: Path) -> None:
    root = root.resolve()
    candidate = candidate.resolve()
    if candidate == root or root not in candidate.parents:
        raise RuntimeError("Refusing to remove directory outside analysis roots")
    if candidate.exists():
        shutil.rmtree(candidate)


def _run_job(
    job_id: str,
    video_path: Path,
    workspace: Path,
    pipeline: AnalysisPipeline,
    store: JobStore,
) -> None:
    try:
        try:
            store.set_running(job_id, "probing", 0.01)
        except KeyError:
            return
        current = store.get(job_id)
        if current is not None and current.delete_requested:
            return

        try:
            result = pipeline.analyze(
                video_path,
                workspace=workspace,
                on_progress=lambda stage, progress: store.set_running(job_id, stage, progress),
            )
        except Exception as exc:
            store.set_failed(job_id, str(exc))
        else:
            store.set_completed(job_id, result)
    finally:
        video_path.unlink(missing_ok=True)
        try:
            video_path.parent.rmdir()
        except OSError:
            pass

        record = store.get(job_id)
        if record is not None and record.delete_requested:
            shutil.rmtree(workspace, ignore_errors=True)
            store.delete(job_id)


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
    destination = upload_workspace / filename
    analysis_workspace = analysis_root / record.job_id

    total = 0
    try:
        _make_private_directory(upload_workspace, parents=True)
        store.set_workspace(record.job_id, analysis_workspace)
        with destination.open("wb") as handle:
            while True:
                chunk = await file.read(_CHUNK_BYTES)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_UPLOAD_BYTES:
                    raise HTTPException(
                        status_code=413,
                        detail="Upload exceeds the 2 GiB limit",
                    )
                handle.write(chunk)

        background_tasks.add_task(
            _run_job, record.job_id, destination, analysis_workspace, pipeline, store
        )
        return CreateJobResponse(job_id=record.job_id)
    except BaseException:
        _cleanup_upload_workspace(upload_workspace)
        store.delete(record.job_id)
        raise
    finally:
        try:
            await file.close()
        except Exception:
            pass


@_router.get("/{job_id}", response_model=JobStatus)
def get_analysis_status(job_id: str, store: JobStore = Depends(get_job_store)) -> JobStatus:
    record = store.get(job_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Analysis job not found")
    return JobStatus(
        job_id=record.job_id,
        status=record.status,
        stage=record.stage,
        progress=record.progress,
        error=record.error,
    )


@_router.get("/{job_id}/result", response_model=VideoAnalysis)
def get_analysis_result(job_id: str, store: JobStore = Depends(get_job_store)) -> VideoAnalysis:
    return _completed_result(job_id, store)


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


@_router.get("/{job_id}/export/json")
def export_analysis_json(job_id: str, store: JobStore = Depends(get_job_store)) -> Response:
    analysis = _completed_result(job_id, store)
    filename = f"{Path(safe_filename(analysis.source_name)).stem or 'analysis'}-framelens.json"
    return Response(
        content=analysis.model_dump_json(indent=2, exclude_none=True),
        media_type="application/json",
        headers={"Content-Disposition": _attachment_header(filename)},
    )


@_router.get("/{job_id}/export/markdown")
def export_analysis_markdown(
    job_id: str, store: JobStore = Depends(get_job_store)
) -> PlainTextResponse:
    analysis = _completed_result(job_id, store)
    filename = f"{Path(safe_filename(analysis.source_name)).stem or 'analysis'}-framelens.md"
    return PlainTextResponse(
        content=render_markdown(analysis),
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": _attachment_header(filename)},
    )


@_router.get("/{job_id}/export/blueprint")
def export_analysis_blueprint(
    job_id: str, store: JobStore = Depends(get_job_store)
) -> PlainTextResponse:
    analysis = _completed_result(job_id, store)
    filename = f"{Path(safe_filename(analysis.source_name)).stem or 'analysis'}-shot-blueprint.txt"
    return PlainTextResponse(
        content=render_blueprint(analysis),
        media_type="text/plain; charset=utf-8",
        headers={"Content-Disposition": _attachment_header(filename)},
    )


@_router.get("/{job_id}/shots/{shot_index}/prompt")
def get_shot_prompt(
    job_id: str, shot_index: int, store: JobStore = Depends(get_job_store)
) -> PlainTextResponse:
    analysis = _completed_result(job_id, store)
    shot = next((item for item in analysis.shots if item.index == shot_index), None)
    if shot is None:
        raise HTTPException(status_code=404, detail="Shot not found")
    return PlainTextResponse(render_universal_prompt(shot.prompt_fields))


@_router.delete("/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_analysis(
    job_id: str,
    store: JobStore = Depends(get_job_store),
    upload_root: Path = Depends(get_upload_root),
    analysis_root: Path = Depends(get_analysis_root),
) -> Response:
    record = store.get(job_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Analysis job not found")
    if record.status in {"queued", "running"}:
        store.request_delete(job_id)
        return Response(status_code=status.HTTP_202_ACCEPTED)

    _remove_job_directory(upload_root, upload_root / job_id)
    analysis_workspace = record.workspace or (analysis_root / job_id)
    _remove_job_directory(analysis_root, analysis_workspace)
    store.delete(job_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
