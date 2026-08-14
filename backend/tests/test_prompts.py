from app.exporters.prompts import build_prompt_fields, render_universal_prompt
from app.models.analysis import ImageMetrics, MotionAnalysis, PromptFields, SemanticAnalysis, ShotAnalysis, ShotTiming


def test_renderer_omits_unknown_fields():
    fields = PromptFields(camera_motion="pan-right", palette="#112233, #445566", timing="3.2-second shot")
    text = render_universal_prompt(fields)
    assert "pan-right" in text
    assert "#112233" in text
    assert "3.2-second shot" in text
    assert "None" not in text
    assert "Lens:" not in text


def test_build_prompt_fields_uses_measured_and_semantic_data():
    shot = ShotAnalysis(
        index=0,
        timing=ShotTiming(start_seconds=0, end_seconds=3.2, start_frame=0, end_frame=77),
        image_metrics=ImageMetrics(palette=["#112233", "#445566"]),
        motion=MotionAnalysis(label="pan-right", confidence=0.9, global_intensity=20, residual_intensity=3),
        semantic=SemanticAnalysis(shot_scale="medium shot", lighting="soft side light"),
    )
    fields = build_prompt_fields(shot)
    assert fields.camera_motion == "pan-right"
    assert fields.framing == "medium shot"
    assert fields.lighting == "soft side light"
    assert fields.timing == "3.2-second shot"
    assert fields.palette == "#112233, #445566"


def test_build_prompt_fields_omits_low_confidence_camera_motion():
    shot = ShotAnalysis(
        index=0,
        timing=ShotTiming(start_seconds=0, end_seconds=2, start_frame=0, end_frame=48),
        motion=MotionAnalysis(
            label="pan-right",
            confidence=0.4,
            global_intensity=12,
            residual_intensity=2,
        ),
    )

    fields = build_prompt_fields(shot)

    assert fields.camera_motion is None
