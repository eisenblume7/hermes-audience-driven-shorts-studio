---
name: shorts-production
description: Use after human script approval to plan and render a source-aware vertical Shorts video.
version: 0.2.1
---

# Shorts Production

Production is human-gated. Require `READY_FOR_PRODUCTION` and explicit approval before running the renderer. Never upload or publish automatically.

1. Read `storyboard.json`, `edit-plan.json`, and the approved `script.md`; convert each scene into declarative composition layers rather than treating the storyboard as caption metadata.
2. Resolve every requested asset with provenance. Do not download unclear-rights media. If an asset is missing, present the choices: user-provided asset, licensed asset, original graphic, diagram/reconstruction, or wait. Never substitute random B-roll.
3. Ask for a user-recorded narration WAV initially. The production interface accepts TTS adapters later but does not silently choose a provider.
4. Run `python3 -m engine.cli render projects/<id> --narration <wav>` only after the user approves production and any `--approve-generated-fallbacks` decision.
5. Use actual narration duration as authoritative. Prefer an external word-alignment artifact when available; otherwise mark `alignment.method` as `deterministic_fallback`. Generate safe-area-aware captions and scene timing in `production.json`.
6. Use Remotion as the compositor when its local dependencies are installed. FFmpeg remains responsible for media decoding, audio, encoding, muxing, and probes. The Pillow + FFmpeg scene compositor is the executable fallback.
7. Inspect `technical_video_qc`. If it fails, move to `REVISION_REQUIRED`; do not claim readiness. If it passes, extract `renders/review/` frames and create `editorial_video_qc.json` with `PENDING_HERMES_VISION`.
8. Hermes performs editorial video QC on the actual render/frames: caption overlap, hook clarity, narration/visual alignment, caption density, empty holds, filler risk, reconstruction labeling, factual preservation, pacing, and payoff. Persist `editorial_video_qc` separately from deterministic technical QC. Vision review must explicitly pass before final approval.

Guardrails:

- Do not present reconstructions as leaked or real footage.
- Do not change factual wording for caption emphasis.
- Do not use copyrighted footage without verified usage rights.
- Do not generate near-identical variants or publish automatically.
