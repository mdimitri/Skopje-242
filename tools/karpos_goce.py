"""Four halls of Goce Delčev. OSM ring lengths and city Dron2026 plan;
Marh and Konstantinovski drawings, Architectuul history, Commons photos
Students' dormitory Goce Delčev Skopje 1 and 2. Exterior and public paths.
Run from the repo root. Pass an output directory for a staged build.
"""

import json
import pickle
import sys
import math
from pathlib import Path
import numpy as np
import shapely as sh

sys.path[:0] = ["src", "tools"]
import world, paving
from centar_facade import Building, Wall
from centar_river import Part
from centar_ground import polygons, triangles
from square_kit import MeshBuilder, write_ultra_asset

IDS = (176705492, 176705487, 176705491, 176705486)
ORIGIN = np.array([-3133.9, -210.2])
E = np.array([0.987, 0.1607])
E /= np.linalg.norm(E)
B = np.array([E, [-E[1], E[0]]])


def pt(a, n):
    return ORIGIN + np.array([a, n]) @ B


def local(p):
    return (np.array(p) - ORIGIN) @ B.T


def site():
    w = world.World.__new__(world.World)
    for k in ("meta", "buildings", "surf", "terrain", "props"):
        with open("data/cache/world/" + k + ".pkl", "rb") as f:
            vars(w).update(pickle.load(f))
    w._load_terrain()
    w._road_surface_cache = {}
    w._rs_last = (None, None)
    return w


STONE = (172, 163, 145)
TRIM = (193, 185, 168)
RECESS = (89, 83, 73)
DARK = (61, 57, 51)
GLASS = (62, 79, 86)
RED = (136, 57, 49)
SLATE = (99, 98, 93)
LABEL = dict(address="Митрополит Теодосиј Гологанов", district="Карпош", status="Goce Delcev halls")
DECK = 27.3
STEP = 2.84

METAL_ROOF = (175, 172, 164)
SLATE = (72, 75, 76)
SEAM_COLOUR = (131, 135, 135)


def marks(w, a, b, lo, hi, d):
    # Cast-in vertical grooves, with actual sloped faces. Longer vertical runs
    # keep the ribs legible at grazing angles without tessellating each floor.
    n = max(1, round((b - a) / 0.19))
    normal = (w.n[0], 0, w.n[1])
    for u in np.linspace(a + 0.055, b - 0.054, n):
        if b - a < 0.16:
            break
        w.m.face(
            [
                w.at(t, y, v)
                for t, y, v in [
                    (u - 0.033, lo, d + 0.012),
                    (u, lo, d + 0.061),
                    (u, hi, d + 0.061),
                    (u - 0.033, hi, d + 0.012),
                ]
            ],
            TRIM,
            normal,
        )
        w.m.face(
            [
                w.at(t, y, v)
                for t, y, v in [
                    (u, lo, d + 0.061),
                    (u + 0.032, lo, d + 0.012),
                    (u + 0.032, hi, d + 0.012),
                    (u, hi, d + 0.061),
                ]
            ],
            (138, 130, 114),
            normal,
        )
    for h in np.arange(lo + 1.41, hi - 0.04, 1.42):
        w.quad(a, b, h, h + 0.038, d + 0.075, (108, 102, 88))


def pane(w, x, y, d, width, h, seed):
    a = x - width / 2
    b = x + width / 2
    # Deep dark jambs and a dropped concrete head over the recessed glazing.
    w.quad(a - 0.11, b + 0.11, y - 0.08, y + h + 0.13, d + 0.028, DARK)
    for u in (a - 0.105, b):
        w.bar(u, u + 0.105, y - 0.105, y + h + 0.115, d + 0.033, d + 0.243, STONE, ends=False)
    w.bar(a - 0.11, b + 0.11, y + h, y + h + 0.135, d + 0.03, d + 0.246, STONE, ends=False)
    w.bar(a - 0.14, b + 0.14, y - 0.135, y - 0.051, d + 0.03, d + 0.295, TRIM, ends=False)
    w.quad(a, b, y - 0.035, y + 0.025, d + 0.099, RECESS)
    col = [GLASS, (91, 101, 103), (60, 72, 76), (121, 128, 122)][seed % 4]
    w.quad(a, b, y, y + h, d + 0.056, col, mat=2, light=w.m.pane())
    w.quad(a, b, y + h - 0.42, y + h - 0.36, d + 0.125, DARK)
    if width > 1.3:
        t = a + (0.34 if seed % 3 == 0 else 0.69) * width
        w.quad(t, t + 0.044, y, y + h - 0.39, d + 0.126, DARK)
        if seed % 6 == 0:
            # One tilted upper light. The return is visible from below.
            w.m.face(
                [
                    w.at(u, v, s)
                    for u, v, s in [
                        (a, y + h - 0.4, d + 0.34),
                        (b, y + h - 0.4, d + 0.34),
                        (b, y + h - 0.02, d + 0.115),
                        (a, y + h - 0.02, d + 0.115),
                    ]
                ],
                (86, 98, 99),
                (w.n[0], 0, w.n[1]),
                mat=2,
            )
            w.quad(a, b, y + h - 0.395, y + h - 0.337, d + 0.347, DARK)
        elif seed % 5 == 1:
            w.quad(a, b, y + h - 0.64, y + h, d + 0.099, (167, 158, 142))
        elif seed % 7 in (1, 3):
            w.quad(a, a + width * 0.28, y + 0.055, y + h - 0.46, d + 0.098, (165, 162, 149))
            w.quad(b - width * 0.16, b, y + 0.055, y + h - 0.46, d + 0.098, (188, 183, 165))


def endwall(w, top, outer):
    c = w.L / 2
    w.quad(0, w.L, -2, top, 0, STONE)
    marks(w, 0, w.L, -1, top, 0)
    # The projecting landings are on the outside of each high stair shaft,
    # separate from the twin openings looking out over the lower wing.
    if outer:
        for i in range(14):
            y = top - 1.42 - (14 - i) * STEP + 0.66
            if i == 0:
                continue
            w.quad(c - 1.53, c + 1.53, y, y + 2.42, 0.094, RECESS)
            w.quad(c - 0.95, c + 0.93, y + 0.09, y + 2.38, 0.13, GLASS, mat=2, light=w.m.pane())
            w.bar(c - 1.55, c + 1.55, y - 0.21, y, 0.11, 1.74, STONE)
            w.bar(c - 1.56, c + 1.56, y, y + 0.86, 1.55, 1.74, STONE)
            w.quad(c - 1.54, c + 1.54, y + 0.68, y + 0.72, 1.766, RECESS)
            for x in (c - 1.55, c + 1.38):
                w.bar(x, x + 0.17, y, y + 0.86, 0.07, 1.59, STONE)
            for x in (c - 1.38, c + 1.38):
                w.m.pipe(w.at(x, y + 0.86, 1.65), w.at(x, y + 1.1, 1.65), 0.027, 0.027, DARK, n=5)
            w.m.pipe(w.at(c - 1.43, y + 1.09, 1.65), w.at(c + 1.43, y + 1.09, 1.65), 0.032, 0.032, DARK, n=5)
    else:
        vents(w, 3.8, top - 3.1)
    # Vertical returns and chamfered concrete piers flank the core.
    for sign in (-1, 1):
        for x, dx in [(c + sign * (c - 1.2), sign * 1.14)]:
            p, q = w.at(x, 0, 0.098)[::2], w.at(x + dx, 0, 0.63)[::2]
            bevel = Wall(w.m, p, q, w.at(x, 0, 4)[::2])
            bevel.quad(0, bevel.L, -2, top, 0, STONE)
            marks(bevel, 0, bevel.L, -1, top, 0)
            for u in np.arange(0, bevel.L, 0.27):
                w.m.solid(*bevel.at(u, 0, 0)[::2], 0.145, -2, top)
            w.bar(x + dx - 0.09, x + dx + 0.09, -2, top, 0.0, 0.66, TRIM)


def vents(w, lo, hi):
    c = w.L / 2
    for y in np.arange(lo, hi, STEP):
        w.bar(c - 0.83, c + 0.83, y - 0.14, y + 1.52, 0.083, 0.16, TRIM)
        for t in (c - 0.34, c + 0.34):
            for h in (y + 0.12, y + 0.81):
                w.bar(t - 0.26, t + 0.26, h, h + 0.46, 0.17, 0.27, RECESS)
                w.quad(t - 0.17, t + 0.17, h + 0.08, h + 0.37, 0.32, DARK)


def high_core(w, low, top):
    w.quad(0, w.L, low, top, 0, STONE)
    marks(w, 0, w.L, low, top, 0)
    c = w.L / 2
    h = top - 10.15
    vents(w, low + 0.39, h - 1.73)
    w.quad(c - 3.1, c + 3.1, h, h + 5.25, 0.114, DARK)
    for y in (h, h + 2.55, h + 5.11):
        w.bar(c - 3.3, c + 3.3, y, y + 0.23, 0.08, 1.7, STONE)
    for y in (h, h + 2.55):
        w.bar(c - 3.3, c + 3.3, y, y + 0.94, 1.42, 1.69, STONE)
        w.quad(c - 3.02, c + 3.02, y + 1.03, y + 2.47, 0.13, GLASS, mat=2, light=w.m.pane())
    for x in (c - 3.29, c + 3.1):
        w.bar(x, x + 0.19, h, h + 5.33, 0.03, 1.72, TRIM)


def wing(w, a, b, h, levels, seed):
    bay = (b - a) / 4
    top = h + (levels + 1) * STEP
    # Floor plan 1:200: four forward room fronts in each half, paired
    # oblique returns and a much deeper shaft down the middle.
    w.quad(a, b, -2, h, 0, RECESS)
    w.quad(a, b, h, top, -1.23, RECESS)
    w.m.face([w.at(t, h, d) for t, d in [(a, -1.23), (b, -1.23), (b, 0.38), (a, 0.38)]], SLATE, (0, 1, 0))
    for i in range(4):
        x = a + (i + 0.5) * bay
        left, right = x - 1.42, x + 1.42
        w.bar(left, right, h, top, -1.24, 0.39, STONE)
        for edge in (left, right - 0.17):
            w.bar(edge, edge + 0.17, h, top, 0.39, 0.61, TRIM, ends=False)
        for j in range(levels + 1):
            y = h + j * STEP
            pane(w, x, y + 0.55, 0.39, 2.1, 1.85, j * 47 + seed + 13 * i)
            w.quad(left + 0.18, right - 0.18, y + 0.044, y + 0.094, 0.47, RECESS)
            for u in np.arange(left + 0.28, right - 0.22, 0.21):
                w.quad(u, u + 0.041, y + 0.1, y + 0.402, 0.439, (133, 125, 109))
        if i == 3:
            continue
        k = x + bay * 0.5
        below = top - (2 * STEP if levels > 10 else 0)
        recess = -1.16 if i == 1 else -0.63
        w.bar(right, right + bay - 2.84, h, below, -1.24, recess, (128, 119, 107))
        for j in range(levels + 1 - (2 if levels > 10 else 0)):
            y = h + j * STEP
            pane(w, k, y + 0.53, recess, min(1.39, bay - 3.16), 1.78, seed + i + j)
        if i != 1:
            w.bar(k - 0.14, k + 0.14, h, below, recess, 0.34, STONE)
            marks(w, k - 0.135, k + 0.135, h, below, 0.34)
        for u, dx in [(right, 0.26), (right + bay - 2.84, -0.26)]:
            jamb = Wall(w.m, w.at(u, 0, 0.33)[::2], w.at(u + dx, 0, recess + 0.15)[::2], w.at(k, 0, 2)[::2])
            jamb.quad(0, jamb.L, h, below, 0, STONE)
            for y in np.arange(h, below - 0.1, STEP):
                jamb.quad(0.08, jamb.L - 0.08, y + 0.43, y + 2.41, 0.03, RECESS)
                jamb.quad(0.13, jamb.L - 0.13, y + 0.55, y + 2.27, 0.063, GLASS, mat=2, light=w.m.pane())
        if levels > 10:
            w.bar(right, right + bay - 2.84, below, top, -1.24, 0.4, STONE)
            for j in (0, 1):
                y = top - (j + 1) * STEP + 0.75
                for s in (-0.34, 0.34):
                    w.bar(k + s - 0.25, k + s + 0.25, y, y + 0.6, 0.41, 0.53, RECESS)
                    w.quad(k + s - 0.15, k + s + 0.15, y + 0.1, y + 0.5, 0.57, DARK)
    for x, sign in [(a, 1), (b, -1)]:
        w.bar(min(x, x + sign * 0.16), max(x, x + sign * 0.16), h, top, -1.24, 0.48, STONE)
        u = x + sign * (bay * 0.5 - 1.42) * 0.5
        for y in np.arange(h, top - 0.25, STEP):
            w.quad(u - 0.32, u + 0.32, y + 0.35, y + 2.34, -1.14, GLASS, mat=2, light=w.m.pane())
    w.bar(a, b, top, top + 0.18, -1.24, 0.94, RED if levels < 10 else TRIM)


def vestibule(w, idx, c, g):
    # The low, weathered entrance beam spans both door pairs. Set a small
    # landing into the court and retain a clear central run between rails.
    floor = g + 0.47
    w.bar(c - 3.1, c + 3.1, floor + 2.99, floor + 3.27, 1.24, 4.87, (123, 119, 108))
    w.bar(c - 3.16, c + 3.16, floor + 3.16, floor + 3.31, 4.81, 4.94, SLATE)
    w.bar(c - 1.82, c + 1.82, g - 0.17, floor + 2.98, 1.35, 1.49, DARK)
    for j in range(4):
        x = c - 1.64 + j * 0.838
        w.quad(x, x + 0.758, floor + 0.12, floor + 2.44, 1.56, GLASS, mat=2, light=w.m.pane())
        w.quad(x, x + 0.758, floor + 2.51, floor + 2.88, 1.56, (111, 115, 113), mat=2, light=w.m.pane())
        w.bar(x - 0.035, x + 0.026, floor, floor + 2.94, 1.5, 1.64, SEAM_COLOUR)
        w.bar(x, x + 0.758, floor + 0.12, floor + 0.32, 1.56, 1.59, RECESS)
        t = x + (0.627 if j % 2 == 0 else 0.108)
        w.bar(t - 0.025, t + 0.025, floor + 0.79, floor + 1.59, 1.58, 1.72, TRIM)
    for sign in (-1, 1):
        for x in (c + sign * 1.14, c + sign * 2.35):
            w.bar(x - 0.35, x + 0.35, floor + 2.91, floor + 2.98, 2.4, 2.72, (245, 224, 175), light=w.m.pane())
        x = c + sign * 2.7
        w.bar(x - 0.16, x + 0.16, g - 0.22, floor + 3.03, 4.1, 4.47, STONE)
        w.m.solid(*w.at(x, 0, 4.27)[::2], 0.235, g - 0.23, floor + 3.05)
    for i, d in enumerate((3.99, 4.53, 5.07)):
        y = floor - i * 0.15
        w.bar(
            c - 2.24,
            c + 2.24,
            g - 0.24,
            y,
            1.36 if i == 0 else d - 0.54,
            d,
            (178 - i * 5, 168 - i * 4, 151 - i * 3),
        )
        w.quad(c - 2.24, c + 2.24, y - 0.062, y - 0.021, d + 0.014, RECESS)
    for sign in (-1, 1):
        x = c + 2.18 * sign
        for d, y in [(2.1, floor), (3.66, floor), (5.15, g)]:
            w.m.pipe(w.at(x, y - 0.1, d), w.at(x, y + 0.98, d), 0.039, 0.039, SLATE, n=6)
        for h in (0.48, 0.98):
            w.m.pipe(w.at(x, floor + h, 2.1), w.at(x, floor + h, 3.66), 0.038, 0.038, SLATE, n=6)
            w.m.pipe(w.at(x, floor + h, 3.66), w.at(x, g + h, 5.15), 0.038, 0.038, SLATE, n=6)
        for d in np.arange(2.05, 5.16, 0.31):
            w.m.solid(*w.at(x, g, d)[::2], 0.063, g, floor + 1.03)
    # Cast letters А, Б, В, Г. Same order as the four OSM addresses.
    strokes = [[(0, 0), (0.45, 1.14), (0.9, 0)], [(0.05, 0.48), (0.82, 0.48)]]
    if idx:
        strokes = [[(0.04, 0), (0.04, 1.1), (0.89, 1.1)]]
        if idx < 3:
            strokes.append([(0.04, 0.55), (0.78, 0.55), (0.89, 0.43), (0.89, 0.13), (0.77, 0), (0.04, 0)])
        if idx == 2:
            strokes.append([(0.89, 1.1), (0.89, 0.67), (0.78, 0.55)])
    w.bar(c - 0.85, c + 0.85, floor + 3.57, floor + 5.25, 1.4, 1.54, DARK)
    for path in strokes:
        for a, b in zip(path, path[1:]):
            w.m.pipe(
                *[
                    w.at(c + (u - 0.45) * (1 if np.linalg.det([w.t, w.n]) > 0 else -1), floor + 3.84 + y, 1.62)
                    for u, y in (a, b)
                ],
                0.069,
                0.069,
                TRIM,
                n=7,
            )


def rooftop(m, idx, xyz, centre, end, high, low, half):
    # Municipal aerial distinguishes the half-height roof of А (silver
    # with rooflights) from the dark red seams over Б / В / Г.
    for a, b, y in [(3.01, centre - 2.05, high), (centre + 2.09, end - 2.93, low)]:
        for sign in (-1, 1):
            m.pipe(
                xyz(a, y + 0.13, sign * (half - 0.24)),
                xyz(b, y + 0.13, sign * (half - 0.24)),
                0.115,
                0.115,
                RECESS,
                n=6,
            )
    if idx == 0:
        for x in np.linspace(centre + 4, end - 5, 4):
            for z in (-2.96, 2.96):
                w = Wall(m, xyz(x - 1, 0, z - 1)[::2], xyz(x + 1, 0, z - 1)[::2], xyz(x, 0, z - 2)[::2])
                w.bar(0, 2, low + 0.02, low + 0.32, -2, 0.0, TRIM)
                w.bar(0.13, 1.87, low + 0.32, low + 0.54, -1.88, -0.12, (134, 150, 155))
                w.quad(0, 2, low + 0.06, low + 0.24, 0.03, SLATE)
    for x in np.linspace(5.2, centre - 4.1, 3 + idx):
        z = 1.62 if idx % 2 else -1.6
        m.pipe(xyz(x, high, z), xyz(x, high + 0.69, z), 0.34, 0.34, RECESS, n=8)
        m.pipe(xyz(x, high + 0.69, z), xyz(x, high + 0.92, z), 0.41, 0.4, TRIM, n=8)
    for u in [1.42, centre] if idx in (0, 2) else [centre]:
        m.pipe(xyz(u, high + 0.84, 0), xyz(u, high + 4.4, 0), 0.067, 0.044, SLATE, n=6)
        for sign in (-1, 1):
            m.pipe(xyz(u, high + 3.3, 0), xyz(u, high + 3.3, sign * 0.77), 0.047, 0.047, RECESS, n=6)
            m.pipe(
                xyz(u, high + 2.58, sign * 0.78), xyz(u, high + 4, sign * 0.78), 0.137, 0.134, (182, 187, 186), n=6
            )
            m.pipe(xyz(u, high + 2.81, 0), xyz(u, high + 1.01, sign * 2.4), 0.026, 0.026, RECESS, n=5)


def resolve(ring, idx):
    # Long axis from the street-facing high wing to the court.
    e = [E, -B[1], -E, B[1]][idx]
    p = np.asarray(ring)
    u = p @ e
    start = p[np.argsort(u)[:2]].mean(0)
    end = p[np.argsort(u)[2:]].mean(0)
    ax = (end - start) / math.dist(start, end)
    side = np.array([-ax[1], ax[0]])
    width = np.ptp(p @ side)
    return start, end, ax, side, width


def residence(out, w, q, idx):
    m = Building(q)
    base = float(w.th_v(*np.array(q).T).mean())
    start, end, e, n, width = resolve(q, idx)
    half = width / 2
    length = math.dist(start, end)
    centre = length * 0.5

    def p(u, v):
        return start + e * u + n * v

    def xyz(u, y, v):
        x, z = p(u, v)
        return x, y, z

    h = DECK - base - 6 * STEP
    high = h + 14 * STEP
    low = h + 7 * STEP
    for sign in (-1, 1):
        wall = Wall(m, p(0, sign * half), p(length, sign * half), p(centre, sign * width))
        wing(wall, 2.68, centre - 1.85, h, 13, idx * 19 + sign)
        wing(wall, centre + 1.85, length - 2.68, h, 6, idx * 71 + sign)
        for a, b, top in [
            (0, 2.68, high + 0.73),
            (length - 2.68, length, low + 0.48),
            (centre - 1.85, centre + 1.85, high + 0.95),
        ]:
            depth = 1.35 if a == centre - 1.85 else 0.47
            wall.bar(a, b, -2.0, top, -0.06, depth, STONE)
            marks(wall, a, b, -1.0, top, depth)
            for x in (a + 0.24, b - 0.24):
                wall.bar(x - 0.077, x + 0.077, -1.7, top, depth + 0.07, depth + 0.15, (154, 142, 121))
            for u in np.arange(a + 0.18, b, 0.29):
                m.solid(*wall.at(u, 0, depth - 0.18)[::2], 0.235, -2.0, top)
            for y in np.arange(h, top - 2, STEP):
                if a == 0 or a == length - 2.68:
                    pane(wall, a + 0.84, y + 0.32, depth + 0.12, 0.88, 2.16, int(y + idx))
        if sign == -1:
            ground = w.th(*p(centre, -half - 1.4)) - base + 0.04
            vestibule(wall, idx, centre, ground)
    for u, facing, top in [(0, -1, high + 0.73), (length, 1, low + 0.48), (centre + 1.85, 1, high + 0.95)]:
        wall = Wall(m, p(u, -half), p(u, half), p(u + facing * 3, 0))
        if u == centre + 1.85:
            high_core(wall, low, top)
        else:
            endwall(wall, top, u == 0)
    for u, facing, lo, hi in [
        (2.68, 1, high, high + 0.73),
        (length - 2.68, -1, low, low + 0.48),
        (centre - 1.85, -1, high, high + 0.95),
    ]:
        cap = Wall(m, p(u, -half), p(u, half), p(u + facing * 3, 0))
        cap.quad(0, width, lo, hi, 0, STONE)
    for a, b, y, col in [
        (0, 2.68, high + 0.73, STONE),
        (2.68, centre - 1.85, high, SLATE),
        (centre - 1.85, centre + 1.85, high + 0.95, STONE),
        (centre + 1.85, length - 2.68, low, METAL_ROOF if idx == 0 else RED),
        (length - 2.68, length, low + 0.48, STONE),
    ]:
        m.face([xyz(u, y, v) for u, v in [(a, -half), (b, -half), (b, half), (a, half)]], col, (0, 1, 0))
        if b - a > 5:
            for x in np.linspace(a + 0.3, b - 0.3, 16):
                m.pipe(
                    xyz(x, y + 0.03, -half),
                    xyz(x, y + 0.03, half),
                    0.044,
                    0.044,
                    TRIM if y == high else (110, 44, 40),
                    n=5,
                )
    rooftop(m, idx, xyz, centre, length, high, low, half)
    write_ultra_asset(
        m,
        f"osm_{IDS[idx]}_Goce",
        m.cx,
        m.cz,
        q,
        out_root=out,
        freestanding=False,
        night_attr="_WINDOW_ID",
        extra=dict(noStairs=True, noSkirt=True, solids=m.solids),
        **LABEL,
    )


def bridge(m, start, end):
    e = (end - start) / math.dist(start, end)
    side = np.array([-e[1], e[0]])
    a, b = start - 0.18 * e, end + 0.18 * e
    l = math.dist(a, b)

    def p(u, v):
        return a + u * e + side * v

    def vertex(u, y, v):
        x, z = p(u, v)
        return x, DECK + y, z

    for y, col, up in [(-0.39, RECESS, -1), (2.87, SLATE, 1)]:
        m.face([vertex(u, y, v) for u, v in [(0, -1.23), (l, -1.23), (l, 1.23), (0, 1.23)]], col, (0, up, 0))
    for sign in (-1, 1):
        w = Wall(m, p(0, sign * 1.23), p(l, sign * 1.23), p(0, sign * 4))
        w.bar(0, l, DECK - 0.39, DECK + 0.89, -0.03, 0.12, STONE)
        w.bar(0, l, DECK + 2.67, DECK + 2.87, -0.03, 0.11, TRIM)
        for u in (0.04, l - 0.45):
            w.bar(u, u + 0.41, DECK - 0.56, DECK + 3.01, -0.06, 0.49, RECESS)
        w.bar(0, l, DECK - 0.46, DECK - 0.37, -0.31, 0.16, DARK)
        for v in (0.18, 0.44):
            m.pipe(vertex(0, -0.415, sign * v), vertex(l, -0.415, sign * v), 0.043, 0.043, SLATE, n=6)
        for i in range(7):
            x = i * l / 7
            t = (i + 1) * l / 7
            m.light += 1
            w.quad(x, t, DECK + 0.89, DECK + 2.67, 0, GLASS, mat=2, light=m.light)
            w.bar(x, t, DECK + 1.49, DECK + 1.58, 0, 0.24, SLATE)
            w.bar(x, t, DECK + 2.33, DECK + 2.48, 0, 0.45, TRIM)
            w.bar(x, x + 0.135, DECK - 0.26, DECK + 2.72, 0.05, 0.29, STONE)
            w.bar(x + 0.07, t - 0.07, DECK + 2.69, DECK + 2.92, 0.1, 0.91, (140, 136, 124))
            w.bar(x + 0.11, t - 0.11, DECK + 0.79, DECK + 0.97, 0.1, 0.31, TRIM)
            w.bar(x + 0.115, t - 0.115, DECK - 0.22, DECK + 0.67, 0.121, 0.156, (154, 146, 128))
            for u in (x + 0.12, t - 0.12):
                m.pipe(w.at(u, DECK + 0.81, 0.23), w.at(u, DECK + 2.77, 0.91), 0.101, 0.101, TRIM, n=6)
            for h in (0.24, 0.65):
                w.quad(x + 0.19, x + 0.27, DECK + h, DECK + h + 0.073, 0.18, SLATE)
        for u in np.linspace(0.62, l - 0.62, 18):
            w.bar(u, u + 0.031, DECK - 0.43, DECK - 0.39, -1.23, 0.045, (97, 91, 77))
    print("Skywalk", start.round(2), end.round(2), round(l, 2))


def court(out, w, rings):
    m = Part(*ORIGIN)
    frames = [resolve(q, i) for i, q in enumerate(rings)]
    site = sh.union_all([sh.Polygon(q) for q in rings])
    for i, (_, a, *_) in enumerate(frames):
        b, c, e, n, width = frames[(i + 1) % 4]
        bridge(m, a, (b + c) / 2 - n * (width / 2 + 1.24))
    walk = sh.Polygon([pt(x, z) for x, z in [(-16.8, -18), (20.4, -18), (18.8, 16.7), (-16.8, 16.7)]])
    grass = sh.Polygon([pt(x, z) for x, z in [(-10.2, -11), (11, -11), (11, 11), (-10.2, 11)]])
    walk -= grass
    for start, end, e, n, width in frames:
        p = (start + end) / 2 - n * (width / 2 + 1.2)
        q = (start + end) / 2 - n * (width / 2 + 8.8)
        walk |= sh.LineString([p, q]).buffer(2.84, cap_style=3)
    for a, b, width in [
        ((-11, -11), (11, 11), 0.78),
        ((-11, 11), (11, -11), 0.78),
        ((-72, 6), (-16, 6), 1.87),
        ((11, 9), (11, 52), 1.8),
        ((11, -9), (65, -9), 1.61),
        ((-6, -6), (-6, -52), 1.74),
    ]:
        walk |= sh.LineString([pt(*a), pt(*b)]).buffer(width)
    # The city footways run to Moskovska in the west and Londonska in
    # the east. Leave their raised surfaces and crossings in the road mesh.
    x0, z0, x1, z1 = walk.bounds
    ix, iz = (
        np.mgrid[math.floor(x0 * 2) : math.ceil(x1 * 2), math.floor(z0 * 2) : math.ceil(z1 * 2)].reshape(2, -1)
        / 2.0
    )
    ix, iz = ix[sh.contains_xy(walk.buffer(0.4), ix, iz)], iz[sh.contains_xy(walk.buffer(0.4), ix, iz)]
    mask = [bool(w._road_surface_height(x + 0.25, z + 0.25)) for x, z in zip(ix, iz)]
    roads = sh.union_all(sh.box(ix[mask], iz[mask], ix[mask] + 0.5, iz[mask] + 0.5))
    walk -= roads | site
    trees = []
    for x, z, r, _ in w.trees:
        if x0 - 3 < x < x1 + 3 and z0 - 3 < z < z1 + 3:
            walk -= sh.Point(x, z).buffer(max(0.5, r * 0.41))
            trees.append((x, z))
    planted = []
    for a, b in [(-8, -2), (8, -1), (-1, 9)]:
        x, z = pt(a, b)
        if walk.distance(sh.Point(x, z)) < 1.0 or any(math.hypot(u - x, v - z) < 4 for u, v in trees):
            continue
        planted.append((x, z, 2.24, 0))
        trees.append((x, z))
    lamps = []
    for a, b in [(-12, -12), (13, 13), (-13, 10), (13, -13)]:
        x, z = pt(a, b)
        if not walk.contains(sh.Point(x, z).buffer(0.46)):
            continue
        y = w.th(x, z) + 0.04
        m.solid(x, z, 0.127, y - 0.1, y + 4.4)
        m.pipe((x, y - 0.1, z), (x, y + 4.15, z), 0.114, 0.061, DARK, n=8)
        m.pipe((x, y + 4.15, z), (x, y + 4.32, z), 0.14, 0.28, SLATE, n=10)
        m.light += 1
        m.pipe((x, y + 4.32, z), (x, y + 4.57, z), 0.25, 0.15, (250, 235, 198), n=10, light=m.light)
        lamps.append((x, z, y + 4.4 - 6.5))
    for a, b in [(-11.1, -3), (12.2, 3), (-11.1, 2), (12.2, -2)]:
        x, z = pt(a, b)
        if not walk.contains(sh.LineString([pt(a, b - 1.42), pt(a, b + 1.42)]).buffer(0.5)):
            continue
        y = w.th(x, z) + 0.04
        wall = Wall(m, pt(a, b - 1.4), pt(a, b + 1.4), pt(0, b))
        for u in (0.33, 2.47):
            wall.bar(u - 0.085, u + 0.085, y - 0.14, y + 0.41, -0.29, 0.29, DARK)
        for v in np.arange(-0.29, 0.28, 0.12):
            wall.bar(0, 2.8, y + 0.41, y + 0.493, v, v + 0.096, (139, 90, 54))
        for u in np.arange(0.18, 2.79, 0.32):
            m.solid(*wall.at(u, y, 0)[::2], 0.269, y, y + 0.5)
    mat = MeshBuilder()
    walk = sh.set_precision(walk, 0.005)
    inset = walk.buffer(-0.17, join_style=2)
    for slab, color in [(inset, (179, 161, 148)), (walk - inset, (117, 107, 99))]:
        for poly in polygons(slab, 0.015):
            t = triangles(poly, 1.0).reshape(-1, 3, 2)
            v = t[np.abs(np.linalg.det(t[:, 1:] - t[:, :1])) > 1e-4].reshape(-1, 2) - ORIGIN
            if len(v):
                pos = np.column_stack([v[:, 0], np.full(len(v), paving.LIFT / 100), v[:, 1]])
                mat.add_mesh(pos, np.arange(len(v)).reshape(-1, 3), color, light=100)
    outline = [[list(r.coords) for r in (p.exterior, *p.interiors)] for p in polygons(walk)]
    ring = list(walk.envelope.exterior.coords)[:-1]
    print(
        "Court",
        walk.area,
        len(planted),
        "trees",
        len(lamps),
        "lamps",
        len(m.solids),
        "solids",
        walk.intersection(roads).area,
    )
    write_ultra_asset(
        mat,
        "osm_square_goce_court",
        *ORIGIN,
        ring,
        out_root=out,
        elevation_mode="conform",
        extra={"pave": outline, "trees": planted},
        **LABEL,
    )
    write_ultra_asset(
        m,
        "osm_square_goce_skywalks",
        *ORIGIN,
        ring,
        out_root=out,
        elevation_mode="absolute",
        lamps=lamps,
        extra=dict(solids=m.solids),
        **LABEL,
    )


def generate(out):
    w = site()
    rings = []
    for idx, centre in enumerate(
        [(-3161.95, -192.48), (-3112.03, -184.35), (-3105.30, -230.43), (-3153.07, -237.90)]
    ):
        (q,) = [
            b["ring"]
            for b in w.buildings
            if abs(b["ring"][0][0] - centre[0]) < 35 and math.dist(centre, np.mean(b["ring"], 0)) < 0.45
        ]
        rings.append(q)
        residence(out, w, q, idx)
    court(out, w, rings)


if __name__ == "__main__":
    generate(Path(sys.argv[1]) if len(sys.argv) > 1 else Path("assets/buildings"))
