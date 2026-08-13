import pytest

from app.core.summary import summarize_video
from app.models.analysis import ImageMetrics, MotionAnalysis, ShotAnalysis, ShotTiming


def _shot(index: int, duration: float, label: str, color: str) -> ShotAnalysis:
    return ShotAnalysis(
        index=index,
        timing=ShotTiming(
            start_seconds=float(index * 10),
            end_seconds=float(index * 10 + duration),
            start_frame=index * 240,
            end_frame=index * 240 + int(duration * 24),
        ),
        image_metrics=ImageMetrics(palette=[color]),
        motion=MotionAnalysis(label=label, confidence=0.8, global_intensity=10.0, residual_intensity=2.0),
    )


def test_summary_aggregates_duration_motion_and_palette():
    shots = [
        _shot(0, 1, "static", "#111111"),
        _shot(1, 2, "pan-right", "#222222"),
        _shot(2, 6, "static", "#111111"),
    ]
    summary = summarize_video(shots)
    assert summary.shot_count == 3
    assert summary.average_shot_duration == pytest.approx(3.0)
    assert summary.median_shot_duration == pytest.approx(2.0)
    assert summary.shortest_shot_duration == pytest.approx(1.0)
    assert summary.longest_shot_duration == pytest.approx(6.0)
    assert summary.rhythm == [1.0, 2.0, 6.0]
    assert summary.camera_motion_distribution == {"static": 2, "pan-right": 1}
    assert summary.dominant_palette[0] == "#111111"


def test_motion_distribution_excludes_uncertain_and_low_confidence_labels():
    shots = [
        _shot(0, 1, "pan-right", "#111111"),
        _shot(1, 1, "static", "#222222"),
        _shot(2, 1, "mixed/uncertain", "#333333"),
    ]
    shots[1].motion.confidence = 0.4
    shots[2].motion.confidence = 0.0

    summary = summarize_video(shots)

    assert summary.camera_motion_distribution == {"pan-right": 1}
