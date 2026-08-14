# Contributing to FrameLens AI

Thanks for helping make video reverse-engineering tools more inspectable and useful.

## Development setup

Requirements:

- Python 3.11+
- FFmpeg and ffprobe on `PATH`
- Git

Clone the repository, create a virtual environment, and install the test extras:

```bash
git clone https://github.com/suqivision/framelens-ai.git
cd framelens-ai
python -m venv .venv
python -m pip install -e 'backend[test]'
```

Run the backend suite before and after a change:

```bash
python -m pytest backend/tests -q
```

## Development approach

For behavior changes, write a failing test first, verify the failure, implement the smallest change that passes, then refactor while the suite remains green.

Keep files focused. Frame extraction, scene detection, motion analysis, prompt rendering, job management, and exports should remain separable components rather than becoming one large pipeline module.

Do not fabricate semantic fields when a measurement or analyzer cannot support them. `None` is a valid result.

## Branches

Use short descriptive branch names, for example:

```text
feature/visual-dna-card
feature/seedance-adapter
fix/low-texture-motion
```

Avoid doing feature work directly on `main`.

## Commits

Prefer small, reviewable commits with descriptive conventional-style messages, for example:

```text
feat: add residual motion measurement
fix: preserve single-shot videos
 test: cover low-texture motion fallback
docs: explain local privacy model
```

## Issues and large features

For a bug, include:

- operating system;
- Python and FFmpeg versions;
- minimal reproduction steps;
- expected result;
- actual result;
- a small synthetic or redistributable test clip when possible.

For large features or changes to the canonical analysis schema, open an issue first. Explain the creator problem being solved, proposed interface, trade-offs, and how the behavior will be tested.

## Test media

Do not commit copyrighted movie clips or commercial footage simply because they are convenient examples. Prefer synthetic fixtures, public-domain material, or media you have the right to redistribute.

## Project integrity

FrameLens should earn adoption through usefulness. Do not create fake stars, fabricated user testimonials, fake issues, fake contributors, purchased engagement, or misleading usage statistics on behalf of the project.

Real criticism is more valuable than fake applause. It is also much less embarrassing when someone checks the repository history.
