"""Draw text as outlines: GitHub shows SVG images without loading web fonts (stdlib only)."""
import json
import re
from pathlib import Path

FONTS = json.loads(Path(__file__).with_name("glyphs.json").read_text(encoding="utf-8"))


def draw(text: str, x: float, y: float, size: float, css: str, font: str = "label") -> str:
    """Outlined text with its baseline at y. Digits after "_" become subscripts: C_5H_10."""
    data, out = FONTS[font], []
    for low, normal in re.findall(r"_(\d+)|([^_])", text):
        scale = size / data["upem"] * (0.62 if low else 1)
        for char in low or normal:
            width, path = data["chars"][char]
            if path:
                out.append(f'<path transform="translate({x:.1f} {y + (size * 0.14 if low else 0):.1f}) '
                           f'scale({scale:.4f} {-scale:.4f})" d="{path}"/>')
            x += width * scale
    return f'<g class="{css}">{"".join(out)}</g>'
