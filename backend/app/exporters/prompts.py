from __future__ import annotations

from app.core.motion import MOTION_CONFIDENCE_THRESHOLD
from app.models.analysis import PromptFields, ShotAnalysis


def build_prompt_fields(shot: ShotAnalysis) -> PromptFields:
    semantic = shot.semantic
    motion_label = None
    if (
        shot.motion is not None
        and shot.motion.label != "mixed/uncertain"
        and shot.motion.confidence >= MOTION_CONFIDENCE_THRESHOLD
    ):
        motion_label = shot.motion.label

    palette = ", ".join(shot.image_metrics.palette) or None
    return PromptFields(
        subject_motion=semantic.subject_action,
        camera_motion=motion_label,
        framing=semantic.shot_scale,
        camera_angle=semantic.camera_angle,
        lens=semantic.lens_tendency,
        composition=semantic.composition,
        lighting=semantic.lighting,
        palette=palette,
        environment=semantic.environment,
        timing=f"{shot.timing.duration_seconds:.1f}-second shot",
    )


def render_universal_prompt(fields: PromptFields) -> str:
    ordered: list[tuple[str, str | None]] = [
        ("subject", fields.subject),
        ("framing", fields.framing),
        ("camera angle", fields.camera_angle),
        ("camera movement", fields.camera_motion),
        ("subject movement", fields.subject_motion),
        ("composition", fields.composition),
        ("lens", fields.lens),
        ("lighting", fields.lighting),
        ("palette", fields.palette),
        ("environment", fields.environment),
        ("timing", fields.timing),
        ("continuity", fields.continuity),
        ("avoid", fields.avoid),
    ]
    parts = [f"{label}: {value}" for label, value in ordered if value and value.strip()]
    return ", ".join(parts)
