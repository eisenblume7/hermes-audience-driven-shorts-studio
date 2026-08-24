"""Optional Remotion compositor integration."""

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, Optional


def remotion_binary() -> Optional[Path]:
    candidate = Path(__file__).parent.parent / "remotion" / "node_modules" / ".bin" / "remotion"
    return candidate if candidate.exists() else None


def remotion_available() -> bool:
    return remotion_binary() is not None and shutil.which("node") is not None


def render_with_remotion(project_path: Path, production: Dict[str, Any], output: Path) -> Path:
    binary = remotion_binary()
    if binary is None:
        raise RuntimeError("Remotion dependencies are not installed under engine/remotion/node_modules")
    props_path = project_path / "production.remotion.json"
    props_path.write_text(json.dumps({
        "timeline": production.get("timeline", []),
        "duration": production.get("narration", {}).get("duration", 0),
        "style": production.get("visual_style", "cyber-documentary"),
    }, indent=2) + "\n")
    command = [str(binary), "render", "src/index.tsx", "ShortsVideo", str(output), "--props", str(props_path)]
    result = subprocess.run(command, cwd=binary.parent.parent.parent, capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(f"Remotion render failed ({result.returncode}): {result.stderr[-4000:]}")
    return output
