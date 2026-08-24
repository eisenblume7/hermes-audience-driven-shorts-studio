"""Pluggable narration alignment interface with deterministic fallback."""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from .timing import build_word_timestamps


def load_word_alignment(path: Path, expected_words: Optional[int] = None) -> List[Dict[str, Any]]:
    data = json.loads(path.read_text())
    words = data.get("words", data) if isinstance(data, (dict, list)) else []
    if not isinstance(words, list) or not words:
        raise ValueError("alignment artifact must contain a non-empty words list")
    normalized = []
    for item in words:
        if not isinstance(item, dict) or not item.get("word"):
            raise ValueError("alignment word entries require word/start/end")
        start = float(item["start"])
        end = float(item["end"])
        if start < 0 or end <= start:
            raise ValueError("alignment timestamps must be positive and ordered")
        normalized.append({"word": str(item["word"]), "start": round(start, 3), "end": round(end, 3)})
    if expected_words is not None and len(normalized) != expected_words:
        raise ValueError(f"alignment word count {len(normalized)} does not match narration word count {expected_words}")
    return normalized


def align_narration(text: str, duration: float, alignment_path: Optional[Path] = None) -> Dict[str, Any]:
    expected_words = len(text.split())
    if alignment_path is not None:
        return {"method": "external", "words": load_word_alignment(alignment_path, expected_words)}
    return {"method": "deterministic_fallback", "words": build_word_timestamps(text, duration)}
