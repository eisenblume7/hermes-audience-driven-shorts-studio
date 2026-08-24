"""Production plan persistence and deterministic orchestration."""

import json
from pathlib import Path
from typing import Any, Dict, Optional

from .asset_manager import collect_asset_requests, create_generated_fallback, initialize_production_dirs
from .alignment import align_narration
from .captions import build_caption_cues, write_ass
from .audio import mix_audio
from .editorial_qc import create_editorial_review
from .narration import generate_narration, probe_audio_duration
from .renderer import render_video
from .timing import align_scene_timing
from .timeline import build_scene_timeline
from .video_qc import technical_video_qc


def prepare_production_plan(project_path: Path, narration_source: Path, caption_style: str = "documentary", allow_generated_fallback: bool = False, visual_style: str = "cyber-documentary", alignment_path: Optional[Path] = None) -> Dict[str, Any]:
    initialize_production_dirs(project_path)
    script = (project_path / "script.md").read_text()
    storyboard = json.loads((project_path / "storyboard.json").read_text())
    previous_production = json.loads((project_path / "production.json").read_text()) if (project_path / "production.json").exists() else {}
    registered_assets = previous_production.get("assets", [])
    asset_requests = collect_asset_requests(project_path)
    unresolved = [request for request in asset_requests if not request["resolved"]]
    if unresolved and not allow_generated_fallback:
        raise ValueError("unresolved assets require human approval for original-graphic fallback")
    generated_assets = [create_generated_fallback(project_path, request["scene"], request["asset_query"]) for request in unresolved]
    all_assets = registered_assets + [asset for asset in generated_assets if asset.get("asset_id") not in {item.get("asset_id") for item in registered_assets}]
    production = {
        "project_id": json.loads((project_path / "project.json").read_text())["project_id"],
        "narration": {}, "timeline": [], "assets": [], "captions": {},
        "render": {"width": 1080, "height": 1920, "fps": 30},
        "asset_requests": asset_requests,
        "assets": all_assets,
    }
    narration_path = project_path / "audio" / "narration.wav"
    metadata = generate_narration(script, "user-recorded", "en-US", "natural", narration_path, narration_source)
    metadata["file"] = str(narration_path.relative_to(project_path))
    production["narration"] = metadata
    duration = probe_audio_duration(narration_path)
    mix_path = project_path / "audio" / "mix.wav"
    mix_audio(narration_path, mix_path)
    production["audio"] = {"mix": {"file": str(mix_path.relative_to(project_path)), "duration": probe_audio_duration(mix_path), "music": None, "sfx": None}}
    narration_text = " ".join(
        scene.get("narration", "") for scene in storyboard.get("scenes", [])
    )
    alignment = align_narration(narration_text, duration, alignment_path)
    words = alignment["words"]
    production["alignment"] = {"method": alignment["method"], "artifact": str(alignment_path) if alignment_path else None}
    cues = build_caption_cues(words, style=caption_style)
    captions_path = write_ass(cues, project_path / "captions" / "captions.ass", style=caption_style)
    production["captions"] = {"file": str(captions_path.relative_to(project_path)), "style": caption_style, "cue_count": len(cues)}
    scene_timing = align_scene_timing(storyboard.get("scenes", []), words)
    production["scene_timing"] = scene_timing
    production["timeline"] = build_scene_timeline(storyboard.get("scenes", []), scene_timing, all_assets, visual_style)
    production["visual_style"] = visual_style
    production["word_timestamps"] = words
    (project_path / "production.json").write_text(json.dumps(production, indent=2) + "\n")
    return production


def render_production(project_path: Path) -> Dict[str, Any]:
    production = json.loads((project_path / "production.json").read_text())
    narration = project_path / production.get("audio", {}).get("mix", {}).get("file", production["narration"]["file"])
    captions = project_path / production["captions"]["file"]
    output = project_path / "renders" / "final.mp4"
    rendered = render_video(
        project_path,
        narration,
        captions,
        output,
        production["narration"]["duration"],
        production["render"]["fps"],
        production.get("timeline", []),
        production.get("assets", []),
    )
    qc = technical_video_qc(
        rendered,
        production["render"]["width"],
        production["render"]["height"],
        captions,
        project_path / "production.json",
    )
    production["technical_video_qc"] = qc
    production["render"]["output"] = str(rendered.relative_to(project_path))
    editorial_review = create_editorial_review(project_path)
    production["editorial_video_qc"] = {"status": editorial_review["status"], "artifact": "editorial_video_qc.json"}
    (project_path / "production.json").write_text(json.dumps(production, indent=2) + "\n")
    return {"output": str(rendered), "technical_video_qc": qc, "editorial_video_qc": editorial_review}


def run_production(project_path: Path, narration_source: Path, caption_style: str = "documentary", allow_generated_fallback: bool = False, visual_style: str = "cyber-documentary", alignment_path: Optional[Path] = None) -> Dict[str, Any]:
    from ..project_manager import transition_project

    metadata = json.loads((project_path / "project.json").read_text())
    if metadata.get("status") != "READY_FOR_PRODUCTION":
        raise ValueError("production requires READY_FOR_PRODUCTION and human approval")
    transition_project(project_path, "ASSET_RESOLUTION")
    plan = prepare_production_plan(project_path, narration_source, caption_style, allow_generated_fallback, visual_style, alignment_path)
    for status in ("NARRATION", "TIMING", "COMPOSITING", "RENDERING"):
        transition_project(project_path, status)
    result = render_production(project_path)
    transition_project(project_path, "VIDEO_QC")
    if result["technical_video_qc"]["status"] == "PASS":
        transition_project(project_path, "READY_FOR_REVIEW")
    else:
        transition_project(project_path, "REVISION_REQUIRED")
    return {"plan": plan, **result}
