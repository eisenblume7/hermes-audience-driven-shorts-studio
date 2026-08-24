---
name: shorts-research
description: Research English YouTube Shorts topics with source-first evidence and no fabricated claims.
---

# Shorts Research

Input: one topic. Read `config/channel.yaml`; audience and niche are configuration, not assumptions.

1. Search primary sources first, then government/regulator publications, company/security advisories, established news organizations, and reputable security research.
2. Record source provenance in `sources.json` with `id`, discovery URL, `canonical_url`, discovery_method, retrieval_status, `is_aggregator`, `content_verified`, and retrieved_at. A search result, RSS item, or aggregator is provenance, not automatically evidence.
3. Attempt canonical URL resolution and retrieve the publisher content. Record `snippet_only`, `aggregator_only`, `inaccessible`, or `not_found` when direct content is unavailable; never upgrade these to retrieved by inference.
4. Write `research.md` under the project and separate sections into `CONFIRMED FACT`, `CONTEXT`, `CLAIM`, `UNVERIFIED`, and `CONFLICTING INFORMATION`. Show a source/claim summary and downgrade warnings.
5. Never use a social post as the sole evidence for a factual claim. Never fill missing facts, dates, quotes, or citations from inference.
6. Move the project from DISCOVERY to RESEARCHING before work and to FACT_CHECK only after the research artifact exists. Do not skip gates.

Output is research.md plus sources.json. Human editorial review remains required.
