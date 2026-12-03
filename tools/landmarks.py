"""Dedicated models for Skopje's major civic and historical landmarks."""
import math

import numpy as np

from furniture import G
from worship import EAST, Mesh, frame


BY_ID = {
    618009929: "cross",       # Millennium Cross platform
    28214683: "parliament",   # Assembly Palace
    32855407: "government",   # Government House
    32490009: "post",         # Central Post Office
}

STONE, WHITE, CONCRETE = (190, 180, 160), (226, 222, 210), (164, 164, 158)
ROOF, GLASS, STEEL = (92, 100, 106), (66, 94, 112), (182, 184, 180)


def kind(tags, oid):
    k = BY_ID.get(oid)
    return {"k": k} if k else None


def build(spec, ring):
    c, A, _N, L, W, fill = frame(ring, EAST)
    if fill < 0.35 or min(L, W) < 3.0:
        return None
    spec.update(c=c.tolist(), A=A.tolist(), L=L, W=W)
    spec["h"] = {"cross": 68.0, "parliament": 29.0, "government": 24.0, "post": 23.0}[spec["k"]]
    return spec


def height(spec):
    return spec["h"]


def _bar(m, a, b, width, col):
    """Square-section lattice strut between two local (n, along, up) points."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    axis = b - a
    axis /= np.linalg.norm(axis) or 1.0
    ref = np.array((0.0, 0.0, 1.0))
    if abs(float(axis @ ref)) > 0.95:
        ref = np.array((0.0, 1.0, 0.0))
    u = np.cross(axis, ref)
    u /= np.linalg.norm(u) or 1.0
    v = np.cross(axis, u)
    corners = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    for i, (su, sv) in enumerate(corners):
        tu, tv = corners[(i + 1) % 4]
        p0 = a + (su * u + sv * v) * width / 2
        p1 = a + (tu * u + tv * v) * width / 2
        q0 = b + (su * u + sv * v) * width / 2
        q1 = b + (tu * u + tv * v) * width / 2
        out = su * u + sv * v
        m.quad(tuple(p0), tuple(p1), tuple(q1), tuple(q0), col, tuple(out))


def _cross(m):
    # The 24 m platform supports a 66 m steel lattice cross, 42 m across its arms.
    m.rect(-10.5, 10.5, -10.5, 10.5, 0.0, 1.2, STONE)
    m.rect(-7.5, 7.5, -7.5, 7.5, 1.2, 2.0, (156, 154, 148))
    y0, y1, arm_y, arm_w = 2.0, 68.0, 47.0, 42.0
    for depth in (-1.35, 1.35):
        for side in (-1, 1):
            _bar(m, (side * 1.0, depth, y0), (side * 1.0, depth, y1), 0.58, STEEL)
        for y in np.arange(y0, y1, 4.0):
            yb = min(float(y + 4.0), y1)
            _bar(m, (-1.0, depth, float(y)), (1.0, depth, float(y)), 0.42, STEEL)
            _bar(m, (-1.0, depth, float(y)), (1.0, depth, yb), 0.34, STEEL)
            _bar(m, (1.0, depth, float(y)), (-1.0, depth, yb), 0.34, STEEL)
        # Two trussed arms form the horizontal bar; bracing repeats at 3.5 m bays.
        n = arm_w / 2
        for side in (-1, 1):
            for h in (arm_y - 2.4, arm_y + 2.4):
                _bar(m, (side * 1.0, depth, h), (side * n, depth, h), 0.52, STEEL)
            for j in range(1, int(n / 3.5) + 1):
                q = min(n, j * 3.5)
                _bar(m, (side * q, depth, arm_y - 2.4), (side * q, depth, arm_y + 2.4), 0.32, STEEL)
                _bar(m, (side * q, depth, arm_y - 2.4), (side * min(n, q + 3.5), depth, arm_y + 2.4), 0.32, STEEL)
                _bar(m, (side * q, depth, arm_y + 2.4), (side * min(n, q + 3.5), depth, arm_y - 2.4), 0.32, STEEL)
        for side in (-1, 1):
            _bar(m, (side * n, depth, arm_y - 2.4), (side * n, depth, arm_y + 2.4), 0.48, STEEL)
    for side in (-1, 1):
        for y in (y0 + 1.0, arm_y - 2.4, arm_y + 2.4, y1 - 1.0):
            _bar(m, (side * 1.0, -1.35, y), (side * 1.0, 1.35, y), 0.3, STEEL)


def _government(m, L, W):
    hw, hl = W * 0.46, L * 0.46
    m.rect(-hw, hw, -hl, hl, 0.0, 2.3, (196, 190, 176))
    m.rect(-hw * 0.94, hw * 0.94, -hl * 0.91, hl * 0.91, 2.3, 18.2, WHITE)
    # Current neoclassical frontage wraps the 1970s modernist government building.
    m.rect(-hw * 0.94, hw * 0.94, hl * 0.45, hl * 0.92, 18.2, 22.0, (212, 208, 198))
    m.rect(-hw * 0.96, hw * 0.96, -hl * 0.98, -hl * 0.84, 18.2, 18.9, WHITE)
    ncol = max(8, min(14, int(W / 6.0)))
    front = -hl * 0.91 - 1.6
    for i in range(ncol):
        n = -hw * 0.82 + (hw * 1.64) * i / (ncol - 1)
        m.prism(m.ngon(n, front, 0.62, 8, math.pi / 8), 2.8, 17.7, WHITE)
        m.rect(n - 0.95, n + 0.95, front - 0.35, front + 0.35, 2.5, 3.0, STONE)
        m.rect(n - 0.95, n + 0.95, front - 0.35, front + 0.35, 17.7, 18.3, STONE)
    m.gable(-hw * 0.86, hw * 0.86, -hl * 0.98, -hl * 0.83, 18.8, 4.1, WHITE, WHITE)
    # Recessed windows remain opaque at night and give the wings a readable rhythm.
    for y in (5.0, 9.0, 13.0):
        for i in range(12):
            n = -hw * 0.84 + hw * 1.68 * i / 11
            m.rect(n - 0.85, n + 0.85, hl * 0.905, hl * 0.92, y, y + 2.1, GLASS)
            a = -hl * 0.91
            m.rect(n - 0.85, n + 0.85, a - 0.08, a + 0.02, y, y + 2.1, GLASS)


def _parliament(m, L, W):
    hw, hl = W * 0.43, L * 0.43
    m.rect(-hw, hw, -hl, hl, 0.0, 2.0, (174, 170, 160))
    m.rect(-hw * 0.95, hw * 0.95, -hl * 0.92, hl * 0.92, 2.0, 15.0, (218, 210, 192))
    m.rect(-hw * 0.76, hw * 0.76, -hl * 0.78, hl * 0.72, 15.0, 20.5, WHITE)
    # A central assembly hall and the two flanking halls rise above the low wings.
    for n, a, r, drum_h, dome_h in ((0.0, 0.0, min(W, L) * 0.19, 3.0, 5.3),
                                    (-W * 0.25, L * 0.05, min(W, L) * 0.095, 1.5, 3.0),
                                    (W * 0.25, L * 0.05, min(W, L) * 0.095, 1.5, 3.0)):
        m.prism(m.ngon(n, a, r, 12, math.pi / 12), 20.0, 20.0 + drum_h, (218, 210, 192), top=False)
        m.dome(n, a, 20.0 + drum_h, r * 1.06, dome_h, (112, 120, 128), k=12, rings=4)
    front = -hl * 0.92 - 1.0
    m.rect(-13.0, 13.0, front - 4.5, front + 1.0, 2.0, 14.8, (205, 198, 180))
    m.rect(-4.0, 4.0, front - 0.05, front + 0.12, 3.0, 11.0, (72, 82, 88))
    for i in range(6):
        n = -11.0 + i * 4.4
        m.prism(m.ngon(n, front, 0.5, 8, math.pi / 8), 2.4, 14.2, (224, 218, 202))
    m.rect(-14.0, 14.0, front - 4.7, front + 1.0, 14.2, 15.0, (204, 196, 180))
    for i in range(11):
        n = -hw * 0.82 + hw * 1.64 * i / 10
        m.rect(n - 1.0, n + 1.0, -hl * 0.925, -hl * 0.895, 4.1, 12.5, GLASS)
        m.rect(n - 1.0, n + 1.0, hl * 0.895, hl * 0.925, 4.1, 12.5, GLASS)
    for y in (3.4, 14.8):
        m.rect(-hw * 0.97, hw * 0.97, -hl * 0.94, hl * 0.94, y, y + 0.35, STONE)


def _post(m, L, W):
    hw, hl = W * 0.46, L * 0.46
    m.rect(-hw, hw, -hl, hl, 0.0, 2.4, (142, 142, 138))
    # Sculptural concrete wings surround a round central counter hall.
    m.rect(-hw * 0.95, -W * 0.18, -hl * 0.88, hl * 0.85, 2.4, 16.0, CONCRETE)
    m.rect(W * 0.18, hw * 0.95, -hl * 0.88, hl * 0.85, 2.4, 16.0, CONCRETE)
    m.rect(-W * 0.35, W * 0.35, hl * 0.32, hl * 0.9, 2.4, 18.0, (150, 150, 146))
    radius = min(W, L) * 0.22
    m.prism(m.ngon(0, -L * 0.03, radius, 20, math.pi / 20), 2.4, 14.7, (152, 152, 148))
    m.dome(0, -L * 0.03, 14.7, radius * 1.03, 4.7, (114, 122, 128), k=20, rings=5)
    # Eight radial concrete petals recall the lotus form of Konstantinov's counter hall.
    for i in range(8):
        a = i * math.pi / 4
        ca, sa = math.cos(a), math.sin(a)
        r0, r1 = radius * 0.72, min(W, L) * 0.47
        pts = [(ca * r0 - sa * radius * 0.34, -L * 0.03 + sa * r0 + ca * radius * 0.34),
               (ca * r1 - sa * radius * 0.7, -L * 0.03 + sa * r1 + ca * radius * 0.7),
               (ca * r1 + sa * radius * 0.7, -L * 0.03 + sa * r1 - ca * radius * 0.7),
               (ca * r0 + sa * radius * 0.34, -L * 0.03 + sa * r0 - ca * radius * 0.34)]
        m.prism(pts, 15.0, 18.0, (172, 172, 166))
    # Service cores rise behind the hall; circular porthole-like windows break up the concrete wings.
    for n, a in ((-W * 0.31, L * 0.2), (W * 0.31, L * 0.2), (-W * 0.31, -L * 0.45), (W * 0.31, -L * 0.45)):
        m.prism(m.ngon(n, a, 2.7, 12), 2.4, 22.0, (136, 138, 136))
    for side in (-1, 1):
        n = side * hw * 0.83
        for y in (5.0, 9.0, 13.0):
            for i in range(7):
                a = -hl * 0.78 + hl * 1.55 * i / 6
                m.rect(n - 0.9, n + 0.9, a - 0.09, a + 0.09, y, y + 1.7, (70, 78, 82))


def mesh(spec, shade):
    c, A = np.asarray(spec["c"]), np.asarray(spec["A"])
    m = Mesh(c, A, np.array([-A[1], A[0]]), shade)
    k, L, W = spec["k"], spec["L"], spec["W"]
    if k == "cross":
        _cross(m)
    elif k == "government":
        _government(m, L, W)
    elif k == "parliament":
        _parliament(m, L, W)
    else:
        _post(m, L, W)
    pos = np.asarray(m.P, np.float32).reshape(-1, 3)
    return pos, np.zeros((len(pos), 2), np.float32), np.asarray(m.C, np.uint8).reshape(-1, 4)


def build_kale(areas, add, chunk_of, terrain_h):
    """Approximate the missing mapped Kale wall line from its OSM fortress woodland perimeter."""
    area = next((a for a in areas if a.get("id") == 1213902423), None)
    if not area:
        return []
    ring = area["outer"]
    meshes, posts = {}, []
    cumulative = 0.0
    tower_at = 0.0
    for a, b in zip(ring, ring[1:] + ring[:1]):
        dx, dz = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dx, dz)
        if length < 1.0:
            continue
        yaw = math.atan2(dz, dx)
        count = max(1, int(math.ceil(length / 5.0)))
        for i in range(count):
            t0, t1 = i / count, (i + 1) / count
            x0, z0 = a[0] + dx * t0, a[1] + dz * t0
            x1, z1 = a[0] + dx * t1, a[1] + dz * t1
            x, z = (x0 + x1) / 2, (z0 + z1) / 2
            ground = float(terrain_h(x, z))
            g = meshes.setdefault(chunk_of(x, z), G())
            tower = cumulative + length * t0 >= tower_at
            if tower:
                tower_at += 34.0
            wall_h = 6.8 if not tower else 8.6
            g.box(x, ground + wall_h / 2, z, length / count + 0.12, wall_h, 2.5 if not tower else 4.2,
                  (184, 174, 151), yaw)
            if not tower:
                g.box(x, ground + 6.8, z, length / count + 0.12, 0.35, 2.7, (202, 190, 164), yaw)
                for q in (0.25, 0.75):
                    mx, mz = x0 + (x1 - x0) * q, z0 + (z1 - z0) * q
                    g.box(mx, ground + 7.15, mz, 0.8, 1.0, 2.7, (202, 190, 164), yaw)
            posts.append((x, z, 2.8 if not tower else 3.2, ground - 0.5, ground + (9.5 if tower else 8.5)))
        cumulative += length
    for cell, g in meshes.items():
        pos, uv, col = g.out()
        add(cell, 3, pos, uv, col)
    return posts
