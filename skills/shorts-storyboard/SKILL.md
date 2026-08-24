---
name: shorts-storyboard
description: Convert an approved Shorts script into purposeful scenes and a deterministic edit plan.
---

# Shorts Storyboard

Create storyboard.json using the required scene schema. Every scene needs narration, timing estimates, visual type/description, source references, on-screen text, motion, transition, and one visual_purpose: evidence, explanation, context, reconstruction, emphasis, or transition.

Remove filler B-roll. If an asset is unavailable, use `asset: null`, `asset_required: true`, and a specific `asset_query`; never invent a local asset path. Convert scenes to edit-plan.json with timeline durations and layers suitable for future FFmpeg/Remotion work. Do not render or publish in V0.1.
