"""Source provenance and structured claim evidence rules for V0.1.2."""

from copy import deepcopy
import json
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple
from urllib.parse import urlparse

RETRIEVAL_STATUSES = (
    "retrieved", "redirected", "snippet_only", "aggregator_only", "inaccessible", "not_found"
)
SUPPORT_TYPES = ("direct", "partial", "contextual", "contradictory")
EVIDENCE_TYPES = (
    "primary_source", "publisher_content", "official_statement", "security_advisory",
    "secondary_reporting", "snippet", "aggregator"
)
WEAK_RETRIEVAL = {"snippet_only", "aggregator_only", "inaccessible", "not_found"}
DIRECT_EVIDENCE_TYPES = {"primary_source", "publisher_content", "official_statement", "security_advisory", "secondary_reporting"}


def source_id(source: Dict[str, Any], index: int) -> str:
    return str(source.get("id") or f"S{index + 1:02d}")


def _is_news_aggregator(url: str, source_type: str) -> bool:
    host = urlparse(url).netloc.lower()
    return "news.google." in host or "rss" in source_type.lower() or "aggregator" in source_type.lower()


def infer_retrieval_status(source: Dict[str, Any]) -> str:
    if source.get("retrieval_status") in RETRIEVAL_STATUSES:
        return source["retrieval_status"]
    if _is_news_aggregator(source.get("url", ""), source.get("source_type", "")):
        return "snippet_only"
    return "inaccessible"


def normalize_source(source: Dict[str, Any], index: int) -> Dict[str, Any]:
    result = deepcopy(source)
    result.setdefault("id", source_id(source, index))
    if "canonical_url" not in result:
        result["canonical_url"] = "" if _is_news_aggregator(result.get("url", ""), result.get("source_type", "")) else result.get("url", "")
    elif result.get("canonical_url") == result.get("url") and _is_news_aggregator(result.get("url", ""), result.get("source_type", "")):
        result["canonical_url"] = ""
    result.setdefault("discovery_method", "legacy_import")
    result.setdefault("retrieval_status", infer_retrieval_status(result))
    result.setdefault("is_aggregator", _is_news_aggregator(result.get("url", ""), result.get("source_type", "")))
    result.setdefault("content_verified", result["retrieval_status"] in {"retrieved", "redirected"})
    result.setdefault("notes", "")
    result["source_quality_score"] = source_quality_score(result)
    return result


def source_quality_score(source: Dict[str, Any]) -> int:
    """Return an editorial heuristic, not a factual reliability certification."""
    source_type = source.get("source_type", "").lower()
    status = source.get("retrieval_status", infer_retrieval_status(source))
    if status in {"snippet_only", "aggregator_only"} or source.get("is_aggregator"):
        return 1
    if "social" in source_type:
        return 0
    if any(term in source_type for term in ("primary", "official", "government", "regulator", "security_advisory")):
        return 5
    if any(term in source_type for term in ("specialist", "security_research")):
        return 4
    if any(term in source_type for term in ("major_news", "established_news", "reputable_news", "news")):
        return 4 if status in {"retrieved", "redirected"} else 1
    if "secondary" in source_type:
        return 3 if status in {"retrieved", "redirected"} else 1
    return 0 if status in WEAK_RETRIEVAL else 3


def _source_lookup(sources: Iterable[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    return {str(source["id"]): source for source in sources}


def _legacy_evidence(evidence: str, sources: List[Dict[str, Any]]) -> Dict[str, Any]:
    match = next((source for source in sources if evidence in {source.get("url"), source.get("canonical_url")}), None)
    source_ref = match["id"] if match else ""
    weak = not match or match.get("retrieval_status") in WEAK_RETRIEVAL or match.get("is_aggregator")
    return {
        "source_id": source_ref,
        "support": "partial" if weak else "direct",
        "evidence_type": "snippet" if weak else "publisher_content",
        "location": "legacy URL reference",
        "notes": "Migrated from legacy URL evidence; inspect exact passage before treating as direct support."
    }


def migrate_evidence_records(sources: List[Dict[str, Any]], claims: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    normalized_sources = [normalize_source(source, index) for index, source in enumerate(sources)]
    normalized_claims = deepcopy(claims)
    for claim in normalized_claims:
        evidence = claim.get("evidence", [])
        claim["evidence"] = [
            _legacy_evidence(item, normalized_sources) if isinstance(item, str) else deepcopy(item)
            for item in evidence
        ]
        has_direct = any(
            item.get("support") == "direct"
            and item.get("source_id") in _source_lookup(normalized_sources)
            and item.get("evidence_type") in DIRECT_EVIDENCE_TYPES
            and _source_lookup(normalized_sources)[item["source_id"]].get("retrieval_status") in {"retrieved", "redirected"}
            and _source_lookup(normalized_sources)[item["source_id"]].get("content_verified") is True
            for item in claim["evidence"] if isinstance(item, dict)
        )
        if claim.get("status") == "verified" and not has_direct:
            claim["status"] = "partially_verified"
            if claim.get("confidence") == "high":
                claim["confidence"] = "medium"
    return normalized_sources, normalized_claims


def validate_source_integrity(sources: List[Dict[str, Any]], claims: List[Dict[str, Any]]) -> Tuple[List[str], List[str]]:
    issues: List[str] = []
    warnings: List[str] = []
    normalized = [normalize_source(source, index) for index, source in enumerate(sources)]
    ids = [source["id"] for source in normalized]
    if len(ids) != len(set(ids)):
        issues.append("Source IDs must be unique.")
    lookup = _source_lookup(normalized)
    for source in normalized:
        status = source.get("retrieval_status")
        if status not in RETRIEVAL_STATUSES:
            issues.append(f"{source['id']} has invalid retrieval_status: {status}.")
        if not source.get("url"):
            issues.append(f"{source['id']} is missing url.")
        if not source.get("canonical_url"):
            if status in {"retrieved", "redirected"}:
                issues.append(f"{source['id']} is missing canonical_url.")
            else:
                warnings.append(f"{source['id']} has no resolved canonical publisher URL.")
        if status == "redirected" and source.get("canonical_url") == source.get("url"):
            issues.append(f"{source['id']} is redirected but canonical_url was not resolved.")
        if status in WEAK_RETRIEVAL and source.get("content_verified"):
            issues.append(f"{source['id']} cannot have content_verified=true with retrieval_status={status}.")
        if source.get("is_aggregator") and source.get("content_verified"):
            issues.append(f"{source['id']} is marked as aggregator but content_verified=true.")
    for claim in claims:
        evidence_items = claim.get("evidence", [])
        direct_valid = False
        direct_count = 0
        contradictory_count = 0
        for evidence in evidence_items:
            if not isinstance(evidence, dict):
                issues.append(f"{claim.get('id', 'claim')} uses legacy evidence; migrate evidence to source IDs.")
                continue
            source_ref = evidence.get("source_id")
            source = lookup.get(source_ref)
            if source is None:
                issues.append(f"{claim.get('id', 'claim')} evidence source_id does not exist: {source_ref}.")
                continue
            support = evidence.get("support")
            evidence_type = evidence.get("evidence_type")
            if support not in SUPPORT_TYPES:
                issues.append(f"{claim.get('id', 'claim')} has invalid evidence support: {support}.")
            if evidence_type not in EVIDENCE_TYPES:
                issues.append(f"{claim.get('id', 'claim')} has invalid evidence_type: {evidence_type}.")
            if support == "contradictory":
                contradictory_count += 1
            qualifies = (
                support == "direct"
                and evidence_type in DIRECT_EVIDENCE_TYPES
                and source.get("retrieval_status") in {"retrieved", "redirected"}
                and source.get("content_verified") is True
                and not source.get("is_aggregator")
            )
            if qualifies:
                direct_valid = True
                direct_count += 1
        if claim.get("status") == "verified" and not direct_valid:
            issues.append(f"{claim.get('id', 'claim')} is verified without qualifying retrieved direct evidence.")
        if claim.get("status") == "verified" and claim.get("confidence") == "high":
            quality = max((lookup[item.get("source_id")].get("source_quality_score", 0) for item in evidence_items if isinstance(item, dict) and item.get("source_id") in lookup and item.get("support") == "direct"), default=0)
            if quality < 3:
                issues.append(f"{claim.get('id', 'claim')} high confidence requires a qualifying source-quality score of at least 3.")
        if claim.get("status") == "conflicting" and contradictory_count == 0:
            issues.append(f"{claim.get('id', 'claim')} is conflicting but has no contradictory evidence.")
        if claim.get("status") == "unverified" and claim.get("presented_as_fact", True):
            issues.append(f"{claim.get('id', 'claim')} is unverified but presented as fact.")
        if claim.get("status") == "partially_verified":
            warnings.append(f"{claim.get('id', 'claim')} is only partially verified.")
    return issues, warnings


def migrate_project_evidence(path: Path) -> Dict[str, Any]:
    """Upgrade legacy URL evidence without inventing publisher retrieval."""
    sources_path = path / "sources.json"
    ideas_path = path / "ideas.json"
    sources = json.loads(sources_path.read_text())
    ideas = json.loads(ideas_path.read_text())
    original_claims = deepcopy(ideas.get("claims", []))
    migrated_sources, migrated_claims = migrate_evidence_records(sources, original_claims)
    ideas["claims"] = migrated_claims
    sources_path.write_text(json.dumps(migrated_sources, indent=2) + "\n")
    ideas_path.write_text(json.dumps(ideas, indent=2) + "\n")
    return {
        "sources": len(migrated_sources),
        "claims": len(migrated_claims),
        "downgraded_claims": sum(1 for before, after in zip(original_claims, migrated_claims) if before.get("status") != after.get("status")),
    }


def research_summary(sources: List[Dict[str, Any]], claims: List[Dict[str, Any]]) -> Dict[str, Any]:
    normalized = [normalize_source(source, index) for index, source in enumerate(sources)]
    direct = [source for source in normalized if source.get("retrieval_status") in {"retrieved", "redirected"} and not source.get("is_aggregator")]
    counts = {
        "sources_discovered": len(normalized),
        "direct_sources": len(direct),
        "primary_authoritative": sum(source_quality_score(source) == 5 for source in direct),
        "secondary_direct": sum(source_quality_score(source) in {3, 4} for source in direct),
        "snippet_only": sum(source.get("retrieval_status") == "snippet_only" for source in normalized),
        "aggregator_only": sum(source.get("retrieval_status") == "aggregator_only" for source in normalized),
        "inaccessible": sum(source.get("retrieval_status") in {"inaccessible", "not_found"} for source in normalized),
        "verified": sum(claim.get("status") == "verified" for claim in claims),
        "partially_verified": sum(claim.get("status") == "partially_verified" for claim in claims),
        "conflicting": sum(claim.get("status") == "conflicting" for claim in claims),
        "unverified": sum(claim.get("status") == "unverified" for claim in claims),
    }
    counts["excluded_from_factual_narration"] = sum(
        claim.get("status") != "verified" or not claim.get("presented_as_fact", True)
        for claim in claims
    )
    return counts
