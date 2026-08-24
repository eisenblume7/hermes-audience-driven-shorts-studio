---
name: shorts-script
description: Draft source-traceable natural English Shorts scripts after angle and hook approval.
---

# Shorts Script

Only run after the ANGLE_REVIEW and HOOK_REVIEW gates are approved. Target the configured 25–45 second range and use configured narration WPM. Structure: HOOK, CONTEXT, ESCALATION, REVEAL, PAYOFF. A generated draft enters SCRIPT_REVIEW before storyboard.

Avoid generic openers such as “Did you know?”, “Welcome back,” and “In today's video” unless editorially justified. Annotate factual lines with `[CLAIM:C##]`; annotations are internal and must not be narrated. Calculate word_count and estimated_duration = word_count / narration_wpm * 60, and label it as an estimate until voice-over exists.

Every factual sentence must trace to a verified claim. If the script cannot satisfy the approved hook, revise or reject the hook. Human approval is required before storyboard generation.
