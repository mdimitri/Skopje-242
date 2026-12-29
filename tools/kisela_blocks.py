"""Dom na Slepi stop eastwards to Debarska. Dron2026 supports roof volumes,
stairs, detached wings and shared access. Dabar's Rasadnik buildings inform
paired balconies and loggias. Exact street elevations remain estimates.
"""

import sys
from pathlib import Path
import numpy as np
import shapely as sh

sys.path[:0] = ["src", "tools"]
from kisela_boris import approach, build_world, DISTRICT
from gazibaba_industry import Plan, walls
from square_kit import write_ultra_asset
from centar_ground import triangles

WEST, CENTRE, EAST = 284928864, 236532086, 236532082
SITES = {
    WEST: ("TatarcevWest", "Христо Татарчев"),
    CENTRE: ("KozjakSouth", "Козјак"),
    EAST: ("Debarska", "Дебарска"),
}
PALE = (227, 220, 205)
STEEL = (61, 66, 72)
CONCRETE = (155, 150, 141)
LIGHT = (255, 238, 187)
GLASS = (62, 79, 91)
TERRA = (154, 89, 77)
BLINDS = [(184, 161, 137), (152, 170, 167), (164, 136, 135), (188, 185, 173)]


def window(w, a, b, y, h, key, balcony):
    tint = GLASS if key % 6 else (72, 96, 109)
    w.quad(a - 0.079, b + 0.079, y - 0.085, y + h + 0.073, 0.064, PALE)
    w.quad(a, b, y, y + h, 0.082, tint, mat=2, light=w.m.pane())
    mid = (a + b) * 0.5
    w.quad(mid - 0.029, mid + 0.029, y, y + h, 0.092, CONCRETE)
    if key % 5 in [0, 2]:
        w.quad(a, b, y + h * (0.4 if key % 2 else 0.65), y + h, 0.098, BLINDS[key % 4])
    if balcony:
        w.bar(a - 0.26, b + 0.26, y - 0.15, y + 0.018, 0, 1.04, CONCRETE)
        w.bar(a - 0.22, b + 0.22, y + 0.03, y + 0.72, 0.91, 1.04, BLINDS[key % 4])
        w.bar(a - 0.23, b + 0.23, y + 0.95, y + 1.016, 0.93, 1.015, STEEL)
        for u in [a - 0.19, mid, b + 0.19]:
            w.quad(u - 0.026, u + 0.026, y + 0.7, y + 0.97, 1.017, STEEL)
        for u in [a - 0.2, b + 0.2]:
            w.bar(u - 0.027, u + 0.027, y + 0.02, y + 0.98, 0.04, 1, STEEL)
    elif key % 8 == 4:
        w.bar(a, a + 0.84, y - 0.76, y - 0.24, 0.014, 0.43, (178, 176, 168))
        for v in np.arange(y - 0.68, y - 0.29, 0.096):
            w.quad(a + 0.07, a + 0.64, v, v + 0.054, 0.44, STEEL)


def apartments(m, w, h, levels, base, W, colour, accent, bay, entry=False, shops=False):
    if w.L < 0.12:
        w.quad(0, w.L, -3, h, 0, colour)
        return
    w.quad(0, w.L, -3, h, 0, colour)
    w.bar(0, w.L, -3.04, 3.18, 0, 0.039, CONCRETE)
    w.bar(0, w.L, 3.18, 3.38, 0.018, 0.246, STEEL)
    w.bar(0, w.L, h - 0.15, h + 0.044, 0, 0.29, STEEL)
    if w.L < 2.82:
        return
    count = max(1, round(w.L / 4.14))
    span = w.L / count
    for k in range(count):
        x = span * (k + 0.5)
        half = min(1.29, span * 0.32)
        ground = W.th(*w.at(x, 0, 1.17)[::2]) - base
        if entry and (k == count // 2 or (count > 12 and abs(k - count // 2) == 6)):
            ground += 0.088
            print("Portal", w.at(x, ground + base), w.n)
            w.bar(x - half - 0.16, x + half + 0.16, ground - 0.11, ground + 2.64, 0.04, 0.16, STEEL)
            for side in [-1, 1]:
                a = x + side * half * 0.5
                w.quad(
                    a - half * 0.42,
                    a + half * 0.42,
                    ground + 0.12,
                    ground + 2.51,
                    0.18,
                    GLASS,
                    mat=2,
                    light=m.pane(),
                )
                w.bar(
                    x + side * 0.1 - 0.035,
                    x + side * 0.1 + 0.035,
                    ground + 0.81,
                    ground + 1.29,
                    0.17,
                    0.25,
                    PALE,
                )
            w.bar(x - half - 0.19, x + half + 0.19, ground - 0.61, ground, 0, 1.43, CONCRETE)
            w.bar(x - half - 0.37, x + half + 0.37, ground + 2.75, ground + 2.92, 0, 1.53, accent)
            w.bar(x - 0.28, x + 0.28, ground + 2.69, ground + 2.76, 0.46, 0.86, LIGHT, light=m.pane())
        elif shops:
            w.quad(x - span * 0.45, x + span * 0.45, ground + 0.32, 2.54, 0.051, STEEL)
            for u in [x - span * 0.22, x + span * 0.22]:
                w.quad(
                    u - span * 0.209, u + span * 0.209, ground + 0.42, 2.45, 0.065, GLASS, mat=2, light=m.pane()
                )
            w.bar(
                x - span * 0.46,
                x + span * 0.46,
                2.59,
                3.13,
                0.061,
                0.17,
                [accent, STEEL, (139, 68, 59)][(k // 2) % 3],
            )
        else:
            window(w, x - half, x + half, 0.93, 1.76, bay + k, False)
        balcony = (k % 4 in [0, 3] or count == 2) and span > 3.18
        if balcony:
            w.quad(x - half - 0.28, x + half + 0.28, 3.39, h - 0.16, 0.045, accent)
        for level in range(levels - 1):
            key = level * 31 + k * 11 + bay
            y = 3.76 + level * 3.07
            window(w, x - half, x + half, y if balcony else y + 0.57, 2.28 if balcony else 1.67, key, balcony)
        if k % 4 == 1:
            m.pipe(
                w.at(x - span * 0.46, ground, 0.25), w.at(x - span * 0.46, h, 0.25), 0.061, 0.061, STEEL, n=6
            )


def hip(m, x1, x2, d1, d2, h, rise, col=TERRA):
    a = min(x2 - x1, d2 - d1) * 0.43
    corners = [(x1, h, d1), (x2, h, d1), (x2, h, d2), (x1, h, d2)]
    high = [
        (x1 + a, h + rise, d1 + a),
        (x2 - a, h + rise, d1 + a),
        (x2 - a, h + rise, d2 - a),
        (x1 + a, h + rise, d2 - a),
    ]
    for j in range(4):
        k = (j + 1) % 4
        m.pane([corners[j], corners[k], high[k], high[j]], tuple(v * (0.9 + 0.045 * j) for v in col), (0, 1, 0))
        m.pipe(m.loc(*corners[j]), m.loc(*high[j]), 0.107, 0.11, col, n=7)
    m.pane(high, col, (0, 1, 0))


def volume(q, i, levels, col, accent, entries, shops, W):
    m = Plan(q, i)
    m.o = np.array(q[0])
    m.t = np.subtract(q[1], q[0])
    m.t /= np.linalg.norm(m.t)
    m.n = np.array([-m.t[1], m.t[0]])
    m.area = sh.Polygon(np.subtract(q, m.o) @ np.column_stack([m.t, m.n]))
    base = float(W.th_v(*np.array(q).T).mean())
    h = levels * 3.07 + 0.68
    for j, w in enumerate(walls(m, q)):
        apartments(m, w, h, levels, base, W, col, accent, j * 7, j in entries, j in shops)
    m.slab(m.area, h - 0.04, CONCRETE)
    return m, h


def path(m, i, W, sites, labels, out_root, extra=()):
    area = sh.union_all([sh.Polygon(m.ring).buffer(2.16, join_style="mitre"), *extra])
    for q in sites.values():
        area -= sh.Polygon(q).buffer(0.04)
    approach(m, W, area, labels[i], out_root)
    name, address = labels[i]
    write_ultra_asset(
        m,
        f"osm_{i}_{name}",
        m.cx,
        m.cz,
        m.ring,
        out_root=out_root,
        freestanding=False,
        night_attr="_WINDOW_ID",
        extra=dict(noStairs=True, noSkirt=True, solids=m.solids),
        address=address,
        district=DISTRICT,
        status="Kisela Voda apartments",
    )


def generate(out_root=Path("assets/buildings")):
    W, sites = build_world(SITES)
    for i, q in sites.items():
        print(i)
        if i == WEST:
            q = q[-1:] + q[:-1]
            m, h = volume(q, i, 8, (211, 198, 166), (141, 110, 87), [1, 3, 7], [0, 1, 5, 6, 7], W)
            hip(m, 0.37, 19.1, 0, 85.04, h, 2.82)
            hip(m, 19.05, 31.43, 0.04, 21.88, h, 2.31)
            hip(m, 19.21, 33.84, 64.57, 85.03, h, 2.31)
        elif i == CENTRE:
            m, h = volume(q, i, 5, (207, 188, 171), (144, 93, 76), [1, 4], [0], W)
            # The west face is clipped diagonally in the world bake.
            for p in triangles(m.area, 2.47):
                roof = [(x, h + 0.29 * min(9.43, sh.Point(x, d).distance(m.area.boundary)), d) for x, d in p]
                m.pane(roof, TERRA, (0, 1, 0))
        else:
            q = q[-1:] + q[:-1]
            m, h = volume(q, i, 7, (217, 205, 186), (138, 117, 107), [4, 5, 7], [], W)
            hip(m, 0, 78.24, 0, 17.92, h, 2.63)
            hip(m, 0.08, 18.7, 18.03, 28.96, h, 2.07)
            hip(m, 60.5, 78.23, 18.01, 30.51, h, 2.12)
        # Roof vents are set inboard along the ridges.
        for x, d in [(9, 11), (12, 11), (24, 9), (30, 12)]:
            if m.area.contains(sh.Point(x, d)):
                m.frame.box(x, x + 0.75, h - 0.02, h + 3.03, d, d + 0.89, CONCRETE)
                m.frame.box(x - 0.08, x + 0.83, h + 3, h + 3.18, d - 0.08, d + 0.97, STEEL)
        path(m, i, W, sites, SITES, out_root)


if __name__ == "__main__":
    generate()
