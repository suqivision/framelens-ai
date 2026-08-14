from __future__ import annotations

from app.exporters.prompts import render_universal_prompt
from app.models.analysis import VideoAnalysis


def _timecode(seconds: float) -> str:
    total_ms = max(0, int(round(float(seconds) * 1000)))
    minutes, remainder = divmod(total_ms, 60_000)
    secs, millis = divmod(remainder, 1_000)
    return f"{minutes:02d}:{secs:02d}.{millis:03d}"


def render_blueprint(analysis: VideoAnalysis) -> str:
    lines = [
        f"# FrameLens Shot Blueprint: {analysis.source_name}",
        "",
        (
            f"{analysis.summary.shot_count} shots · "
            f"{analysis.metadata.duration_seconds:.2f}s total · "
            f"{analysis.summary.average_shot_duration:.2f}s average cut"
        ),
        "",
    ]

    for shot in sorted(analysis.shots, key=lambda item: item.timing.start_seconds):
        timing = shot.timing
        lines.append(
            f"SHOT {shot.index + 1:02d} · "
            f"{_timecode(timing.start_seconds)} → {_timecode(timing.end_seconds)} · "
            f"{timing.duration_seconds:.1f}s"
        )
        if shot.motion is not None:
            lines.append(
                f"motion: {shot.motion.label} · confidence {round(shot.motion.confidence * 100):d}%"
            )
        if shot.image_metrics.palette:
            lines.append(f"palette: {', '.join(shot.image_metrics.palette[:5])}")
        prompt = render_universal_prompt(shot.prompt_fields)
        if prompt:
            lines.append(f"prompt: {prompt}")
        if shot.warnings:
            lines.append(f"notes: {' | '.join(shot.warnings)}")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"
