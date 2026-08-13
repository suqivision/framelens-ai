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

FrameLens AI is currently in **v0.1 development**. The local backend core is implemented and tested. A React/TypeScript creator interface, visual DNA card, editable shot boundaries, semantic analyzer providers, and model-specific prompt adapters are planned next.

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

Activate the virtual environment, then install the backend:

```bash
python -m pip install -e 'backend[test]'
```

### Run tests

```bash
python -m pytest backend/tests -q
```

### Start the local API

```bash
uvicorn app.main:app --app-dir backend --reload
```

Then open the API documentation at `http://127.0.0.1:8000/docs`.

### Analyze through the API

Upload a video:

```bash
curl -X POST http://127.0.0.1:8000/api/analysis \
  -F 'file=@reference.mp4'
```

Use the returned `job_id` to read status and, when complete, retrieve the canonical analysis JSON.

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
- [ ] React + TypeScript creator UI
- [ ] Visual DNA share card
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
