from __future__ import annotations

import json
from math import isfinite
import shutil
import subprocess
import unicodedata
from pathlib import Path
from typing import Any

from app.models.analysis import VideoMetadata

_WINDOWS_RESERVED = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}
_MAX_FILENAME_BYTES = 180


def _binary(name: str) -> str:
    binary = shutil.which(name)
    if not binary:
        raise RuntimeError("FFmpeg is not installed or not on PATH")
    return binary


def _parse_fps(value: str | None) -> float:
    if not value or value in {"0/0", "N/A"}:
        return 0.0
    try:
        if "/" in value:
            numerator, denominator = value.split("/", 1)
            denominator_value = float(denominator)
            if denominator_value == 0 or not isfinite(denominator_value):
                return 0.0
            parsed = float(numerator) / denominator_value
        else:
            parsed = float(value)
    except (TypeError, ValueError, ZeroDivisionError):
        return 0.0
    return parsed if isfinite(parsed) and parsed > 0 else 0.0


def _parse_duration(value: Any) -> float:
    if value in (None, "", "N/A"):
        return 0.0
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return 0.0
    return parsed if isfinite(parsed) and parsed > 0 else 0.0


def parse_ffprobe_json(payload: dict[str, Any]) -> VideoMetadata:
    streams = payload.get("streams") or []
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    if video is None:
        raise RuntimeError("No video stream found")

    format_payload = payload.get("format") or {}
    fps = _parse_fps(video.get("avg_frame_rate"))
    if fps <= 0:
        fps = _parse_fps(video.get("r_frame_rate"))
    if fps <= 0:
        raise RuntimeError("Unable to determine video frame rate")

    duration = _parse_duration(format_payload.get("duration"))
    if duration <= 0:
        duration = _parse_duration(video.get("duration"))
    if duration <= 0:
        try:
            duration_ts = float(video.get("duration_ts") or 0)
        except (TypeError, ValueError):
            duration_ts = 0.0
        time_base = _parse_fps(video.get("time_base"))
        if duration_ts > 0 and time_base > 0:
            duration = duration_ts * time_base
    if duration <= 0:
        try:
            frame_count = int(video.get("nb_frames") or 0)
        except (TypeError, ValueError):
            frame_count = 0
        if frame_count > 0:
            duration = frame_count / fps
    if duration <= 0:
        raise RuntimeError("Unable to determine video duration")

    return VideoMetadata(
        duration_seconds=duration,
        width=int(video["width"]),
        height=int(video["height"]),
        fps=fps,
        video_codec=video.get("codec_name"),
        has_audio=any(s.get("codec_type") == "audio" for s in streams),
    )


def _truncate_utf8(value: str, max_bytes: int) -> str:
    if len(value.encode("utf-8")) <= max_bytes:
        return value
    output: list[str] = []
    used = 0
    for char in value:
        encoded = char.encode("utf-8")
        if used + len(encoded) > max_bytes:
            break
        output.append(char)
        used += len(encoded)
    return "".join(output)


def safe_filename(name: str) -> str:
    basename = Path(name.replace("\\", "/")).name
    normalized = unicodedata.normalize("NFC", basename)
    sanitized = "".join(
        char if (char.isalnum() or char in "._-") else "_"
        for char in normalized
    ).strip(" .")
    if not sanitized or sanitized in {".", ".."}:
        return "video"

    suffix = Path(sanitized).suffix
    if len(suffix.encode("utf-8")) > 32:
        suffix = ""
    stem = sanitized[: -len(suffix)] if suffix else sanitized
    if stem.upper() in _WINDOWS_RESERVED:
        stem = f"_{stem}"

    suffix_bytes = len(suffix.encode("utf-8"))
    stem = _truncate_utf8(stem, max(1, _MAX_FILENAME_BYTES - suffix_bytes))
    result = f"{stem}{suffix}".strip(" .")
    return result or "video"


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
    encoder_args: list[str] = []
    if output_path.suffix.lower() in {".jpg", ".jpeg"}:
        encoder_args = ["-pix_fmt", "yuvj420p"]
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
            *encoder_args,
            "-y",
            str(output_path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if completed.returncode != 0 or not output_path.exists() or output_path.stat().st_size == 0:
        detail = completed.stderr.strip() or "frame file was not created"
        raise RuntimeError(f"Unable to extract frame at {timestamp:.3f}s: {detail}")
    return output_path
