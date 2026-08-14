from pathlib import Path

from app.exporters.json_export import export_json
from app.exporters.blueprint_export import render_blueprint
from app.exporters.markdown_export import export_markdown, render_markdown
from app.models.analysis import (
    ImageMetrics,
    KeyframeSet,
    MotionAnalysis,
    PromptFields,
    ShotAnalysis,
    ShotTiming,
    VideoAnalysis,
    VideoMetadata,
    VideoSummary,
)


def _analysis() -> VideoAnalysis:
    shots = [
        ShotAnalysis(
            index=0,
            timing=ShotTiming(start_seconds=0, end_seconds=1, start_frame=0, end_frame=24),
            keyframes=KeyframeSet(hero="shots/000/hero.jpg"),
            image_metrics=ImageMetrics(brightness=120, palette=["#111111"]),
            motion=MotionAnalysis(label="static", confidence=0.9, global_intensity=0, residual_intensity=0),
            prompt_fields=PromptFields(timing="1.0-second shot"),
        ),
        ShotAnalysis(
            index=1,
            timing=ShotTiming(start_seconds=1, end_seconds=3, start_frame=24, end_frame=72),
            keyframes=KeyframeSet(hero="shots/001/hero.jpg"),
            image_metrics=ImageMetrics(brightness=140, palette=["#222222"]),
            motion=MotionAnalysis(label="pan-right", confidence=0.8, global_intensity=20, residual_intensity=2),
            prompt_fields=PromptFields(camera_motion="pan-right", timing="2.0-second shot"),
        ),
    ]
    return VideoAnalysis(
        source_name="demo.mp4",
        metadata=VideoMetadata(duration_seconds=3, width=640, height=360, fps=24, video_codec="h264", has_audio=False),
        shots=shots,
        summary=VideoSummary(
            shot_count=2,
            average_shot_duration=1.5,
            median_shot_duration=1.5,
            shortest_shot_duration=1,
            longest_shot_duration=2,
            average_motion_intensity=11,
            camera_motion_distribution={"static": 1, "pan-right": 1},
            dominant_palette=["#111111", "#222222"],
            rhythm=[1, 2],
        ),
    )


def test_json_export_round_trips(tmp_path: Path):
    analysis = _analysis()
    output = export_json(analysis, tmp_path / "analysis.json")
    restored = VideoAnalysis.model_validate_json(output.read_text())
    assert restored == analysis


def test_markdown_orders_shots_and_includes_motion(tmp_path: Path):
    analysis = _analysis()
    text = render_markdown(analysis)
    assert text.index("## Shot 1") < text.index("## Shot 2")
    assert "0.000s → 1.000s" in text
    assert "pan-right" in text
    output = export_markdown(analysis, tmp_path / "analysis.md")
    assert output.read_text() == text


def test_blueprint_is_concise_creator_sequence():
    text = render_blueprint(_analysis())
    assert text.startswith("# FrameLens Shot Blueprint: demo.mp4")
    assert "2 shots" in text
    assert "SHOT 01" in text
    assert "SHOT 02" in text
    assert "00:00.000 → 00:01.000" in text
    assert "motion: pan-right · confidence 80%" in text
    assert "prompt: camera movement: pan-right, timing: 2.0-second shot" in text
