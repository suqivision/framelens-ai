from __future__ import annotations

import cv2
import numpy as np

from app.core.scenes import ShotBoundary


def candidate_timestamps(boundary: ShotBoundary) -> dict[str, float]:
    duration = boundary.duration_seconds
    if duration <= 0:
        midpoint = boundary.start_seconds
        return {"start": midpoint, "middle": midpoint, "end": midpoint}

    inset = min(0.08, duration * 0.05)
    midpoint = boundary.start_seconds + duration / 2.0
    start = min(boundary.end_seconds, boundary.start_seconds + inset)
    end = max(boundary.start_seconds, boundary.end_seconds - inset)

    # Scene end timestamps are exclusive. For short clips, an inset measured only in
    # seconds can still land after the final decodable frame, where FFmpeg exits 0
    # without producing an image. Cap the end sample to the start time of the last
    # frame represented by this boundary.
    frame_count = boundary.end_frame - boundary.start_frame
    if frame_count > 0:
        frame_interval = duration / frame_count
        last_frame_start = boundary.end_seconds - frame_interval
        end = min(end, max(boundary.start_seconds, last_frame_start))

    return {"start": start, "middle": midpoint, "end": end}


def hero_sample_timestamps(boundary: ShotBoundary, count: int = 5) -> list[float]:
    duration = boundary.duration_seconds
    if duration <= 0 or count <= 1:
        return [boundary.start_seconds]
    midpoint = boundary.start_seconds + duration / 2.0
    half_window = min(duration * 0.25, 0.5)
    lo = max(boundary.start_seconds + min(0.02, duration * 0.02), midpoint - half_window)
    hi = min(boundary.end_seconds - min(0.02, duration * 0.02), midpoint + half_window)
    if hi <= lo:
        return [midpoint]
    return np.linspace(lo, hi, count).tolist()


def _to_gray(frame: np.ndarray) -> np.ndarray:
    if frame.ndim == 2:
        return frame
    return cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)


def _sharpness(frame: np.ndarray) -> float:
    gray = _to_gray(frame)
    return float(cv2.Laplacian(gray, cv2.CV_64F).var())


def select_hero_timestamp(
    boundary: ShotBoundary,
    sampled_frames: list[tuple[float, np.ndarray]],
) -> float:
    if not sampled_frames:
        return boundary.start_seconds + boundary.duration_seconds / 2.0

    grays = [_to_gray(frame).astype(np.float32) for _, frame in sampled_frames]
    best_timestamp = sampled_frames[0][0]
    best_score = float("-inf")

    for index, (timestamp, frame) in enumerate(sampled_frames):
        instability_samples: list[float] = []
        current = grays[index]
        if index > 0 and grays[index - 1].shape == current.shape:
            instability_samples.append(float(np.mean(np.abs(current - grays[index - 1]))))
        if index + 1 < len(grays) and grays[index + 1].shape == current.shape:
            instability_samples.append(float(np.mean(np.abs(current - grays[index + 1]))))
        instability = float(np.mean(instability_samples)) if instability_samples else 0.0
        score = _sharpness(frame) / (1.0 + instability)
        if score > best_score:
            best_score = score
            best_timestamp = timestamp

    return float(best_timestamp)
