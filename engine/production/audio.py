"""Narration-priority audio mixing."""

import subprocess
from pathlib import Path
from typing import Optional


def mix_audio(narration: Path, output: Path, music: Optional[Path] = None, sfx: Optional[Path] = None) -> Path:
    output.parent.mkdir(parents=True, exist_ok=True)
    inputs = ["-i", str(narration)]
    filters = []
    if music:
        inputs += ["-i", str(music)]
        filters.append("[1:a]volume=0.12[music]")
    if sfx:
        inputs += ["-i", str(sfx)]
        filters.append("[2:a]volume=0.2[sfx]")
    if music and sfx:
        filters.append("[0:a][music][sfx]amix=inputs=3:duration=first:dropout_transition=2,loudnorm[a]")
    elif music:
        filters.append("[0:a][music]amix=inputs=2:duration=first:dropout_transition=2,loudnorm[a]")
    elif sfx:
        filters.append("[0:a][sfx]amix=inputs=2:duration=first:dropout_transition=2,loudnorm[a]")
    else:
        filters.append("[0:a]loudnorm[a]")
    command = ["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(filters), "-map", "[a]", "-c:a", "pcm_s16le", str(output)]
    subprocess.run(command, check=True, capture_output=True, text=True)
    return output
