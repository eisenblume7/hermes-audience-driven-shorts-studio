---
name: shorts-orchestrator
description: Use when the user asks to create a YouTube Short project; run the pipeline and pause only for editorial choices.
version: 0.1.1
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [shorts, editorial, orchestration, human-in-the-loop]
    related_skills: [shorts-research, shorts-fact-check, shorts-story, shorts-script, shorts-storyboard, shorts-qc]
---

# Shorts Orchestrator

## Purpose

This is the conversational entrypoint for Shorts Studio. The user gives Hermes a topic or story. Hermes performs operational work, writes artifacts, runs deterministic tools, and pauses only for editorial decisions. The user is not a JSON or Markdown data-entry operator.

## Trigger

Use when the user says “Create a Shorts project about this story”, “Turn this incident into a Short”, “Research this topic and prepare a Shorts draft”, or “Continue the Shorts project”.

## Core UX rule

Never tell the user to run `nano`, manually edit project JSON/Markdown, copy research into artifacts, or run a sequence of backend commands. Use file tools and the engine yourself. Ask only when a human decision is required or required context cannot be retrieved.

## State machine

Use the explicit states below. They make crash recovery and resume deterministic:

```text
DISCOVERY → RESEARCHING → FACT_CHECK → ANGLE_REVIEW → HOOK_REVIEW
→ SCRIPTING → SCRIPT_REVIEW → STORYBOARD → READY_FOR_PRODUCTION
→ ASSET_RESOLUTION → NARRATION → TIMING → COMPOSITING → RENDERING
→ VIDEO_QC → READY_FOR_REVIEW → APPROVED
```

Any active state may go to `REJECTED` when the human rejects the project. Do not skip states.

## Human decision gates

Pause only at these gates:

1. `ANGLE_REVIEW`: show 3–5 scored angles and ask the user to choose one.
2. `HOOK_REVIEW`: show at least 5 source-supported hooks and ask the user to choose one.
3. `SCRIPT_REVIEW`: show the draft, claims used, word count, and estimated duration; ask for `approve`, `revise`, or `regenerate`.
4. `READY_FOR_PRODUCTION`: show asset requests and fallback choices; require approval before narration/render.
5. `READY_FOR_REVIEW`: show deterministic technical QC plus editorial video QC and ask whether to approve the final video.

Do not select an angle, hook, or script approval on the user’s behalf.

## Execution sequence

### 1. Create or resume

For a new topic, run from the repository root:

```bash
python3 -m engine.cli new "<topic>"
```

Capture the returned project path. For a resumed project, inspect `project.json` and `qc.json` first. Read `config/channel.yaml`; audience, niche, duration, and WPM are configuration.

### 2. Research

Load `shorts-research`. Move `DISCOVERY → RESEARCHING`, browse actual sources with available web tools, and write `sources.json` and `research.md` directly. Record only sources actually inspected. Classify information as CONFIRMED FACT, CONTEXT, CLAIM, UNVERIFIED, or CONFLICTING INFORMATION.

After artifacts exist, move `RESEARCHING → FACT_CHECK`. Never ask the user to enter sources.

### 3. Fact check

Load `shorts-fact-check`. Extract every candidate factual statement and write claim objects to `ideas.json` with IDs, status, structured evidence (`source_id`, support, evidence_type, location), confidence, and `presented_as_fact`. Resolve canonical URLs and distinguish retrieved content from snippet-only/aggregator-only evidence. Exclude unverified claims from factual narration. Surface conflicts instead of guessing.

When complete, move `FACT_CHECK → ANGLE_REVIEW`.

### 4. Angles: present, then persist selection

Load `shorts-story`. Generate 3–5 angles in `ideas.json`. Every angle includes six 0–10 heuristic scores and score reasoning. Scores are not YouTube algorithm predictions.

Present a concise summary:

```text
EDITORIAL ANGLES

[1] Everyone On The Call Was Fake
Hook potential: 9/10
Visual potential: 9/10
Source strength: 9/10

Recommendation: #1

Select angle:
```

After the user answers, persist the choice without asking for file edits:

```bash
python3 -m engine.cli select-angle projects/<project-id> A01
```

This writes the selected angle to `project.json`, marks it in `ideas.json`, and moves the project to `HOOK_REVIEW`.

### 5. Hooks: present, then persist selection

Generate at least five hooks for the selected angle. Each hook includes an ID, type, promise/payoff, and supported claim IDs. Reject unsupported clickbait.

Present:

```text
HOOK OPTIONS

[1] Everyone on this video call was fake.
[2] One video call cost this company millions.
[3] He recognized everyone on the call. None of them were actually there.
[4] This looked like a normal company meeting.
[5] The people on this call did not exist.

Select:
```

After the user answers:

```bash
python3 -m engine.cli select-hook projects/<project-id> H03
```

This marks the selected hook in `ideas.json`, writes hook, hook ID, hook type, and approval to `project.json`, and moves the project to `SCRIPTING`.

### 6. Script: generate, present, revise conversationally

Load `shorts-script`. Write `script.md` with HOOK, CONTEXT, ESCALATION, REVEAL, and PAYOFF. Add `[CLAIM:C##]` annotations to factual lines. Calculate word count and estimated duration from configured WPM.

After writing the draft, move `SCRIPTING → SCRIPT_REVIEW`:

```bash
python3 -m engine.cli script-ready projects/<project-id>
```

Present the draft directly in chat:

```text
SCRIPT DRAFT
────────────────────────────

<draft>

────────────────────────────
Words: 77
Estimated narration: 30.8 sec

Claims:
C01 ✓
C02 ✓
C04 ✓
C06 ✓

Approve / revise / regenerate?
```

If the user says `revise: make the payoff faster`, use the script skill, rewrite `script.md`, and record the decision:

```bash
python3 -m engine.cli script-decision projects/<project-id> revise
```

If the user says `regenerate`, preserve verified facts and the selected angle/hook unless the user changes them. Record `regenerate` similarly. Keep the project in `SCRIPT_REVIEW` until explicit approval.

If the user says `approve`:

```bash
python3 -m engine.cli script-decision projects/<project-id> approve
```

This persists script approval and moves the project to `STORYBOARD`.

### 7. Storyboard and edit plan

After script approval, load `shorts-storyboard`. Write `storyboard.json` and `edit-plan.json` directly. Every scene needs a storytelling purpose. Missing assets use `asset: null`, `asset_required: true`, and a concrete `asset_query`; never invent a path. Do not silently substitute stock footage.

Move to `READY_FOR_PRODUCTION` after the artifacts are complete. Present missing asset choices and request user-recorded narration plus explicit production approval.

### 8. Production and two-layer QC

After the user approves production and any original-graphic fallbacks, invoke `shorts-production`:

```bash
python3 -m engine.cli render projects/<project-id> \
  --narration /path/to/narration.wav \
  --caption-style documentary \
  --approve-generated-fallbacks
```

This advances through `ASSET_RESOLUTION → NARRATION → TIMING → COMPOSITING → RENDERING → VIDEO_QC`, writes `production.json`, and stops at `READY_FOR_REVIEW` only when technical video QC passes. Actual narration duration replaces WPM estimates for production timing.

Run deterministic QC:

```bash
python3 -m engine.cli qc projects/<project-id>
```

The Python engine writes:

```json
{
  "deterministic_qc": {
    "status": "PASS",
    "issues": [],
    "warnings": []
  },
  "editorial_qc": {
    "status": "PENDING",
    "issues": [],
    "warnings": []
  },
  "final_status": "PENDING_EDITORIAL_REVIEW"
}
```

Deterministic QC owns schema, sources, claims, state, references, and technical video properties. Then load `shorts-qc` and perform editorial QC as Hermes. Evaluate hook/payoff, clarity, repetition, filler visuals, misleading implications, natural English, originality risk, caption density, reconstruction labeling, visual/narration alignment, and pacing. Persist the result through the engine:

```bash
python3 -m engine.cli editorial-qc projects/<project-id> PASS_WITH_WARNINGS \
  --issues '[]' \
  --warnings '[{"scene":"S04","issue":"Visual does not add information","recommendation":"Replace with attack-flow diagram"}]'
```

`FAIL` in either layer blocks production or final approval. Video QC failures move to `REVISION_REQUIRED`; patch the affected asset/timing/render and rerun QC rather than regenerating the whole project.

### 9. Final human review

Present the final readiness summary, including source limitations, verified claims, selected angle/hook, script estimate, missing assets, deterministic QC, editorial QC, and the fact that publishing is not implemented. Only after explicit human approval may the project enter `APPROVED`. Never upload or publish.

## Recovery and resume

- Read `project.json` status first.
- `ANGLE_REVIEW` means research/claims are complete and angle choice is pending.
- `HOOK_REVIEW` means angle choice is persisted and hook choice is pending.
- `SCRIPTING` means the selected hook is persisted and script generation is in progress.
- `SCRIPT_REVIEW` means a draft exists and script approval/revision is pending.
- `PENDING_EDITORIAL_REVIEW` means deterministic QC passed but Hermes editorial QC has not been persisted.
- If a source is inaccessible, record the limitation and find another source; never fabricate.
- If a claim cannot be verified, exclude it from factual narration.
- If a file is malformed, repair it with file tools and rerun the relevant deterministic command.

## Completion checklist

- [ ] Project created or resumed by Hermes.
- [ ] `sources.json` and `research.md` written by Hermes.
- [ ] Claims mapped and unverified claims excluded from factual use.
- [ ] User selected angle; selection persisted automatically.
- [ ] User selected hook; selection persisted automatically.
- [ ] User approved, revised, or regenerated the script conversationally.
- [ ] Storyboard and edit plan written by Hermes.
- [ ] Deterministic QC written.
- [ ] Editorial QC written by Hermes.
- [ ] User saw the final readiness summary.
- [ ] No automatic publishing occurred.
