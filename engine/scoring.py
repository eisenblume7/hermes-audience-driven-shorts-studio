DIMENSIONS = ("audience_accessibility", "hook_potential", "story_strength", "visual_potential", "international_relevance", "source_strength")

def score_angle(scores):
    missing = [name for name in DIMENSIONS if name not in scores]
    if missing:
        raise ValueError(f"missing score dimensions: {', '.join(missing)}")
    invalid = {name: value for name, value in scores.items() if name in DIMENSIONS and (not isinstance(value, (int, float)) or not 0 <= value <= 10)}
    if invalid:
        raise ValueError("each score must be a number from 0 to 10")
    return {"scores": {name: scores[name] for name in DIMENSIONS}, "total": sum(scores[name] for name in DIMENSIONS)}
