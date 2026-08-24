"""Narration interfaces. No provider is silently selected or fabricated."""

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, Optional, Union


def probe_audio_duration(audio_path: Path) -> float:
    result = subprocess.run([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(audio_path)
    ], check=True, capture_output=True, text=True)
    duration = float(result.stdout.strip())
    if duration <= 0:
        raise ValueError("narration duration must be positive")
    return duration


def generate_narration(
    script: str,
    voice: Union[str, Path],
    language: str,
    pacing: str,
    output_path: Path,
    audio_source: Optional[Path] = None,
) -> Dict[str, Any]:
    """Copy user-recorded narration now; provider adapters can implement TTS later."""
    if audio_source is None:
        raise NotImplementedError("No TTS provider is configured; provide user-recorded audio_source")
    source = Path(audio_source)
    if not source.exists():
        raise FileNotFoundError(source)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, output_path)
    duration = probe_audio_duration(output_path)
    metadata = {
        "file": str(output_path), "voice_type": "user_recorded", "voice": str(voice),
        "language": language, "pacing": pacing, "duration": duration,
        "script_chars": len(script),
    }
    return metadata


def write_narration_metadata(project_path: Path, metadata: Dict[str, Any]) -> None:
    path = project_path / "production.json"
    production = json.loads(path.read_text()) if path.exists() else {}
    production["narration"] = metadata
    path.write_text(json.dumps(production, indent=2) + "\n")
