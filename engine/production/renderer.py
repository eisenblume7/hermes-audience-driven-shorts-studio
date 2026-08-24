"""Scene-based compositor fallback and FFmpeg media muxer.

Remotion can consume the same production timeline in a later compositor path. This
module remains deterministic and executable when the Node renderer is unavailable.
"""

import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image, ImageDraw, ImageFont


def _ass_time(value: str) -> float:
    hours, minutes, seconds = value.split(":")
    return int(hours) * 3600 + int(minutes) * 60 + float(seconds)


def _read_ass_dialogues(captions: Path) -> List[Tuple[float, float, str]]:
    dialogues = []
    for line in captions.read_text().splitlines():
        if not line.startswith("Dialogue:"):
            continue
        fields = line.split(",", 9)
        if len(fields) == 10:
            dialogues.append((_ass_time(fields[1]), _ass_time(fields[2]), fields[9]))
    return dialogues


def _font(size: int = 64) -> ImageFont.FreeTypeFont:
    candidates = ("/System/Library/Fonts/Helvetica.ttc", "/System/Library/Fonts/SFNS.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")
    for candidate in candidates:
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _text(draw: ImageDraw.ImageDraw, xy: Tuple[int, int], value: str, size: int = 48, fill=(255, 255, 255, 255), anchor=None) -> None:
    draw.text(xy, value[:180], font=_font(size), fill=fill, stroke_width=2, stroke_fill=(0, 0, 0, 210), anchor=anchor)


def _scene_frame(scene: Dict[str, Any], destination: Path, assets_by_id: Dict[str, Dict[str, Any]], project_path: Path) -> None:
    image = Image.new("RGBA", (1080, 1920), (11, 16, 32, 255))
    draw = ImageDraw.Draw(image)
    composition = scene.get("composition", [])
    visual = next((layer for layer in composition if layer.get("type") not in {"background", "caption", "source_citation"}), {})
    visual_type = visual.get("type", "graphic")
    accent = (0, 217, 255, 255)
    red = (255, 75, 95, 255)
    muted = (150, 170, 195, 255)
    draw.rectangle((48, 70, 1032, 1850), outline=(38, 58, 88, 255), width=3)
    _text(draw, (82, 110), f"{scene.get('scene', 'SCENE')}  /  {visual_type.upper()}", 32, accent)
    _text(draw, (82, 1540), scene.get("narration", ""), 34, muted)

    asset_id = visual.get("asset")
    if asset_id and asset_id in assets_by_id:
        asset_path = project_path / assets_by_id[asset_id].get("file", "")
        if asset_path.exists():
            asset = Image.open(asset_path).convert("RGBA")
            asset.thumbnail((720, 620))
            image.alpha_composite(asset, ((1080 - asset.width) // 2, 520))
            _text(draw, (82, 1780), "ASSET: " + asset_id, 28, muted)

    if visual_type == "map":
        for x in range(160, 940, 110):
            draw.line((x, 400, x, 1350), fill=(34, 80, 105, 255), width=2)
        for y in range(400, 1350, 110):
            draw.line((160, y, 940, y), fill=(34, 80, 105, 255), width=2)
        draw.ellipse((500, 800, 580, 880), fill=red, outline=(255, 255, 255, 255), width=4)
        _text(draw, (540, 730), "HONG KONG", 44, accent, anchor="mm")
    elif visual_type == "ui_reconstruction":
        _text(draw, (540, 390), "RECONSTRUCTION — FICTIONAL UI", 34, accent, anchor="mm")
        for index, label in enumerate(("CFO", "COLLEAGUE", "COLLEAGUE")):
            x = 150 + (index % 2) * 410
            y = 500 + (index // 2) * 330
            draw.rounded_rectangle((x, y, x + 330, y + 240), radius=16, outline=accent, width=4)
            draw.ellipse((x + 125, y + 38, x + 205, y + 118), outline=muted, width=4)
            _text(draw, (x + 165, y + 180), label, 32, (255, 255, 255, 255), anchor="mm")
    elif visual_type == "diagram":
        _text(draw, (540, 390), "ORIGINAL DIAGRAM / RECONSTRUCTION", 34, accent, anchor="mm")
        nodes = [(260, 650, "CFO"), (760, 540, "APPARENT"), (760, 850, "APPARENT")]
        for x, y, label in nodes[1:]:
            draw.line((nodes[0][0], nodes[0][1], x, y), fill=accent, width=6)
        for x, y, label in nodes:
            draw.ellipse((x - 105, y - 105, x + 105, y + 105), outline=accent if label == "CFO" else red, width=6)
            _text(draw, (x, y), label, 30, (255, 255, 255, 255), anchor="mm")
        _text(draw, (540, 1150), "VERIFICATION GAP", 54, red, anchor="mm")
    elif visual_type == "checklist":
        for index, label in enumerate(("PAUSE", "VERIFY", "CALL BACK INDEPENDENTLY")):
            y = 560 + index * 190
            draw.rounded_rectangle((180, y, 900, y + 120), radius=16, outline=accent, width=4)
            draw.line((220, y + 60, 260, y + 100), fill=accent, width=8)
            draw.line((260, y + 100, 330, y + 28), fill=accent, width=8)
            _text(draw, (380, y + 60), label, 40, (255, 255, 255, 255), anchor="lm")
    elif visual_type == "source_citation":
        draw.rounded_rectangle((140, 560, 940, 1160), radius=24, fill=(24, 38, 64, 255), outline=accent, width=4)
        _text(draw, (540, 700), "FOLLOW-UP REPORTING", 46, accent, anchor="mm")
        _text(draw, (540, 870), scene.get("composition", [{}])[-1].get("source_ids", ["source"]) and "SOURCE-TRACEABLE" or "SOURCE CARD", 40, (255, 255, 255, 255), anchor="mm")
    elif visual_type == "kinetic_text":
        _text(draw, (540, 820), next((layer.get("text") for layer in composition if layer.get("type") == "caption"), "KEY POINT"), 70, accent, anchor="mm")
    else:
        draw.rounded_rectangle((130, 560, 950, 1240), radius=24, fill=(20, 32, 58, 255), outline=accent, width=4)
        _text(draw, (540, 800), visual_type.upper(), 60, accent, anchor="mm")
        _text(draw, (540, 980), visual.get("description", "ORIGINAL DOCUMENTARY GRAPHIC"), 34, (255, 255, 255, 255), anchor="mm")
    destination.parent.mkdir(parents=True, exist_ok=True)
    image.save(destination)


def _caption_frame(text: str, destination: Path) -> None:
    image = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    font = _font(64)
    bbox = draw.textbbox((0, 0), text, font=font, stroke_width=4)
    x = (1080 - (bbox[2] - bbox[0])) // 2
    draw.text((x, 1660), text, font=font, fill=(255, 255, 255, 255), stroke_width=4, stroke_fill=(0, 0, 0, 255))
    destination.parent.mkdir(parents=True, exist_ok=True)
    image.save(destination)


def render_video(
    project_path: Path,
    narration: Path,
    captions: Path,
    output: Path,
    duration: float,
    fps: int = 30,
    timeline: Optional[List[Dict[str, Any]]] = None,
    assets: Optional[List[Dict[str, Any]]] = None,
) -> Path:
    if duration <= 0:
        raise ValueError("render duration must be positive")
    output.parent.mkdir(parents=True, exist_ok=True)
    timeline = timeline or []
    assets_by_id = {asset.get("asset_id"): asset for asset in (assets or [])}
    scene_paths = []
    scene_dir = project_path / "renders" / "scenes"
    for index, scene in enumerate(timeline):
        frame = scene_dir / f"{scene.get('scene', index):s}.png"
        _scene_frame(scene, frame, assets_by_id, project_path)
        scene_paths.append(frame)
    dialogues = _read_ass_dialogues(captions)
    frame_dir = project_path / "captions" / "frames"
    caption_paths = []
    for index, (_, _, text) in enumerate(dialogues):
        frame = frame_dir / f"cue-{index:03d}.png"
        _caption_frame(text, frame)
        caption_paths.append(frame)
    command = ["ffmpeg", "-y", "-f", "lavfi", "-i", f"color=c=0x0b1020:s=1080x1920:r={fps}:d={duration:.3f}", "-i", str(narration)]
    for frame in scene_paths + caption_paths:
        command += ["-loop", "1", "-i", str(frame)]
    filters = []
    current = "[0:v]"
    for index, scene in enumerate(timeline):
        next_label = f"s{index}"
        filters.append(f"{current}[{index + 2}:v]overlay=0:0:enable='between(t,{float(scene['start']):.3f},{float(scene['end']):.3f})'[{next_label}]")
        current = f"[{next_label}]"
    caption_offset = 2 + len(scene_paths)
    for index, (start, end, _) in enumerate(dialogues):
        next_label = f"c{index}"
        filters.append(f"{current}[{caption_offset + index}:v]overlay=0:0:enable='between(t,{start:.3f},{end:.3f})'[{next_label}]")
        current = f"[{next_label}]"
    command += ["-t", f"{duration:.3f}"]
    if filters:
        command += ["-filter_complex", ";".join(filters), "-map", current, "-map", "1:a"]
    else:
        command += ["-map", "0:v", "-map", "1:a"]
    command += ["-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest", "-movflags", "+faststart", str(output)]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(f"FFmpeg render failed ({result.returncode}): {result.stderr[-4000:]}")
    return output
