"""Render the tech stack as an ASCII tree (stdlib only). Usage: python scripts/stack_svg.py <output_dir>"""
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from lettering import draw

# Brand icons: Simple Icons (CC0). Triton and RDKit have none there, so these two are generic drawings.
ICONS = json.loads(Path(__file__).with_name("icons.json").read_text(encoding="utf-8")) | {
    "triton": "M11 1h2v22h-2zM3 4h2v5a5 5 0 0 0 5 5h4a5 5 0 0 0 5-5V4h2v5a7 7 0 0 1-7 7h-4a7 7 0 0 1-7-7z"
              "M12 0l3 5H9zM4 2l2.5 4h-5zM20 2l2.5 4h-5z",
    "rdkit": "M12 1l9.5 5.5v11L12 23l-9.5-5.5v-11zM12 3.3L4.5 7.65v8.7L12 20.7l7.5-4.35v-8.7z"
             "M12 7a5 5 0 1 0 0 10a5 5 0 1 0 0-10zM12 8.8a3.2 3.2 0 1 1 0 6.4a3.2 3.2 0 1 1 0-6.4z",
}
STACK = [
    ("frontend", [("React", "react"), ("TypeScript", "typescript"), ("Next.js", "nextdotjs"),
                  ("React Native", "react"), ("Tailwind", "tailwindcss")]),
    ("backend", [("Python", "python"), ("FastAPI", "fastapi"), ("NestJS", "nestjs"),
                 ("PostgreSQL", "postgresql"), ("Redis", "redis")]),
    ("ml", [("vLLM", "vllm"), ("Triton", "triton"), ("RDKit", "rdkit"), ("SciPy", "scipy"), ("NumPy", "numpy")]),
    ("graphics", [("Rust", "rust"), ("wgpu", "wgpu"), ("WGSL", "webgpu")]),
    ("tools", [("Docker", "docker"), ("pytest", "pytest"), ("Godot", "godotengine"), ("Blender", "blender")]),
]
THEMES = {
    "light": {"ink": "#1f2328", "muted": "#59636e", "line": "#59636e", "hot": "#cf222e"},
    "dark": {"ink": "#f0f6fc", "muted": "#9198a1", "line": "#9198a1", "hot": "#ff7b72"},
}
SIZE, ROW, COLUMN, ICON = 17, 40, 170, 20


def render(t: dict) -> str:
    parts, y = [draw("stack", 0, 28, 38, "t", "title")], 66
    for i, (group, items) in enumerate(STACK):
        last = i == len(STACK) - 1
        parts.append(draw("`--" if last else "|--", 0, y, SIZE, "l"))
        if not last:
            parts.append(draw("|", 0, y + ROW / 2, SIZE, "l"))
        parts.append(draw(group, 42, y, SIZE, "l"))
        for k, (name, icon) in enumerate(items):
            x = 150 + k * COLUMN
            parts.append(f'<path class="h" fill-rule="evenodd" transform="translate({x} {y - 16}) scale({ICON / 24:.4f})" d="{ICONS[icon]}"/>')
            parts.append(draw(name, x + ICON + 8, y, SIZE, "i"))
        y += ROW
    names = "; ".join(f"{g}: {', '.join(n for n, _ in items)}" for g, items in STACK)
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 {y - 12}" role="img" aria-label="{names}">
<style>.t{{fill:{t['ink']};stroke:{t['ink']};stroke-width:14}}.i{{fill:{t['ink']}}}.l{{fill:{t['line']}}}.h{{fill:{t['hot']}}}</style>
{''.join(parts)}
</svg>
"""
    ET.fromstring(svg)
    return svg


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    for name, theme in THEMES.items():
        (out / f"stack-{name}.svg").write_text(render(theme), encoding="utf-8", newline="\n")
