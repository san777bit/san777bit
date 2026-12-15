"""Animated 3D ASCII model of ribose, shaded by character density.

Five formaldehyde units (5 CH2O = C5H10O5) fly in from the distance one by one, join into
ribose and the molecule keeps spinning. Hydrogens are omitted; the assembly is schematic.
Usage (needs rdkit, numpy): python scripts/ribose_svg.py <output_dir> [--stills]
"""
import math
import sys
import xml.etree.ElementTree as ET
from itertools import groupby
from pathlib import Path

import numpy as np
from rdkit import Chem
from rdkit.Chem import AllChem

from lettering import draw

SMILES = "C([C@@H]1[C@H]([C@H]([C@@H](O1)O)O)O)O"  # beta-D-ribofuranose
UNITS = [(4, 6), (3, 7), (2, 8), (1, 5), (0, 9)]  # C1..C5, each carbon with one oxygen
C5 = 0
COLS, ROWS, CW, CH = 116, 60, 6.0, 10.0
LEFT = 1000 - COLS * CW
HEIGHT, STILL = int(ROWS * CH), 130  # STILL is shown when motion is reduced
FRAMES, SECONDS, TURNS = 168, 14, 2
STAGGER, FLIGHT, LEAVE = 0.055, 0.17, 0.93  # fractions of the loop
CAMERA = 13.0  # distance from the molecule, in angstroms
RADIUS, BOND, GAP = {"C": 0.40, "O": 0.46}, 0.15, 0.30
RAMP = ".:-=+*#%@"
LIGHT = np.array([-0.55, 0.65, 0.55]) / np.linalg.norm([-0.55, 0.65, 0.55])
THEMES = {  # c carbon, o oxygen, d bonds
    "light": {"ink": "#1f2328", "muted": "#59636e", "c": "#1f2328", "d": "#59636e", "o": "#cf222e"},
    "dark": {"ink": "#f0f6fc", "muted": "#9198a1", "c": "#f0f6fc", "d": "#8b949e", "o": "#ff7b72"},
}


def molecule():
    mol = Chem.AddHs(Chem.MolFromSmiles(SMILES))
    if AllChem.EmbedMolecule(mol, randomSeed=7) != 0:
        raise SystemExit("3D embedding failed")
    AllChem.MMFFOptimizeMolecule(mol, maxIters=2000)
    mol = Chem.RemoveHs(mol)
    xyz = mol.GetConformer().GetPositions()
    ring = list(mol.GetRingInfo().AtomRings()[0])
    xyz = xyz - xyz[ring].mean(0)
    up = np.linalg.svd(xyz[ring])[2][2]
    up = up if xyz[C5] @ up > 0 else -up  # spin axis: the ring normal
    x = np.cross(up, [0.3, 0.5, 0.8])
    x /= np.linalg.norm(x)
    xyz = xyz @ np.array([x, up, np.cross(x, up)]).T
    xyz[:, [0, 2]] -= (xyz[:, [0, 2]].max(0) + xyz[:, [0, 2]].min(0)) / 2
    bonds = [(b.GetBeginAtomIdx(), b.GetEndAtomIdx()) for b in mol.GetBonds()]
    return xyz, [a.GetSymbol() for a in mol.GetAtoms()], bonds


def away(t, k):
    """1 = unit k is far away, 0 = it has docked."""
    u = min(max((t - STAGGER * k) / FLIGHT, 0), 1)
    return (1 - u) ** 3


def rot_x(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def rot_y(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def pose(xyz, t):
    p = xyz @ (rot_x(math.radians(50)) @ rot_y(2 * math.pi * TURNS * t)).T
    for k, u in enumerate(UNITS):
        idx, s = list(u), away(t, k)
        centre, a = p[idx].mean(0), math.radians(100 + 144 * k)
        p[idx] = (p[idx] - centre) @ (rot_x(5 * s) @ rot_y(4 * s)).T + centre
        p[idx] += s * np.array([24 * math.cos(a), 15 * math.sin(a), -95])
    p[:, 2] -= 160 * max((t - LEAVE) / (1 - LEAVE), 0) ** 2  # recede before the loop restarts
    return p


def cast(p, symbols, bonds, scale, centre):
    """Perspective ray cast from (0, 0, CAMERA). Returns surface z, brightness, object id."""
    X, Y = np.meshgrid((np.arange(COLS) - (COLS - 1) / 2) / scale + centre[0],
                       -(np.arange(ROWS) - (ROWS - 1) / 2) * (CH / CW) / scale + centre[1])
    ray = np.stack([X, Y, np.full(X.shape, -CAMERA)], -1)
    ray /= np.linalg.norm(ray, axis=-1, keepdims=True)
    eye = np.array([0, 0, CAMERA])
    nearest, val = np.full(X.shape, np.inf), np.zeros(X.shape)
    owner, depth = np.full(X.shape, -1), np.full(X.shape, -np.inf)

    def paint(hit, dist, n, ident):
        m = hit & (dist > 0) & (dist < nearest)
        nearest[m], val[m], owner[m] = dist[m], np.clip(n @ LIGHT, 0, 1)[m], ident
        depth[m] = (CAMERA + dist * ray[..., 2])[m]

    for b, (i, j) in enumerate(bonds):
        length = np.linalg.norm(p[j] - p[i])
        u, o = (p[j] - p[i]) / length, eye - p[i]
        ru, ou = ray @ u, o @ u
        qa = np.maximum(1 - ru ** 2, 1e-9)
        qb = ray @ o - ru * ou
        disc = qb ** 2 - qa * (o @ o - ou ** 2 - BOND ** 2)
        dist = (-qb - np.sqrt(np.maximum(disc, 0))) / qa
        along = ou + dist * ru
        n = (o + dist[..., None] * ray - along[..., None] * u) / BOND
        paint((disc > 0) & (along > 0) & (along < length), dist, n, 100 + b)
    for i, (c, s) in enumerate(zip(p, symbols)):
        o, r = eye - c, RADIUS[s]
        qb = ray @ o
        disc = qb ** 2 - (o @ o - r * r)
        dist = -qb - np.sqrt(np.maximum(disc, 0))
        paint(disc > 0, dist, (o + dist[..., None] * ray) / r, i)
    return depth, val, owner


def frame(p, symbols, bonds, scale, centre, invert, previous):
    depth, val, owner = cast(p, symbols, bonds, scale, centre)
    solid = owner >= 0
    finite = np.where(solid, depth, -1e9)
    padded = np.pad(finite, 1, constant_values=-1e9)
    around = np.max([padded[1:-1, :-2], padded[1:-1, 2:], padded[:-2, 1:-1], padded[2:, 1:-1]], axis=0)
    solid &= around - finite <= GAP  # dark gap where a nearer part overlaps
    shade = 0.2 + 0.8 * val ** 0.85
    ink = 1.2 - 0.95 * shade if invert else shade
    ink = ink * np.clip(1 + finite / 60, 0.3, 1)  # distant pieces are fainter
    level = ink * len(RAMP)
    idx = np.clip(level.astype(int), 0, len(RAMP) - 1)
    if previous is not None:  # keep a character until its brightness clearly changes: less shimmer
        old_idx, old_owner = previous
        idx = np.where((owner == old_owner) & (np.abs(level - old_idx - 0.5) < 0.9), old_idx, idx)
    rows = [[None] * COLS for _ in range(ROWS)]
    for y, x in zip(*np.nonzero(solid)):
        ident = owner[y, x]
        kind = "d" if ident >= 100 else "o" if symbols[ident] == "O" else "c"
        rows[y][x] = (kind, RAMP[idx[y, x]])
    return rows, (idx, owner)


def row_svg(y, cells):
    out, x = [], 0
    for kind, run in groupby(cells, key=lambda c: c and c[0]):
        text = "".join(c[1] if c else " " for c in run)
        if kind:
            fit = f' textLength="{len(text) * CW:.0f}"' if len(text) > 1 else ""
            out.append(f'<tspan class="{kind}" x="{LEFT + x * CW:.0f}"{fit}>{text}</tspan>')
        x += len(text)
    return f'<text y="{(y + 1) * CH - 2:.0f}">{"".join(out)}</text>' if out else ""


def captions():
    """One reusable caption per assembly step, referenced from the frames."""
    out = []
    for n in range(6):
        formula, label = ("C_5H_10O_5", "ribose, the R in RNA") if n == 5 else (f"{n}/5 CH_2O", "assembling ribose")
        out.append(f'<g id="n{n}">{draw(formula, 0, 540, 38, "i", "title")}{draw(label, 0, 568, 15, "m")}</g>')
    return "".join(out)


def document(theme, groups, animated):
    t = THEMES[theme]
    colours = "".join(f".{k}{{fill:{t[k]}}}" for k in "cdo")
    # All frames form one vertical strip moved by a single stepped animation, so no moment is ever blank.
    motion = f""".strip{{animation:play {SECONDS}s steps({FRAMES}) infinite}}
@keyframes play{{to{{transform:translateY(-{FRAMES * HEIGHT}px)}}}}
@media (prefers-reduced-motion:reduce){{.strip{{animation:none;transform:translateY(-{STILL * HEIGHT}px)}}}}""" if animated else ""
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 {ROWS * CH:.0f}" role="img" aria-label="Sanzhar Bidaulet. Animated 3D ASCII model of ribose">
<style>
text{{font:10px ui-monospace,SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace}}
{colours}.i{{fill:{t['ink']};stroke:{t['ink']};stroke-width:14}}.m{{fill:{t['muted']}}}
{motion}
</style>
<defs>{captions()}</defs>
<g class="strip">{''.join(groups)}</g>
{draw("Sanzhar", 0, 70, 62, "i", "title")}
{draw("Bidaulet", 0, 126, 62, "i", "title")}
{draw("full-stack + machine learning", 0, 168, 15, "m")}
{draw("Almaty, Kazakhstan", 0, 192, 15, "m")}
{draw("@", 0, 478, 15, "o")}{draw("oxygen", 16, 478, 15, "m")}
{draw("@", 92, 478, 15, "c")}{draw("carbon", 108, 478, 15, "m")}
</svg>
"""
    ET.fromstring(svg)
    return svg


def main():
    out, stills = Path(sys.argv[1]), "--stills" in sys.argv
    out.mkdir(parents=True, exist_ok=True)
    xyz, symbols, bonds = molecule()
    unit_of = {a: k for k, u in enumerate(UNITS) for a in u}
    times = [i / FRAMES for i in range(FRAMES)]
    poses = [pose(xyz, t) for t in times]
    ready = STAGGER * (len(UNITS) - 1) + FLIGHT
    flat = np.concatenate([p[:, :2] * (CAMERA / (CAMERA - p[:, 2:])) for t, p in zip(times, poses) if ready <= t <= LEAVE])
    lo, hi = flat.min(0), flat.max(0)
    centre, half = (lo + hi) / 2, (hi - lo) / 2 + 0.6
    scale = min(COLS / 2 / half[0], ROWS / 2 * (CH / CW) / half[1])
    for theme in THEMES:
        groups, previous = [], None
        for i, (t, p) in enumerate(zip(times, poses)):
            docked = [away(t, k) < 0.002 for k in range(len(UNITS))]
            shown = [(a, b) for a, b in bonds if unit_of[a] == unit_of[b] or (docked[unit_of[a]] and docked[unit_of[b]])]
            rows, previous = frame(p, symbols, shown, scale, centre, theme == "light", previous)
            n = sum(docked)
            shift = 0 if stills else i * HEIGHT
            groups.append(f'<g transform="translate(0 {shift})">'
                          + "".join(row_svg(y, r) for y, r in enumerate(rows))
                          + f'<use href="#n{n}"/></g>')
        if stills:
            for i in map(int, sys.argv[sys.argv.index("--stills") + 1:]):
                (out / f"{theme}-{i:03}.svg").write_text(document(theme, [groups[i]], False), encoding="utf-8")
        else:
            svg = document(theme, groups, True)
            (out / f"ribose-{theme}.svg").write_text(svg, encoding="utf-8", newline="\n")
            print(theme, f"{len(svg) / 1024:.0f} KB")


if __name__ == "__main__":
    main()
