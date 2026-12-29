"""Skopje Ultra coverage, from the baked geometry and exact catalog manifests."""
import collections
import hashlib
import io
import json
import math
import os
from pathlib import Path
import pickle
import subprocess
import sys
import time
from types import SimpleNamespace
import zipfile

import numpy as np
from PIL import Image, ImageDraw, ImageFont
import shapely as sh

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import geo
import ultrabld

WORLD = ROOT / "data/cache/world"
PLAN = ROOT / "tools/ultra_progress.json"
CAT = ROOT / "assets/ultra.json"
OUT = ROOT / "ultra-progress.png"
CACHE = ROOT / "data/cache/ultra-progress"
COLORS = {"osm": "#65728a", "base": "#a9b5c2", "ultra": "#26efb3",
          "inferred": "#c297ff", "scheduled": "#ffc4dd", "active": "#ff377e"}
BG, LAND, ROAD, WATER, RAIL = "#091320", "#101f30", "#415165", "#1988d4", "#fc8e56"
W, H, X, Y, SCALE = 8000, 5780, 160, 430, .64


def load_world():
    w = SimpleNamespace()
    for name in ("meta", "areas", "roads", "buildings", "chunks"):
        with (WORLD / (name + ".pkl")).open("rb") as f:
            vars(w).update(pickle.load(f))
    assert (w.hx, w.hy) == (6000, 4000)
    return w


def read_catalog(catalog):
    # Local packs can predate the current tag. Never guess a model from its filename alone.
    cache = CACHE / "sites.json"
    known = json.loads(cache.read_bytes()) if cache.exists() else {}
    result = {}
    missing = []

    def store(name, data):
        digest = catalog["buildings"][name]["manifest"]
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"{name} metadata differs from catalog")
        item, = json.loads(data)
        record = None
        if not item.get("freestanding"):
            zero = np.zeros((1, 3))
            ring = ultrabld._place(item, zero, zero)[1]
            record = dict(ring=ring.tolist(), status=item.get("status", ""),
                          uncertainty=item.get("uncertainty", ""))
        known[digest] = record

    for name, entry in catalog["buildings"].items():
        if entry["manifest"] in known:
            continue
        path = ROOT / "assets/buildings" / name / "manifest.json"
        raw = path.read_bytes() if path.exists() else b""
        if hashlib.sha256(raw).hexdigest() == entry["manifest"]:
            store(name, raw)
        else:
            missing.append(name)
    if missing:
        rev = catalog["commit"]
        if subprocess.call(["git", "cat-file", "-e", rev], cwd=ROOT, stderr=subprocess.DEVNULL):
            subprocess.run(["git", "fetch", "--no-tags", "origin", "refs/tags/ultra-" + rev], cwd=ROOT, check=True)
        with subprocess.Popen(["git", "cat-file", "--batch"], cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as git:
            for name in missing:
                git.stdin.write(f"{rev}:{name}.zip\n".encode())
                git.stdin.flush()
                size = int(git.stdout.readline().split()[-1])
                with zipfile.ZipFile(io.BytesIO(git.stdout.read(size))) as z:
                    store(name, z.read("manifest.json"))
                git.stdout.read(1)
            git.stdin.close()
    for name, entry in catalog["buildings"].items():
        item = known[entry["manifest"]]
        if item:
            result[name] = item
    if missing or not cache.exists() or len(known) != len(json.loads(cache.read_bytes())):
        tmp = cache.with_suffix(f".{os.getpid()}.json")
        tmp.write_text(json.dumps(known), encoding="utf8")
        tmp.replace(cache)
    return {k: v for k, v in result.items() if not k.startswith(("osm_wash_", "osm_market_"))}


def evidence(name, item, plan):
    if name in plan["evidence"]:
        return "inferred" if plan["evidence"][name] == "inferred" else "ultra"
    note = str(item["uncertainty"]).lower()
    status = str(item["status"])
    if ("inferred" in name.lower() or "facade layout inferred" in note or
            "no complete facade" in note or "contextual facade" in note or status == "Istok apartments"):
        return "inferred"
    return "ultra"


def xy(p):
    return round(X + (p[0]+6000)*SCALE), round(Y + (p[1]+4000)*SCALE)


def osm_shapes():
    for e in json.loads((ROOT / "data/osm/buildings.json").read_bytes())["elements"]:
        parts = [e] if e["type"] == "way" else [m for m in e.get("members", []) if m.get("role") == "outer"]
        for part in parts:
            ring = [geo.project(p["lat"], p["lon"]) for p in part.get("geometry", [])]
            if len(ring) > 3 and ring[0] == ring[-1]:
                poly = sh.Polygon(ring)
                if poly.is_valid and -6000 < poly.centroid.x < 6000 and -4000 < poly.centroid.y < 4000:
                    yield str(e["id"]), poly


def base_image(w):
    img = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(img)
    draw.rectangle((X, Y, W-X, Y+5120), LAND)
    for a in w.areas:
        color = {"park": "#123336", "grass": "#142b32", "wood": "#112d31",
                 "pitch": "#194039", "industrial": "#1a2738", "water": WATER}.get(a["kind"])
        if color:
            draw.polygon(list(map(xy, a["outer"])), color)
            for hole in a["holes"]:
                draw.polygon(list(map(xy, hole)), LAND)
    for stream in w.wlines:
        draw.line(list(map(xy, stream["pts"])), WATER, max(2, round(stream["w"]*SCALE)))
    for road in w.roads:
        draw.line(list(map(xy, road["pts"])), ROAD if road["drive"] else "#29394a",
                  max(1, round(road["w"]*SCALE)), joint="curve")
    for rail in w.rails:
        pts = list(map(xy, rail["pts"]))
        draw.line(pts, RAIL, 3)
        for a, b in zip(pts, pts[1:]):
            dx, dz = b[0]-a[0], b[1]-a[1]
            length = math.hypot(dx, dz)
            for k in range(5, int(length), 12):
                x, z = a[0]+dx*k/length, a[1]+dz*k/length
                draw.line((x-4*dz/length, z+4*dx/length, x+4*dz/length, z-4*dx/length), RAIL, 2)
    for x in range(X, W-X+1, 640):
        for y in range(Y, Y+5121, 640):
            draw.line((x-9,y,x+9,y), "#547287", 2)
            draw.line((x,y-9,x,y+9), "#547287", 2)
    return img


def input_stamp():
    return tuple(p.stat().st_mtime_ns for p in (CAT, PLAN, WORLD / "manifest.json", ROOT / "data/osm/buildings.json"))


def syncing():
    # A rebase can temporarily expose an old plan while the current queue is stashed.
    return any((ROOT / ".git" / flag).exists() for flag in ("rebase-merge", "rebase-apply", "index.lock"))


def draw_map(watch_stamp=None):
    CACHE.mkdir(parents=True, exist_ok=True)
    OUT.parent.mkdir(exist_ok=True)
    plan = json.loads(PLAN.read_bytes())
    catalog = json.loads(CAT.read_bytes())
    sites = read_catalog(catalog)
    w = load_world()
    shapes = list(osm_shapes())
    active = {k: poly for k, poly in shapes if k in plan["active"]}
    scheduled = {str(i) for i in plan["scheduled"]} - plan["active"].keys()
    pending = {key: poly for key, poly in shapes if key in scheduled}
    img = base_image(w)
    draw = ImageDraw.Draw(img)
    baked = [sh.Polygon(b["ring"]) for b in w.buildings]
    tree = sh.STRtree(baked)
    counts = collections.Counter()
    for osm, poly in shapes:
        if not len(tree.query(poly.centroid, predicate="within")):
            ids = tree.query(poly)
            if any(poly.intersection(baked[i]).area > .35*poly.area for i in ids):
                continue
            draw.polygon(list(map(xy, poly.exterior.coords)), COLORS["osm"], outline=BG)
            counts["osm"] += 1
    matches = {}
    for name, item, idx, dx, dz, _ in ultrabld._matches(w, list(sites.items())):
        matches[idx] = evidence(name, item, plan)
        key = name.split("_")[1]
        if key in plan["active"]:
            active[key] = baked[idx]
    for i, b in enumerate(w.buildings):
        kind = matches.get(i, "base")
        counts[kind] += 1
        draw.polygon(list(map(xy, b["ring"])), COLORS[kind], outline=BG)
    # Use the game's clipped or shifted footprints when available.
    wanted = [(key, dict(ring=list(poly.exterior.coords)[:-1])) for key, poly in {**pending, **active}.items()]
    for key, _, idx, *_ in ultrabld._matches(w, wanted):
        if key in active:
            active[key] = baked[idx]
        elif idx in matches:
            pending.pop(key, None)
        else:
            pending[key] = baked[idx]
    for poly in pending.values():
        draw.polygon(list(map(xy, poly.exterior.coords)), COLORS["scheduled"], outline=BG)
    counts["scheduled"] = len(pending)
    for osm, poly in active.items():
        pts = list(map(xy, poly.exterior.coords))
        draw.polygon(pts, COLORS["active"], outline=BG)
        x, y = xy(poly.centroid.coords[0])
        draw.ellipse((x-24, y-24, x+24, y+24), outline=COLORS["active"], width=4)
        draw.ellipse((x-8, y-8, x+8, y+8), COLORS["active"])
    if plan["active"].keys() - active.keys():
        raise ValueError(f"Unmapped active sites: {plan['active'].keys()-active.keys()}")

    def label(x, y, s, size, color="#e0edf5", bold=False, anchor="lm", **kw):
        path = "C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf"
        font = ImageFont.truetype(path if Path(path).exists() else
                                  ("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"), size)
        draw.text((x, y), s, font=font, fill=color, anchor=anchor, **kw)

    draw.rectangle((0, 0, W, Y-1), BG)
    draw.rectangle((0, Y+5121, W, H), BG)
    draw.rectangle((0, 0, X-1, H), BG)
    draw.rectangle((W-X+1, 0, W, H), BG)
    label(X, 106, "SKOPJE   /   ULTRA", 108, bold=True)
    label(1410, 111, "BUILDING COVERAGE", 67, "#86a2b9")
    label(W-X, 107, f"{len(matches):,}  /  {len(baked):,}   GAME FOOTPRINTS WITH ULTRA     •     {len(matches)/len(baked):.1%}",
          62, COLORS["ultra"], True, "rm")
    counts["active"] = len(active)
    for j, (key, title) in enumerate([("base", "Game base"), ("osm", "OSM only"), ("ultra", "Ultra"),
                                      ("inferred", "Ultra · inferred"), ("scheduled", "Scheduled"), ("active", "In progress")]):
        x = X + j*1280
        draw.rounded_rectangle((x, 235, x+76, 311), 13, COLORS[key])
        label(x+108, 274, title, 53, bold=True)
        label(x+108, 349, f"{counts[key]:,}", 52, COLORS[key])
    for name, x, z in [("KARPOŠ", -3380,-1080), ("CENTAR", -540,780), ("ČAIR", 140,-2290),
                       ("GAZI BABA", 3100,-2130), ("AERODROM", 2970,1490), ("KISELA VODA", 1020,3100),
                       ("LISIČE", 4500,2790), ("VODNO", -3400,2930), ("MADŽARI", 5300,-650)]:
        label(*xy((x,z)), name, 56, "#eff7ff", True, "mm", stroke_width=6, stroke_fill=BG)
    for i in range(12):
        label(X+320+640*i, Y+39, chr(65+i), 36, "#95abc1", True, "mm", stroke_width=4, stroke_fill=BG)
    for i in range(8):
        label(84, Y+320+640*i, str(i+1), 44, "#95abc1", True, "mm")
    for x, color, name in [(X, "#647990", "Roads"), (580, WATER, "Water"), (1000, RAIL, "Rail")]:
        draw.line((x, H-125, x+93, H-125), color, 12)
        label(x+125, H-125, name, 48, bold=True)
    label(1550, H-125, "N ↑     1 km grid     •     Light pink = scheduled    /    Bright pink = active", 44)
    label(W-X, H-125, f"World {w.version}    /    Ultra {catalog['commit'][:10]}    /    © OpenStreetMap contributors", 44,
          "#9eafbf", anchor="rm")
    tmp = OUT.with_suffix(f".{os.getpid()}.png")
    # PNG is a single stream. Keep unchanged 640 px squares and replace the file atomically.
    if OUT.exists():
        from PIL import ImageChops
        with Image.open(OUT) as old:
            if old.size == img.size and old.mode == img.mode:
                diff = ImageChops.difference(old, img)
                if not diff.getbbox():
                    print("Map is current", flush=True)
                    return
                for i in range(12):
                    for j in range(8):
                        box = X+i*640, Y+j*640, X+(i+1)*640, Y+(j+1)*640
                        if not diff.crop(box).getbbox():
                            img.paste(old.crop(box), box)
    img.save(tmp, compress_level=4)
    if watch_stamp is not None and (syncing() or input_stamp() != watch_stamp):
        tmp.unlink(missing_ok=True)
        return
    tmp.replace(OUT)
    print(OUT, img.size, dict(counts), "unmatched shells", len(sites)-len(matches), flush=True)


def watch():
    last = None
    while True:
        try:
            if not syncing():
                stamp = input_stamp()
                if stamp != last:
                    draw_map(stamp)
                    if not syncing() and input_stamp() == stamp:
                        last = stamp
        except (FileNotFoundError, PermissionError, json.JSONDecodeError) as error:
            print("Map input or output temporarily unavailable", error, flush=True)
        time.sleep(3)


if __name__ == "__main__":
    if "--watch" in sys.argv:
        watch()
    else:
        draw_map()
