from dataclasses import dataclass
from typing import Dict, List, Optional

STATUSES = (
    "DISCOVERY", "RESEARCHING", "FACT_CHECK", "ANGLE_REVIEW", "HOOK_REVIEW", "SCRIPTING",
    "SCRIPT_REVIEW", "STORYBOARD", "READY_FOR_PRODUCTION", "ASSET_RESOLUTION", "NARRATION", "TIMING",
    "COMPOSITING", "RENDERING", "VIDEO_QC", "QC", "READY_FOR_REVIEW", "REVISION_REQUIRED", "APPROVED", "REJECTED",
)
CLAIM_STATUSES = ("verified", "partially_verified", "conflicting", "unverified")
QC_STATUSES = ("PASS", "PASS_WITH_WARNINGS", "FAIL")
EDITORIAL_QC_STATUSES = ("PENDING", "PASS", "PASS_WITH_WARNINGS", "FAIL")

@dataclass(frozen=True)
class Project:
    project_id: str
    path: object
    topic: str
    status: str

@dataclass(frozen=True)
class Claim:
    claim_id: str
    claim: str
    status: str
    evidence: List[str]
    confidence: str
    presented_as_fact: bool = True

@dataclass(frozen=True)
class Source:
    title: str
    url: str
    publisher: str
    published_at: str
    source_type: str
    retrieved_at: str
