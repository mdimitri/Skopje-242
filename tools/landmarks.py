"""Dedicated procedural 3D models for Skopje's major civic, cultural, historical and modern landmarks.

Covers both reworked legacy landmarks (Millennium Cross, Assembly/Sobranie, Government House,
Central Post Office, Kale Fortress) and iconic Skopje buildings/POIs previously rendered as plain boxes
(Toše Proeski National Arena, Archaeological Museum, Macedonian National Theatre, Museum of the
Macedonian Struggle, Old Railway Station / Museum of the City of Skopje, National Opera and Ballet,
Macedonian Philharmonic, Daut Pasha & Chifte Hammams, Boris Trajkovski Sports Centre, Universal Hall,
Cevahir Sky City towers, MRT Center, and Kenzo Tange's Skopje Railway Station).
"""
import math

import numpy as np

from furniture import G
from worship import EAST, Mesh, frame


BY_ID = {
    # Reworked existing landmarks
    618009929: "cross",             # Millennium Cross platform (Vodno)
    28214683: "parliament",         # Assembly Palace (Sobranie)
    32855407: "government",         # Government House (Vlada na RSM)
    32490009: "post",               # Central Post Office (Janko Konstantinov)
    # New iconic Skopje landmarks
    9080677: "stadium",             # National Arena Toše Proeski
    229930502: "arch_museum",       # Archaeological Museum of Macedonia
    176159881: "mnt",               # Macedonian National Theatre (MNT)
    172180530: "struggle_museum",   # Museum of the Macedonian Struggle
    176040285: "old_station",       # Museum of the City of Skopje (Old Railway Station, 5:17)
    32854550: "opera",              # National Opera and Ballet (MOB, Biro 71)
    230982226: "philharmonic",      # Macedonian Philharmonic
    172171547: "hammam",            # Daut Pasha Hammam (National Gallery)
    180363121: "chifte_hammam",     # Chifte Hammam (National Gallery)
    739838113: "boris_arena",       # Boris Trajkovski Sports Centre
    16766223: "universal_hall",     # Universal Hall (Univerzalna Sala)
    604418672: "cevahir",           # Cevahir Sky City Tower A (136 m)
    604418675: "cevahir",           # Cevahir Sky City Tower B (136 m)
    604418673: "cevahir",           # Cevahir Sky City Tower C (136 m)
    604418674: "cevahir",           # Cevahir Sky City Tower D (136 m)
    35867931: "mrt",                # MRT Center (Macedonian Radio Television)
    144759771: "rail_station",      # Skopje Railway Station (Kenzo Tange)
}

# Duplicate OSM grandstand ways inside the Toše Proeski stadium relation (9080677)
SKIP_IDS = {1381211412, 1381211413, 1381211414, 1381211415}

HEIGHTS = {
    "cross": 68.0,
    "parliament": 31.0,
    "government": 25.0,
    "post": 24.0,
    "stadium": 28.0,
    "arch_museum": 25.0,
    "mnt": 24.0,
    "struggle_museum": 23.0,
    "old_station": 14.0,
    "opera": 24.0,
    "philharmonic": 20.0,
    "hammam": 11.0,
    "chifte_hammam": 10.5,
    "boris_arena": 22.0,
    "universal_hall": 16.0,
    "cevahir": 136.0,
    "mrt": 70.0,
    "rail_station": 16.0,
}

# Material palette
STONE = (198, 188, 168)
STONE_DARK = (162, 154, 138)
TRAVERTINE = (218, 208, 186)
CREAM = (232, 224, 206)
WHITE = (236, 234, 228)
PURE_WHITE = (244, 243, 240)
CONCRETE = (168, 168, 162)
CONCRETE_DARK = (134, 136, 132)
CONCRETE_LIGHT = (194, 192, 186)
BRICK = (176, 120, 92)
ROOF = (92, 100, 108)
COPPER = (94, 134, 122)
LEAD = (118, 124, 132)
GLASS = (68, 98, 118)
GLASS_DARK = (46, 68, 86)
GLASS_DOME = (106, 138, 154)
STEEL = (188, 192, 190)
STEEL_DARK = (118, 124, 128)
GOLD = (214, 184, 92)
RED = (186, 48, 44)


def skip(oid):
    """True for duplicate OSM sub-ways replaced by a unified landmark model."""
    return oid in SKIP_IDS


def kind(tags, oid):
    k = BY_ID.get(oid)
    return {"k": k} if k else None


def build(spec, ring):
    c, A, _N, L, W, fill = frame(ring, EAST)
    if fill < 0.30 or min(L, W) < 3.0:
        return None
    spec.update(c=c.tolist(), A=A.tolist(), L=L, W=W)
    spec["h"] = HEIGHTS[spec["k"]]
    return spec


def height(spec):
    return spec["h"]


# ----------------------------------------------------------------- shared geometry helpers

def _bar(m, a, b, width, col):
    """Square-section lattice strut between two local (n, along, up) points."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    axis = b - a
    ln = np.linalg.norm(axis)
    if ln < 1e-6:
        return
    axis /= ln
    ref = np.array((0.0, 0.0, 1.0))
    if abs(float(axis @ ref)) > 0.95:
        ref = np.array((0.0, 1.0, 0.0))
    u = np.cross(axis, ref)
    u /= np.linalg.norm(u) or 1.0
    v = np.cross(axis, u)
    hw = width * 0.5
    corners = ((-1, -1), (1, -1), (1, 1), (-1, 1))
    for i, (su, sv) in enumerate(corners):
        tu, tv = corners[(i + 1) % 4]
        p0 = a + (su * u + sv * v) * hw
        p1 = a + (tu * u + tv * v) * hw
        q0 = b + (su * u + sv * v) * hw
        q1 = b + (tu * u + tv * v) * hw
        out = (su + tu) * u + (sv + tv) * v
        m.quad(tuple(p0), tuple(p1), tuple(q1), tuple(q0), col, tuple(out))


def _frustum(m, cn, ca, r0, r1, y0, y1, col, k=12, a0=0.0, top=True):
    """Tapered polygonal prism from (r0, y0) to (r1, y1)."""
    p0 = m.ngon(cn, ca, r0, k, a0)
    p1 = m.ngon(cn, ca, r1, k, a0)
    for i in range(k):
        j = (i + 1) % k
        mn = (p0[i][0] + p0[j][0]) * 0.5 - cn
        ma = (p0[i][1] + p0[j][1]) * 0.5 - ca
        m.quad((p0[i][0], p0[i][1], y0), (p0[j][0], p0[j][1], y0),
               (p1[j][0], p1[j][1], y1), (p1[i][0], p1[i][1], y1), col, (mn, ma, 0.15))
    if top and r1 > 0.05:
        for i in range(1, k - 1):
            m.tri((p1[0][0], p1[0][1], y1), (p1[i][0], p1[i][1], y1), (p1[i + 1][0], p1[i + 1][1], y1), col, (0, 0, 1))


def _ribbed_dome(m, cn, ca, y0, r, h, glass_col, rib_col, k=12, rings=4, lantern=True):
    """Neoclassical / Skopje-2014 ribbed glass-and-steel cupola with optional finial lantern."""
    m.dome(cn, ca, y0, r, h, glass_col, k=k, rings=rings)
    # Meridional steel ribs standing slightly proud of the glass shell
    for i in range(k):
        ang = 2 * math.pi * i / k
        ca_, sa_ = math.cos(ang), math.sin(ang)
        for j in range(rings):
            t0, t1 = math.pi * 0.5 * j / rings, math.pi * 0.5 * (j + 1) / rings
            r0, r1 = (r + 0.12) * math.cos(t0), (r + 0.12) * math.cos(t1)
            z0, z1 = y0 + h * math.sin(t0), y0 + h * math.sin(t1)
            _bar(m, (cn + r0 * ca_, ca + r0 * sa_, z0), (cn + r1 * ca_, ca + r1 * sa_, z1), 0.18, rib_col)
    if lantern:
        lr = max(0.7, r * 0.16)
        m.prism(m.ngon(cn, ca, lr, 8, math.pi / 8), y0 + h - 0.15, y0 + h + lr * 1.1, rib_col, top=False)
        m.dome(cn, ca, y0 + h + lr * 1.1, lr * 1.08, lr * 0.9, rib_col, k=8, rings=2)


def _colonnade(m, c0, c1, fixed, y0, y1, count, r, col, cap_col, along_n=True):
    """Row of classical columns with square plinths and capitals."""
    if count < 2:
        return
    for i in range(count):
        t = c0 + (c1 - c0) * i / (count - 1)
        n, a = (t, fixed) if along_n else (fixed, t)
        m.rect(n - r * 1.35, n + r * 1.35, a - r * 1.35, a + r * 1.35, y0, y0 + 0.55, cap_col)
        m.prism(m.ngon(n, a, r, 8, math.pi / 8), y0 + 0.55, y1 - 0.55, col, top=False)
        m.rect(n - r * 1.4, n + r * 1.4, a - r * 1.4, a + r * 1.4, y1 - 0.55, y1, cap_col)


def _windows_n(m, n0, n1, a_face, sign, y0, y1, count, w_frac=0.55, col=GLASS):
    """Row of window panes along N on a wall facing +/-A (sign = +1 or -1)."""
    if count < 1:
        return
    span = (n1 - n0) / count
    hw = span * w_frac * 0.5
    a0, a1 = (a_face, a_face + 0.08) if sign > 0 else (a_face - 0.08, a_face)
    for i in range(count):
        nc = n0 + span * (i + 0.5)
        m.rect(nc - hw, nc + hw, a0, a1, y0, y1, col, top=False)


def _windows_a(m, a0, a1, n_face, sign, y0, y1, count, w_frac=0.55, col=GLASS):
    """Row of window panes along A on a wall facing +/-N (sign = +1 or -1)."""
    if count < 1:
        return
    span = (a1 - a0) / count
    ha = span * w_frac * 0.5
    n0, n1 = (n_face, n_face + 0.08) if sign > 0 else (n_face - 0.08, n_face)
    for i in range(count):
        ac = a0 + span * (i + 0.5)
        m.rect(n0, n1, ac - ha, ac + ha, y0, y1, col, top=False)


def _sloped_slab(m, bot_pts, top_pts, col):
    """Closed 4-corner solid connecting bottom quad to top quad (for folded roofs / petals)."""
    b, t = bot_pts, top_pts
    # Top and bottom faces
    m.quad(t[0], t[1], t[2], t[3], col, (0, 0, 1))
    m.quad(b[0], b[3], b[2], b[1], col, (0, 0, -1))
    cb = np.mean(b, axis=0)
    for i in range(4):
        j = (i + 1) % 4
        mid = (np.asarray(b[i]) + np.asarray(b[j])) * 0.5 - cb
        m.quad(b[i], b[j], t[j], t[i], col, (float(mid[0]), float(mid[1]), 0.1))


# ----------------------------------------------------------------- 1. REWORKED LANDMARKS

def _cross(m):
    """Millennium Cross on Vodno: 12-column apostle pedestal, central elevator core,
    and 66 m 4-face steel lattice truss cross spanning 42 m across its arms."""
    # Stepped circular/square stone plaza & 12-column apostle platform
    m.rect(-11.5, 11.5, -11.5, 11.5, -0.5, 1.0, STONE_DARK)
    m.rect(-9.5, 9.5, -9.5, 9.5, 1.0, 2.0, STONE)
    # 12 columns representing the 12 Apostles around the perimeter of the observation deck
    for i in range(12):
        ang = 2 * math.pi * i / 12 + math.pi / 12
        rn = 7.4 * math.cos(ang)
        ra = 7.4 * math.sin(ang)
        m.prism(m.ngon(rn, ra, 0.52, 8), 2.0, 6.4, CONCRETE_LIGHT, top=False)
    # Observation deck roof ring & parapet
    m.prism(m.ngon(0, 0, 8.6, 12, math.pi / 12), 6.4, 7.2, STONE)
    m.prism(m.ngon(0, 0, 8.8, 12, math.pi / 12), 7.2, 8.1, CONCRETE_LIGHT, top=False)
    # Central enclosed concrete elevator shaft inside the lower truss
    m.rect(-1.25, 1.25, -1.25, 1.25, 2.0, 46.0, CONCRETE)
    # 4 corner main chords of the 66 m steel lattice tower (slight taper from base to crown)
    y0, y1, arm_y, arm_w = 6.8, 68.0, 47.0, 42.0
    hw_b, hw_t = 2.4, 1.75
    def _hw(y):
        return hw_b + (hw_t - hw_b) * (y - y0) / (y1 - y0)
    for sn in (-1, 1):
        for sa in (-1, 1):
            _bar(m, (sn * hw_b, sa * hw_b, y0), (sn * hw_t, sa * hw_t, y1), 0.52, STEEL)
    # Horizontal rings & 4-face X-bracing every 5.0 m along the shaft
    ys = list(np.arange(y0, y1 - 1.0, 5.0)) + [y1]
    for ya, yb in zip(ys, ys[1:]):
        ha, hb = _hw(ya), _hw(yb)
        # Front/back faces (along N)
        for sa in (-1, 1):
            _bar(m, (-ha, sa * ha, ya), (ha, sa * ha, ya), 0.34, STEEL)
            _bar(m, (-ha, sa * ha, ya), (hb, sa * hb, yb), 0.24, STEEL_DARK)
            _bar(m, (ha, sa * ha, ya), (-hb, sa * hb, yb), 0.24, STEEL_DARK)
        # Left/right faces (along A)
        for sn in (-1, 1):
            _bar(m, (sn * ha, -ha, ya), (sn * ha, ha, ya), 0.34, STEEL)
            _bar(m, (sn * ha, -ha, ya), (sn * hb, hb, yb), 0.24, STEEL_DARK)
            _bar(m, (sn * ha, ha, ya), (sn * hb, -hb, yb), 0.24, STEEL_DARK)
    # Top cap ring
    for sa in (-1, 1):
        _bar(m, (-hw_t, sa * hw_t, y1), (hw_t, sa * hw_t, y1), 0.44, STEEL)
    for sn in (-1, 1):
        _bar(m, (sn * hw_t, -hw_t, y1), (sn * hw_t, hw_t, y1), 0.44, STEEL)
    # Cross arms (42 m total span, 4.8 m tall, 3.4 m deep 3D box truss)
    n_end = arm_w * 0.5
    ah = 2.4
    ad = _hw(arm_y)
    for side in (-1, 1):
        for sa in (-1, 1):
            for sh in (-ah, ah):
                _bar(m, (side * ad, sa * ad, arm_y + sh), (side * n_end, sa * ad, arm_y + sh), 0.46, STEEL)
        # Bays along each arm
        xs = [ad] + [min(n_end, ad + 3.8 * j) for j in range(1, int((n_end - ad) / 3.8) + 2)]
        for q0, q1 in zip(xs, xs[1:]):
            if q1 - q0 < 0.3:
                continue
            for sa in (-1, 1):
                _bar(m, (side * q1, sa * ad, arm_y - ah), (side * q1, sa * ad, arm_y + ah), 0.30, STEEL)
                _bar(m, (side * q0, sa * ad, arm_y - ah), (side * q1, sa * ad, arm_y + ah), 0.22, STEEL_DARK)
                _bar(m, (side * q0, sa * ad, arm_y + ah), (side * q1, sa * ad, arm_y - ah), 0.22, STEEL_DARK)
            # Top & bottom cross-ties between front and back planes
            _bar(m, (side * q1, -ad, arm_y + ah), (side * q1, ad, arm_y + ah), 0.26, STEEL)
            _bar(m, (side * q1, -ad, arm_y - ah), (side * q1, ad, arm_y - ah), 0.26, STEEL)


def _parliament(m, L, W):
    """Assembly of North Macedonia (Sobranie): 1938 monumental pentagonal/courtyard palace
    with travertine pilaster facades, grand columned west portico, and 3 ribbed glass-and-steel domes."""
    hw, hl = W * 0.46, L * 0.46
    # Rusticated stone plinth
    m.rect(-hw, hw, -hl, hl, -0.4, 2.4, STONE_DARK)
    # Main palace body (3 floors of clean 1938 modernist-classical rhythm)
    m.rect(-hw * 0.96, hw * 0.96, -hl * 0.94, hl * 0.94, 2.4, 15.8, TRAVERTINE)
    # Cornice & upper attic level
    m.rect(-hw * 0.98, hw * 0.98, -hl * 0.96, hl * 0.96, 15.6, 16.5, STONE)
    m.rect(-hw * 0.84, hw * 0.84, -hl * 0.82, hl * 0.82, 16.5, 20.8, CREAM)
    m.rect(-hw * 0.86, hw * 0.86, -hl * 0.84, hl * 0.84, 20.6, 21.2, STONE)

    # Grand projecting front portico (-A face, facing Woman Fighter Park / 11 Oktomvri)
    pf = -hl * 0.94
    m.rect(-15.5, 15.5, pf - 5.2, pf + 0.5, -0.4, 2.4, STONE)           # monumental entry steps
    m.rect(-14.2, 14.2, pf - 4.0, pf + 0.2, 2.4, 15.6, CREAM)           # portico backing
    _colonnade(m, -12.5, 12.5, pf - 4.5, 2.4, 15.2, 6, 0.58, WHITE, STONE, along_n=True)
    m.rect(-14.8, 14.8, pf - 5.2, pf + 0.4, 15.2, 16.6, WHITE)          # entablature
    m.gable(-14.2, 14.2, pf - 5.1, pf - 0.5, 16.6, 3.6, STONE, WHITE, along_a=True)
    m.rect(-4.6, 4.6, pf - 4.1, pf - 3.9, 2.4, 10.6, GLASS_DARK)        # grand portal

    # Rhythmic window bays & vertical pilasters on all four facades
    for y0, y1 in ((4.0, 7.6), (9.2, 13.4)):
        _windows_n(m, -hw * 0.88, hw * 0.88, hl * 0.94, 1, y0, y1, 12, 0.52, GLASS)
        _windows_n(m, -hw * 0.88, -15.5, -hl * 0.94, -1, y0, y1, 4, 0.52, GLASS)
        _windows_n(m, 15.5, hw * 0.88, -hl * 0.94, -1, y0, y1, 4, 0.52, GLASS)
        _windows_a(m, -hl * 0.84, hl * 0.84, -hw * 0.96, -1, y0, y1, 10, 0.50, GLASS)
        _windows_a(m, -hl * 0.84, hl * 0.84, hw * 0.96, 1, y0, y1, 10, 0.50, GLASS)

    # Three iconic Skopje-2014 ribbed glass-and-steel domes on windowed drums
    r_big = min(W, L) * 0.20
    r_sm = min(W, L) * 0.105
    for n, a, r, dh, hh, k in (
        (0.0, 0.0, r_big, 3.4, 6.4, 14),
        (-W * 0.27, L * 0.06, r_sm, 2.0, 3.8, 10),
        (W * 0.27, L * 0.06, r_sm, 2.0, 3.8, 10),
    ):
        m.prism(m.ngon(n, a, r, k, math.pi / k), 20.8, 20.8 + dh, CREAM, top=False)
        m.prism(m.ngon(n, a, r * 1.04, k, math.pi / k), 20.8 + dh - 0.5, 20.8 + dh, STONE, top=False)
        _ribbed_dome(m, n, a, 20.8 + dh, r * 1.02, hh, GLASS_DOME, STEEL, k=k, rings=4, lantern=(r == r_big))


def _government(m, L, W):
    """Government House (Vlada na RSM): Petar Mulichkovski's staggered cluster of 6+
    independent cube pavilions linked by recessed vestibule bridges on a shared podium,
    each wrapped in white neoclassical colonnades, cornices, balustrades, and pediments."""
    # Scale factors normalized to the real OSM 41-vertex footprint (L~120.7, W~79.1)
    sn_s, sa_s = W / 79.1, L / 120.7

    def _pavilion(n0, n1, a0, a1, h_main, pediment_side=None, attic=True):
        n0, n1, a0, a1 = n0 * sn_s, n1 * sn_s, a0 * sa_s, a1 * sa_s
        # Stone plinth + main white neoclassical cube volume
        m.rect(n0 - 0.5, n1 + 0.5, a0 - 0.5, a1 + 0.5, -0.4, 2.2, TRAVERTINE)
        m.rect(n0, n1, a0, a1, 2.2, h_main, WHITE)
        # Projecting classical entablature cornice + balustraded parapet
        m.rect(n0 - 0.7, n1 + 0.7, a0 - 0.7, a1 + 0.7, h_main - 0.3, h_main + 0.65, CREAM)
        m.rect(n0 - 0.3, n1 + 0.3, a0 - 0.3, a1 + 0.3, h_main + 0.65, h_main + 1.55, PURE_WHITE, top=False)
        if attic:
            pw, pl = (n1 - n0) * 0.28, (a1 - a0) * 0.28
            m.rect(n0 + pw, n1 - pw, a0 + pl, a1 - pl, h_main + 0.65, h_main + 2.8, CONCRETE_LIGHT)
        # Engaged classical pilasters on all 4 facades (square pilasters keep tris lean across 7 cubes)
        for i in range(4):
            t_n = n0 + 1.4 + (n1 - n0 - 2.8) * i / 3
            t_a = a0 + 1.4 + (a1 - a0 - 2.8) * i / 3
            m.rect(t_n - 0.35, t_n + 0.35, a0 - 0.42, a0, 2.2, h_main - 0.3, PURE_WHITE, top=False)
            m.rect(t_n - 0.35, t_n + 0.35, a1, a1 + 0.42, 2.2, h_main - 0.3, PURE_WHITE, top=False)
            m.rect(n0 - 0.42, n0, t_a - 0.35, t_a + 0.35, 2.2, h_main - 0.3, PURE_WHITE, top=False)
            m.rect(n1, n1 + 0.42, t_a - 0.35, t_a + 0.35, 2.2, h_main - 0.3, PURE_WHITE, top=False)
        # Rhythmic tall windows across each floor of the pavilion
        floors = max(2, int((h_main - 3.5) / 4.8))
        for f in range(floors):
            y0 = 3.8 + f * 4.5
            y1 = min(h_main - 1.0, y0 + 2.7)
            _windows_n(m, n0 + 2.0, n1 - 2.0, a0, -1, y0, y1, 3, 0.54, GLASS)
            _windows_n(m, n0 + 2.0, n1 - 2.0, a1, 1, y0, y1, 3, 0.54, GLASS)
            _windows_a(m, a0 + 2.0, a1 - 2.0, n0, -1, y0, y1, 3, 0.54, GLASS)
            _windows_a(m, a0 + 2.0, a1 - 2.0, n1, 1, y0, y1, 3, 0.54, GLASS)
        # Classical triangular pediment on primary street/river-facing facades
        if pediment_side == "+n":
            m.gable(n1 - 1.5, n1 + 1.1, a0 + 2.0, a1 - 2.0, h_main + 0.65, 3.2, STONE, PURE_WHITE, along_a=False)
        elif pediment_side == "-n":
            m.gable(n0 - 1.1, n0 + 1.5, a0 + 2.0, a1 - 2.0, h_main + 0.65, 3.2, STONE, PURE_WHITE, along_a=False)
        elif pediment_side == "-a":
            m.gable(n0 + 2.0, n1 - 2.0, a0 - 1.1, a0 + 1.5, h_main + 0.65, 3.0, STONE, PURE_WHITE, along_a=True)
        elif pediment_side == "+a":
            m.gable(n0 + 2.0, n1 - 2.0, a1 - 1.5, a1 + 1.1, h_main + 0.65, 3.0, STONE, PURE_WHITE, along_a=True)

    # Recessed 2-story vestibule/foyer bridges connecting the pavilions into one superstructure
    connectors = [
        (-18.0, 12.0, -38.0, -10.0, 9.2),
        (-20.0, 18.0, -12.0, 26.0, 9.2),
        (-12.0, 20.0, 22.0, 42.0, 9.2),
    ]
    for n0, n1, a0, a1, ch in connectors:
        m.rect(n0 * sn_s, n1 * sn_s, a0 * sa_s, a1 * sa_s, -0.4, 2.2, STONE_DARK)
        m.rect(n0 * sn_s, n1 * sn_s, a0 * sa_s, a1 * sa_s, 2.2, ch, GLASS_DARK)
        m.rect(n0 * sn_s, n1 * sn_s, a0 * sa_s, a1 * sa_s, ch, ch + 0.8, CREAM)

    # 7 distinct staggered cube pavilions directly matching OSM way 32855407's 41-vertex polygon
    _pavilion(-23.8, -0.8, -60.0, -37.4, 16.0, pediment_side="-a", attic=False)   # Far-West wing
    _pavilion(-39.2, -18.2, -19.6, 3.8, 17.5, pediment_side="-n", attic=False)    # North-West cube
    _pavilion(-17.4, 12.2, -34.0, -10.6, 22.8, pediment_side="+n", attic=True)    # Central-West tall core
    _pavilion(2.2, 26.2, -3.6, 19.0, 22.0, pediment_side="+n", attic=True)        # Central-South grand portico cube
    _pavilion(-25.4, -4.4, 8.2, 31.8, 19.5, pediment_side="-n", attic=True)       # North-East cube
    _pavilion(17.4, 39.2, 24.2, 45.8, 17.5, pediment_side="+n", attic=False)      # South-East cube
    _pavilion(-10.8, 11.4, 38.0, 60.0, 16.0, pediment_side="+a", attic=False)     # Far-East wing


def _post(m, L, W):
    """Central Post Office (Glavna Pošta, Janko Konstantinov, 1974-81):
    World-famous Brutalist masterpiece with flared concrete lotus petals blooming around
    the ribbed circular counter hall, sculptural buttresses, and cylindrical telecom cores."""
    hw, hl = W * 0.47, L * 0.47
    # Heavy brutalist concrete plinth
    m.rect(-hw, hw, -hl, hl, -0.4, 2.6, CONCRETE_DARK)
    # Flanking cantilevered brutalist wings
    m.rect(-hw * 0.96, -W * 0.22, -hl * 0.86, hl * 0.86, 2.6, 15.8, CONCRETE)
    m.rect(W * 0.22, hw * 0.96, -hl * 0.86, hl * 0.86, 2.6, 15.8, CONCRETE)
    # Rear brutalist administrative slab
    m.rect(-W * 0.36, W * 0.36, hl * 0.30, hl * 0.92, 2.6, 18.6, CONCRETE_LIGHT)
    # Cantilevered roof cornices on wings
    m.rect(-hw * 0.98, -W * 0.20, -hl * 0.88, hl * 0.88, 15.8, 16.6, CONCRETE_DARK)
    m.rect(W * 0.20, hw * 0.98, -hl * 0.88, hl * 0.88, 15.8, 16.6, CONCRETE_DARK)

    # Central cylindrical Counter Hall with ribbed concrete shell dome
    cn, ca = 0.0, -L * 0.05
    radius = min(W, L) * 0.23
    m.prism(m.ngon(cn, ca, radius, 16, math.pi / 16), 2.6, 13.8, CONCRETE_LIGHT, top=False)
    m.prism(m.ngon(cn, ca, radius * 1.05, 16, math.pi / 16), 13.4, 14.3, CONCRETE_DARK, top=False)
    m.dome(cn, ca, 14.3, radius * 1.02, 5.2, LEAD, k=16, rings=4)

    # 8 iconic flared/angled concrete LOTUS PETALS blooming outward and upward
    r_in = radius * 0.78
    r_out = min(W, L) * 0.44
    for i in range(8):
        ang = i * math.pi / 4 + math.pi / 8
        c_, s_ = math.cos(ang), math.sin(ang)
        t_n, t_a = -s_, c_
        w_in = radius * 0.26
        w_out = radius * 0.42
        # Petal slopes UPWARD from y=13.6 at inner ring to y=19.4 at outer tip (like an open lotus!)
        b_pts = [
            (cn + c_ * r_in - t_n * w_in, ca + s_ * r_in - t_a * w_in, 13.0),
            (cn + c_ * r_out - t_n * w_out, ca + s_ * r_out - t_a * w_out, 17.6),
            (cn + c_ * r_out + t_n * w_out, ca + s_ * r_out + t_a * w_out, 17.6),
            (cn + c_ * r_in + t_n * w_in, ca + s_ * r_in + t_a * w_in, 13.0),
        ]
        t_pts = [
            (cn + c_ * r_in - t_n * w_in, ca + s_ * r_in - t_a * w_in, 14.8),
            (cn + c_ * (r_out + 1.0) - t_n * (w_out * 0.85), ca + s_ * (r_out + 1.0) - t_a * (w_out * 0.85), 19.6),
            (cn + c_ * (r_out + 1.0) + t_n * (w_out * 0.85), ca + s_ * (r_out + 1.0) + t_a * (w_out * 0.85), 19.6),
            (cn + c_ * r_in + t_n * w_in, ca + s_ * r_in + t_a * w_in, 14.8),
        ]
        _sloped_slab(m, b_pts, t_pts, CONCRETE_LIGHT)
        # Expressive flying buttress leg supporting each petal
        _bar(m, (cn + c_ * (r_out * 0.82), ca + s_ * (r_out * 0.82), 2.6),
             (cn + c_ * (r_out * 0.72), ca + s_ * (r_out * 0.72), 16.5), 1.1, CONCRETE_DARK)

    # 4 sculptural cylindrical service / telecom stair towers
    for tn, ta, th in ((-W * 0.32, L * 0.24, 23.8), (W * 0.32, L * 0.24, 23.8),
                       (-W * 0.32, -L * 0.42, 20.5), (W * 0.32, -L * 0.42, 20.5)):
        m.prism(m.ngon(tn, ta, 2.9, 10), 2.6, th, CONCRETE_DARK)
        m.prism(m.ngon(tn, ta, 3.15, 10), th - 1.2, th - 0.5, CONCRETE_LIGHT)

    # Deep brutalist strip & porthole-rhythm windows on the outer wings
    for y0, y1 in ((5.0, 7.2), (9.2, 11.4), (13.0, 14.8)):
        _windows_a(m, -hl * 0.78, hl * 0.78, -hw * 0.96, -1, y0, y1, 7, 0.55, GLASS_DARK)
        _windows_a(m, -hl * 0.78, hl * 0.78, hw * 0.96, 1, y0, y1, 7, 0.55, GLASS_DARK)


# ----------------------------------------------------------------- 2. NEW SKOPJE LANDMARKS

def _stadium(m, L, W):
    """National Arena Toše Proeski (UEFA Cat 4): oval concrete/stone/glass bowl,
    tiered seating, sweeping cantilevered white steel roof canopy, and rim floodlights."""
    # Oval radii matching OSM outer (L~228, W~183) and inner pitch opening
    rx_out, rz_out = W * 0.49, L * 0.49
    rx_mid, rz_mid = W * 0.37, L * 0.38
    rx_in, rz_in = W * 0.29, L * 0.32
    n = 32

    def _ring(rx, rz, y):
        return [(rx * math.cos(2 * math.pi * i / n), rz * math.sin(2 * math.pi * i / n), y) for i in range(n)]

    # Outer architectural facade (stone & glass bands)
    r_bot = _ring(rx_out, rz_out, -0.5)
    r_mid = _ring(rx_out * 1.01, rz_out * 1.01, 11.0)
    r_top = _ring(rx_out * 1.02, rz_out * 1.02, 20.5)
    r_gl0 = _ring(rx_out * 1.015, rz_out * 1.015, 11.2)
    r_gl1 = _ring(rx_out * 1.02, rz_out * 1.02, 17.8)
    for i in range(n):
        j = (i + 1) % n
        ang = 2 * math.pi * (i + 0.5) / n
        out = (math.cos(ang), math.sin(ang), 0.0)
        m.quad(r_bot[i], r_bot[j], r_mid[j], r_mid[i], TRAVERTINE, out)
        m.quad(r_mid[i], r_mid[j], r_top[j], r_top[i], WHITE, out)
        # Illuminated glass band on upper concourse
        m.quad(r_gl0[i], r_gl0[j], r_gl1[j], r_gl1[i], GLASS, out)
        # Vertical structural ribs along outer facade
        if i % 2 == 0:
            ca_, sa_ = math.cos(2 * math.pi * i / n), math.sin(2 * math.pi * i / n)
            _bar(m, (rx_out * 1.02 * ca_, rz_out * 1.02 * sa_, -0.5),
                 (rx_out * 1.03 * ca_, rz_out * 1.03 * sa_, 22.8), 1.3, CONCRETE_LIGHT)

    # Interior tiered seating bowl (2 tiers sloping down toward the pitch)
    s_top = _ring(rx_out * 0.96, rz_out * 0.96, 19.5)
    s_mid = _ring(rx_mid, rz_mid, 10.5)
    s_bot = _ring(rx_in, rz_in, 1.8)
    s_fld = _ring(rx_in, rz_in, -0.4)
    for i in range(n):
        j = (i + 1) % n
        ang = 2 * math.pi * (i + 0.5) / n
        inn = (-math.cos(ang), -math.sin(ang), 0.6)
        m.quad(s_top[j], s_top[i], s_mid[i], s_mid[j], (164, 72, 68), inn)     # upper red/terracotta seats
        m.quad(s_mid[j], s_mid[i], s_bot[i], s_bot[j], (196, 174, 88), inn)    # lower gold/ochre seats
        m.quad(s_bot[j], s_bot[i], s_fld[i], s_fld[j], CONCRETE_DARK, (-math.cos(ang), -math.sin(ang), 0.0))

    # Sweeping cantilevered white stadium roof canopy (higher on N/S main stands, dipping slightly on curves)
    def _roof_y(i, inner=False):
        ang = 2 * math.pi * i / n
        wave = 3.2 * (math.sin(ang) ** 2)   # peaks along the long stands
        return (24.5 if inner else 22.2) + wave

    rf_out = [(rx_out * 1.03 * math.cos(2 * math.pi * i / n), rz_out * 1.03 * math.sin(2 * math.pi * i / n), _roof_y(i, False)) for i in range(n)]
    rf_in = [(rx_mid * 0.86 * math.cos(2 * math.pi * i / n), rz_mid * 0.86 * math.sin(2 * math.pi * i / n), _roof_y(i, True)) for i in range(n)]
    rf_in_b = [(p[0], p[1], p[2] - 1.1) for p in rf_in]
    rf_out_b = [(p[0], p[1], p[2] - 1.1) for p in rf_out]
    for i in range(n):
        j = (i + 1) % n
        m.quad(rf_out[i], rf_out[j], rf_in[j], rf_in[i], PURE_WHITE, (0, 0, 1))
        m.quad(rf_in_b[i], rf_in_b[j], rf_out_b[j], rf_out_b[i], STEEL, (0, 0, -1))
        # Inner rim fascia + integrated LED floodlight housings
        ang = 2 * math.pi * (i + 0.5) / n
        col_rim = (242, 240, 210) if i % 4 == 0 else STEEL_DARK
        m.quad(rf_in[j], rf_in[i], rf_in_b[i], rf_in_b[j], col_rim, (-math.cos(ang), -math.sin(ang), 0.0))
        m.quad(rf_out[i], rf_out[j], rf_out_b[j], rf_out_b[i], STEEL, (math.cos(ang), math.sin(ang), 0.0))


def _arch_museum(m, L, W):
    """Archaeological Museum of Macedonia: monumental riverside neoclassical palace with
    grand white Ionic colonnade, triangular pediment, central green-grey dome, and stepped podium."""
    hw, hl = W * 0.48, L * 0.48
    # Grand riverside podium & steps
    m.rect(-hw, hw, -hl, hl, -0.4, 2.2, STONE)
    m.rect(-hw * 0.94, hw * 0.94, -hl * 0.90, hl * 0.90, 2.2, 14.5, CREAM)
    m.rect(-hw * 0.98, hw * 0.98, -hl * 0.94, hl * 0.94, 14.5, 15.5, WHITE)     # entablature
    # Attic balustrade
    m.rect(-hw * 0.92, hw * 0.92, -hl * 0.88, hl * 0.88, 15.5, 16.8, CREAM, top=False)

    # Monumental front colonnade (faces South-West / Vardar, +N side)
    ncol = max(6, min(10, int(L / 3.8)))
    _colonnade(m, -hl * 0.86, hl * 0.86, hw * 0.94 + 1.1, 2.2, 14.5, ncol, 0.50, PURE_WHITE, STONE, along_n=False)
    # Central projecting pediment on riverside facade
    m.gable(hw * 0.86, hw * 0.94 + 1.7, -hl * 0.45, hl * 0.45, 15.5, 3.8, STONE, PURE_WHITE, along_a=False)
    # Rear colonnade & windows on all four facades
    _windows_a(m, -hl * 0.82, hl * 0.82, -hw * 0.94, -1, 4.2, 12.2, 7, 0.50, GLASS)
    _windows_a(m, -hl * 0.82, hl * 0.82, hw * 0.94, 1, 4.2, 12.2, 7, 0.50, GLASS)
    for y0, y1 in ((4.0, 7.6), (9.0, 12.6)):
        _windows_n(m, -hw * 0.80, hw * 0.80, -hl * 0.90, -1, y0, y1, 5, 0.46, GLASS)
        _windows_n(m, -hw * 0.80, hw * 0.80, hl * 0.90, 1, y0, y1, 5, 0.46, GLASS)

    # Prominent central dome on octagonal/circular drum
    r_d = min(W, L) * 0.24
    m.prism(m.ngon(0, 0, r_d, 12, math.pi / 12), 15.5, 19.2, WHITE, top=False)
    m.prism(m.ngon(0, 0, r_d * 1.06, 12, math.pi / 12), 18.8, 19.3, STONE, top=False)
    m.dome(0, 0, 19.3, r_d * 1.03, r_d * 0.85, COPPER, k=12, rings=4)
    # Rooftop flagpole
    _bar(m, (0, 0, 19.3 + r_d * 0.85), (0, 0, 19.3 + r_d * 0.85 + 4.5), 0.14, STEEL)


def _mnt(m, L, W):
    """Macedonian National Theatre (MNT): cream/white Baroque-neoclassical theatre with
    columned portico, arched foyer bays, mansard roof, central cupola, and corner pavilions."""
    hw, hl = W * 0.47, L * 0.47
    m.rect(-hw, hw, -hl, hl, -0.4, 2.0, STONE)
    m.rect(-hw * 0.94, hw * 0.94, -hl * 0.92, hl * 0.92, 2.0, 14.8, CREAM)
    m.rect(-hw * 0.98, hw * 0.98, -hl * 0.96, hl * 0.96, 14.8, 15.8, WHITE)
    # Stepped mansard roof
    m.hip(-hw * 0.95, hw * 0.95, -hl * 0.93, hl * 0.93, 15.8, 4.6, ROOF)
    # Raised central stage fly-tower & baroque cupola
    r_d = min(W, L) * 0.20
    m.rect(-hw * 0.36, hw * 0.36, -hl * 0.38, hl * 0.38, 15.8, 21.0, WHITE)
    m.dome(0, 0, 21.0, r_d, 3.4, COPPER, k=12, rings=3)
    # Corner pavilions
    for sn in (-1, 1):
        for sa in (-1, 1):
            cn, ca = sn * hw * 0.80, sa * hl * 0.78
            m.rect(cn - 3.2, cn + 3.2, ca - 3.2, ca + 3.2, 15.8, 18.6, WHITE)
            m.hip(cn - 3.4, cn + 3.4, ca - 3.4, ca + 3.4, 18.6, 2.2, ROOF)
    # Front portico colonnade (along N, facing -A / Vardar)
    _colonnade(m, -hw * 0.48, hw * 0.48, -hl * 0.92 - 1.4, 2.0, 14.8, 6, 0.48, PURE_WHITE, STONE, along_n=True)
    m.gable(-hw * 0.50, hw * 0.50, -hl * 0.92 - 1.8, -hl * 0.75, 15.8, 3.6, STONE, PURE_WHITE, along_a=True)
    # Tall arched-rhythm foyer windows on all four facades
    for y0, y1 in ((3.8, 8.0), (9.4, 13.4)):
        _windows_n(m, -hw * 0.82, hw * 0.82, -hl * 0.92, -1, y0, y1, 8, 0.46, GLASS)
        _windows_n(m, -hw * 0.82, hw * 0.82, hl * 0.92, 1, y0, y1, 8, 0.46, GLASS)
        _windows_a(m, -hl * 0.78, hl * 0.78, -hw * 0.94, -1, y0, y1, 5, 0.46, GLASS)
        _windows_a(m, -hl * 0.78, hl * 0.78, hw * 0.94, 1, y0, y1, 5, 0.46, GLASS)


def _struggle_museum(m, L, W):
    """Museum of the Macedonian Struggle: colonnaded riverside neoclassical hall crowned
    with its signature large ribbed glass-and-steel cupola."""
    hw, hl = W * 0.47, L * 0.47
    m.rect(-hw, hw, -hl, hl, -0.4, 1.8, STONE)
    m.rect(-hw * 0.94, hw * 0.94, -hl * 0.92, hl * 0.92, 1.8, 13.6, TRAVERTINE)
    m.rect(-hw * 0.98, hw * 0.98, -hl * 0.96, hl * 0.96, 13.6, 14.5, WHITE)
    # Colonnade along the long riverside front (-A)
    ncol = max(6, min(12, int(W / 5.5)))
    _colonnade(m, -hw * 0.86, hw * 0.86, -hl * 0.92 - 1.0, 1.8, 13.6, ncol, 0.44, PURE_WHITE, STONE, along_n=True)
    for y0, y1 in ((3.6, 7.2), (8.6, 12.2)):
        _windows_n(m, -hw * 0.82, hw * 0.82, -hl * 0.92, -1, y0, y1, 9, 0.48, GLASS)
        _windows_n(m, -hw * 0.82, hw * 0.82, hl * 0.92, 1, y0, y1, 9, 0.48, GLASS)
        _windows_a(m, -hl * 0.76, hl * 0.76, -hw * 0.94, -1, y0, y1, 4, 0.48, GLASS)
        _windows_a(m, -hl * 0.76, hl * 0.76, hw * 0.94, 1, y0, y1, 4, 0.48, GLASS)
    # Iconic central glass-and-steel dome
    r_d = min(W, L) * 0.34
    m.prism(m.ngon(0, 0, r_d, 12, math.pi / 12), 14.5, 16.8, CREAM, top=False)
    _ribbed_dome(m, 0, 0, 16.8, r_d * 1.02, 6.2, GLASS_DOME, STEEL, k=12, rings=4, lantern=True)


def _old_station(m, L, W):
    """Museum of the City of Skopje (Old Railway Station, 1938):
    Travertine interwar modernist station with preserved west wing, colonnaded loggia,
    jagged sheared east wing from the 1963 earthquake, and the famous clock frozen at 5:17."""
    hw, hl = W * 0.46, L * 0.46
    # Preserved western and central sections (-hl to +hl*0.42)
    a_break = hl * 0.42
    m.rect(-hw, hw, -hl, a_break, -0.4, 1.6, STONE_DARK)
    m.rect(-hw * 0.96, hw * 0.96, -hl * 0.96, a_break, 1.6, 12.4, TRAVERTINE)
    m.rect(-hw * 0.98, hw * 0.98, -hl * 0.98, a_break, 12.4, 13.2, STONE)

    # Central elevated facade block with the iconic 5:17 clock (on the -N north face)
    m.rect(-hw * 0.98, -hw * 0.30, -hl * 0.16, hl * 0.28, 1.6, 14.2, CREAM)
    # Front arched/colonnaded loggia pillars along -N face
    _colonnade(m, -hl * 0.88, a_break - 1.5, -hw * 0.96 - 0.8, 1.6, 6.8, 9, 0.42, TRAVERTINE, STONE, along_n=False)
    # Upper floor rhythmic windows on preserved walls
    _windows_a(m, -hl * 0.88, a_break - 2.0, -hw * 0.96, -1, 7.6, 11.2, 8, 0.54, GLASS_DARK)
    _windows_a(m, -hl * 0.88, a_break - 2.0, hw * 0.96, 1, 4.0, 10.8, 8, 0.54, GLASS_DARK)
    _windows_n(m, -hw * 0.80, hw * 0.80, -hl * 0.96, -1, 4.0, 10.8, 5, 0.48, GLASS_DARK)

    # Iconic 1963 earthquake clock face frozen at 5:17 on the north central facade (-N)
    cn_c, ca_c, cy_c = -hw * 0.99 - 0.12, hl * 0.06, 11.0
    r_clk = 1.65
    # Circular white clock dial + dark bronze rim
    pts_rim = [(cn_c, ca_c + r_clk * math.cos(2 * math.pi * i / 12), cy_c + r_clk * math.sin(2 * math.pi * i / 12)) for i in range(12)]
    pts_in = [(cn_c - 0.06, ca_c + (r_clk - 0.16) * math.cos(2 * math.pi * i / 12), cy_c + (r_clk - 0.16) * math.sin(2 * math.pi * i / 12)) for i in range(12)]
    for i in range(1, 11):
        m.tri(pts_rim[0], pts_rim[i], pts_rim[i + 1], (42, 42, 46), (-1, 0, 0))
        m.tri(pts_in[0], pts_in[i], pts_in[i + 1], PURE_WHITE, (-1, 0, 0))
    # Hour hand (~5:17 -> ~158 deg clockwise from 12) & minute hand (17 min -> ~102 deg)
    for ang_deg, length, w in ((158.0, r_clk * 0.58, 0.14), (102.0, r_clk * 0.82, 0.10)):
        rad = math.radians(ang_deg)
        da, dy = math.sin(rad) * length, math.cos(rad) * length
        _bar(m, (cn_c - 0.10, ca_c, cy_c), (cn_c - 0.10, ca_c + da, cy_c + dy), w, (28, 28, 32))

    # Dramatic jagged sheared eastern ruin (+A end, from a_break to +hl*0.92)
    m.rect(-hw * 0.96, hw * 0.96, a_break, hl * 0.92, -0.4, 2.2, STONE_DARK)    # rubble plinth
    # Stepped/jagged broken wall fragments preserving the 1963 earthquake amputation
    ruin_steps = [
        (-hw * 0.95, -hw * 0.20, a_break, a_break + hl * 0.24, 10.2),
        (-hw * 0.20, hw * 0.45, a_break, a_break + hl * 0.18, 7.6),
        (hw * 0.45, hw * 0.95, a_break, a_break + hl * 0.28, 9.4),
        (-hw * 0.88, -hw * 0.35, a_break + hl * 0.24, a_break + hl * 0.42, 5.4),
        (hw * 0.30, hw * 0.88, a_break + hl * 0.28, a_break + hl * 0.44, 4.8),
    ]
    for n0, n1, a0, a1, yh in ruin_steps:
        m.rect(n0, n1, a0, a1, 2.2, yh, CONCRETE)
    # Jagged diagonal shear slab on the break face
    _sloped_slab(m,
                 [(-hw * 0.92, a_break, 6.0), (hw * 0.92, a_break, 4.0),
                  (hw * 0.92, a_break + 3.5, 2.2), (-hw * 0.92, a_break + 4.5, 2.2)],
                 [(-hw * 0.92, a_break, 12.2), (hw * 0.92, a_break, 9.2),
                  (hw * 0.92, a_break + 3.5, 5.4), (-hw * 0.92, a_break + 4.5, 7.8)],
                 CONCRETE_DARK)


def _opera(m, L, W):
    """National Opera and Ballet (MOB, Biro 71, 1972-80):
    Sculptural white brutalist 'artificial topography' of soaring folded angular concrete
    roof shells rising out of a vast terraced white marble public plaza."""
    hw, hl = W * 0.47, L * 0.47
    # Vast terraced white marble podium / plaza steps
    m.rect(-hw, hw, -hl, hl, -0.4, 2.0, WHITE)
    m.rect(-hw * 0.92, hw * 0.92, -hl * 0.90, hl * 0.90, 2.0, 4.2, PURE_WHITE)
    # Recessed dark glazed foyer level beneath the cantilevered white shells
    m.rect(-hw * 0.80, hw * 0.80, -hl * 0.78, hl * 0.78, 4.2, 10.5, GLASS_DARK)

    # Signature Biro 71 folded origami white concrete roof shells (cascading peaks)
    shells = [
        # Main auditorium soaring central shell
        (-hw * 0.48, hw * 0.32, -hl * 0.62, hl * 0.62, 10.0, 23.5, 14.5, 11.0),
        # North dramatic angular wing
        (-hw * 0.92, -hw * 0.36, -hl * 0.78, hl * 0.55, 8.0, 17.5, 19.2, 10.5),
        # South sweeping cascade toward plaza
        (hw * 0.22, hw * 0.90, -hl * 0.70, hl * 0.72, 14.0, 19.8, 11.2, 7.5),
        # Stage fly-tower sculptural prism
        (-hw * 0.30, hw * 0.28, hl * 0.22, hl * 0.82, 15.0, 24.0, 22.5, 16.0),
    ]
    for n0, n1, a0, a1, y_a, y_b, y_c, y_d in shells:
        b_pts = [(n0, a0, 4.2), (n1, a0, 4.2), (n1, a1, 4.2), (n0, a1, 4.2)]
        t_pts = [(n0, a0, y_a), (n1, a0, y_b), (n1, a1, y_c), (n0, a1, y_d)]
        _sloped_slab(m, b_pts, t_pts, PURE_WHITE)


def _philharmonic(m, L, W):
    """Macedonian Philharmonic: contemporary faceted white acoustic shell and sweeping
    canted glass curtain-wall concert hall beside the Opera."""
    hw, hl = W * 0.46, L * 0.46
    m.rect(-hw, hw, -hl, hl, -0.4, 1.8, STONE_DARK)
    # Canted glass lower foyer
    _frustum(m, 0, 0, min(hw, hl) * 0.92, min(hw, hl) * 0.84, 1.8, 10.5, GLASS, k=10, top=False)
    # Sculptural white organic-faceted upper acoustic shell cantilevered over the foyer
    _frustum(m, 0, 0, min(hw, hl) * 0.84, min(hw, hl) * 0.98, 10.5, 16.5, PURE_WHITE, k=10, top=False)
    m.dome(0, 0, 16.5, min(hw, hl) * 0.98, 4.2, WHITE, k=10, rings=3)
    # Dramatic diagonal white structural fins around the glass atrium
    r0, r1 = min(hw, hl) * 0.95, min(hw, hl) * 0.86
    for i in range(10):
        ang0 = 2 * math.pi * i / 10
        ang1 = ang0 + 0.28
        _bar(m, (r0 * math.cos(ang0), r0 * math.sin(ang0), 1.8),
             (r1 * math.cos(ang1), r1 * math.sin(ang1), 12.0), 0.55, PURE_WHITE)


def _hammam(m, L, W, chifte=False):
    """Daut Pasha Hammam (1489) & Chifte Hammam (15th c.) in Skopje's Old Bazaar:
    Warm Ottoman cloisonné stone-and-brick masonry crowned by iconic clusters of lead domes."""
    hw, hl = W * 0.48, L * 0.48
    eave = 5.4 if not chifte else 5.0
    # Warm stone & brick banded walls
    m.rect(-hw, hw, -hl, hl, -0.4, eave * 0.45, STONE)
    m.rect(-hw * 0.99, hw * 0.99, -hl * 0.99, hl * 0.99, eave * 0.45, eave * 0.58, BRICK, top=False)
    m.rect(-hw, hw, -hl, hl, eave * 0.58, eave, TRAVERTINE)
    m.rect(-hw - 0.25, hw + 0.25, -hl - 0.25, hl + 0.25, eave, eave + 0.45, STONE_DARK)

    # Cluster of Ottoman lead domes of varying sizes (2 big entrance domes + smaller bath domes)
    if not chifte:
        # Daut Pasha: 2 large twin domes + 11 smaller domes across the rectangular plan
        big_r = min(W, L) * 0.22
        for sn in (-1, 1):
            cn, ca = sn * hw * 0.46, -hl * 0.48
            m.prism(m.ngon(cn, ca, big_r, 8, math.pi / 8), eave + 0.4, eave + 1.8, TRAVERTINE, top=False)
            m.dome(cn, ca, eave + 1.8, big_r * 1.04, big_r * 0.78, LEAD, k=10, rings=3)
        # Grid of 3x3 smaller bath domes behind them
        sm_r = min(W, L) * 0.125
        for ix in (-1, 0, 1):
            for iy in range(3):
                cn = ix * hw * 0.58
                ca = -hl * 0.02 + iy * hl * 0.34
                m.prism(m.ngon(cn, ca, sm_r, 8, math.pi / 8), eave + 0.4, eave + 1.1, STONE, top=False)
                m.dome(cn, ca, eave + 1.1, sm_r * 1.04, sm_r * 0.75, LEAD, k=8, rings=2)
    else:
        # Chifte Hammam: long double-bath plan with twin large domes + rows of small domes
        big_r = min(W, L) * 0.34
        for sn in (-0.52, 0.52):
            cn = sn * hw
            m.prism(m.ngon(cn, 0, big_r, 8, math.pi / 8), eave + 0.4, eave + 1.6, TRAVERTINE, top=False)
            m.dome(cn, 0, eave + 1.6, big_r * 1.04, big_r * 0.75, LEAD, k=10, rings=3)
        sm_r = min(W, L) * 0.20
        for sn in (-0.82, -0.18, 0.18, 0.82):
            for sa in (-0.36, 0.36):
                m.dome(sn * hw, sa * hl, eave + 0.45, sm_r, sm_r * 0.72, LEAD, k=8, rings=2)


def _boris_arena(m, L, W):
    """Boris Trajkovski Sports Centre: Skopje's main indoor arena with a sweeping
    barrel-vaulted silver/blue roof, exposed steel rib arches, and glazed end walls."""
    hw, hl = W * 0.48, L * 0.48
    eave = 11.5
    # Concrete & glazed base hall
    m.rect(-hw, hw, -hl, hl, -0.4, 3.5, CONCRETE)
    m.rect(-hw * 0.96, hw * 0.96, -hl * 0.96, hl * 0.96, 3.5, eave, CONCRETE_LIGHT, top=False)
    # Long glazed concourse ribbons
    _windows_a(m, -hl * 0.88, hl * 0.88, -hw * 0.96, -1, 4.2, 9.8, 12, 0.72, GLASS)
    _windows_a(m, -hl * 0.88, hl * 0.88, hw * 0.96, 1, 4.2, 9.8, 12, 0.72, GLASS)
    # Shallow sweeping arched silver/blue metal roof along the long axis (~8.5 m rise, ~20.5 m peak)
    along_a = L >= W
    rise = 8.5
    k_arch = 10
    span_h = (hw if along_a else hl) * 1.02
    end_h = (hl if along_a else hw) * 1.02
    pts = [(-span_h * math.cos(math.pi * i / k_arch), eave + rise * math.sin(math.pi * i / k_arch)) for i in range(k_arch + 1)]
    for i in range(k_arch):
        (u0, y0), (u1, y1) = pts[i], pts[i + 1]
        mo = math.pi * (i + 0.5) / k_arch
        if along_a:
            m.quad((u0, -end_h, y0), (u1, -end_h, y1), (u1, end_h, y1), (u0, end_h, y0),
                   (152, 168, 182), (-math.cos(mo), 0, math.sin(mo)))
            m.tri((0, -end_h, eave), (u0, -end_h, y0), (u1, -end_h, y1), GLASS, (0, -1, 0))
            m.tri((0, end_h, eave), (u0, end_h, y0), (u1, end_h, y1), GLASS, (0, 1, 0))
        else:
            m.quad((-end_h, u0, y0), (-end_h, u1, y1), (end_h, u1, y1), (end_h, u0, y0),
                   (152, 168, 182), (0, -math.cos(mo), math.sin(mo)))
            m.tri((-end_h, 0, eave), (-end_h, u0, y0), (-end_h, u1, y1), GLASS, (-1, 0, 0))
            m.tri((end_h, 0, eave), (end_h, u0, y0), (end_h, u1, y1), GLASS, (1, 0, 0))
    # Exposed external steel arch ribs spanning over the shallow arched roof
    for i in range(7):
        pos_along = -end_h * 0.88 + end_h * 1.76 * i / 6
        for j in range(k_arch):
            (u0, y0), (u1, y1) = pts[j], pts[j + 1]
            if along_a:
                p0, p1 = (u0, pos_along, y0 + 0.35), (u1, pos_along, y1 + 0.35)
            else:
                p0, p1 = (pos_along, u0, y0 + 0.35), (pos_along, u1, y1 + 0.35)
            _bar(m, p0, p1, 0.65, STEEL_DARK)


def _universal_hall(m, L, W):
    """Universal Hall (Univerzalna Sala): beloved Skopje 16-sided circular concert drum
    with vertical facade fins, pleated conical dome roof, and entrance canopy."""
    r = min(L, W) * 0.45
    # Circular plinth & 16-sided auditorium drum
    m.prism(m.ngon(0, 0, r * 1.05, 16), -0.4, 1.4, STONE_DARK)
    m.prism(m.ngon(0, 0, r * 0.94, 16), 1.4, 10.6, CONCRETE_LIGHT, top=False)
    # Glazed foyer band at lower level
    m.prism(m.ngon(0, 0, r * 0.96, 16), 1.6, 5.2, GLASS, top=False)
    # 16 vertical white concrete ribs around the drum
    for i in range(16):
        ang = 2 * math.pi * i / 16
        _bar(m, (r * 0.98 * math.cos(ang), r * 0.98 * math.sin(ang), 1.4),
             (r * 1.00 * math.cos(ang), r * 1.00 * math.sin(ang), 11.4), 0.55, PURE_WHITE)
    # Projecting cornice ring + low pleated dome roof
    m.prism(m.ngon(0, 0, r * 1.06, 16), 10.6, 11.5, WHITE, top=False)
    m.dome(0, 0, 11.5, r * 1.04, 4.6, (140, 148, 156), k=16, rings=3)
    # Entrance foyer canopy on the -A front
    m.rect(-r * 0.48, r * 0.48, -r * 1.15, -r * 0.72, 4.8, 5.6, WHITE)


def _cevahir(m, L, W):
    """Cevahir Sky City (Towers A-D, 136 m / 42 floors): tallest skyscrapers in North Macedonia.
    Sleek dark-blue/silver glass curtain wall, rhythmic white floor bands, vertical structural
    spines, podium base, and stepped penthouse crown."""
    hw, hl = W * 0.46, L * 0.46
    H = 136.0
    # 3-story granite/glass podium
    m.rect(-hw * 1.04, hw * 1.04, -hl * 1.04, hl * 1.04, -0.4, 11.0, STONE_DARK)
    # Main 42-story sleek glass tower shaft (slight setback at floor 35)
    m.rect(-hw * 0.92, hw * 0.92, -hl * 0.94, hl * 0.94, 11.0, 118.0, GLASS_DARK)
    m.rect(-hw * 0.80, hw * 0.80, -hl * 0.84, hl * 0.84, 118.0, 131.5, GLASS)
    # Stepped crown & mechanical penthouse
    m.rect(-hw * 0.62, hw * 0.62, -hl * 0.66, hl * 0.66, 131.5, H, CONCRETE_LIGHT)
    m.rect(-hw * 0.84, hw * 0.84, -hl * 0.88, hl * 0.88, 131.0, 132.2, PURE_WHITE)

    # Crisp rhythmic horizontal metallic/white floor-slab bands (every 3 floors -> clean LOD & low tris)
    for y in range(16, 118, 9):
        m.rect(-hw * 0.95, hw * 0.95, -hl * 0.97, hl * 0.97, float(y), float(y) + 0.95, STEEL, top=False)
    for y in (122.0, 127.0):
        m.rect(-hw * 0.83, hw * 0.83, -hl * 0.87, hl * 0.87, y, y + 0.9, STEEL, top=False)

    # Signature vertical white architectural spine fins running full height
    for sn in (-1, 1):
        m.rect(sn * hw * 0.92 - 0.5, sn * hw * 0.92 + 0.5, -2.4, 2.4, 11.0, 132.0, PURE_WHITE)
    for sa in (-1, 1):
        m.rect(-1.8, 1.8, sa * hl * 0.94 - 0.5, sa * hl * 0.94 + 0.5, 11.0, 132.0, PURE_WHITE)


def _mrt(m, L, W):
    """MRT Center (Macedonian Radio Television): Skopje's iconic 70 m brutalist stepped
    tower rising above its wide broadcast podium, with vertical concrete ribs and TV mast."""
    hw, hl = W * 0.46, L * 0.46
    # Wide 3-story modernist broadcast studio podium
    m.rect(-hw, hw, -hl, hl, -0.4, 12.5, CONCRETE)
    m.rect(-hw * 1.01, hw * 1.01, -hl * 1.01, hl * 1.01, 12.2, 13.2, CONCRETE_DARK)
    _windows_n(m, -hw * 0.88, hw * 0.88, -hl, -1, 4.0, 10.5, 10, 0.70, GLASS_DARK)
    _windows_n(m, -hw * 0.88, hw * 0.88, hl, 1, 4.0, 10.5, 10, 0.70, GLASS_DARK)

    # Iconic 70 m stepped-trapezoid brutalist TV tower (20 floors)
    tw, tl = min(W * 0.24, 18.0), min(L * 0.16, 20.0)
    m.rect(-tw, tw, -tl, tl, 12.5, 42.0, CONCRETE_LIGHT)
    m.rect(-tw * 0.86, tw * 0.86, -tl * 0.88, tl * 0.88, 42.0, 62.0, CONCRETE_LIGHT)
    m.rect(-tw * 0.72, tw * 0.72, -tl * 0.74, tl * 0.74, 62.0, 69.5, CONCRETE)
    # Dark horizontal strip-window bands & vertical brutalist fins on the tower
    for y in range(16, 41, 5):
        m.rect(-tw * 1.01, tw * 1.01, -tl * 1.01, tl * 1.01, float(y), float(y) + 2.0, GLASS_DARK, top=False)
    for y in range(44, 61, 5):
        m.rect(-tw * 0.87, tw * 0.87, -tl * 0.89, tl * 0.89, float(y), float(y) + 2.0, GLASS_DARK, top=False)
    for sn in (-1, 1):
        for i in (-1, 0, 1):
            a_ = i * tl * 0.55
            m.rect(sn * tw - 0.5, sn * tw + 0.5, a_ - 0.55, a_ + 0.55, 12.5, 62.0, CONCRETE_DARK)
    # Red-and-white rooftop broadcast antenna mast
    _bar(m, (0, 0, 69.5), (0, 0, 80.0), 0.7, RED)
    _bar(m, (0, 0, 80.0), (0, 0, 88.0), 0.4, PURE_WHITE)


def _rail_station(m, L, W):
    """Skopje Railway Station (Kenzo Tange, 1981): Brutalist elevated concrete viaduct
    station with heavy structural piers, glazed concourse, and rhythmic cantilevered roof trusses."""
    hw, hl = W * 0.48, L * 0.48
    # Ground-level heavy concrete viaduct piers
    npier = max(5, int(L / 13.0))
    for i in range(npier):
        a_ = -hl * 0.88 + hl * 1.76 * i / (npier - 1)
        for sn in (-0.65, 0.0, 0.65):
            m.rect(sn * hw - 1.1, sn * hw + 1.1, a_ - 1.2, a_ + 1.2, -0.4, 7.2, CONCRETE_DARK, top=False)
    # Elevated concourse deck & glazed station hall
    m.rect(-hw, hw, -hl, hl, 7.0, 8.6, CONCRETE)
    m.rect(-hw * 0.84, hw * 0.84, -hl * 0.94, hl * 0.94, 8.6, 13.8, GLASS_DARK)
    # Iconic Kenzo Tange cantilevered brutalist concrete roof slab & deep transverse beams
    m.rect(-hw * 1.06, hw * 1.06, -hl * 1.02, hl * 1.02, 13.8, 15.2, CONCRETE_LIGHT)
    for i in range(npier):
        a_ = -hl * 0.92 + hl * 1.84 * i / (npier - 1)
        m.rect(-hw * 1.08, hw * 1.08, a_ - 0.55, a_ + 0.55, 15.0, 16.4, CONCRETE)


def mesh(spec, shade):
    c, A = np.asarray(spec["c"]), np.asarray(spec["A"])
    m = Mesh(c, A, np.array([-A[1], A[0]]), shade)
    k, L, W = spec["k"], spec["L"], spec["W"]
    if k == "cross":
        _cross(m)
    elif k == "government":
        _government(m, L, W)
    elif k == "parliament":
        _parliament(m, L, W)
    elif k == "post":
        _post(m, L, W)
    elif k == "stadium":
        _stadium(m, L, W)
    elif k == "arch_museum":
        _arch_museum(m, L, W)
    elif k == "mnt":
        _mnt(m, L, W)
    elif k == "struggle_museum":
        _struggle_museum(m, L, W)
    elif k == "old_station":
        _old_station(m, L, W)
    elif k == "opera":
        _opera(m, L, W)
    elif k == "philharmonic":
        _philharmonic(m, L, W)
    elif k == "hammam":
        _hammam(m, L, W, chifte=False)
    elif k == "chifte_hammam":
        _hammam(m, L, W, chifte=True)
    elif k == "boris_arena":
        _boris_arena(m, L, W)
    elif k == "universal_hall":
        _universal_hall(m, L, W)
    elif k == "cevahir":
        _cevahir(m, L, W)
    elif k == "mrt":
        _mrt(m, L, W)
    elif k == "rail_station":
        _rail_station(m, L, W)
    pos = np.asarray(m.P, np.float32).reshape(-1, 3)
    return pos, np.zeros((len(pos), 2), np.float32), np.asarray(m.C, np.uint8).reshape(-1, 4)


# ----------------------------------------------------------------- 3. KALE FORTRESS

def build_kale(areas, add, chunk_of, terrain_h):
    """Skopje Fortress (Kale): cyclopean limestone curtain walls with stepped battlements,
    alternating rectangular, circular, and triangular medieval towers, and a twin-tower gate."""
    area = next((a for a in areas if a.get("id") == 1213902423), None)
    if not area:
        return []
    ring = area["outer"]
    meshes, posts = {}, []
    cumulative = 0.0
    tower_at = 0.0
    tower_idx = 0
    wall_col = (188, 178, 154)
    trim_col = (206, 196, 170)
    dark_col = (156, 146, 126)

    for a, b in zip(ring, ring[1:] + ring[:1]):
        dx, dz = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dx, dz)
        if length < 1.0:
            continue
        yaw = math.atan2(dz, dx)
        count = max(1, int(math.ceil(length / 5.5)))
        seg_l = length / count
        for i in range(count):
            t0, t1 = i / count, (i + 1) / count
            x0, z0 = a[0] + dx * t0, a[1] + dz * t0
            x1, z1 = a[0] + dx * t1, a[1] + dz * t1
            x, z = (x0 + x1) * 0.5, (z0 + z1) * 0.5
            ground = float(terrain_h(x, z))
            g = meshes.setdefault(chunk_of(x, z), G())
            is_tower = cumulative + length * t0 >= tower_at
            if is_tower:
                tower_at += 32.0
                kind_t = tower_idx % 3  # 0=square, 1=bastion/wide, 2=tall keep tower
                tower_idx += 1
                tw_h = (9.8, 8.8, 11.2)[kind_t]
                tw_w = (4.6, 5.4, 4.4)[kind_t]
                # Sloped stone batter base + tower shaft + corbeled crown + crenellations
                g.box(x, ground - 0.5, z, tw_w + 0.6, 2.2, tw_w + 0.6, dark_col, yaw)
                g.box(x, ground + 1.5, z, tw_w, tw_h - 1.5, tw_w, wall_col, yaw)
                g.box(x, ground + tw_h, z, tw_w + 0.4, 0.45, tw_w + 0.4, trim_col, yaw)
                # 4 corner merlons on tower top
                ca_, sa_ = math.cos(yaw), math.sin(yaw)
                for su in (-1, 1):
                    for sv in (-1, 1):
                        mx = x + (ca_ * su - sa_ * sv) * (tw_w * 0.42)
                        mz = z + (sa_ * su + ca_ * sv) * (tw_w * 0.42)
                        g.box(mx, ground + tw_h + 0.45, mz, 0.9, 1.05, 0.9, trim_col, yaw)
                posts.append((x, z, tw_w * 0.65, ground - 0.5, ground + tw_h + 1.5))
            else:
                wall_h = 6.8
                # Battered stone foundation + curtain wall + parapet ledge + merlons
                g.box(x, ground - 0.5, z, seg_l + 0.14, 1.8, 2.9, dark_col, yaw)
                g.box(x, ground + 1.2, z, seg_l + 0.14, wall_h - 1.2, 2.4, wall_col, yaw)
                g.box(x, ground + wall_h, z, seg_l + 0.14, 0.35, 2.65, trim_col, yaw)
                for q in (0.25, 0.75):
                    mx, mz = x0 + (x1 - x0) * q, z0 + (z1 - z0) * q
                    g.box(mx, ground + wall_h + 0.35, mz, 0.85, 1.0, 2.55, trim_col, yaw)
                posts.append((x, z, 2.6, ground - 0.5, ground + wall_h + 1.4))
        cumulative += length
    for cell, g in meshes.items():
        pos, uv, col = g.out()
        add(cell, 3, pos, uv, col)
    return posts
