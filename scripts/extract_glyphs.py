"""Extract printable ASCII outlines from Doto and JetBrains Mono into scripts/glyphs.json.

Usage (needs fonttools): python scripts/extract_glyphs.py <Doto.ttf> <JetBrainsMono.ttf>
"""
import json
import sys
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

result = {}
for key, path, weight in (("title", sys.argv[1], 900), ("label", sys.argv[2], 400)):
    font = TTFont(path)
    print(key, [(a.axisTag, a.minValue, a.maxValue) for a in font["fvar"].axes])
    location = {a.axisTag: weight if a.axisTag == "wght" else a.defaultValue for a in font["fvar"].axes}
    font = instantiateVariableFont(font, location)
    glyphs, cmap, chars = font.getGlyphSet(), font.getBestCmap(), {}
    for code in range(32, 127):
        pen = SVGPathPen(glyphs, ntos=lambda v: str(round(v)))
        glyphs[cmap[code]].draw(pen)
        chars[chr(code)] = [round(glyphs[cmap[code]].width), pen.getCommands()]
    result[key] = {"upem": font["head"].unitsPerEm, "chars": chars}
Path(__file__).with_name("glyphs.json").write_text(json.dumps(result, separators=(",", ":")), encoding="utf-8")
