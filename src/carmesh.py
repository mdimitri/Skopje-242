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
from contextlib import contextmanager
from functools import lru_cache

import numpy as np

import cardoors
import carsketch
import tankercab

DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "cars")
ULTRA_DIR = DIR + "_ultra"             # detailed meshes of the "ultra" car quality, same file names and node names
_level = None                           # the detail level inside `detail()`
SHADE_MAX = 1.07                       # a paint vertex colour of 1.0 stands for this much of the body colour
TAG = {"paint": 1.0, "glass": 2.0}     # uv.x for the gloss shader; everything else is matte (0)


def level():
    """The detail level in use: "max" (the car the player drives), "ultra", "high" or "medium".  Without the "ultra" car quality
    setting (main.py puts it in the environment, so the model workers see it too) nothing goes above "high"."""
    if os.environ.get("SK242_CAR_ULTRA") != "1":
        return "medium" if _level == "medium" else "high"
    return _level or "ultra"


def ultra():
    """Whether the detailed meshes are in use."""
    return level() in ("max", "ultra")


@contextmanager
def detail(name):
    """Build with the meshes of one detail level."""
    global _level
    before, _level = _level, name
    try:
        yield
    finally:
        _level = before


def mesh_file(name):
    """The model file of a vehicle at the detail level in use."""
    sketch = carsketch.path(name, level())
    if sketch:
        return sketch
    path = os.path.join(ULTRA_DIR, index()[name]["key"] + ".glb")
    return path if ultra() and os.path.exists(path) else os.path.join(DIR, index()[name]["key"] + ".glb")


@lru_cache(maxsize=None)
def differs(name, a, b):
    """Whether two detail levels of a vehicle are different models."""
    files = []
    for wanted in (a, b):
        with detail(wanted):
            files.append(mesh_file(name) if has(name) and not index()[name].get("built") else None)
    return files[0] != files[1]


@lru_cache(maxsize=None)
def index():
    """{vehicle name: {"key": file name, optional "scale", "rotor", "turret", "bed"}}; "sketch" marks a carsketch model"""
    try:
        with open(os.path.join(DIR, "index.json"), encoding="utf-8") as f:
            found = json.load(f)
    except FileNotFoundError:
        found = {}
    found.update((name, {"key": stem, "sketch": True}) for name, stem in carsketch.FILES.items() if carsketch.path(name))
    return found


def has(name):
    return name in index()


def load(name):
    if index()[name].get("sketch"):
        return carsketch.load(name, mesh_file(name))[:3]
    return _load(name, None if index()[name].get("built") else mesh_file(name))


@lru_cache(maxsize=128)
def _load(name, path):
    """(body, wheels, normals): body = [(material, positions (N,3), colours 0..1 or (u,v,-1) for lenses)], wheels = [(hub (3,), positions,
    colours)], normals = one (N,3) array or None per body entry."""
    if index()[name].get("built"):                   # the tanker's cab is made from primitives; it borrows the semi's wheels
        donor = load("Tir Rinfuz")[1]
        return tankercab.build([next((p, c) for hub, p, c in donor if hub[2] * s > 0) for s in (-1, 1)])
    with open(path, "rb") as f:
        data = f.read()
    size = struct.unpack_from("<I", data, 12)[0]
    gltf, blob = json.loads(data[20:20 + size]), data[28 + size:]

    def read(i, width=3):
        a = gltf["accessors"][i]
        v = gltf["bufferViews"][a["bufferView"]]
        return np.frombuffer(blob, np.float32, a["count"] * width, v["byteOffset"]).reshape(-1, width)

    def prims(node):
        parts = []
        for p in gltf["meshes"][node["mesh"]]["primitives"]:
            attrs = p["attributes"]
            material = gltf["materials"][p["material"]]
            col = read(attrs["COLOR_0"])
            if index()[name].get("lamp_texture") and "baseColorTexture" in material["pbrMetallicRoughness"]:
                # Route UVs through the same linear cuts as colours (stripes and moving doors).
                col = np.column_stack((read(attrs["TEXCOORD_0"], 2), np.full(len(col), -1, np.float32)))
            parts.append((material["name"], read(attrs["POSITION"]), col))
        return parts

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


def lamp_png(key):
    """Both levels embed the same lamp sheet. Decode it once per car type on the graphics thread."""
    with open(os.path.join(DIR, key + ".glb"), "rb") as f:
        f.seek(12)
        size = struct.unpack("<I", f.read(4))[0]
        f.seek(20)
        doc = json.loads(f.read(size))
        view = doc["bufferViews"][doc["images"][0]["bufferView"]]
        f.seek(28 + size + view["byteOffset"])
        return f.read(view["byteLength"])


def plate_mounts(name):
    return _plate_mounts(name, ultra())


@lru_cache(maxsize=None)
def _plate_mounts(name, detailed):
    """Light-gray trim plates at each body end: {front/rear x sign: (x, y, z, width, height)}."""
    if index().get(name, {}).get("sketch"):
        return carsketch.plates(name)
    if index().get(name, {}).get("built"):
        return {1: (3.006, 0.85, 0.0, 0.55, 0.14)}          # the tanker cab's bumper plate (tankercab.py)
    body = load(name)[0]
    if not body:
        return {}
    all_pos = np.concatenate([pos for _, pos, _ in body if len(pos)])
    ends = {1: float(all_pos[:, 0].max()), -1: float(all_pos[:, 0].min())}
    found = {1: [], -1: []}
    for material, pos, col in body:
        if material != "trim" or not len(pos):
            continue
        tri = pos.reshape(-1, 3, 3)
        rgb = col.reshape(-1, 3, 3).mean(1)
        lo, hi = tri.min(1), tri.max(1)
        normal = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-9)
        centre = tri.mean(1)
        spans = hi - lo
        grey = (rgb.min(1) > 0.38) & ((rgb.max(1) - rgb.min(1)) < 0.10) & (rgb.mean(1) < 0.86)
        shape = (np.abs(normal[:, 0]) > 0.88) & (spans[:, 0] < 0.14) & (spans[:, 1] < 0.24) & (spans[:, 2] < 0.62)
        for side, end in ends.items():
            near = lo[:, 0] > end - 0.4 if side > 0 else hi[:, 0] < end + 0.4
            keep = grey & shape & near & (centre[:, 1] > 0.25) & (centre[:, 1] < 1.8) & (np.abs(centre[:, 2]) < 0.35)
            found[side].extend(tri[keep])

    mounts = {}
    for side, tris in found.items():
        if not tris:
            continue
        tris = np.asarray(tris)
        parent = list(range(len(tris)))

        def root(i):
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i

        vertices = {}
        for i, t in enumerate(tris):
            for p in t:
                key = tuple(np.round(p, 3))
                if key in vertices:
                    a, b = root(i), root(vertices[key])
                    parent[b] = a
                else:
                    vertices[key] = i
        groups = {}
        for i in range(len(tris)):
            groups.setdefault(root(i), []).append(i)
        end = ends[side]
        candidates = []
        for ids in groups.values():
            points = tris[ids].reshape(-1, 3)
            lo, hi = points.min(0), points.max(0)
            width, height = hi[2] - lo[2], hi[1] - lo[1]
            cx, cy = (hi[2] + lo[2]) * 0.5, (hi[1] + lo[1]) * 0.5
            if (len(ids) >= 2 and 0.28 <= width <= 0.62 and 0.05 <= height <= 0.20
                    and hi[0] - lo[0] <= 0.14 and abs(cx) < 0.25 and 0.25 <= cy <= 1.8):
                x = hi[0] if side > 0 else lo[0]
                gap = end - x if side > 0 else x - end
                score = gap + abs(cx) * 0.2 + abs(width - 0.48) * 0.15 + abs(height - 0.12) * 0.1
                candidates.append((score, x, cy, cx, width, height))
        if candidates:
            _score, x, y, z, width, height = min(candidates)
            mounts[side] = (x, y, z, width, height)
    return mounts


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


STRIPE_GAP, STRIPE_EDGE = 0.042, 0.150        # racing stripes: from and to, as shares of the car's width, either side


def cut(name, planes):
    return _cut(name, planes, level())


@lru_cache(maxsize=64)
def _cut(name, planes, detailed):
    """The body with its triangles split along `planes` [(nx, ny, nz, c)], so that paint zones, stripes and door openings
    have straight edges: [(material, positions, colours, normals or None)]."""
    body, _, normals = load(name)
    out = []
    for (material, pos, col), normal in zip(body, normals):
        data = np.concatenate((pos, col, np.zeros_like(pos) if normal is None else normal), axis=1).reshape(-1, 3, 9)
        for plane in planes:
            d = data[:, :, :3] @ np.array(plane[:3], np.float32) - plane[3]
            crossing = (d.min(1) < -1e-4) & (d.max(1) > 1e-4)    # most triangles lie wholly on one side
            if not crossing.any():
                continue
            pieces = [data[~crossing]]
            for tri, dist in zip(data[crossing], d[crossing]):
                for sign in (-1.0, 1.0):                         # the part of the triangle on each side of the cut
                    part = []
                    for i in range(3):
                        a, b, da, db = tri[i - 1], tri[i], sign * dist[i - 1], sign * dist[i]
                        if (da >= 0) != (db >= 0):
                            part.append(a + (b - a) * da / (da - db))
                        if db >= 0:
                            part.append(b)
                    if len(part) >= 3:
                        pieces.append(np.array([(part[0], part[k], part[k + 1]) for k in range(1, len(part) - 1)], np.float32))
            data = np.concatenate(pieces)
        data = data.reshape(-1, 9).astype(np.float32)
        n = None
        if normal is not None:
            n = data[:, 6:9] / np.maximum(np.linalg.norm(data[:, 6:9], axis=1, keepdims=True), 1e-9)
        out.append((material, data[:, :3], data[:, 3:6], n))
    return out


def in_outline(points, outline):
    """Which points (N, 3) lie, seen from the side, inside the convex outline [(x, y)] (either winding)."""
    q = np.array(outline, np.float32)
    e = np.roll(q, -1, 0) - q
    side = e[None, :, 0] * (points[:, 1:2] - q[None, :, 1]) - e[None, :, 1] * (points[:, 0:1] - q[None, :, 0])
    return (side >= 0).all(1) | (side <= 0).all(1)


@carsketch.fact
def door_skin(name):
    """(outline, z of the body side there, cut depth) of the driver's door of a model, or None."""
    outline = cardoors.outline(name)
    if outline is None:
        return None
    pts = np.concatenate([p for _, p, _ in load(name)[0]])
    x, y = np.array(outline, np.float32).T
    near = pts[(pts[:, 0] > x.min() - 0.15) & (pts[:, 0] < x.max() + 0.15) & (pts[:, 1] > y.min()) & (pts[:, 1] < y.max())
               & (pts[:, 2] < 0)]
    side = float(np.percentile(near[:, 2], 8))
    return outline, side, min(-0.2, side + 0.38)


def door_mask(pos, skin):
    """Which triangles of vertices (N, 3) belong to the driver's door: inside its outline, on the driver's side, and not
    roof (a panel facing mostly up, above the window sill, stays on the body)."""
    tri = pos.reshape(-1, 3, 3)
    mid = tri.mean(1)
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    flat = np.abs(n[:, 1]) > 0.6 * np.maximum(np.linalg.norm(n, axis=1), 1e-12)
    outline, _side, cut_z = skin
    belt = outline[2][1]
    return in_outline(mid, outline) & (mid[:, 2] < cut_z) & ~(flat & (mid[:, 1] > belt + 0.12))


def roof_cut_y(name):
    """Clean horizontal plane height (m) for a two-tone roof cut on a car body, or None."""
    return _roof_cut_y(name, level())


@lru_cache(maxsize=256)
def _roof_cut_y(name, detailed):
    body = load(name)[0]
    paint_y = [pos[:, 1] for m, pos, _ in body if m == "paint" and len(pos)]
    if not paint_y:
        return None
    py = np.concatenate(paint_y)
    top = float(py.max())
    if top <= 0.6:
        return None
    cut_y = top * 0.93
    glass_y = [pos[:, 1] for m, pos, _ in body if m == "glass" and len(pos)]
    if glass_y:
        g_top = float(np.concatenate(glass_y).max())
        # Non-panoramic greenhouse: align the roof seam neatly just at the top window molding.
        if top * 0.86 <= g_top <= top * 0.975:
            cut_y = max(top * 0.915, min(top * 0.96, g_top - 0.008))
    return round(cut_y, 4)


def body_parts(name, paint, stripe=None, width=1.8, zones=None, door=None, roof=None):
    """(parts, tags): parts = [(positions, colours 0..255, True)] for gl3d._finish_arrays, tags = uv per vertex: material
    tag and packed normal (0 = none).
    zones = (cab back x, low y, roof y, box colour, low colour, roof colour): a big vehicle's paint in several colours.
    door = "open": the body without its driver's door; "leaf": only that door.
    roof = (roof_y, roof_colour): cleanly plane-cut two-tone roof above roof_y."""
    planes = []
    sketch = index()[name].get("sketch")
    if roof is not None:
        planes.append((0.0, 1.0, 0.0, round(float(roof[0]), 4)))
    if stripe is not None:
        planes += [(0.0, 0.0, 1.0, round(s * e * width, 4)) for e in (STRIPE_GAP, STRIPE_EDGE) for s in (-1, 1)]
    if zones is not None:
        planes += [(1.0, 0.0, 0.0, zones[0]), (0.0, 1.0, 0.0, zones[1]), (0.0, 1.0, 0.0, zones[2])]
    skin = door_skin(name) if door else None
    if skin is not None and not sketch:
        outline = skin[0]
        for (ax, ay), (bx, by) in zip(outline, outline[1:] + outline[:1]):
            planes.append((by - ay, ax - bx, 0.0, (by - ay) * ax + (ax - bx) * ay))
    parts, tags = [], []
    leaves = carsketch.load(name, mesh_file(name))[3] if skin is not None and sketch else None
    for i, (material, pos, col, normal) in enumerate(cut(name, tuple(planes))):
        if leaves is not None:                           # a sketch model's door is a part of its own
            if leaves[i] != (door == "leaf"):
                continue
        elif skin is not None:
            inside = door_mask(pos, skin)
            keep = np.repeat(inside if door == "leaf" else ~inside, 3)
            pos, col, normal = pos[keep], col[keep], None if normal is None else normal[keep]
        elif door == "leaf":
            continue
        if not len(pos):
            continue
        if col[0, 2] < 0:
            tags.append(col[:, :2] + np.array([3, 0], np.float32))
            parts.append((pos.copy(), np.full_like(col, 255), True))
            continue
        if material == "paint":
            rgb = col * np.asarray(paint, np.float32) * SHADE_MAX
            mid = pos.reshape(-1, 3, 3).mean(1)
            if roof is not None:
                roof_y, roof_c = roof
                at = np.repeat(mid[:, 1] > roof_y, 3)
                rgb[at] = col[at] * np.asarray(roof_c, np.float32) * SHADE_MAX
            if zones is not None:
                cab_x, low, roof_z, box_c, low_c, roof_c = zones
                for where, colour in (((mid[:, 0] < cab_x), box_c), ((mid[:, 1] > roof_z) & (mid[:, 0] >= cab_x), roof_c),
                                      ((mid[:, 1] < low), low_c)):
                    at = np.repeat(where, 3)
                    rgb[at] = col[at] * np.asarray(colour, np.float32) * SHADE_MAX
            if stripe is not None:
                tri = pos.reshape(-1, 3, 3)
                up = (np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])[:, 1] if normal is None
                      else normal.reshape(-1, 3, 3)[:, :, 1].mean(1))
                z = np.abs(mid[:, 2])
                at = np.repeat((up >= -0.35) & (z > STRIPE_GAP * width) & (z < STRIPE_EDGE * width), 3)
                rgb[at] = col[at] * np.asarray(stripe, np.float32) * SHADE_MAX
        else:
            rgb = col * 255
        parts.append((pos.copy(), rgb.astype(np.float32), True))
        tag = np.full(len(pos), TAG.get(material, 0.0), np.float32)
        if material == "trim" and index()[name].get("cabin"):
            # Cabin meshes reserve solid black trim triangles for the driver.
            driver = (col.reshape(-1, 3, 3) == 0).all(axis=(1, 2))
            tag.reshape(-1, 3)[driver] = -1.0
        tags.append(np.column_stack((tag, np.zeros_like(tag) if normal is None else pack_normals(normal))))
    return parts, np.concatenate(tags) if tags else np.zeros((0, 2), np.float32)


def wheel_parts(name):
    """All wheels in place, for models that carry their wheels (distant cars, wrecks)."""
    return [(pos + hub, col * 255, False) for hub, pos, col in load(name)[1]]


def axles(name):
    return _axles(name, level())


@lru_cache(maxsize=16)
def _axles(name, detailed):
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


@carsketch.fact
def axle_spots(name, header_only=False):
    """Front axle first: [(x, radius, track half-width)]."""
    # Model workers already have the wheel mesh. Physics needs only the node transforms.
    if not header_only or index()[name].get("built"):
        return [axle[:3] for axle in axles(name)]
    info = index()[name]
    if info.get("sketch"):
        hubs = carsketch.wheel_hubs(name, mesh_file(name))
    else:
        with open(mesh_file(name), "rb") as f:
            doc = carsketch.glb_header(f)
        scale = np.array(info.get("scale", (1, 1, 1)), np.float32)
        hubs = (np.array(node["translation"], np.float32) * scale for node in doc["nodes"] if node["name"] != "body")
    found = {}
    for x, y, z in hubs:
        a = found.setdefault(round(float(x), 3), [float(y), 0.0])
        a[1] = max(a[1], abs(float(z)))
    return [(x, radius, track) for x, (radius, track) in sorted(found.items(), reverse=True)]


@carsketch.fact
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
@lru_cache(maxsize=256)
def driver_eye(name):
    """Driver eye height (m above ground) derived from the model's front windshield glass band."""
    if not has(name):
        return None
    body, _, _ = load(name)
    all_y = np.concatenate([p[:, 1] for _, p, _ in body if len(p)])
    roof_y = float(all_y.max()) if len(all_y) else 0.0
    glass = [p for m, p, _ in body if m == "glass" and len(p)]
    if not glass:
        return max(1.32, roof_y * 0.84) if roof_y else None
    gp = np.concatenate(glass)
    # Double-decker buses have an upper-deck windshield; keep the lower-deck cab glass.
    if gp[:, 1].max() > 3.5:
        lower = gp[gp[:, 1] < 2.65]
        if len(lower) >= 6:
            gp = lower
    gx_max, gx_min = float(gp[:, 0].max()), float(gp[:, 0].min())
    front = gp[gp[:, 0] >= gx_max - max(0.6, (gx_max - gx_min) * 0.35)]
    if len(front) < 3:
        front = gp
    glo, ghi = float(front[:, 1].min()), float(front[:, 1].max())
    # If front glass extends down to a full-height bus door, anchor the lower edge near the dashboard beltline.
    if ghi - glo > 1.35:
        glo = max(glo, ghi - 1.05)
    eye = glo + (ghi - glo) * 0.72
    if roof_y and roof_y <= 3.5:
        eye = max(eye, min(roof_y - 0.14, roof_y * 0.84))
    return max(1.32, eye)


def lamps(name):
    """(headlight height, headlight half-spacing, tail light height, tail light half-spacing); None entries where absent."""
    out = []
    for end, material in ((1, "headlight"), (-1, "taillight")):
        box = _lamp(name, material, end)
        out += [None, None] if box is None else [float(box[0][1] + box[1][1]) / 2, float(box[0][2] + box[1][2]) / 2]
    return tuple(out)


@carsketch.fact
def lamp_positions(name):
    """(head_x, head_y, head_z, tail_x, tail_y, tail_z) from the actual rendered headlight/taillight geometry."""
    out = []
    for end, material in ((1, "headlight"), (-1, "taillight")):
        box = _lamp(name, material, end)
        if box is None:
            out += [None, None, None]
        else:
            lo, hi = box
            x = float(hi[0]) if end == 1 else float(lo[0])
            out += [x, float(lo[1] + hi[1]) * 0.5, float(lo[2] + hi[2]) * 0.5]
    return tuple(out)
