import cv2
import numpy as np

from app.core.motion import TransformSignals, analyze_motion, interpret_transform


def test_positive_image_dx_means_camera_pan_left():
    label, confidence = interpret_transform(
        TransformSignals(dx=0.03, dy=0.001, scale=1.0, rotation_deg=0.2, inlier_ratio=0.9)
    )
    assert label == "pan-left"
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
    assert result.label == "pan-left"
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


def test_camera_pan_right_is_detected_from_leftward_image_motion():
    base = _grid_frame(240)
    frames = []
    for dx in (0, -8, -16, -24):
        matrix = np.float32([[1, 0, dx], [0, 1, 0]])
        frames.append(cv2.warpAffine(base, matrix, (base.shape[1], base.shape[0])))

    result = analyze_motion(frames)

    assert result.label == "pan-right"
    assert result.confidence > 0.5


def test_relative_pan_classification_is_resolution_independent():
    labels = []
    confidences = []
    for size in (160, 640):
        rng = np.random.default_rng(123)
        gray = rng.integers(0, 256, (size, size), dtype=np.uint8)
        gray = cv2.GaussianBlur(gray, (5, 5), 0)
        base = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)
        step = max(1, round(size * 0.025))
        frames = []
        for dx in (0, step, step * 2, step * 3):
            matrix = np.float32([[1, 0, dx], [0, 1, 0]])
            frames.append(
                cv2.warpAffine(base, matrix, (size, size), borderMode=cv2.BORDER_REFLECT)
            )
        result = analyze_motion(frames)
        labels.append(result.label)
        confidences.append(result.confidence)

    assert labels == ["pan-left", "pan-left"]
    assert abs(confidences[0] - confidences[1]) < 0.05


def _textured_frame(size: int = 320) -> np.ndarray:
    rng = np.random.default_rng(7)
    gray = rng.integers(0, 256, (size, size), dtype=np.uint8)
    gray = cv2.GaussianBlur(gray, (5, 5), 0)
    return cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)


def test_camera_roll_right_is_detected_from_counterclockwise_image_rotation():
    size = 320
    base = _textured_frame(size)
    frames = []
    for angle in (0, 3, 6, 9):
        matrix = cv2.getRotationMatrix2D((size / 2, size / 2), angle, 1.0)
        frames.append(cv2.warpAffine(base, matrix, (size, size), borderMode=cv2.BORDER_REFLECT))

    result = analyze_motion(frames)

    assert result.label == "roll-right"
    assert result.confidence > 0.5
