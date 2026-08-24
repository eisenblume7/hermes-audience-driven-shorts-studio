import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict

from .config import load_channel_config
from .schemas import Project, STATUSES

REQUIRED_FILES = ("project.json", "sources.json", "research.md", "ideas.json", "script.md", "storyboard.json", "edit-plan.json", "qc.json")
TRANSITIONS = {
    "DISCOVERY": {"RESEARCHING", "REJECTED"},
    "RESEARCHING": {"FACT_CHECK", "REJECTED"},
    "FACT_CHECK": {"ANGLE_REVIEW", "REJECTED"},
    "ANGLE_REVIEW": {"HOOK_REVIEW", "REJECTED"},
    "HOOK_REVIEW": {"SCRIPTING", "REJECTED"},
    "SCRIPTING": {"SCRIPT_REVIEW", "REJECTED"},
    "SCRIPT_REVIEW": {"STORYBOARD", "REJECTED"},
    "STORYBOARD": {"READY_FOR_PRODUCTION", "REJECTED"},
    "READY_FOR_PRODUCTION": {"ASSET_RESOLUTION", "QC", "REJECTED"},
    "ASSET_RESOLUTION": {"NARRATION", "REVISION_REQUIRED", "REJECTED"},
    "NARRATION": {"TIMING", "REVISION_REQUIRED", "REJECTED"},
    "TIMING": {"COMPOSITING", "REVISION_REQUIRED", "REJECTED"},
    "COMPOSITING": {"RENDERING", "REVISION_REQUIRED", "REJECTED"},
    "RENDERING": {"VIDEO_QC", "REVISION_REQUIRED", "REJECTED"},
    "VIDEO_QC": {"READY_FOR_REVIEW", "REVISION_REQUIRED", "REJECTED"},
    "QC": {"READY_FOR_REVIEW", "REJECTED"},
    "READY_FOR_REVIEW": {"APPROVED", "REVISION_REQUIRED", "REJECTED"},
    "REVISION_REQUIRED": {"ASSET_RESOLUTION", "NARRATION", "COMPOSITING", "RENDERING", "REJECTED"},
    "APPROVED": set(), "REJECTED": set(),
}

def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-") or "topic"

def _next_id(root: Path) -> str:
    ids = [int(match.group(1)) for path in root.glob("*-*") if (match := re.match(r"(\d{4})-", path.name))]
    return f"{max(ids, default=0) + 1:04d}"

def create_project(topic: str, root: Path = Path("projects")) -> Project:
    topic = topic.strip()
    if not topic:
        raise ValueError("topic must not be empty")
    root.mkdir(parents=True, exist_ok=True)
    channel_config = load_channel_config()
    project_id = f"{_next_id(root)}-{_slug(topic)}"
    path = root / project_id
    path.mkdir()
    (path / "output").mkdir()
    now = datetime.now(timezone.utc).isoformat()
    metadata = {
        "project_id": project_id, "topic": topic, "category": None, "angle": None, "angle_id": None,
        "hook": None, "hook_id": None, "hook_type": None, "duration": None, "word_count": None,
        "visual_style": "", "published_at": None, "youtube_video_id": None,
        "status": "DISCOVERY", "created_at": now, "updated_at": now,
        "channel": channel_config,
        "human_approval": {"angle": False, "hook": False, "script": False, "publishing": False},
    }
    (path / "project.json").write_text(json.dumps(metadata, indent=2) + "\n")
    (path / "sources.json").write_text("[]\n")
    (path / "research.md").write_text(f"# Research: {topic}\n\nResearch has not been completed. No claims are approved.\n")
    (path / "ideas.json").write_text(json.dumps({"angles": [], "hooks": [], "claims": []}, indent=2) + "\n")
    (path / "script.md").write_text("# Script\n\nNo human-approved angle or hook yet.\n")
    (path / "storyboard.json").write_text(json.dumps({"scenes": []}, indent=2) + "\n")
    (path / "edit-plan.json").write_text(json.dumps({"timeline": []}, indent=2) + "\n")
    (path / "qc.json").write_text(json.dumps({
        "deterministic_qc": {"status": "FAIL", "issues": ["QC has not run."], "warnings": []},
        "editorial_qc": {"status": "PENDING", "issues": [], "warnings": []},
        "final_status": "FAIL",
        "status": "FAIL"
    }, indent=2) + "\n")
    return Project(project_id, path, topic, "DISCOVERY")

def transition_project(path: Path, target: str) -> Project:
    data = json.loads((path / "project.json").read_text())
    current = data["status"]
    if target not in STATUSES:
        raise ValueError(f"unknown status: {target}")
    if target not in TRANSITIONS[current]:
        raise ValueError(f"invalid transition: {current} -> {target}; editorial gates cannot be skipped")
    data["status"] = target
    data["updated_at"] = datetime.now(timezone.utc).isoformat()
    (path / "project.json").write_text(json.dumps(data, indent=2) + "\n")
    return Project(data["project_id"], path, data["topic"], target)

def _load_metadata(path: Path):
    return json.loads((path / "project.json").read_text())

def _save_metadata(path: Path, data):
    data["updated_at"] = datetime.now(timezone.utc).isoformat()
    (path / "project.json").write_text(json.dumps(data, indent=2) + "\n")

def _load_ideas(path: Path):
    return json.loads((path / "ideas.json").read_text())

def select_angle(path: Path, angle_id: str) -> Project:
    data = _load_metadata(path)
    if data["status"] != "ANGLE_REVIEW":
        raise ValueError("an angle can only be selected during ANGLE_REVIEW")
    ideas = _load_ideas(path)
    angle = next((item for item in ideas.get("angles", []) if item.get("id") == angle_id), None)
    if angle is None:
        raise ValueError(f"unknown angle: {angle_id}")
    for item in ideas.get("angles", []):
        item["selected"] = item.get("id") == angle_id
    ideas["selected_angle_id"] = angle_id
    (path / "ideas.json").write_text(json.dumps(ideas, indent=2) + "\n")
    data["angle_id"] = angle_id
    data["angle"] = angle.get("title", angle.get("angle", angle_id))
    data["human_approval"]["angle"] = True
    data["status"] = "HOOK_REVIEW"
    _save_metadata(path, data)
    return Project(data["project_id"], path, data["topic"], data["status"])

def select_hook(path: Path, hook_id: str) -> Project:
    data = _load_metadata(path)
    if data["status"] != "HOOK_REVIEW":
        raise ValueError("a hook can only be selected during HOOK_REVIEW")
    ideas = _load_ideas(path)
    hook = next((item for item in ideas.get("hooks", []) if item.get("id") == hook_id), None)
    if hook is None:
        raise ValueError(f"unknown hook: {hook_id}")
    for item in ideas.get("hooks", []):
        item["selected"] = item.get("id") == hook_id
    ideas["selected_hook_id"] = hook_id
    (path / "ideas.json").write_text(json.dumps(ideas, indent=2) + "\n")
    data["hook_id"] = hook_id
    data["hook"] = hook.get("text", hook_id)
    data["hook_type"] = hook.get("type")
    data["human_approval"]["hook"] = True
    data["status"] = "SCRIPTING"
    _save_metadata(path, data)
    return Project(data["project_id"], path, data["topic"], data["status"])

def approve_script(path: Path) -> Project:
    data = _load_metadata(path)
    if data["status"] != "SCRIPT_REVIEW":
        raise ValueError("a script can only be approved during SCRIPT_REVIEW")
    data["human_approval"]["script"] = True
    data["status"] = "STORYBOARD"
    _save_metadata(path, data)
    return Project(data["project_id"], path, data["topic"], data["status"])

def record_script_decision(path: Path, decision: str) -> Project:
    data = _load_metadata(path)
    if data["status"] != "SCRIPT_REVIEW":
        raise ValueError("script decisions can only be recorded during SCRIPT_REVIEW")
    if decision not in {"revise", "regenerate"}:
        raise ValueError("decision must be revise or regenerate")
    data["last_script_decision"] = decision
    _save_metadata(path, data)
    return Project(data["project_id"], path, data["topic"], data["status"])
