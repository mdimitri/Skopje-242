"""Three Gazi Baba industrial sites, rebuilt from the current city cache.

Novomak's own photographs define its curved entrance and sample displays.
Dron2026 defines the connected sheds, service canopies and ventilation runs.
Slavija's blue office band follows press photos. Komuna's service elevations,
hall heights and the showroom arrangement are estimates.
"""

import json, math, pickle, sys
from pathlib import Path
import numpy as np
import shapely as sh

sys.path[:0] = ["src", "tools"]
import geo, world, paving, ultrabld
from centar_facade import Wall
from centar_ministries import walls
from centar_river import Part
from centar_gtc_inside import Front
from centar_ground import polygons, triangles
from square_kit import MeshBuilder, write_ultra_asset

NOVA, KOMUNA, SLAVIJA = 38253966, 37996986, 37977772
SITES = {
    NOVA: ("Novomak", "Ѓорѓи Колозов 5"),
    KOMUNA: ("Komuna", "Индустриска хала"),
    SLAVIJA: ("Slavija", "Киро Глигоров 4"),
}
DISTRICT = "Гази Баба"
IRON = (51, 57, 61)
SLATE = (87, 103, 109)
STONE = (121, 124, 120)
METAL = (165, 174, 175)
PALE = (210, 209, 196)
GLASS = (47, 77, 83)
BLUE = (60, 96, 129)
WHITE = (234, 231, 221)
YELLOW = (238, 158, 28)
OAK = (182, 136, 82)
AMBER = (113, 76, 45)
LIGHT = (255, 247, 222)
FLOOR = -15.12


class Plan(Part):
    """Metres from the near left corner, looking in from the service road."""

    def __init__(self, q, i):
        super().__init__(*np.mean(q, 0))
        k = 4 if i == NOVA else 2
        self.o = np.array(q[k])
        self.t = np.subtract(q[k - 1], q[k])
        self.t /= np.linalg.norm(self.t)
        self.n = np.array([self.t[1], -self.t[0]])
        self.ring = q
        self.basis = np.column_stack([self.t, self.n])
        self.area = sh.Polygon(np.subtract(q, self.o) @ self.basis)
        self.frame = Front(self, 0, 0, (1, 0), (0, 1), 0)
        self.lit = False

    def pt(self, x, d):
        return (self.o + x * self.t + d * self.n).tolist()

    def loc(self, x, y, d):
        a, b = self.pt(x, d)
        return a, y, b

    def pane(self, pts=None, col=None, out=None, **kw):
        if pts is None:
            self.light += 1
            return self.light
        a, b = self.t * out[0] + self.n * out[2]
        self.face(
            [self.loc(*p) for p in pts], tuple(int(v) for v in col), (a, out[1], b), light=int(self.lit), **kw
        )

    def slab(self, poly, y, col, up=1):
        for tri in sh.constrained_delaunay_triangles(poly).geoms:
            if tri.area > 1e-5:
                self.pane([(x, y, d) for x, d in tri.exterior.coords[:3]], col, (0, up, 0))

    def barrier(self, a, b, h):
        for x, d in np.linspace(a, b, math.ceil(math.dist(a, b) / 0.19) + 1):
            self.solid(*self.pt(x, d), 0.076, FLOOR, FLOOR + h)


def entrance(m, h, level):
    # The round curtain wall stands out from the straight office slab.
    w = Wall(m, h.ring[4], h.ring[3], h.pt(5, -2))
    w.wall(-2, level + 9.54, [(5, level, 3.54, 2.88, False)], PALE, depth=0.17)
    w.bar(0, w.L, level + 7.25, level + 9.54, 0, 0.24, YELLOW)
    w.bar(9.68, w.L, level + 7.28, level + 7.36, 0.23, 0.3, (255, 202, 68), light=m.pane())
    w.bar(0, w.L, level + 9.54, level + 9.64, -0.08, 0.3, IRON)
    for k in range(2):
        y = level + 1.01 + 3.45 * k
        for j in range(6):
            a = 9.87 + j * 1.846
            b = a + 1.58
            w.bar(a - 0.08, b + 0.08, y - 0.085, y + 2.18, 0, 0.095, IRON)
            w.quad(a, b, y, y + 2.1, 0.138, GLASS, mat=2, light=m.pane())
            w.bar(a + 0.74, a + 0.81, y, y + 2.1, 0.14, 0.205, METAL)
            w.bar(a, b, y + 1.57, y + 1.64, 0.14, 0.21, METAL)
            w.bar(a, b, y - 0.91, y - 0.13, 0.04, 0.18, YELLOW if k else SLATE)
            if k and j in [1, 3, 4]:
                w.bar(a + 0.08, a + 0.96, y - 0.68, y - 0.09, 0.16, 0.51, WHITE)
                for d in np.arange(0.16, 0.67, 0.085):
                    w.quad(a + 0.17, a + 0.89, y - d - 0.039, y - d, 0.546, SLATE)
    for j in range(7):
        a = 9.7 + j * 1.846
        w.bar(a - 0.092, a + 0.092, -1.7, level + 7.25, 0, 0.32, PALE)
    # Segmented elliptical glazing, with a square portal left open through both skins.
    theta = np.linspace(-math.pi / 2, math.pi / 2, 17)
    arc = [h.pt(5 + 4.62 * math.sin(t), -2.85 * math.cos(t)) for t in theta]
    for j, (a, b) in enumerate(zip(arc, arc[1:])):
        panel = Wall(m, a, b, out=np.add(a, b) / 2 - h.n * 4.0)
        lo = level + 5.68 if 6 <= j < 10 else level + 0.07
        panel.quad(0, panel.L, lo, level + 8.8, 0, (58, 107 + 2 * (j % 3), 115), mat=2, light=m.pane())
        panel.bar(-0.021, 0.021, lo, level + 8.82, -0.03, 0.04, IRON)
        for v in [0.11, 2.93, 5.69, 7.23, 8.77]:
            if level + v >= lo:
                panel.bar(0, panel.L, level + v, level + v + 0.069, -0.045, 0.05, IRON)
        if j < 6 or j >= 10:
            panel.bar(0, panel.L, -1.83, lo, -0.1, 0.02, SLATE)
    edge = 4.62 * math.sin(math.pi / 8)
    for u in [5 - edge, 5 + edge]:
        w.bar(u - 0.071, u + 0.071, level - 0.25, level + 5.71, 0, 2.65, IRON)
        w.bar(u - 0.115, u + 0.115, level - 0.2, level + 2.96, 0, 0.2, METAL)
    w.bar(5 - edge, 5 + edge, level + 5.58, level + 5.7, 0, 2.69, IRON)
    w.quad(5 - edge, 5 + edge, level + 2.88, level + 5.59, 0.05, GLASS, mat=2, light=m.pane())
    for u in [4.32, 5.68]:
        w.bar(u - 0.035, u + 0.035, level + 2.9, level + 5.58, 0.05, 0.13, IRON)
    w.bar(5 - edge, 5 + edge, level + 2.8, level + 2.97, -0.17, 0.23, METAL)
    for u in [3.99, 5.94]:
        w.bar(u - 0.11, u + 0.11, level + 5.51, level + 5.6, 1.56, 1.86, LIGHT, light=m.pane())
    m.face(
        [
            w.at(5 - edge, level + 5.57, 0.1),
            w.at(5 + edge, level + 5.57, 0.1),
            w.at(5 + edge, level + 5.57, 2.65),
            w.at(5 - edge, level + 5.57, 2.65),
        ],
        IRON,
        (0, -1, 0),
    )
    h.slab(sh.Polygon(np.subtract(arc, h.o) @ h.basis), level + 8.78, SLATE)
    # Reversed wall coordinates along this face: stop people only at the leaves.
    door = [*h.pt(5, 0), *(-h.n)]
    gates = [[h.pt(x, d) for x, d in [(3.27, -1), (6.73, -1), (6.73, 1), (3.27, 1)]]]
    return gates, door


def industrial_wall(m, w, W, base, height, colour, bay, docks=False):
    count = max(1, round(w.L / bay))
    step = w.L / count
    w.quad(0, w.L, -3.3, height, 0, colour)
    w.bar(0, w.L, height - 0.3, height + 0.12, 0, 0.23, BLUE if docks else METAL)
    for k in range(count):
        a = k * step
        x = a + step / 2
        ground = W.th(*w.at(x, 0, 0)[::2]) - base
        w.bar(a, a + 0.26, ground - 0.45, height - 0.3, 0.0, 0.155, STONE)
        w.bar(a + 0.25, a + step, ground - 0.44, ground + 0.75, 0.0, 0.114, SLATE)
        for u in np.arange(a + 0.56, a + step - 0.1, 0.84):
            w.quad(u, u + 0.043, ground + 0.75, height - 0.3, 0.048, tuple(v * 0.83 for v in colour))
        if docks and k % 3 != 2 and step > 5:
            # Closed roller doors with reveals, edge stops and a narrow rain hood.
            w.bar(x - 2.34, x + 2.34, ground - 0.12, ground + 4.61, 0.12, 0.23, IRON)
            w.quad(x - 2.05, x + 2.05, ground, ground + 4.34, 0.27, METAL)
            for y in np.arange(ground + 0.18, ground + 4.21, 0.223):
                w.quad(x - 2.05, x + 2.05, y, y + 0.044, 0.305, SLATE)
            for sign in (-1, 1):
                u = x + sign * 2.15
                w.bar(u - 0.14, u + 0.14, ground - 0.15, ground + 4.49, 0.22, 0.46, BLUE)
                w.bar(u - 0.16, u + 0.16, ground - 0.13, ground + 0.86, 0.42, 0.67, IRON)
                w.bar(u - 0.16, u + 0.16, ground + 0.58, ground + 0.74, 0.46, 0.704, YELLOW)
            w.bar(x - 2.66, x + 2.66, ground + 4.65, ground + 4.83, 0, 1.19, METAL)
        else:
            bottom = height - 2.46
            w.bar(a + 0.47, a + step - 0.32, bottom, bottom + 1.54, 0.0, 0.107, IRON)
            for r in range(4):
                u = a + 0.55 + (step - 0.92) * r / 4
                w.quad(
                    u,
                    u + (step - 0.92) / 4 - 0.06,
                    bottom + 0.09,
                    bottom + 1.45,
                    0.146,
                    GLASS,
                    mat=2,
                    light=m.pane(),
                )
        if k % 3 == 0:
            w.m.pipe(
                w.at(a + 0.095, ground - 0.12, 0.225), w.at(a + 0.095, height, 0.225), 0.081, 0.081, IRON, n=7
            )


def ridge(h, x1, x2, d1, d2, y, rise, paint):
    mid = (x1 + x2) / 2
    for side, x in enumerate([x1, x2]):
        tint = paint if side else tuple(int(v * 0.89) for v in paint)

        def panel(a, b, e, col):
            h.pane(
                [(x, y + e, a), (mid, y + rise + e, a), (mid, y + rise + e, b), (x, y + e, b)],
                col,
                (0, 1, 0),
                mat=1,
            )

        panel(d1, d2, 0, tint)
        for d in np.arange(d1 + 0.73, d2 - 0.18, 1.19):
            panel(d, d + 0.054, 0.041, tuple(int(v * 0.75) for v in tint))
    for d, sign in [(d1, -1), (d2, 1)]:
        h.pane([(x1, y, d), (mid, y + rise, d), (x2, y, d)], paint, (0, 0, sign))
    h.frame.box(mid - 0.23, mid + 0.23, y + rise - 0.09, y + rise + 0.09, d1, d2, METAL, "b")


def vent(h, x, d, y, r=0.41):
    h.pipe(h.loc(x, y, d), h.loc(x, y + 0.83, d), r, r, SLATE, n=8, mat=1)
    h.pipe(h.loc(x, y + 0.83, d), h.loc(x, y + 1.02, d), r * 1.24, r * 1.24, METAL, n=8, mat=1)
    h.pipe(h.loc(x, y + 1.02, d), h.loc(x, y + 1.24, d), r * 1.38, 0.13, IRON, n=8, mat=1)


def roof(h, i, height):
    f = h.frame
    h.slab(h.area, height - 0.015, SLATE)
    if i == NOVA:
        ridge(h, 0.03, 21.13, 0.03, 42.12, height, 1.03, WHITE)
        for j in range(2):
            x = 0.24 + 26.63 * j
            ridge(h, x, x + 26.61, 42.08, 165.23, height, 1.21, (177, 177, 154))
            for d in np.arange(50, 162, 16.3):
                f.box(x + 0.26, x + 26.33, height + 1.01, height + 1.24, d, d + 2.37, PALE)
                f.box(x + 0.26, x + 26.33, height + 0.012, height + 1.01, d, d + 2.37, GLASS)
        f.box(53.3, 63, height - 2.31, height - 2.08, 126, 164, PALE)
        for d in [126, 137, 149, 164]:
            f.box(53.3, 63.2, height - 2.69, height - 2.29, d, d + 0.2, IRON)
    elif i == KOMUNA:
        for j in range(2):
            x = -0.22 + 36.01 * j
            ridge(h, x, x + 35.96, 0.07, 154.6, height, 1.85, PALE)
            for k, d in enumerate(np.arange(19, 154, 11.8)):
                f.box(x + 3, x + 33, height + 0.25, height + 1.9, d, d + 2.34, SLATE)
                f.box(x + 3, x + 33, height + 1.9, height + 2.05, d - 0.13, d + 2.45, (174, 188, 192))
                for u in range(5):
                    f.box(x + 3.4 + 6 * u, x + 3.53 + 6 * u, height + 1.6, height + 2.1, d - 0.14, d + 2.46, IRON)
                if j == 0 or k % 2 == 0:
                    vent(h, x + 18, d + 3.3, height + 1.8, 0.51)
        f.box(0, 71.43, height - 3.1, height - 2.82, -1.15, 10.6, METAL)
    else:
        ridge(h, 0.13, 49.26, -0.04, 169.23, height, 2.03, (127, 148, 160))
        for d in np.arange(5, 169, 10.62):
            vent(h, 24.7, d, height + 1.95)
            for x in [19.55, 29.52]:
                f.box(x - 1.42, x + 1.42, height + 1.39, height + 1.99, d - 0.65, d + 0.65, METAL)
        for d in [2, 43, 86, 129, 168]:
            for x in [0.13, 49.26]:
                h.pane(
                    [
                        (x, height + 0.07, d),
                        (x, height + 0.07, d + 0.32),
                        (24.69, height + 2.11, d + 0.32),
                        (24.69, height + 2.11, d),
                    ],
                    BLUE,
                    (0, 1, 0),
                )
        ridge(h, 0.12, 49.26, 169.24, 190.05, height, 1.42, METAL)
        f.box(49.17, 52.4, height - 2.32, height - 2.06, 2, 163, BLUE)
        for d in np.arange(4, 161, 7.6):
            f.box(49, 52.45, height - 2.56, height - 2.32, d, d + 0.18, IRON)


def showroom(q, door, out_root):
    hall = Plan(q, NOVA)
    hall.lit = True
    f = Front(hall, 0, 0, (1, 0), (0, 1), FLOOR)
    area = hall.area.intersection(sh.box(0.16, 0, 20.98, 27.7))
    hall.slab(area, FLOOR, (155, 138, 121))
    hall.slab(area, FLOOR + 3.72, WHITE, -1)
    for x in np.arange(0.59, 20.8, 0.43):
        f.box(x, x + 0.016, 0.003, 0.014, 0.1, 27.51, (131, 114, 97), "b")
    for x in np.arange(0.89, 20, 2.1):
        for d in np.arange(1.37, 27.1, 2.46):
            f.box(x, x + 0.71, 3.611, 3.712, d, d + 0.71, LIGHT, "t")
    # Interior shell, with the storage and loading floor closed to customers.
    f.box(0.13, 0.25, 0, 3.73, 0.02, 27.72, WHITE)
    f.box(20.8, 20.98, 0, 3.73, 0.02, 27.72, WHITE)
    f.box(0.25, 20.79, 0, 3.73, 27.53, 27.69, IRON)
    for a, b in [(0.21, 3.23), (6.77, 20.79)]:
        f.box(a, b, 0, 3.73, 0.008, 0.12, PALE)
    f.box(3.23, 6.77, 2.83, 3.72, 0.008, 0.12, IRON)
    hall.barrier((0.25, 27.54), (20.78, 27.54), 3.7)
    palette = [
        (210, 186, 149),
        (156, 116, 77),
        (84, 60, 46),
        (225, 215, 200),
        (116, 119, 123),
        (72, 76, 80),
        (193, 182, 156),
        (94, 113, 102),
        (169, 90, 58),
        (207, 162, 94),
    ]
    # Samples on three walls, displayed on individual aluminium catches.
    for x, d, t, n, count in [
        (0.29, 0.72, (0, 1), (1, 0), 30),
        (20.79, 9.5, (0, 1), (-1, 0), 20),
        (0.66, 27.49, (1, 0), (0, -1), 24),
    ]:
        bay = Front(hall, x, d, t, n, FLOOR)
        bay.box(0, count * 0.81, 0.18, 2.97, 0, 0.08, IRON)
        bay.box(0, count * 0.81, 3.07, 3.21, 0.04, 0.35, LIGHT)
        for k in range(count):
            u = k * 0.81
            for j in range(4):
                v = 0.27 + j * 0.66
                bay.box(
                    u + 0.014, u + 0.794, v, v + 0.618, 0.08, 0.134, palette[(k * 7 + 3 * j) % len(palette)], "f"
                )
                bay.box(u + 0.3, u + 0.5, v + 0.51, v + 0.55, 0.134, 0.18, WHITE, "f")
    # Built-in display kitchen with slatted end screen, splashback and pull handles.
    f.box(20.47, 20.78, 0, 3.71, 0.19, 9.13, AMBER)
    f.box(20.33, 20.45, 0.96, 1.81, 0.32, 9, YELLOW)
    for k in range(10):
        d = 0.45 + 0.84 * k
        for y, bottom in [(0, 0.89), (1.72, 2.96)]:
            f.box(19.89, 20.49, y, bottom, d, d + 0.81, WHITE if k % 4 else PALE)
            f.box(19.81, 19.89, y + 0.29, y + 0.36, d + 0.16, d + 0.64, IRON)
    f.box(19.74, 20.54, 0.9, 0.98, 0.3, 9.07, IRON)
    for k in range(22):
        u = 12.83 + k * 0.139
        f.box(u, u + 0.08, 0, 3.71, 5.87, 6.03, OAK)
    hall.barrier((12.83, 5.95), (15.85, 5.95), 3.68)
    # Customer consultation area.
    for x in [9.44, 11.86]:
        f.box(x - 0.4, x + 0.4, 0, 0.4, 2.16, 3.11, IRON)
        f.box(x - 0.43, x + 0.43, 0.4, 0.58, 2.1, 3.18, SLATE)
        side = -1 if x < 10 else 1
        a = x + side * 0.4
        f.box(a - 0.09, a + 0.09, 0.44, 1.11, 2.13, 3.19, SLATE)
        for d in [2.11, 3.1]:
            f.box(x - 0.4, x + 0.4, 0.57, 0.79, d, d + 0.09, SLATE)
    f.box(10.21, 11.09, 0.51, 0.61, 2.24, 2.98, OAK)
    f.box(10.54, 10.76, 0, 0.51, 2.5, 2.74, IRON)
    # Central islands have solid carcasses so they can be reached from both sides.
    for x, d in [(8.5, 12.67), (13.43, 12.67), (8.5, 17.82), (13.43, 17.82)]:
        f.box(x - 1.42, x + 1.42, 0, 0.91, d - 0.55, d + 0.55, OAK)
        f.box(x - 1.53, x + 1.53, 0.91, 1.03, d - 0.63, d + 0.63, WHITE)
        for j in range(5):
            u = x - 1.37 + 0.55 * j
            f.box(u, u + 0.51, 0.08, 0.88, d - 0.59, d - 0.55, PALE)
            f.box(u + 0.13, u + 0.39, 0.72, 0.76, d - 0.63, d - 0.59, IRON)
            f.box(u, u + 0.45, 1.03, 1.095, d - 0.26, d + 0.25, palette[(j + int(d)) % 10])
    f.box(8.9, 13.07, 0, 1.12, 23.91, 24.73, AMBER)
    f.box(8.79, 13.18, 1.12, 1.22, 23.86, 24.82, WHITE)
    f.box(9.71, 10.47, 1.22, 1.65, 24.19, 24.38, IRON)
    f.box(9.8, 10.38, 1.28, 1.59, 24.38, 24.43, SLATE)
    x, z = hall.pt(11, 25.58)
    shop = dict(
        x=x,
        z=z,
        y=FLOOR,
        h=math.atan2(-hall.n[1], -hall.n[0]),
        kind="gradezen",
        seller=24,
        name="Салон за мебел",
        at=hall.pt(11, 22.94),
        seats=[],
    )
    lanes = [[[*hall.pt(a, b), FLOOR] for a, b in [(4.91, 8.33), (17.16, 8.33), (17.16, 21.13), (4.91, 21.13)]]]
    room = [hall.pt(u, v) for u, v in area.exterior.coords[:-1]]
    # The shader uses a right-handed local frame. The manufacturer's depth runs north.
    plan = dict(
        floors=[FLOOR],
        ceilings=[FLOOR + 3.72],
        rooms=[[room]],
        voids=[],
        lanes=lanes,
        shops=[shop],
        doors=[door],
        moving=[],
        perches=[],
        lighting=[*hall.o, *hall.t, [[0.16, -27.7, 20.98, 0]]],
    )
    write_ultra_asset(
        hall,
        "osm_square_novomak_inside",
        hall.cx,
        hall.cz,
        room,
        out_root=out_root,
        address=SITES[NOVA][1],
        district=DISTRICT,
        status="Gazi Baba showroom",
        elevation_mode="absolute",
        extra={"inside": True, "solids": hall.solids, "hall": plan},
    )


def walk(h, W, out_root):
    def pad(x, z, a, b):
        return sh.Polygon([h.pt(u, v) for u, v in [(x, a), (z, a), (z, b), (x, b)]])

    area = sh.union_all(
        [
            # Rounded hardstanding outside reception and the lateral link
            # to the service court visible in the municipal 2026 aerial.
            pad(0.22, 21.8, -5.7, 0.02).buffer(-1.6).buffer(1.6),
            pad(2.42, 7.58, -26, -5),
            pad(9.4, 29.5, -4.85, -1.32),
            pad(20.8, 24.9, -4.85, 42.4),
            pad(21, 51, 38.42, 42.42),
        ]
    ) - sh.Polygon(h.ring)
    x0, z0, x1, z1 = area.bounds
    for x, z, r, _ in W.trees:
        if x0 - 2 < x < x1 + 2 and z0 - 2 < z < z1 + 2:
            area -= sh.Point(x, z).buffer(max(0.5, r * 0.61), quad_segs=6)
    cells = [
        sh.box(i / 2, j / 2, i / 2 + 0.5, j / 2 + 0.5)
        for i in range(int(x0 * 2), int(x1 * 2) + 1)
        for j in range(int(z0 * 2), int(z1 * 2) + 1)
        if W._road_surface_height(i / 2 + 0.25, j / 2 + 0.25)
    ]
    area = sh.set_precision(sh.set_precision(area - sh.union_all(cells), 0.01), 0)
    core = area.buffer(-0.19)
    mesh = MeshBuilder()
    for part, col in [(core, (166, 162, 151)), (area - core, (126, 119, 114))]:
        for poly in polygons(part, 0.001):
            t = triangles(poly, 1.0).reshape(-1, 2)
            v = np.column_stack([t[:, 0] - h.cx, np.full(len(t), paving.LIFT / 100), t[:, 1] - h.cz])
            # Millimetre slivers where the rounded corner meets the tile border
            # can collapse at the GLB's single precision.
            faces = np.arange(len(t)).reshape(-1, 3)
            a, b, c = v.astype(np.float32)[faces].transpose(1, 0, 2)
            keep = np.abs(np.cross(b - a, c - a)[:, 1]) > 1e-5
            if keep.any():
                mesh.add_mesh(v, faces[keep], col, light=123)
    assert mesh.triangle_count() > 0
    outline = [[list(r.coords) for r in (poly.exterior, *poly.interiors)] for poly in polygons(area)]
    write_ultra_asset(
        mesh,
        "osm_square_novomak_walk",
        h.cx,
        h.cz,
        list(area.envelope.exterior.coords)[:-1],
        out_root=out_root,
        address=SITES[NOVA][1],
        district=DISTRICT,
        status="Gazi Baba paving",
        elevation_mode="conform",
        extra={"pave": outline},
    )


def generate(out_root=Path("assets/buildings")):
    W = world.World.__new__(world.World)
    for key in ("meta", "terrain", "props", "buildings", "surf", "roads", "chunks"):
        with open("data/cache/world/" + key + ".pkl", "rb") as f:
            vars(W).update(pickle.load(f))
    W._load_terrain()
    W._road_surface_cache = {}
    W._rs_last = (None, None)
    data = json.loads(Path("data/osm/buildings.json").read_text(encoding="utf8"))
    sites = [
        (e["id"], dict(ring=[geo.project(p["lat"], p["lon"]) for p in e["geometry"][:-1]]))
        for e in data["elements"]
        if e["id"] in SITES
    ]
    matches = {i: idx for i, _, idx, dx, dz, _ in ultrabld._matches(W, sites) if dx == dz == 0}
    assert matches.keys() == SITES.keys()
    for i, (name, address) in SITES.items():
        q = list(W.buildings[matches[i]]["ring"])
        h = Plan(q, i)
        base = float(W.th_v(*np.array(q).T).mean())
        height = {NOVA: FLOOR - base + 9.57, KOMUNA: 10.46, SLAVIJA: 9.51}[i]
        hull = h
        gates = []
        if i == NOVA:
            gates, door = entrance(hull, h, FLOOR - base)
            showroom(q, door, out_root)
            walk(h, W, out_root)
            print("Door", door, "inside", h.pt(5, 18.3))
        for j, w in enumerate(walls(hull, q)):
            if i == NOVA and j == 3:
                continue
            dock = j in (0, 1) if i == NOVA else j == 1 if i == SLAVIJA else j == 2
            industrial_wall(hull, w, W, base, height, PALE if i != SLAVIJA else METAL, 8.4 if dock else 10.1, dock)
            if i == SLAVIJA and j == 3:
                w.bar(0, w.L, height - 1, height + 0.33, 0.07, 0.38, BLUE)
                for k in range(26):
                    a = 0.17 + k * (w.L - 0.3) / 26
                    w.quad(a, a + 1.76, height - 3.49, height - 1.08, 0.22, GLASS, mat=2, light=hull.pane())
                    w.bar(a - 0.04, a + 0.047, height - 3.55, height - 0.99, 0.18, 0.29, IRON)
        roof(h, i, height)
        write_ultra_asset(
            hull,
            f"osm_{i}_{name}",
            hull.cx,
            hull.cz,
            q,
            out_root=out_root,
            address=address,
            district=DISTRICT,
            status="Gazi Baba industry",
            freestanding=False,
            extra={"noStairs": True, "noSkirt": True, "gates": gates},
            night_attr="_WINDOW_ID",
        )


if __name__ == "__main__":
    generate()
