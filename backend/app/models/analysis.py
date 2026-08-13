from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, computed_field

MotionLabel = Literal[
    "static",
    "pan-left",
    "pan-right",
    "tilt-up",
    "tilt-down",
    "push-in",
    "pull-out",
    "roll-left",
    "roll-right",
    "mixed/uncertain",
]


class VideoMetadata(BaseModel):
    duration_seconds: float = Field(ge=0)
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    fps: float = Field(gt=0)
    video_codec: str | None = None
    has_audio: bool = False


class ShotTiming(BaseModel):
    start_seconds: float = Field(ge=0)
    end_seconds: float = Field(ge=0)
    start_frame: int = Field(ge=0)
    end_frame: int = Field(ge=0)

    @computed_field
    @property
    def duration_seconds(self) -> float:
        return max(0.0, self.end_seconds - self.start_seconds)


class KeyframeSet(BaseModel):
    start: str | None = None
    middle: str | None = None
    end: str | None = None
    hero: str | None = None


class ImageMetrics(BaseModel):
    brightness: float | None = None
    contrast: float | None = None
    saturation: float | None = None
    sharpness: float | None = None
    palette: list[str] = Field(default_factory=list)


class MotionAnalysis(BaseModel):
    label: MotionLabel = "mixed/uncertain"
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    global_intensity: float = Field(default=0.0, ge=0.0)
    residual_intensity: float = Field(default=0.0, ge=0.0)


class SemanticAnalysis(BaseModel):
    shot_scale: str | None = None
    camera_angle: str | None = None
    lens_tendency: str | None = None
    composition: str | None = None
    lighting: str | None = None
    subject_action: str | None = None
    environment: str | None = None


class PromptFields(BaseModel):
    subject: str | None = None
    subject_motion: str | None = None
    camera_motion: str | None = None
    framing: str | None = None
    camera_angle: str | None = None
    lens: str | None = None
    composition: str | None = None
    lighting: str | None = None
    palette: str | None = None
    environment: str | None = None
    timing: str | None = None
    continuity: str | None = None
    avoid: str | None = None


class ShotAnalysis(BaseModel):
    index: int = Field(ge=0)
    timing: ShotTiming
    keyframes: KeyframeSet = Field(default_factory=KeyframeSet)
    image_metrics: ImageMetrics = Field(default_factory=ImageMetrics)
    motion: MotionAnalysis | None = None
    semantic: SemanticAnalysis = Field(default_factory=SemanticAnalysis)
    prompt_fields: PromptFields = Field(default_factory=PromptFields)
    warnings: list[str] = Field(default_factory=list)


class VideoSummary(BaseModel):
    shot_count: int = Field(ge=0)
    average_shot_duration: float = Field(ge=0)
    median_shot_duration: float = Field(ge=0)
    shortest_shot_duration: float = Field(ge=0)
    longest_shot_duration: float = Field(ge=0)
    average_motion_intensity: float = Field(ge=0)
    camera_motion_distribution: dict[str, int] = Field(default_factory=dict)
    dominant_palette: list[str] = Field(default_factory=list)
    rhythm: list[float] = Field(default_factory=list)


class VideoAnalysis(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: str = "0.1.0"
    source_name: str
    metadata: VideoMetadata
    shots: list[ShotAnalysis]
    summary: VideoSummary
    warnings: list[str] = Field(default_factory=list)
