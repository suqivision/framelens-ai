from __future__ import annotations

import os
from pathlib import Path
from typing import Callable
from uuid import uuid4

import cv2
import numpy as np

from app.core.ffmpeg import extract_frame, probe_video, safe_filename
from app.core.image_metrics import analyze_image
from app.core.keyframes import candidate_timestamps, hero_sample_timestamps, select_hero_timestamp
from app.core.motion import analyze_motion
from app.core.scenes import ShotBoundary, detect_scenes
from app.core.summary import summarize_video
from app.exporters.prompts import build_prompt_fields
from app.models.analysis import ImageMetrics, KeyframeSet, ShotAnalysis, ShotTiming, VideoAnalysis


_MOTION_MAX_DIMENSION = 960


class AnalysisPipeline:
    def __init__(self, work_root: Path):
        self.work_root = Path(work_root)

    def _create_workspace(self, video_path: Path, workspace: Path | None = None) -> Path:
        if workspace is not None:
            explicit = Path(workspace)
            explicit.parent.mkdir(parents=True, exist_ok=True)
            explicit.mkdir(parents=False, exist_ok=False, mode=0o700)
            if os.name != "nt":
                explicit.chmod(0o700)
            return explicit

        self.work_root.mkdir(parents=True, exist_ok=True)
        safe_stem = Path(safe_filename(video_path.name)).stem or "video"
        generated = self.work_root / f"{safe_stem}-{uuid4().hex[:8]}"
        generated.mkdir(parents=False, exist_ok=False, mode=0o700)
        if os.name != "nt":
            generated.chmod(0o700)
        return generated

    @staticmethod
    def _read_frames_at(video_path: Path, timestamps: list[float]) -> list[tuple[float, np.ndarray]]:
        if not timestamps:
            return []
        cap = cv2.VideoCapture(str(video_path))
        if not cap.isOpened():
            return []
        output: list[tuple[float, np.ndarray]] = []
        try:
            for timestamp in timestamps:
                cap.set(cv2.CAP_PROP_POS_MSEC, max(0.0, timestamp) * 1000.0)
                ok, frame = cap.read()
                if ok and frame is not None and frame.size:
                    output.append((float(timestamp), frame))
        finally:
            cap.release()
        return output


    @staticmethod
    def _resize_motion_frame(frame: np.ndarray) -> np.ndarray:
        height, width = frame.shape[:2]
        largest = max(height, width)
        if largest <= _MOTION_MAX_DIMENSION:
            return frame
        scale = _MOTION_MAX_DIMENSION / float(largest)
        target = (max(1, round(width * scale)), max(1, round(height * scale)))
        return cv2.resize(frame, target, interpolation=cv2.INTER_AREA)

    @staticmethod
    def _motion_timestamps(boundary: ShotBoundary, count: int = 12) -> list[float]:
        duration = boundary.duration_seconds
        if duration <= 0:
            return []
        inset = min(0.04, duration * 0.03)
        start = boundary.start_seconds + inset
        end = boundary.end_seconds - inset
        if end <= start:
            return [boundary.start_seconds + duration / 2.0]
        sample_count = max(2, min(count, int(max(2.0, duration * 6.0))))
        return np.linspace(start, end, sample_count).tolist()

    def _extract_keyframes(
        self,
        video_path: Path,
        workspace: Path,
        boundary: ShotBoundary,
    ) -> tuple[KeyframeSet, np.ndarray | None, list[str]]:
        warnings: list[str] = []
        shot_dir = workspace / "shots" / f"{boundary.index:03d}"
        shot_dir.mkdir(parents=True, exist_ok=True)
        candidates = candidate_timestamps(boundary)
        relative: dict[str, str] = {}

        for name in ("start", "middle", "end"):
            output = shot_dir / f"{name}.jpg"
            extract_frame(video_path, candidates[name], output)
            relative[name] = output.relative_to(workspace).as_posix()

        hero_samples = self._read_frames_at(video_path, hero_sample_timestamps(boundary))
        hero_timestamp = select_hero_timestamp(boundary, hero_samples)
        hero_path = shot_dir / "hero.jpg"
        extract_frame(video_path, hero_timestamp, hero_path)
        relative["hero"] = hero_path.relative_to(workspace).as_posix()
        hero_frame = cv2.imread(str(hero_path), cv2.IMREAD_COLOR)
        if hero_frame is None:
            warnings.append("Hero frame could not be decoded for image metrics")

        return KeyframeSet(**relative), hero_frame, warnings

    def analyze(
        self,
        video_path: Path,
        workspace: Path | None = None,
        on_progress: Callable[[str, float], None] | None = None,
    ) -> VideoAnalysis:
        video_path = Path(video_path)
        if not video_path.exists():
            raise FileNotFoundError(video_path)

        def report(stage: str, progress: float) -> None:
            if on_progress is not None:
                on_progress(stage, min(1.0, max(0.0, float(progress))))

        workspace = self._create_workspace(video_path, workspace)
        report("probing", 0.03)
        metadata = probe_video(video_path)
        report("detecting-scenes", 0.10)
        boundaries = detect_scenes(video_path)
        if not boundaries:
            raise RuntimeError("No decodable video frames found")

        shots: list[ShotAnalysis] = []
        analysis_warnings: list[str] = []

        total_shots = max(1, len(boundaries))
        for position, boundary in enumerate(boundaries):
            report("analyzing-shots", 0.16 + 0.70 * (position / total_shots))
            timing = ShotTiming(
                start_seconds=boundary.start_seconds,
                end_seconds=boundary.end_seconds,
                start_frame=boundary.start_frame,
                end_frame=boundary.end_frame,
            )
            shot = ShotAnalysis(index=boundary.index, timing=timing)

            try:
                keyframes, hero_frame, keyframe_warnings = self._extract_keyframes(
                    video_path, workspace, boundary
                )
                shot.keyframes = keyframes
                shot.warnings.extend(keyframe_warnings)
            except Exception as exc:
                raise RuntimeError(
                    f"Frame extraction failure for shot {boundary.index + 1}: {exc}"
                ) from exc

            if hero_frame is not None:
                try:
                    shot.image_metrics = analyze_image(hero_frame)
                except Exception as exc:
                    shot.image_metrics = ImageMetrics()
                    shot.warnings.append(f"Image metrics failure: {exc}")

            try:
                motion_samples = self._read_frames_at(
                    video_path, self._motion_timestamps(boundary)
                )
                shot.motion = analyze_motion(
                    [self._resize_motion_frame(frame) for _, frame in motion_samples]
                )
            except Exception as exc:
                shot.motion = None
                shot.warnings.append(f"Motion analysis failure: {exc}")

            shot.prompt_fields = build_prompt_fields(shot)
            shots.append(shot)
            report("analyzing-shots", 0.16 + 0.70 * ((position + 1) / total_shots))

        report("summarizing", 0.92)
        summary = summarize_video(shots)
        report("finalizing", 0.98)
        return VideoAnalysis(
            source_name=video_path.name,
            metadata=metadata,
            shots=shots,
            summary=summary,
            warnings=analysis_warnings,
        )
