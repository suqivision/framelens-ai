from pathlib import Path

from fastapi.testclient import TestClient

from app.api.analysis import get_job_store, get_pipeline, get_upload_root
from app.jobs.store import JobStore
from app.main import create_app
from app.models.analysis import VideoAnalysis, VideoMetadata, VideoSummary


class FakePipeline:
    def __init__(self):
        self.seen_paths: list[Path] = []

    def analyze(self, video_path: Path) -> VideoAnalysis:
        self.seen_paths.append(Path(video_path))
        return VideoAnalysis(
            source_name=Path(video_path).name,
            metadata=VideoMetadata(
                duration_seconds=1,
                width=16,
                height=16,
                fps=24,
                video_codec="fake",
                has_audio=False,
            ),
            shots=[],
            summary=VideoSummary(
                shot_count=0,
                average_shot_duration=0,
                median_shot_duration=0,
                shortest_shot_duration=0,
                longest_shot_duration=0,
                average_motion_intensity=0,
            ),
        )


def _client(tmp_path: Path):
    app = create_app()
    store = JobStore()
    pipeline = FakePipeline()
    app.dependency_overrides[get_job_store] = lambda: store
    app.dependency_overrides[get_pipeline] = lambda: pipeline
    app.dependency_overrides[get_upload_root] = lambda: tmp_path / "uploads"
    return TestClient(app), store, pipeline


def test_health_endpoint():
    client = TestClient(create_app())
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_analysis_upload_returns_job_and_completed_result(tmp_path: Path):
    client, _, _ = _client(tmp_path)
    response = client.post(
        "/api/analysis",
        files={"file": ("clip.mp4", b"fake-video", "video/mp4")},
    )
    assert response.status_code == 202
    job_id = response.json()["job_id"]

    status = client.get(f"/api/analysis/{job_id}")
    assert status.status_code == 200
    assert status.json()["status"] == "completed"

    result = client.get(f"/api/analysis/{job_id}/result")
    assert result.status_code == 200
    assert result.json()["source_name"] == "clip.mp4"


def test_uploaded_filename_is_sanitized(tmp_path: Path):
    client, _, pipeline = _client(tmp_path)
    response = client.post(
        "/api/analysis",
        files={"file": ("../../evil clip?.mp4", b"fake-video", "video/mp4")},
    )
    assert response.status_code == 202
    assert pipeline.seen_paths
    assert pipeline.seen_paths[0].name == "evil_clip_.mp4"
    assert ".." not in pipeline.seen_paths[0].as_posix()


def test_unknown_job_returns_404(tmp_path: Path):
    client, _, _ = _client(tmp_path)
    assert client.get("/api/analysis/does-not-exist").status_code == 404
    assert client.get("/api/analysis/does-not-exist/result").status_code == 404
