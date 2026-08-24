"""Safe-area-aware caption cues and ASS output."""

import html
from pathlib import Path
from typing import Any, Dict, List

STYLES = {
    "documentary": {"primary": "&H00FFFFFF", "outline": "&H00000000", "size": 64},
    "cyber": {"primary": "&H0000FFFF", "outline": "&H00000000", "size": 64},
    "minimal": {"primary": "&H00FFFFFF", "outline": "&H00000000", "size": 56},
    "high-energy": {"primary": "&H0000FFFF", "outline": "&H00000000", "size": 70},
}


def build_caption_cues(words: List[Dict[str, Any]], max_chars: int = 32, style: str = "documentary") -> List[Dict[str, Any]]:
    if style not in STYLES:
        raise ValueError(f"unknown caption style: {style}")
    cues = []
    current: List[Dict[str, Any]] = []
    chars = 0
    for word in words:
        addition = len(word["word"]) + (1 if current else 0)
        if current and chars + addition > max_chars:
            cues.append(_cue(current))
            current, chars = [], 0
        current.append(word)
        chars += len(word["word"]) + (1 if chars else 0)
    if current:
        cues.append(_cue(current))
    return cues


def _cue(words: List[Dict[str, Any]]) -> Dict[str, Any]:
    return {
        "start": words[0]["start"], "end": words[-1]["end"],
        "text": " ".join(word["word"] for word in words),
        "emphasis": [], "x": 540, "y": 1660,
    }


def _ass_time(seconds: float) -> str:
    centiseconds = int(round(seconds * 100))
    return f"{centiseconds // 360000}:{(centiseconds // 6000) % 60:02d}:{(centiseconds // 100) % 60:02d}.{centiseconds % 100:02d}"


def write_ass(cues: List[Dict[str, Any]], path: Path, style: str = "documentary") -> Path:
    config = STYLES.get(style)
    if config is None:
        raise ValueError(f"unknown caption style: {style}")
    lines = [
        "[Script Info]", "ScriptType: v4.00+", "PlayResX: 1080", "PlayResY: 1920", "",
        "[V4+ Styles]", "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: Default,Arial,{config['size']},{config['primary']},&H000000FF,{config['outline']},&H99000000,1,0,0,0,100,100,0,0,1,4,0,2,100,100,260,1", "",
        "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    for cue in cues:
        text = html.escape(cue["text"], quote=False).replace("&amp;", "&")
        lines.append(f"Dialogue: 0,{_ass_time(cue['start'])},{_ass_time(cue['end'])},Default,,0,0,0,,{text}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n")
    return path
