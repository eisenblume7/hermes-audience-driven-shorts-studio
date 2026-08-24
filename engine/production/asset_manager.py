"""Asset discovery and provenance management."""

import json
from pathlib import Path
from typing import Any, Dict, List

from PIL import Image, ImageDraw

PRODUCTION_DIRS = ("assets/source", "assets/generated", "assets/processed", "audio", "captions", "renders")


def initialize_production_dirs(project_path: Path) -> None:
    for relative in PRODUCTION_DIRS:
        (project_path / relative).mkdir(parents=True, exist_ok=True)


def collect_asset_requests(project_path: Path) -> List[Dict[str, Any]]:
    storyboard = json.loads((project_path / "storyboard.json").read_text())
    requests = []
    for scene in storyboard.get("scenes", []):
        if scene.get("asset_required"):
            requests.append({
                "scene": scene.get("id"),
                "asset_required": True,
                "asset_query": scene.get("asset_query", ""),
                "visual_purpose": scene.get("visual_purpose", ""),
                "resolved": bool(scene.get("asset")),
            })
    return requests


def register_asset(project_path: Path, asset: Dict[str, Any]) -> Dict[str, Any]:
    required = ("asset_id", "file", "origin", "license", "usage", "verified")
    missing = [field for field in required if field not in asset]
    if missing:
        raise ValueError(f"asset provenance missing: {', '.join(missing)}")
    if not asset["origin"] or not asset["license"] or not asset["verified"]:
        raise ValueError("external assets require non-empty origin, license, and verified=true")
    relative = Path(asset["file"])
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("asset file must be a project-relative path")
    file_path = project_path / relative
    if not file_path.exists():
        raise ValueError(f"asset file does not exist: {asset['file']}")
    production_path = project_path / "production.json"
    production = json.loads(production_path.read_text()) if production_path.exists() else {}
    assets = production.setdefault("assets", [])
    if any(item.get("asset_id") == asset["asset_id"] for item in assets):
        raise ValueError(f"duplicate asset_id: {asset['asset_id']}")
    assets.append(asset)
    production_path.write_text(json.dumps(production, indent=2) + "\n")
    return asset


def create_generated_fallback(project_path: Path, scene: str, query: str) -> Dict[str, Any]:
    """Create a clearly original placeholder graphic, never a silent stock substitute."""
    production_path = project_path / "production.json"
    if production_path.exists():
        existing = json.loads(production_path.read_text()).get("assets", [])
        for asset in existing:
            if asset.get("asset_id") == f"{scene}-GEN" and (project_path / asset.get("file", "")).exists():
                return asset
    relative = Path("assets/generated") / f"{scene.lower()}-fallback.png"
    destination = project_path / relative
    destination.parent.mkdir(parents=True, exist_ok=True)
    image = Image.new("RGB", (1080, 1920), (16, 24, 48))
    draw = ImageDraw.Draw(image)
    draw.text((80, 820), "ORIGINAL GRAPHIC", fill=(255, 255, 255))
    draw.text((80, 900), query[:80], fill=(120, 220, 255))
    image.save(destination)
    return register_asset(project_path, {
        "asset_id": f"{scene}-GEN",
        "file": str(relative),
        "origin": "Hermes-generated original graphic",
        "license": "original_generated",
        "attribution_required": False,
        "source_url": "",
        "usage": scene,
        "verified": True,
    })
