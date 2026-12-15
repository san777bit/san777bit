"""Render the GitHub contribution calendar as an ASCII heat map (stdlib only).

Usage: GITHUB_TOKEN=... python scripts/commits_svg.py <login> <output_dir>
"""
import json
import os
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path

from lettering import draw

QUERY = """query($login: String!) { user(login: $login) { contributionsCollection {
  contributionCalendar { totalContributions weeks { contributionDays {
    date weekday contributionCount } } } } } }"""
LEVELS = [(1, "::"), (3, "++"), (6, "##"), (10, "@@")]  # minimum count, tile texture
THEMES = {
    "light": {"ink": "#1f2328", "muted": "#59636e", "empty": "#c4ccd4", "hot": "#cf222e"},
    "dark": {"ink": "#f0f6fc", "muted": "#9198a1", "empty": "#3d444d", "hot": "#ff7b72"},
}
LEFT, TOP, STEP = 44, 80, 18


def fetch(login: str) -> dict:
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "User-Agent": "profile-commits"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        body = json.load(resp)
    if body.get("errors"):
        raise SystemExit(body["errors"])
    return body["data"]["user"]["contributionsCollection"]["contributionCalendar"]


def tile(x: float, y: float, texture: str) -> str:
    return "".join(f'<text x="{x}" y="{y + dy}" textLength="15">{texture}</text>' for dy in (7, 15))


def render(cal: dict, t: dict) -> str:
    empty, months, active, free = [], [], 0, 0
    columns = []
    for w, week in enumerate(cal["weeks"]):
        x, tiles = LEFT + w * STEP, []
        first = date.fromisoformat(week["contributionDays"][0]["date"])
        if first.day <= 7 and w >= free:
            months.append(draw(f"{first:%b}", x, TOP - 10, 13, "m"))
            free = w + 3
        for d in week["contributionDays"]:
            y, count = TOP + d["weekday"] * STEP, d["contributionCount"]
            if count:
                active += 1
                tiles.append(tile(x, y, [tex for low, tex in LEVELS if count >= low][-1]))
            else:
                empty.append(f'<circle cx="{x + 7.5}" cy="{y + 8}" r="1.3"/>')
        if tiles:
            columns.append(f'<g class="w" style="animation-delay:{w * 30}ms">{"".join(tiles)}</g>')
    names = "".join(draw(n, 0, TOP + row * STEP + 12, 13, "m")
                    for row, n in ((1, "Mon"), (3, "Wed"), (5, "Fri")))
    legend, x, y = "", LEFT, TOP + 7 * STEP + 18
    for (low, texture), label in zip(LEVELS, ("1-2", "3-5", "6-9", "10+")):
        legend += f'<g class="h">{tile(x, y, texture)}</g>' + draw(label, x + 22, y + 12, 13, "m")
        x += 72
    legend += draw("per day", x + 4, y + 12, 13, "m")
    subtitle = f"on {active} days in the last year"
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 {y + 24}" role="img" aria-label="{cal['totalContributions']} contributions on {active} days in the last year">
<style>
text{{font:700 11px ui-monospace,SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace}}
.m{{fill:{t['muted']}}}.t{{fill:{t['ink']};stroke:{t['ink']};stroke-width:14}}.h,.w{{fill:{t['hot']}}}
.w{{animation:in .5s ease-out both}}@keyframes in{{from{{opacity:0}}}}
@media (prefers-reduced-motion:reduce){{.w{{animation:none}}}}
</style>
{draw(f"{cal['totalContributions']} contributions", 0, 28, 32, "t", "title")}
{draw(subtitle, 1000 - 9 * len(subtitle), 26, 15, "m")}
{''.join(months)}{names}
<g fill="{t['empty']}">{''.join(empty)}</g>
{''.join(columns)}
{legend}
</svg>
"""
    ET.fromstring(svg)
    return svg


if __name__ == "__main__":
    out = Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    calendar = fetch(sys.argv[1])
    for name, theme in THEMES.items():
        (out / f"commits-{name}.svg").write_text(render(calendar, theme), encoding="utf-8", newline="\n")
