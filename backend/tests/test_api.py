from pathlib import Path

from fastapi.testclient import TestClient

from app.api.analysis import get_analysis_root, get_job_store, get_pipeline, get_upload_root
from app.jobs.store import JobStore
from app.main import create_app
from app.models.analysis import PromptFields, ShotAnalysis, ShotTiming, VideoAnalysis, VideoMetadata, VideoSummary


class FakePipeline:
    def __init__(self):
        self.seen_paths: list[Path] = []
        self.seen_workspaces: list[Path | None] = []

    def analyze(self, video_path: Path, workspace: Path | None = None, on_progress=None) -> VideoAnalysis:
        self.seen_paths.append(Path(video_path))
        self.seen_workspaces.append(workspace)
        if on_progress is not None:
            on_progress("detecting-scenes", 0.2)
            on_progress("analyzing-shots", 0.7)
        if workspace is not None:
            (workspace / "shots" / "000").mkdir(parents=True, exist_ok=True)
            (workspace / "shots" / "000" / "hero.jpg").write_bytes(b"hero")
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
            shots=[
                ShotAnalysis(
                    index=0,
                    timing=ShotTiming(start_seconds=0, end_seconds=1, start_frame=0, end_frame=24),
                    prompt_fields=PromptFields(camera_motion="pan-right", timing="1.0-second shot"),
                )
            ],
            summary=VideoSummary(
                shot_count=1,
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
    app.dependency_overrides[get_analysis_root] = lambda: tmp_path / "analysis"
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


def test_completed_job_serves_artifact_from_analysis_workspace(tmp_path: Path):
    client, _, pipeline = _client(tmp_path)
    response = client.post(
        "/api/analysis",
        files={"file": ("clip.mp4", b"fake-video", "video/mp4")},
    )
    job_id = response.json()["job_id"]

    artifact = client.get(f"/api/analysis/{job_id}/artifacts/shots/000/hero.jpg")

    assert artifact.status_code == 200
    assert artifact.content == b"hero"
    assert pipeline.seen_workspaces and pipeline.seen_workspaces[0] is not None


def test_artifact_endpoint_rejects_path_traversal(tmp_path: Path):
    client, _, _ = _client(tmp_path)
    response = client.post(
        "/api/analysis",
        files={"file": ("clip.mp4", b"fake-video", "video/mp4")},
    )
    job_id = response.json()["job_id"]

    response = client.get(f"/api/analysis/{job_id}/artifacts/%2E%2E/%2E%2E/etc/passwd")

    assert response.status_code in {400, 404}


def test_export_endpoints_return_completed_analysis(tmp_path: Path):
    client, _, _ = _client(tmp_path)
    response = client.post(
        "/api/analysis",
        files={"file": ("clip.mp4", b"fake-video", "video/mp4")},
    )
    job_id = response.json()["job_id"]

    json_export = client.get(f"/api/analysis/{job_id}/export/json")
    markdown_export = client.get(f"/api/analysis/{job_id}/export/markdown")
    prompt = client.get(f"/api/analysis/{job_id}/shots/0/prompt")

    assert json_export.status_code == 200
    assert json_export.json()["source_name"] == "clip.mp4"
    assert "attachment" in json_export.headers["content-disposition"]
    assert markdown_export.status_code == 200
    assert "# FrameLens Analysis: clip.mp4" in markdown_export.text
    assert prompt.status_code == 200
    assert "camera movement: pan-right" in prompt.text


def test_prompt_endpoint_rejects_invalid_shot_index(tmp_path: Path):
    client, _, _ = _client(tmp_path)
    response = client.post(
        "/api/analysis",
        files={"file": ("clip.mp4", b"fake-video", "video/mp4")},
    )
    job_id = response.json()["job_id"]

    response = client.get(f"/api/analysis/{job_id}/shots/99/prompt")

    assert response.status_code == 404


def test_export_requires_completed_job(tmp_path: Path):
    client, store, _ = _client(tmp_path)
    record = store.create()

    response = client.get(f"/api/analysis/{record.job_id}/export/markdown")

    assert response.status_code == 409


def test_job_status_exposes_unit_interval_progress(tmp_path: Path):
    client, _, _ = _client(tmp_path)
    response = client.post(
        "/api/analysis",
        files={"file": ("clip.mp4", b"fake-video", "video/mp4")},
    )
    job_id = response.json()["job_id"]

    status = client.get(f"/api/analysis/{job_id}")

    assert status.status_code == 200
    assert status.json()["progress"] == 1.0


def test_root_serves_creator_web_app():
    client = TestClient(create_app())

    response = client.get("/")

    assert response.status_code == 200
    assert "FrameLens AI" in response.text
    assert 'id="upload-zone"' in response.text
    assert 'id="blueprint-export"' in response.text
    assert 'id="shot-filters"' in response.text


def test_assets_are_served_without_shadowing_api():
    client = TestClient(create_app())

    css = client.get("/assets/styles.css")
    health = client.get("/api/health")

    assert css.status_code == 200
    assert "--bg" in css.text
    assert health.status_code == 200


def test_blueprint_export_returns_creator_sequence(tmp_path: Path):
    client, _, _ = _client(tmp_path)
    response = client.post(
        "/api/analysis",
        files={"file": ("clip.mp4", b"fake-video", "video/mp4")},
    )
    job_id = response.json()["job_id"]

    blueprint = client.get(f"/api/analysis/{job_id}/export/blueprint")

    assert blueprint.status_code == 200
    assert "# FrameLens Shot Blueprint: clip.mp4" in blueprint.text
    assert "SHOT 01" in blueprint.text
    assert "attachment" in blueprint.headers["content-disposition"]


def test_delete_completed_job_removes_temp_files_and_record(tmp_path: Path):
    client, _, _ = _client(tmp_path)
    response = client.post(
        "/api/analysis",
        files={"file": ("clip.mp4", b"fake-video", "video/mp4")},
    )
    job_id = response.json()["job_id"]
    upload_dir = tmp_path / "uploads" / job_id
    analysis_dir = tmp_path / "analysis" / job_id
    assert upload_dir.exists()
    assert analysis_dir.exists()

    deleted = client.delete(f"/api/analysis/{job_id}")

    assert deleted.status_code == 204
    assert not upload_dir.exists()
    assert not analysis_dir.exists()
    assert client.get(f"/api/analysis/{job_id}").status_code == 404
