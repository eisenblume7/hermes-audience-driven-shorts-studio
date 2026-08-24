from pathlib import Path
from typing import Any, Dict, List


def _scalar(value: str) -> Any:
    value = value.strip()
    if value in ("true", "false"):
        return value == "true"
    if value in ("null", "~"):
        return None
    if value.startswith("[") and value.endswith("]"):
        return [item.strip().strip("'\"") for item in value[1:-1].split(",") if item.strip()]
    try:
        return int(value)
    except ValueError:
        return value.strip("'\"")


def load_channel_config(path: Path = Path("config/channel.yaml")) -> Dict[str, Any]:
    """Read the small, dependency-free YAML subset used by channel.yaml."""
    result: Dict[str, Any] = {}
    section = None
    list_key = None
    for raw_line in path.read_text().splitlines():
        line = raw_line.split("#", 1)[0].rstrip()
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip())
        text = line.strip()
        if indent == 0 and text.endswith(":"):
            section = text[:-1]
            result[section] = {}
            list_key = None
        elif text.startswith("-") and section and list_key:
            result[section][list_key].append(_scalar(text[1:].strip()))
        elif ":" in text and section:
            key, value = text.split(":", 1)
            key, value = key.strip(), value.strip()
            if not value:
                result[section][key] = []
                list_key = key
            else:
                result[section][key] = _scalar(value)
                list_key = None
    return result
