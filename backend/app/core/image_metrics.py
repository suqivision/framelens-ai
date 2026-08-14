from __future__ import annotations

import cv2
import numpy as np

from app.models.analysis import ImageMetrics


def rgb_to_hex(rgb: tuple[int, int, int]) -> str:
    r, g, b = (max(0, min(255, int(value))) for value in rgb)
    return f"#{r:02x}{g:02x}{b:02x}"


def _resize_for_palette(frame: np.ndarray, max_side: int = 160) -> np.ndarray:
    height, width = frame.shape[:2]
    longest = max(height, width)
    if longest <= max_side:
        return frame
    scale = max_side / longest
    resized = cv2.resize(
        frame,
        (max(1, int(round(width * scale))), max(1, int(round(height * scale)))),
        interpolation=cv2.INTER_AREA,
    )
    return resized


def _dominant_palette(frame: np.ndarray, palette_size: int) -> list[str]:
    if palette_size <= 0:
        return []
    small = _resize_for_palette(frame)
    rgb = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)
    pixels = rgb.reshape(-1, 3)
    if pixels.size == 0:
        return []

    unique, counts = np.unique(pixels, axis=0, return_counts=True)
    if len(unique) <= palette_size:
        order = np.argsort(-counts)
        return [rgb_to_hex(tuple(int(v) for v in unique[i])) for i in order]

    samples = pixels.astype(np.float32)
    cv2.setRNGSeed(0)
    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.2)
    _, labels, centers = cv2.kmeans(
        samples,
        palette_size,
        None,
        criteria,
        5,
        cv2.KMEANS_PP_CENTERS,
    )
    cluster_counts = np.bincount(labels.ravel(), minlength=palette_size)
    order = np.argsort(-cluster_counts)
    return [
        rgb_to_hex(tuple(int(round(v)) for v in centers[index]))
        for index in order
        if cluster_counts[index] > 0
    ]


def analyze_image(frame: np.ndarray, palette_size: int = 5) -> ImageMetrics:
    if frame is None or frame.size == 0:
        raise ValueError("frame must contain image data")
    if frame.ndim == 2:
        gray = frame
        bgr = cv2.cvtColor(frame, cv2.COLOR_GRAY2BGR)
    elif frame.ndim == 3 and frame.shape[2] == 3:
        bgr = frame
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    else:
        raise ValueError("frame must be grayscale or BGR")

    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    return ImageMetrics(
        brightness=round(float(gray.mean()), 3),
        contrast=round(float(gray.std()), 3),
        saturation=round(float(hsv[:, :, 1].mean()), 3),
        sharpness=round(float(cv2.Laplacian(gray, cv2.CV_64F).var()), 3),
        palette=_dominant_palette(bgr, palette_size),
    )
