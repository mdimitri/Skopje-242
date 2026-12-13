"""Ultra building models: photo-fitted buildings from assets/buildings/*.json (SkopjeTexturizer/buildings/v1) replace the
matching buildings of the world when it loads (Поставки > Графика > Модели на згради = Ултра, applied after a restart).

Each asset building gives a lat/lon footprint, a "fitted" footprint with the wall steps (local metres, x east, z north), a
height and, per facade, colour bands and boxes (windows, glass, trim, balconies, doors) placed by u along the facade and v up
its height.  Matching needs no world rebuild: the asset footprint, projected with geo.project, is laid over the world's
per-building mesh records (chunk["lod"]: bbox + spans).  The matched spans are collapsed (degenerate triangles) and the Ultra
mesh is appended to the same chunk/material arrays, which World.mesh_arrays then serves from memory (virtual offsets).
Geometry is built in bulk with numpy; windows, panes and doors go to "glaz" (always drawn) and the rest of the facade pieces to MAT_KIT2, so the detail
setting and the far ring leave them out as they do for the procedural kit."""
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
VIRTUAL = 1 << 44                                           # mesh offsets at and above this live in World._ultra_blobs


def enabled():
    return os.environ.get("SK242_ULTRA_BLD", "1") != "0"


def _shade(nx, ny, nz):
    return np.clip(0.52 + 0.55 * np.maximum(0.0, nx * SUN[0] + ny * SUN[1] + nz * SUN[2]), 0.45, 1.12)


def load_assets(folder=DIR):
    out = {}
    for fn in sorted(glob.glob(os.path.join(folder, "**", "*.json"), recursive=True)):
        try:
            with open(fn, encoding="utf-8") as f:
                d = json.load(f)
        except Exception as e:  # noqa: BLE001 - a broken asset file must not stop the game
            print(f"[ultra] skipped {os.path.basename(fn)}: {e}")
            continue
        if not str(d.get("schema", "")).startswith("SkopjeTexturizer/buildings/"):
            continue
        for b in d.get("buildings") or []:
            out[b.get("id") or len(out)] = b                # the same building in several files: the later file wins
    return list(out.values())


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


def _walls(acc, ring, facs, h, base, bottom):
    """The fitted footprint extruded; each wall segment takes the colour bands (pieces) of the facade it lies on."""
    n = len(ring)
    a, b = ring, np.roll(ring, -1, 0)
    run = 0.0
    for i in range(n):
        (ax, az), (bx, bz) = a[i], b[i]
        ln = math.hypot(bx - ax, bz - az)
        if ln < 1e-3:
            continue
        nx, nz = (bz - az) / ln, -(bx - ax) / ln
        mx, mz = (ax + bx) / 2, (az + bz) / 2
        best, bu = None, 0.5
        for f in facs:                                      # nearest facade with the same facing
            (p0x, p0z), (p1x, p1z), fnx, fnz = f["g"]
            if fnx * nx + fnz * nz < 0.7:
                continue
            dx, dz = p1x - p0x, p1z - p0z
            L2 = dx * dx + dz * dz or 1.0
            u = ((mx - p0x) * dx + (mz - p0z) * dz) / L2
            uc = min(1.0, max(0.0, u))
            dist = math.hypot(p0x + dx * uc - mx, p0z + dz * uc - mz)
            if best is None or dist < best[0]:
                best, bu = (dist, f), uc
        f = best[1] if best and best[0] < 4.0 else None
        bands = []
        if f is not None:
            for p in f["src"].get("pieces") or ():
                if p.get("u0", 0) - 1e-6 <= bu <= p.get("u1", 1) + 1e-6:
                    bands.append((p.get("v0", 0.0), p.get("v1", 1.0), p.get("color_rgb") or f["col"]))
            bands = sorted(bands)
            if not bands:
                bands = [(0.0, 1.0, f["col"])]
        else:
            bands = [(0.0, 1.0, (176, 170, 160))]
        lo_y = bottom
        sh = float(_shade(nx, 0.0, nz))
        ua, ub = run, run + ln
        run += ln
        for k, (v0, v1, col) in enumerate(bands):
            y0 = lo_y if k == 0 else base + v0 * h
            y1 = base + v1 * h if k < len(bands) - 1 else base + h
            if y1 <= y0:
                continue
            mat, tb = _finish(col)
            uv = np.array([[ua, y0], [ub, y0], [ub, y1], [ua, y0], [ub, y1], [ua, y1]], np.float32) / 4.0   # 4 m texture repeat
            acc.quads(mat, np.array([[ax, y0, az]]), np.array([[bx, y0, bz]]), np.array([[bx, y1, bz]]), np.array([[ax, y1, az]]),
                      np.array([col], np.float64) / tb * sh, uv)


def _roof(acc, ring, h, base):
    """Flat roof (earcut) + a low parapet; other roof shapes are drawn flat too (none in the assets so far)."""
    import mapbox_earcut as earcut
    top = base + h
    idx = np.asarray(earcut.triangulate_float64(ring.astype(np.float64), np.array([len(ring)], np.uint32)), np.int64).reshape(-1, 3)
    if len(idx):
        p = ring[idx]                                        # (T, 3, 2)
        cr = (p[:, 1, 1] - p[:, 0, 1]) * (p[:, 2, 0] - p[:, 0, 0]) - (p[:, 1, 0] - p[:, 0, 0]) * (p[:, 2, 1] - p[:, 0, 1])
        p[cr < 0] = p[cr < 0][:, ::-1]                      # every triangle faces up
        p = p.reshape(-1, 2)
        pos = np.column_stack([p[:, 0], np.full(len(p), top), p[:, 1]])
        acc.tris(MAT_ROOF, pos, p / 6.0, np.tile([[153, 151, 148]], (len(p), 1)) * float(_shade(0, 1, 0)))
    ph = 0.95 if h > 8 else 0.35                             # parapet: outside face, inside face, top
    a, b = ring, np.roll(ring, -1, 0)
    d = b - a
    ln = np.maximum(np.hypot(d[:, 0], d[:, 1]), 1e-6)
    nx, nz = d[:, 1] / ln, -d[:, 0] / ln
    ai, bi = a - np.column_stack([nx, nz]) * 0.2, b - np.column_stack([nx, nz]) * 0.2
    Y0, Y1 = np.full(len(a), top), np.full(len(a), top + ph)
    c3 = lambda p, y: np.column_stack([p[:, 0], y, p[:, 1]])      # noqa: E731
    col = np.array([[150, 146, 140]], np.float64)
    acc.quads(MAT_PLAS, c3(a, Y0), c3(b, Y0), c3(b, Y1), c3(a, Y1), col * _shade(nx, 0, nz)[:, None])
    acc.quads(MAT_PLAS, c3(bi, Y0), c3(ai, Y0), c3(ai, Y1), c3(bi, Y1), col * _shade(-nx, 0, -nz)[:, None] * 0.9)
    acc.quads(MAT_PLAS, c3(a, Y1), c3(b, Y1), c3(bi, Y1), c3(ai, Y1), np.repeat(col * float(_shade(0, 1, 0)), len(a), 0))


def _wall_hit(px, pz, nx, nz, ring, fallback):
    """Distance along each element's facade normal from its point on the facade line to the fitted wall (the relief steps),
    so the element sits on the wall the walls() pass actually drew: (N,) metres; fallback where no wall faces that way."""
    A = ring
    D = np.roll(ring, -1, 0) - A
    L = np.maximum(np.hypot(D[:, 0], D[:, 1]), 1e-9)
    snx, snz = D[:, 1] / L, -D[:, 0] / L                     # outward normals of the wall segments
    den = nx[:, None] * D[None, :, 1] - nz[:, None] * D[None, :, 0]
    ax, az = A[None, :, 0] - px[:, None], A[None, :, 1] - pz[:, None]
    with np.errstate(divide="ignore", invalid="ignore"):
        t = (ax * D[None, :, 1] - az * D[None, :, 0]) / den
        sg = (ax * nz[:, None] - az * nx[:, None]) / den
    ok = (np.abs(den) > 1e-9) & (sg >= -0.02) & (sg <= 1.02) & (np.abs(t) < 4.0) & \
         (nx[:, None] * snx[None, :] + nz[:, None] * snz[None, :] > 0.5)
    t = np.where(ok, t, np.inf)
    k = np.argmin(np.abs(t), 1)
    best = t[np.arange(len(t)), k]
    return np.where(np.isfinite(best), best, fallback)


def _elements(acc, b, facs, h, base, ring):
    """Every facade element as a box on the wall: front, sides, top and underside (the back is in the wall).  The box stands on
    the drawn wall (ray to the fitted footprint): recessed elements (negative surface offset) come forward to it, projecting
    ones (balconies) reach out to their offset.  Glass (window panes = the darker trim inside a window, doors) samples the
    glazing half of the "glaz" atlas: glossy in the building shader and lit at night; frames and the rest its paint half."""
    els = b.get("facade_elements") or []
    if not els:
        return
    by_i = {f["src"].get("index", k): f for k, f in enumerate(facs)}
    wins = {}
    for e in els:
        if e.get("category") == "Window":
            wins.setdefault((e.get("facade_index"), round(float(e.get("u", 0)), 4), round(float(e.get("v", 0)), 3)), e)
    rows = []
    for e in els:
        f = by_i.get(e.get("facade_index"))
        if f is None:
            continue
        u, v = float(e.get("u", 0.5)), float(e.get("v", 0.5))
        rel = 0.0
        for s in f["src"].get("relief_sections") or ():
            if s.get("u0", 0) <= u <= s.get("u1", 1):
                rel = float(s.get("offset_m", 0.0))
                break
        cat = e.get("category")
        w, hh, dp = float(e.get("width", 1)), float(e.get("height", 1)), max(0.03, float(e.get("depth", 0.05)))
        so = float(e.get("surface_offset_m") or 0.0)
        win = wins.get((e.get("facade_index"), round(u, 4), round(v, 3)))
        pane = cat == "Trim" and win is not None and w < float(win.get("width", 0)) and hh < float(win.get("height", 0))
        glass = cat == "Door" or pane
        if pane:
            dp = max(dp, float(win.get("depth", 0.05)) + 0.015)  # just proud of its frame
        out = max(dp, so + dp) if e.get("family") == "projection" else dp
        rows.append((f["k"], u, v, w, hh, out, rel, *(e.get("color_rgb") or (150, 150, 150)), glass, cat == "Window"))
    if not rows:
        return
    R = np.array(rows, np.float64)
    G = np.array([facs[int(k)]["g"][0] + facs[int(k)]["g"][1] + (facs[int(k)]["g"][2], facs[int(k)]["g"][3]) for k in R[:, 0]])   # p0x p0z p1x p1z nx nz
    u, v, w, hh, dp, rel = R[:, 1], R[:, 2], R[:, 3], R[:, 4], R[:, 5], R[:, 6]
    col = R[:, 7:10] / PAINT_BASE
    glass = R[:, 10] > 0.5
    frame = (R[:, 11] > 0.5) & ~glass
    rest = ~glass & ~frame
    dx, dz = G[:, 2] - G[:, 0], G[:, 3] - G[:, 1]
    L = np.maximum(np.hypot(dx, dz), 1e-6)
    tx, tz = dx / L, dz / L
    nx, nz = G[:, 4], G[:, 5]
    px, pz = G[:, 0] + dx * u, G[:, 1] + dz * u
    off = _wall_hit(px, pz, nx, nz, ring, rel) + 0.01           # 1 cm off the wall: no z-fight with it
    cx, cz = px + nx * off, pz + nz * off
    cy = base + v * h
    y0, y1 = np.maximum(cy - hh / 2, base + 0.02), cy + hh / 2
    hw = w / 2

    def P(s, o, y):                                          # along tangent s, out along the normal o, height y
        return np.column_stack([cx + tx * s + nx * o, y, cz + tz * s + nz * o])

    L0, R0, Lf, Rf = P(-hw, 0, y0), P(hw, 0, y0), P(-hw, dp, y0), P(hw, dp, y0)
    L1, R1, Lf1, Rf1 = P(-hw, 0, y1), P(hw, 0, y1), P(-hw, dp, y1), P(hw, dp, y1)
    faces = (((Lf, Rf, Rf1, Lf1), nx, 0, nz),                # front
             ((L1, Lf1, Rf1, R1), 0 * nx, 1, 0 * nz),        # top
             ((L0, R0, Rf, Lf), 0 * nx, -1, 0 * nz),         # underside
             ((L0, Lf, Lf1, L1), -tx, 0, -tz),               # left side
             ((Rf, R0, R1, Rf1), tx, 0, tz))                 # right side
    for mat, m, uv in ((MAT_GLAZ, glass, GLASS_UV), (MAT_GLAZ, frame, KIT_UV), (MAT_KIT2, rest, KIT_UV)):   # trim/balconies: detail setting
        if not m.any():
            continue
        for (qa, qb, qc, qd), fx, fy, fz in faces:
            sh = _shade(np.broadcast_to(fx, m.shape)[m], fy, np.broadcast_to(fz, m.shape)[m])
            if fy < 0:
                sh = np.full(int(m.sum()), 0.55)
            acc.quads(mat, qa[m], qb[m], qc[m], qd[m], col[m] * np.reshape(sh, (-1, 1)), uv)


def mesh(b, world):
    """One asset building -> ({material: (pos, uv, col)}, ring, height) in game coordinates on the world's terrain."""
    fr = _frame(b)
    if fr is None:
        return None
    ox, oz = fr
    ring = _ring(b, ox, oz)
    if len(ring) < 3:
        return None
    h = float(b.get("height") or b.get("estimated_height") or 10.0)
    tz = world.th_v(ring[:, 0], ring[:, 1])
    base = float(np.mean(tz))
    bottom = float(min(tz.min(), base)) - 0.3
    facs = []
    for k, f in enumerate(b.get("facades") or ()):
        p0, p1, nrm = f.get("p0"), f.get("p1"), f.get("normal")
        if not (p0 and p1 and nrm):
            continue
        facs.append({"k": k, "src": f, "col": f.get("main_color_rgb") or (176, 170, 160),
                     "g": ((ox + p0[0], oz - p0[1]), (ox + p1[0], oz - p1[1]), float(nrm[0]), -float(nrm[1]))})
    for k, f in enumerate(facs):
        f["k"] = k
    acc = _Acc()
    _walls(acc, ring, facs, h, base, bottom)
    _roof(acc, ring, h, base)
    _elements(acc, b, facs, h, base, ring)
    return acc.out(), ring, h


def apply(world, folder=DIR):
    """Replace the world's matching buildings with the Ultra models.  Returns the number replaced."""
    if not os.path.isdir(folder) or not getattr(world, "chunks", None):
        return 0
    assets = load_assets(folder)
    if not assets:
        return 0
    S = world.chunk
    hide = {}                                                # (chunk, mat) -> [(start, count)]
    extra = {}                                               # (chunk, mat) -> [(pos, uv, col)]
    new_lods = {}                                            # chunk -> [(lo, hi, spans)]
    gone = {}                                                # chunk -> set(record index)
    n_done = 0
    for b in assets:
        try:
            got = mesh(b, world)
        except Exception as e:  # noqa: BLE001
            print(f"[ultra] {b.get('id')}: {e}")
            continue
        if not got:
            continue
        meshes, ring, h = got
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
                    if _pip((lo[0] + hi[0]) / 2, (lo[2] + hi[2]) / 2, ring):
                        hit.append(((cx, cz), ri, spans))
        if not hit:
            print(f"[ultra] {b.get('id')}: no matching building in the world")
            continue
        for ck, ri, spans in hit:
            gone.setdefault(ck, set()).add(ri)
            for mat, start, count in spans:
                hide.setdefault((ck, mat), []).append((start, count))
        for mat, arr in meshes.items():
            extra.setdefault((key, mat), []).append(arr)
        all_pos = np.concatenate([a[0] for a in meshes.values()])
        new_lods.setdefault(key, []).append((all_pos.min(0).tolist(), all_pos.max(0).tolist(), meshes))
        for bd in getattr(world, "buildings", ()):           # collision / roof landing: the Ultra height
            rx = [p[0] for p in bd["ring"]]
            rz = [p[1] for p in bd["ring"]]
            if _pip(sum(rx) / len(rx), sum(rz) / len(rz), ring):
                bd["h"] = h
        n_done += 1
    if not n_done:
        return 0
    blobs = getattr(world, "_ultra_blobs", None)
    if blobs is None:
        blobs = world._ultra_blobs = {}
    ends = {}
    for ck_mat in set(hide) | set(extra):
        ck, mat = ck_mat
        ch = world.chunks.get(ck)
        if ch is None:
            ch = world.chunks[ck] = {"b": [], "a": [], "r": [], "wl": [], "rail": [], "t": [], "x": [], "m": {}, "bb": None}
        if mat in ch["m"]:
            pos, uv, col = (np.array(a) for a in world.mesh_arrays(*ch["m"][mat]))
        else:
            pos, uv, col = np.zeros((0, 3), np.float32), np.zeros((0, 2), np.float32), np.zeros((0, 4), np.uint8)
        for start, count in hide.get(ck_mat, ()):
            pos[start:start + count] = 0                    # degenerate triangles, as billboards.filter_furniture_mesh does
        ends[ck_mat] = len(pos)
        adds = extra.get(ck_mat, ())
        if adds:
            pos = np.concatenate([pos] + [a[0] for a in adds])
            uv = np.concatenate([uv] + [a[1] for a in adds])
            col = np.concatenate([col] + [a[2] for a in adds])
        off = VIRTUAL + len(blobs)
        blobs[off] = (pos, uv, col)
        ch["m"][mat] = (off, len(pos))
    for ck, recs in gone.items():                            # the replaced buildings' LOD records go ...
        ch = world.chunks[ck]
        ch["lod"] = [r for i, r in enumerate(ch.get("lod", ())) if i not in recs]
    for ck, items in new_lods.items():                       # ... the Ultra ones come in, spans in the appended part
        ch = world.chunks[ck]
        cursor = {}
        for lo, hi, meshes in items:
            spans = []
            for mat, arr in meshes.items():
                st = ends[(ck, mat)] + cursor.get(mat, 0)
                spans.append((mat, st, len(arr[0])))
                cursor[mat] = cursor.get(mat, 0) + len(arr[0])
            ch.setdefault("lod", []).append((lo, hi, spans))
        bb = ch.get("bb")
        lo = np.min([r[0] for r in items], 0)
        hi = np.max([r[1] for r in items], 0)
        ch["bb"] = (float(lo[0]), float(lo[2]), float(hi[0]), float(hi[2]), float(hi[1])) if bb is None else (
            min(bb[0], float(lo[0])), min(bb[1], float(lo[2])), max(bb[2], float(hi[0])), max(bb[3], float(hi[2])), max(bb[4], float(hi[1])))
    print(f"[ultra] {n_done} of {len(assets)} asset buildings replaced")
    return n_done
