"""FFprobe/FFmpeg-based technical video QC."""

import json
import re
import subprocess
from pathlib import Path
from typing import Any, Dict, Optional


def technical_video_qc(
    video: Path,
    expected_width: int = 1080,
    expected_height: int = 1920,
    captions: Optional[Path] = None,
    production: Optional[Path] = None,
) -> Dict[str, Any]:
    issues = []
    warnings = []
    if not video.exists() or video.stat().st_size == 0:
        return {"status": "FAIL", "issues": ["rendered video is missing or empty"], "warnings": warnings}
    try:
        result = subprocess.run([
            "ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(video)
        ], check=True, capture_output=True, text=True)
        data = json.loads(result.stdout)
    except (subprocess.CalledProcessError, json.JSONDecodeError) as exc:
        return {"status": "FAIL", "issues": [f"video does not decode: {exc}"], "warnings": warnings}
    streams = data.get("streams", [])
    video_stream = next((stream for stream in streams if stream.get("codec_type") == "video"), None)
    audio_stream = next((stream for stream in streams if stream.get("codec_type") == "audio"), None)
    if video_stream is None:
        issues.append("video stream is missing")
    else:
        if video_stream.get("width") != expected_width or video_stream.get("height") != expected_height:
            issues.append(f"resolution is {video_stream.get('width')}x{video_stream.get('height')}, expected {expected_width}x{expected_height}")
    if audio_stream is None:
        issues.append("audio stream is missing")
    elif float(audio_stream.get("duration", 0) or 0) <= 0:
        issues.append("audio stream duration is not positive")
    duration = float(data.get("format", {}).get("duration", 0) or 0)
    if duration <= 0:
        issues.append("duration is not positive")
    if captions is not None and (not captions.exists() or "Dialogue:" not in captions.read_text()):
        issues.append("caption artifact is missing or contains no cues")
    if production is not None and production.exists():
        plan = json.loads(production.read_text())
        for asset in plan.get("assets", []):
            if not (production.parent / asset.get("file", "")).exists():
                issues.append(f"missing production asset: {asset.get('file')}")
    try:
        audio_check = subprocess.run([
            "ffmpeg", "-v", "error", "-i", str(video), "-af", "volumedetect", "-f", "null", "-"
        ], capture_output=True, text=True)
        combined = audio_check.stderr
        mean_match = re.search(r"mean_volume:\s+(-?inf|[-+]?\d+(?:\.\d+)?) dB", combined)
        max_match = re.search(r"max_volume:\s+(-?inf|[-+]?\d+(?:\.\d+)?) dB", combined)
        if mean_match and mean_match.group(1) == "-inf":
            issues.append("audio is silent")
        if max_match and max_match.group(1) != "-inf" and float(max_match.group(1)) >= 0:
            warnings.append("audio may clip at or above 0 dB")
    except OSError as exc:
        warnings.append(f"audio level check unavailable: {exc}")
    return {
        "status": "FAIL" if issues else ("PASS_WITH_WARNINGS" if warnings else "PASS"),
        "issues": issues,
        "warnings": warnings,
        "duration": duration,
        "resolution": {"width": video_stream.get("width") if video_stream else None, "height": video_stream.get("height") if video_stream else None},
        "has_audio": audio_stream is not None,
        "has_video": video_stream is not None,
    }
