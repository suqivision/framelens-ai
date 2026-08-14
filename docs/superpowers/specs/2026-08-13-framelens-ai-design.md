# FrameLens AI Design Specification

## Product Goal

FrameLens AI is a local-first open-source reverse-engineering toolkit for AI video creators.

It turns a reference video into reusable **Shot DNA**: scene boundaries, representative keyframes, cinematography measurements, motion structure, rhythm, color characteristics, and generation-ready prompt data.

> Drop in a reference video, understand how it was constructed, and reuse its cinematography language without copying its content.

The project must be useful without a cloud account, must not require paid APIs for its core pipeline, and must expose clean extension points for optional semantic analyzers and model-specific prompt adapters.

## Product Principles

- **Local-first:** source video stays on the user's machine by default.
- **Useful without paid AI:** scene detection, keyframes, timing, palette, motion, rhythm, exports and deterministic prompt assembly work offline.
- **Evidence before labels:** derived results retain timestamps, frames, confidence and measurable signals.
- **Structured before generative:** normalized cinematography data is the source of truth; prompts are an export format.
- **Extensible, not bloated:** provider-specific analyzers and prompt adapters stay outside the core pipeline.

## MVP v0.1.0

### Video ingest
- Local file input.
- Probe duration, resolution, frame rate, codec and audio presence.
- Reject unreadable files with explicit errors.

### Scene detection
- Detect hard cuts and major transitions with PySceneDetect.
- Store shot index, start/end time, duration and start/end frame.

### Keyframes
For each shot extract start, middle, end and hero frame. Hero selection favors a sharp stable frame near the shot center and avoids transition edges.

### Shot DNA
Local measurements per shot:
- duration
- brightness
- contrast
- saturation
- dominant palette
- sharpness
- motion intensity
- estimated global camera motion
- estimated residual/local motion
- motion confidence

Nullable semantic fields reserved for optional providers:
- shot scale
- camera angle
- lens tendency
- composition
- lighting description
- subject action
- environment description

Unknown semantic values remain null.

### Motion DNA
Separate measurable signals for global camera motion and residual/local motion. Initial labels:
- static
- pan-left / pan-right
- tilt-up / tilt-down
- push-in / pull-out
- roll-left / roll-right
- mixed/uncertain

Low-confidence analysis falls back to `mixed/uncertain` rather than forcing a label.

### Video DNA summary
Aggregate shot count, average/median/shortest/longest duration, pace distribution, camera-motion distribution, average motion intensity, dominant palette, brightness/saturation profile and shot-duration rhythm data.

### Prompt reconstruction
Canonical fields:
`subject`, `subject_motion`, `camera_motion`, `framing`, `camera_angle`, `lens`, `composition`, `lighting`, `palette`, `environment`, `timing`, `continuity`, `avoid`.

v0.1.0 ships a provider-neutral universal adapter. Missing fields are omitted, never fabricated.

### Exports
- canonical JSON
- Markdown shot report
- universal prompt text per shot
- hero keyframes
- Visual DNA card PNG (UI phase)

## Explicit Non-goals for v0.1.0

No accounts, cloud storage, billing, social feed, collaborative editor, auto video generation, face recognition, transcription, style-cloning claims or forced weak semantic labels.

## Technical Architecture

Backend:
- Python 3.11+
- FastAPI
- Pydantic v2
- PySceneDetect
- OpenCV
- NumPy
- FFmpeg/ffprobe via subprocess
- Pillow

Frontend (phase 2):
- zero-build HTML/CSS/ES Modules served by FastAPI
- browser-native Canvas for Visual DNA PNG export

Testing:
- pytest backend
- Node.js built-in test runner for pure frontend modules
- browser smoke checks for the served local app

Repository structure:

```text
framelens-ai/
├─ backend/
│  ├─ app/
│  │  ├─ api/
│  │  ├─ core/
│  │  ├─ exporters/
│  │  ├─ models/
│  │  ├─ providers/
│  │  └─ main.py
│  └─ tests/
├─ web/
├─ docs/
├─ examples/
├─ scripts/
├─ .github/
├─ LICENSE
├─ README.md
└─ CONTRIBUTING.md
```

## Core Boundaries

- `ffmpeg`: metadata probe and exact timestamp extraction only.
- `scenes`: video path -> shot boundaries.
- `keyframes`: shot boundaries -> keyframe timestamps/artifacts.
- `image_metrics`: frames -> brightness/contrast/saturation/sharpness/palette.
- `motion`: sampled frames -> global transform, residual motion, label/confidence/intensity.
- `pipeline`: orchestrates stages and returns canonical `VideoAnalysis`.
- exporters consume `VideoAnalysis`; they do not rerun analysis.
- future analyzer providers enrich nullable semantic fields without mutating raw measurements.

## Canonical Data Rules

- timestamps stored as float seconds; display timecode generated on export/UI.
- confidence is 0.0–1.0.
- unknown semantic fields are null.
- artifact paths are relative to one analysis workspace.
- schema carries an explicit version string from v0.1.0 onward.

## Error Handling

Distinguish missing FFmpeg, unreadable video, no scenes, frame extraction failure, insufficient motion data, disk write failure and export failure. Non-critical per-shot failures produce partial results rather than killing the full analysis.

## Performance and Privacy

- Target clips up to 10 minutes for v0.1.0.
- Do not load full videos into memory.
- Sample frames for motion/metrics.
- Cache keyframes during one analysis.
- Sanitize filenames and prevent path traversal.
- No telemetry in v0.1.0.
- No source video leaves the machine in the baseline pipeline.

## Acceptance Criteria

v0.1.0 is ready when a fresh user can install, analyze a synthetic or personal clip without cloud keys, obtain shots/keyframes/metrics/motion, export canonical JSON and Markdown, get honest uncertain motion labels where evidence is weak, and pass backend automated tests in CI.

## Open-source Presentation

README should communicate usefulness within 30 seconds with one hero sentence, demo media, before/after breakdown, quick start, features, architecture, roadmap and contribution instructions. Artificial stars, fake issues, fake contributors or fabricated adoption metrics are excluded.


## v0.1 Frontend Packaging Decision

The first public UI is intentionally zero-build: plain HTML, CSS and browser-native ES modules served by FastAPI. This removes the Node/npm install requirement for end users, keeps the local-first quick start to Python + FFmpeg, and avoids a second dependency ecosystem before real users prove that a larger frontend framework is necessary. A framework migration remains possible later because the UI consumes the same canonical HTTP API.
