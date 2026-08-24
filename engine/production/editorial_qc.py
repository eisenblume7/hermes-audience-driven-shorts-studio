"""Rendered-video review artifacts for Hermes vision/editorial QC."""

import json
import subprocess
from pathlib import Path
from typing import Any, Dict, List


def _duration(video: Path) -> float:
    result = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(video)], check=True, capture_output=True, text=True)
    return float(result.stdout.strip())


def extract_review_frames(video: Path, destination: Path, count: int = 6) -> List[Path]:
    if not video.exists():
        raise ValueError("rendered video does not exist")
    duration = _duration(video)
    destination.mkdir(parents=True, exist_ok=True)
    frames = []
    for index in range(count):
        timestamp = 0 if count == 1 else duration * index / (count - 1)
        frame = destination / f"review-{index:02d}.png"
        subprocess.run(["ffmpeg", "-y", "-ss", f"{timestamp:.3f}", "-i", str(video), "-frames:v", "1", "-vf", "scale=270:-1", str(frame)], check=True, capture_output=True)
        frames.append(frame)
    return frames


def create_editorial_review(project_path: Path, count: int = 6) -> Dict[str, Any]:
    production_path = project_path / "production.json"
    production = json.loads(production_path.read_text())
    video = project_path / production.get("render", {}).get("output", "renders/final.mp4")
    frames = extract_review_frames(video, project_path / "renders" / "review", count)
    timeline = production.get("timeline", [])
    duration = float(production.get("narration", {}).get("duration", 0) or 0)
    issues = []
    warnings = []
    if not timeline:
        issues.append("rendered video has no declarative scene timeline")
    if timeline and float(timeline[-1].get("end", 0)) < duration * 0.98:
        warnings.append("scene timeline does not cover the full narration duration")
    report = {
        "status": "PENDING_HERMES_VISION",
        "video": str(video.relative_to(project_path)),
        "frames": [str(frame.relative_to(project_path)) for frame in frames],
        "issues": issues,
        "warnings": warnings,
        "checks_required": [
            "caption visibility and safe-area overlap",
            "scene pacing and empty holds",
            "visual/narration alignment",
            "reconstruction labeling",
            "factual wording preservation",
            "payoff clarity",
        ],
        "vision_review": {"status": "PENDING", "notes": []},
    }
    (project_path / "editorial_video_qc.json").write_text(json.dumps(report, indent=2) + "\n")
    return report
