import numpy as np
import pytest

from app.core.image_metrics import analyze_image, rgb_to_hex


def test_uniform_gray_frame_has_low_contrast_and_saturation():
    frame = np.full((64, 64, 3), 128, dtype=np.uint8)
    metrics = analyze_image(frame, palette_size=3)
    assert metrics.brightness == pytest.approx(128, abs=1)
    assert metrics.contrast < 1
    assert metrics.saturation < 1
    assert metrics.palette[0].lower() in {"#808080", "#7f7f7f"}


def test_rgb_to_hex_formats_channels():
    assert rgb_to_hex((12, 34, 255)) == "#0c22ff"
