from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

from app.models.analysis import VideoMetadata

_ALLOWED_FILENAME = re.compile(r"[^A-Za-z0-9._-]")


def _binary(name: str) -> str:
    binary = shutil.which(name)
    if not binary:
        raise RuntimeError("FFmpeg is not installed or not on PATH")
    return binary


def _parse_fps(value: str | None) -> float:
    if not value or value in {"0/0", "N/A"}:
        return 0.0
    if "/" in value:
        numerator, denominator = value.split("/", 1)
        denominator_value = float(denominator)
        if denominator_value == 0:
            return 0.0
        return float(numerator) / denominator_value
    return float(value)


def parse_ffprobe_json(payload: dict[str, Any]) -> VideoMetadata:
    streams = payload.get("streams") or []
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    if video is None:
        raise RuntimeError("No video stream found")

    format_payload = payload.get("format") or {}
    duration_raw = format_payload.get("duration") or video.get("duration") or 0
    fps = _parse_fps(video.get("avg_frame_rate") or video.get("r_frame_rate"))
    if fps <= 0:
        raise RuntimeError("Unable to determine video frame rate")

    return VideoMetadata(
        duration_seconds=float(duration_raw),
        width=int(video["width"]),
        height=int(video["height"]),
        fps=fps,
        video_codec=video.get("codec_name"),
        has_audio=any(s.get("codec_type") == "audio" for s in streams),
    )


def safe_filename(name: str) -> str:
    basename = Path(name.replace("\\", "/")).name
    sanitized = _ALLOWED_FILENAME.sub("_", basename)
    return sanitized or "video"


def probe_video(path: Path) -> VideoMetadata:
    ffprobe = _binary("ffprobe")
    completed = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-show_streams",
            "-show_format",
            "-of",
            "json",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if completed.returncode != 0:
        detail = completed.stderr.strip() or "unknown ffprobe error"
        raise RuntimeError(f"Unable to inspect video: {detail}")
    try:
        payload = json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError("ffprobe returned invalid JSON") from exc
    return parse_ffprobe_json(payload)


def extract_frame(video_path: Path, timestamp: float, output_path: Path) -> Path:
    ffmpeg = _binary("ffmpeg")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    completed = subprocess.run(
        [
            ffmpeg,
            "-v",
            "error",
            "-ss",
            f"{max(0.0, timestamp):.6f}",
            "-i",
            str(video_path),
            "-frames:v",
            "1",
            "-y",
            str(output_path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if completed.returncode != 0 or not output_path.exists():
        detail = completed.stderr.strip() or "frame file was not created"
        raise RuntimeError(f"Unable to extract frame at {timestamp:.3f}s: {detail}")
    return output_path
