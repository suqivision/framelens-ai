from pathlib import Path

from app.core.pipeline import AnalysisPipeline


def test_pipeline_analyzes_synthetic_hard_cut(two_scene_video: Path, tmp_path: Path):
    pipeline = AnalysisPipeline(tmp_path / "work")
    analysis = pipeline.analyze(two_scene_video)

    assert len(analysis.shots) >= 2
    assert analysis.summary.shot_count == len(analysis.shots)
    for shot in analysis.shots:
        assert shot.keyframes.start
        assert shot.keyframes.middle
        assert shot.keyframes.end
        assert shot.keyframes.hero
        assert shot.image_metrics.brightness is not None
        assert shot.prompt_fields.timing


def test_pipeline_keeps_result_when_motion_analysis_fails(two_scene_video: Path, tmp_path: Path, monkeypatch):
    def explode(_frames):
        raise RuntimeError("synthetic motion failure")

    monkeypatch.setattr("app.core.pipeline.analyze_motion", explode)
    pipeline = AnalysisPipeline(tmp_path / "work")
    analysis = pipeline.analyze(two_scene_video)

    assert analysis.shots
    for shot in analysis.shots:
        assert shot.motion is None
        assert any("motion analysis failure" in warning.lower() for warning in shot.warnings)


def test_pipeline_uses_explicit_workspace(two_scene_video: Path, tmp_path: Path):
    pipeline = AnalysisPipeline(tmp_path / "work")
    workspace = tmp_path / "explicit-analysis"

    analysis = pipeline.analyze(two_scene_video, workspace=workspace)

    assert analysis.shots
    assert workspace.is_dir()
    assert any((workspace / shot.keyframes.hero).exists() for shot in analysis.shots if shot.keyframes.hero)
    assert not list((tmp_path / "work").glob("*")) if (tmp_path / "work").exists() else True


def test_pipeline_reports_monotonic_progress(two_scene_video: Path, tmp_path: Path):
    pipeline = AnalysisPipeline(tmp_path / "work")
    events: list[tuple[str, float]] = []

    pipeline.analyze(two_scene_video, on_progress=lambda stage, value: events.append((stage, value)))

    assert events
    assert events[0][0] == "probing"
    assert any(stage == "detecting-scenes" for stage, _ in events)
    assert any(stage == "analyzing-shots" for stage, _ in events)
    assert events[-1][0] == "finalizing"
    values = [value for _, value in events]
    assert values == sorted(values)
    assert all(0.0 <= value <= 1.0 for value in values)


def test_explicit_analysis_workspace_is_private_on_posix(two_scene_video: Path, tmp_path: Path):
    import os
    import stat

    if os.name == "nt":
        import pytest
        pytest.skip("POSIX permissions are not meaningful on Windows")

    workspace = tmp_path / "private-analysis"
    AnalysisPipeline(tmp_path / "work").analyze(two_scene_video, workspace=workspace)

    assert stat.S_IMODE(workspace.stat().st_mode) == 0o700


def test_pipeline_handles_single_frame_mp4(tmp_path: Path):
    import cv2
    import numpy as np
    import pytest

    video = tmp_path / "one-frame.mp4"
    writer = cv2.VideoWriter(str(video), cv2.VideoWriter_fourcc(*"mp4v"), 30, (96, 64))
    if not writer.isOpened():
        pytest.skip("mp4v encoder unavailable")
    frame = np.full((64, 96, 3), 128, dtype=np.uint8)
    cv2.circle(frame, (48, 32), 10, (255, 255, 255), -1)
    writer.write(frame)
    writer.release()

    workspace = tmp_path / "single-analysis"
    analysis = AnalysisPipeline(tmp_path / "work").analyze(video, workspace=workspace)

    assert analysis.summary.shot_count == 1
    shot = analysis.shots[0]
    assert (workspace / shot.keyframes.hero).is_file()
    assert shot.keyframes.hero.endswith("hero.jpg")


def test_pipeline_downscales_motion_frames_before_analysis(two_scene_video: Path, tmp_path: Path, monkeypatch):
    import numpy as np
    from app.models.analysis import MotionAnalysis

    original_read = AnalysisPipeline._read_frames_at
    large = np.zeros((1200, 1600, 3), dtype=np.uint8)
    seen_shapes: list[tuple[int, int]] = []

    def fake_read(video_path, timestamps):
        # Hero sampling asks for five timestamps; leave that path on the real video.
        if len(timestamps) == 5:
            return original_read(video_path, timestamps)
        return [(timestamp, large.copy()) for timestamp in timestamps]

    def capture_motion(frames):
        seen_shapes.extend(frame.shape[:2] for frame in frames)
        return MotionAnalysis(label="mixed/uncertain", confidence=0.0)

    monkeypatch.setattr(AnalysisPipeline, "_read_frames_at", staticmethod(fake_read))
    monkeypatch.setattr("app.core.pipeline.analyze_motion", capture_motion)

    AnalysisPipeline(tmp_path / "work").analyze(two_scene_video)

    assert seen_shapes
    assert max(max(height, width) for height, width in seen_shapes) <= 960
