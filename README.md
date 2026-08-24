# Hermes Audience-Driven Shorts Studio

V0.1.2/V0.2 is a human-gated, evidence-aware production pipeline for English-language YouTube Shorts. Hermes provides research, fact-checking, story development, script, storyboard, production assistance, and QC. It is not an autonomous content farm.

Pipeline:

`TOPIC → RESEARCH → FACT CHECK → ANGLE → HOOK → SCRIPT → STORYBOARD → EDIT PLAN → PRODUCTION → VIDEO QC → HUMAN REVIEW`

## Start a project

```bash
cd /Users/macbookair/Documents/project/shorts
python3 -m engine.cli new "deepfake scam"
```

This creates an isolated project directory and no fabricated research. In a Hermes session started from this directory, use `skills/shorts-orchestrator/SKILL.md` as the user-facing entrypoint. Hermes writes the research, claims, angles, hooks, script, storyboard, and edit plan directly. The user only makes editorial choices; they should not edit JSON or Markdown by hand.

The deterministic engine validates and gates the project:

```bash
python3 -m engine.cli transition projects/0001-deepfake-scam RESEARCHING
python3 -m engine.cli qc projects/0001-deepfake-scam
```

Invalid state transitions are rejected so editorial gates cannot be skipped. `qc` exits non-zero on FAIL.

## Intended Hermes UX

From the Hermes session, the user should be able to say:

```text
Create a Shorts project about this story: <topic or URL>
```

Hermes then creates the project, researches sources, writes the artifacts, verifies claims, and returns angle choices. It pauses for angle selection, hook selection, script approval, and final production approval. It must never ask the user to run `nano` or perform project-file data entry.

The editorial state machine is explicit:

`DISCOVERY → RESEARCHING → FACT_CHECK → ANGLE_REVIEW → HOOK_REVIEW → SCRIPTING → SCRIPT_REVIEW → STORYBOARD → READY_FOR_PRODUCTION`

V0.2 production states are:

`READY_FOR_PRODUCTION → ASSET_RESOLUTION → NARRATION → TIMING → COMPOSITING → RENDERING → VIDEO_QC → READY_FOR_REVIEW → APPROVED`

`REVISION_REQUIRED` is available from video QC/review and resumes at an explicit production stage.

The engine provides conversational persistence commands for the orchestrator:

```bash
python3 -m engine.cli select-angle projects/<id> A01
python3 -m engine.cli select-hook projects/<id> H03
python3 -m engine.cli script-ready projects/<id>
python3 -m engine.cli script-decision projects/<id> revise
python3 -m engine.cli script-decision projects/<id> approve
```

QC is split into deterministic Python checks and Hermes editorial checks. The resulting `qc.json` contains `deterministic_qc`, `editorial_qc`, `verification`, and `final_status`. Source evidence must trace `script claim annotation → claim ID → structured evidence → source ID → canonical source`.

## V0.1.2 source integrity

Migrate an existing project from legacy URL evidence:

```bash
python3 -m engine.cli migrate-evidence projects/<id>
python3 -m engine.cli research-summary projects/<id>
python3 -m engine.cli qc projects/<id>
```

RSS/search snippets and aggregators are retained as discovery provenance but cannot produce a high-confidence verified claim without retrieved direct evidence. The engine records `canonical_url`, `retrieval_status`, `content_verified`, and source quality as an editorial heuristic.

## V0.2 production

Production requires a human-approved project in `READY_FOR_PRODUCTION` and user-recorded narration:

```bash
python3 -m engine.cli render projects/<id> \
  --narration /path/to/narration.wav \
  --caption-style documentary \
  --approve-generated-fallbacks
```

The command produces `production.json`, `audio/narration.wav`, word timings, `captions/captions.ass`, caption frame overlays, `renders/final.mp4`, and technical video QC. The initial renderer targets 1080×1920 MP4 with H.264/AAC. It uses Pillow-generated original graphics when explicitly approved; it does not silently download or substitute copyrighted footage. No upload or automatic publishing is implemented.

## V0.2.1 visual composition and rendered-video QC

V0.2.1 makes storyboard visual intent executable. `production.json` now contains a declarative timeline where each scene has `start`, `end`, `composition` layers, `camera`, transition, narration, and source trace. The scene compositor creates real map, diagram, checklist, fictional UI reconstruction, source-card, and kinetic-text visuals instead of only drawing a background under captions.

Remotion is the optional compositor contract under `engine/remotion/`; it consumes the same `production.json` timeline. FFmpeg remains the media engine for decoding, audio, encoding, muxing, and probes. When local Remotion dependencies are not installed, the deterministic Pillow + FFmpeg scene compositor remains executable.

Word alignment is pluggable. The prototype fallback remains available, while an external alignment artifact can be passed without changing the storyboard:

```bash
python3 -m engine.cli render projects/<id> \
  --narration /path/to/narration.wav \
  --alignment /path/to/word-alignment.json \
  --visual-style cyber-documentary
```

After rendering, the engine extracts representative frames into `renders/review/` and writes `editorial_video_qc.json` with status `PENDING_HERMES_VISION`. Technical QC cannot turn this into editorial PASS. Hermes must inspect the actual frames/video for caption overlap, empty pacing, visual/narration alignment, reconstruction labeling, factual preservation, and payoff clarity:

```bash
python3 -m engine.cli editorial-video-qc projects/<id> --frames 6
```

Visual identity is represented as full production style data under `styles/cyber-documentary/`, covering typography, captions, transitions, motion, and audio—not merely caption colors.

## Structure

- `skills/` — Hermes procedures and guardrails; these contain reasoning instructions.
- `engine/` — deterministic Python tooling, schemas, project lifecycle, scoring, and QC.
- `config/` — channel and scoring configuration. Niche, audience, duration, and WPM are not hidden in prompts.
- `projects/` — one directory per Short.
- `templates/` — research, script, and storyboard formats.
- `assets/` and `data/analytics/` — reserved for future work; analytics is metadata-compatible but not implemented.

## Project artifacts

Each project contains `project.json`, `sources.json`, `research.md`, `ideas.json`, `script.md`, `storyboard.json`, `edit-plan.json`, `qc.json`, and `output/`. `project.json` includes topic, category, angle, hook, hook type, duration, word count, visual style, and nullable publishing metadata for future analytics joins.

## Non-goals

No automatic publishing, YouTube upload, analytics API, fabricated source/fact/citation, or silent TTS provider selection. Human approval is required for angle, hook, script, production fallback choices, and final video review. Do not mass-generate near-identical videos, copy creator scripts, fabricate quotes, use unrelated B-roll, or optimize quantity over quality.

## Tests

```bash
cd /Users/macbookair/Documents/project/shorts
python3 -m unittest discover -s . -p 'shorts_engine_test.py'
```
