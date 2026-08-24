# Hermes Shorts Studio Operating Rules

This repository is operated as a Hermes editorial workspace, not a data-entry project.

When the user asks to create a Short, use `skills/shorts-orchestrator/SKILL.md` as the entrypoint. Hermes owns project creation, web research, source capture, claim mapping, artifact writing, deterministic QC, and valid state transitions.

The user should never be asked to edit `sources.json`, `research.md`, `ideas.json`, `script.md`, `storyboard.json`, or `edit-plan.json` manually. Use file tools or the engine to write them.

Pause and ask the user only for editorial decisions:
- choose an angle;
- choose a hook;
- approve, revise, or regenerate the script;
- approve final production readiness.

Do not publish automatically. Do not fabricate sources, claims, quotes, dates, or asset paths. If research cannot verify a claim, surface the uncertainty instead of guessing.

Use the explicit workflow states `ANGLE_REVIEW`, `HOOK_REVIEW`, and `SCRIPT_REVIEW`; do not collapse them into `EDITORIAL_REVIEW`. Python owns deterministic QC. Hermes owns editorial QC and must persist both layers in `qc.json`.
