from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import pytest


def _open_writer(path: Path, fps: float, size: tuple[int, int]) -> cv2.VideoWriter:
    for codec in ("MJPG", "XVID", "mp4v"):
        writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*codec), fps, size)
        if writer.isOpened():
            return writer
        writer.release()
    pytest.skip("No OpenCV test video encoder is available")


def write_test_video(path: Path, frames: list[np.ndarray], fps: float = 12.0) -> Path:
    if not frames:
        raise ValueError("frames cannot be empty")
    height, width = frames[0].shape[:2]
    writer = _open_writer(path, fps, (width, height))
    try:
        for frame in frames:
            writer.write(frame)
    finally:
        writer.release()
    if not path.exists() or path.stat().st_size == 0:
        pytest.skip("OpenCV video writer produced no test file")
    return path


@pytest.fixture
def two_scene_video(tmp_path: Path) -> Path:
    size = (120, 160, 3)
    first = np.zeros(size, dtype=np.uint8)
    first[:] = (20, 20, 220)
    second = np.zeros(size, dtype=np.uint8)
    second[:] = (220, 180, 20)
    frames = [first.copy() for _ in range(18)] + [second.copy() for _ in range(18)]
    return write_test_video(tmp_path / "two_scene.avi", frames)


@pytest.fixture
def static_grid_video(tmp_path: Path) -> Path:
    frame = np.zeros((120, 160, 3), dtype=np.uint8)
    for y in range(15, 120, 20):
        for x in range(15, 160, 20):
            cv2.circle(frame, (x, y), 2, (255, 255, 255), -1)
    return write_test_video(tmp_path / "static_grid.avi", [frame.copy() for _ in range(24)])
