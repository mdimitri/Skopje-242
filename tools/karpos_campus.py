"""Technical campus of Karpoš. Official FEIT brochures 2017 p.23 and 65th
anniversary p.22, MF website, FINKI handbook p.81, Dron2026 and OSM.
Exterior study. Roof pitches, garden furniture and unrecorded openings
are interpretations. No advertising or source photographs included.
"""

import math
import sys
from pathlib import Path
import numpy as np
import shapely as sh

sys.path[:0] = ["src", "tools"]
from karpos_arena import site, door, stair, glazing, IVORY, SEAM, METAL, SLAB
from centar_facade import Building, Wall
from centar_river import Part
from centar_ministries import walls
from centar_ground import polygons, triangles
from square_kit import MeshBuilder, write_ultra_asset
import paving

RED = (143, 50, 45)
BURGUNDY = (117, 48, 42)
CLAY = (149, 96, 72)
SMOKE = (64, 65, 68)
GLASS = (68, 88, 96)
SAGE = (136, 148, 132)
LIGHT = (247, 224, 184)
STONE = (178, 164, 143)
CAMPUS = dict(district="Карпош", address="Руѓер Бошковиќ", status="Technical campus")
BLOCKS = {
    14634: (1313451291, "FEITWest"),
    15009: (1312769903, "FEITEast"),
    15010: (1313451295, "TMFPortico"),
    14656: (7831823, "FEIT"),
    14464: (35829314, "FEITAnnex"),
    15046: (7845991, "TMF"),
    14630: (1312769901, "FEITLink"),
    14664: (35829344, "FINKIEast"),
    15004: (1213613588, "FINKIWest"),
    14470: (37626725, "Mechanical"),
    **{14465 + j: (37626720 + j, "Teaching") for j in range(5)},
}


class Plot:
    """Registered in the local orthogonal axes of each faculty wing."""

    def __init__(self, w, k):
        self.k = k
        self.q = list(w.buildings[k]["ring"])
        self.m = Building(self.q)
        self.w = w
        self.base = float(w.th_v(*np.array(self.q).T).mean())
        a, b, c = sh.Polygon(self.q).minimum_rotated_rectangle.exterior.coords[:3]
        e = np.subtract(b, a)
        if abs(e[0]) < abs(e[1]):
            e = np.subtract(c, b)
        e *= np.sign(e[0]) / np.linalg.norm(e)
        self.B = np.array([e, [-e[1], e[0]]])
        local = np.array(self.q) @ self.B.T
        self.origin = local.min(0) @ self.B
        self.X, self.Z = np.ptp(local, 0)
        self.extra = {}

    def p(self, x, z):
        return self.origin + np.array((x, z)) @ self.B

    def xyz(self, x, y, z):
        a, b = self.p(x, z)
        return a, y, b

    def wall(self, edge, mesh=None):
        x, z = self.X, self.Z
        a, b, c = [
            ((0, 0), (x, 0), (0, -1)),
            ((x, 0), (x, z), (x + 1, 0)),
            ((x, z), (0, z), (0, z + 1)),
            ((0, z), (0, 0), (-1, 0)),
        ][edge]
        return Wall(mesh or self.m, self.p(*a), self.p(*b), self.p(*c))

    def save(self, out):
        code, label = BLOCKS[self.k]
        write_ultra_asset(
            self.m,
            f"osm_{code}_{label}",
            self.m.cx,
            self.m.cz,
            self.q,
            out_root=out,
            freestanding=False,
            night_attr="_WINDOW_ID",
            extra=dict(noStairs=True, noSkirt=True, solids=self.m.solids, **self.extra),
            **CAMPUS,
        )


def vent(w, x, h, d):
    w.bar(x - 0.47, x + 0.47, h, h + 0.55, d, d + 0.39, METAL)
    for t in range(5):
        w.quad(x - 0.42, x + 0.17, h + 0.07 + t * 0.088, h + 0.105 + t * 0.088, d + 0.428, SEAM)
    w.quad(x + 0.28, x + 0.41, h + 0.12, h + 0.25, d + 0.428, SMOKE)


def sash(w, c, y, width, height, d, seed, pale=IVORY):
    a, b = c - width / 2, c + width / 2
    w.quad(a - 0.12, b + 0.12, y - 0.12, y + height + 0.13, d, SMOKE)
    tint = [GLASS, (73, 91, 97), (81, 100, 111), (74, 81, 87)][seed % 4]
    w.quad(a, b, y, y + height, d + 0.024, tint, mat=2, light=w.m.pane())
    for u in (a - 0.08, c - 0.028, b):
        w.bar(u, u + 0.066, y - 0.036, y + height, d + 0.05, d + 0.16, pale, ends=False)
    for h in (y + height - 0.47, y + height):
        w.quad(a - 0.078, b + 0.07, h, h + 0.064, d + 0.17, pale)
    w.bar(a - 0.13, b + 0.13, y - 0.123, y - 0.044, d + 0.004, d + 0.233, pale, ends=False)
    if seed % 8 == 0:
        w.quad(a, c - 0.055, y + 0.15, y + height - 0.51, d + 0.08, (164, 163, 151))
    if seed % 11 == 3:
        w.m.face(
            [
                w.at(t, v, dep)
                for t, v, dep in [
                    (c + 0.065, y + height - 0.45, d + 0.36),
                    (b, y + height - 0.45, d + 0.36),
                    (b, y + height - 0.04, d + 0.17),
                    (c + 0.065, y + height - 0.04, d + 0.17),
                ]
            ],
            (83, 103, 116),
            (w.n[0], 0, w.n[1]),
            mat=2,
        )


def hip(m, q, y, h, col):
    # Four roof slopes over a rectangular plan, with a folded ridge.
    a, b, c, d = np.asarray(q)
    if math.dist(a, b) < math.dist(b, c):
        a, b, c, d = b, c, d, a
    e = (b - a) / math.dist(a, b)
    cut = min(math.dist(a, d) * 0.4, math.dist(a, b) * 0.4)
    p = (a + d) * 0.5 + e * cut
    r = (b + c) * 0.5 - e * cut

    def v(pt, i):
        return pt[0], y + i, pt[1]

    for pts in [
        [v(a, 0), v(b, 0), v(r, h), v(p, h)],
        [v(c, 0), v(d, 0), v(p, h), v(r, h)],
        [v(a, 0), v(d, 0), v(p, h)],
        [v(b, 0), v(c, 0), v(r, h)],
    ]:
        m.face(pts, col, (0, 1, 0))
    for u, vv in [(a, p), (b, r), (d, p), (c, r)]:
        m.pipe(v(u, 0.03), v(vv, h + 0.03), 0.077, 0.077, col, n=6)
    m.pipe(v(p, h + 0.065), v(r, h + 0.065), 0.106, 0.106, col, n=6)
    for u, t, left, right in [(a, b, p, r), (d, c, p, r)]:
        for i in np.linspace(0.035, 0.965, math.ceil(math.dist(p, r) / 0.73)):
            k = left + (right - left) * i
            foot = u + e * np.dot(k - u, e)
            m.pipe(v(foot, 0.021), v(k, h + 0.021), 0.032, 0.032, col, n=4)


def courtyard_roofs(plot, voids, y, col):
    # True roof voids with internal facades. Both faculties have two
    # planted courts. The 1950s annex has one and the eastern wing two.
    x, z = plot.X, plot.Z
    m = plot.m
    ranges = [(0, *voids[0][:1])] + [(v[2], t[0]) for v, t in zip(voids, voids[1:])] + [(voids[-1][2], x)]

    def rect(a, b, c, d):
        return [plot.p(*p) for p in [(a, b), (c, b), (c, d), (a, d)]]

    for i, (a, b) in enumerate(ranges):
        hip(m, rect(a, 0, b, z), y, 2.1 if y > 11 else 1.35, col if i % 2 == 0 else tuple(v * 0.93 for v in col))
    for j, (a, b, c, d) in enumerate(voids):
        hip(m, rect(a, 0, c, b), y, 1.31, col)
        hip(m, rect(a, d, c, z), y, 1.31, col)
        q = rect(a, b, c, d)
        for wall in walls(m, q):
            # Invert the wall normal to face INTO the court.
            inner = Wall(m, wall.a, wall.a + wall.t * wall.L, np.mean(q, 0))
            inner.quad(0, inner.L, -1.7, y, 0, IVORY)
            for h in np.arange(1.05, y - 2, 3.54):
                glazing(inner, 0.3, inner.L - 0.3, h, h + 1.93, 0.079, 1.7)
            inner.bar(0, inner.L, y - 0.19, y + 0.08, -0.09, 0.24, SMOKE)
        m.face([(u, 0.79, v) for u, v in q], (85, 104, 75), (0, 1, 0))


def portal(p, w, u, width, steps=4, run=0.54, landing=2.24, canopy=True):
    ground = p.w.th(*w.at(u, 0, landing + steps * run)[::2]) - p.base + 0.04
    y = ground + 0.158 * steps
    door(w, u - width * 0.38, u + width * 0.38, y, 0.27)
    if steps:
        stair(w, u - width / 2, u + width / 2, landing, steps, y, run, rail=True)
    if canopy:
        w.bar(u - width * 0.61, u + width * 0.61, y + 3.45, y + 3.72, 0.1, landing + 0.84, RED)
        for t in np.linspace(-width * 0.39, width * 0.39, 4):
            w.bar(u + t - 0.29, u + t + 0.29, y + 3.39, y + 3.45, 0.95, 1.31, LIGHT, light=p.m.pane())
    print(
        BLOCKS[p.k][1],
        np.round(w.at(u, 0, landing + steps * run + 2.2)[::2], 2),
        np.round(w.at(u, 0, 1.26)[::2], 2),
        round(y + p.base, 2),
    )
    return y


def faculty(p):
    x, z = p.X, p.Z
    main = p.k == 14656
    levels = 4 if main else 3
    top = 4.32 + (levels - 1) * 3.54
    for i in range(4):
        w = p.wall(i)
        l = w.L
        w.quad(0, l, -1.62, top, 0, RED if main else (180, 154, 124))
        w.bar(0, l, -1.62, 0.45, -0.04, 0.17, SEAM)
        w.bar(0, l, top - 0.23, top + 0.02, -0.11, 0.38, BURGUNDY)
        if main and i == 0:
            w.bar(0, l, 4.14, top - 0.2, 0, 0.32, IVORY)
        if main and i == 1:
            w.bar(2, l - 2, 4.1, top - 0.2, 0, 0.32, IVORY)
        n = round((l - 6.2) / 4.21)
        pitch = (l - 6.2) / n
        for k in range(n):
            u = 3.1 + (k + 0.5) * pitch
            if (i == 0 and abs(u - (25.19 if main else 28.09)) < 6.56) or (
                i == 2 and main and abs(u - l / 2) < 4.1
            ):
                pass
            else:
                sash(w, u, 1.08, pitch - 0.61, 2.1, 0.09, k + 2 * i)
                if k % 4 == 1:
                    vent(w, u, 0.51, 0.19)
            for floor in range(1, levels):
                h = 4.57 + (floor - 1) * 3.54
                if main:
                    w.bar(u - pitch / 2, u + pitch / 2, h - 0.37, h + 3.12, 0.025, 0.411, (212, 213, 209))
                    sash(w, u - 0.34, h + 0.36, pitch - 0.93, 2.32, 0.482, 13 * k + floor * 7 + i)
                    # Pale external sunbreakers, individually supported.
                    w.bar(u + pitch / 2 - 0.71, u + pitch / 2 - 0.07, h - 0.12, h + 2.42, 0.448, 0.693, IVORY)
                    for v in np.arange(h + 0.06, h + 2.39, 0.182):
                        w.quad(u + pitch / 2 - 0.672, u + pitch / 2 - 0.09, v, v + 0.054, 0.722, (129, 139, 145))
                else:
                    w.bar(u - pitch / 2, u + pitch / 2, h - 0.4, h + 0.16, 0, 0.22, STONE)
                    sash(w, u, h + 0.38, pitch - 0.73, 2.21, 0.13, 17 * k + floor * 3 + i)
                    if (k + floor) % 5 == 0:
                        vent(w, u + 0.66, h + 0.18, 0.36)
        for u in (1.19, l - 1.19):
            p.m.pipe(w.at(u, 0.09, 0.21), w.at(u, top, 0.21), 0.074, 0.074, BURGUNDY, n=7)
            w.bar(u - 0.28, u + 0.28, top - 0.51, top - 0.14, 0.1, 0.4, SEAM)
        if i == 0:
            u = 25.19 if main else 28.09
            # Recessed portico with dark soffit, glass doors and wheelchair strip.
            y = portal(p, w, u, 10.55 if main else 5.96, 5, 0.55, 2.87)
            for s in (-1, 1):
                t = u + s * (5.45 if main else 3.26)
                w.bar(t - 0.13, t + 0.13, y - 0.86, y + 3.5, 2.57, 2.81, IVORY)
                p.m.solid(*w.at(t, 0, 2.68)[::2], 0.18, y - 0.91, y + 3.48)
            if main:
                w.bar(18.12, 32.13, 3.98, 4.27, 0.1, 4.53, RED)
                for t in np.arange(18.2, 32, 0.24):
                    w.bar(t, t + 0.066, 4.26, 4.32, 0.1, 4.54, BURGUNDY)
                # Constant slope meets the fifth tread at its upper end.
                a, b = 30.99, 32.64
                bottom = p.w.th(*w.at((a + b) / 2, 0, 10.36)[::2]) - p.base + 0.04
                w.bar(a, b, -0.32, y, -0.12, 2.87, SLAB)
                p.m.face(
                    [
                        w.at(t, v, d)
                        for t, v, d in [(a, y, 2.87), (b, y, 2.87), (b, bottom, 10.36), (a, bottom, 10.36)]
                    ],
                    SLAB,
                    (0, 1, 0),
                )
                for t in (a, b):
                    p.m.face(
                        [w.at(t, v, d) for v, d in [(y, 2.87), (bottom, 10.36), (-0.39, 10.36), (-0.39, 2.87)]],
                        STONE,
                        (w.t[0], 0, w.t[1]),
                        double_sided=True,
                    )
                    p.m.pipe(w.at(t, y + 0.86, 2.87), w.at(t, bottom + 0.86, 10.36), 0.033, 0.033, SEAM, n=7)
                    for s in np.linspace(0, 1, 23):
                        h = y * (1 - s) + bottom * s
                        v = 2.87 + 7.49 * s
                        p.m.solid(*w.at(t, 0, v)[::2], 0.061, h, h + 0.91)
                        if round(s * 22) % 4 == 0:
                            p.m.pipe(w.at(t, h, v), w.at(t, h + 0.86, v), 0.028, 0.028, SEAM, n=6)
    voids = (
        [(8.35, 10.1, 22.17, 28.46), (38.53, 10.1, 52.61, 28.46)]
        if main
        else [(9.3, 9.52, 23.49, 28.43), (52.94, 9.52, 69.97, 28.4)]
    )
    courtyard_roofs(p, voids, top, RED if main else CLAY)
    for u in [5.7, x - 5.7] if main else [27, 48]:
        p.wall(0).bar(u - 1.28, u + 1.28, top, top + 2.71, -11.2, -7.76, METAL)
        p.wall(0).bar(u - 1.36, u + 1.36, top + 2.72, top + 2.86, -11.3, -7.61, SMOKE)


def extension(p, plots):
    # These three OSM footprints are part of the faculty entrances.
    main = p.k != 15010
    parent = plots[14656 if main else 15046]
    w = parent.wall(0, p.m)
    y = parent.base - p.base
    p.extra["gates"] = [list(sh.Polygon(p.q).buffer(1.1, join_style=2).exterior.coords)[:-1]]
    if not main:
        # A detached roof way, open down the middle.
        w.bar(24.39, 31.8, y + 4.08, y + 4.39, 0.1, 11.27, STONE)
        w.bar(24.26, 31.92, y + 4.38, y + 4.5, 0.1, 11.34, SMOKE)
        for t in (24.78, 31.39):
            for d in (5.83, 10.89):
                w.bar(t - 0.13, t + 0.13, y - 1, y + 4.1, d - 0.14, d + 0.14, SEAM)
                p.m.solid(*w.at(t, 0, d)[::2], 0.163, y - 1, y + 4.1)
        for d in (5.3, 9.3):
            w.bar(27.25, 28.96, y + 4.02, y + 4.1, d - 0.21, d + 0.21, LIGHT, light=p.m.pane())
        return
    aa, bb, depth = (7.22, 18.3, 5.1) if p.k == 14634 else (33.01, 65.6, 6.83)
    w.bar(aa, bb, y - 1.6, y + 3.83, -0.08, depth, STONE)
    w.bar(aa - 0.19, bb + 0.19, y + 3.82, y + 4.06, -0.07, depth + 0.26, RED)
    for t in np.arange(aa, bb, 0.59):
        w.bar(t, t + 0.044, y + 4.06, y + 4.11, 0, depth + 0.26, BURGUNDY)
    glazing(w, aa + 0.19, bb - 0.19, y + 0.53, y + 3.58, depth + 0.08, 1.58)
    w.bar(aa, bb, y + 3.51, y + 3.86, depth, depth + 0.18, (202, 165, 83))
    for t in np.linspace(aa, bb, math.ceil(bb - aa) + 1):
        p.m.solid(*w.at(t, 0, depth)[::2], 0.5, y - 1.6, y + 4.05)
    for t in (aa, bb):
        for d in np.arange(0, depth, 0.58):
            p.m.solid(*w.at(t, 0, d)[::2], 0.26, y - 1.6, y + 4.05)
    if p.k == 15009:
        w.bar(60.81, 65.62, y - 1.6, y + 3.83, -12.27, 0, IVORY)
        w.bar(60.75, 65.82, y + 3.82, y + 4.06, -12.45, 0, RED)
        side = parent.wall(1, p.m)
        glazing(side, 0.22, 11.61, y + 0.58, y + 3.26, 4.94, 1.51)
        for d in np.arange(0, 12.41, 0.7):
            p.m.solid(*side.at(d, 0, 4.79)[::2], 0.37, y - 1.6, y + 4.05)
        for t in np.arange(61, 65.7, 0.64):
            p.m.solid(*w.at(t, 0, -12.27)[::2], 0.37, y - 1.6, y + 4.05)


def link(p):
    # The published way is a roof. Only the raised gallery is occupied.
    x, z = p.X, p.Z
    # Span the gap to the annex, retaining the traffic surface below.
    end = 27.54
    for s in (-1, 1):
        a, b = p.p((s + 1) * x / 2, 0), p.p((s + 1) * x / 2, end)
        w = Wall(p.m, a, b, p.p((s + 1) * x / 2 + 2 * s, 0))
        w.bar(0, end, 5.83, 6.45, -x / 2, 0.12, STONE)
        glazing(w, 0, end, 6.46, 8.48, 0.06, 1.53)
        w.bar(0, end, 8.48, 8.86, -0.11, 0.32, BURGUNDY)
        for u in np.arange(0.42, end, 3.1):
            w.bar(u, u + 0.19, 5.88, 8.66, 0.08, 0.28, METAL)
    hip(p.m, [p.p(0, 0), p.p(x, 0), p.p(x, end), p.p(0, end)], 8.82, 1.03, RED)
    p.extra["gates"] = [list(sh.Polygon(p.q).buffer(1.1, join_style=2).exterior.coords)[:-1]]


def small(p):
    # West row follows five distinct footprints and red/brown metal pitches.
    k = p.k
    X, Z = p.X, p.Z
    mechanical = k == 14470
    top = 12.83 if mechanical else 3.82
    for i in range(4):
        w = p.wall(i)
        l = w.L
        w.quad(0, l, -1.26, top, 0, (195, 179, 161) if mechanical else IVORY)
        w.bar(0, l, -1.26, 0.41, 0.0, 0.137, SEAM)
        for u in np.arange(0.25, l - 0.2, 3.4):
            w.bar(u, u + 0.084, 0.46, top, 0, 0.104, STONE)
        if mechanical:
            w.bar(0, l, 5.74, top, 0, 0.6, (199, 179, 156))
            for y in (6.59, 9.81):
                for j, u in enumerate(np.linspace(3.77, l - 3.77, 11 if i % 2 == 0 else 6)):
                    sash(w, u, y, 2.29, 1.71, 0.66, 13 * i + j, SEAM)
                    if i % 2 and j in (1, 3, 4) and y == 6.59:
                        vent(w, u, 6.13, 0.77)
            for u in np.arange(2, l - 1.75, 2.75):
                if i == 2 and abs(u - l / 2) < 4:
                    continue
                sash(w, u, 0.91, 0.92, 3.86, 0.13, int(u), SEAM)
            if i == 2:
                w.bar(l / 2 - 3, l / 2 + 3, 4.44, top, 0.58, 1.33, SEAM)
                glazing(w, l / 2 - 2.27, l / 2 + 2.27, 4.56, top - 0.12, 1.39)
                portal(p, w, l / 2, 5.52, 1, landing=1.1)
            if i == 1:
                for u in (6.97, 14.31):
                    w.bar(u - 2.32, u + 2.32, -0.35, 4.56, 0.12, 0.19, SMOKE)
                    for y in np.arange(0.21, 4.42, 0.36):
                        w.quad(u - 2.21, u + 2.21, y, y + 0.29, 0.214, SEAM)
        elif i % 2 == 0:
            for j, u in enumerate(np.linspace(1.83, l - 1.83, 7)):
                sash(w, u, 1.03, 1.87, 1.68, 0.13, j + 7 * k, SEAM)
                if j == 2 and k % 2:
                    vent(w, u, 0.48, 0.21)
        elif i == 1:
            portal(p, w, l / 2, 3.5, 1, landing=0.89)
            for j, u in enumerate((1.69, l - 1.69)):
                sash(w, u, 1.22, 1.42, 1.34, 0.12, j)
        else:
            for j, u in enumerate((3.0, l - 3)):
                sash(w, u, 1.03, 1.87, 1.69, 0.13, j)
        w.bar(0, l, top - 0.14, top + 0.06, -0.18, 0.32, SMOKE)
        p.m.pipe(w.at(0.37, 0, 0.19), w.at(0.37, top, 0.19), 0.084, 0.084, SEAM, n=6)
    if mechanical:
        hip(p.m, [p.p(0, 0), p.p(X, 0), p.p(X, Z), p.p(0, Z)], top, 2.41, RED)
    else:
        color = [(146, 82, 66), (153, 87, 75), (159, 109, 91), (111, 68, 58), (112, 91, 68)][k - 14465]
        for s in (0, Z):
            p.m.face(
                [
                    p.xyz(x, top + (0 if z == s else 1.82), z)
                    for x, z in [(-0.29, s), (X + 0.29, s), (X + 0.29, Z / 2), (-0.29, Z / 2)]
                ],
                color,
                (0, 1, 0),
            )
            for x in np.linspace(0.27, X - 0.27, 26):
                p.m.pipe(p.xyz(x, top + 0.04, s), p.xyz(x, top + 1.89, Z / 2), 0.042, 0.042, CLAY, n=5)
        for i in (1, 3):
            w = p.wall(i)
            p.m.face(
                [w.at(u, h) for u, h in [(0, top), (Z, top), (Z / 2, top + 1.82)]], IVORY, (w.n[0], 0, w.n[1])
            )
        for x in (4.1, 15.8):
            p.m.pipe(p.xyz(x, top + 0.54, Z * 0.34), p.xyz(x, top + 2.25, Z * 0.34), 0.141, 0.141, METAL, n=7)
            p.m.pipe(p.xyz(x, top + 2.24, Z * 0.34), p.xyz(x, top + 2.41, Z * 0.34), 0.196, 0.196, SMOKE, n=7)


def solar(w, a, b, d, rows, h):
    n = round((b - a) / 1.44)
    for j in range(rows):
        v = d + j * 1.73
        for i in range(n):
            t = a + i * (b - a) / n
            for cut, rise, color in [(0, 0, METAL), (0.048, 0.03, (39, 61, 83))]:
                w.m.face(
                    [
                        w.at(t + s, h + rise + 0.12 * r, v + r)
                        for s, r in [
                            (cut, cut),
                            ((b - a) / n - cut, cut),
                            ((b - a) / n - cut, 1.66 - cut),
                            (cut, 1.66 - cut),
                        ]
                    ],
                    color,
                    (0, 1, 0),
                    double_sided=True,
                )
            w.m.pipe(w.at(t, h - 0.37, v + 1.47), w.at(t, h + 0.18, v + 1.47), 0.034, 0.034, SEAM, n=5)


def annex(p):
    east = p.k == 14664
    top = 4.13 if east else 7.79
    for i in range(4):
        w = p.wall(i)
        l = w.L
        entry = 32 if i == 0 else l - 35
        main = (i == 0 and east) or i == 2
        w.quad(0, l, -1.23, top, 0, IVORY if east else STONE)
        w.bar(0, l, -1.23, 0.56, 0, 0.113, SEAM)
        w.bar(0, l, top - 0.35, top, -0.12, 0.54, CLAY if east else SEAM)
        n = round((l - 1.6) / 3.45)
        pitch = (l - 1.6) / n
        for k in range(n):
            c = 0.8 + pitch * (k + 0.5)
            if not main or abs(c - entry) > 4.12:
                sash(w, c, 1.05, pitch - 0.76, 1.98, 0.039, k + i, SMOKE if east else IVORY)
            if not east:
                sash(w, c, 4.59, pitch - 0.74, 2.24, 0.039, k + 9 * i)
                if (k + 3 * i) % 4 == 0:
                    vent(w, c + 0.61, 3.8, 0.18)
            if k % 4 == 0:
                u = c - pitch / 2
                p.m.pipe(w.at(u, 0.06, 0.24), w.at(u, top, 0.24), 0.076, 0.076, CLAY, n=7)
        if main:
            w.bar(entry - 3.68, entry + 3.68, -0.1, 3.97, 0.04, 0.22, BURGUNDY)
            portal(p, w, entry, 5.56, 3, landing=1.81)
        if i == 1 and not east:
            for t in (12, 24, 36):
                w.bar(t - 0.69, t + 0.69, 1.3, 7.44, 0.05, 0.41, SEAM)
                for y in np.arange(1.37, 7.4, 0.17):
                    w.quad(t - 0.66, t + 0.66, y, y + 0.06, 0.44, METAL)
    if east:
        courtyard_roofs(p, [(16, 14, 26, 27), (36, 14, 48, 26)], top, CLAY)
    else:
        courtyard_roofs(p, [(31, 11, 47, 29)], top, (162, 133, 111))
        w = p.wall(0)
        for a, b, c, d in [(0, 24, 10, 31), (60, p.X, 0, p.Z)]:
            w.bar(a, b, top - 0.14, top + 1.62, -d, -c, (204, 203, 191))
            for u in np.arange(a + 0.31, b, 0.97):
                w.bar(u, u + 0.059, top + 1.61, top + 1.68, -d, -c, METAL)
        w.bar(31, 47, top, top + 1.45, -8.6, -0.6, SEAM)
        solar(w, 31, 47, -8.21, 4, top + 1.63)


def west(p):
    top = 6.7
    m = p.m
    for w in walls(m, p.q):
        l = w.L
        w.quad(0, l, -1.7, top, 0, (193, 177, 163))
        w.bar(0, l, top - 0.28, top + 0.19, -0.18, 0.27, IVORY)
        w.bar(0, l, -1.7, 0.67, -0.05, 0.14, SMOKE)
        if l > 3.32:
            glazing(w, 0.56, l - 0.56, 4.05, 6.12, 0.093, 1.54)
            if l < 38:
                glazing(w, 0.56, l - 0.56, 1, 3.01, 0.093, 1.54)
            for u in np.arange(0.45, l - 0.35, 3.12):
                w.bar(u, u + 0.15, 3.44, top, 0.11, 0.31, IVORY)
            if l > 8:
                vent(w, l - 2.27, 3.23, 0.24)
    w = p.wall(0)
    for a, b in [(1.37, 15.92), (23.73, 38.26)]:
        glazing(w, a, b, 0.85, 3.28, 0.15)
    portal(p, w, 19.84, 6.22, 3, landing=1.86)
    for a, b, c, d in [(0, p.X, 0, 21.1), (0, 23.3, 21.1, 36.7), (6, 23.3, 36.7, p.Z)]:
        w.bar(a, b, top - 0.14, top + 0.1, -d, -c, (211, 209, 196))
    for a, b, c, d in [(0, 9.33, 0, 36.6), (9.34, p.X, 0, 6.45)]:
        w.bar(a, b, top, top + 1.45, -d, -c, IVORY)
        w.bar(a - 0.13, b + 0.13, top + 1.45, top + 1.63, -d - 0.13, -c + 0.13, SEAM)
        glazing(w, a + 0.21, b - 0.21, top + 0.27, top + 1.28, -c + 0.08, 1.38)
    for u in (13, 16, 19):
        w.bar(u, u + 1.76, top, top + 1.27, -27, -25, SMOKE)
        vent(w, u + 0.88, top + 0.46, -24.99)


def landscape(out, w, plots):
    m = Part(-1640, -828)
    front = plots[14656].wall(0, m)
    back = plots[14656].wall(2, m)
    tmf = plots[15046].wall(0, m)
    huts = [plots[k].wall(1, m) for k in range(14465, 14470)]

    def box(w, a, b, c, d):
        return sh.Polygon([w.at(u, 0, v)[::2] for u, v in [(a, c), (b, c), (b, d), (a, d)]])

    fs = 25.19
    area = sh.union_all(
        [
            box(front, -2, front.L + 2, 0, 5),
            box(front, fs - 8, fs + 8, 4, 19),
            box(front, fs - 12, fs + 12, 9, 12),
            box(back, 0, back.L + 34, 0, 2.4),
            box(back, back.L + 30, back.L + 33, -47, 11),
            box(back, back.L / 2 - 2, back.L / 2 + 2, 2, 12),
            box(front, front.L, front.L + 3.3, -30, 6),
            box(front, front.L + 3, front.L + 16, -9, -6),
            box(front, front.L + 13, front.L + 16, -22, 14),
            box(tmf, -2, tmf.L + 2, 0, 4.4),
            box(tmf, 23, 33, 4, 22),
            box(plots[14664].wall(0, m), 27, 37, 0, 14),
            box(plots[15004].wall(0, m), 16, 24, 0, 7),
            *[box(plots[k].wall(2, m), plots[k].X - 39, plots[k].X - 31, 0, 7) for k in [14464, 14664]],
            box(plots[14470].wall(2, m), 0, plots[14470].X, 0, 3),
            sh.LineString([v.at(v.L / 2, 0, 3.8)[::2] for v in huts]).buffer(1.46),
            *[box(v, v.L / 2 - 2.5, v.L / 2 + 2.5, 0, 4.5) for v in huts],
        ]
    )
    for b in w.buildings:
        if math.dist(b["ring"][0], (-1640, -828)) < 410 and b is not w.buildings[15010]:
            area -= sh.Polygon(b["ring"]).buffer(0)
    x0, z0, x1, z1 = area.bounds
    ix, iz = (
        np.mgrid[math.floor(x0 * 2) : math.ceil(x1 * 2), math.floor(z0 * 2) : math.ceil(z1 * 2)].reshape(2, -1)
        / 2.0
    )
    keep = sh.contains_xy(area.buffer(0.46), ix, iz)
    ix, iz = ix[keep], iz[keep]
    active = [bool(w._road_surface_height(x + 0.25, z + 0.25)) for x, z in zip(ix, iz)]
    streets = sh.union_all(sh.box(ix[active], iz[active], ix[active] + 0.5, iz[active] + 0.5))
    area -= streets
    occupied = []
    for x, z, radius, _ in w.trees:
        if x0 - 6 < x < x1 + 6 and z0 - 6 < z < z1 + 6:
            area -= sh.Point(x, z).buffer(max(0.33, radius * 0.48), quad_segs=5)
            occupied.append((x, z, min(1.3, radius)))
    occupied.extend((x, z, r) for x, z, r, *_ in w.posts if x0 - 5 < x < x1 + 5 and z0 - 5 < z < z1 + 5)

    def safe(wall, u, v, r=0.35):
        x, z = wall.at(u, 0, v)[::2]
        return area.contains(sh.Point(x, z).buffer(r)) and all(
            math.hypot(x - a, z - b) > s + r for a, b, s in occupied
        )

    for u in (fs - 10.7, fs - 9.13, fs - 7.56):
        if not safe(front, u, 10.36):
            continue
        x, z = front.at(u, 0, 10.36)[::2]
        y = w.th(x, z)
        m.pipe((x, y - 0.1, z), (x, y + 7.82, z), 0.075, 0.046, METAL, n=8)
        m.flag(x, y + 7.72, z, 1.28)
        m.solid(x, z, 0.089, y - 0.1, y + 7.82)
    if safe(front, fs + 10.27, 10.51, 0.85):
        u = fs + 10.27
        x, z = front.at(u, 0, 10.51)[::2]
        y = w.th(x, z)
        for width, lo, hi, col in [
            (0.72, -0.12, 0.19, SEAM),
            (0.53, 0.19, 1.45, STONE),
            (0.46, 1.45, 1.58, SMOKE),
        ]:
            front.bar(u - width, u + width, y + lo, y + hi, 10.51 - width, 10.51 + width, col)
        front.quad(u - 0.33, u + 0.33, y + 0.78, y + 1.23, 11.06, SMOKE)
        m.solid(x, z, 0.72, y - 0.1, y + 1.58)
    # Freestanding solar canopy just west of the covered gallery.
    mounts = [(u, v) for u in (40, 49) for v in (5, 8.48)]
    if not any(w._road_surface_height(*back.at(u, 0, v)[::2]) for u, v in mounts):
        y = max(w.th(*back.at(u, 0, v)[::2]) for u, v in mounts)
        for u, v in mounts:
            x, z = back.at(u, 0, v)[::2]
            m.solid(x, z, 0.12, y - 0.6, y + 3.13)
            back.bar(u - 0.085, u + 0.085, y - 0.61, y + 3.09, v - 0.085, v + 0.085, SEAM)
        back.bar(39, 50, y + 2.97, y + 3.17, 4.61, 8.9, SEAM)
        solar(back, 39, 50, 5, 2, y + 3.25)
    for wall, u, v in [
        (front, fs - 4.8, 14),
        (front, fs + 4.8, 14),
        (front, front.L + 1.23, -21),
        (tmf, 26, 10),
        (tmf, 35, 10),
        *[(h, 1, 3.91) for h in huts],
    ]:
        x, z = wall.at(u, 0, v)[::2]
        if not area.contains(sh.Point(x, z).buffer(0.26)):
            continue
        if any(math.hypot(x - a, z - b) < s + 0.45 for a, b, s in occupied):
            continue
        y = w.th(x, z) + 0.04
        m.solid(x, z, 0.12, y - 0.1, y + 4.56)
        m.pipe((x, y - 0.1, z), (x, y + 4.0, z), 0.096, 0.069, SMOKE, n=8)
        m.light += 1
        m.pipe((x, y + 4, z), (x, y + 4.51, z), 0.14, 0.33, (255, 239, 188), light=m.light, n=10)
        m.pipe((x, y + 4.51, z), (x, y + 4.65, z), 0.41, 0.18, SEAM, n=10)
        m.shine(x, y + 4.26, z)
    walk = sh.set_precision(area, 0.01)
    mat = MeshBuilder()
    inset = walk.buffer(-0.16, join_style=2)
    for slab, color in [(inset, (184, 181, 173)), (walk - inset, (132, 129, 124))]:
        for poly in polygons(slab, 0.05):
            t = triangles(poly, 1.5).reshape(-1, 3, 2)
            v = t[np.abs(np.linalg.det(t[:, 1:] - t[:, :1])) > 1e-4].reshape(-1, 2) - [m.cx, m.cz]
            if len(v):
                pos = np.column_stack([v[:, 0], np.full(len(v), paving.LIFT / 100), v[:, 1]])
                mat.add_mesh(pos, np.arange(len(v)).reshape(-1, 3), color, light=100)
    outline = [[list(rr.coords) for rr in (p.exterior, *p.interiors)] for p in polygons(walk)]
    ring = list(walk.envelope.exterior.coords)[:-1]
    print(
        "Court",
        walk.area,
        len(m.flags),
        "flags",
        len(m.lamps),
        "lamps",
        len(m.solids),
        "solids",
        walk.intersection(streets).area,
    )
    write_ultra_asset(
        mat,
        "osm_square_techcampus_paths",
        m.cx,
        m.cz,
        ring,
        out_root=out,
        elevation_mode="conform",
        extra={"pave": outline},
        **CAMPUS,
    )
    write_ultra_asset(
        m,
        "osm_square_techcampus_gardens",
        m.cx,
        m.cz,
        ring,
        out_root=out,
        elevation_mode="absolute",
        lamps=m.lamps,
        extra=dict(solids=m.solids),
        **CAMPUS,
    )


def generate(out):
    w = site()
    plots = {k: Plot(w, k) for k in BLOCKS}
    assert abs(plots[14464].X - 79.3) < 1.1 and abs(plots[15004].Z - 44.8) < 1.1
    for k, p in plots.items():
        print(k, np.round(p.origin, 2), np.round((p.X, p.Z), 1))
        if k in (14634, 15009, 15010):
            extension(p, plots)
        elif k in (14656, 15046):
            faculty(p)
        elif k in (14464, 14664):
            annex(p)
        elif k == 15004:
            west(p)
        elif k == 14630:
            link(p)
        else:
            small(p)
        p.save(out)
    landscape(out, w, plots)


if __name__ == "__main__":
    generate(Path(sys.argv[1]) if len(sys.argv) > 1 else Path("assets/buildings"))
