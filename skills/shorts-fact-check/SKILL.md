---
name: shorts-fact-check
description: Verify every factual statement in a Shorts draft against explicit evidence.
---

# Shorts Fact Check

For every candidate statement, create an entry in `ideas.json` with structured evidence:
`{"id":"C01","claim":"...","status":"verified|partially_verified|conflicting|unverified","evidence":[{"source_id":"S01","support":"direct|partial|contextual|contradictory","evidence_type":"publisher_content","location":"paragraph/section","notes":""}],"confidence":"high|medium|low","presented_as_fact":true}`.

Rules:
- `verified` requires direct, retrieved publisher/primary/authoritative content. A snippet-only, aggregator-only, inaccessible, or not-found source can only support `partially_verified` unless another qualifying direct source exists.
- Every evidence item must reference an existing `source_id`; include the exact location where the evidence supports the claim.
- If sources disagree, use `conflicting` and preserve both direct and contradictory evidence. Never resolve conflicts by guessing.
- `partially_verified` and `conflicting` must be labeled carefully in the story and surfaced to the human.
- `unverified` must not be presented as fact; remove it or frame it explicitly as an unverified claim.
- Do not resolve conflicts by guessing.
- Check that every script `[CLAIM:C##]` annotation points to a verified claim.

Transition to ANGLE_REVIEW only after the claim/evidence mapping is complete and the human can inspect it. Angle and hook selection are separate gates.
