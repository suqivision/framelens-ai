from __future__ import annotations

from dataclasses import dataclass
from math import atan2, degrees, hypot, log, sqrt

import cv2
import numpy as np

from app.models.analysis import MotionAnalysis, MotionLabel


MOTION_CONFIDENCE_THRESHOLD = 0.5


@dataclass(frozen=True, slots=True)
class TransformSignals:
    dx: float
    dy: float
    scale: float
    rotation_deg: float
    inlier_ratio: float


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, float(value)))


def _confidence(inlier_ratio: float, signal_strength: float) -> float:
    return _clamp01(0.55 * _clamp01(inlier_ratio) + 0.45 * _clamp01(signal_strength))


def interpret_transform(signals: TransformSignals) -> tuple[MotionLabel, float]:
    dx = float(signals.dx)
    dy = float(signals.dy)
    scale = max(1e-6, float(signals.scale))
    rotation = float(signals.rotation_deg)
    inliers = _clamp01(signals.inlier_ratio)

    if inliers < 0.35:
        return "mixed/uncertain", _clamp01(inliers * 0.8)

    # dx/dy are fractions of frame width/height, not raw pixels. This keeps
    # classification stable across 160p, 1080p, and 4K sources.
    translation = hypot(dx, dy)
    rotation_strength = abs(rotation) / 2.5
    translation_strength = translation / 0.025
    if abs(rotation) >= 2.5 and rotation_strength >= translation_strength * 1.1:
        # The estimated transform follows the image. Camera roll is opposite the
        # observed image rotation, just like pan/tilt direction.
        label: MotionLabel = "roll-left" if rotation > 0 else "roll-right"
        return label, _confidence(inliers, min(1.0, rotation_strength))

    if scale >= 1.04:
        return "push-in", _confidence(inliers, min(1.0, (scale - 1.0) / 0.08))
    if scale <= 0.96:
        return "pull-out", _confidence(inliers, min(1.0, (1.0 - scale) / 0.08))

    if abs(dx) >= 0.012 and abs(dx) >= abs(dy) * 1.4:
        # The affine transform follows image features. Camera movement is the
        # opposite direction: a right pan moves scene features left.
        label = "pan-left" if dx > 0 else "pan-right"
        return label, _confidence(inliers, min(1.0, abs(dx) / 0.03))

    if abs(dy) >= 0.012 and abs(dy) >= abs(dx) * 1.4:
        label = "tilt-up" if dy > 0 else "tilt-down"
        return label, _confidence(inliers, min(1.0, abs(dy) / 0.03))

    if translation < 0.004 and abs(scale - 1.0) < 0.015 and abs(rotation) < 1.0:
        stillness = 1.0 - min(1.0, translation / 0.004 + abs(scale - 1.0) / 0.015 + abs(rotation) / 1.0)
        return "static", _confidence(inliers, max(0.6, stillness))

    dominant = max(
        min(1.0, translation / 0.025),
        min(1.0, abs(scale - 1.0) / 0.05),
        min(1.0, abs(rotation) / 3.5),
    )
    return "mixed/uncertain", _clamp01(_confidence(inliers, dominant) * 0.6)


def _gray(frame: np.ndarray) -> np.ndarray:
    if frame.ndim == 2:
        return frame
    return cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)


def _pair_transform(previous: np.ndarray, current: np.ndarray) -> tuple[TransformSignals | None, float]:
    prev_gray = _gray(previous)
    curr_gray = _gray(current)
    if prev_gray.shape != curr_gray.shape:
        return None, 0.0

    points = cv2.goodFeaturesToTrack(
        prev_gray,
        maxCorners=500,
        qualityLevel=0.01,
        minDistance=7,
        blockSize=7,
    )
    if points is None or len(points) < 8:
        residual = float(np.mean(cv2.absdiff(prev_gray, curr_gray))) / 255.0 * 100.0
        return None, residual

    next_points, status, _ = cv2.calcOpticalFlowPyrLK(
        prev_gray,
        curr_gray,
        points,
        None,
        winSize=(21, 21),
        maxLevel=3,
        criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 30, 0.01),
    )
    if next_points is None or status is None:
        return None, 0.0

    valid = status.ravel() == 1
    src = points.reshape(-1, 2)[valid]
    dst = next_points.reshape(-1, 2)[valid]
    if len(src) < 8:
        return None, 0.0

    matrix, inliers = cv2.estimateAffinePartial2D(
        src,
        dst,
        method=cv2.RANSAC,
        ransacReprojThreshold=3.0,
        maxIters=2000,
        confidence=0.99,
        refineIters=10,
    )
    if matrix is None:
        return None, 0.0

    a = float(matrix[0, 0])
    b = float(matrix[1, 0])
    height, width = curr_gray.shape[:2]
    center = np.array([width / 2.0, height / 2.0], dtype=np.float64)
    linear = matrix[:, :2].astype(np.float64)
    translation = matrix[:, 2].astype(np.float64)
    transformed_center = linear @ center + translation
    center_delta = transformed_center - center
    dx = float(center_delta[0]) / max(1.0, float(width))
    dy = float(center_delta[1]) / max(1.0, float(height))
    scale = sqrt(max(1e-12, a * a + b * b))
    rotation = degrees(atan2(b, a))
    inlier_ratio = float(inliers.mean()) if inliers is not None and inliers.size else 0.0

    warped = cv2.warpAffine(prev_gray, matrix, (width, height), flags=cv2.INTER_LINEAR)
    border_y = max(2, int(height * 0.05))
    border_x = max(2, int(width * 0.05))
    if height > border_y * 2 and width > border_x * 2:
        warped_region = warped[border_y:-border_y, border_x:-border_x]
        current_region = curr_gray[border_y:-border_y, border_x:-border_x]
    else:
        warped_region = warped
        current_region = curr_gray
    residual = float(np.mean(cv2.absdiff(warped_region, current_region))) / 255.0 * 100.0

    return TransformSignals(dx, dy, scale, rotation, inlier_ratio), residual


def analyze_motion(frames: list[np.ndarray]) -> MotionAnalysis:
    if len(frames) < 2:
        return MotionAnalysis(label="mixed/uncertain", confidence=0.0)

    transforms: list[TransformSignals] = []
    residuals: list[float] = []
    for previous, current in zip(frames, frames[1:]):
        transform, residual = _pair_transform(previous, current)
        residuals.append(max(0.0, residual))
        if transform is not None:
            transforms.append(transform)

    residual_intensity = float(np.median(residuals)) if residuals else 0.0
    if not transforms:
        return MotionAnalysis(
            label="mixed/uncertain",
            confidence=0.0,
            global_intensity=0.0,
            residual_intensity=round(residual_intensity, 3),
        )

    aggregate = TransformSignals(
        dx=float(np.median([t.dx for t in transforms])),
        dy=float(np.median([t.dy for t in transforms])),
        scale=float(np.median([t.scale for t in transforms])),
        rotation_deg=float(np.median([t.rotation_deg for t in transforms])),
        inlier_ratio=float(np.median([t.inlier_ratio for t in transforms])),
    )
    label, confidence = interpret_transform(aggregate)
    translation_component = hypot(aggregate.dx, aggregate.dy) / 0.04
    scale_component = abs(log(max(1e-6, aggregate.scale))) / log(1.08)
    rotation_component = abs(aggregate.rotation_deg) / 5.0
    global_intensity = min(100.0, (translation_component + scale_component + rotation_component) * 33.333)

    return MotionAnalysis(
        label=label,
        confidence=round(_clamp01(confidence), 3),
        global_intensity=round(max(0.0, global_intensity), 3),
        residual_intensity=round(max(0.0, residual_intensity), 3),
    )
