import cv2
import numpy as np

from app.core.motion import TransformSignals, analyze_motion, interpret_transform


def test_large_positive_dx_is_pan_right():
    label, confidence = interpret_transform(
        TransformSignals(dx=18, dy=1, scale=1.0, rotation_deg=0.2, inlier_ratio=0.9)
    )
    assert label == "pan-right"
    assert confidence > 0.6


def test_scale_growth_is_push_in():
    label, confidence = interpret_transform(
        TransformSignals(dx=1, dy=1, scale=1.08, rotation_deg=0.1, inlier_ratio=0.9)
    )
    assert label == "push-in"
    assert confidence > 0.6


def test_weak_low_inlier_signal_is_uncertain():
    label, confidence = interpret_transform(
        TransformSignals(dx=2, dy=1, scale=1.01, rotation_deg=0.5, inlier_ratio=0.2)
    )
    assert label == "mixed/uncertain"
    assert confidence < 0.5


def _grid_frame(size: int = 160) -> np.ndarray:
    frame = np.zeros((size, size, 3), dtype=np.uint8)
    for y in range(20, size, 30):
        for x in range(20, size, 30):
            cv2.circle(frame, (x, y), 3, (255, 255, 255), -1)
            cv2.line(frame, (x - 5, y), (x + 5, y), (180, 180, 180), 1)
            cv2.line(frame, (x, y - 5), (x, y + 5), (180, 180, 180), 1)
    return frame


def test_analyze_motion_detects_horizontal_translation():
    base = _grid_frame()
    frames = []
    for dx in (0, 10, 20, 30):
        matrix = np.float32([[1, 0, dx], [0, 1, 0]])
        frames.append(cv2.warpAffine(base, matrix, (base.shape[1], base.shape[0])))
    result = analyze_motion(frames)
    assert result.label == "pan-right"
    assert result.confidence > 0.5


def test_analyze_motion_identical_frames_is_static():
    frame = _grid_frame()
    result = analyze_motion([frame.copy() for _ in range(4)])
    assert result.label == "static"
    assert result.confidence > 0.5


def test_analyze_motion_blank_frames_are_uncertain():
    frame = np.full((96, 96, 3), 128, dtype=np.uint8)
    result = analyze_motion([frame.copy() for _ in range(3)])
    assert result.label == "mixed/uncertain"
    assert result.confidence == 0.0
