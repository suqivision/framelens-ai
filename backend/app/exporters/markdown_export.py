from __future__ import annotations

from pathlib import Path

from app.exporters.prompts import render_universal_prompt
from app.models.analysis import VideoAnalysis


def render_markdown(analysis: VideoAnalysis) -> str:
    lines: list[str] = [
        f"# FrameLens Analysis: {analysis.source_name}",
        "",
        "## Source",
        "",
        f"- Duration: {analysis.metadata.duration_seconds:.3f}s",
        f"- Resolution: {analysis.metadata.width}×{analysis.metadata.height}",
        f"- Frame rate: {analysis.metadata.fps:.3f} fps",
        f"- Video codec: {analysis.metadata.video_codec or 'unknown'}",
        f"- Audio: {'yes' if analysis.metadata.has_audio else 'no'}",
        "",
        "## Video DNA",
        "",
        f"- Shots: {analysis.summary.shot_count}",
        f"- Average shot duration: {analysis.summary.average_shot_duration:.3f}s",
        f"- Median shot duration: {analysis.summary.median_shot_duration:.3f}s",
        f"- Motion distribution: {analysis.summary.camera_motion_distribution}",
        f"- Dominant palette: {', '.join(analysis.summary.dominant_palette) or 'unavailable'}",
        "",
    ]

    for shot in sorted(analysis.shots, key=lambda item: item.index):
        lines.extend(
            [
                f"## Shot {shot.index + 1}",
                "",
                f"- Time: {shot.timing.start_seconds:.3f}s → {shot.timing.end_seconds:.3f}s",
                f"- Duration: {shot.timing.duration_seconds:.3f}s",
            ]
        )
        keyframes = shot.keyframes.model_dump(exclude_none=True)
        if keyframes:
            lines.append("- Keyframes:")
            for name, value in keyframes.items():
                lines.append(f"  - {name}: `{value}`")

        metrics = shot.image_metrics
        metric_parts = []
        if metrics.brightness is not None:
            metric_parts.append(f"brightness {metrics.brightness:.3f}")
        if metrics.contrast is not None:
            metric_parts.append(f"contrast {metrics.contrast:.3f}")
        if metrics.saturation is not None:
            metric_parts.append(f"saturation {metrics.saturation:.3f}")
        if metrics.sharpness is not None:
            metric_parts.append(f"sharpness {metrics.sharpness:.3f}")
        if metric_parts:
            lines.append(f"- Image metrics: {', '.join(metric_parts)}")
        if metrics.palette:
            lines.append(f"- Palette: {', '.join(metrics.palette)}")

        if shot.motion is not None:
            lines.append(
                "- Motion: "
                f"{shot.motion.label} (confidence {shot.motion.confidence:.2f}, "
                f"global {shot.motion.global_intensity:.3f}, "
                f"residual {shot.motion.residual_intensity:.3f})"
            )

        prompt = render_universal_prompt(shot.prompt_fields)
        if prompt:
            lines.extend(["- Universal prompt:", f"  - {prompt}"])
        if shot.warnings:
            lines.append("- Warnings:")
            lines.extend(f"  - {warning}" for warning in shot.warnings)
        lines.append("")

    if analysis.warnings:
        lines.extend(["## Analysis warnings", ""])
        lines.extend(f"- {warning}" for warning in analysis.warnings)
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def export_markdown(analysis: VideoAnalysis, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(render_markdown(analysis), encoding="utf-8")
    temp.replace(path)
    return path
