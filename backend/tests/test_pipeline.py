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
