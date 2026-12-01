"""Low-poly vehicle meshes made from reference photos: assets/cars/<key>.glb, listed per vehicle name in
assets/cars/index.json. They are the bodies and wheels the game draws; gl3d keeps only what moves apart from them (rotors,
the BTR turret, the semi trailer, the carjack door).

A model holds a body and one node per wheel, centred on its hub (x forward, y up, z right).  The body has smooth normals for
the glossy paint and glass shader. Materials: "paint" (vertex
colour = baked shade, multiplied by the car's colour here), "glass", "trim", "headlight", "taillight", "indicator".
Pure numpy.
"""
import json
import os
import struct
from functools import lru_cache

import numpy as np

DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "cars")
SHADE_MAX = 1.07                       # a paint vertex colour of 1.0 stands for this much of the body colour
TAG = {"paint": 1.0, "glass": 2.0}     # uv.x for the gloss shader; everything else is matte (0)


@lru_cache(maxsize=None)
def index():
    """{vehicle name: {"key": file name, optional "scale", "rotor", "turret", "bed"}}"""
    try:
        with open(os.path.join(DIR, "index.json"), encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


def has(name):
    return name in index()


@lru_cache(maxsize=None)
def load(name):
    """(body, wheels, normals): body = [(material, positions (N,3), colours 0..1 (N,3))], wheels = [(hub (3,), positions,
    colours)], normals = one (N,3) array or None per body entry."""
    with open(os.path.join(DIR, index()[name]["key"] + ".glb"), "rb") as f:
        data = f.read()
    size = struct.unpack_from("<I", data, 12)[0]
    gltf, blob = json.loads(data[20:20 + size]), data[28 + size:]

    def read(i):
        a = gltf["accessors"][i]
        v = gltf["bufferViews"][a["bufferView"]]
        return np.frombuffer(blob, np.float32, a["count"] * 3, v["byteOffset"]).reshape(-1, 3)

    def prims(node):
        return [(gltf["materials"][p["material"]]["name"], read(p["attributes"]["POSITION"]), read(p["attributes"]["COLOR_0"]))
                for p in gltf["meshes"][node["mesh"]]["primitives"]]

    scale = np.array(index()[name].get("scale", (1, 1, 1)), np.float32)       # a model shared by vehicles of other sizes
    body, wheels, normals = [], [], []
    for node in gltf["nodes"]:
        if node["name"] == "body":
            body = [(m, pos * scale, col) for m, pos, col in prims(node)]
            normals = [read(p["attributes"]["NORMAL"]) / scale if "NORMAL" in p["attributes"] else None
                       for p in gltf["meshes"][node["mesh"]]["primitives"]]
        else:                                                        # wheels are moved, and stay round
            parts = prims(node)
            wheels.append((np.array(node["translation"], np.float32) * scale,
                           np.concatenate([p[1] for p in parts]) * scale[1], np.concatenate([p[2] for p in parts])))
    return body, wheels, normals


def pack_normals(n):
    """Unit vectors as one float each (octahedral, 2 x 11 bits, exact in a float32); the shader reads them from uv.y."""
    n = n / np.maximum(np.abs(n).sum(1, keepdims=True), 1e-9)
    xy = n[:, :2].copy()
    low = n[:, 2] < 0
    xy[low] = (1 - np.abs(n[low][:, [1, 0]])) * np.where(n[low][:, :2] >= 0, 1.0, -1.0)
    q = np.round((np.clip(xy, -1, 1) * 0.5 + 0.5) * 2047)
    return (1 + q[:, 0] + q[:, 1] * 2048).astype(np.float32)


def _rgba(col):
    out = np.empty((len(col), 4), np.uint8)
    out[:, :3] = np.clip(col, 0, 255)
    out[:, 3] = 255
    return out


def body_parts(name, paint):
    """(parts, tags): parts = [(positions, colours 0..255, True)] for gl3d._finish_arrays, tags = uv per vertex: material
    tag and packed normal (0 = none)."""
    parts, tags = [], []
    body, _, normals = load(name)
    for (material, pos, col), normal in zip(body, normals):
        rgb = col * np.asarray(paint, np.float32) * SHADE_MAX if material == "paint" else col * 255
        parts.append((pos.copy(), rgb.astype(np.float32), True))
        tag = np.full(len(pos), TAG.get(material, 0.0), np.float32)
        tags.append(np.column_stack((tag, np.zeros_like(tag) if normal is None else pack_normals(normal))))
    return parts, np.concatenate(tags)


def wheel_parts(name):
    """All wheels in place, for models that carry their wheels (distant cars, wrecks)."""
    return [(pos + hub, col * 255, False) for hub, pos, col in load(name)[1]]


@lru_cache(maxsize=None)
def axles(name):
    """Front axle first: [(x, radius, track half-width, [(side z, positions about the hub, rgba)])]."""
    found = {}
    for hub, pos, col in load(name)[1]:
        found.setdefault(round(float(hub[0]), 3), []).append((float(hub[2]), float(hub[1]), pos, _rgba(col * 255)))
    return [(x, wheels[0][1], max(abs(w[0]) for w in wheels), [(w[0], w[2], w[3]) for w in wheels])
            for x, wheels in sorted(found.items(), reverse=True)]


def _lamp(name, material, end):
    """Box (lo, hi) of one kind of lamp on one end (+1 front, -1 rear), right-hand side only; None if there is none."""
    found = [pos[(pos[:, 0] * end > 0) & (pos[:, 2] >= 0)] for m, pos, _ in load(name)[0] if m == material]
    pts = np.concatenate(found) if found else np.zeros((0, 3))
    return (pts.min(0), pts.max(0)) if len(pts) else None


@lru_cache(maxsize=None)
def indicator_mounts(name):
    """((x, y, z, width, height) front, the same rear): the amber lens if the model has one, else the outer part of the
    head or tail lamp."""
    out = []
    for end, lamp in ((1, "headlight"), (-1, "taillight")):
        own = _lamp(name, "indicator", end)
        box = own or _lamp(name, lamp, end)
        if box is None:
            return None
        lo, hi = box
        span = float(hi[2] - lo[2])
        width = max(0.06, span if own else span * 0.4)
        x = float(hi[0] if end == 1 else lo[0]) + end * 0.012
        out.append((x, float(lo[1] + hi[1]) / 2, float(hi[2]) - width / 2, width,
                    min(0.12, max(0.045, float(hi[1] - lo[1])))))
    return tuple(out)


@lru_cache(maxsize=None)
def lamps(name):
    """(headlight height, headlight half-spacing, tail light height, tail light half-spacing); None entries where absent."""
    out = []
    for end, material in ((1, "headlight"), (-1, "taillight")):
        box = _lamp(name, material, end)
        out += [None, None] if box is None else [float(box[0][1] + box[1][1]) / 2, float(box[0][2] + box[1][2]) / 2]
    return tuple(out)
