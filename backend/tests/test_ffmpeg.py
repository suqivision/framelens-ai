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


def test_parse_ffprobe_json_falls_back_from_zero_avg_frame_rate():
    payload = {
        "format": {"duration": "2.0"},
        "streams": [
            {
                "codec_type": "video",
                "width": 1280,
                "height": 720,
                "avg_frame_rate": "0/0",
                "r_frame_rate": "25/1",
                "codec_name": "h264",
            }
        ],
    }

    metadata = parse_ffprobe_json(payload)

    assert metadata.fps == 25.0


def test_parse_ffprobe_json_derives_duration_from_frame_count_when_duration_is_na():
    payload = {
        "format": {"duration": "N/A"},
        "streams": [
            {
                "codec_type": "video",
                "width": 640,
                "height": 360,
                "avg_frame_rate": "30/1",
                "r_frame_rate": "30/1",
                "nb_frames": "90",
                "duration": "N/A",
                "codec_name": "h264",
            }
        ],
    }

    metadata = parse_ffprobe_json(payload)

    assert metadata.duration_seconds == pytest.approx(3.0)


def test_safe_filename_preserves_unicode_letters_and_blocks_windows_reserved_names():
    assert safe_filename("我的视频.mp4") == "我的视频.mp4"
    assert safe_filename("CON.mp4") == "_CON.mp4"
    assert safe_filename("..") == "video"


def test_safe_filename_limits_utf8_length_without_losing_extension():
    result = safe_filename("测" * 200 + ".mp4")

    assert result.endswith(".mp4")
    assert len(result.encode("utf-8")) <= 180


def test_safe_filename_caps_pathological_long_extension():
    result = safe_filename("clip." + "测" * 100)

    assert len(result.encode("utf-8")) <= 180
    assert "/" not in result and "\\" not in result


def test_parse_ffprobe_json_derives_duration_from_duration_ts_and_time_base():
    payload = {
        "format": {"duration": "N/A"},
        "streams": [
            {
                "codec_type": "video",
                "width": 1920,
                "height": 1080,
                "avg_frame_rate": "24000/1001",
                "r_frame_rate": "24000/1001",
                "duration": "N/A",
                "duration_ts": "90000",
                "time_base": "1/90000",
                "codec_name": "h264",
            }
        ],
    }

    metadata = parse_ffprobe_json(payload)

    assert metadata.duration_seconds == pytest.approx(1.0)


def test_parse_ffprobe_json_ignores_non_finite_fps_and_duration_values():
    payload = {
        "format": {"duration": "inf"},
        "streams": [
            {
                "codec_type": "video",
                "width": 640,
                "height": 360,
                "avg_frame_rate": "inf",
                "r_frame_rate": "24/1",
                "duration": "nan",
                "nb_frames": "48",
                "codec_name": "h264",
            }
        ],
    }

    metadata = parse_ffprobe_json(payload)

    assert metadata.fps == 24.0
    assert metadata.duration_seconds == pytest.approx(2.0)
