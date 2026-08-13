import pytest

from app.core.ffmpeg import parse_ffprobe_json, safe_filename


def test_parse_ffprobe_json_reads_video_metadata():
    payload = {
        "format": {"duration": "12.5"},
        "streams": [
            {"codec_type": "video", "width": 1920, "height": 1080, "avg_frame_rate": "30000/1001", "codec_name": "h264"},
            {"codec_type": "audio", "codec_name": "aac"},
        ],
    }
    metadata = parse_ffprobe_json(payload)
    assert metadata.duration_seconds == 12.5
    assert metadata.width == 1920
    assert metadata.height == 1080
    assert metadata.fps == pytest.approx(29.970, rel=1e-3)
    assert metadata.video_codec == "h264"
    assert metadata.has_audio is True


def test_safe_filename_removes_path_components():
    assert safe_filename("../../weird clip?.mp4") == "weird_clip_.mp4"
