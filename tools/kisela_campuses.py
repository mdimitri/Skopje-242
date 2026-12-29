"""Kisela Voda campuses: Krume Kepeski and Vasil Antevski Dren.
Use Dron2026 placement, Usje's photographs of the green belt and corner
canopy at Kepeski, and the Dren school's campus description. Inferred heights
and secondary façades. School buildings remain closed.
"""

import sys
from pathlib import Path
import numpy as np
import shapely as sh

sys.path[:0] = ["src", "tools"]
from kisela_boris import build_world, approach, DISTRICT
from kisela_dunja import glass
from kisela_works import pitched
from gazibaba_industry import Plan, walls
from square_kit import write_ultra_asset

DREN, DGYM, KRUME, KGYM = 224469844, 224469846, 933610239, 933610237
SITES = {
    DREN: ("Dren", "Васил Антевски-Дрен"),
    DGYM: ("DrenGym", "Спортска сала Дрен"),
    KRUME: ("Kepeski", "Круме Кепески"),
    KGYM: ("KepeskiGym", "Спортска сала Круме Кепески"),
}
IRON = (51, 65, 68)
PALE = (214, 211, 198)
STONE = (161, 158, 148)
BLUE = (93, 128, 134)
RED = (164, 85, 79)
GREEN = (173, 198, 84)
GLASS = (63, 90, 102)
LIGHT = (254, 241, 207)


def classroom(m, w, h, base, W, door, krume):
    tone = (177, 181, 178) if krume else PALE
    w.quad(0, w.L, -3.1, h, 0, tone)
    w.bar(0, w.L, -3.12, 0.34, 0, 0.065, IRON)
    if krume:
        w.bar(0, w.L, 3.98, 7.53, 0, 0.037, GREEN)
    else:
        for y in [3.4, 6.83, 10.26]:
            w.bar(0, w.L, y, y + 0.26, 0, 0.14, (152, 115, 98))
    w.bar(0, w.L, h - 0.22, h + 0.061, 0, 0.24, IRON)
    if w.L < 2.87:
        return
    count = max(1, round(w.L / (4.7 if krume else 4.12)))
    width = w.L / count
    for k in range(count):
        x = width * (k + 0.5)
        edge = min(1.71, width * 0.41)
        for j in range(3 if krume else 4):
            y = 1.05 + j * 3.43
            if j == 0 and door and k == count // 2:
                v = W.th(*w.at(x, 0, 1.3)[::2]) - base + 0.084
                print("Portal", w.at(x, v + base), w.n)
                glass(w, x - edge, x + edge, v, 2.77, 3, k)
                for u in [x - 0.39, x + 0.39]:
                    w.bar(u, u + 0.06, v + 0.82, v + 1.38, 0.13, 0.23, PALE)
                w.bar(x - edge - 0.26, x + edge + 0.26, v - 0.48, v, 0, 1.61, STONE)
                w.bar(x - edge - 0.64, x + edge + 0.64, v + 2.91, v + 3.18, 0, 2.81, IRON)
                for u in [x - edge, x + edge]:
                    w.bar(u - 0.18, u + 0.18, v + 2.82, v + 2.94, 1.31, 1.81, LIGHT, light=m.pane())
            else:
                glass(w, x - edge, x + edge, y, 1.96, 4 if krume else 3, j + k, j == 0 and k % 3 == 0)
                if krume and j == 0 and W.th(*w.at(x, 0, 0.13)[::2]) - base < -0.28:
                    glass(w, x - 0.78, x + 0.78, -0.2, 0.69, 2, k)
        if k % 4 == 0:
            w.m.pipe(
                w.at(x - width * 0.46, -2.14, 0.18), w.at(x - width * 0.46, h, 0.18), 0.077, 0.077, IRON, n=7
            )
        if not krume and k % 2 == 1:
            w.bar(x + edge + 0.04, x + edge + 0.18, 0.42, h - 0.3, 0.03, 0.17, STONE)


def gymnasium(m, w, h, base, W, entry):
    w.quad(0, w.L, -2.83, h, 0, PALE)
    w.bar(0, w.L, -2.88, 1.11, 0, 0.051, STONE)
    w.bar(0, w.L, h - 0.32, h + 0.09, 0, 0.22, RED)
    count = max(1, round(w.L / 4.61))
    for j in range(count):
        step = w.L / count
        x = step * (j + 0.5)
        w.bar(j * step, j * step + 0.19, -2.68, h - 0.32, 0, 0.21, STONE)
        if step > 3.1:
            glass(w, x - step * 0.4, x + step * 0.4, h - 3.63, 2.71, 4, j)
            for v in np.arange(h - 3.56, h - 0.92, 0.42):
                w.quad(x - step * 0.4, x + step * 0.4, v, v + 0.031, 0.15, IRON)
    if entry:
        x = w.L * 0.5
        y = W.th(*w.at(x, 0, 1.06)[::2]) - base + 0.058
        glass(w, x - 1.6, x + 1.6, y, 2.86, 3, 1)
        w.bar(x - 1.92, x + 1.92, y - 0.39, y, 0, 1.04, STONE)
        w.bar(x - 2, x + 2, y + 2.97, y + 3.16, 0, 1.44, RED)


def roofing(m, i, h):
    m.slab(m.area, h - 0.04, BLUE if i == KRUME else STONE)
    if i == DREN:
        # Rooflights over the central atrium and the white folded wings.
        for x in np.arange(8.7, 25, 1.17):
            m.frame.box(x, x + 1.13, h - 0.02, h + 0.31, 22.94, 31.72, IRON)
            m.frame.box(x + 0.04, x + 1.09, h + 0.31, h + 0.35, 23, 31.65, (117, 142, 151))
        pitched(m, -11.22, -0.13, 0.28, 42.96, h, 1.26, PALE)
        pitched(m, 23.31, 36.1, 22.36, 51.42, h, 1.37, PALE)
        pitched(m, 50.69, 57.43, 19.77, 44.22, h, 0.89, PALE, True)
        pitched(m, 31.81, 43.04, 0.02, 23, h, 1.19, PALE, True)
        pitched(m, 15.2, 22.8, 11.31, 36, h, 0.97, PALE, True)
    elif i == KRUME:
        for a, b, u, v, rot in [
            (0, 17.4, 0.15, 38.94, True),
            (39.11, 50.03, 0.22, 34.87, False),
            (50.2, 55.05, 0.23, 15.01, False),
            (30.7, 39, 50.3, 74.18, True),
            (35.2, 53.01, 23.71, 53.84, True),
        ]:
            pitched(m, a, b, u, v, h, 1.27, BLUE, rot)
        for x in [24.12, 26.8, 43.2]:
            m.frame.box(x, x + 1.13, h, h + 2.02, 6.8, 7.97, STONE)
            m.frame.box(x - 0.04, x + 1.19, h + 2.02, h + 2.22, 6.73, 8.04, IRON)
    elif i == DGYM:
        pitched(m, -28.3, -12.58, -2, 35.9, h, 2.65, (134, 70, 72), True)
        m.frame.box(17.02, 35.9, h - 0.04, h + 0.36, -12.59, -4.1, RED)
    else:
        pitched(m, 76.21, 105, 26.59, 67.1, h, 3.24, RED)
        pitched(m, 38.91, 51.3, 76.05, 87.6, h, 2.12, (158, 93, 78), True)


def paths(m, i, W, base, other, out_root):
    def rect(a, b, u, v):
        return sh.Polygon([m.pt(x, d) for x, d in [(a, u), (a, v), (b, v), (b, u)]])

    if i == DREN:
        pads = [
            rect(-1.3, 42, -5.4, 17.98),
            rect(37.8, 58.4, 35, 41.5),
            rect(38.1, 43.5, 6, 40),
            rect(35, 51, -8.4, 4.1),
            rect(49, 56.9, -1.7, 2.1),
            rect(-11.82, 1, -6, 0.12),
        ]
        # Narrow covered school-to-gym link through the open court.
        m.frame.box(21.3, 25.08, 3.42, 3.65, -4.08, 15.08, RED)
        for x in [21.54, 24.84]:
            for d in [-2.84, 2.52, 7.88, 12.96]:
                a, b = m.pt(x, d)
                if W._road_surface_height(a, b):
                    continue
                y = W.th(a, b) - base
                m.pipe((a, y - 0.16, b), (a, 3.43, b), 0.082, 0.082, IRON, n=8)
                m.solid(a, b, 0.094, y, 3.44)
    else:
        pads = [
            rect(55.29, 73.41, 6.4, 26.63),
            rect(70.11, 120.4, 16.3, 20.04),
            rect(57.34, 61.88, -9.41, 11),
            rect(48.6, 58.41, 19.4, 30.52),
            rect(73.77, 76, 25, 56.1),
            rect(19.2, 76.2, 53.84, 56.8),
            rect(-4, 25.1, 40.5, 44.1),
            rect(25.21, 51.2, -26.91, -8.37),
            rect(35.81, 39.18, -43.27, 0.1),
        ]
    area = sh.union_all(pads) - sh.Polygon(other).buffer(0.052)
    approach(m, W, area, SITES[i], out_root)


def generate(out_root=Path("assets/buildings")):
    W, sites = build_world(SITES)
    for i in SITES:
        q = sites[i]
        assert len(q) == {DREN: 36, DGYM: 8, KRUME: 16, KGYM: 4}[i]
        m = Plan(q, i)
        dren = i in [DREN, DGYM]
        m.o = np.array([889.1, 1927.2] if dren else [1274.5, 2784.4])
        m.t = np.array([0.93, -0.368] if dren else [0.965, -0.263])
        m.t /= np.linalg.norm(m.t)
        m.n = np.array([-m.t[1], m.t[0]])
        m.area = sh.Polygon(np.subtract(q, m.o) @ np.column_stack([m.t, m.n]))
        h = {DREN: 14.56, KRUME: 11.42, DGYM: 8.17, KGYM: 8.94}[i]
        base = float(W.th_v(*np.array(q).T).mean())
        print(i, base)
        for j, w in enumerate(walls(m, q)):
            if i in [DREN, KRUME]:
                classroom(m, w, h, base, W, j == (16 if dren else 0), i == KRUME)
            else:
                gymnasium(m, w, h, base, W, j == (3 if dren else 3))
        roofing(m, i, h)
        if i in [DREN, KRUME]:
            paths(m, i, W, base, sites[DGYM if dren else KGYM], out_root)
        name, address = SITES[i]
        write_ultra_asset(
            m,
            f"osm_{i}_{name}",
            m.cx,
            m.cz,
            q,
            out_root=out_root,
            freestanding=False,
            night_attr="_WINDOW_ID",
            extra=dict(noStairs=True, noSkirt=True, solids=m.solids),
            address=address,
            district=DISTRICT,
            status="Kisela Voda campus",
        )


if __name__ == "__main__":
    generate()
