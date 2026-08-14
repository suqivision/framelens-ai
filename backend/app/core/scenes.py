from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class ShotBoundary:
    index: int
    start_seconds: float
    end_seconds: float
    start_frame: int
    end_frame: int

    @property
    def duration_seconds(self) -> float:
        return max(0.0, self.end_seconds - self.start_seconds)


def boundary_from_values(
    index: int,
    start_seconds: float,
    end_seconds: float,
    start_frame: int,
    end_frame: int,
) -> ShotBoundary:
    return ShotBoundary(
        index=index,
        start_seconds=float(start_seconds),
        end_seconds=float(end_seconds),
        start_frame=int(start_frame),
        end_frame=int(end_frame),
    )


def _detect_scenes_opencv(path: Path, threshold: float) -> list[ShotBoundary]:
    import cv2
    import numpy as np

    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise RuntimeError("No decodable video frames found")
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
    frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    if fps <= 0 or frame_count <= 0:
        cap.release()
        raise RuntimeError("No decodable video frames found")

    cuts: list[int] = [0]
    previous_gray = None
    frame_index = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        if previous_gray is not None:
            diff = float(np.mean(cv2.absdiff(gray, previous_gray)))
            if diff >= threshold and frame_index - cuts[-1] >= 2:
                cuts.append(frame_index)
        previous_gray = gray
        frame_index += 1
    cap.release()

    if frame_index <= 0:
        raise RuntimeError("No decodable video frames found")
    if cuts[-1] != frame_index:
        cuts.append(frame_index)

    return [
        boundary_from_values(
            index,
            start / fps,
            end / fps,
            start,
            end,
        )
        for index, (start, end) in enumerate(zip(cuts, cuts[1:]))
        if end > start
    ]


def detect_scenes(path: Path, threshold: float = 27.0) -> list[ShotBoundary]:
    try:
        from scenedetect import ContentDetector, SceneManager, open_video
    except ImportError:
        return _detect_scenes_opencv(path, threshold)

    try:
        video = open_video(str(path))
        scene_manager = SceneManager()
        scene_manager.add_detector(ContentDetector(threshold=threshold))
        scene_manager.detect_scenes(video, show_progress=False)
        scenes = scene_manager.get_scene_list(start_in_scene=True)
    except Exception as exc:
        raise RuntimeError(f"Unable to detect scenes: {exc}") from exc

    boundaries: list[ShotBoundary] = []
    for index, (start, end) in enumerate(scenes):
        if end.get_seconds() <= start.get_seconds():
            continue
        boundaries.append(
            boundary_from_values(
                index,
                start.get_seconds(),
                end.get_seconds(),
                start.get_frames(),
                end.get_frames(),
            )
        )

    if boundaries:
        return boundaries

    duration = getattr(video, "duration", None)
    if duration is None or duration.get_seconds() <= 0 or duration.get_frames() <= 0:
        raise RuntimeError("No decodable video frames found")

    return [boundary_from_values(0, 0.0, duration.get_seconds(), 0, duration.get_frames())]

