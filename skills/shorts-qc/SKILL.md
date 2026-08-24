---
name: shorts-qc
description: Run final source, story, script, visual, and originality QC before human review.
---

# Shorts QC

Run deterministic `python3 -m engine.cli qc projects/<id>`, then inspect manually.

SOURCE: every factual claim has structured evidence; every `source_id` exists; canonical URL and retrieval status are coherent; no snippet-only or aggregator-only source is treated as high-confidence direct evidence; no unverified claim is stated as fact.
STORY: hook has payoff; no filler; understandable without cybersecurity expertise.
SCRIPT: natural English; duration estimate is plausible; no repetition.
VISUAL: every visual supports narration; no random stock footage.
ORIGINALITY: no copied creator script, reused video dependence, or mass-produced template variation.

Python writes `deterministic_qc` for schema, source provenance, structured evidence, claim traceability, state, and reference checks. Hermes writes `editorial_qc` for hook/payoff, clarity, repetition, filler, misleading implications, natural English, and originality risk. Keep `verification.canonical_tests` separate from `verification.ad_hoc_verification`; never report an ad-hoc project check as the canonical suite. Combine them into `final_status`: PASS, PASS_WITH_WARNINGS, or FAIL; use `PENDING_EDITORIAL_REVIEW` until the editorial layer is complete. FAIL cannot enter production. QC does not approve publishing; human review remains the final gate.
