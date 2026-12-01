"""The fuel tanker's pulling unit, built from flat primitives: a cab-over cab with a clean front on a bare chassis with a fifth
wheel.  Same shape of data as a mesh model (carmesh.load); the tank trailer behind it is gl3d.trailer_arrays.  Pure numpy.

Unit frame: x forward (the unit runs from -2.9 to 2.9), y up, z right."""
import math

import numpy as np

HALF = 2.9                                          # half the unit's length (m)
AXLES = (2.0, -1.12, -2.28)                         # wheel axles, front first
HITCH = -1.55                                       # fifth wheel
WHEEL_R = 0.54
SIDE = 1.22                                         # half width of the cab at the waist
# the cab's side profile (x, y), counter-clockwise seen from the right: floor, bumper face, screen base, screen top, roof, back
PROFILE = ((0.75, 1.12), (2.86, 1.12), (2.90, 1.86), (2.70, 2.86), (2.48, 3.10), (0.92, 3.14), (0.75, 3.00))


def _half(y):
    """Half width of the cab at height y: the sides lean in above the waist."""
    return SIDE - 0.09 * min(1.0, max(0.0, (y - 1.9) / 1.2))


def build(wheel_meshes):
    """(body, wheels, normals) from `wheel_meshes` [(positions about the hub, colours)] of one wheel to copy (left, right)."""
    parts = {}

    def tri(mat, a, b, c, out, rgb):
        a, b, c = (np.array(p, np.float32) for p in (a, b, c))
        n = np.cross(b - a, c - a)
        if float(n @ np.array(out, np.float32)) < 0:
            b, c, n = c, b, -n
        n = n / max(float(np.linalg.norm(n)), 1e-9)
        if mat == "paint":                           # paint colours are shades of the vehicle's colour
            shade = 0.84 + 0.12 * max(0.0, float(n[1])) + 0.03 * abs(float(n[0]))
            col = (shade, shade, shade)
        else:
            shade = 0.80 + 0.20 * max(0.0, float(n[1])) + 0.08 * abs(float(n[0]))
            col = tuple(min(1.0, v / 255.0 * shade) for v in rgb)
        p, k = parts.setdefault(mat, ([], []))
        p.extend((a, b, c))
        k.extend((col,) * 3)

    def quad(mat, a, b, c, d, out, rgb=(0, 0, 0)):
        tri(mat, a, b, c, out, rgb)
        tri(mat, a, c, d, out, rgb)

    def box(mat, x0, x1, y0, y1, z0, z1, rgb=(0, 0, 0)):
        for x, o in ((x0, -1), (x1, 1)):
            quad(mat, (x, y0, z0), (x, y1, z0), (x, y1, z1), (x, y0, z1), (o, 0, 0), rgb)
        for y, o in ((y0, -1), (y1, 1)):
            quad(mat, (x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1), (0, o, 0), rgb)
        for z, o in ((z0, -1), (z1, 1)):
            quad(mat, (x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z), (0, 0, o), rgb)

    # ---- cab shell: the profile lofted across, the vertical front corners chamfered
    def station(z_share):
        pull = 0.13 if abs(z_share) == 1.0 else 0.0
        return [(x - (pull if x > 2.0 else 0.0), y, z_share * (_half(y) if abs(z_share) == 1.0 else _half(y) - 0.13))
                for x, y in PROFILE]
    stations = [station(s) for s in (-1.0, -0.999, 0.999, 1.0)]
    mid = np.array((1.7, 2.1, 0.0))
    for a, b in zip(stations, stations[1:]):
        for i in range(len(PROFILE)):
            j = (i + 1) % len(PROFILE)
            centre = (np.array(a[i]) + np.array(b[j])) / 2
            quad("paint", a[i], a[j], b[j], b[i], centre - mid)
    for end, o in ((stations[0], -1), (stations[-1], 1)):
        for i in range(1, len(PROFILE) - 1):
            tri("paint", end[0], end[i], end[i + 1], (0, 0, o), (0, 0, 0))

    def front(y):
        """x of the cab's front face at height y."""
        return 2.86 + 0.04 * (y - 1.12) / 0.74 if y <= 1.86 else 2.90 - 0.20 * (y - 1.86)

    def pane(mat, y0, y1, z0, z1, lift, rgb=(0, 0, 0)):
        quad(mat, (front(y0) + lift, y0, z0), (front(y1) + lift, y1, z0), (front(y1) + lift, y1, z1), (front(y0) + lift, y0, z1),
             (1, 0.2, 0), rgb)
    gasket, black, grey, chrome = (24, 25, 28), (34, 36, 40), (92, 96, 102), (176, 180, 188)
    pane("trim", 1.94, 2.80, -1.02, 1.02, 0.008, gasket)                    # windscreen in its gasket
    pane("glass", 1.99, 2.75, -0.97, 0.97, 0.016, (30, 42, 58))
    pane("trim", 1.20, 1.74, -0.70, 0.70, 0.010, black)                     # grille
    for y in (1.28, 1.43, 1.58):
        pane("trim", y, y + 0.05, -0.64, 0.64, 0.018, chrome)
    for s in (-1, 1):
        pane("headlight", 1.19, 1.37, s * 0.77, s * 1.00, 0.014, (250, 244, 214))
        pane("indicator", 1.19, 1.37, s * 1.01, s * 1.08, 0.014, (240, 150, 20))
    box("trim", 2.70, 2.84, 2.88, 2.97, -1.05, 1.05, black)                 # sun visor
    box("trim", 2.62, 2.99, 0.66, 1.12, -1.19, 1.19, grey)                  # bumper
    box("trim", 2.99, 3.005, 0.78, 0.92, -0.27, 0.27, (232, 232, 226))      # number plate
    for s in (-1, 1):
        zs = lambda y, s=s: s * (_half(y) + 0.008)
        glass = ((1.42, 1.98), (2.60, 1.98), (2.47, 2.74), (1.42, 2.74))    # side window, along the raked pillar
        quad("glass", *[(x, y, zs(y)) for x, y in glass], (0, 0, s), (30, 42, 58))
        box("trim", 1.52, 1.72, 1.76, 1.82, s * 1.215, s * 1.245, black)    # door handle
        box("trim", 2.64, 2.70, 2.46, 2.52, s * 1.16, s * 1.40, black)      # mirror arm and mirror
        box("trim", 2.58, 2.70, 1.98, 2.50, s * 1.36, s * 1.46, black)
        box("trim", 0.76, 1.36, 0.58, 1.12, s * 0.84, s * 1.18, black)      # entry step behind the front wheel
        box("trim", 0.80, 1.32, 0.72, 0.77, s * 1.18, s * 1.21, chrome)
        box("trim", -0.45, 0.60, 0.52, 0.98, s * 0.66, s * 1.10, chrome)    # fuel tank / air tanks
        box("trim", -2.86, -0.52, 1.13, 1.19, s * 0.68, s * 1.22, black)    # mudguards over the rear pair
        box("taillight", -2.88, -2.83, 0.74, 0.88, s * 0.30, s * 0.55, (214, 30, 28))
        box("indicator", -2.88, -2.83, 0.74, 0.88, s * 0.56, s * 0.66, (240, 150, 20))
    box("trim", -2.84, 0.78, 0.66, 0.94, -0.58, 0.58, black)                # chassis rails
    box("trim", HITCH - 0.5, HITCH + 0.45, 0.94, 1.05, -0.62, 0.62, grey)   # fifth wheel plate
    box("trim", 0.58, 0.70, 0.94, 3.22, 0.76, 0.90, chrome)                 # exhaust stack behind the cab

    body = [(m, np.array(p, np.float32), np.array(k, np.float32)) for m, (p, k) in parts.items()]
    wheels = []
    for x in AXLES:
        for s, (pos, col) in zip((-1, 1), wheel_meshes):
            r = float(np.abs(pos[:, 1]).max())
            wheels.append((np.array((x, WHEEL_R, s * 1.02), np.float32), pos * (WHEEL_R / r), col))
    return body, wheels, [None] * len(body)
