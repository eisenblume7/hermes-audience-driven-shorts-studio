"""Declarative scene timeline derived from storyboard and edit-plan artifacts."""

from typing import Any, Dict, List, Optional


VISUAL_LAYER_MAP = (
    ("map", "map"),
    ("interface", "ui_reconstruction"),
    ("ui", "ui_reconstruction"),
    ("diagram", "diagram"),
    ("motion graphic", "graphic"),
    ("source-card", "source_citation"),
    ("checklist", "checklist"),
    ("kinetic typography", "kinetic_text"),
)


def _visual_layer(visual_type: str) -> str:
    lowered = visual_type.lower()
    for needle, layer in VISUAL_LAYER_MAP:
        if needle in lowered:
            return layer
    return "reconstruction" if visual_type else "graphic"


def _camera(motion: str) -> Dict[str, Any]:
    lowered = motion.lower()
    if "push" in lowered or "zoom" in lowered:
        return {"type": "push_in", "intensity": 0.05}
    if "scan" in lowered or "pan" in lowered:
        return {"type": "pan", "intensity": 0.04}
    if "flicker" in lowered or "glitch" in lowered:
        return {"type": "glitch", "intensity": 0.03}
    return {"type": "static", "intensity": 0.0}


def build_scene_timeline(
    scenes: List[Dict[str, Any]],
    scene_timing: List[Dict[str, Any]],
    assets: Optional[List[Dict[str, Any]]] = None,
    style: str = "documentary",
) -> List[Dict[str, Any]]:
    """Build deterministic composition instructions; never renders or invents evidence."""
    assets_by_usage = {asset.get("usage"): asset for asset in (assets or [])}
    timing_by_id = {scene.get("id"): scene for scene in scene_timing}
    timeline: List[Dict[str, Any]] = []
    previous_end = 0.0
    for scene in scenes:
        scene_id = scene.get("id", "")
        timed = timing_by_id.get(scene_id, scene)
        start = float(timed.get("start", timed.get("start_estimate", previous_end)))
        end = float(timed.get("end", timed.get("end_estimate", start)))
        if end < start:
            raise ValueError(f"scene {scene_id} ends before it starts")
        layer_name = _visual_layer(scene.get("visual_type", ""))
        asset = assets_by_usage.get(scene_id)
        composition: List[Dict[str, Any]] = [
            {"type": "background", "template": style},
            {"type": layer_name, "template": scene.get("visual_type", "graphic"), "description": scene.get("visual_description", "")},
        ]
        if asset:
            composition[1]["asset"] = asset.get("asset_id")
        if scene.get("on_screen_text") or scene.get("narration"):
            composition.append({"type": "caption", "text": scene.get("on_screen_text", "")})
        if scene.get("source_reference"):
            composition.append({"type": "source_citation", "source_ids": scene["source_reference"]})
        timeline.append({
            "scene": scene_id,
            "start": round(start, 3),
            "end": round(end, 3),
            "composition": composition,
            "camera": _camera(scene.get("motion", "")),
            "transition": scene.get("transition", "hard cut"),
            "narration": scene.get("narration", ""),
        })
        previous_end = end
    return timeline
