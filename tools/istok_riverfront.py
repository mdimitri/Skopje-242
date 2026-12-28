"""Generate the eastern riverfront batch from the game root using the cached city."""

import sys
import pickle
from pathlib import Path
import numpy as np

sys.path[:0] = ["src", "tools"]
from centar_buildings import ring
from centar_facade import Building
from centar_ministries import walls
from square_kit import write_ultra_asset
import ultrabld

WHITE, STEEL, DARK = (225, 226, 217), (172, 183, 187), (60, 74, 83)
BLUE, GLASS, PV = (87, 157, 201), (49, 74, 91), (37, 52, 93)
SITES = {
    655894740: ("River_Hotel", "Хотел крај Вардар"),
    284468250: ("Football_House", "Куќа на фудбалот"),
    231952867: ("Blue_Halls", "Работилници"),
    880065529: ("River_Halls", "Крајречни хали"),
    231952864: ("Yard_Hall", "Помошна хала"),
    1456153953: ("Pitch_Pavilion", "Спортски павилјон"),
}


def slab(m, q, h, t, col):
    # Roof fixtures rest on a continuous deck. Leave the contact face open.
    for w in walls(m, q):
        w.quad(0, w.L, h, h + t, 0, col)
    m.face([(x, h + t, z) for x, z in q], col, (0, 1, 0))


def mix(a, b, t):
    return np.asarray(a) * (1 - t) + np.asarray(b) * t


def strip(q, a, b):
    return [mix(q[0], q[1], a), mix(q[0], q[1], b), mix(q[3], q[2], b), mix(q[3], q[2], a)]


def panel(w, x, y, width):
    w.bar(x, x + width, y, y + 1.54, -0.015, 0.29, (85, 95, 124))
    for k in range(6):
        a = x + 0.036 + k * (width - 0.072) / 6
        w.quad(a, a + (width - 0.072) / 6 - 0.004, y + 0.038, y + 1.502, 0.335, PV)
    for k in range(1, 9):
        v = y + 0.04 + k * 0.162
        w.quad(x + 0.03, x + width - 0.03, v, v + 0.028, 0.375, (60, 75, 110))
    for k in range(1, 6):
        u = x + 0.036 + k * (width - 0.072) / 6
        w.quad(u - 0.021, u + 0.019, y + 0.04, y + 1.5, 0.415, (76, 86, 122))


def headquarters(m, q):
    # Four bands of photovoltaic modules, with a recessed terrace above the first offices.
    q = q[:4]
    for j, w in enumerate(walls(m, q)):
        L = w.L
        front = j == 3
        for f in range(4):
            h = f * 3.55
            depth = 1.65 if f == 2 and front else 0.23
            count = round(L / (5 if front and f == 2 else 3.2))
            step = (L - 0.56) / count
            holes = [
                (
                    0.28 + (k + 0.5) * step,
                    h + (0.12 if f == 0 else 0.78),
                    step - (0.46 if f == 2 and front else 0.16),
                    2.95 if not f else 2.03,
                    False,
                )
                for k in range(count)
            ]
            w.wall(h, h + 3.55, holes, WHITE, depth=depth)
            for k, hole in enumerate(holes):
                w.window(
                    hole,
                    depth,
                    cols=2,
                    rows=(0.76,) if not f else (),
                    frame=STEEL,
                    glass=(43 + 6 * ((k + f) % 3), 68 + 4 * (k % 2), 85 + 4 * (k % 3)),
                )
                if front and f == 0 and k in (1, count - 2):
                    x = hole[0]
                    # The ground rises to the west. Only the east door
                    # needs the full flight down from the level office floor.
                    for k in range(4 if x < L / 2 else 1):
                        z = 0.87 + k * 0.4
                        y = 0.10 - 0.16 * k
                        w.bar(x - 2, x + 2, y - 0.49, y, z - (0.90 if k == 0 else 0.44), z, (153, 148, 141))
                        w.quad(x - 2, x + 2, y - 0.055, y, z + 0.035, WHITE)
                    for sign in (-1, 1):
                        u = x + 0.19 * sign
                        w.bar(u - 0.027, u + 0.027, 0.94, 1.66, -0.23, -0.065, STEEL)
                if not front:
                    x = hole[0]
                    for u in (x - 0.72, x + 0.72):
                        w.bar(u - 0.028, u + 0.028, hole[1], hole[1] + hole[3], -0.23, -0.13, STEEL)
            if front:
                for k in range(20):
                    panel(w, 0.1 + k * (L - 0.2) / 20, h + 3.02, (L - 0.2) / 20 - 0.03)
            else:
                for k in range(10):
                    v = h + 3.02 + k * 0.16
                    w.bar(0, L, v, v + 0.064, 0.11, 0.39, STEEL)
                for x in np.linspace(0.2, L - 0.2, count + 1):
                    w.bar(x - 0.035, x + 0.035, h + 3, h + 4.56, -0.01, 0.22, DARK)
        w.bar(0, L, 14.2, 15.07, -0.22, -0.035, WHITE)
        w.bar(-0.07, L + 0.07, 15.07, 15.16, -0.26, 0.1, STEEL)
    # The roof deck is a single upper face. Each wing hides its own underside.
    m.face([(x, 14.2, z) for x, z in q], (95, 103, 111), (0, 1, 0))
    for a, b, n in [(0, 0.42, 4), (0.58, 1, 10)]:
        wing = strip(strip([q[0], q[3], q[2], q[1]], max(0.015, a), min(0.985, b)), 0, 1)
        wing = [mix(wing[j], wing[3 - j], 0.013) for j in range(4)]
        slab(m, wing, 14.2, 0.73, (191, 193, 183))
        for t in np.linspace(0.055, 0.9, n):
            for s in [0.07, 0.55]:
                row = strip(wing, s, s + 0.37)
                for k in range(5):
                    cell = strip(row, k / 5 + 0.003, (k + 1) / 5 - 0.003)
                    base = strip([cell[0], cell[3], cell[2], cell[1]], t, t + 0.042)
                    slab(m, base, 14.93, 0.16, STEEL)
                    slab(m, base, 15.09, 0.035, PV)
        if n == 4:
            for t in [0.62, 0.75]:
                unit = strip([wing[0], wing[3], wing[2], wing[1]], t, t + 0.083)
                slab(m, strip([unit[0], unit[3], unit[2], unit[1]], 0.17, 0.83), 14.93, 1.02, STEEL)
    for t in [0.16, 0.78]:
        bridge = strip(q, t, t + 0.06)
        slab(m, strip([bridge[0], bridge[3], bridge[2], bridge[1]], 0.419, 0.581), 14.2, 0.86, (184, 192, 192))


def roof(m, q, h, rise, col, shared, solar=False):
    # Ridge follows the surveyed long axis, even on a tapering shed.
    a, b, c, d = q

    def point(t, s, dy=0):
        x, z = mix(mix(a, b, t), mix(d, c, t), s)
        return x, h + rise * (1 - abs(2 * s - 1)) + dy, z

    for t, sign in [(0, -1), (1, 1)]:
        if (3 if t == 0 else 1) in shared and h < shared[3 if t == 0 else 1]:
            continue
        v = np.subtract(b, a) * sign
        m.face([point(t, 0), point(t, 0.5), point(t, 1)], col, (v[0], 0, v[1]))

    def band(x, y, s, u, dy, c):
        m.face([point(x, s, dy), point(y, s, dy), point(y, u, dy), point(x, u, dy)], c, (0, 1, 0))

    n = int(np.linalg.norm(np.subtract(b, a)) / 0.66)
    for s in [0, 0.5]:
        band(0, 1, s, s + 0.5, 0, col)
        for t in range(1, n):
            band(t / n, t / n + 0.035 / n, s, s + 0.5, 0.043, tuple(int(k * 0.82) for k in col))
    for s in [0.485, 0.5]:
        band(0, 1, s, s + 0.015, 0.09, STEEL)
    if solar:
        for i in range(n // 2):
            t = 0.055 + i * 0.89 / (n // 2)
            band(t, t + 0.86 / (n // 2), 0.62, 0.92, 0.095, PV)
    for j, w in enumerate(walls(m, q)):
        if j in shared:
            continue
        w.bar(0, w.L, h - 0.15, h + 0.01, -0.02, 0.16, STEEL)
        if j % 2 == 0:
            for x in [0.18, w.L - 0.18]:
                w.bar(x - 0.063, x + 0.063, 0.05, h - 0.16, 0.01, 0.14, DARK)


def shed(m, q, h, rise, col, kind, shared=()):
    for j, w in enumerate(walls(m, q)):
        L = w.L
        if j in shared:
            if shared[j] < h:
                w.quad(0, L, shared[j], h, 0, col)
            continue
        n = max(1, round(L / (4.8 if kind == "river" else 3.8)))
        s = L / n
        openings = []
        for k in range(n):
            x = s * (k + 0.5)
            loading = j == 0 and kind != "pitch" and k % 3 == 1
            door = kind == "pitch" and j == 2 and k % 3 == 1
            sill = 0.06 if loading or door else h - 1.6
            opening = (x, sill, s * 0.76 if not door else 1.6, h - 0.65 - sill if not door else 2.32, False)
            openings.append(opening)
            if loading:
                w.quad(x - s * 0.38, x + s * 0.38, sill, h - 0.65, -0.18, STEEL)
                for v in np.arange(0.23, h - 0.7, 0.22):
                    w.bar(x - s * 0.38 + 0.04, x + s * 0.38 - 0.04, v, v + 0.026, -0.18, -0.127, DARK)
            else:
                w.window(opening, 0.18, cols=2 if door else 4, rows=(0.61,), frame=DARK, glass=GLASS)
            w.bar(k * s + 0.04, k * s + 0.15, 0.01, h - 0.19, -0.015, 0.095, WHITE if kind == "pitch" else STEEL)
        w.wall(0, h, openings, (213, 204, 182) if kind == "pitch" else (190, 199, 200), depth=0.18)
        if kind != "pitch":
            for u in np.arange(0.33, L - 0.12, 0.31):
                if 0.27 < u % s < s - 0.23 and (j != 0 or int(u / s) % 3 != 1):
                    w.bar(u, u + 0.033, 0.33, h - 1.7, -0.01, 0.065, (154, 167, 174))
    roof(m, q, h, rise, col, shared, kind == "blue" or kind == "pitch" and h < 4)


def hotel(m, q):
    # South boulevard frontage runs east to west. The first six upper
    # bays from the west have dormers, the rest open onto a terrace.
    from shapely.geometry import Polygon

    stone, bronze, enamel = (213, 198, 174), (86, 72, 65), (175, 164, 151)
    q = [q[i] for i in (0, 1, 4, 8, 9, 10)]
    for j, w in enumerate(walls(m, q)):
        L = w.L
        n = (5, 12, 16, 6, 11, 5)[j]
        s = (L - 0.56) / n
        holes = []
        for k in range(n):
            x = 0.28 + (k + 0.5) * s
            entry = j == 2 and k in (7, 8)
            holes.append((x, 0.065, s - (0.13 if entry else 0.56), 4.03, False))
            w.window(holes[-1], 0.24, cols=4 if entry else 3, rows=(0.72,), frame=bronze)
            if entry:
                for u in (x - 0.12, x + 0.12):
                    w.bar(u - 0.025, u + 0.025, 0.86, 1.81, -0.24, -0.09, STEEL, mat=1)
            else:
                w.bar(x - s / 2 - 0.08, x - s / 2 + 0.08, 2.38, 2.64, -0.02, 0.16, bronze)
                w.quad(x - s / 2 - 0.06, x - s / 2 + 0.06, 2.43, 2.59, 0.19, WHITE, light=m.pane())
            if j in (1, 3) and (k < 2 or k >= n - 2):
                for v in np.arange(5.3, 18.3, 0.86):
                    w.quad(x - s / 2, x + s / 2, v, v + 0.025, 0.035, enamel)
                continue
            for f in range(4):
                y = 4.82 + 3.45 * f
                a, b = x - s / 2 + 0.32, x + s / 2 - 0.32
                holes.append((x, y + 0.32, b - a, 2.21, False))
                w.window(holes[-1], 0.24, cols=3, rows=(), frame=bronze, glass=(65 + 5 * ((k + f) % 3), 87, 103))
                w.bar(x - s * 0.14, x + s * 0.14, y + 1.12, y + 1.21, -0.24, -0.1, stone)
                w.bar(a, b, y + 2.56, y + 3.39, -0.02, 0.105, enamel)
                w.quad(a + 0.12, b - 0.12, y + 2.67, y + 3.28, 0.145, (189, 180, 167))
                w.bar(a - 0.05, b + 0.05, y + 0.23, y + 0.31, -0.02, 0.16, bronze)
        w.wall(0, 18.72, holes, stone, depth=0.24)
        for x in np.linspace(0.28, L - 0.28, n + 1):
            w.bar(x - 0.22, x + 0.22, 4.76, 18.51, -0.01, 0.36, stone)
            w.bar(x - 0.13, x + 0.13, 4.83, 5.02, 0.36, 0.46, WHITE, light=m.pane())
        for y, depth in [(4.42, 2.4 if j == 2 else 0.85), (18.49, 1.04)]:
            w.bar(-0.1, L + 0.1, y, y + 0.26, -0.04, depth, stone)
            w.bar(-0.1, L + 0.1, y + 0.21, y + 0.34, -0.03, depth + 0.05, bronze, mat=1)
            w.quad(0, L, y + 0.07, y + 0.125, depth + 0.04, WHITE, light=m.pane())
        if j == 2:
            x = L / 2
            w.bar(x - 7, x + 7, 4.45, 4.98, 2.38, 8.35, bronze, mat=1)
            w.bar(x - 7.15, x + 7.15, 4.93, 5.09, 2.32, 8.49, stone)
            w.quad(x - 6.94, x + 6.94, 4.76, 4.87, 8.395, WHITE, light=m.pane())
            for u in np.linspace(x - 6, x + 6, 10):
                for v in (3, 7.8):
                    m.face(
                        [
                            w.at(u + a, 4.41, v + b)
                            for a, b in [(-0.16, -0.16), (0.16, -0.16), (0.16, 0.16), (-0.16, 0.16)]
                        ],
                        WHITE,
                        (0, -1, 0),
                        light=m.pane(),
                    )
            stem = w.at(x, 2.82, 7)
            m.pipe(w.at(x, -1.4, 7), stem, 0.21, 0.21, DARK, mat=1)
            for sign in (-1, 1):
                m.pipe(stem, w.at(x + sign * 1.65, 4.55, 7), 0.17, 0.17, DARK, mat=1)
            for u in np.linspace(0.5, x - 3, 13):
                w.bar(u - 0.034, u + 0.034, 18.84, 19.92, 0.74, 0.83, STEEL)
            w.quad(0.5, x - 3, 18.86, 19.86, 0.7, (120, 155, 164), mat=2)
            w.bar(0.45, x - 2.95, 19.86, 19.92, 0.68, 0.85, STEEL)

    # Split the concave deck into the two legs of the L.
    def cap(p, y):
        for ids in ((0, 1, 2, 5), (2, 3, 4, 5)):
            m.face([(p[i][0], y, p[i][1]) for i in ids], DARK, (0, 1, 0))

    cap(q, 18.72)
    p = list(Polygon(q).buffer(-1.65, join_style=2).exterior.coords)[:-1]
    # Keep the survey's vertex order regardless of GEOS orientation.
    p = [min(p, key=lambda b: np.linalg.norm(np.subtract(a, b))) for a in q]
    cap(p, 22.17)
    for j, w in enumerate(walls(m, p)):
        n = round(w.L / 4)
        s = w.L / n
        holes = []
        for k in range(n):
            x = s * (k + 0.5)
            if j == 2 and k < 2:
                continue
            holes.append((x, 18.93, s - 0.62, 2.32, False))
            w.window(holes[-1], 0.23, cols=3, rows=(), frame=bronze)
            if j != 2 or k >= n - 6:
                for u in (x - s / 2 + 0.17, x + s / 2 - 0.17):
                    w.bar(u - 0.12, u + 0.12, 18.74, 21.52, -0.04, 0.86, DARK)
                w.bar(k * s + 0.03, (k + 1) * s - 0.03, 21.52, 21.68, -0.02, 0.91, DARK)
        w.wall(18.72, 22.17, holes, DARK if j != 2 else bronze, depth=0.23)
        if j == 2:
            # Folded metal over the dormers and a pale end screen.
            w.bar(0.04, s * 2 - 0.06, 18.78, 22.26, -0.04, 0.12, stone)
            for k in range(1, 9):
                w.bar(k * s * 0.22, k * s * 0.22 + 0.025, 18.87, 22.16, 0.12, 0.17, enamel)
            a = w.L - 6 * s
            m.face(
                [
                    w.at(u, y, v)
                    for u, y, v in [(a, 21.69, 0.9), (w.L, 21.69, 0.9), (w.L, 22.44, -0.25), (a, 22.44, -0.25)]
                ],
                DARK,
                (0, 1, 0),
                mat=1,
            )
            for u in np.arange(a + 0.06, w.L, 0.48):
                m.pipe(w.at(u, 21.71, 0.9), w.at(u, 22.46, -0.25), 0.025, 0.025, STEEL, mat=1)

            def roof_box(a, b, c, d, h, col):
                points = [w.at(u, 0, -v) for u, v in [(a, c), (b, c), (b, d), (a, d)]]
                slab(m, [(x, z) for x, _, z in points], 22.17, h, col)

            for a, b in [(11, 16), (40, 46)]:
                roof_box(a, b, 2, 16, 1.41, STEEL)
                for v in np.arange(22.28, 23.55, 0.18):
                    w.bar(a + 0.05, b - 0.05, v, v + 0.074, -2, -1.86, DARK)
            for a, b in [(2, 10), (17, 39), (47, 58)]:
                for u in np.arange(a, b - 1, 1.4):
                    for z in range(2, 18, 3):
                        roof_box(u, u + 1.34, z, z + 1.94, 0.28, PV)


def generate(dest):
    class Map:
        pass

    world = Map()
    for part in ("chunks", "buildings"):
        with open("data/cache/world/" + part + ".pkl", "rb") as f:
            vars(world).update(pickle.load(f))
    sites = [(i, dict(ring=ring(i))) for i in SITES]
    matches = list(ultrabld._matches(world, sites))
    assert len(matches) == len(SITES)
    for i, item, index, dx, dz, _ in matches:
        raw = item["ring"]
        m = Building(raw)
        q = raw
        if i == 655894740:
            hotel(m, q)
        elif i == 284468250:
            q = world.buildings[index]["ring"]
            headquarters(m, q)
            raw = q
        elif i == 231952867:
            # Stepped footprint. Extend the west wing to the join, leaving no through gap.
            a, b, c, d, e, f, g, h = q
            shed(m, [b, c, d, e], 5.4, 1.82, BLUE, "hall")
            shed(m, [h, a, f, g], 5.96, 1.48, (93, 142, 176), "blue")
        elif i == 880065529:
            for a, b in [(0, 0.503), (0.503, 1)]:
                shed(
                    m,
                    strip(q, a, b),
                    6.1 if a == 0 else 5.85,
                    1.7,
                    (216, 222, 224),
                    "river",
                    {1: 5.85} if a == 0 else {3: 6.1},
                )
        elif i == 231952864:
            shed(m, strip(q, 0, 0.68), 4.25, 0.78, (154, 174, 183), "yard", {1: 4.05})
            shed(m, strip(q, 0.68, 1), 4.05, 0.81, BLUE, "yard", {3: 4.25})
        else:
            q = q[1:] + q[:1]
            for a, b, h in [(0, 0.214, 3.2), (0.214, 0.786, 5.15), (0.786, 1, 3.2)]:
                shed(
                    m,
                    strip(q, a, b),
                    h,
                    1.07,
                    (172, 91, 69),
                    "pitch",
                    {1: 3.2, 3: 3.2} if h > 4 else {1: 5.15} if a == 0 else {3: 5.15},
                )
        name, label = SITES[i]
        write_ultra_asset(
            m,
            f"osm_{i}_{name}",
            m.cx,
            m.cz,
            raw,
            out_root=dest,
            address=label,
            district="Гази Баба" if i == 880065529 else "Аеродром",
            status="Istok riverfront",
            extra={"noStairs": True},
            freestanding=False,
            night_attr="_WINDOW_ID",
            emission_linear=(1, 0.86, 0.63),
        )


if __name__ == "__main__":
    generate(Path("assets/buildings"))
