from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path
from threading import Lock
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel

from app.models.analysis import VideoAnalysis

JobState = Literal["queued", "running", "completed", "failed"]


class JobStatus(BaseModel):
    job_id: str
    status: JobState
    stage: str
    error: str | None = None


@dataclass(slots=True)
class JobRecord:
    job_id: str
    status: JobState
    stage: str
    error: str | None = None
    workspace: Path | None = None
    result: VideoAnalysis | None = None


class JobStore:
    def __init__(self) -> None:
        self._lock = Lock()
        self._jobs: dict[str, JobRecord] = {}

    def create(self, workspace: Path | None = None) -> JobRecord:
        record = JobRecord(
            job_id=uuid4().hex,
            status="queued",
            stage="queued",
            workspace=workspace,
        )
        with self._lock:
            self._jobs[record.job_id] = record
        return replace(record)

    def get(self, job_id: str) -> JobRecord | None:
        with self._lock:
            record = self._jobs.get(job_id)
            return replace(record) if record is not None else None

    def set_workspace(self, job_id: str, workspace: Path) -> None:
        self._mutate(job_id, workspace=Path(workspace))

    def set_running(self, job_id: str, stage: str = "analyzing") -> None:
        self._mutate(job_id, status="running", stage=stage, error=None)

    def set_completed(self, job_id: str, result: VideoAnalysis) -> None:
        self._mutate(job_id, status="completed", stage="completed", error=None, result=result)

    def set_failed(self, job_id: str, error: str) -> None:
        self._mutate(job_id, status="failed", stage="failed", error=error)

    def _mutate(self, job_id: str, **changes) -> None:
        with self._lock:
            record = self._jobs.get(job_id)
            if record is None:
                raise KeyError(job_id)
            for key, value in changes.items():
                setattr(record, key, value)
