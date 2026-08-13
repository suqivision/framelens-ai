# FrameLens AI

**Reverse-engineer the cinematography of a reference video into reusable Shot DNA, Motion DNA, Video DNA, and generation-ready prompt structure.**

[![Backend tests](https://github.com/suqivision/framelens-ai/actions/workflows/backend.yml/badge.svg)](https://github.com/suqivision/framelens-ai/actions/workflows/backend.yml)

FrameLens AI is a local-first open-source toolkit for AI video creators, filmmakers, editors, and developers. Give it a reference clip and it breaks the video into shots, extracts representative frames, measures visual properties, estimates camera movement, summarizes pacing, and turns the result into structured prompt ingredients.

It is designed to answer a more useful question than *"what happens in this video?"*:

> **How is this video constructed, and which parts of its cinematography can I reuse in my own work?**

## Why FrameLens?

### Shot DNA

Every detected shot gets a canonical record containing timing, representative keyframes, image measurements, palette, motion analysis, confidence, prompt fields, and warnings. Unknown semantic information stays unknown instead of being invented.

### Motion DNA

FrameLens separates measurable global motion from residual/local motion. The first motion engine uses optical flow, robust affine estimation, and residual frame differences to distinguish signals such as static, pan, tilt, push/pull, roll, and uncertain mixed motion.

### Video DNA

The project aggregates individual shots into a compact fingerprint of the full reference clip: shot count, duration rhythm, pacing statistics, camera-motion distribution, motion intensity, and dominant palette.

### Prompt Reconstruction

Analysis data is stored first as structured fields, not as one opaque AI-written paragraph. A deterministic universal adapter converts only known information into prompt text. Future model adapters can format the same Shot DNA for different generation tools without changing the underlying analysis.

## Local-first by design

The v0.1 pipeline does **not** require an AI API key and does not send source video to an external service. Scene detection, keyframes, color measurements, motion estimation, summaries, and exports run locally.

No telemetry is included in v0.1.

## Development status

FrameLens AI is currently in **v0.1 development**. The local analysis core and zero-build creator interface are implemented: upload a clip, watch real analysis progress, inspect Video DNA / Shot DNA, preview keyframes, copy deterministic prompts, export JSON / Markdown, and save a Visual DNA PNG. Editable shot boundaries, semantic analyzer providers, and model-specific prompt adapters come next.

This repository does not claim production readiness yet. The goal of the first release is a small, inspectable, genuinely useful reverse-engineering pipeline rather than a landing page containing seventeen half-built products.

## Quick start

### Requirements

- Python 3.11+
- FFmpeg and ffprobe available on `PATH`

### Install

```bash
git clone https://github.com/suqivision/framelens-ai.git
cd framelens-ai
python -m venv .venv
```

Activate the virtual environment, then install FrameLens:

```bash
python -m pip install -e 'backend[test]'
```

### Start FrameLens

```bash
uvicorn app.main:app --app-dir backend --reload
```

Open **`http://127.0.0.1:8000/`**. The creator interface is served directly by FastAPI, so end users do not need Node, npm, a cloud account, or an AI API key.

The API documentation remains available at `http://127.0.0.1:8000/docs`.

### Run tests

```bash
python -m pytest backend/tests -q
node --test web/tests/*.test.mjs
```

Node is only needed by contributors running the tiny dependency-free browser-module test suite; it is not required to run the app.

### Analyze through the API

Upload a video:

```bash
curl -X POST http://127.0.0.1:8000/api/analysis \
  -F 'file=@reference.mp4'
```

Use the returned `job_id` to read status and, when complete, retrieve the canonical analysis JSON.

## Creator interface

The v0.1 UI deliberately uses browser-native HTML, CSS, ES modules, and Canvas rather than a second frontend dependency stack. That keeps installation to Python + FFmpeg while still providing a dense creator workspace:

- real backend progress instead of decorative fake loading
- Video DNA headline metrics, rhythm, motion distribution, dominant palette, and **motion coverage** so users can see how much of the timeline received a confident classification
- chronological shot cards with hero keyframes and timecodes
- filters for moving, static, uncertain, and warning-bearing shots on long references
- per-shot Motion DNA, image measurements, warnings, and confidence
- universal prompt reconstruction that omits unknown fields
- JSON, Markdown, and compact **Shot Blueprint** downloads
- shareable Visual DNA PNG generated locally in the browser
- explicit cleanup: starting a new analysis removes the previous job's temporary upload and generated artifacts

## Example Shot DNA

The canonical schema deliberately keeps measured and semantic data separate:

```json
{
  "index": 7,
  "timing": {
    "start_seconds": 13.24,
    "end_seconds": 16.82,
    "duration_seconds": 3.58
  },
  "image_metrics": {
    "brightness": 118.4,
    "contrast": 42.1,
    "saturation": 71.6,
    "palette": ["#24313b", "#ba8062", "#76828a"]
  },
  "motion": {
    "label": "pan-right",
    "confidence": 0.82,
    "global_intensity": 29.5,
    "residual_intensity": 8.2
  },
  "semantic": {
    "shot_scale": null,
    "lighting": null
  },
  "prompt_fields": {
    "camera_motion": "pan-right",
    "timing": "3.6-second shot"
  }
}
```

Those `null` values are intentional. FrameLens would rather admit it does not yet know the lens or shot scale than manufacture confident cinematography trivia.

## Architecture

```text
video
  ↓
ffprobe metadata
  ↓
scene detection
  ↓
keyframe extraction
  ↓
image metrics ─────┐
motion analysis ───┼─→ canonical Shot DNA
                  ↓
             Video DNA
                  ↓
       JSON / Markdown / prompts
                  ↓
              local API
                  ↓
        zero-build creator UI
```

The backend is split into focused modules under `backend/app/core`, while exporters consume the canonical Pydantic analysis model instead of rerunning video analysis.

PySceneDetect is the preferred scene detector when installed. A lightweight OpenCV hard-cut fallback keeps the core testable and usable in constrained environments.

## Roadmap

- [x] Canonical Shot DNA / Video DNA schema
- [x] FFmpeg metadata and exact keyframe extraction
- [x] Scene detection with hard-cut fallback
- [x] Image metrics and dominant palette
- [x] Explainable Motion DNA
- [x] Universal prompt adapter
- [x] JSON and Markdown exports
- [x] Local asynchronous FastAPI jobs
- [x] Zero-build local creator UI
- [x] Real analysis progress in the UI
- [x] Visual DNA share card PNG
- [x] Motion-confidence coverage and long-video shot filters
- [x] Shot Blueprint sequence export
- [x] Explicit temporary-job cleanup
- [x] Safe keyframe artifact serving
- [ ] Editable shot boundaries
- [ ] Optional semantic analyzer providers
- [ ] Seedance / Kling / Veo / Grok prompt adapters after tested formatting rules exist
- [ ] Side-by-side video DNA comparison
- [ ] Desktop packaging / one-click launcher

The public design and implementation documents live under [`docs/superpowers/`](docs/superpowers/).

## Contributing

Bug reports, reproducible test clips, motion-analysis edge cases, documentation improvements, and focused pull requests are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) before starting a large feature.

FrameLens is intended to grow through real usage and real contributions. Fake stars, fabricated issues, fake contributors, or manufactured adoption metrics are not part of the project strategy.

## License

Apache License 2.0. See [LICENSE](LICENSE).
