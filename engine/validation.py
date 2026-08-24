import json
import re
from pathlib import Path
from typing import Any, Dict, List

from .config import load_channel_config
from .evidence import validate_source_integrity
from .schemas import CLAIM_STATUSES, EDITORIAL_QC_STATUSES


def _read_json(path: Path, fallback: Any) -> Any:
    try:
        return json.loads(path.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return fallback


def _editorial_result(path: Path) -> Dict[str, Any]:
    existing = _read_json(path / "qc.json", {})
    result = existing.get("editorial_qc", {}) if isinstance(existing, dict) else {}
    status = result.get("status", "PENDING")
    if status not in EDITORIAL_QC_STATUSES:
        return {"status": "PENDING", "issues": [], "warnings": ["Editorial QC status was invalid and was reset to PENDING."]}
    return {
        "status": status,
        "issues": result.get("issues", []),
        "warnings": result.get("warnings", []),
    }


def _final_status(deterministic_status: str, editorial_status: str) -> str:
    if deterministic_status == "FAIL" or editorial_status == "FAIL":
        return "FAIL"
    if editorial_status == "PENDING":
        return "PENDING_EDITORIAL_REVIEW"
    if deterministic_status == "PASS_WITH_WARNINGS" or editorial_status == "PASS_WITH_WARNINGS":
        return "PASS_WITH_WARNINGS"
    return "PASS"


def validate_project(path: Path) -> Dict[str, Any]:
    issues: List[str] = []
    warnings: List[str] = []
    sources = _read_json(path / "sources.json", [])
    ideas = _read_json(path / "ideas.json", {})
    metadata = _read_json(path / "project.json", {})
    config = load_channel_config()
    if config.get("editorial", {}).get("require_sources") and not sources:
        issues.append("No sources have been entered; research cannot pass source QC.")
    source_integrity_issues, source_integrity_warnings = validate_source_integrity(sources, ideas.get("claims", []))
    issues.extend(source_integrity_issues)
    warnings.extend(source_integrity_warnings)
    for index, source in enumerate(sources):
        if source.get("url", "").startswith("https://example.com"):
            issues.append(f"Source {index + 1} uses a placeholder URL; fabricated citations are not allowed.")
    claims = ideas.get("claims", [])
    for claim in claims:
        status = claim.get("status")
        if status not in CLAIM_STATUSES:
            issues.append(f"{claim.get('id', 'claim')} has invalid status.")
        if config.get("editorial", {}).get("allow_unverified_claims") is False and claim.get("presented_as_fact", True) and status == "unverified":
            issues.append(f"{claim.get('id', 'claim')} is unverified but presented as fact.")
        if status in ("verified", "partially_verified") and not claim.get("evidence"):
            issues.append(f"{claim.get('id', 'claim')} has no evidence.")

    script = (path / "script.md").read_text() if (path / "script.md").exists() else ""
    for claim_id in re.findall(r"\[CLAIM:([^\]]+)\]", script):
        claim = next((item for item in claims if item.get("id") == claim_id), None)
        if not claim:
            issues.append(f"Script references missing {claim_id}.")
        elif claim.get("status") != "verified":
            issues.append(f"Script uses {claim_id}, which is not verified.")
    storyboard = _read_json(path / "storyboard.json", {})
    for scene in storyboard.get("scenes", []):
        if not scene.get("visual_purpose"):
            issues.append(f"{scene.get('id', 'scene')} has no visual purpose.")
        if not scene.get("narration"):
            issues.append(f"{scene.get('id', 'scene')} has no narration.")
    if metadata.get("status") == "APPROVED" and metadata.get("human_approval", {}).get("publishing"):
        issues.append("Publishing approval is not a V0.1 operation.")
    if not claims:
        issues.append("No claims have been entered; fact check cannot pass.")
    deterministic_status = "FAIL" if issues else ("PASS_WITH_WARNINGS" if warnings else "PASS")
    editorial_qc = _editorial_result(path)
    final_status = _final_status(deterministic_status, editorial_qc["status"])
    deterministic_qc = {"status": deterministic_status, "issues": issues, "warnings": warnings}
    return {
        "deterministic_qc": deterministic_qc,
        "editorial_qc": editorial_qc,
        "final_status": final_status,
        "status": final_status,
        "issues": issues,
        "warnings": warnings,
    }


def write_qc(path: Path) -> Dict[str, Any]:
    report = validate_project(path)
    existing = _read_json(path / "qc.json", {})
    report["verification"] = existing.get("verification", {
        "canonical_tests": {"run": False, "passed": 0, "failed": 0},
        "ad_hoc_verification": {"run": False, "status": "NOT_RUN"},
    })
    (path / "qc.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


def write_verification_metadata(path: Path, canonical_tests: Dict[str, Any], ad_hoc_verification: Dict[str, Any]) -> Dict[str, Any]:
    current = _read_json(path / "qc.json", {})
    current["verification"] = {
        "canonical_tests": canonical_tests,
        "ad_hoc_verification": ad_hoc_verification,
    }
    (path / "qc.json").write_text(json.dumps(current, indent=2) + "\n")
    return current


def write_editorial_qc(path: Path, status: str, issues: List[Dict[str, Any]], warnings: List[Dict[str, Any]]) -> Dict[str, Any]:
    if status not in EDITORIAL_QC_STATUSES or status == "PENDING":
        raise ValueError("editorial QC status must be PASS, PASS_WITH_WARNINGS, or FAIL")
    current = validate_project(path)
    current["editorial_qc"] = {"status": status, "issues": issues, "warnings": warnings}
    current["final_status"] = _final_status(current["deterministic_qc"]["status"], status)
    current["status"] = current["final_status"]
    (path / "qc.json").write_text(json.dumps(current, indent=2) + "\n")
    return current
