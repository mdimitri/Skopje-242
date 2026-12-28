"""Build the eastern rail network from the same world data as the train simulation.
Run with the game venv from the repository root. Coordinates are metres, Y up.
"""

from pathlib import Path
import math, sys, random, pickle, json
import numpy as np
import shapely as sh

sys.path[:0] = ["src", "tools"]
from centar_facade import Building, Wall
from square_kit import write_ultra_asset
from centar_buildings import ring
import istrail

dest = Path("assets/buildings")
walks, solids, lamps, gates = [], [], [], []


def walk(x, z, w, d, y, end=None, angle=None):
    a = math.atan2(rot[1, 0], rot[0, 0]) if angle is None else angle
    walks.append([0, *project((x, z)), math.cos(a), math.sin(a), w / 2, d / 2, y, y if end is None else end])


def post(x, z, r, low, high):
    solids.append([*project((x, z)), r, low, high])


def barrier(x, z, w, d, lo, hi):
    r = min(w, d) / 2
    for v in np.linspace(-max(w, d) / 2 + r, max(w, d) / 2 - r, math.ceil(abs(w - d) / max(0.29, r)) + 1):
        post(x + (v if w > d else 0), z + (v if w <= d else 0), r, lo, hi)


def lamp(x, y, z):
    lamps.append([*project((x, z)), y - 6.5])
    block(x, y, z, 1.52, 0.08, 0.42, light, 1)
    block(x, y + 0.08, z, 1.63, 0.09, 0.5, steel)


def gate(x, z, w, d):
    gates.append(project([(x + a * w / 2, z + b * d / 2) for a, b in [(-1, -1), (1, -1), (1, 1), (-1, 1)]]).tolist())


c, s = 5 / math.sqrt(61), 6 / math.sqrt(61)
rot = np.array([[c, s], [-s, c]])
origin = np.array([1480.0, 701.0])


def project(q):
    return np.array(q) @ rot.T + origin


rng = random.Random(144759771)
cement = (174, 167, 151)
edge = (206, 200, 184)
shade = (125, 119, 108)
blue = (48, 78, 101)
ink = (40, 48, 54)
steel = (123, 138, 143)
al = (203, 209, 204)
cream = (238, 229, 199)
gold = (238, 179, 56)
red = (152, 57, 38)
glass = (65, 103, 119)
light = (255, 238, 193)


def tone(col, d):
    return tuple(max(0, min(255, int(k + d))) for k in col)


def block(x, y, z, w, h, d, col, lit=0):
    m.box(x, y, z, w, h, d, col, mat=2 if lit else 0, light=lit)


def line(a, b, r, col, n=6):
    m.tube(a, b, r, r, col, n=n)


def face(a, b, c, d, col, lit=0):
    m.quad(a, b, c, d, col, light=lit, mat=2 if lit else 0)


def section(x1, x2, pts, col):
    # Solid extrusion of a convex y,z profile.
    n = len(pts)
    v = [(x, y, z) for x in (x1, x2) for y, z in pts]
    tris = []
    for i in range(n):
        j = (i + 1) % n
        tris.extend([(i, j, j + n), (i, j + n, i + n)])
    for i in range(1, n - 1):
        tris.extend([(0, i + 1, i), (n, n + i, n + i + 1)])
    m.add_mesh(v, tris, col)


def sign(x, y, z, string, size, side, width):
    wall = Wall(m, (x - width / 2, z), (x + width / 2, z), (x, z + side))
    wall.bar(0, width, y - 0.16, y + size + 0.16, 0, 0.13, blue)
    wall.text(string, width / 2, y, size, 0.125, 0.192, cream)


def begin():
    global m
    m = Building([(-1, -1), (1, -1), (1, 1), (-1, 1)])


def finish(name, addr, q, free=False, extra=None):
    # The stock box helper winds its six faces inward. Orient each closed box here.
    for j in range(3):
        for v, n in zip(m._pos[j], m._nrm[j]):
            if len(v) == 36 and np.mean(np.sum((v - v.mean(0)) * n, axis=1)) < 0:
                v.reshape(-1, 3, 3)[:, [1, 2]] = v.reshape(-1, 3, 3)[:, [2, 1]]
                n *= -1
    write_ultra_asset(
        m,
        name,
        *origin,
        q,
        out_root=dest,
        angle=math.atan2(rot[0, 1], rot[0, 0]),
        address=addr,
        status="Железничка мрежа",
        district="Скопје Исток",
        freestanding=free,
        elevation_mode="absolute",
        night_attr="_FIXTURE_ID" if free else "_WINDOW_ID",
        extra=dict(noShape=True, **(extra or {})),
        emission_linear=(1, 0.86, 0.61),
    )


def facade(a, b, out, rail):
    w = Wall(m, a, b, out)
    n = round(w.L / 1.53)
    step = w.L / n
    for i in range(n):
        u = i * step
        entry = abs(u + step / 2 - w.L / 2) < 3.15
        opaque = not entry and ((i // 3) % 4 == 0 if rail else (i // 2) % 5 in (0, 1))
        for j, (y, h) in enumerate([(0, 2.64), (2.64, 1.08), (3.72, 2.15), (5.87, 1.66)]):
            if entry and not j:
                continue
            solid = opaque and j < 3
            col = (
                tone(cement, 16 if rail else 35)
                if solid
                else tone((105, 84, 67) if rail else glass, rng.randint(-9, 9))
            )
            w.quad(u, u + step, y, y + h, 0, col, mat=0 if solid else 2, light=0 if solid else m.pane())
            if not solid and j == 0 and entry:
                w.bar(u + 0.17, u + 0.205, 0.78, 1.54, 0.02, 0.15, al)
        w.bar(u, u + 0.064, 2.64 if entry else 0, 7.53, 0, 0.1, ink if rail else steel)
    for y in [2.64, 3.72, 5.87, 7.46]:
        w.bar(0, w.L, y, y + 0.07, 0.002, 0.112, ink if rail else al)
    w.bar(0, w.L, -1.7, 0.015, -0.03, 0.04, shade)
    w.bar(0, w.L, 7.53, 7.98, 0, 0.18, shade)
    if w.L > 14:
        L = w.L / 2
        w.bar(L - 5, L + 5, 3.26, 3.48, 0.06, 2.65, steel)
        for u in np.linspace(L - 4.85, L + 4.85, 8):
            w.bar(u - 0.035, u + 0.035, 3.15, 3.26, 0.08, 2.63, ink)
            line(w.at(u, 3.48, 2.51), w.at(u, 5.55, 0.09), 0.037, steel)
        w.bar(L - 3.65, L + 3.65, 2.67, 3.16, 0.11, 0.25, blue)
        w.text("ВЛЕЗ", L, 2.75, 0.31, 0.25, 0.29, cream)


def halls():
    for rail in (True, False):
        begin()
        gates.clear()
        if rail:
            x1, x2, z1, z2 = -18.7, 16.9, -46, 45.46
            facade((x2, z1), (x2, z2), (21, 0), True)
        else:
            x1, x2, z1, z2 = -42.92, -18.7, -32.1, 31.8
            facade((x1, z1), (x1, z2), (-46, 0), False)
        for z, side in [(z1, -1), (z2, 1)]:
            if rail:
                facade((x1, z), (x2, z), (0, z + side), True)
                if side < 0:
                    block(-1, 3.36, z - 2.95, 19, 0.78, 5.9, cement)
                    for x in np.linspace(-10.4, 8.4, 43):
                        block(x, 4.14, z - 5.8, 0.048, 1.05, 0.05, ink)
                    block(-1, 5.17, z - 5.8, 19, 0.086, 0.095, steel)
                    for x in (-9.8, 7.8):
                        block(x, -1.6, z - 4.7, 0.42, 4.96, 0.42, shade)
            else:
                facade((x1, z), (x2, z), (x1, z + side), False)
        if rail:
            for a, b in [(z1, -32.1), (31.8, z2)]:
                facade((x1, a), (x1, b), (-25, a), True)
        else:
            for side in (-1, 1):
                sign(-30.8, 4.08, z1 - 0.11 if side < 0 else z2 + 0.11, "АВТОБУСКА СТАНИЦА", 0.62, side, 13)
        xc, zc = (x1 + x2) / 2, (z1 + z2) / 2
        for z, side in [(z1, -1), (z2, 1)]:
            gate(xc, z, 5.8, 1)
            entrance(xc, z, 0, side)
        gate(x1 if not rail else x2, zc, 1, 5.8)
        gate(-18.7, 0, 1, 6)
        if rail:
            entrance(x2, zc, 1, 0)
            for a, b in [(z1, -32.1), (31.8, z2)]:
                gate(x1, (a + b) / 2, 1, 5.8)
                entrance(x1, (a + b) / 2, -1, 0)
        else:
            block((x1 + x2) / 2, 7.94, (z1 + z2) / 2, x2 - x1, 0.14, z2 - z1, shade)
        osm = 144759771 if rail else 1512281050
        q = ring(osm)
        walls = project([(x1, z1), (x2, z1), (x2, z2), (x1, z2)]).tolist()
        finish(
            "osm_" + str(osm) + ("_Skopje_Rail" if rail else "_Skopje_Bus"),
            "Железничка станица Скопје" if rail else "Автобуска станица Скопје",
            q,
            extra=dict(noSkirt=True, noStairs=True, walls=walls, gates=gates),
        )


def support(x, z):
    # Broad, chamfered concrete piers and dark bearing seats.
    r = 0.81 if x in (17.96, 33) else 0.94
    barrier(x, z, r * 2, r * 2, -3.6, 7.64)
    pts = [
        (x + a * r, z + b * r)
        for a, b in [(-1, -0.72), (-0.72, -1), (0.72, -1), (1, -0.72), (1, 0.72), (0.72, 1), (-0.72, 1), (-1, 0.72)]
    ]
    m.prism(pts, -3.6, 7.64, tone(cement, rng.randrange(-13, 10)))
    block(x, 7.64, z, 1.57, 0.23, 1.57, ink)
    block(x, 7.87, z, 2.12, 0.32, 2.2, shade)


def structure():
    for j in range(10):
        z = -44 + j * 10.55
        for xa, xb in [(-146, -10), (10.59, 156)]:
            section(
                xa,
                xb,
                [
                    (10.24, z - 5.275),
                    (10.24, z + 5.275),
                    (9.41, z + 5.275),
                    (8.05, z + 3.28),
                    (8.05, z - 3.28),
                    (9.41, z - 5.275),
                ],
                tone(cement, rng.randrange(-8, 7)),
            )
        for x in np.arange(-144, 156, 6):
            if -10 < x < 10.59:
                continue
            block(x, 8.026, z, 0.04, 0.031, 6.51, shade)
    for l, r in [(-49.275, -36.3), (-32.7, -17.8), (-14.2, 3.1), (6.7, 56.225)]:
        block(0.295, 8.05, (l + r) / 2, 20.59, 2.19, r - l, cement)
    for x in [-139, -109, -79, -49, -18.7, 17.96, 33, 50, 81, 112, 143]:
        for z in [-46.7, -32.5, -27.1, -13.1, -7.7, 6.3, 11.7, 25.7, 31.1, 45.1, 53.8]:
            if x == -18.7 and -32.5 < z < 32:
                continue
            support(x, z)
    for x in [-124, -94, -64, -34, 0, 34, 65, 96, 127]:
        for z in np.arange(-40, 52, 10.55):
            block(x, 9.23, z + 1.15, 2.3, 0.22, 0.48, steel)
            block(x, 9.18, z + 1.15, 2.15, 0.053, 0.38, light, 1)
    for side, z in [(-1, -49.275), (1, 56.225)]:
        for i in range(50):
            x = -143 + 6.04 * i
            block(x, 9.48, z, 6.01, 0.92, 0.19, tone(cement, rng.randint(-10, 6)))
            block(x, 10.4, z, 6.03, 0.13, 0.31, edge)
            if side > 0 or not -28 < x < 22:
                block(x, 11.46, z, 6.04, 0.086, 0.098, steel)
            if side < 0 and -28 < x < 22:
                continue
            for k in range(12):
                block(x - 2.87 + k * 0.504, 10.53, z, 0.044, 0.93, 0.05, steel)
        sign(34, 10.54, z + side * 0.13, "ЖЕЛЕЗНИЧКА СТАНИЦА СКОПЈЕ", 0.78, side, 23.5)
    for x in (-110, -48, 19, 51, 112):
        for z in (-49.5, 56.43):
            block(x, 8.46, z, 0.18, 1.99, 0.18, steel)


def track(z, active):
    # The approach geometry shares these deck endpoints.
    block(5, 10.24, z, 302, 0.2, 3.02, (123, 98, 78) if active else (117, 115, 105))
    n = 375
    for x in np.linspace(-145.7, 155.7, n):
        block(x, 10.44, z, 0.22, 0.12, 2.6, tone((104, 84, 65) if active else shade, rng.randint(-12, 10)))
    for off in (-0.72, 0.72):
        block(5, 10.56, z + off, 302, 0.13, 0.116, (104, 72, 49))
        block(5, 10.69, z + off, 302, 0.05, 0.083, (187, 184, 167) if active else (135, 96, 65))
    for x in [-144, 154] if not active and z != 37.7 else [-144] if z == 37.7 else []:
        barrier(x, z, 0.22, 2.54, 10.44, 11.67)
        for t in (-0.72, 0.72):
            block(x, 10.54, z + t, 0.22, 0.98, 0.18, steel)
        for j in range(5):
            block(x, 11.46, z + (j - 2) * 0.5, 0.23, 0.24, 0.5, red if j % 2 == 0 else cream)
    if active:
        line((-146, 16.02, z), (156, 16.02, z), 0.028, ink, 4)
        for x in (-122, -77, -35, 27, 73, 118):
            line((x, 16.02, z), (x, 17.78, z), 0.028, steel, 4)


def furniture(z):
    for x in (-125, -88, -53, 43, 78, 115, 144):
        post(x, z, 0.1, 11.42, 18.3)
        lamps.append([*project((x, z)), 12.0])
        block(x, 11.42, z, 0.17, 6.85, 0.17, steel)
        for sg in (-1, 1):
            line((x, 17.92, z), (x, 18.59, z + sg * 1.35), 0.065, steel)
            block(x, 18.54, z + sg * 1.49, 0.33, 0.15, 0.66, ink)
            block(x, 18.5, z + sg * 1.49, 0.27, 0.045, 0.58, light, 1)
    for x in (-65, 52, 100):
        barrier(x + 1.28, z, 3.15, 0.59, 11.42, 12.5)
        for k in range(5):
            u = x + k * 0.64
            block(u, 11.89, z, 0.59, 0.13, 0.59, edge)
            block(u, 12.02, z + 0.23, 0.59, 0.48, 0.12, edge)
        for u in (x, x + 2.56):
            block(u, 11.42, z, 0.105, 0.47, 0.45, steel)


def stairs(z):
    # 66 risers, a level landing and guard rails, clear opening 3.6 m.
    for i in range(66):
        x = -10 + i * 0.29 + (1.45 if i >= 33 else 0)
        y = 11.42 * (i + 1) / 66
        walk(x + 0.145, z, 0.291, 3.56, y)
        block(x + 0.145, y - 0.34, z, 0.29, 0.34, 3.56, edge)
        block(x + 0.023, y + 0.002, z, 0.046, 0.014, 3.46, (226, 205, 127))
    walk(0.295, z, 1.452, 3.56, 5.71)
    barrier(-10.04, z, 0.1, 3.6, 11.42, 12.52)
    block(0.295, 5.42, z, 1.45, 0.29, 3.56, cement)
    for sg in (-1, 1):
        a = z + sg * 1.76
        barrier(0.295, a, 20.59, 0.12, 11.42, 12.54)
        for j in range(66):
            post(-9.855 + j * 0.29 + (1.45 if j >= 33 else 0), a, 0.07, 0, 1 + 11.42 * (j + 1) / 66)
        barrier(0.295, a, 1.45, 0.12, 0, 6.7)
        block(0.295, 11.42, a, 20.59, 0.48, 0.12, edge)
        block(0.295, 11.9, a, 20.59, 0.56, 0.05, steel)
        block(0.295, 12.46, a, 20.59, 0.08, 0.105, blue)
        for x in np.linspace(-9.92, 10.43, 12):
            block(x, 11.89, a, 0.055, 0.59, 0.12, ink)
        for x, y in [(-10, 0), (1.02, 5.71)]:
            line((x, y + 0.98, a), (x + 9.57, y + 6.69, a), 0.052, steel)
            for k in range(6):
                block(x + 0.12 + k * 1.82, y + k * 1.086, a, 0.075, 1.08, 0.075, ink)
    block(-10.04, 11.42, z, 0.1, 1.1, 3.6, steel)
    block(0.3, -0.08, z, 24, 0.08, 5, cement)


def platform(z, w, active):
    if active:
        for a, b in [(-146, -10), (10.59, 156)]:
            walk((a + b) / 2, z, b - a + 0.002, w, 11.42)
        for side in (-1, 1):
            walk(0.295, z + side * (w / 4 + 0.9), 20.59, w / 2 - 1.8, 11.42)
        for a, b in [(-146, -10), (10.59, 156)]:
            block((a + b) / 2, 10.24, z, b - a, 1.18, w, (188, 178, 155))
        for side in (-1, 1):
            block(0.295, 10.24, z + side * (w / 4 + 0.9), 20.59, 1.18, w / 2 - 1.8, (188, 178, 155))
        stairs(z)
    else:
        walk(5, z, 302, w, 11.42)
        block(5, 10.24, z, 302, 1.18, w, (165, 157, 143))
    for sg in (-1, 1):
        block(5, 11.32, z + sg * w * 0.5, 302, 0.12, 0.17, edge)
        block(5, 11.426, z + sg * (w / 2 - 0.45), 302, 0.023, 0.16, gold if active else edge)
    furniture(z)
    if active:
        for x in (-122, -77, -35, 27, 73, 118):
            post(x, z + 1, 0.1, 11.42, 17.82)
            block(x, 11.42, z + 1, 0.17, 6.4, 0.17, steel)
            block(x, 17.78, z + 1, 0.16, 0.12, 12.2, steel)
            for sg in (-1, 1):
                line((x, 16.7, z + 1), (x, 17.78, z + 1 + sg * 4.85), 0.054, steel)


def shell():
    # Six separate barrel roofs. The west one turns down around the hall.
    seams = [-49.4, -37.4, -31.6, -19, -12.9, 0.8, 6.8]
    a, b = -28.3, 21.6
    for j, (z1, z2) in enumerate(zip(seams, seams[1:])):
        center = (z1 + z2) / 2
        wide = j % 2 == 0
        start = -0.66 if j == 0 else 0.19
        end = math.pi - 0.19
        r = (z2 - z1) / 2 / math.cos(0.19)
        ry = 6.7 if wide else 3.64
        base = 14.85 - ry * math.sin(0.19)

        def arc(u, t, k=0):
            return (u, base + (ry + k) * math.sin(t), center - (r + k) * math.cos(t))

        angles = np.linspace(start, end, 21 if wide else 13)
        for k, (t, h) in enumerate(zip(angles, angles[1:])):
            for p in range(16):
                u = a + (b - a) * p / 16
                v = u + (b - a) / 16
                col = tone((203, 199, 184), rng.randrange(-21, 9))
                if rng.random() < 0.19:
                    col = tone((173, 145, 124), rng.randint(-8, 8))
                if t < 0.19:
                    col = (162, 165, 161)
                if abs(t - 1.57) < 0.18 and p % 4 in (1, 2):
                    col = (118, 131, 129)
                face(arc(u, t), arc(v, t), arc(v, h), arc(u, h), col)
            for x in np.linspace(a, b, 13):
                face(arc(x, t, -0.2), arc(x, h, -0.2), arc(x, h, 0.06), arc(x, t, 0.06), blue)
                face(
                    arc(x - 0.065, t, -0.2),
                    arc(x + 0.065, t, -0.2),
                    arc(x + 0.065, h, -0.2),
                    arc(x - 0.065, h, -0.2),
                    blue,
                )
        for t in angles[::3]:
            line(arc(a, t, -0.105), arc(b, t, -0.105), 0.07, blue, 5)
        for x in [a, b]:
            for t, h in zip(angles, angles[1:]):
                face(arc(x, t, -0.24), arc(x, h, -0.24), arc(x, h, 0.14), arc(x, t, 0.14), (63, 105, 143))
        # Narrow raised skylights along the crown.
        for u in [-21.8, -9.6, 2.65, 14.95]:
            block(u, base + ry + 0.017, center, 8.32, 0.08, 1.56, shade)
            for k in range(13):
                block(u + (k - 6) * 0.626, base + ry + 0.097, center, 0.58, 0.055, 1.41, (136, 147, 141))
        for x in np.linspace(a + 0.2, b - 0.2, 24):
            for t, h in zip(angles, angles[1:]):
                face(arc(x, t, 0.024), arc(x + 0.052, t, 0.024), arc(x + 0.052, h, 0.024), arc(x, h, 0.024), shade)
        if j == 0:
            # Glazed racetrack shapes wrap around the outer skin.
            for x in np.linspace(a + 6.3, b - 6.3, 4):
                for h in range(22):
                    t = -0.135 + 0.173 * math.sin((h / 22 - 0.5) * math.pi)
                    u = -0.135 + 0.173 * math.sin(((h + 1) / 22 - 0.5) * math.pi)

                    def ends(tt):
                        return 3.18 + 1.12 * math.sqrt(max(0, 1 - ((tt + 0.135) / 0.173) ** 2))

                    face(
                        arc(x - ends(t), t, 0.085),
                        arc(x + ends(t), t, 0.085),
                        arc(x + ends(u), u, 0.085),
                        arc(x - ends(u), u, 0.085),
                        (69, 82, 85),
                    )
                for f in range(-3, 4):
                    line(arc(x + f, -0.308, 0.115), arc(x + f, 0.038, 0.115), 0.04, ink, 5)
    for z in seams[1:]:
        block((a + b) / 2, 14.24, z, b - a, 0.66, 0.54, blue)
        block((a + b) / 2, 14.17, z, b - a - 0.2, 0.075, 0.29, (179, 231, 247), 1)
        for x in np.linspace(a + 0.31, b - 0.31, 6):
            post(x, z, 0.18, 11.42, 14.4)
            block(x, 11.42, z, 0.31, 2.85, 0.32, blue)
            for sg in (-1, 1):
                line((x, 13.3, z), (x + sg * 0.88, 14.28, z), 0.082, blue)
    for k, z in enumerate([-34.5, -16, 3.8]):
        for x in (-24, 18):
            for dx in (-1.1, 1.1):
                block(x + dx, 14.24, z, 0.046, 2.9, 0.05, steel)
            block(x, 14.05, z, 2.36, 0.65, 0.16, blue)
            for side in (-1, 1):
                wall = Wall(m, (x - 1.15, z), (x + 1.15, z), (x, z + side))
                wall.text(str(k + 1), 1.15, 14.14, 0.42, 0.085, 0.12, cream)


def busbays():
    # Sawtooth apron, passenger benches and numbered stand posts.
    for k in range(16):
        z = -41.25 + k * 5.5
        a, b, d = (-63, 0.16, z - 2.75), (-63, 0.16, z + 2.75), (-65.75, 0.16, z)
        m.tri(a, d, b, (177, 169, 152))
        # The inner half of this diamond overlaps the apron. The outer half matches the triangle exactly.
        walk(
            -63, z, 2.75 * math.sqrt(2), 2.75 * math.sqrt(2), 0.16, angle=math.atan2(rot[1, 0], rot[0, 0]) + math.pi / 4
        )
        for l, r in [(a, d), (d, b)]:
            face(l, r, (r[0], -4.0, r[2]), (l[0], -4.0, l[2]), edge)
        post(-61.7, z, 0.08, 0.16, 3.7)
        barrier(-55, z, 0.57, 2.22, 0.16, 1.2)
        block(-61.7, 0.16, z, 0.11, 3.54, 0.11, steel)
        block(-61.7, 3.58, z, 0.1, 0.1, 1.86, steel)
        block(-61.7, 2.82, z + 0.77, 0.17, 0.75, 0.93, (224, 228, 225))
        wall = Wall(m, (-61.8, z + 0.29), (-61.8, z + 1.25), (-63, z))
        wall.text(str(k + 1), 0.48, 2.94, 0.48, 0.01, 0.052, blue)
        block(-61.7, 2.14, z + 0.77, 0.17, 0.56, 1.38, ink)
        for j in range(4):
            block(-55, 0.58, z + j * 0.56 - 1, 0.57, 0.11, 0.52, blue)
            block(-54.76, 0.65, z + j * 0.56 - 1, 0.1, 0.52, 0.52, blue)
        for t in (-1, 0.68):
            block(-55, 0.16, z + t, 0.4, 0.43, 0.09, steel)
    walk(-53, 0, 20.04, 88, 0.16)
    block(-53, -4.0, 0, 20.04, 4.16, 88, (176, 169, 151))


def upper():
    begin()
    structure()
    interiors()
    for a, b in [(-146, -10), (10.59, 156)]:
        walk((a + b) / 2, 3.475, b - a, 105.5, 10.44)
    for l, r in [(-49.275, -36.3), (-32.7, -17.8), (-14.2, 3.1), (6.7, 56.225)]:
        walk(0.295, (l + r) / 2, 20.59, r - l, 10.44)
    for z in [-49.275, 56.225]:
        barrier(5, z, 302, 0.13, 10.24, 11.55)
    for i, z in enumerate([-41.7, -27.6, -23.45, -8.7, -3.2, 13, 16.7, 32.1, 37.7, 53.3]):
        track(z, i < 5)
    for i, (z, w) in enumerate([(-34.5, 9.46), (-16, 10.14), (4.9, 11.1), (24.4, 10.83), (45.5, 11.14)]):
        platform(z, w, i < 3)
    shell()
    busbays()
    # Service volume on the east platform.
    for x in (-4, 38):
        barrier(x, 45.65, 6, 7.2, 11.42, 18.12)
        block(x, 11.42, 45.65, 6, 6.7, 7.2, cement)
        block(x, 17.85, 45.65, 6.41, 0.4, 7.54, shade)
        if x == 38:
            block(x, 18.25, 45.65, 7, 2.1, 8.5, glass)
            block(x, 20.35, 45.65, 8.2, 0.41, 9.33, cement)
            for u in range(-3, 4):
                block(x + u, 18.25, 49.94, 0.12, 2.1, 0.12, steel)
        block(x, 11.42, 49.28, 1.58, 2.56, 0.12, ink)
    q = project([(-146, -50), (156, -50), (156, 57), (-146, 57)]).tolist()
    finish("osm_square_istok_station_deck", "Транспортен центар", q, True, station_data(-20, -12.5, 11.42))


def entrance(x, z, dx, dz):
    for i in range(12):
        h = -0.16 * i
        u, v = x + dx * (0.15 + 0.3 * i), z + dz * (0.15 + 0.3 * i)
        w, d = (0.302, 6) if dx else (6, 0.302)
        block(u, h - 0.22, v, w, 0.22, d, edge)
        walk(u, v, w, d, h)


def ticket(x, z, count, y=0):
    barrier(x, z, 2 * count, 1.4, y, y + 3.1)
    block(x, y, z, 2 * count, 3.2, 1.2, cream)
    for k in range(count):
        u = x - count + 1 + 2 * k
        block(u, y + 0.87, z, 1.91, 1.55, 1.24, glass)
        block(u, y + 0.86, z, 1.98, 0.11, 1.56, edge)
        block(u, y + 1, z - 0.65, 0.58, 0.36, 0.15, ink)
        block(u, y + 2.35, z, 1.93, 0.08, 1.32, light, 1)
        sign(u, y + 2.57, z - 0.61, "БИЛЕТИ", 0.22, -1, 1.94)


def benches(x, z, y):
    barrier(x, z, 3.6, 0.6, y, y + 0.94)
    for i in range(6):
        u = x - 1.5 + i * 0.6
        block(u, y + 0.43, z, 0.56, 0.11, 0.54, blue)
        block(u, y + 0.47, z + 0.24, 0.56, 0.47, 0.09, blue)
        block(u, y + 0.48, z + 0.18, 0.48, 0.38, 0.04, (66, 103, 127))
    for u in (-1.3, 1.3):
        block(x + u, y, z, 0.11, 0.43, 0.5, steel)


def interiors():
    for x, z, w, d, bus in [(-0.9, -0.27, 35.6, 91.46, False), (-30.81, -0.15, 24.22, 63.9, True)]:
        walk(x, z, w, d, 0)
        block(x, -0.34, z, w, 0.34, d, (190, 161, 134) if bus else (208, 202, 183))
        for a in np.arange(-w / 2 + 1, w / 2, 1.2):
            block(x + a, 0, z, 0.018, 0.006, d, shade)
        for a in np.arange(-d / 2 + 1, d / 2, 1.2):
            block(x, 0, z + a, w, 0.006, 0.018, shade)
        for u in (x - w / 2 + 2, x + w / 2 - 2):
            block(u, 0.006, z, 0.32, 0.01, d - 4, (129, 91, 70))
        for u in np.arange(x - w / 2 + 4, x + w / 2, 7):
            for v in np.arange(z - d / 2 + 4, z + d / 2, 8):
                if not bus and -11 < u < 11 and min(abs(v - k) for k in (-34.5, -16, 4.9)) < 3:
                    continue
                lamp(u, 6.1, v)
                block(u, 6.26, v, 0.09, 1.8, 0.09, steel)
    for a, b in [(-32.1, -3), (3, 31.8)]:
        barrier(-18.7, (a + b) / 2, 0.18, b - a, 0, 8)
        block(-18.7, 0, (a + b) / 2, 0.19, 8, b - a, edge)
        for y in range(1, 8):
            block(-18.7, y, (a + b) / 2, 0.21, 0.03, b - a, shade)
    block(-18.7, 3, 0, 0.2, 5, 6, edge)
    for side in (-1, 1):
        for z in range(-28, 29, 5):
            x = -30.81 + side * 11.78
            for y in (4.1, 5.6):
                line((x, y, z), (x - side * 2, y + 1.6, z), 0.075, blue)
                line((x, y, z), (x, y + 1.6, z + 1.6), 0.055, blue)
    for j in range(24):
        a, b = j * math.pi / 24, (j + 1) * math.pi / 24

        def arch(t, z):
            return (-30.81 + 12 * math.cos(t), 5.24 + 2.58 * math.sin(t), z)

        face(arch(a, -32), arch(a, 31.8), arch(b, 31.8), arch(b, -32), tone(edge, 8 * (j % 2)))
        for v in range(-30, 32, 5):
            line(arch(a, v), arch(b, v), 0.036, steel)
    for x, z in [(-31, 22), (0, 34)]:
        block(x, 3.7, z, 23.8, 0.25, 3, steel)
        for k in range(14):
            u = x - 11.05 + 1.7 * k
            block(u, 3.95, z, 1.68, 1.73, 2.7, glass)
            block(u - 0.8, 3.94, z, 0.1, 1.8, 2.81, al)
        block(x, 5.68, z, 23.8, 0.17, 3, edge)
        for side in (-1, 1):
            ticket(x + side * 6.4, z + 3, 4)
        block(x, 3.26, z - 1.68, 6.6, 1.85, 0.22, ink)
        for k, msg in enumerate(["08 15   ВЕЛЕС", "09 30   КУМАНОВО", "11 00   БИТОЛА"]):
            w = Wall(m, (x - 3.3, z - 1.81), (x + 3.3, z - 1.81), (x, z - 2))
            w.text(msg, 3.3, 4.56 - k * 0.52, 0.31, 0.01, 0.03, gold)
        for v in (z - 7, z - 10, z - 13):
            for u in (-5, 5):
                benches(x + u, v, 0)
    for i, z in enumerate((-34.5, -16, 4.9)):
        wall = Wall(m, (-10, z - 2), (-10, z + 2), (-11, z))
        wall.bar(0, 4, 3.21, 3.96, 0, 0.11, blue)
        wall.text("ПЕРОН " + str(i + 1), 2, 3.39, 0.38, 0.12, 0.16, cream)
        for side in (-1, 1):
            for k in range(66):
                x = -9.855 + k * 0.29 + (1.45 if k >= 33 else 0)
                h = (k + 1) * 11.42 / 66
                block(x, 0, z + side * 1.76, 0.29, h + 0.78, 0.11, edge)
            block(0.295, 0, z + side * 1.76, 1.45, 6.49, 0.11, edge)
        for x, y in [(-8, 3.6), (-3, 6.6), (3, 10.2), (8, 13.1)]:
            lamp(x, y, z)
    for x in (-97, -68, -37, 33, 65, 99, 130):
        for z in (-36, -17, 2, 21, 40):
            lamp(x, 7.77, z)


def station_data(x, z, h):
    return dict(walks=walks, solids=solids, lamps=lamps, alight=[*project((x, z)), h], dropPosts=drop)


def clear():
    walks.clear()
    solids.clear()
    lamps.clear()
    drop.clear()


def stop(name, station):
    global origin, rot
    clear()
    begin()
    label, x, z, a = station
    origin = np.array([x, z])
    rot = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
    for u in (-7, 0, 7):
        drop.append([*project((u, 12.5)), 0.025])
    lis = label == "Лисиче"
    # Low island between running lines. A pedestrian crossing connects the waiting room.
    y, slope, side, mid = (-14.87, 0.022, 1, 1.0) if lis else (-15.17, -0.009, -1, -0.8)
    base = y + 0.13
    # Madžari has a second line at -13.8 m. Keep the waiting room between it and the mapped rear building.
    z = 13.1 if lis else -18.85
    for v in [4.8] if lis else [-5.2, -13.8]:
        # A flush foot crossing. Preserve both running rails and clear the flangeways.
        for offset, width in ((-1.09, 0.53), (0, 1.14), (1.09, 0.53)):
            block(0, y - 0.16, v + offset, 2.7, 0.15, width, shade)
            walk(0, v + offset, 2.7, width, y - 0.01)
            for u in (-1.27, 1.27):
                block(u, y - 0.009, v + offset, 0.07, 0.009, width, gold)
    w = 15 if lis else 21
    wall = (214, 180, 83) if lis else (212, 196, 166)
    block(0, base - 1, z, w, 1, 6, edge)
    walk(0, z, w, 6, base)
    for k in (-1, 1):
        barrier(k * w / 2, z, 0.17, 6, base, base + 3.3)
        block(k * w / 2, base, z, 0.17, 3.35, 6, wall)
        for sg in (-1, 1):
            depth = w / 2 - 1.4
            u = k * (1.4 + depth / 2)
            v = z + sg * 3
            barrier(u, v, depth, 0.16, base, base + 3.25)
            block(u, base, v, depth, 3.3, 0.16, wall)
            block(u, base + 0.9, v, depth - 0.5, 1.83, 0.21, glass)
            for dx in np.arange(0.3, depth, 0.82):
                block(k * (1.4 + dx), base + 0.85, v, 0.06, 1.94, 0.26, al)
            block(u, base + 0.84, v, depth - 0.35, 0.08, 0.28, cream)
        block(0, base + 2.55, z + k * 3, 2.82, 0.75, 0.19, wall)
        sign(0, base + 2.78, z + k * 3.13, label.upper(), 0.36, k, 3.45)
        for i in range(6):
            v = z + k * (3.16 + 0.32 * i)
            block(0, base - 0.22 - i * 0.15, v, 2.8, 0.22, 0.32, edge)
            walk(0, v, 2.8, 0.321, base - i * 0.15)
    for i in range(2):
        section(
            -w / 2 - 0.8, w / 2 + 0.8, [(base + 3.26, z - 4 + 4 * i), (base + 3.26, z + 4 * i), (base + 4.1, z)], shade
        )
    for u in np.arange(-w / 2, w / 2 + 0.8, 0.55):
        for s in (-1, 1):
            line((u, base + 4.11, z), (u, base + 3.28, z + s * 4), 0.045, ink)
    ticket(-w / 2 + 2.5, z + 1.7, 2, base)
    benches(w / 2 - 2.6, z, base)
    for u in (-4, 0, 4):
        lamp(u, base + 3.08, z)
    for j in range(-20, 20):
        u = j * 2 + 1
        h = y + slope * u + 0.58
        gap = abs(u) < 2
        for sign_ in () if gap else (-1, 1):
            v = mid + sign_ * 1.23
            block(u, h - 0.83, v, 2, 0.83, 0.5, cement)
            block(u, h, v, 2, 0.015, 0.11, gold)
        if not gap:
            block(u, h - 0.85, mid, 2, 0.85, 2.02, (161, 130, 103))
            walk(u, mid, 2.002, 2.96, h)
        else:
            block(u, h - 0.85, mid - side * 0.995, 2, 0.85, 0.97, cement)
            walk(u, mid - side * 0.995, 2.002, 0.97, h)
            for i in range(6):
                t = h - 0.1 * i
                v = mid + side * (-0.38 + 0.34 * i)
                block(u, t - 0.32, v, 2, 0.32, 0.341, edge)
                walk(u, v, 2, 0.342, t)
    for u in (-30, -12, 12, 30):
        h = y + slope * u + 0.58
        block(u, h, mid, 0.13, 5.4, 0.13, steel)
        post(u, mid, 0.1, h, h + 5.4)
        lamp(u, h + 5.35, mid)
    for u in (-24, 24):
        benches(u, mid, y + slope * u + 0.58)
    q = project([(-40, -24), (40, -24), (40, 20), (-40, 20)]).tolist()
    finish(name, label, q, True, station_data(5, mid, y + slope * 5 + 0.58))


def build():
    global drop
    props = pickle.load(open("data/cache/world/props.pkl", "rb"))
    drop = []
    for p in props["posts"]:
        if p[2] not in (0.7, 4.2):
            continue
        x, z = (np.array(p[:2]) - origin) @ rot
        if (p[2] == 0.7 and abs(x) < 460 and abs(z) < 60) or (p[2] == 4.2 and abs(x) < 24 and abs(z) < 26):
            drop.append([*p[:2], 0.01])
    halls()
    upper()
    network(props)
    for name, label in istrail.STOPS.items():
        stop(name, next(st for st in props["stations"] if st[0] == label))


def girder(a, b, w, lo, hi, col, offset=0):
    x, z, y = a
    dx, dz, dy = b - a
    l = math.hypot(dx, dz)
    if l < 0.001:
        return
    nx, nz = -dz / l, dx / l
    pts = [
        (x + dx * t + nx * (offset + k * w / 2), y + dy * t + h, z + dz * t + nz * (offset + k * w / 2))
        for h in (lo, hi)
        for t, k in ((0, -1), (0, 1), (1, 1), (1, -1))
    ]
    for i, j, k, r in [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]:
        face(pts[i], pts[j], pts[k], pts[r], col)


def approach(paths, roads, side):
    clear()
    begin()
    for i, p, _ in paths:
        for j, (a, b) in enumerate(zip(p, p[1:])):
            x, z, y = (a + b) * 0.5
            if x < 156 if side > 0 else x > -146:
                continue
            if math.dist(a[:2], b[:2]) < 0.001:
                continue
            girder(a, b, 4.24, -1.62, -0.54, cement)
            girder(a, b, 3.55, -0.54, -0.27, (114, 100, 86))
            for k in (-1, 1):
                girder(a, b, 0.12, -0.16, 0, steel, 0.72 * k)
                girder(a, b, 0.21, -0.54, -0.29, edge, 2.01 * k)
            n = math.ceil(math.dist(a[:2], b[:2]) / 0.8)
            for t in (np.arange(n) + 0.5) / n:
                v = a + (b - a) * t
                girder(v - 0.1 * (b - a) / n, v + 0.1 * (b - a) / n, 2.61, -0.27, -0.16, (98, 83, 70))
            if j % 3 == 1 and not len(roads.query(sh.Point(project((x, z))), predicate="intersects")):
                block(x, -18, z, 1.3, 16.4 + y, 1.3, shade)
                block(x, y - 2.2, z, 1.64, 0.62, 3.8, cement)
                post(x, z, 0.76, -18, y - 1.6)
            if i in (0, 1, 34, 47, 48):
                girder(a, b, 0.046, 5.25, 5.3, ink)
                if i in (0, 34) and j % 5 == 1:
                    sg = 1 if i == 0 else -1
                    block(x, y - 0.5, z + sg * 2, 0.13, 6.6, 0.13, steel)
                    block(x, y + 5.88, z + sg * 0.92, 0.12, 0.1, 2.29, steel)
                    line((x, y + 5.91, z), (x, y + 5.28, z), 0.034, steel)
            ang = math.atan2(b[1] - a[1], b[0] - a[0]) + math.atan2(rot[1, 0], rot[0, 0])
            walk(x, z, math.dist(a[:2], b[:2]) + 0.05, 4.24, a[2] - 0.16, b[2] - 0.16, ang)
    q = project([(side * x, z) for x, z in [(146, -55), (460, -55), (460, 55), (146, 55)]]).tolist()
    finish(
        "osm_square_istok_approach_" + ("ne" if side > 0 else "sw"),
        "Железнички вијадукт",
        q,
        True,
        dict(solids=solids, walks=walks),
    )


def network(props):
    global origin, rot
    import geo
    from collections import defaultdict

    edges = pickle.load(open("data/cache/world/edges.pkl", "rb"))["edges"]
    roads = sh.STRtree(
        [
            sh.LineString(e["pts"]).buffer(e["w"] / 2 + 1.1)
            for e in edges
            if e.get("drive") and any(900 < x < 6100 and -400 < z < 3600 for x, z, *_ in e["pts"])
        ]
    )
    track = props["track"]
    paths = list(istrail.approaches(track["lines"]))
    for side in (-1, 1):
        approach(paths, roads, side)
    cx, cz = geo.project(41.9863639, 21.4647421)
    # User's red boundary, plus the two station corridors.
    zone = sh.Polygon(
        [
            (cx + (u - 985.5) * 4.265, cz + (v - 640) * 4.24)
            for u, v in [
                (540, 679),
                (540, 636),
                (597, 548),
                (613, 485),
                (660, 458),
                (741, 375),
                (801, 355),
                (1149, 325),
                (1355, 323),
                (1467, 348),
                (1649, 446),
                (1800, 508),
                (1837, 565),
                (1864, 709),
                (1863, 805),
                (1848, 849),
                (1806, 924),
                (1693, 1024),
                (1629, 1062),
                (1376, 1126),
                (1266, 1127),
                (1176, 1092),
                (1032, 987),
                (750, 840),
                (558, 700),
            ]
        ]
    )
    zone = zone.union(sh.LineString([(1570, 600), (2120, 0), (3500, -180), (5380, 120), (5869, 339)]).buffer(265))
    zone = zone.union(
        sh.LineString([(1380, 810), (1000, 1640), (1300, 2540), (2200, 3150), (3200, 3100), (4205, 3316)]).buffer(250)
    )
    sh.prepare(zone)
    lines = track["lines"]
    rail = sh.STRtree([sh.LineString(l) for l in lines])
    bridges = sh.STRtree(
        [
            sh.LineString(q[4])
            for q in json.load(open("data/osm/rail.json", encoding="utf8"))
            if q[0] == "way" and q[2] and not q[3]
        ]
    )
    tiles = defaultdict(list)
    for i, l in enumerate(lines):
        for j, (a, b) in enumerate(zip(l, l[1:])):
            a, b = np.array(a), np.array(b)
            x, z, y = (a + b) / 2
            if max(a[0], b[0]) > 5996 or not sh.contains_xy(zone, x, z):
                continue
            u, v = (np.array([x, z]) - istrail.CENTRE) @ istrail.ROT
            if abs(u) < 460 and abs(v) < 60:
                continue
            tiles[int(x // 300), int(z // 300)].append((i, j, a, b))
    for x, z, ei, es, yaw in track["crossings"]:
        if sh.contains_xy(zone, x, z):
            tiles[int(x // 300), int(z // 300)].append((None, ei, np.array([x, z, 0]), yaw))
    rot = np.eye(2)
    counts = [0, 0, 0]
    for (cx, cz), items in sorted(tiles.items()):
        clear()
        begin()
        origin = np.array([cx * 300 + 150.0, cz * 300 + 150.0])
        for i, j, a, b in items:
            x, z = a[:2]
            if i is None:
                counts[2] += 1
                t = rail.nearest(sh.Point(x, z))
                y = min(lines[t], key=lambda p: math.dist(p[:2], (x, z)))[2]
                for sg in (-1, 1):
                    for k in range(5, 16):
                        pt = np.array([x, z]) + sg * (
                            np.array([math.cos(b), math.sin(b)]) * k
                            + np.array([-math.sin(b), math.cos(b)]) * (edges[j]["w"] / 2 + 1.4)
                        )
                        if not len(roads.query(sh.Point(pt), predicate="intersects")) and not len(
                            rail.query(sh.Point(pt), predicate="dwithin", distance=2.2)
                        ):
                            break
                    else:
                        continue
                    u, v = pt - origin
                    post(u, v, 0.1, y - 1, y + 3)
                    for n in range(6):
                        block(u, y - 0.8 + n * 0.56, v, 0.15, 0.56, 0.15, red if n % 2 else cream)
                    block(u, y + 1.84, v, 0.97, 0.51, 0.45, ink)
                    for dx in (-0.26, 0.26):
                        block(u + dx, y + 1.96, v, 0.22, 0.24, 0.48, (255, 59, 32), 1)
                continue
            counts[0] += 1
            br = len(bridges.query(sh.Point(x, z), predicate="dwithin", distance=0.35)) > 0
            d = b - a
            length = math.hypot(*d[:2])
            if length < 0.01:
                continue
            n = np.array([-d[1], d[0]]) / length
            a = a.copy()
            b = b.copy()
            a[:2] -= origin
            b[:2] -= origin
            girder(a, b, 0.035, 5.29, 5.33, ink)
            girder(a, b, 0.032, 5.98, 6.02, steel)
            if br:
                counts[1] += 1
                for sg in (-1, 1):
                    if len(rail.query(sh.Point([x, z] + n * sg * 3), predicate="dwithin", distance=2.1)):
                        continue
                    girder(a, b, 0.79, -0.56, -0.39, edge, sg * 3.35)
                    girder(a, b, 0.08, 0.51, 0.6, steel, sg * 3.66)
                    for t in (0, 0.5):
                        u, v, h = a + d * t
                        block(u + n[0] * sg * 3.66, h - 0.42, v + n[1] * sg * 3.66, 0.08, 1.01, 0.08, steel)
            if j % 5:
                continue
            for sg in (-1, 1):
                pt = np.array([x, z]) + n * sg * 3.15
                if len(roads.query(sh.Point(pt), predicate="intersects")) or len(
                    rail.query(sh.Point(pt), predicate="dwithin", distance=2.15)
                ):
                    continue
                u, v = pt - origin
                h = a[2]
                block(u, h - 0.8, v, 0.17, 7.36, 0.17, steel)
                block(u, h - 0.85, v, 0.43, 0.74, 0.43, cement)
                post(u, v, 0.16, h - 0.85, h + 6.56)
                line((u, h + 6.22, v), (a[0], h + 6, a[1]), 0.072, steel)
                line((u, h + 4.42, v), (a[0], h + 6, a[1]), 0.051, steel)
                line((a[0], h + 6, a[1]), (a[0], h + 5.29, a[1]), 0.033, ink)
                break
        q = project([(-150, -150), (150, -150), (150, 150), (-150, 150)]).tolist()
        finish(f"osm_square_istok_rails_{cx}_{cz}", "Железничка мрежа", q, True, dict(solids=solids))
    print("Rail spans, bridge spans, crossing records", counts)


if __name__ == "__main__":
    build()
