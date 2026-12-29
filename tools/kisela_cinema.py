"""Kisela Voda cinema, Hristo Tatarcev 44. Run at the game root.
Dron2026 defines the connected roof volumes. JPZAPUP plans and operator
photos inform the portal, court, 169 seats, projection bay and stage.
Partition locations, pitches and the seat distribution are estimates.
"""

import json
import math
import pickle
import sys
from pathlib import Path
import numpy as np
import shapely as sh

sys.path[:0] = ["src", "tools"]
import geo, world, paving, ultrabld
from centar_facade import Building
from centar_ministries import walls
from centar_ground import polygons, triangles
from centar_river import Part
from centar_gtc_inside import Front
from square_kit import MeshBuilder, write_ultra_asset

OSM = 1002371696
LEVEL = -5.32
LABEL = dict(address="Христо Татарчев 44", district="Кисела Вода", status="Kisela Voda cinema")
DARK = (38, 38, 43)
GRAY = (94, 93, 91)
STONE = (147, 145, 132)
GLASS = (58, 81, 92)
STEEL = (171, 174, 175)
CREAM = (235, 229, 209)
RED = (170, 35, 35)
WINE = (92, 34, 32)
WOOD = (162, 117, 75)
GLOW = (255, 238, 186)


class Interior(Part):
    def __init__(self, ring):
        super().__init__(*np.mean(ring, 0))
        self.start = np.array(ring[1])
        self.t = np.subtract(ring[2], ring[1])
        self.t /= np.linalg.norm(self.t)
        self.n = np.array([-self.t[1], self.t[0]])
        self.ring = ring
        self.area = sh.Polygon(np.subtract(ring, self.start) @ np.column_stack([self.t, self.n]))
        self.frame = Front(self, 0, 0, (1, 0), (0, 1), LEVEL)
        self.treads = []

    def pt(self, x, d):
        return (self.start + x * self.t + d * self.n).tolist()

    def loc(self, x, y, d):
        a, b = self.pt(x, d)
        return a, y, b

    def pane(self, pts, col, out, light=1, **kw):
        a, b = self.t * out[0] + self.n * out[2]
        self.face([self.loc(*p) for p in pts], tuple(int(v) for v in col), (a, out[1], b), light=light, **kw)

    def slab(self, shape, h, col, up=1):
        for tri in sh.constrained_delaunay_triangles(shape).geoms:
            if tri.area > 1e-5:
                self.pane([(x, LEVEL + h, d) for x, d in tri.exterior.coords[:3]], col, (0, up, 0))

    def barrier(self, a, b, h=3.1, y=0, r=0.068):
        for x, d in np.linspace(a, b, math.ceil(math.dist(a, b) / 0.19) + 1):
            self.solid(*self.pt(x, d), r, LEVEL + y, LEVEL + y + h)

    def terrace(self, a, b, h):
        # Like the Tri Biseri stairs, these stepped landings are drawn separately
        # and share the same dimensions with World.plat_h.
        nx = math.ceil((b - a) / 1.8)
        width = (b - a) / nx
        for j in range(nx):
            for d in np.arange(1, 13.4, 1.9):
                self.treads.append(
                    [*self.pt(a + (j + 0.5) * width, d), *self.t, width / 2 + 0.001, 0.951, LEVEL + h]
                )

    def seats(self, model):
        f = model.frame
        for row in range(9):
            count = 19 if row < 7 else 18
            a = 8.24 + 1.52 * row
            b = a + 1.52 if row < 8 else 24.7
            h = 0.185 * (row + 1)
            f.box(a, b, 0, h, 0.08, 13.26, WINE, "bk")
            f.box(a, a + 0.06, h, h + 0.017, 0.1, 13.24, WOOD)
            self.terrace(a, b, h)
            # Chairs face west, with three clear floor strips on each tier.
            for j in range(count):
                x = a + 1.02
                d = 6.67 + (j - (count - 1) / 2) * 0.52
                f.box(x - 0.23, x + 0.08, h + 0.07, h + 0.45, d - 0.186, d + 0.186, DARK, "b")
                f.box(x - 0.35, x + 0.06, h + 0.45, h + 0.55, d - 0.206, d + 0.206, (192, 35, 42))
                f.box(x + 0.04, x + 0.148, h + 0.35, h + 1.04, d - 0.219, d + 0.219, RED)
                f.box(x + 0.037, x + 0.143, h + 1.04, h + 1.09, d - 0.168, d + 0.168, (211, 44, 47))
                f.box(x + 0.148, x + 0.187, h + 0.45, h + 0.89, d - 0.182, d + 0.182, (51, 47, 51))
                f.box(x - 0.32, x + 0.07, h + 0.63, h + 0.71, d + 0.205, d + 0.269, DARK)
                self.solid(*self.pt(x - 0.075, d), 0.255, LEVEL + h, LEVEL + h + 1.08)
        self.terrace(0.18, 4.7, 0.36)
        f.box(0.18, 4.7, 0, 0.36, 0.15, 13.17, (72, 64, 61))
        for d in np.arange(0.36, 13, 0.83):
            f.box(0.24, 4.66, 0.362, 0.377, d, d + 0.035, DARK)
        for k in range(9):
            a = 8.24 + 1.52 * k
            for d in [0.23, 13.1]:
                f.box(a + 0.32, a + 0.71, 0.185 * k + 0.215, 0.185 * k + 0.29, d - 0.05, d + 0.05, GLOW)

    def title_card(self):
        # A static, unbranded dusk landscape. Keep the projector face
        # and all its artwork together on one side of the stage.
        def image(points, x, col):
            self.pane([(x, LEVEL + h, d) for d, h in points], col, (1, 0, 0))

        def disk(d, h, r, x, col):
            for a in np.arange(16):
                image(
                    [(d, h)]
                    + [(d + r * math.cos(v * math.pi / 8), h + r * math.sin(v * math.pi / 8)) for v in [a, a + 1]],
                    x,
                    col,
                )

        def band(a, b, low, high, x, col):
            image([(a, low), (b, low), (b, high), (a, high)], x, col)

        for k in range(24):
            base = 1.02 + k * 0.2
            band(1.13, 12.21, base, base + 0.2, 0.966, (197 - 7 * k, 107 - 3 * k, 82 + 2 * k))
        disk(8.15, 3.8, 0.73, 1.005, (255, 210, 137))
        rng = np.random.default_rng(44)
        for i in range(32):
            d = rng.uniform(1.22, 12.1)
            h = rng.uniform(4.6, 5.74)
            band(d, d + 0.028, h, h + 0.028, 1.005, CREAM)
        for x, h, col in [(1.039, 3.1, (104, 70, 100)), (1.075, 2.4, (60, 59, 86))]:
            heights = h + rng.uniform(-0.45, 0.66, 30)
            edges = np.linspace(1.13, 12.21, len(heights))
            for a, b, y, z in zip(edges, edges[1:], heights, heights[1:]):
                image([(a, 1.02), (b, 1.02), (b, z), (a, y)], x, col)
        for d in np.arange(1.14, 11.98, 0.25):
            band(d, d + 0.25, 1.02, rng.uniform(1.3, 1.96), 1.109, (33, 37, 57))
            if rng.random() > 0.35:
                band(d + 0.09, d + 0.134, 1.15, 1.21, 1.149, GLOW)
        band(4.2, 4.27, 1.91, 4.38, 1.115, (43, 40, 61))
        band(3.93, 4.54, 4.1, 4.16, 1.151, (43, 40, 61))

    def auditorium(self):
        f = self.frame
        # Twin dark fire doors flank the public passage.
        for a, b in [(0, 5.24), (8.2, 25.1)]:
            f.box(a, b, 0, 6.7, 13.27, 13.47, STONE)
            self.barrier((a, 13.37), (b, 13.37), 6.7)
        f.box(5.24, 8.2, 2.85, 6.7, 13.27, 13.47, GRAY)
        for x in [5.26, 8.16]:
            f.box(x - 0.08, x + 0.08, 0, 2.87, 13.17, 13.56, DARK)
        f.box(5.5, 7.94, 2.92, 3.54, 13.39, 13.55, WINE)
        Front(self, 8, 13.55, (-1, 0), (0, -1), LEVEL).words("САЛА", 1.3, 3.03, 0.31, -0.035, CREAM)
        # Recessed proscenium, curtains, projection booth and light rail.
        f.box(0.17, 0.8, 0, 6.75, 0.12, 13.23, (35, 30, 31))
        f.box(0.82, 0.93, 0.91, 5.92, 1.03, 12.31, (208, 207, 195))
        for d in [0.2, 0.45, 0.7, 0.95, 12.39, 12.64, 12.89, 13.14]:
            f.box(0.77, 1.12, 0.34, 6.25, d - 0.11, d + 0.1, WINE)
        f.box(23.95, 24.88, 0, 6.6, 0.02, 13.25, STONE)
        f.box(23.81, 23.96, 3.29, 4.63, 4.46, 8.9, GLASS)
        for d in [4.46, 5.94, 7.42, 8.9]:
            f.box(23.76, 23.82, 3.25, 4.67, d - 0.046, d + 0.046, CREAM)
        f.box(23.43, 23.78, 3.7, 4.12, 6.37, 7.02, DARK)
        f.box(23.38, 23.43, 3.8, 4, 6.55, 6.8, (127, 152, 180))
        for k in range(10):
            x = 1.1 + k * 2.35
            f.box(x, x + 2.32, 6.19 + 0.13 * (k % 2), 6.7, 0.12, 13.28, (74, 49, 45))
            for d in [0.24, 13.02]:
                f.box(x, x + 2.22, 3.69 + 0.19 * (k % 2), 6.29, d - 0.13, d + 0.13, (138, 131, 112))
                f.box(x + 0.56, x + 1.62, 3.73, 3.82, d - 0.21, d + 0.21, GLOW)
            for d in [1.32, 4.9, 8.42, 12]:
                self.pipe(
                    self.loc(x + 0.96, LEVEL + 6.07, d),
                    self.loc(x + 0.96, LEVEL + 6.42, d),
                    0.155,
                    0.155,
                    GLOW,
                    n=10,
                    light=1,
                )
        for x in [5.6, 18.3]:
            self.pipe(self.loc(x, LEVEL + 5.88, 0.21), self.loc(x, LEVEL + 5.88, 13.07), 0.055, 0.055, DARK, n=8)
            for d in np.arange(1.37, 12.73, 1.92):
                self.pipe(
                    self.loc(x, LEVEL + 5.88, d), self.loc(x - 0.24, LEVEL + 5.52, d), 0.118, 0.155, DARK, n=8
                )
                self.pipe(
                    self.loc(x - 0.24, LEVEL + 5.52, d),
                    self.loc(x - 0.27, LEVEL + 5.47, d),
                    0.119,
                    0.119,
                    GLOW,
                    n=8,
                    light=1,
                )

    def lobby(self):
        f = self.frame
        # Glazed courtyard, toilets and the lower recreation wing.
        for a, b in [(0, 4.1), (20.94, 25.1)]:
            f.box(a, b, 0, 3.75, 24.8, 25.03, CREAM)
        f.box(0.1, 4.08, 0, 3.75, 13.46, 24.81, CREAM)
        for d in [16.1, 19.5, 22.58]:
            f.box(4.08, 4.19, 0, 2.44, d - 0.58, d + 0.58, WOOD)
            f.box(4.19, 4.27, 1.07, 1.14, d + 0.22, d + 0.5, STEEL)
        for d in [17.36, 22.5]:
            f.box(8.06, 16.19, 0, 0.52, d - 0.062, d + 0.062, STONE)
            for x in np.linspace(8.1, 16.15, 6):
                f.box(x - 0.05, x + 0.05, 0, 3.76, d - 0.073, d + 0.073, DARK)
            self.barrier((8.06, d), (16.19, d))
        for x in [8.06, 16.19]:
            f.box(x - 0.067, x + 0.067, 0, 0.52, 17.4, 22.48, STONE)
            for d in [19.08, 20.78]:
                f.box(x - 0.05, x + 0.05, 0, 3.76, d - 0.05, d + 0.05, DARK)
            self.barrier((x, 17.4), (x, 22.48))
        f.box(8.13, 16.12, 0.18, 0.42, 17.4, 22.46, (95, 112, 56))
        for x in [9.4, 14.7]:
            for d in [18.52, 21.21]:
                self.pipe(self.loc(x, LEVEL + 0.4, d), self.loc(x, LEVEL + 1, d), 0.39, 0.48, WOOD, n=8)
                self.ball(self.loc(x, LEVEL + 1.2, d), (0, 1, 0), 0.61, 0.64, 0.62, (70, 111, 48), st=5, sl=9)
        for u in [5.7, 18.7, 23.2]:
            for d in [15.28, 18.38, 21.84, 25.14, 29.42]:
                f.box(u - 0.56, u + 0.56, 3.57, 3.73, d - 0.19, d + 0.19, GLOW)
        # Lobby counter, service shelves and ticket window.
        f.box(20.91, 24.89, 0, 1.11, 21.12, 21.89, WINE)
        f.box(20.81, 24.91, 1.11, 1.21, 21.09, 21.98, WOOD)
        f.box(21.33, 21.85, 1.21, 1.56, 21.31, 21.61, DARK)
        f.box(20.97, 24.98, 0, 3.74, 23.85, 24.9, CREAM)
        f.box(20.91, 24.89, 2.49, 3.26, 21.14, 21.42, DARK)
        Front(self, 20.91, 21.14, (1, 0), (0, 1), LEVEL).words("БИЛЕТИ", 1.97, 2.68, 0.37, -0.04, CREAM)
        f.box(8.22, 16.12, 0, 1.08, 26.67, 27.56, (105, 130, 68))
        f.box(8.11, 16.23, 1.08, 1.19, 26.56, 27.61, WOOD)
        f.box(8.25, 16.1, 2.7, 3.38, 26.57, 26.8, (69, 86, 52))
        Front(self, 8.25, 26.57, (1, 0), (0, 1), LEVEL).words("КАФЕ", 3.9, 2.81, 0.39, -0.04, CREAM)
        for x in [8.9, 14.6]:
            f.box(x, x + 0.73, 1.19, 1.73, 26.87, 27.46, DARK)
            for u in [x + 0.11, x + 0.43]:
                f.box(u, u + 0.16, 1.22, 1.46, 26.76, 26.99, CREAM)
        for x in [8.25, 11, 13.75]:
            for h in [0.66, 1.45, 2.24]:
                f.box(x, x + 2.59, h, h + 0.054, 30.54, 31.12, WOOD)
                for k in range(9):
                    u = x + 0.12 + 0.26 * k
                    f.box(
                        u, u + 0.17, h + 0.054, h + 0.36 + 0.1 * (k % 3), 30.62, 30.92, [RED, CREAM, GRAY][k % 3]
                    )
        for x in [5, 19.9]:
            for d in [28, 30.46]:
                f.box(x - 0.44, x + 0.44, 0.74, 0.83, d - 0.45, d + 0.45, WOOD)
                f.box(x - 0.11, x + 0.11, 0, 0.74, d - 0.11, d + 0.11, GRAY)
                for u in [-0.89, 0.89]:
                    f.box(x + u - 0.24, x + u + 0.24, 0, 0.51, d - 0.23, d + 0.23, (103, 129, 67))

    def build(self, seat_model, entrance):
        self.slab(self.area, 0, (196, 188, 171))
        self.slab(self.area.intersection(sh.box(-1, -1, 26, 13.39)), 6.72, DARK, -1)
        self.slab(
            self.area.intersection(sh.box(-1, 13.39, 26, 33)) - sh.box(8.06, 17.36, 16.19, 22.5), 3.76, CREAM, -1
        )
        self.auditorium()
        self.title_card()
        self.seats(seat_model)
        self.lobby()
        clerk = self.pt(12.1, 28.28)
        seller = dict(
            x=clerk[0],
            z=clerk[1],
            y=LEVEL,
            h=math.atan2(-self.n[1], -self.n[0]),
            kind="cafe",
            seller=63,
            name="Кафе",
            at=self.pt(12.1, 25.79),
            seats=[],
        )
        lane = [[*self.pt(x, d), LEVEL] for x, d in [(6.05, 15.46), (18.84, 15.46), (18.84, 24.38), (6.05, 24.38)]]
        return dict(
            floors=[LEVEL],
            ceilings=[LEVEL + 6.6],
            rooms=[[self.ring]],
            voids=[],
            lanes=[lane],
            shops=[seller],
            doors=[entrance],
            moving=[],
            perches=[],
            treads=self.treads,
            lighting=[*self.start, *self.t, [[0, 0, 24.92, 31.85]]],
        )


def shell(m, cinema, q, base):
    y = LEVEL - base
    ws = list(walls(m, q))
    gate = 15.45
    for j, w in enumerate(ws):
        spans = {
            0: [(0, w.L - 13.4, 4.14), (w.L - 13.4, w.L, 7.18)],
            1: [(0, w.L, 7.18)],
            2: [(0, 13.4, 7.18), (13.4, w.L, 4.14)],
            3: [(0, w.L, 4.14)],
        }[j]
        for a, b, h in spans:
            holes = []
            if j == 2 and h < 6:
                holes.append((gate, y, 3.38, 2.96, False))
            w.wall(y - 1.08, y + h, holes, DARK, a, b, depth=0.18)
            w.bar(a, b, y + h - 0.2, y + h, 0, 0.14, RED if h < 6 else STEEL)
            # Reverse inner skin with open entrance.
            nx, nz = w.normal(a)
            for u, v in [(a, gate - 1.69), (gate + 1.69, b)] if holes else [(a, b)]:
                m.face(
                    [w.at(t, f, -0.16) for t, f in [(u, y - 0.09), (v, y - 0.09), (v, y + h), (u, y + h)]],
                    STONE if h > 6 else CREAM,
                    (-nx, 0, -nz),
                )
            if holes:
                m.face(
                    [
                        w.at(t, f, -0.16)
                        for t, f in [
                            (gate - 1.69, y + 2.96),
                            (gate + 1.69, y + 2.96),
                            (gate + 1.69, y + h),
                            (gate - 1.69, y + h),
                        ]
                    ],
                    STONE,
                    (-nx, 0, -nz),
                )
            for u in np.arange(a + 0.76, b, 0.97):
                if not holes or abs(u - gate) > 1.86:
                    w.quad(u, u + 0.023, y - 0.09, y + h - 0.21, 0.036, GRAY)
        if j == 1:
            for u in np.arange(2.5, w.L - 0.84, 1.43):
                w.bar(u, u + 1.11, y + 2.57, y + 6.38, 0, 0.17, CREAM)
                w.bar(u + 0.06, u + 0.16, y + 2.59, y + 6.38, 0.16, 0.28, RED)
        if j == 3:
            w.bar(0.06, w.L - 0.06, y - 0.22, y + 3.99, 0.04, 0.18, RED)
            w.bar(1, w.L - 1, y + 0.69, y + 3.12, 0.18, 0.27, STEEL)
            w.quad(1.09, w.L - 1.09, y + 0.77, y + 3.04, 0.32, GLASS, mat=2, light=m.pane())
            for u in np.arange(1.13, w.L - 1.12, 1.26):
                w.bar(u, u + 0.074, y + 0.77, y + 3.04, 0.32, 0.4, DARK)
    w = ws[2]
    # Cantilevered projection enclosure. The portal remains clear to the pavement.
    w.bar(3, 10.6, y + 3.68, y + 7.61, -0.04, 1.16, RED)
    for u in [3.51, 9.95]:
        w.bar(u, u + 0.31, y + 4.27, y + 7.33, 1.16, 1.23, DARK)
    for t in [-1, 1]:
        a = gate + t * 1.94
        w.bar(a - 0.23, a + 0.23, y - 0.27, y + 4.91, -0.06, 0.63, RED)
        a = gate + t * 1.7
        w.bar(a - 0.047, a + 0.047, y, y + 2.98, -0.19, 0.13, STEEL)
    w.bar(gate - 2.17, gate + 2.17, y + 2.94, y + 4.91, 0, 0.65, RED)
    w.bar(gate - 2.43, gate + 2.43, y + 3.77, y + 4.83, 0.64, 1.08, DARK)
    w.bar(gate - 1.69, gate + 1.69, y + 3, y + 3.65, 0.65, 0.71, CREAM)

    # Lettering uses the public institution name and generic cinema wording.
    def words(title, low, size, depth, col):
        a, b = w.at(gate - 1.69, 0, depth)[::2], w.at(gate + 1.69, 0, depth)[::2]
        t = np.subtract(b, a) / 3.38

        class Letters:
            def pane(self, pts, color, out):
                m.face(pts, color, out, light=m.pane() if col == CREAM else 0)

        Front(Letters(), *a, t, -w.normal(gate), y).words(title, 1.69, low, size, 0, col, 3.33)

    words("КИНО", 4.02, 0.52, 1.12, CREAM)
    words("БИЛЈАНА БЕЛИЧАНЕЦ", 3.22, 0.19, 0.75, DARK)
    for h in [3.86, 4.74]:
        for u in np.linspace(gate - 2.31, gate + 2.31, 23):
            w.bar(u - 0.038, u + 0.038, y + h - 0.038, y + h + 0.038, 1.08, 1.13, GLOW, light=m.pane())
    for u in np.linspace(gate - 1.45, gate + 1.45, 5):
        w.bar(u - 0.065, u + 0.065, y + 2.9, y + 2.98, 0.33, 0.51, GLOW, light=m.pane())
    # Metal roofs are split at the acoustic hall wall and the glazed courtyard.
    for a, b, h in [(0, 13.4, 7.18), (13.4, 32.61, 4.14)]:
        area = cinema.area.intersection(sh.box(-1, a, 26, b))
        if a:
            area -= sh.box(8.06, 17.36, 16.19, 22.5)
            cinema.slab(sh.box(8.06, 17.36, 16.19, 22.5), h - 0.05, GLASS)
        cinema.slab(area, h, STEEL)
    f = cinema.frame
    f.box(0.03, 24.6, 4.02, 7.15, 13.29, 13.47, DARK)
    for a, b in [(0, 8.06), (16.19, 24.9)]:
        for x in np.arange(a + 0.48, b, 0.61):
            f.box(x, x + 0.05, 4.14, 4.21, 13.52, 31.7, GRAY)
    for x in np.arange(0.55, 24.59, 0.66):
        f.box(x, x + 0.045, 7.18, 7.25, 0.1, 13.31, GRAY)
    f.box(4.5, 20.72, 7.37, 8.02, 2.41, 3.24, STEEL)
    for x in [4.5, 12.2, 19.65]:
        f.box(x, x + 1.09, 7.18, 8.24, 2.17, 3.55, GRAY)
        f.box(x - 0.04, x + 1.13, 8.24, 8.36, 2.13, 3.59, STEEL)
    for x in np.linspace(8.06, 16.19, 8):
        f.box(x, x + 0.065, 3.72, 4.2, 17.36, 22.5, DARK)
    door = [*w.at(gate, 0)[::2], *w.normal(gate)]
    cut = [w.at(gate + u, 0, d)[::2] for u, d in [(-1.68, -1), (1.68, -1), (1.68, 1), (-1.68, 1)]]
    return cut, door


def approach(c, W, out_root):
    def rect(a, b, u, v):
        return sh.Polygon([c.pt(x, z) for x, z in [(a, u), (a, v), (b, v), (b, u)]])

    # Dron2026 shows two circular paved clearings and a bowed walk either
    # side of the entrance axis. Ease the route around the baked tree trunks.
    arc = [(39.1, 7.6), (36.2, 9.2), (35.2, 12.4), (35.0, 15.6),
           (34.9, 20.7), (35.5, 23.8), (39.8, 28.2)]
    link = [(27, 15.6), (31, 15.6), (33, 14.45), (35, 15.6),
            (40, 15.6), (43.5, 16.65), (47.4, 15.7), (55, 15.7)]
    area = sh.union_all([
        rect(24.4, 32.4, 12.85, 18.55),
        rect(24.4, 28.9, 0.15, 32.5),
        sh.LineString([c.pt(*p) for p in link]).buffer(1.86),
        sh.LineString([c.pt(*p) for p in arc]).buffer(0.91),
        sh.Point(c.pt(*arc[0])).buffer(2.74),
        sh.Point(c.pt(*arc[-1])).buffer(2.86),
    ]) - sh.Polygon(c.ring)
    for x, z, r, _ in W.trees:
        if 1342 < x < 1376 and 2658 < z < 2695:
            area -= sh.Point(x, z).buffer(max(0.41, r * 0.18), quad_segs=6)
    x0, z0, x1, z1 = area.bounds
    road = [
        sh.box(i / 2, j / 2, i / 2 + 0.5, j / 2 + 0.5)
        for i in range(int(x0 * 2), int(x1 * 2) + 1)
        for j in range(int(z0 * 2), int(z1 * 2) + 1)
        if W._road_surface_height(i / 2 + 0.25, j / 2 + 0.25)
    ]
    area = sh.set_precision(area - sh.union_all(road), 0.01)
    area = sh.set_precision(sh.union_all(polygons(area, 0.2)), 0)
    core = area.buffer(-0.21)
    walk = MeshBuilder()
    for part, col in [(core, (179, 172, 156)), (area - core, (126, 115, 107))]:
        for poly in polygons(part, 0.001):
            t = triangles(poly, 1.0).reshape(-1, 2)
            v = np.column_stack([t[:, 0] - c.cx, np.full(len(t), paving.LIFT / 100), t[:, 1] - c.cz])
            walk.add_mesh(v, np.arange(len(t)).reshape(-1, 3), col, light=175)
    assert walk.triangle_count() > 0
    outline = [[list(r.coords) for r in (poly.exterior, *poly.interiors)] for poly in polygons(area)]
    write_ultra_asset(
        walk,
        "osm_square_kisela_cinema_walk",
        c.cx,
        c.cz,
        list(area.envelope.exterior.coords)[:-1],
        out_root=out_root,
        elevation_mode="conform",
        extra={"pave": outline},
        **LABEL,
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
    elem = next(e for e in data["elements"] if e["id"] == OSM)
    raw = [geo.project(p["lat"], p["lon"]) for p in elem["geometry"][:-1]]
    ((_, _, idx, dx, dz, _),) = ultrabld._matches(W, [(OSM, dict(ring=raw))])
    assert dx == dz == 0
    q = list(W.buildings[idx]["ring"])
    assert len(q) == 4
    m = Building(q)
    base = float(W.th_v(*np.array(q).T).mean())
    cinema = Interior(q)
    seats = Interior(q)
    cut, door = shell(m, cinema, q, base)
    hall = cinema.build(seats, door)
    print("Door", door, "Auditorium", cinema.pt(6.7, 13.3))
    for label, model, freestanding, extras in [
        ("osm_1002371696_KiselaCinema", m, False, dict(noStairs=True, noSkirt=True, gates=[cut])),
        ("osm_square_kisela_cinema_inside", cinema, True, dict(inside=True, solids=cinema.solids, hall=hall)),
        ("osm_square_kisela_cinema_seats", seats, True, dict(noShape=True)),
    ]:
        write_ultra_asset(
            model,
            label,
            m.cx,
            m.cz,
            q,
            out_root=out_root,
            freestanding=freestanding,
            extra=extras,
            elevation_mode="absolute" if freestanding else "terrain_mean",
            night_attr="_FIXTURE_ID" if freestanding else "_WINDOW_ID",
            **LABEL,
        )
    approach(cinema, W, out_root)


if __name__ == "__main__":
    generate()
