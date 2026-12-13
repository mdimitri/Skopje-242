"""Ultra building models: photo-fitted buildings from assets/buildings/**/*.json (SkopjeTexturizer/buildings/v1) replace the
matching buildings of the world when it loads.  Each asset file is meshed once into data/cache/ultra (bake(), worker
processes, only new or changed files); loading reads the small indexes and the vertex data streams in per chunk (Поставки > Графика > Модели на згради = Ултра, applied after a restart).

The geometry is a port of SkopjeTexturizer's own viewer (github.com/mdimitri/SkopjeTexturizer, frontend/js/viewer3d.js,
"fitted" view): facade pieces at their depth with closing strips (wings, recesses, terraces), roof spans as eave blocks with
canopies and overhangs swept along cross_roof, a flat cap at the deck height, and every facade element as a box at its surface
offset.  Checked vertex for vertex against that viewer run in node (2026-12-13).  Matching needs no world rebuild: the asset
footprint, projected with geo.project, is laid over the world's per-building mesh records (chunk["lod"]: bbox + spans); the
matched spans are collapsed and the Ultra mesh is appended to the same chunk/material arrays, which World.mesh_arrays then
serves from memory (virtual offsets).  Walls use the photo-facade finishes (plaster / brick / concrete by colour); glass
(panes, doors) the glazing half of "glaz"; trim and balconies MAT_KIT2 (left out by the detail setting)."""
import glob
import json
import math
import os

import numpy as np

from geo import project

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR = os.path.join(ROOT, "assets", "buildings")
MAT_ROOF, MAT_SOLID, MAT_GLAZ, MAT_KIT2 = 2, 3, 17, 18      # tools/build_world.py material ids
MAT_PLAS, MAT_CONCW, MAT_BRKW = 12, 13, 15                  # its photo-facade finishes (gl3d.surface_textures)
PAINT_BASE = 0.88                                           # tools/build_world.py: kit colours are divided by it
SUN = np.array([-0.45, 0.80, -0.40])
SUN = SUN / np.linalg.norm(SUN)
KIT_UV = (0.6, 0.2)                                         # paint half of the "glaz" atlas (gl3d.surface_textures), as build_world's kit
GLASS_UV = (0.25, 0.5)                                      # its glazing half: glossy by day, lit at night
VIRTUAL = 1 << 44                                           # mesh offsets at and above this are World._ultra (_Virtual) entries


def enabled():
    return os.environ.get("SK242_ULTRA_BLD", "1") != "0"


def _shade(nx, ny, nz):
    return np.clip(0.52 + 0.55 * np.maximum(0.0, nx * SUN[0] + ny * SUN[1] + nz * SUN[2]), 0.45, 1.12)


def _frame(b):
    """Asset local (x east, z north) -> game (x east, z south): a translation anchoring the footprint at its projected lat/lon."""
    ll = b.get("footprint_latlon") or []
    lo = b.get("footprint_local") or []
    if len(ll) < 3 or len(ll) != len(lo):
        return None
    g = np.array([project(p[0], p[1]) for p in ll], np.float64)
    l = np.asarray(lo, np.float64)
    return float(g[:, 0].mean() - l[:, 0].mean()), float(g[:, 1].mean() + l[:, 1].mean())


def _ring(b, ox, oz):
    r = b.get("fitted_footprint_local") or b.get("footprint_local")
    r = np.array([(ox + p[0], oz - p[1]) for p in r], np.float64)
    if len(r) > 1 and np.allclose(r[0], r[-1]):
        r = r[:-1]
    a = float(np.sum(r[:, 0] * np.roll(r[:, 1], -1) - np.roll(r[:, 0], -1) * r[:, 1]))
    return r if a > 0 else r[::-1]                          # positive x-z shoelace: outward normal of edge a->b is (dz, -dx)


def _pip(x, z, ring):
    inside = False
    n = len(ring)
    for i in range(n):
        x0, z0 = ring[i]
        x1, z1 = ring[(i + 1) % n]
        if (z0 > z) != (z1 > z) and x < x0 + (z - z0) * (x1 - x0) / (z1 - z0):
            inside = not inside
    return inside


class _Acc:
    def __init__(self):
        self.d = {}

    def quads(self, mat, a, b, c, d, col, uv=None):
        """N quads (arrays (N,3) corners a,b,c,d) as triangles a b c, a c d; col (N,3) 0..255 floats."""
        n = len(a)
        if not n:
            return
        pos = np.stack([a, b, c, a, c, d], 1).reshape(-1, 3).astype(np.float32)
        cc = np.empty((n * 6, 4), np.uint8)
        cc[:, :3] = np.repeat(np.clip(col, 0, 255), 6, 0)
        cc[:, 3] = 255
        u = np.zeros((n * 6, 2), np.float32) if uv is None else (np.tile(np.asarray(uv, np.float32), (n * 6, 1)) if np.ndim(uv) == 1 else uv)
        e = self.d.setdefault(mat, ([], [], []))
        e[0].append(pos); e[1].append(u); e[2].append(cc)

    def tris(self, mat, pos, uv, col):
        e = self.d.setdefault(mat, ([], [], []))
        cc = np.empty((len(pos), 4), np.uint8)
        cc[:, :3] = np.clip(col, 0, 255)
        cc[:, 3] = 255
        e[0].append(pos.astype(np.float32)); e[1].append(uv.astype(np.float32)); e[2].append(cc)

    def out(self):
        return {m: tuple(np.concatenate(x) for x in v) for m, v in self.d.items()}


def _finish(col):
    """Wall colour -> (facade material, its texture's mean): red-brown = brick, dark grey = bare concrete, else plaster.
    The building shader then gives them bump and roughness like the photo-fitted facades (gl3d.BUILD_FS)."""
    r, g, b = (float(c) for c in col[:3])
    if r > g + 25 and r > b + 30 and r < 215:
        return MAT_BRKW, 0.80
    if max(r, g, b) - min(r, g, b) < 18 and r < 120:
        return MAT_CONCW, 0.80
    return MAT_PLAS, 0.84


class _Geo:
    """A port of SkopjeTexturizer's own viewer (frontend/js/viewer3d.js, _createBuildingMesh / _createFacadeWall /
    _createRoofWings): the same quads in its Three.js frame (x east, y up, z = -north), moved into the game by (ox, base, oz)
    because the game's z is south.  Each quad keeps its colour; the sun shade comes from its normal turned away from the
    building centre (the viewer draws both sides unlit)."""

    def __init__(self, acc, ox, oz, base, cx, cz):
        self.acc, self.ox, self.oz, self.base, self.cx, self.cz = acc, ox, oz, base, cx, cz

    def quad(self, a, b, c, d, rgb, mat=None, k=1.0):
        P = np.array([a, b, c, d], np.float64)
        P[:, 0] += self.ox
        P[:, 1] += self.base
        P[:, 2] += self.oz
        n = np.cross(P[1] - P[0], P[2] - P[0])
        if np.linalg.norm(n) < 1e-9:
            n = np.cross(P[2] - P[0], P[3] - P[0])
        ln = np.linalg.norm(n)
        if ln < 1e-9:
            return
        n /= ln
        m = P.mean(0)
        if abs(n[1]) > 0.7:
            n = n if n[1] > 0 else -n
        elif n[0] * (m[0] - self.cx) + n[2] * (m[2] - self.cz) < 0:
            n = -n
        if mat is None:
            mat, tb = _finish(rgb)
        else:
            tb = 0.84 if mat == MAT_PLAS else 1.0
        along = (P[:, 0] * abs(n[2]) + P[:, 2] * abs(n[0])) if abs(n[1]) <= 0.7 else P[:, 0]
        vv = P[:, 1] if abs(n[1]) <= 0.7 else P[:, 2]
        uv4 = np.column_stack([along, vv]) / 4.0
        uv = uv4[[0, 1, 2, 0, 2, 3]].astype(np.float32)
        col = np.asarray(rgb[:3], np.float64) / tb * float(_shade(*n)) * k
        self.acc.quads(mat, P[None, 0], P[None, 1], P[None, 2], P[None, 3], col[None], uv)


def _facade_wall(g, f, height):
    """viewer3d._createFacadeWall: one quad per piece at its depth, plus the strips that close depth steps."""
    p0, p1, nr = f["p0"], f["p1"], f["normal"]
    dx, dz = p1[0] - p0[0], p1[1] - p0[1]
    pieces = f.get("pieces") or [{"u0": 0, "u1": 1, "v0": 0, "v1": 1, "offset_m": 0, "color_rgb": f.get("main_color_rgb")}]
    grid = {(pc["u0"], pc["v0"]): pc for pc in pieces}
    joined = bool(f.get("joined_corners"))

    def V(u, v, o):
        return (p0[0] + dx * u + nr[0] * o, v * height, -(p0[1] + dz * u + nr[1] * o))

    for pc in pieces:
        u0, v0, u1, v1 = pc["u0"], pc["v0"], pc["u1"], pc["v1"]
        d = pc.get("offset_m") or 0.0
        rgb = pc.get("color_rgb") or f.get("main_color_rgb") or (176, 170, 160)
        g.quad(V(u0, v0, d), V(u1, v0, d), V(u1, v1, d), V(u0, v1, d), rgb)

        def close(u, v, eu, ev, nd):
            if d != nd:
                g.quad(V(u, v, d), V(eu, ev, d), V(eu, ev, nd), V(u, v, nd), rgb, k=0.79 if u == eu else 0.88)
        nxt = grid.get((u1, v0))
        if nxt is not None or not joined:
            close(u1, v0, u1, v1, (nxt or {}).get("offset_m") or 0.0)
        if v1 != 1 or not joined:
            close(u0, v1, u1, v1, (grid.get((u0, v1)) or {}).get("offset_m") or 0.0)
        if u0 == 0 and not joined:
            close(u0, v0, u0, v1, 0.0)
        if v0 == 0 and not joined:
            close(u0, v0, u1, v0, 0.0)


def _roof_wings(g, facade, deck, rear, faces):
    """viewer3d._createRoofWings: per roof span a block from the deck up to the span's eave (left_m/right_m), its canopy,
    an optional overhang; paired eaves (rear = the face that borrows this one's depth) are swept across the building along
    the measured cross_roof profile."""
    def point(u, y, d, opposite=False):
        f = rear if opposite else facade
        p0, p1, n = f["p0"], f["p1"], f["normal"]
        t = 1 - u if opposite else u
        return [p0[0] + (p1[0] - p0[0]) * t + n[0] * d, y, -(p0[1] + (p1[1] - p0[1]) * t + n[1] * d)]

    section = facade.get("cross_roof") or []
    corner = facade.get("cross_roof_corner")
    ends = [f for f in faces if f is not facade and f.get("cross_roof_camera")]
    st = {"tint": (89, 96, 106)}

    def quad(a, b, c, d, shade):
        g.quad(a, b, c, d, st["tint"], MAT_PLAS, shade)

    def roof_top(a, b, c, d, slab):
        saved = st["tint"]
        if slab:
            st["tint"] = (89, 96, 106)
        g.quad(a, b, c, d, st["tint"], MAT_ROOF, 1.12)
        st["tint"] = saved

    for s in facade["roof_spans"]:
        u0, u1, l, r = s["u0"], s["u1"], s["left_m"], s["right_m"]
        depth = s.get("offset_m") or 0.0

        def block(front, back, y0, y1, top0, top1, far=False):
            join = rear is not None and back is None
            if join and section:
                slab = y0 != deck

                def sample(u, y, t):
                    a_, e_ = point(u, y, front), point(u, y, front, True)
                    p = [x + (e_[i] - x) * t for i, x in enumerate(a_)]
                    if corner:
                        at_end, split, x, z = corner
                        w = (u if at_end else 1 - u) * min(t / split, (1 - t) / (1 - split))
                        first, last = point(at_end, y, 0), point(at_end, y, 0, True)
                        p[0] += w * (x - first[0] - split * (last[0] - first[0]))
                        p[2] += w * (-z - first[2] - split * (last[2] - first[2]))
                    return p
                prev = None
                for t, rise in section:
                    a = sample(u0, y0 + (rise if slab else 0), t)
                    b = sample(u1, y1 + (rise if slab else 0), t)
                    c = sample(u1, top1 + rise, t)
                    d = sample(u0, top0 + rise, t)
                    if t in (0, 1):
                        quad(a, b, c, d, 1)
                    if prev:
                        e, f, gg, j = prev
                        roof_top(d, c, gg, j, back is None and y0 != deck)
                        quad(a, b, f, e, .56)

                        def edge(u, p, q, r_, s_):
                            if not slab and u in (0, 1):
                                ref = facade["p0"] if u == 0 else facade["p1"]
                                dist = lambda ff: min(math.hypot(v[0] - ref[0], v[1] - ref[1]) for v in (ff["p0"], ff["p1"]))  # noqa: E731
                                side = next((ff for ff in ends if dist(ff) < facade["length"] * .35), None)
                                if side is None:
                                    return quad(p, q, r_, s_, .72)
                                sdx, sdz = side["p1"][0] - side["p0"][0], side["p1"][1] - side["p0"][1]
                                v = (((p[0] + q[0]) / 2 - side["p0"][0]) * sdx + (-(p[2] + q[2]) / 2 - side["p0"][1]) * sdz) / (sdx * sdx + sdz * sdz)
                                rgb = next((k_["color_rgb"] for k_ in side.get("pieces") or () if k_["v1"] == 1 and k_["u0"] <= v <= k_["u1"]), None)
                                if rgb:
                                    g.quad(p, q, r_, s_, rgb)
                                    return
                            quad(p, q, r_, s_, .72)
                        edge(u0, a, e, j, d)
                        edge(u1, b, f, gg, c)
                    prev = (a, b, c, d)
                return
            dab = back if back is not None else (front if join else -4.5)
            a, b = point(u0, y0, front, far), point(u1, y1, front, far)
            c, d = point(u1, top1, front, far), point(u0, top0, front, far)
            o = far or join
            e, f = point(u0, y0, dab, o), point(u1, y1, dab, o)
            gg, j = point(u1, top1, dab, o), point(u0, top0, dab, o)
            quad(a, b, c, d, 1)
            quad(e, f, gg, j, 1 if join else .8)
            quad(a, e, j, d, .72)
            quad(b, f, gg, c, .72)
            roof_top(d, c, gg, j, back is None and y0 != deck)
            quad(a, b, f, e, .56)

        st["tint"] = tuple(s.get("color_rgb") or (89, 96, 106))
        if s.get("overhang_m"):
            block(depth + s["overhang_m"], depth, s["soffit_m"], s["soffit_m"], l - .32, r - .32)
            if rear is not None:
                block(depth + s["overhang_m"], depth, s["soffit_m"], s["soffit_m"], l - .32, r - .32, True)
            st["tint"] = tuple(facade.get("main_color_rgb") or (176, 170, 160))
        block(depth, None, deck, deck, l - .32, r - .32)
        st["tint"] = tuple(s.get("fascia_rgb") or (89, 96, 106))
        block(s.get("canopy_m") or 0.0, None, l - .32, r - .32, l, r)


def _roof_cap(acc, fp, h, ox, oz, base, rgb):
    """viewer3d roof polygon cap at the deck height (+2 cm)."""
    import mapbox_earcut as earcut
    ring = np.array([(ox + p[0], oz - p[1]) for p in fp], np.float64)
    if len(ring) > 1 and np.allclose(ring[0], ring[-1]):
        ring = ring[:-1]
    idx = np.asarray(earcut.triangulate_float64(ring, np.array([len(ring)], np.uint32)), np.int64).reshape(-1, 3)
    if not len(idx):
        return
    p = ring[idx]
    cr = (p[:, 1, 1] - p[:, 0, 1]) * (p[:, 2, 0] - p[:, 0, 0]) - (p[:, 1, 0] - p[:, 0, 0]) * (p[:, 2, 1] - p[:, 0, 1])
    p[cr < 0] = p[cr < 0][:, ::-1]
    p = p.reshape(-1, 2)
    pos = np.column_stack([p[:, 0], np.full(len(p), base + h + 0.02), p[:, 1]])
    acc.tris(MAT_ROOF, pos, p / 6.0, np.tile([rgb], (len(p), 1)) * float(_shade(0, 1, 0)))


def _elements(acc, b, height, h, ox, oz, base, fp):
    """viewer3d facade_elements: a box width x height x depth whose back is surface_offset_m (+8 mm) out from the facade line
    (else its piece's offset + 3.5 cm), centred at u and v x (full height on faces with roof spans, else the deck).  Glass
    (window panes = the darker trim inside a window, doors) samples the glazing half of the "glaz" atlas: glossy in the
    building shader and lit at night; frames stay paint; the rest of the pieces go to MAT_KIT2 (the detail setting)."""
    els = b.get("facade_elements") or []
    facs = {f.get("index", k): f for k, f in enumerate(b.get("facades") or ())}
    wins = {}
    for e in els:
        if e.get("category") == "Window":
            wins[(e.get("facade_index"), round(float(e.get("u", 0)), 4), round(float(e.get("v", 0)), 3))] = e
    if fp is not None and len(fp) >= 3:
        xs, zs = [q[0] for q in fp], [q[1] for q in fp]
        rcx, rcz = (min(xs) + max(xs)) / 2, (min(zs) + max(zs)) / 2
    else:
        rcx = rcz = 0.0
    rows = []
    for e in els:
        w, hh, dp = float(e.get("width", 1)), float(e.get("height", 1)), max(0.02, float(e.get("depth", 0.05)))
        col = e.get("color_rgb") or (150, 150, 150)
        cat = e.get("category")
        if e.get("mount") == "roof":
            rows.append((rcx, h + max(0.05, hh) * 0.5, rcz, 1.0, 0.0, 0.0, 0.0, w, hh, dp, -dp / 2, *col, 0, 0))
            continue
        f = facs.get(e.get("facade_index"))
        if f is None:
            continue
        u, v = float(e.get("u", 0.5)), float(e.get("v", 0.5))
        p0, p1, nr = f["p0"], f["p1"], f["normal"]
        dx, dz = p1[0] - p0[0], p1[1] - p0[1]
        L = max(0.01, math.hypot(dx, dz))
        y = (height if (f.get("roof_spans") or f.get("cross_roof_camera")) else h) * v
        so = e.get("surface_offset_m")
        if so is None:
            pc = next((q for q in f.get("pieces") or () if q["u0"] <= u <= q["u1"] and q["v0"] <= v <= q["v1"]), None)
            off = ((pc or {}).get("offset_m") or 0.0) + 0.035
        else:
            off = float(so) + 0.008
        win = wins.get((e.get("facade_index"), round(u, 4), round(v, 3)))
        pane = cat == "Trim" and win is not None and w < float(win.get("width", 0)) and hh < float(win.get("height", 0))
        rows.append((p0[0] + dx * u, y, p0[1] + dz * u, dx / L, dz / L, nr[0], nr[1], w, hh, dp, off, *col,
                     1 if (pane or cat == "Door") else 0, 1 if cat == "Window" else 0))
    if not rows:
        return
    R = np.array(rows, np.float64)
    # asset local (x east, z north) -> game (x east, z south)
    cx, cy, cz = ox + R[:, 0], base + R[:, 1], oz - R[:, 2]
    tx, tz, nx, nz = R[:, 3], -R[:, 4], R[:, 5], -R[:, 6]
    w, hh, dp, off = R[:, 7], R[:, 8], R[:, 9], R[:, 10]
    col = R[:, 11:14] / PAINT_BASE
    glass = R[:, 14] > 0.5
    frame = (R[:, 15] > 0.5) & ~glass
    rest = ~glass & ~frame
    y0, y1, hw = cy - hh / 2, cy + hh / 2, w / 2

    def P(s, o, y):
        return np.column_stack([cx + tx * s + nx * o, y, cz + tz * s + nz * o])

    b0, f0 = off, off + dp
    L0, R0, Lf, Rf = P(-hw, b0, y0), P(hw, b0, y0), P(-hw, f0, y0), P(hw, f0, y0)
    L1, R1, Lf1, Rf1 = P(-hw, b0, y1), P(hw, b0, y1), P(-hw, f0, y1), P(hw, f0, y1)
    faces = (((Lf, Rf, Rf1, Lf1), nx, 0, nz),
             ((L1, Lf1, Rf1, R1), 0 * nx, 1, 0 * nz),
             ((L0, R0, Rf, Lf), 0 * nx, -1, 0 * nz),
             ((L0, Lf, Lf1, L1), -tx, 0, -tz),
             ((Rf, R0, R1, Rf1), tx, 0, tz),
             ((R0, L0, L1, R1), -nx, 0, -nz))               # back: recessed elements are seen through their wall opening
    for mat, m, uv in ((MAT_GLAZ, glass, GLASS_UV), (MAT_GLAZ, frame, KIT_UV), (MAT_KIT2, rest, KIT_UV)):
        if not m.any():
            continue
        for (qa, qb, qc, qd), fx, fy, fz in faces:
            sh = _shade(np.broadcast_to(fx, m.shape)[m], fy, np.broadcast_to(fz, m.shape)[m])
            if fy < 0:
                sh = np.full(int(m.sum()), 0.55)
            acc.quads(mat, qa[m], qb[m], qc[m], qd[m], col[m] * np.reshape(sh, (-1, 1)), uv)


def mesh(b, world=None):
    """One asset building -> ({material: (pos, uv, col)}, footprint ring in game coordinates, height), as SkopjeTexturizer's
    viewer draws it in its "fitted" view, standing on the world's terrain."""
    fr = _frame(b)
    if fr is None:
        return None
    ox, oz = fr
    ring = _ring(b, ox, oz)
    if len(ring) < 3:
        return None
    fp = b.get("fitted_footprint_local") or b.get("footprint_local")
    height = max(2.0, float(b.get("height") or 12.0))
    faces = b.get("facades") or []
    spans = [s for f in faces for s in (f.get("roof_spans") or ())]
    h = min([height] + [min(s["left_m"], s["right_m"]) - 0.4 for s in spans])
    tz = world.th_v(ring[:, 0], ring[:, 1]) if world is not None else None
    base = float(np.mean(tz)) if tz is not None else 0.0        # the cache bakes at 0: apply() lifts each building onto the terrain
    acc = _Acc()
    g = _Geo(acc, ox, oz, base, float(ring[:, 0].mean()), float(ring[:, 1].mean()))
    for f in faces:
        if not (f.get("p0") and f.get("p1") and f.get("normal")):
            continue
        _facade_wall(g, f, h)
        if f.get("roof_spans") and f.get("depth_donor_face") is None:
            rear = next((q for q in faces if q.get("depth_donor_face") == f.get("index") and q.get("roof_spans")), None)
            _roof_wings(g, f, h, rear, faces)
    _roof_cap(acc, fp, h, ox, oz, base, (71, 85, 105) if b.get("status") == "reconstructed" else (148, 150, 156))
    skirt = float(min(tz.min(), base)) - 0.3 if tz is not None else base   # the walls start at v=0: a plinth down to the lowest ground
    if skirt < base - 0.05:
        a_, b_ = ring, np.roll(ring, -1, 0)
        for (ax, az), (bx, bz) in zip(a_, b_):
            g.quad((ax - ox, skirt - base, az - oz), (bx - ox, skirt - base, bz - oz), (bx - ox, 0.0, bz - oz), (ax - ox, 0.0, az - oz),
                   (110, 108, 104), MAT_CONCW)
    _elements(acc, b, height, h, ox, oz, base, fp)
    return acc.out(), ring, max(height, max([max(s["left_m"], s["right_m"]) for s in spans] or [0]))


CODE_VERSION = 3                                            # bump when mesh() changes: every cached asset file is rebaked
CACHE = os.path.join(ROOT, "data", "cache", "ultra")


def _key(path):
    import hashlib
    st = os.stat(path)
    return hashlib.sha1(f"{os.path.abspath(path)}|{st.st_size}|{st.st_mtime_ns}|{CODE_VERSION}".encode()).hexdigest()[:20]


def _bake_file(path, out_bin):
    """Worker: mesh every building of one asset file (at base 0) into out_bin -> index records.  Layout per mesh as the
    world's blob: pos float32 n*3, uv float32 n*2, col uint8 n*4."""
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
    except Exception as e:  # noqa: BLE001
        return {"error": str(e), "items": []}
    if not str(d.get("schema", "")).startswith("SkopjeTexturizer/buildings/"):
        return {"error": "not a SkopjeTexturizer buildings file", "items": []}
    items, off = [], 0
    tmp = out_bin + ".tmp"
    with open(tmp, "wb") as f:
        for b in d.get("buildings") or []:
            try:
                got = mesh(b)
            except Exception as e:  # noqa: BLE001 - one broken building must not lose the file
                print(f"[ultra] {b.get('id')}: {e}")
                continue
            if not got:
                continue
            meshes, ring, h = got
            mats, lo, hi = {}, None, None
            for mat, (pos, uv, col) in sorted(meshes.items()):
                n = len(pos)
                if not n:
                    continue
                f.write(np.ascontiguousarray(pos, np.float32).tobytes())
                f.write(np.ascontiguousarray(uv, np.float32).tobytes())
                f.write(np.ascontiguousarray(col, np.uint8).tobytes())
                mats[int(mat)] = (off, n)
                off += n * 24
                l_, h_ = pos.min(0), pos.max(0)
                lo = l_ if lo is None else np.minimum(lo, l_)
                hi = h_ if hi is None else np.maximum(hi, h_)
            if mats:
                items.append({"id": b.get("id"), "ring": ring.round(3).tolist(), "h": h, "mats": mats,
                              "lo": lo.tolist(), "hi": hi.tolist()})
    os.replace(tmp, out_bin)
    return {"items": items}


def bake(folder=DIR, cache=CACHE, workers=None):
    """Bring the binary cache up to date with the asset folder -> [(bin path, index)] in file order.  Only new or changed
    files are meshed, in parallel worker processes; cache files of assets that are gone are deleted."""
    files = sorted(glob.glob(os.path.join(folder, "**", "*.json"), recursive=True))
    os.makedirs(cache, exist_ok=True)
    want, todo = [], []
    for fn in files:
        k = _key(fn)
        bin_, idx = os.path.join(cache, k + ".bin"), os.path.join(cache, k + ".json")
        want.append((fn, bin_, idx))
        if not (os.path.isfile(bin_) and os.path.isfile(idx)):
            todo.append((fn, bin_, idx))
    if todo:
        import time
        t0 = time.perf_counter()
        n = workers or max(1, min(len(todo), (os.cpu_count() or 2) - 1))
        if n > 1:
            import multiprocessing as mp
            from concurrent.futures import ProcessPoolExecutor
            import sys
            main = sys.modules.get("__main__")
            mf = getattr(main, "__file__", None)
            try:
                if mf is not None:
                    del main.__file__                       # spawned workers must not re-run main.py (as modelpool.start)
                with ProcessPoolExecutor(n, mp_context=mp.get_context("spawn")) as ex:
                    res = list(ex.map(_bake_file, [t[0] for t in todo], [t[1] for t in todo]))
            except Exception as e:  # noqa: BLE001 - no worker processes here: bake on this one
                print(f"[ultra] worker processes failed ({e}); baking in this process")
                n, res = 1, [_bake_file(t[0], t[1]) for t in todo]
            finally:
                if mf is not None:
                    main.__file__ = mf
        else:
            res = [_bake_file(t[0], t[1]) for t in todo]
        for (fn, _b, idx), r in zip(todo, res):
            if r.get("error"):
                print(f"[ultra] skipped {os.path.basename(fn)}: {r['error']}")
            with open(idx, "w", encoding="utf-8") as f:
                json.dump(r, f)
        print(f"[ultra] baked {len(todo)} asset file(s) in {time.perf_counter() - t0:.1f}s on {n} process(es)")
    keep = {os.path.basename(p) for _f, b_, i_ in want for p in (b_, i_)}
    for old in os.listdir(cache):
        if old not in keep and not old.endswith(".tmp"):
            try:
                os.remove(os.path.join(cache, old))
            except OSError:
                pass
    out = []
    for _fn, bin_, idx in want:
        try:
            with open(idx, encoding="utf-8") as f:
                out.append((bin_, json.load(f).get("items") or []))
        except Exception as e:  # noqa: BLE001
            print(f"[ultra] cache index unreadable ({e}): {idx}")
    return out


class _Virtual:
    """World.mesh_arrays for (chunk, material) arrays that hold Ultra buildings: the original arrays with the replaced
    buildings collapsed, then the cached Ultra meshes, read from their memory-mapped cache file and lifted onto the terrain
    only when something asks (the streamer bakes the chunk, LOD captures ...).  A few assembled chunks are kept."""

    def __init__(self, world):
        import threading
        from collections import OrderedDict
        self.w, self.entries, self.maps, self.lru, self.lock = world, {}, {}, OrderedDict(), threading.Lock()

    def add(self, orig, hides, adds):
        off = VIRTUAL + len(self.entries)
        self.entries[off] = (orig, hides, adds)
        return off

    def _map(self, path):
        m = self.maps.get(path)
        if m is None:
            m = self.maps[path] = np.memmap(path, dtype=np.uint8, mode="r")
        return m

    def get(self, off):
        with self.lock:
            hit = self.lru.get(off)
            if hit is not None:
                self.lru.move_to_end(off)
                return hit
        orig, hides, adds = self.entries[off]
        parts = []
        if orig is not None:
            pos, uv, col = (np.array(a) for a in self.w.mesh_arrays(*orig))
            for start, count in hides:
                pos[start:start + count] = 0                # degenerate triangles, as billboards.filter_furniture_mesh does
            parts.append((pos, uv, col))
        for item in adds:
            if item[0] == "mem":
                parts.append(item[1])
                continue
            _k, path, o, n, base = item
            mm = self._map(path)
            pos = np.frombuffer(mm[o:o + n * 12], np.float32).reshape(n, 3) + np.array([0.0, base, 0.0], np.float32)
            uv = np.frombuffer(mm[o + n * 12:o + n * 20], np.float32).reshape(n, 2)
            col = np.frombuffer(mm[o + n * 20:o + n * 24], np.uint8).reshape(n, 4)
            parts.append((pos, uv, col))
        out = tuple(np.concatenate([p[i] for p in parts]) for i in range(3))
        with self.lock:
            self.lru[off] = out
            while len(self.lru) > 24:
                self.lru.popitem(last=False)
        return out


def _skirt(ring, base, bottom):
    """Plinth from the walls' foot (base) down to the lowest ground under the footprint."""
    a, b = ring, np.roll(ring, -1, 0)
    n = len(a)
    A0 = np.column_stack([a[:, 0], np.full(n, bottom), a[:, 1]])
    B0 = np.column_stack([b[:, 0], np.full(n, bottom), b[:, 1]])
    B1 = np.column_stack([b[:, 0], np.full(n, base), b[:, 1]])
    A1 = np.column_stack([a[:, 0], np.full(n, base), a[:, 1]])
    pos = np.stack([A0, B0, B1, A0, B1, A1], 1).reshape(-1, 3).astype(np.float32)
    col = np.empty((len(pos), 4), np.uint8)
    col[:] = (88, 86, 83, 255)
    return pos, np.zeros((len(pos), 2), np.float32), col


def apply(world, folder=DIR, cache=CACHE):
    """Replace the world's matching buildings with the cached Ultra models.  Only indexes are read here; vertex data
    streams in per chunk through World.mesh_arrays.  Returns the number replaced."""
    if not os.path.isdir(folder) or not getattr(world, "chunks", None):
        return 0
    for old in glob.glob(os.path.join(getattr(world, "path", "") or "", "start_ultra*.pkl")):
        try:                                                 # the earlier per-model meshes kept next to the world (eda36e5d)
            os.remove(old)
        except OSError:
            pass
    files = bake(folder, cache)
    by_id = {}
    for bin_, items in files:                                # the same building in several files: the later file wins
        for it in items:
            by_id[it.get("id") or (bin_, len(by_id))] = (bin_, it)
    if not by_id:
        return 0
    S = world.chunk
    buildings = getattr(world, "buildings", ())
    mid = np.array([(sum(p[0] for p in r) / len(r), sum(p[1] for p in r) / len(r)) for r in (bd["ring"] for bd in buildings)],
                   np.float64).reshape(-1, 2)                # ring centres, once: only those inside an asset's box are tested
    hide, extra, new_lods, gone = {}, {}, {}, {}
    n_done = 0
    for bin_, it in by_id.values():
        ring = np.asarray(it["ring"], np.float64)
        x0, z0 = ring.min(0)
        x1, z1 = ring.max(0)
        key = (math.floor((x0 + x1) / 2 / S), math.floor((z0 + z1) / 2 / S))
        hit = []
        for cx in range(int(x0 // S) - 1, int(x1 // S) + 2):
            for cz in range(int(z0 // S) - 1, int(z1 // S) + 2):
                ch = world.chunks.get((cx, cz))
                for ri, (lo, hi, spans) in enumerate((ch or {}).get("lod", ())):
                    if ri in gone.get((cx, cz), ()):
                        continue
                    mx, mz = (lo[0] + hi[0]) / 2, (lo[2] + hi[2]) / 2
                    if x0 <= mx <= x1 and z0 <= mz <= z1 and _pip(mx, mz, ring):
                        hit.append(((cx, cz), ri, spans))
        if not hit:
            continue
        tz = world.th_v(ring[:, 0], ring[:, 1])
        base = float(np.mean(tz))
        bottom = float(min(tz.min(), base)) - 0.3
        for ck, ri, spans in hit:
            gone.setdefault(ck, set()).add(ri)
            for mat, start, count in spans:
                hide.setdefault((ck, mat), []).append((start, count))
        spans_ = {}
        for mat, (o, n) in it["mats"].items():
            mat = int(mat)
            extra.setdefault((key, mat), []).append(("bin", bin_, o, n, base))
            spans_[mat] = n
        if bottom < base - 0.05:
            sk = _skirt(ring, base, bottom)
            extra.setdefault((key, MAT_CONCW), []).append(("mem", sk))
            spans_[MAT_CONCW] = spans_.get(MAT_CONCW, 0) + len(sk[0])
        lo = [it["lo"][0], it["lo"][1] + base, it["lo"][2]]
        hi = [it["hi"][0], it["hi"][1] + base, it["hi"][2]]
        new_lods.setdefault(key, []).append((lo, hi, spans_))
        for i in np.flatnonzero((mid[:, 0] >= x0) & (mid[:, 0] <= x1) & (mid[:, 1] >= z0) & (mid[:, 1] <= z1)).tolist():
            if _pip(mid[i, 0], mid[i, 1], ring):             # collision / roof landing: the Ultra height
                buildings[i]["h"] = it["h"]
        n_done += 1
    if not n_done:
        return 0
    virt = getattr(world, "_ultra", None)
    if virt is None:
        virt = world._ultra = _Virtual(world)
    ends = {}
    for ck_mat in set(hide) | set(extra):
        ck, mat = ck_mat
        ch = world.chunks.get(ck)
        if ch is None:
            ch = world.chunks[ck] = {"b": [], "a": [], "r": [], "wl": [], "rail": [], "t": [], "x": [], "m": {}, "bb": None}
        orig = ch["m"].get(mat)
        n0 = orig[1] if orig else 0
        adds = extra.get(ck_mat, [])
        n_add = sum(a[3] if a[0] == "bin" else len(a[1][0]) for a in adds)
        ends[ck_mat] = n0
        ch["m"][mat] = (virt.add(orig, hide.get(ck_mat, []), adds), n0 + n_add)
    for ck, recs in gone.items():                            # the replaced buildings' LOD records go ...
        ch = world.chunks[ck]
        ch["lod"] = [r for i, r in enumerate(ch.get("lod", ())) if i not in recs]
    for ck, items in new_lods.items():                       # ... the Ultra ones come in, spans in the appended part
        ch = world.chunks[ck]
        cursor = {}
        for lo, hi, counts in items:
            spans = []
            for mat, n in counts.items():
                st = ends[(ck, mat)] + cursor.get(mat, 0)
                spans.append((mat, st, n))
                cursor[mat] = cursor.get(mat, 0) + n
            ch.setdefault("lod", []).append((lo, hi, spans))
        bb = ch.get("bb")
        lo = np.min([r[0] for r in items], 0)
        hi = np.max([r[1] for r in items], 0)
        ch["bb"] = (float(lo[0]), float(lo[2]), float(hi[0]), float(hi[2]), float(hi[1])) if bb is None else (
            min(bb[0], float(lo[0])), min(bb[1], float(lo[2])), max(bb[2], float(hi[0])), max(bb[3], float(hi[2])), max(bb[4], float(hi[1])))
    print(f"[ultra] {n_done} of {len(by_id)} asset buildings replaced")
    return n_done
