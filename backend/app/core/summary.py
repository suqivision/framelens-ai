from __future__ import annotations

from collections import Counter
from statistics import mean, median

from app.core.motion import MOTION_CONFIDENCE_THRESHOLD
from app.models.analysis import ShotAnalysis, VideoSummary


def summarize_video(shots: list[ShotAnalysis]) -> VideoSummary:
    durations = [float(shot.timing.duration_seconds) for shot in shots]
    motion_distribution = Counter(
        shot.motion.label
        for shot in shots
        if shot.motion is not None
        and shot.motion.label != "mixed/uncertain"
        and shot.motion.confidence >= MOTION_CONFIDENCE_THRESHOLD
    )
    motion_intensities = [
        float(shot.motion.global_intensity + shot.motion.residual_intensity)
        for shot in shots
        if shot.motion is not None
    ]
    palette_counts: Counter[str] = Counter()
    first_seen: dict[str, int] = {}
    seen_index = 0
    for shot in shots:
        for color in shot.image_metrics.palette:
            palette_counts[color] += 1
            if color not in first_seen:
                first_seen[color] = seen_index
                seen_index += 1
    dominant_palette = [
        color
        for color, _ in sorted(
            palette_counts.items(),
            key=lambda item: (-item[1], first_seen[item[0]]),
        )
    ]

    if not durations:
        return VideoSummary(
            shot_count=0,
            average_shot_duration=0,
            median_shot_duration=0,
            shortest_shot_duration=0,
            longest_shot_duration=0,
            average_motion_intensity=0,
            camera_motion_distribution={},
            dominant_palette=dominant_palette,
            rhythm=[],
        )

    return VideoSummary(
        shot_count=len(shots),
        average_shot_duration=round(float(mean(durations)), 3),
        median_shot_duration=round(float(median(durations)), 3),
        shortest_shot_duration=round(min(durations), 3),
        longest_shot_duration=round(max(durations), 3),
        average_motion_intensity=(
            round(float(mean(motion_intensities)), 3) if motion_intensities else 0.0
        ),
        camera_motion_distribution=dict(motion_distribution),
        dominant_palette=dominant_palette[:8],
        rhythm=[round(value, 3) for value in durations],
    )
