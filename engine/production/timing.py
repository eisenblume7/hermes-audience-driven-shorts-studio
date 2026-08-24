"""Deterministic word and scene timing from actual narration duration."""

import re
from typing import Any, Dict, List

WORD_RE = re.compile(r"\S+")


def build_word_timestamps(text: str, duration: float) -> List[Dict[str, Any]]:
    if duration <= 0:
        raise ValueError("duration must be positive")
    matches = list(WORD_RE.finditer(text))
    if not matches:
        return []
    weights = [max(1, len(match.group(0).strip(".,!?;:"))) for match in matches]
    total = sum(weights)
    cursor = 0.0
    words = []
    for index, match in enumerate(matches):
        end = duration if index == len(matches) - 1 else cursor + duration * weights[index] / total
        words.append({"word": match.group(0), "start": round(cursor, 3), "end": round(end, 3)})
        cursor = end
    return words


def align_scene_timing(scenes: List[Dict[str, Any]], words: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    if not scenes:
        return []
    result = []
    cursor = 0
    total_words = max(1, len(words))
    for scene in scenes:
        scene_words = list(WORD_RE.finditer(scene.get("narration", "")))
        count = len(scene_words)
        start_index = cursor
        end_index = min(total_words, cursor + count)
        if count and start_index < len(words):
            start = words[start_index]["start"]
            end = words[max(start_index, end_index - 1)]["end"]
        elif words:
            start = words[0]["start"]
            end = words[-1]["end"]
        else:
            start = float(scene.get("start_estimate", 0))
            end = float(scene.get("end_estimate", start))
        updated = dict(scene)
        updated["start"] = round(start, 3)
        updated["end"] = round(end, 3)
        updated.pop("start_estimate", None)
        updated.pop("end_estimate", None)
        result.append(updated)
        cursor = end_index
    return result
