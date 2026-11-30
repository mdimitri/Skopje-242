"""Low-poly car meshes from assets/cars/*.glb: the default models of every car that has one.

Each .glb holds one `body` node (primitives: paint = baked grey shading with UVs, glass and trim = baked colours) and four wheel nodes.
Paint colour is a parameter (the game's colour index or any RGB), so one mesh serves every colour.  The wheels are not taken from the file:
the game draws its own tyres, which spin and steer, at the file's wheel positions.  Lamp positions are read off the mesh (amber, red and bright lens triangles).
"""
import json
import os
import struct
from functools import lru_cache

import numpy as np

DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "cars")
PAINT_GAIN = 1.3                     # baked grey (mean ~0.6) -> the brightness of the game's own shaded paint


@lru_cache(maxsize=None)
def _index():
    try:
        with open(os.path.join(DIR, "cars.json")) as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def has(name):
    slug = _index().get(name)
    return bool(slug) and os.path.exists(os.path.join(DIR, slug + ".glb"))


def _read(path):
    with open(path, "rb") as fh:
        b = fh.read()
    n = struct.unpack("<I", b[12:16])[0]
    j = json.loads(b[20:20 + n])
    blob = b[20 + n + 8:]

    def acc(i):
        a = j["accessors"][i]
        bv = j["bufferViews"][a["bufferView"]]
        nc = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
        dt = {5126: "<f4", 5123: "<u2", 5125: "<u4", 5121: "u1"}[a["componentType"]]
        o = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
        return np.frombuffer(blob, dt, a["count"] * nc, o).reshape(a["count"], nc).astype(np.float64)
    return j, acc


@lru_cache(maxsize=None)
def load(name):
    """dict: paint/glass/trim = (positions (n,3), colours (n,3) 0..1, uv (n,2) or None), wheels = [(x, y, z)], wheel_r, wheel_w."""
    j, acc = _read(os.path.join(DIR, _index()[name] + ".glb"))
    mats = [m["name"] for m in j["materials"]]
    out = {}
    wheels, wmesh = [], None
    for nd in j["nodes"]:
        if nd["name"].startswith("wheel_"):
            wheels.append(tuple(nd["translation"]))
            wmesh = nd["mesh"]
        elif nd["name"] == "body":
            body = nd["mesh"]
    for p in j["meshes"][body]["primitives"]:
        at = p["attributes"]
        pos, col = acc(at["POSITION"]), acc(at["COLOR_0"])[:, :3]
        uv = acc(at["TEXCOORD_0"]) if "TEXCOORD_0" in at else None
        key = mats[p["material"]]
        if key in out:                                                   # two primitives with one material: join them
            pos, col = np.concatenate((out[key][0], pos)), np.concatenate((out[key][1], col))
            uv = None if uv is None or out[key][2] is None else np.concatenate((out[key][2], uv))
        out[key] = (pos, col, uv)
    wp = acc(j["meshes"][wmesh]["primitives"][0]["attributes"]["POSITION"])
    out["wheels"] = wheels
    out["wheel_r"] = float((wp[:, 1].max() - wp[:, 1].min()) / 2)
    out["wheel_w"] = float(wp[:, 2].max() - wp[:, 2].min())
    return out


def wheel_info(name):
    """(front axle x, rear axle x, tyre radius, tyre width, half track z) of the mesh's wheels."""
    m = load(name)
    xs = [w[0] for w in m["wheels"]]
    return max(xs), min(xs), m["wheel_r"], m["wheel_w"], max(abs(w[2]) for w in m["wheels"])


def _tri_mean(a):
    return a.reshape(-1, 3, a.shape[1]).mean(1)


@lru_cache(maxsize=None)
def lamps(name):
    """Lamp positions read off the mesh: dict with front/rear indicator rectangles (x, y, z, width, height), headlight and tail
    light centres (x, y, z) with z >= 0.  Missing ones fall back to None."""
    m = load(name)
    out = {"ind_front": None, "ind_rear": None, "head": None, "tail": None}
    named = {k: [v[0] for n, v in m.items() if isinstance(v, tuple) and k in n.lower()] for k in ("head", "tail", "ind")}
    if all(named[k] for k in named):                                     # meshes with separate lamp materials: positions come straight from them
        def rect(arrs, front):
            p = np.concatenate(arrs)
            p = p[(p[:, 0] > 0) == front]
            p = p[p[:, 2] > 0.02]
            return p if len(p) else None
        for key, k, front in (("head", "head", True), ("tail", "tail", False)):
            p = rect(named[k], front)
            if p is not None:
                out[key] = (float(p[:, 0].max() if front else p[:, 0].min()), float((p[:, 1].min() + p[:, 1].max()) / 2),
                            float((p[:, 2].min() + p[:, 2].max()) / 2))
        for key, front in (("ind_front", True), ("ind_rear", False)):
            p = rect(named["ind"], front)
            if p is not None:
                x = p[:, 0].max() + 0.012 if front else p[:, 0].min() - 0.012
                out[key] = (float(x), float((p[:, 1].min() + p[:, 1].max()) / 2), float((p[:, 2].min() + p[:, 2].max()) / 2),
                            float(np.ptp(p[:, 2])), float(np.ptp(p[:, 1])))
        return out
    pos, col, _ = m["trim"]
    cen = _tri_mean(pos)
    c = _tri_mean(col) * 255
    r, g, b = c[:, 0], c[:, 1], c[:, 2]
    amber = (r > 90) & (r > g * 1.25) & (g > b * 1.4) & (b < 120)
    red = (r > 110) & (r > g * 2.2) & (r > b * 2.0)
    lens = (r > 95) & (np.abs(g - r) < 0.06 * r) & (b > 0.8 * r) & (b < 0.97 * r) & (np.abs(cen[:, 2]) > 0.25)
    tri = pos.reshape(-1, 3, 3)

    def box(sel, side):
        if not sel.any():
            return None
        p = tri[sel].reshape(-1, 3)
        p = p[p[:, 2] > 0.02]
        if len(p) == 0:
            return None
        return p

    for key, sel, front in (("ind_front", amber & (cen[:, 0] > 0), True), ("ind_rear", amber & (cen[:, 0] < 0), False)):
        p = box(sel, 1)
        if p is not None:
            x = p[:, 0].max() + 0.012 if front else p[:, 0].min() - 0.012
            out[key] = (float(x), float((p[:, 1].min() + p[:, 1].max()) / 2), float((p[:, 2].min() + p[:, 2].max()) / 2),
                        float(np.ptp(p[:, 2])), float(np.ptp(p[:, 1])))
    p = box(lens & (cen[:, 0] > 0), 1)
    if p is not None:
        out["head"] = (float(p[:, 0].max()), float((p[:, 1].min() + p[:, 1].max()) / 2), float((p[:, 2].min() + p[:, 2].max()) / 2))
    p = box(red & (cen[:, 0] < 0), 1)
    if p is not None:
        out["tail"] = (float(p[:, 0].min()), float((p[:, 1].min() + p[:, 1].max()) / 2), float((p[:, 2].min() + p[:, 2].max()) / 2))
    return out


def parts(name, body, accent, two, glass):
    """[(verts (n,3) float32, rgb (n,3) float32 0..255, deformable)] of the body: paint in `body` (and `accent` on the roof when two-tone),
    glass and trim with their baked colours.  `glass` is the game's glass tint, applied to the mesh's glass triangles with their baked shading."""
    m = load(name)
    res = []
    body = np.asarray(body, np.float64)
    pos, grey, _ = m["paint"]
    c = grey[:, :1] * PAINT_GAIN * body[None, :]
    if two:
        top = pos[:, 1].max() * 0.93
        roof = _tri_mean(pos)[:, 1] > top
        roof = np.repeat(roof, 3)
        c = np.where(roof[:, None], grey[:, :1] * PAINT_GAIN * np.asarray(accent, np.float64)[None, :], c)
    res.append((pos, c, True))
    gp, gc, _ = m["glass"]
    shade = gc.mean(1, keepdims=True) / max(float(gc.mean()), 1e-6)
    res.append((gp, np.asarray(glass, np.float64)[None, :] * np.clip(shade, 0.6, 1.4), True))
    for key, v in m.items():
        if key not in ("paint", "glass") and isinstance(v, tuple):
            res.append((v[0], v[1] * 255, True))                          # trim, lamps and any other material: baked colours
    return [(v.astype(np.float32), np.clip(c, 0, 255).astype(np.float32), d) for v, c, d in res]
