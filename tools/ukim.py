"""University centre, Skopje. Run from repository root with a baked city.

Marko Mušič master plan and survey photographs (Architectuul), SOS
Brutalism, My Wanderlust, Travelmag, MARH's account of the existing aula
and the 2026 municipal mosaic. Circulation inside the foyers and upper
floor heights are reconstructions. The 2022 concept is not assumed built.
"""

from pathlib import Path
import math
import numpy as np
import shapely as sh
import sys

sys.path[:0] = ["tools", "src"]
import ultrabld, paving
from cair_public import city, source_rings, Frame, Model, Wall, Front, rect, railing, write_ultra_asset
from cair_george import clear_paving, column
from centar_ground import polygons, triangles
from square_kit import MeshBuilder

# All four axes share one local coordinate system fixed to the Rectorate arcade.
GRID = Frame([1267, -325], [1367, -327.27], [1369, -227])
SITES = {
    34321766: ("Rectorate", "Ректорат", (-89, 3.55), (0, 1), (-1, 0), 2.32),
    34321726: ("Economics", "Економски факултет", (-1, -45), (1, 0), (0, -1), 3.76),
    34321708: ("Law", "Правен факултет", (-17, 44), (1, 0), (0, 1), 4.72),
    34321749: ("Philosophy", "Филозофски факултет", (44, -4), (0, 1), (1, 0), 4.78),
}
FAIR = (188, 174, 151)
OLD = (157, 145, 124)
RIB = (210, 195, 169)
BASE = (131, 121, 107)
GLASS = (47, 68, 85)
STEEL = (102, 106, 108)
PALE = (215, 211, 198)
WHITE = (234, 231, 219)
METAL = (174, 177, 177)
DARK = (47, 48, 46)
WOOD = (139, 92, 55)
LAMP = (255, 238, 187)
BRONZE = (63, 65, 57)


def frame(oid):
    _, _, p, a, b, _ = SITES[oid]
    return Frame(GRID(*p), GRID(*np.add(p, a)), GRID(*np.add(p, b)))


def local(f, pts):
    return (np.asarray(pts) - f.o) @ np.column_stack([f.s, f.t])


def ribs(w, x0, x1, y0, y1, d):
    for x in np.arange(x0 + 0.063, x1 - 0.025, 0.19):
        w.quad(x, x + 0.046, y0, y1, d + 0.009, OLD)
    for x in np.arange(x0 + 0.12, x1 - 0.078, 0.29):
        w.bar(x, x + 0.105, y0, y1, d, d + 0.14, RIB, ends=False)


def tower(m, x, z, r, h, round_tower=False):
    # Protruding stair / service drums with recessed slots, floor joints,
    # roof returns and projecting circular exhausts.
    f = m.f
    p = m.front.at
    y = m.front.y
    bottom = y + (9.03 if abs(x) - r < 10.5 and z - r < 25 and m.f.o[0] > 1200 else -2.63)
    n = 24 if round_tower else 8
    phase = math.pi / n
    ring = [(x + r * math.cos(t), z + r * math.sin(t)) for t in np.arange(n) * math.tau / n + phase]
    q = [f(*v) for v in ring]
    for k, (a, b) in enumerate(zip(ring, ring[1:] + ring[:1])):
        w = f.wall(m, a, b, (x, z))
        slot = k in (n // 2 - 1, n - 1) or (round_tower and k in (n * 3 // 4 - 1, n * 3 // 4))
        top = y + h + (0.43 if not round_tower and k % 3 == 0 else 0)
        if slot:
            w.quad(0, w.L, bottom, top, -0.02, GLASS, mat=2, light=m.pane())
            for s in np.arange(max(bottom, y + 0.86), top - 0.12, 1.9):
                w.bar(0, w.L, s, s + 0.094, 0, 0.048, STEEL)
            w.bar(0, 0.1, bottom, top, 0, 0.17, OLD)
            w.bar(w.L - 0.1, w.L, bottom, top, 0, 0.17, OLD)
        else:
            w.quad(0, w.L, bottom, top, 0, [FAIR, FAIR, (181, 167, 145), (185, 170, 148)][k % 4])
            for s in np.arange(max(bottom, y + 0.22), top - 0.2, 3.71):
                w.quad(0, w.L, s, s + 0.043, 0.012, BASE)
            for s in np.arange(0.57, w.L, 0.61):
                w.quad(s, s + 0.027, max(y, bottom), top, 0.009, OLD)
            w.bar(0, w.L, top - 0.103, top, -0.042, 0.088, STEEL)
        m.face([p(x, h, z), p(a[0], h, a[1]), p(b[0], h, b[1])], BASE, (0, 1, 0))
    if round_tower:
        for dx in (-0.69, 0.69):
            v = math.sqrt(1 - dx**2)
            for r0, r1, r2, color in [(r - 0.18, r + 0.65, 0.7, OLD), (r + 0.65, r + 0.75, 0.54, BASE)]:
                m.pipe(
                    p(x + dx * r0, h - 2.9, z - v * r0), p(x + dx * r1, h - 2.9, z - v * r1), r2, r2, color, n=18
                )
    return sh.Polygon(ring)


def roof(m, outline, h):
    for tri in sh.constrained_delaunay_triangles(outline).geoms:
        if tri.area > 1e-4:
            m.face([m.front.at(x, h, z) for x, z in tri.exterior.coords[:3]], (163, 161, 153), (0, 1, 0))
    for poly in polygons(outline):
        q = list(poly.exterior.coords)
        for a, b in zip(q, q[1:]):
            if math.dist(a, b) < 0.26:
                continue
            u, v = np.subtract(b, a)
            x, z = np.mean([a, b], axis=0)
            w = m.f.wall(m, a, b, (x + v, z - u) if not poly.exterior.is_ccw else (x - v, z + u))
            w.bar(0.01, w.L - 0.01, m.front.y + h - 0.21, m.front.y + h + 0.19, -0.165, 0.183, METAL)


def edge(m, a, b, h, seed):
    # Deep lintels and column screens, blind returns, recessed bands of glazing.
    f = m.f
    dx, dz = np.subtract(b, a)
    x, z = np.mean([a, b], axis=0)
    w = f.wall(m, a, b, (x - dz, z + dx))
    L = w.L
    y = m.front.y
    w.quad(0, L, y - 3.85, y + 0.16, 0, BASE)
    if L < 3.6:
        w.quad(0, L, y + 0.16, y + h, 0, FAIR if seed % 3 else OLD)
        for k in range(1, 3):
            w.quad(0, L, y + k * h / 3, y + k * h / 3 + 0.046, 0.016, BASE)
        return
    n = max(1, round(L / 4.15))
    unit = L / n
    for j in range(3):
        v = y + 0.16 + (h - 0.16) / 3 * j
        top = v + (h - 0.16) / 3
        w.bar(0, L, v, v + 0.72, 0, 0.67, FAIR)
        w.bar(0, L, top - 0.52, top, 0, 0.97, OLD if j == 0 else FAIR)
        w.quad(0, L, top - 0.49, top - 0.42, 0.982, BASE)
        for i in range(n):
            u = i * unit
            mid = u + unit * 0.5
            if (i + seed) % 7 == 0 and j != 0:
                w.bar(u, u + unit, v + 0.72, top - 0.52, 0, 0.48, FAIR)
                ribs(w, u, u + unit, v + 0.8, top - 0.58, 0.48)
            else:
                w.quad(u, u + unit, v + 0.72, top - 0.52, 0, GLASS, mat=2, light=m.pane())
                for c in (mid - unit * 0.18, mid + unit * 0.18):
                    w.bar(c - 0.062, c + 0.062, v + 0.72, top - 0.52, 0, 0.183, STEEL, ends=False)
                w.bar(u, u + unit, v + 0.73, v + 0.83, 0.025, 0.78, OLD)
                w.quad(u, u + unit, v + 0.83, v + 1.07, 0.049, (52, 60, 62))
                w.quad(u, u + unit, top - 1.11, top - 1.047, 0.042, STEEL)
    for j in range(n + 1):
        u = j * unit
        width = 0.22 if j % 3 else 0.38
        w.bar(max(0, u - width), min(L, u + width), y - 0.23, y + h, 0, 1.08 if j % 3 else 1.32, FAIR)
    if L > 8:
        w.m.pipe(w.at(0.86, y - 0.61, 0.5), w.at(0.86, y + h, 0.5), 0.084, 0.084, STEEL, n=7)


def lightwell(m, u0, u1, v0, v1, base, height):
    t = (u0 + u1) / 2
    p = m.front.at
    for side in (u0, u1):
        m.face(
            [p(side, base, v0), p(side, base, v1), p(t, base + height, v1), p(t, base + height, v0)],
            METAL,
            (0, 1, 0),
            mat=1,
        )
        for z in np.arange(v0 + 0.22, v1, 0.71):
            m.pipe(p(side, base, z), p(t, base + height, z), 0.04, 0.04, PALE, n=4)
    for z, sign in [(v0, -1), (v1, 1)]:
        dx, dz = m.f.t * sign
        m.face([p(u0, base, z), p(t, base + height, z), p(u1, base, z)], WHITE, (dx, 0, dz))


def portico(m, width, depth, top):
    # Ribbed concrete bays cantilevered above the glazed entrance.
    p = m.front
    y = p.y
    w = m.f.wall(m, (-width, depth), (width, depth), (0, depth + 1))
    w.quad(0, w.L, y + 3.56, y + top, 0, (37, 52, 61), mat=2, light=m.pane())
    for u in np.linspace(0.08, w.L - 0.08, 14):
        w.bar(u - 0.038, u + 0.038, y + 3.56, y + top, 0, 0.09, STEEL)
    for x, h in zip(np.linspace(-width * 0.8, width * 0.8, 4), [top + 1.77, top - 0.23, top - 0.23, top + 1.77]):
        half = width * 0.212
        a = x + width - half
        b = x + width + half
        w.bar(a, b, y + 3.97, y + h, 0, 1.62, FAIR)
        ribs(w, a, b, y + 5.29, y + h - 0.24, 1.62)
        w.bar(a - 0.095, b + 0.095, y + h - 0.18, y + h, 0, 1.83, PALE)
        w.bar(a, b, y + 4.96, y + 5.03, 1.62, 1.657, OLD)
        lightwell(m, x - half - 0.08, x + half + 0.08, depth - 1.82, depth + 1.45, h, 0.76)
        for vertical in [y + 5.23, y + 8.87]:
            w.bar(a - 0.04, b + 0.04, vertical, vertical + 0.077, 1.63, 1.83, BASE)
        for k in range(5):
            u = a + (b - a) * (0.13 + 0.18 * k)
            w.quad(u, u + 0.047, y + 4.41, y + 4.47, 1.635, BASE)
    w.bar(0, w.L, y + 3.51, y + 3.73, 0, 2.1, OLD)


def door(m, r, half, z, sign, rector):
    # Same threshold from inside and out. Narrow framed sidelights.
    for obj, face_depth in ((m, sign), (r, -sign)):
        y = obj.front.y
        wall = obj.f.wall(obj, (-half, z), (half, z), (0, z - face_depth))
        H = 3.56 if obj is m else (5.69 if rector else 8.86)
        for side in (-1, 1):
            a, b = sorted([half + 2.03 * side, half + half * side])
            wall.quad(a, b, y, y + 3.46, -0.012, GLASS, mat=2, light=obj.pane() if obj is m else 0)
            for u in np.linspace(a + 0.055, b - 0.055, 1 + max(1, round((b - a) / 1.21))):
                wall.bar(u - 0.049, u + 0.049, y, y + 3.48, -0.01, 0.11, METAL)
            wall.bar(a, b, y + 0.03, y + 0.19, 0, 0.14, STEEL)
            wall.bar(a, b, y + 2.39, y + 2.47, 0, 0.135, PALE)
            u = half + side * 2.03
            wall.bar(u - 0.09, u + 0.09, y, y + 3.48, -0.04, 0.17, WHITE)
            obj.pipe(wall.at(u, y + 0.86, 0.235), wall.at(u, y + 1.66, 0.235), 0.032, 0.032, STEEL, n=7)
        wall.bar(half - 2.03, half + 2.03, y + 3.16, y + 3.46, 0, 0.22, STEEL)
        wall.quad(0, half * 2, y + 3.46, y + H, 0, FAIR)
        if obj is m:
            wall.quad(0, half * 2, y - 2.71, y, 0, OLD)


def approach(r, W, half, z, sign):
    f = r.f
    g = Front(r, *f(0, z), f.s, f.t * sign, r.front.y)
    # Calculate risers at the toe; terrain falls away on the west approach.
    for i in range(1, 18):
        distance = 2.1 + 0.74 * i
        elevation = W.th(*f(0, z + sign * distance)) + 0.046
        if r.front.y - elevation <= (i + 1) * 0.153:
            break
    rise = (r.front.y - elevation) / (i + 0.4)
    b = g.box
    b(-half, half, -3.1, 0, 0, 2.1, BASE)
    for k in range(i):
        d = 2.1 + k * 0.74
        h = -(k + 1) * rise
        b(-half, half, -3.15, h, d, d + 0.74, (181, 176, 163) if k % 2 else (188, 183, 170))
        b(-half, half, h, h + 0.006, d + 0.68, d + 0.735, PALE)
        for u in np.arange(-half + 0.34, half - 0.1, 1.58):
            b(u, u + 0.012, h, h + 0.005, d, d + 0.67, BASE)
    for x in (-half + 0.14, half - 0.14):
        railing(r, (x, z + sign * 2.1), (x, z + sign * distance), 0, -i * rise)
    return distance


def upper_gallery(r, half, length, ceiling):
    # Balustrades are part of the overhead gallery, beyond the public foyer.
    b = r.cube
    for s in (-1, 1):
        a, bx = sorted([s * (half - 2.3), s * half])
        b(a, bx, 4.03, 4.45, 3, length - 0.12, FAIR)
        for z in np.arange(3, length - 2, 0.94):
            x = s * (half - 2.34)
            b(x - 0.036, x + 0.036, 4.4, 5.48, z, z + 0.048, DARK)
        for y in (4.59, 5.07, 5.43):
            x = s * (half - 2.34)
            b(x - 0.054, x + 0.054, y, y + 0.067, 3, length - 0.2, WOOD if y > 5.3 else DARK)
        for z in np.arange(4, length - 1, 4.42):
            x = s * (half - 2.01)
            b(x - 0.254, x + 0.254, 0, ceiling, z - 0.27, z + 0.27, FAIR)
            b(x - 0.43, x + 0.43, 3.54, 4.04, z - 0.4, z + 0.4, RIB)
            r.solid(*r.f(x, z), 0.34, r.front.y, r.front.y + ceiling)
    b(-half + 2.3, half - 2.3, 4.03, 4.44, length - 2.9, length - 0.02, FAIR)
    for u in np.arange(-half + 2.42, half - 2.3, 0.73):
        b(u, u + 0.041, 4.44, 5.52, length - 2.95, length - 2.91, STEEL)
    b(-half + 2.3, half - 2.3, 5.48, 5.55, length - 3.02, length - 2.85, WOOD)


def foliage(r, x, h, z, scale, seed):
    # Compound angled leaves, built from two folded surfaces each.
    rng = np.random.default_rng(seed)
    p = r.front.at
    for j in range(28):
        t = j * 2.39996
        u = math.cos(t)
        v = math.sin(t)
        reach = scale * rng.uniform(0.36, 0.91)
        rise = scale * rng.uniform(0.56, 1.52)
        width = 0.108 * scale
        a = p(x, h, z)
        c = p(x + u * reach, h + rise * 0.83, z + v * reach)
        m = p(x + u * reach * 0.52, h + rise, z + v * reach * 0.52)
        for side in (-1, 1):
            b = p(
                x + u * reach * 0.41 + v * side * width, h + rise * 0.86, z + v * reach * 0.41 - u * side * width
            )
            col = [(66, 104, 64), (81, 117, 69), (90, 123, 76), (52, 82, 57)][j % 4]
            for tri in [(a, m, b), (b, m, c)]:
                for s in (-1, 1):
                    r.face(tri, col, (s * u, s * 0.22, s * v))


def aula(r, philosophy, economics):
    b = r.cube
    p = r.front.at
    # Marble podium and recessed planting predate the proposed blue/yellow refurbishment.
    accent = (113, 77, 52) if philosophy else (97, 88, 78)
    for x in (-5.85, -3.76, 3.76, 5.85):
        b(x, x + 0.12, 0.005, 0.012, 0.22, 17.58, accent)
    for z in (2.1, 14.4, 16.9):
        b(-7.62, 7.62, 0.005, 0.011, z, z + 0.09, accent)
    run = 0.72 if economics else 0.607
    for i in range(6):
        z = 21.262 - (6 - i) * run
        h = 0.155 * (i + 1)
        b(-3.23, 3.23, h - 0.155, h, z, z + run, (203, 195, 174))
        b(-3.23, 3.23, h, h + 0.007, z, z + 0.055, PALE)
        b(-3.23, 3.23, h - 0.14, h - 0.087, z - 0.008, z, BASE)
    b(-7.12, 7.12, 0.004, 0.93, 21.262, 24.77, PALE)
    for sign in (-1, 1):
        x = 3.12 * sign
        railing(r, (x, 21.262 - 6 * run), (x, 21.27), 0.106, 0.977)
        x = 5.28 * sign
        b(x - 1.89, x + 1.89, 0, 1.17, 17.62, 21.27, (160, 155, 146))
        b(x - 1.93, x + 1.93, 1.17, 1.29, 17.56, 21.29, WHITE)
        b(x - 1.73, x + 1.73, 1.29, 1.33, 17.76, 21.03, (63, 96, 98), mat=2)
        r.bar((x - 1.62, 17.87), (x + 1.62, 17.87), 0, 1.32, 0.29)
        r.bar((x - 1.64, 21.05), (x + 1.64, 21.05), 0, 1.32, 0.29)
        for k in (-1, 1):
            r.bar((x + k * 1.72, 17.81), (x + k * 1.72, 21.12), 0, 1.32, 0.22)
        for j in range(9):
            u = x + math.cos(j * 2.3) * 1.17
            z = 19.4 + math.sin(j * 2.3) * 1.11
            r.pipe(
                p(u, 1.31, z),
                p(u + 0.09, 1.52 + 0.08 * (j % 3), z - 0.06),
                0.32,
                0.18,
                (141 + j * 3, 139 + j * 2, 131),
                n=7,
            )
        foliage(r, x, 1.32, 20.05, 1.21, 6 + sign)
        foliage(r, x + sign * 0.99, 1.32, 18.75, 0.71, 12 + sign)
        if philosophy:
            for j in range(3):
                x0 = x + (j - 1) * 0.34
                r.pipe(
                    p(x0, 1.32, 18.53),
                    p(x0, 1.63 + 0.13 * (j % 2), 18.53),
                    0.025,
                    0.012,
                    (176, 198, 193),
                    n=7,
                    mat=2,
                )
        # Recessed gallery soffit lighting, concrete pin-up cases and paper notices.
        for z in (5.74, 10.17, 14.58):
            u = sign * 8.01
            b(u - 0.14, u + 0.14, 2.77, 4.03, z - 0.79, z + 0.79, WOOD)
            b(u - 0.154, u + 0.154, 2.85, 3.88, z - 0.71, z + 0.71, (184, 156, 111))
            for j in range(4):
                t = z - 0.65 + j * 0.326
                h = 3.04 + 0.117 * (j % 3)
                b(u - 0.16, u + 0.16, h, h + 0.43, t, t + 0.296, [WHITE, PALE, (164, 187, 190)][j % 3])
                for k in range(3):
                    b(u - 0.165, u + 0.165, h + 0.13 + k * 0.065, h + 0.15 + k * 0.065, t + 0.03, t + 0.238, STEEL)
            r.downlight(sign * 9, z, 4.01)
        for t in (8.12, 10.97):
            x = sign * 5.1
            b(x - 0.31, x + 0.31, 0.42, 0.49, t - 0.31, t + 0.31, WOOD)
            b(x - 0.31, x + 0.31, 0.47, 0.97, t - 0.3, t - 0.23, WOOD)
            for dx in (-0.26, 0.26):
                b(x + dx - 0.034, x + dx + 0.034, 0, 0.42, t - 0.27, t + 0.27, DARK)
            r.solid(*r.f(x, t), 0.37, r.front.y, r.front.y + 0.94)
    # Continuous high clerestory with exposed mullions over the back gallery.
    b(-7.32, 7.32, 4.83, 8.29, 24.49, 24.75, STEEL)
    for j in range(14):
        x = -7.19 + j * 1.03
        b(x, x + 0.97, 4.89, 8.2, 24.38, 24.5, (139, 171, 184), mat=2)
        b(x - 0.04, x + 0.02, 4.85, 8.26, 24.17, 24.51, PALE)
    for h in (5.6, 6.82, 7.93):
        b(-7.24, 7.23, h, h + 0.055, 24.19, 24.41, WHITE)
    for u in (-6.14, -3.06, 0, 3.06, 6.14):
        b(u - 0.12, u + 0.12, 8.18, 8.82, 0.12, 24.13, PALE)
    for z in (3.16, 7.08, 11, 14.92, 18.84):
        for x in (-4.6, -1.54, 1.54, 4.6):
            b(x - 1.28, x + 1.28, 8.59, 8.77, z - 1.47, z + 1.47, (227, 230, 221), light=1)
            for k in (-1, 0, 1):
                b(x - 1.29, x + 1.29, 8.52, 8.59, z + k - 0.03, z + k + 0.03, STEEL)
    for x in (-3.82, 1.94):
        for u in (x + 0.09, x + 1):
            b(u, u + 0.77, 1.04, 3.54, 24.44, 24.56, WOOD)
            b(u + 0.06, u + 0.7, 1.98, 3.46, 24.39, 24.45, GLASS)
            b(u + 0.53, u + 0.59, 1.64, 1.97, 24.29, 24.39, STEEL)


def crown(m, outline, h):
    # The aerial shows pitched monitors, grouped skylights, vent boxes and white metal caps.
    for x in range(-72, 97, 11):
        for z in range(-21, 121, 13):
            if not outline.contains(sh.box(x - 4.2, z - 4.8, x + 4.2, z + 4.8)):
                continue
            if abs(x) < 21 and -7 < z < 30:
                continue
            if (x + z) % 3 == 0:
                m.cube(x - 2.27, x + 2.27, h, h + 1.24, z - 2.66, z + 2.66, OLD)
                m.cube(x - 2.42, x + 2.42, h + 1.24, h + 1.41, z - 2.81, z + 2.81, METAL)
                for k in range(5):
                    m.cube(x - 1.8, x + 1.8, h + 0.21 + k * 0.18, h + 0.3 + k * 0.18, z - 2.76, z - 2.66, DARK)
            else:
                for k in (-1, 1):
                    a = x + k * 1.83
                    m.cube(a - 1.06, a + 1.06, h, h + 0.57, z - 3.63, z + 3.63, BASE)
                    lightwell(m, a - 1.13, a + 1.13, z - 3.69, z + 3.69, h + 0.57, 0.82)


def foyer(r, half, length, rector, philosophy, economics):
    y = r.front.y
    C = 5.69 if rector else 8.86
    f = r.f
    b = r.cube
    b(-half, half, -0.52, 0, 0, length, (197, 192, 181))
    b(-half, half, C, C + 0.09, 0, length, WHITE)
    for u in np.arange(-half + 0.37, half, 0.98):
        b(u, u + 0.013, 0, 0.004, 0.03, length - 0.03, OLD)
    for z in np.arange(1, length, 0.98):
        b(-half, half, 0, 0.0041, z, z + 0.014, OLD)
    for z in np.arange(1.34, length - 1.1, 3.92):
        b(-half, half, C - 0.57, C, z - 0.17, z + 0.17, FAIR)
        for u in (-2.32, 2.32):
            for x in [u - 0.58, u + 0.58]:
                b(x, x + 0.02, 4.86, C - 0.53, z - 0.016, z + 0.016, DARK)
            r.downlight(u, z, 4.87)
    for s in (-1, 1):
        u = (half - 0.11) * s
        w = f.wall(r, (u, 0), (u, length), (s * (half + 1), 0))
        w.quad(0, length, y, y + C, 0, FAIR)
        w.bar(0, length, y + 0.04, y + 0.21, 0, 0.08, BASE)
        r.bar((u, 0.11), (u, length - 0.11), 0, C)
        for t in np.arange(1.23, length - 2.8, 4.31):
            w.bar(t, t + 2.51, y, y + 3.1, 0, 0.085, STEEL)
            for k in (t + 0.06, t + 1.28):
                w.bar(k, k + 1.16, y + 0.04, y + 2.95, 0.085, 0.12, WOOD if not rector else GLASS)
                w.bar(k + 0.12, k + 1.04, y + 1.23, y + 2.79, 0.12, 0.17, GLASS, mat=2)
                w.bar(k + 0.83, k + 0.9, y + 0.86, y + 1.28, 0.17, 0.22, METAL)
            w.bar(t + 0.32, t + 2.2, y + 3.2, y + 3.39, 0, 0.091, DARK)
            if not rector:
                w.quad(t, t + 2.52, y + 4.49, y + 7.61, 0.12, GLASS, mat=2)
                w.bar(t + 1.22, t + 1.31, y + 4.47, y + 7.62, 0, 0.15, METAL)
    if not rector:
        upper_gallery(r, half, length, C)
        b(-half, half, 0, C, length - 0.18, length, OLD)
        r.bar((-half, length - 0.09), (half, length - 0.09), 0, C)
        for u in np.arange(-half + 0.5, half - 0.75, 0.31):
            b(u, u + 0.081, 0.32, 3.89, length - 0.29, length - 0.19, WOOD)
        for x in (-3.82, 1.94):
            b(x, x + 1.86, 0, 3.19, length - 0.37, length - 0.27, DARK)
            b(x + 0.11, x + 1.75, 1, 2.96, length - 0.42, length - 0.37, GLASS)
        # Recessed planted stone niches, as documented before the proposed intervention.
        for sign in (-1, 1):
            x = sign * (half - 1.05)
            for z in (7.2, 15.95, 20.2):
                if philosophy and z == 7.2:
                    b(x - 0.65, x + 0.65, 0, 0.69, z - 1.28, z + 1.27, BASE)
                    b(x - 0.52, x + 0.52, 0.69, 0.78, z - 1.21, z + 1.21, (52, 65, 57))
                    for k in range(5):
                        r.pipe(
                            r.front.at(x, 0.76, z - 0.83 + 0.39 * k),
                            r.front.at(x + math.cos(k) * 0.25, 1.44 + 0.2 * math.cos(k), z - 0.83 + 0.39 * k),
                            0.19,
                            0.051,
                            (84, 116, 75),
                            n=7,
                        )
                else:
                    for t in (-0.88, 0.88):
                        b(x - 0.31, x + 0.31, 0, 0.43, z + t - 0.09, z + t + 0.09, DARK)
                    for k in range(5):
                        u = x - 0.4 + 0.16 * k
                        b(u, u + 0.139, 0.43, 0.52, z - 1.18, z + 1.18, WOOD)
                r.bar((x, z - 0.81), (x, z + 0.81), 0, 1.5 if philosophy else 0.54, 0.42)
        for x in (-5.06, 5.06):
            for t in (9.5,):
                b(x - 0.61, x + 0.61, 0.73, 0.81, t - 1.14, t + 1.14, WOOD)
                for k in (-0.86, 0.86):
                    b(x - 0.32, x + 0.32, 0, 0.73, t + k - 0.09, t + k + 0.09, DARK)
                for k in range(6):
                    a = x - 0.37 + 0.08 * k
                    b(a, a + 0.26, 0.81, 0.82 + 0.013 * k, t - 0.72, t - 0.38, WHITE if k % 2 else OLD)
                r.bar((x, t - 0.61), (x, t + 0.61), 0, 0.82, 0.59)
    if not rector:
        aula(r, philosophy, economics)
    end = length - 4 if rector else (15.0 if economics else 15.96)
    u = 2.69 if rector else 2.64
    lane = [[*f(x, z), y] for x, z in [(-u, 4), (u, 4), (u, end), (-u, end)]]
    return dict(
        rooms=[[rect(f, -half, half, 0, length)]],
        floors=[y],
        ceilings=[y + C],
        voids=[],
        lanes=[lane],
        shops=[],
        lighting=[*f.o, *f.s, [[0.13 - half, 0.09, half - 0.13, length - 0.09]]],
    )


def bulk(m, local_ring, h, half, length, rector):
    # The historic footprints include re-entrant courts and narrow teaching wings.
    floor = sh.set_precision(sh.Polygon(local_ring).buffer(0), 0.12)
    if rector:
        floor = floor - sh.box(-8.04, -6, 8.04, length + 6)
        floor |= sh.box(-6.34, 0, 6.34, length)
        floor |= sh.box(-9.72, 10, 9.72, 22)
    else:
        floor -= sh.box(-23.67, -33, 23.67, 2.51)
        floor |= sh.box(-half - 0.29, 0, half + 0.29, length + 1)
        floor |= sh.box(-16.24, 2, 16.24, 19.1)
    floor = sh.set_precision(floor, 0.02)
    assert floor.geom_type == "Polygon"
    outline = sh.orient_polygons(floor)
    for k, ring in enumerate((outline.exterior, *outline.interiors)):
        verts = list(ring.coords)
        for j, (a, b) in enumerate(zip(verts, verts[1:])):
            if math.dist(a, b) < 0.06:
                continue
            if abs(a[1] - b[1]) < 0.001 and (abs(a[1]) < 0.001 or (rector and abs(a[1] - length) < 0.001)):
                if min(a[0], b[0]) < 0 < max(a[0], b[0]):
                    side = 1 if a[1] > 0 else -1
                    extra = max(abs(a[0]), abs(b[0]))
                    w = m.f.wall(m, (-extra, a[1]), (extra, a[1]), (0, a[1] - side))
                    for x in (0, extra + half):
                        if extra - half > 0.01:
                            w.bar(x, x + extra - half, m.front.y - 2.94, m.front.y + h, -0.11, 0.041, FAIR)
                    continue
            edge(m, a, b, h, j)
    roof(m, outline, h)
    if not rector:
        crown(m, outline, h)
    return floor


def ensemble(W, i, q):
    name, address, _, _, _, y = SITES[i]
    rector = name == "Rectorate"
    philosophy = name == "Philosophy"
    half, length, h = (5.89, 36, 9.1) if rector else (10.42, 25, 11.94)
    f = frame(i)
    base = float(W.th_v(*np.array(q).T).mean())
    m, r = Model(q, f, y - base), Model(q, f, y)
    perimeter = bulk(m, local(f, q), h, half, length, rector)
    if not rector:
        door(m, r, half, 0, -1, False)
    distance = approach(r, W, half - 0.39, 0, -1)
    gates = [rect(f, -1.82, 1.82, -1.53, 1.53)]
    if rector:
        gates = [rect(f, -4.25, 4.25, -1.53, 1.53)]
        approach(r, W, half - 0.39, length, 1)
        gates.append(rect(f, -4.25, 4.25, length - 1.6, length + 1.6))
        for sign, t in ((-1, 19.8), (1, 17.65)):
            perimeter |= tower(m, sign * 17.84, t, 6.31, 13.41, True)
            perimeter |= tower(m, sign * 11.38, t + 4, 3.54, 10.81, True)
        for z, sign in [(0, -1), (length, 1)]:
            w = f.wall(m, (-half, z), (half, z), (0, z - sign))
            w.quad(0, w.L, m.front.y + 5.61, m.front.y + h, 0, GLASS, mat=2, light=m.pane())
            for u in (0, w.L - 1.42):
                w.bar(u, u + 1.42, m.front.y - 2.1, m.front.y + h, -0.4, 0.51, FAIR)
            w.bar(w.L / 2 - 0.62, w.L / 2 + 0.62, m.front.y + 5.61, m.front.y + h + 0.9, 0, 0.68, FAIR)
            inward = f.wall(r, (-half, z), (half, z), (0, z + sign))
            for u in (0, w.L - 1.42):
                inward.bar(u, u + 1.42, y, y + 5.7, -0.51, 0.41, FAIR)

            for x in np.linspace(0.08, w.L - 0.08, 10):
                w.bar(x - 0.07, x + 0.07, m.front.y + 5.62, m.front.y + h, 0, 0.37, FAIR)
            w.bar(0, w.L, m.front.y + 5.36, m.front.y + 5.64, -0.13, 1.6, FAIR)
        lightwell(m, -2.31, 2.31, 0.1, length - 0.1, h, 1.04)
    else:
        portico(m, half, 0, h)
        # Repeated lecture shells flank the central terrace. Long service slits
        # and metallic ridges echo the folded lecture roofs in the plan.
        for sign in (-1, 1):
            if philosophy:
                perimeter |= tower(m, sign * 6.18, 7.44, 4.76, 18.43, True)
                perimeter |= tower(m, sign * 14.19, 1.04, 4.33, 14.23, True)
            else:
                perimeter |= tower(m, sign * 17.01, 2.19, 8.23, 17.24)
                perimeter |= tower(m, sign * 5.35, 6.55, 3.42, 16.63, True)
                a, b = sorted((sign * 11.26, sign * 20.52))
                m.cube(a, b, 3.65, 11.72, -6.14, 3.71, FAIR)
                w = f.wall(m, (a, -6.14), (b, -6.14), (0, 0))
                w.quad(0.34, w.L - 0.34, m.front.y + 4.41, m.front.y + 10.98, 0.034, GLASS, mat=2, light=m.pane())
                for x in np.arange(0.42, w.L - 0.4, 1.12):
                    w.bar(x, x + 0.087, m.front.y + 4.41, m.front.y + 11.03, 0, 0.128, METAL)
                y = m.front.y
                for c in (0, w.L - 0.58):
                    w.bar(c, c + 0.58, y + 3.68, y + 11.72, 0, 1.17, RIB)
                    w.bar(c + 0.12, c + 0.43, y + 4.33, y + 10.98, 1.17, 1.247, FAIR)
                for t in (4.38, 7.83, 10.76):
                    w.bar(0.19, w.L - 0.19, y + t, y + t + 0.22, 0, 0.94, PALE)
                w.bar(0, w.L, y + 3.66, y + 4.19, 0, 1.18, OLD)
                lightwell(m, a - 0.2, b + 0.2, -7.41, 3.71, 11.72, 1.88)
            for x in (-8.38, -3.22, 1.94):
                if sign == 1:
                    continue
                lightwell(m, x, x + 4.46, 4.4, length + 1.04, h + 0.07, 1.63)
        for x, z in [(-14.63, 23.21), (14.63, 23.21), (-12.28, 37.5), (12.28, 37.5)]:
            point = sh.Point(x, z)
            if perimeter.contains(point):
                perimeter |= tower(m, x, z, 4.01, h + 2.42, True)
    hall = foyer(r, half, length, rector, philosophy, name == "Economics")
    walls = [f(*p) for p in perimeter.exterior.coords[:-1]]
    print(
        name, len(walls), np.round(f(0, -distance), 2), np.round(f(0, 0), 2), np.round(f(0, length), 2), r.front.y
    )
    return m, r, walls, gates, hall


def scholars(r, W):
    # A bronze pair reading, on the northeast edge of the inset court.
    f = r.f
    a, b = 9.18, -10.98
    h = W.th(*f(a, b))
    x, z = f(a, b)
    column(
        r,
        x,
        z,
        [
            (h - 0.4, 2.38),
            (h + 0.26, 2.38),
            (h + 0.27, 2.08),
            (h + 0.57, 2.08),
            (h + 0.58, 1.66),
            (h + 1.26, 1.66),
        ],
        FAIR,
        n=18,
    )
    r.solid(x, z, 2.12, h - 0.4, h + 1.2)

    def p(u, y, v):
        return r.front.at(a + u, h + 1.26 + y, b + v)

    for s, k in ((-1, 0.88), (1, 1.04)):
        x, z = f(a + s * 0.58, b)

        def staff(profile):
            column(r, x, z, [(h + 1.26 + y * k, rad * k) for y, rad in profile], BRONZE, n=12)

        staff(
            [
                (0, 0.64),
                (0.26, 0.59),
                (1.6, 0.38),
                (2.21, 0.49),
                (2.36, 0.22),
                (2.55, 0.16),
                (2.58, 0.22),
                (2.94, 0.26),
                (3.1, 0.08),
            ]
        )
        for i in np.linspace(-1.32, 1.32, 8):
            r.pipe(
                p(0.58 * s + 0.59 * k * math.sin(i), 0.04, 0.59 * k * math.cos(i)),
                p(0.58 * s + 0.35 * k * math.sin(i), 1.85 * k, 0.36 * k * math.cos(i)),
                0.052,
                0.027,
                BRONZE,
                n=6,
            )
        for hand in (-1, 1):
            u = 0.58 * s
            elbow = p(u + hand * 0.48 * k, 1.64 * k, 0.31 * k)
            end = p(u + hand * 0.16 * k, 1.87 * k, 0.58 * k)
            if hand < 0 and s < 0:
                elbow, end = p(u - 0.71, 2, 0.29), p(u - 1.11, 2.46, 0.56)
            r.pipe(p(u + hand * 0.31, 2.13 * k, 0.02), elbow, 0.22, 0.141, BRONZE, n=9)
            r.pipe(elbow, end, 0.15, 0.09, BRONZE, n=9)
            r.pipe(end, np.add(end, (0, 0.15, 0.04)), 0.096, 0.069, BRONZE, n=8)
        r.cube(
            a + s * 0.58 - 0.31,
            a + s * 0.58 + 0.31,
            h + 1.26 + 1.65 * k,
            h + 1.26 + 2.01 * k,
            b + 0.37,
            b + 0.55,
            (85, 82, 66),
        )
        r.pipe(p(s * 0.58, 2.76 * k, 0.19), p(s * 0.58, 2.69 * k, 0.31), 0.064, 0.026, BRONZE, n=7)
        r.pipe(p(s * 0.58, 2.58 * k, 0.14), p(s * 0.58, 2.27 * k, 0.29), 0.149, 0.066, BRONZE, n=8)


def furniture(r, W):
    f = r.f
    b = r.cube
    # Segmented stone seats along the edges of the lower court.
    for x, z, d in [(-9, -14.5, 7.6), (8, 15.78, 6.6), (-12.32, 15.78, 5.61), (12.47, -14.6, 3.8)]:
        units = math.ceil(d / 1.94)
        for k in range(units):
            u = x - d / 2 + d * k / units
            v = u + d / units - 0.027
            y = W.th(*f((u + v) / 2, z))
            b(u + 0.14, v - 0.14, y - 0.25, y + 0.39, z - 0.26, z + 0.26, BASE)
            b(u, v, y + 0.39, y + 0.54, z - 0.37, z + 0.37, PALE)
            r.bar((u + 0.22, z), (v - 0.22, z), y - 0.06, y + 0.54, 0.31)
    for x, z in [(-26, -21), (12, -20), (19, -20), (-27, 20), (11, 20), (23, 19)]:
        y = W.th(*f(x, z))
        for k in range(7):
            a = math.tau * k / 7
            foliage(r, x + 1.57 * math.cos(a), y + 0.49, z + 1.55 * math.sin(a), 0.48 + (k % 4) * 0.09, k)
    for x, z in [(-59, 9), (-63, -2.36), (-75, -2.63), (-82, 10.17), (-21, -24), (23, -22)]:
        y = W.th(*f(x, z))
        u, v = f(x, z)
        column(r, u, v, [(y - 0.18, 0.16), (y + 3.09, 0.11)], WOOD, n=8)
        for k in range(7):
            h = y + 0.91 + 0.65 * k
            radius = 1.27 - k * 0.138
            column(
                r,
                u,
                v,
                [(h, radius * 0.81), (h + 0.13, radius), (h + 1.16, 0.11)],
                (57 + k * 2, 77 + k * 3, 53 + k),
                10,
            )
        r.solid(u, v, 0.35, y - 0.18, y + 4.8)
    for x, z in [(-31.3, -1.7), (-31.3, 9.12), (14.8, -23), (30, -9.6), (-22, 29)]:
        u, v = f(x, z)
        y = W.th(u, v)
        column(r, u, v, [(y - 0.06, 0.24), (y + 0.76, 0.32), (y + 0.82, 0.35)], STEEL, 10)
        column(r, u, v, [(y + 0.811, 0.27), (y + 0.84, 0.27)], DARK, 10)
        for k in range(9):
            a = math.tau * k / 9
            column(
                r, u + 0.3 * math.cos(a), v + 0.3 * math.sin(a), [(y + 0.08, 0.028), (y + 0.73, 0.031)], WOOD, 5
            )
        r.solid(u, v, 0.3, y, y + 0.82)


def campus(W, shells, out):
    f = GRID
    shape = lambda a, b, c, d: sh.Polygon(rect(f, a, b, c, d))
    court = shape(-14.3, 14.3, -13.6, 14.8)
    ground = shape(-34, 28, -27, 28) | shape(-32, 2, 27, 46) | shape(-21, 18, -46, -26) | shape(26, 45, -19, 16)
    ground |= shape(-134, -30, 0.23, 7.44) | shape(-99, -83, -5, 13)
    ground |= sh.LineString([f(-130, 3.55), f(-144, 3.55), f(-158, 12)]).buffer(1.81)
    ground |= shape(-44, -25, -14, 22)
    ground -= sh.union_all(shells)
    q = rect(f, -160, 53, -50, 50)
    r = Model(q, f, 0)
    scholars(r, W)
    # Low masonry planting beds and individually slatted benches.
    for j, (x, z) in enumerate([(-26, -21), (12, -20), (19, -20), (-27, 20), (11, 20), (23, 19)]):
        h = W.th(*f(x, z))
        b = r.cube
        ground -= shape(x - 2.37, x + 2.37, z - 2.26, z + 2.26)
        b(x - 2.44, x + 2.44, h - 0.44, h + 0.31, z - 2.35, z + 2.35, BASE)
        b(x - 2.51, x + 2.51, h + 0.31, h + 0.46, z - 2.41, z + 2.41, RIB)
        b(x - 2.28, x + 2.28, h + 0.46, h + 0.5, z - 2.15, z + 2.15, (86, 91, 62))
        for a, bp in zip(
            [(-2.31, -2.23), (2.31, -2.23), (2.31, 2.23), (-2.31, 2.23)],
            [(2.31, -2.23), (2.31, 2.23), (-2.31, 2.23), (-2.31, -2.23)],
        ):
            r.bar((x + a[0], z + a[1]), (x + bp[0], z + bp[1]), h - 0.3, h + 0.46, 0.17)
        u, v = f(x, z)
        column(r, u, v, [(h + 0.44, 0.2), (h + 3, 0.11)], WOOD, n=8)
        if j in (0, 2, 4):
            column(
                r, u, v, [(h + 1, 0.78), (h + 1.83, 1.44), (h + 4.07, 1.11), (h + 6.46, 0.07)], (59, 83, 60), n=11
            )
        else:
            for t in (0, 2.1, 4.2):
                column(
                    r,
                    u + math.cos(t) * 0.67,
                    v + math.sin(t) * 0.67,
                    [(h + 1.72, 0.88), (h + 2.27, 1.63), (h + 3.33, 1.46), (h + 4.23, 0.58)],
                    (78 + int(t * 4), 100, 56),
                    n=9,
                )
    for x, z in [(-55, -0.84), (-65, -0.84), (-77, 8.48), (-56, 8.38), (-8, 24), (21, -15.4)]:
        h = W.th(*f(x, z))
        for off in (-0.88, 0.88):
            r.cube(x + off - 0.06, x + off + 0.06, h - 0.11, h + 0.44, z - 0.27, z + 0.27, DARK)
        for j in range(5):
            r.cube(x - 1.21, x + 1.21, h + 0.44, h + 0.51, z - 0.29 + j * 0.125, z - 0.178 + j * 0.125, WOOD)
        r.bar((x - 0.97, z), (x + 0.97, z), h - 0.05, h + 0.54, 0.31)
    for x, z in [
        (-35, -5.7),
        (-35, 10.22),
        (-72, -2.21),
        (-72, 9.87),
        (23, -13.62),
        (24, 14.74),
        (-19, -24),
        (-25, 25),
    ]:
        a, b = f(x, z)
        h = W.th(a, b)
        column(r, a, b, [(h - 0.16, 0.142), (h + 0.55, 0.142), (h + 0.58, 0.076), (h + 5.73, 0.062)], STEEL, n=8)
        r.solid(a, b, 0.12, h, h + 5.7)
        for sign in (-1, 1):
            v = z + sign * 0.38
            r.cube(x - 0.24, x + 0.24, h + 5.57, h + 5.82, v - 0.37, v + 0.37, DARK)
            r.cube(x - 0.19, x + 0.19, h + 5.52, h + 5.57, v - 0.31, v + 0.31, LAMP, light=1)
        r.shine(a, h + 5.48, b)
    for i in range(3):
        x, z = f(28 + 2.17 * i, 9.24)
        h = W.th(x, z)
        column(r, x, z, [(h - 0.29, 0.12), (h + 0.31, 0.12), (h + 0.38, 0.056), (h + 7.61, 0.032)], METAL, n=7)
        r.solid(x, z, 0.1, h, h + 7.61)
        for k in range(9):

            def banner(j, y):
                return r.front.at(28 + 2.17 * i + j * 0.19, h + y - 0.049 * j, 9.24 + math.sin(j) * 0.131)

            pts = [banner(k, 7.53), banner(k + 1, 7.53), banner(k + 1, 5.08), banner(k, 5.08)]
            for sign in (-1, 1):
                r.face(pts, [(158, 58, 43), WHITE, (198, 198, 195)][i], (0, 0, sign))
    furniture(r, W)
    ground = clear_paving(W, ground)
    # Local built-in courtyard clutter is displaced only under the new paving.
    removed = []
    hide = []
    for p in W.posts:
        x, z, rad = p[:3]
        if len(p) > 5 and p[5] == "solid" and 1120 < x < 1210 and abs(local(f, [x, z])[1] - 3.55) < 1.76:
            # Replace only the procedural furniture that occupies the axial footway.
            hide.append(
                {"ring": list(sh.Point(x, z).buffer(0.91, quad_segs=4).exterior.coords)[:-1], "above": 0.19}
            )
        if len(p) == 5 and 1095 < x < 1310 and -372 < z < -274 and ground.contains(sh.Point(x, z)):
            removed.append([round(x, 3), round(z, 3), 0.12])
    # Remove the generated street furniture, scaffold and barriers in the historic central square.
    # This polygon stays off the street and excludes shell interiors.
    for patch in (
        shape(-31, 27, -25, 27),
        shape(-26, -6, 25, 42),
        shape(26, 42, -14, 8),
        shape(-13, 10, -43, -25),
        shape(-88, -31, -0.62, 8.2),
    ):
        for piece in polygons(patch - sh.union_all(shells)):
            hide.append({"ring": list(piece.exterior.coords)[:-1], "above": 0.18})
    label = dict(address="Универзитетски плоштад", district="Центар", status="UKIM")
    write_ultra_asset(
        r,
        "osm_square_ukim_court",
        r.cx,
        r.cz,
        q,
        **label,
        freestanding=True,
        out_root=out,
        elevation_mode="absolute",
        lamps=r.lamps,
        night_attr="_FIXTURE_ID",
        extra=dict(solids=r.solids, dropPosts=removed, hide=hide),
    )
    m = MeshBuilder()
    field = ground - court
    edge = field - field.buffer(-0.21, join_style=2)
    for poly, col in [(field - edge, (207, 201, 187)), (edge, (141, 139, 130)), (ground & court, (170, 151, 131))]:
        for component in polygons(poly, 0.001):
            t = triangles(component, 1.32).reshape(-1, 2)
            v = np.column_stack([t[:, 0] - r.cx, np.full(len(t), paving.LIFT / 100), t[:, 1] - r.cz]).reshape(
                -1, 3, 3
            )
            v = v[np.linalg.norm(np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0]), axis=1) > 0.0001]
            if len(v):
                m.add_mesh(v.reshape(-1, 3), np.arange(len(v) * 3).reshape(-1, 3), col, light=163)
    outline = [[list(a.coords) for a in (p.exterior, *p.interiors)] for p in polygons(ground)]
    write_ultra_asset(
        m,
        "osm_square_ukim_axis",
        r.cx,
        r.cz,
        q,
        **label,
        out_root=out,
        elevation_mode="conform",
        extra={"pave": outline},
    )
    print("plaza", round(ground.area), len(removed))


def generate(out=Path("tmp/ukim2/buildings")):
    W = city()
    raw = source_rings(SITES)
    shells = []
    for i, _, idx, dx, dz, _ in ultrabld._matches(W, [(i, dict(ring=q)) for i, q in raw.items()]):
        assert dx == dz == 0
        q = list(W.buildings[idx]["ring"])
        m, r, walls, gates, hall = ensemble(W, i, q)
        shells.append(sh.Polygon(walls))
        name, address = SITES[i][:2]
        for folder, obj, free, extra in [
            (
                f"osm_{i}_Ukim{name}",
                m,
                False,
                dict(noStairs=True, noSkirt=True, solids=m.solids, walls=walls, gates=gates),
            ),
            (f"osm_square_ukim_{name.lower()}_inside", r, True, dict(inside=True, solids=r.solids, hall=hall)),
        ]:
            write_ultra_asset(
                obj,
                folder,
                m.cx,
                m.cz,
                q,
                address=address,
                district="Центар",
                status="UKIM",
                out_root=out,
                freestanding=free,
                extra=extra,
                lamps=obj.lamps,
                elevation_mode="absolute" if free else "terrain_mean",
                night_attr="_FIXTURE_ID" if free else "_WINDOW_ID",
            )
    campus(W, shells, out)
    return W, shells


if __name__ == "__main__":
    generate()
