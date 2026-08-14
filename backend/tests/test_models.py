from app.models.analysis import MotionAnalysis, SemanticAnalysis, ShotAnalysis, ShotTiming


def test_unknown_semantic_fields_default_to_none():
    semantic = SemanticAnalysis()
    assert semantic.shot_scale is None
    assert semantic.lighting is None


def test_motion_confidence_must_be_unit_interval():
    motion = MotionAnalysis(
        label="static",
        confidence=0.75,
        global_intensity=0.0,
        residual_intensity=0.0,
    )
    assert motion.confidence == 0.75


def test_shot_duration_matches_timing():
    shot = ShotAnalysis(
        index=0,
        timing=ShotTiming(start_seconds=1.0, end_seconds=3.5, start_frame=24, end_frame=84),
    )
    assert shot.timing.duration_seconds == 2.5
