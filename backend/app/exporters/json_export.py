from __future__ import annotations

from pathlib import Path

from app.models.analysis import VideoAnalysis


def export_json(analysis: VideoAnalysis, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(
        analysis.model_dump_json(indent=2, exclude_none=True),
        encoding="utf-8",
    )
    temp.replace(path)
    return path
