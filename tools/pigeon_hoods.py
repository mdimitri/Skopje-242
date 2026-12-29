"""Neighbourhood cards of the pigeon mini-game: hoods.json (names that have Ultra roofs) and a drawn map picture of each.
Reads the built world; opens no window. Run it again when the Ultra buildings change much."""
import json
import os
import pickle
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "src")]
OUT, WORLD = os.path.join(ROOT, "assets", "pigeon"), os.path.join(ROOT, "data", "cache", "world")
W, H, AA, SPAN, TILT, UP = 480, 360, 3, 430., .74, .62             # picture, supersampling, metres across, flattening, height on the picture
GREEN, WATER = (176, 199, 140), (120, 172, 190)
GROUND = {"park": GREEN, "grass": GREEN, "garden": GREEN, "forest": (142, 176, 118), "wood": (142, 176, 118), "meadow": GREEN, "cemetery": (160, 184, 140),
          "water": WATER, "river": WATER, "pitch": (150, 190, 130), "plaza": (226, 212, 190), "pedestrian": (226, 212, 190), "parking": (205, 203, 200)}


def pick():
    """[(name, number of roofs, middle of its densest group)] and the outlines of all Ultra buildings."""
    os.environ["SK242_ULTRA_BLD"] = "1"
    import places
    import world
    w = world.World(WORLD)
    find, hoods = places.Places(w), {}
    for i in w.ultra_roofs:
        c = np.mean(w.buildings[i]["ring"], 0)
        hoods.setdefault(find.where(*c), []).append(c)
    out = []
    for name, c in sorted(hoods.items(), key=lambda q: (-len(q[1]), str(q[0]))):
        if name and not name.isascii():                              # some have no Macedonian name in the map data
            c = np.array(c)
            near = np.hypot(*(c[:, None]-c[None]).transpose(2, 0, 1)) < 110
            out.append((name, len(c), c[near[near.sum(1).argmax()]].mean(0)))
    gold = set(w.ultra_roofs)
    houses = [(np.array(b["ring"], float), float(b["h"]), i in gold) for i, b in enumerate(w.buildings)]
    return out, houses


def draw(centre, houses, areas, roads, rails):
    s = W*AA/SPAN
    im = Image.new("RGB", (W*AA, H*AA), (222, 214, 200))
    d = ImageDraw.Draw(im)

    def at(q, h=0.):
        q = np.asarray(q, float)
        return [tuple(v) for v in np.column_stack(((q[:, 0]-centre[0])*s+W*AA/2, (q[:, 1]-centre[1])*s*TILT-h*s*UP+H*AA*.54))]

    def close(q, pad=60):
        q = np.asarray(q, float)
        return (q.min(0) < centre+SPAN/2+pad).all() and (q.max(0) > centre-SPAN/2-pad).all()
    for a in areas:
        if a["kind"] in GROUND and close(a["outer"]):
            d.polygon(at(a["outer"]), GROUND[a["kind"]])
    seen = [r for r in roads if close(r["pts"])]
    for edge in (True, False):
        for r in sorted(seen, key=lambda r: r["w"]):
            foot = not r["drive"]
            if foot and edge:
                continue
            c = (238, 230, 214) if foot else (188, 180, 170) if edge else (250, 247, 240) if r["w"] < 9 else (250, 222, 150)
            p, wide = at(r["pts"]), max(2, int((r["w"]+(1.6 if edge else 0))*s*.86))
            d.line(p, c, wide, "curve")
            for x, y in (p[0], p[-1]):
                d.ellipse((x-wide/2, y-wide/2, x+wide/2, y+wide/2), c)
    for r in rails:
        if close(r["pts"]):
            d.line(at(r["pts"]), (120, 112, 110), 5)
    near = sorted((b for b in houses if close(b[0], 40)), key=lambda b: b[0][:, 1].max())
    shade = Image.new("L", im.size, 0)
    sd = ImageDraw.Draw(shade)
    for ring, h, _ in near:                                         # long morning shadows
        for k in np.linspace(0, 1, 5):
            sd.polygon(at(ring+np.array((-.55, -.35))*h*k), 95)
    im.paste((60, 58, 80), mask=shade.filter(ImageFilter.GaussianBlur(3)))
    for ring, h, gold in near:
        wall = np.array((214, 112, 92) if gold else (196, 186, 176), float)
        area = (ring[:, 0]*np.roll(ring[:, 1], -1)-np.roll(ring[:, 0], -1)*ring[:, 1]).sum()
        for a, b in zip(ring, np.roll(ring, -1, 0)):
            e = (b-a)*np.sign(area)
            if e[0] < 0:                                            # faces the viewer: its outside points down the picture
                light = .66+.34*max(0., e[1]/(np.hypot(*e)+1e-9)*.8+.2)
                foot, top = at((a, b)), at((b, a), h)
                d.polygon(foot+top, tuple(int(v) for v in wall*light))
                if gold:                                            # rows of windows
                    for f in np.arange(2.2, h-1, 3.1):
                        d.line(at((a, b), f), tuple(int(v) for v in wall*light*.72), max(1, int(s*.5)))
        d.polygon(at(ring, h), (255, 205, 92) if gold else (234, 226, 214), (150, 84, 60) if gold else (186, 176, 166), 2 if gold else 1)
    return im.resize((W, H), Image.LANCZOS)


if __name__ == "__main__":
    hoods, houses = pick()
    ground = pickle.load(open(os.path.join(WORLD, "areas.pkl"), "rb"))
    roads = pickle.load(open(os.path.join(WORLD, "roads.pkl"), "rb"))["roads"]
    os.makedirs(os.path.join(OUT, "hoods"), exist_ok=True)
    for i, (name, _, c) in enumerate(hoods):
        draw(c, houses, ground["areas"], roads, ground["rails"]).save(os.path.join(OUT, "hoods", f"{i:02d}.jpg"), quality=86)
    with open(os.path.join(OUT, "hoods.json"), "w", encoding="utf8") as f:
        json.dump([{"name": n, "roofs": k} for n, k, _ in hoods], f, ensure_ascii=False, indent=0)
    print(len(hoods), "neighbourhoods")
