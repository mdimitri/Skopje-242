"""Municipal service hall and Institute of Occupational Health, Čair.
Dron2026, Commons 'Komuna e Çairit' 01/02 (2024), Portalb 16 June 2025,
IMT historical gallery. Reconstructed interiors and secondary elevations.
"""

from pathlib import Path
import math
import numpy as np
import shapely as sh
from cair_public import (
    city,
    Frame,
    Model,
    Wall,
    Front,
    steps,
    flat_room,
    railing,
    rect,
    paving_asset,
    clear_paving,
    write_ultra_asset,
    ultrabld,
    source_rings,
    IVORY,
    WHITE,
    IRON,
    STEEL,
    BLUE,
    STONE,
    GLASS,
    GLOW,
    OAK,
    TEAL,
)

SITES = {175912104: ("Municipality", "Општина Чаир"), 175912098: ("Institute", "Институт за медицина на трудот")}
HONEY = (218, 183, 119)
SKY = (53, 106, 143)
CORN = (229, 205, 158)
TURQUOISE = (41, 99, 108)


def front(m, r, a, b, outside, town, door=None):
    f = m.f
    face = Wall(m, f(*a), f(*b), f(*outside))
    L = face.L
    h = m.front.y
    stories = 3 if town else 2
    divisions = max(1, round(L / (4.86 if town else 3.92)))
    color = HONEY if town else IVORY
    openings = []
    if door is not None:
        openings.append((door, h, 3.68, 3.11, False))
    for k in range(divisions):
        u = (k + 0.5) * L / divisions
        w = L / divisions - (0.54 if town else 1.15)
        for j in range(stories):
            if j == 0 and door is not None and abs(door - u) < 2.06 + w / 2:
                continue
            base = h + 3.68 * j
            openings.append((u, base + (0.45 if town else 0.89), w, 2.77 if town else 2.26, False))
    face.wall(h - 2.7, h + stories * 3.68, openings, color, depth=0.24)
    for o in openings:
        u, y, w, t, _ = o
        if y == h:
            continue
        face.window(o, 0.24, cols=3, rows=(0.72,), frame=IRON if town else WHITE, glass=SKY if town else GLASS)
        face.bar(u - w / 2 - 0.06, u + w / 2 + 0.06, y - 0.08, y, -0.235, 0.09, STEEL)
    face.bar(0, L, h - 0.64, h - 0.015, 0, 0.065, STONE)
    for j in range(stories):
        y = h + 3.68 * (j + 1)
        face.bar(-0.09, L + 0.09, y - 0.16, y, 0, 0.17, STEEL if town else TURQUOISE)
    if town:
        for i in np.arange(0.13, L, 0.153):
            if door is None or abs(i - door) > 1.65:
                face.quad(i, i + 0.032, h + 0.02, h + 0.36, 0.017, OAK)
            for y in (h + 3.25, h + 6.93, h + 10.61):
                face.quad(i, i + 0.035, y, y + 0.264, 0.017, OAK)
    for u in (0.19, L - 0.19):
        m.pipe(face.at(u, h - 1.6, 0.107), face.at(u, h + 3.68 * stories, 0.107), 0.075, 0.075, STEEL, n=7)
    if not town and door is None:
        return
    inner = Wall(r, face.at(0, 0, -0.39)[::2], face.at(L, 0, -0.39)[::2], face.at(L / 2, 0, -0.64)[::2])
    y = r.front.y
    holes = [(u, y + v - h, w, t, False) for u, v, w, t, _ in openings if v < h + 3.44]
    inner.wall(y - 0.04, y + 3.42, holes, IVORY, depth=0.15)
    for o in holes:
        if o[1] > y + 0.1:
            inner.window(o, 0.15, cols=3, rows=(0.72,), frame=STEEL, glass=SKY if town else GLASS, lit=False)
    if door is None:
        return
    for side, base in [(face, h), (inner, y)]:
        for sign in (-1, 1):
            c = door + sign * 1.82
            side.bar(c - 0.076, c + 0.076, base, base + 3.11, -0.16, 0.09, IRON)
            side.bar(c - 0.046, c + 0.046, base + 0.97, base + 1.47, 0.09, 0.19, STEEL)
            if town:
                for k in range(12):
                    t = c + sign * (0.09 + k * 0.123)
                    side.bar(t - 0.019, t + 0.019, base + 0.03, base + 3.18, 0, 0.056, CORN)
        side.bar(door - 1.91, door + 1.91, base + 2.99, base + 3.13, -0.13, 0.098, IRON)


def solar(m, rows, h):
    for x, z, n in rows:
        for k in range(n):
            t = x + 2.19 * k
            a = m.front.at
            m.face(
                [
                    a(t, h + 0.45, z),
                    a(t + 2.12, h + 0.45, z),
                    a(t + 2.12, h + 0.16, z + 1.24),
                    a(t, h + 0.16, z + 1.24),
                ],
                (54, 73, 93),
                (0, 1, 0),
                mat=2,
            )
            for u in (t, t + 1.06, t + 2.12):
                m.pipe(a(u, h + 0.45, z), a(u, h + 0.16, z + 1.24), 0.029, 0.029, STEEL, n=5)
                m.pipe(a(u, h, z), a(u, h + 0.45, z), 0.026, 0.026, STEEL, n=5)


def canopy(m):
    # Cantilevered steel box lattice beneath perforated bronze sheet.
    g = Front(m, *m.f(29, 17), -m.f.t, m.f.s, m.front.y)
    g.box(-5.38, 5.38, 5.66, 5.76, 0.05, 4.52, (171, 143, 98))
    for t in (1, 2.8):
        for x in (-3.22, 0, 3.22):
            g.box(x - 1.02, x + 1.02, 5.621, 5.65, t - 0.67, t + 0.67, (228, 216, 185))

    def tube(a, b):
        m.pipe(g.at(*a), g.at(*b), 0.043, 0.043, STEEL, n=6, mat=1)

    for i in range(-4, 5):
        x = i * 1.336
        for y in (4.11, 5.6):
            tube((x, y, 0.01), (x, y, 4.51))
        for t in (0.12, 2.28, 4.46):
            tube((x, 4.11, t), (x, 5.64, t))
            if i < 4:
                for y, v in ((4.11, 5.6), (5.6, 4.11)):
                    tube((x, y, t), (x + 1.336, v, t))
                    tube((x, y, t), (x + 1.336, y, t))
    for t in (0.12, 2.28):
        for x in (-5.34, -2.67, 0, 2.67, 5.34):
            tube((x, 4.11, t), (x, 5.6, t + 2.16))
            tube((x, 5.6, t), (x, 4.11, t + 2.16))
    for x in (-2.67, 0, 2.67):
        g.box(x - 0.31, x + 0.31, 4, 4.12, 1.98, 2.49, IRON)
        g.box(x - 0.24, x + 0.24, 3.97, 4, 2.01, 2.46, GLOW, light=m.pane())
    for y in (3.53, 4.47):
        g.box(3.43, 4.47, y, y + 0.62, 0.14, 0.67, WHITE)
        m.pipe(g.at(3.95, y + 0.31, 0.67), g.at(3.95, y + 0.31, 0.72), 0.246, 0.246, STEEL, n=10)
        for j in range(5):
            g.box(3.78, 4.12, y + 0.14 + j * 0.075, y + 0.17 + j * 0.075, 0.72, 0.74, IRON)
    plaque = Front(m, *m.f(29, 17), -m.f.t, -m.f.s, m.front.y)
    plaque.box(-3.29, -1.89, 1.26, 2.09, -0.124, -0.08, IRON)
    for j, word in enumerate(("ОПШТИНА ЧАИР", "KOMUNA E ÇAIRIT", "ÇAYIR BELEDİYESİ")):
        plaque.words(word, -2.59, 1.89 - 0.24 * j, 0.122, -0.138, CORN, 1.25)


def seating(r, x, z, sign, colour):
    b = r.cube
    for i in range(5):
        u = z + i * 0.666
        b(x - 0.31, x + 0.31, 0.4, 0.48, u, u + 0.6, colour)
        v = x + 0.27 * sign
        b(v - 0.04, v + 0.04, 0.48, 0.96, u, u + 0.6, colour)
    for t in (z + 0.32, z + 2.86):
        b(x - 0.08, x + 0.08, 0, 0.4, t, t + 0.081, STEEL)
        b(x - 0.28, x + 0.28, 0, 0.055, t, t + 0.087, IRON)
    b(x - 0.11, x + 0.11, 0.29, 0.4, z, z + 3.26, STEEL)
    r.bar((x, z + 0.21), (x, z + 3.06), 0, 0.99, 0.31)


def counter(r, x, z, n, town):
    b = r.cube
    length = n * 2.35
    b(x, x + length, 0, 0.98, z, z + 0.78, OAK if town else TEAL)
    b(x - 0.04, x + length + 0.04, 0.98, 1.08, z - 0.06, z + 0.84, IVORY)
    r.bar((x + 0.35, z + 0.38), (x + length - 0.35, z + 0.38), 0, 1.1, 0.42)
    for k in range(n):
        u = x + 2.35 * k
        b(u, u + 0.06, 1.08, 2.38, z + 0.68, z + 0.77, STEEL)
        b(u + 0.06, u + 2.35, 2.18, 2.38, z + 0.67, z + 0.78, BLUE)
        b(u + 0.37, u + 0.46, 1.08, 1.31, z + 0.19, z + 0.27, IRON)
        b(u + 0.11, u + 0.77, 1.27, 1.69, z + 0.19, z + 0.276, IRON)
        b(u + 0.14, u + 0.74, 1.31, 1.65, z + 0.278, z + 0.281, (77, 92, 104))
        for j in range(4):
            t = u + 1.12 + j * 0.026
            b(t, t + 0.32, 1.08, 1.09 + j * 0.012, z + 0.22, z + 0.63, WHITE if j % 2 else IVORY)


def lamp(W, r, x, z):
    a, b = r.f(x, z)
    y = W.th(a, b)
    r.pipe((a, y - 0.16, b), (a, y + 3.58, b), 0.082, 0.041, IRON, n=9)
    r.pipe((a, y + 3.58, b), (a, y + 3.88, b), 0.173, 0.254, GLOW, n=8, light=1)
    r.pipe((a, y + 3.88, b), (a, y + 3.97, b), 0.29, 0.041, STEEL, n=8)
    r.solid(a, b, 0.088, y, y + 3.7)
    r.shine(a, y + 3.72, b)


def municipal(m, r, W):
    f = r.f
    sides = [(0, 0), (29, 0), (29, 39.6), (0, 39.6)]
    for i, (a, b) in enumerate(zip(sides, sides[1:] + sides[:1])):
        front(m, r, a, b, [(15, -1), (30, 17), (15, 41), (-1, 20)][i], True, [None, 17, None, 21.7][i])
    m.cube(0, 29, 10.96, 11.06, 0, 39.6, STONE)
    for x in (0, 28.76):
        m.cube(x, x + 0.24, 11.06, 11.53, 0, 39.6, IVORY)
    for z in (0, 39.36):
        m.cube(0, 29, 11.06, 11.53, z, z + 0.24, IVORY)
    m.cube(8, 21, 11.06, 12.11, 14, 24, IVORY)
    for z in [1.73, 3.8, 11, 12.6, 22]:
        solar(m, [(x, z, 3) for x in (1, 9.12, 17.1) if z < 14 or x == 1], 11.06)
    solar(m, [(9, 18, 5), (9, 20, 5)], 12.11)
    canopy(m)
    y = r.front.y
    g = Front(r, *f(29, 17), f.t, f.s, y)
    g.box(-4.52, 4.52, -2.14, 0, 0, 3.22, STONE)
    for i in range(7):
        t = 3.22 + i * 0.64
        h = -(i + 1) * 0.164
        g.box(-4.43, 4.43, -2.02, h, t, t + 0.64, IVORY)
        g.box(-4.43, 4.43, h, h + 0.006, t + 0.567, t + 0.62, STEEL)
    for side in (-1, 1):
        a, b = sorted([side * 4.44, side * 4.78])
        for i in range(8):
            g.box(a, b, -2, 0.53 - i * 0.16, i * 0.96, (i + 1) * 0.96, STONE)
        r.bar((29, 17 + side * 4.61), (36.58, 17 + side * 4.61), -1.6, 0.6, 0.18)
    for x, z in [(38.4, 14.4), (38.4, 20.86)]:
        u, v = f(x, z)
        h = W.th(u, v)
        for low, high, a, b, col in [
            (0, 0.25, 0.23, 0.37, STONE),
            (0.25, 0.78, 0.37, 0.31, STONE),
            (0.78, 0.804, 0.25, 0.25, IRON),
        ]:
            r.pipe((u, h + low, v), (u, h + high, v), a, b, col, n=8)
        r.solid(u, v, 0.34, h, h + 0.82)
    steps(r, Front(r, *f(0, 17.9), f.t, -f.s, y), 2, 0.64)
    for x, z in [(40, 13), (40, 21), (-5, 22)]:
        lamp(W, r, x, z)
    area = sh.Polygon(rect(f, 29, 48, 10, 24)) | sh.Polygon(rect(f, -18, 0, 15, 22))
    area |= sh.Polygon(rect(f, -5.8, 0, -5.7, 18))
    b = r.cube
    hall = flat_room(r, (0, 29, 0, 39.6), 3.42, (185, 178, 162), [(5, 24, 13.4, 23.6)])
    for x in np.arange(1, 28, 1.52):
        b(x, x + 0.019, 0, 0.006, 0.42, 39.19, STONE)
    for z in np.arange(1, 39, 1.52):
        b(0.41, 28.59, 0, 0.006, z, z + 0.018, STONE)
    for x in [5, 14, 23]:
        for z in [4, 10, 16, 22, 28, 34]:
            r.downlight(x, z, 3.42)
    counter(r, 7, 9, 6, True)
    for x in (3, 10, 18, 26):
        for z in (25.5, 31.2):
            seating(r, x, z, 1 if x > 14 else -1, GLASS)
    for x in (4, 24):
        for z in (8, 29):
            b(x - 0.36, x + 0.36, 0, 3.41, z - 0.36, z + 0.36, IVORY)
            b(x - 0.39, x + 0.39, 0, 0.2, z - 0.39, z + 0.39, OAK)
            r.solid(*f(x, z), 0.43, y, y + 3.42)
    area &= sh.box(1500, -2606.20, 1800, -2500)
    return [f(*p) for p in sides], [rect(f, -1, 1, 16.53, 19.27), rect(f, 28, 30, 15.65, 18.35)], hall, area


def institute(m, r, W):
    f = r.f
    sides = [(0, 0), (43.4, 0), (43.4, 11.6), (20.9, 11.6), (20.9, 28.5), (0, 28.5)]
    for i, (a, b) in enumerate(zip(sides, sides[1:] + sides[:1])):
        front(
            m,
            r,
            a,
            b,
            [(10, -1), (45, 6), (30, 13), (22, 18), (10, 32), (-1, 15)][i],
            False,
            10.45 if i == 4 else None,
        )
    m.cube(0, 43.4, 7.27, 7.43, 0, 11.6, STEEL)
    m.cube(0, 20.9, 7.27, 7.43, 11.6, 28.5, STEEL)
    solar(m, [(x, z, n) for x, n in [(3, 6), (33, 4)] for z in (6, 8)], 7.43)
    m.cube(3, 14, 7.43, 8.36, 14, 19, IVORY)
    for k in range(6):
        m.cube(4, 9, 7.5 + k * 0.12, 7.56 + k * 0.12, 19, 19.08, IRON)
    g = Front(r, *f(10.45, 28.5), f.s, f.t, r.front.y)
    steps(r, g, 4, 0.63)
    panel = Front(m, *f(10.45, 28.5), f.s, -f.t, m.front.y)
    panel.box(-3.23, 3.23, 3.71, 4.39, -0.14, -0.02, TURQUOISE)
    panel.words("МЕДИЦИНА НА ТРУДОТ", 0, 3.91, 0.29, -0.178, WHITE, 6.11)
    hall = flat_room(r, (0, 20.9, 11.6, 28.5), 3.42, (189, 209, 196), [(5, 15, 18, 24.3)])
    b = r.cube
    for x in (0.33, 20.57):
        b(x - 0.11, x + 0.11, 0, 3.42, 11.6, 28.15, IVORY)
        for z in [13.3, 17.8, 22.3]:
            b(x - 0.18, x + 0.18, 0.04, 2.69, z, z + 1.39, TURQUOISE)
            b(x - 0.2, x + 0.2, 1.19, 2.47, z + 0.12, z + 1.27, GLASS)
            b(x - 0.24, x + 0.24, 0.89, 0.98, z + 0.77, z + 1.17, STEEL)
        r.bar((x, 11.61), (x, 28.15), 0, 3.42, 0.19)
    b(0.27, 20.64, 0, 3.42, 11.5, 11.8, IVORY)
    r.bar((0.27, 11.64), (20.64, 11.64), 0, 3.42, 0.16)
    counter(r, 6.8, 14.1, 3, False)
    for x in (3.31, 17.51):
        for z in (16.71, 21.77):
            seating(r, x, z, -1 if x < 5 else 1, TEAL)
    for x in (4, 10, 16):
        for z in (14, 19, 24):
            r.downlight(x, z, 3.42)
    for z in np.arange(13, 28, 1.2):
        b(0.45, 20.44, 0.001, 0.005, z, z + 0.015, STONE)
    lamp(W, r, 5, 30.55)
    lamp(W, r, 15.91, 30.55)
    area = sh.Polygon(rect(f, -18, 21, 28.51, 34.52)) | sh.Polygon(rect(f, -7, -0.02, 0, 30))
    area &= sh.box(1500, -2700, 1800, -2606.20)
    return [f(*p) for p in sides], [rect(f, 8.84, 12.06, 27.31, 29.52)], hall, area


def generate(out=Path("tmp/cair_civic/buildings")):
    W = city()
    raw = source_rings(SITES)
    for i, _, idx, dx, dz, _ in ultrabld._matches(W, [(i, dict(ring=q)) for i, q in raw.items()]):
        assert dx == dz == 0
        town = i == 175912104
        a = raw[i]
        f = Frame(a[0], a[-1], a[1])
        q = list(W.buildings[idx]["ring"])
        base = float(W.th_v(*np.array(q).T).mean())
        level = 27.99 if town else 27.64
        m = Model(q, f, level - base)
        r = Model(q, f, level)
        walls, gates, hall, area = (municipal if town else institute)(m, r, W)
        name, address = SITES[i]
        key = "osm_square_cair_" + name.lower()
        label = dict(address=address, district="Чаир", status="Cair")
        paving_asset(clear_paving(W, area), out, key + "_walk", (m.cx, m.cz), label, (174, 170, 165))
        for folder, obj, free, extra in [
            (
                f"osm_{i}_Cair{name}",
                m,
                False,
                dict(noStairs=True, noSkirt=True, solids=m.solids, walls=walls, gates=gates),
            ),
            (key + "_inside", r, True, dict(inside=True, solids=r.solids, hall=hall)),
        ]:
            write_ultra_asset(
                obj,
                folder,
                m.cx,
                m.cz,
                q,
                **label,
                out_root=out,
                freestanding=free,
                extra=extra,
                lamps=obj.lamps,
                elevation_mode="absolute" if free else "terrain_mean",
                night_attr="_FIXTURE_ID" if free else "_WINDOW_ID",
            )


if __name__ == "__main__":
    generate()
