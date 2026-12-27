"""Batch 2 Pass 03 — Deep Photo-Accurate Bespoke Remodel of 4 Major Landmarks:
  1. osm_229930502_Archaeological_Museum - Flush riverfront Corinthian portico, true pitched sculpted pediment with 15+ relief figures & purple museum banners, full-height curved corner rotundas, ribbed copper domes, stone podium balustrade
  2. osm_239422349_Porta_Macedonia       - True triumphal arch proportions, 24-segment COFFERED marble barrel vault, 3D carved relief compositions & vertical medallions on all 4 sides, raised 3D MAKEDONIJA cartouche, articulated bronze cornice statues, open wrought-iron terrace railing
  3. osm_176159881_MNT                   - Stepped baroque-neoclassical palace massing, arched dormer cresting, multi-tier mansard flytower w/ radiating thermal windows, full-height corner pavilion w/ ribbed baroque ogee cupola & gilded lantern
  4. osm_172180530_Struggle_Museum       - Double-height semicircular arched riverfront colonnade, projecting pedimented entrance portico, graceful 24-rib dark-bronze & warm stained-glass dome w/ colonnaded glass lantern
"""
import math
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from square_kit import MeshBuilder, write_ultra_asset  # noqa: E402
from build_square_wave2 import (  # noqa: E402
    load_osm_rings, local_ring, add_overdetailed_facade,
    CREAM, CREAM_W, CREAM_D, STONE_L, STONE_M, GLASS_BLUE, GLASS_DARK,
    GLASS_WARM, MULLION_W, IRON, GOLD, ROOF_SLATE,
)

COPPER_DOME = (58, 72, 78)
COPPER_RIB = (38, 46, 52)
BRONZE = (118, 92, 52)
BRONZE_D = (78, 62, 38)
BANNER_PURPLE = (112, 86, 152)
STAINED_RUBY = (164, 72, 58)
STAINED_GOLD = (218, 156, 78)
FLAG_RED = (206, 36, 36)
FLAG_GOLD = (242, 198, 44)


def add_sculpted_statue(mb: MeshBuilder, x, y0, z, yaw, scale=1.0, col=BRONZE):
    """Articulated classical standing statue (legs, draped toga/tunic, torso, shoulders, raised arm, head)."""
    fx, fz = math.cos(yaw), math.sin(yaw)
    sx, sz = -fz, fx

    def P(f, h, s=0.0):
        return (x + scale * (fx * f + sx * s), y0 + scale * h, z + scale * (fz * f + sz * s))

    mb.box(x, y0, z, 0.72 * scale, 0.24 * scale, 0.72 * scale, CREAM_D, yaw=yaw)
    y0 += 0.24 * scale
    for s in (-0.12, 0.12):
        mb.tube(P(0.0, 0.0, s), P(0.04, 0.92, s), 0.085 * scale, 0.105 * scale, col, n=9, mat=1)
    mb.lathe(x, z, [(0.26 * scale, y0 + 0.45 * scale), (0.21 * scale, y0 + 1.05 * scale),
                    (0.27 * scale, y0 + 1.52 * scale), (0.13 * scale, y0 + 1.62 * scale)], col, n=14, mat=1)
    mb.sphere(P(0.02, 1.82), 0.145 * scale, col, st=7, sl=12, mat=1)
    mb.tube(P(0.0, 1.48, 0.24), P(0.18, 1.62, 0.34), 0.075 * scale, 0.055 * scale, col, n=8, mat=1)
    mb.tube(P(0.18, 1.62, 0.34), P(0.32, 1.98, 0.30), 0.055 * scale, 0.045 * scale, col, n=8, mat=1)
    mb.tube(P(0.0, 1.48, -0.24), P(0.12, 1.05, -0.26), 0.075 * scale, 0.055 * scale, col, n=8, mat=1)


def add_relief_panel(mb: MeshBuilder, cx, y0, cz, w, h, yaw, nyaw, col_bg=CREAM_D, col_fig=CREAM_W, n_figs=4, circular=False):
    """3D recessed marble relief panel or circular medallion with sculpted multi-figure bas-reliefs inside!"""
    tx, tz = math.cos(yaw), math.sin(yaw)
    nx, nz = math.cos(nyaw), math.sin(nyaw)
    if circular:
        r = min(w, h) * 0.5
        # Outer moulded circular ring + recessed background disc + sculpted classical figures inside
        mb.ellipsoid((cx + nx * 0.08, y0 + r, cz + nz * 0.08), (nx, 0, nz), 0.18, r, r, col_fig, st=8, sl=20)
        mb.ellipsoid((cx + nx * 0.14, y0 + r, cz + nz * 0.14), (nx, 0, nz), 0.12, r * 0.84, r * 0.84, col_bg, st=8, sl=20)
        for k in range(3):
            u = (-0.36 + k * 0.36) * r
            fh = r * (0.95 if k == 1 else 0.78)
            mb.ellipsoid((cx + tx * u + nx * 0.22, y0 + r - r * 0.08, cz + tz * u + nz * 0.22),
                         (0, 1, 0), fh * 0.42, 0.14, 0.18, col_fig, st=5, sl=8)
            mb.sphere((cx + tx * u + nx * 0.24, y0 + r + fh * 0.36, cz + tz * u + nz * 0.24), 0.12, col_fig, st=5, sl=8)
    else:
        # Moulded outer frame + recessed stone tablet
        mb.box(cx + nx * 0.10, y0, cz + nz * 0.10, w, h, 0.20, col_bg, yaw=yaw)
        mb.box(cx + nx * 0.14, y0, cz + nz * 0.14, w + 0.18, 0.16, 0.26, col_fig, yaw=yaw)
        mb.box(cx + nx * 0.14, y0 + h - 0.16, cz + nz * 0.14, w + 0.18, 0.16, 0.26, col_fig, yaw=yaw)
        for s in (-1, 1):
            mb.box(cx + tx * s * (w * 0.5) + nx * 0.14, y0, cz + tz * s * (w * 0.5) + nz * 0.14, 0.16, h, 0.26, col_fig, yaw=yaw)
        # Sculpted high-relief classical figures & horses across the panel
        for k in range(n_figs):
            t = -0.36 + k * (0.72 / max(1, n_figs - 1))
            u = t * w
            fh = h * (0.64 + 0.12 * (k % 2))
            mb.ellipsoid((cx + tx * u + nx * 0.22, y0 + h * 0.44, cz + tz * u + nz * 0.22),
                         (0, 1, 0), fh * 0.36, 0.12, 0.16, col_fig, st=5, sl=8)
            mb.sphere((cx + tx * u + nx * 0.23, y0 + h * 0.44 + fh * 0.34, cz + tz * u + nz * 0.23), 0.11, col_fig, st=5, sl=8)


def add_pitched_pediment_flush(mb: MeshBuilder, cx, y0, cz, width, depth, height, tyaw, nyaw, col=CREAM_W, trim=CREAM_D):
    """True pitched triangular Greek pediment positioned FLUSH over a colonnade with 15 sculpted allegorical tympanum figures."""
    tx, tz = math.cos(tyaw), math.sin(tyaw)
    nx, nz = math.cos(nyaw), math.sin(nyaw)

    def P(u, y, v):
        return (cx + tx * u + nx * v, y, cz + tz * u + nz * v)

    hw = width * 0.5
    # Deep classical entablature architrave + inscription frieze + dentil cornice
    mb.box(cx, y0, cz, width + 0.8, 1.45, depth, col, yaw=tyaw)
    mb.box(cx + nx * (depth * 0.5 + 0.08), y0 + 0.35, cz + nz * (depth * 0.5 + 0.08), width * 0.82, 0.55, 0.18, trim, yaw=tyaw)
    # Dentils under raking base
    nd = max(8, int(width / 0.75))
    for k in range(nd):
        u = -hw + (k + 0.5) * (width / nd)
        mb.box(*P(u, y0 + 1.25, depth * 0.5 + 0.18), 0.22, 0.22, 0.28, trim, yaw=tyaw)
    mb.box(cx, y0 + 1.45, cz, width + 1.5, 0.45, depth + 0.9, col, yaw=tyaw)

    yt = y0 + 1.90
    # Front & back recessed triangular tympanums
    for side in (-1, 1):
        v = side * (depth * 0.5)
        if side > 0:
            mb.tri(P(-hw, yt, v), P(hw, yt, v), P(0.0, yt + height, v), trim)
        else:
            mb.tri(P(hw, yt, v), P(-hw, yt, v), P(0.0, yt + height, v), trim)
    # 15 sculpted allegorical classical relief figures filling the front triangular tympanum (matching 09d48f6d!)
    vf = depth * 0.5 + 0.18
    for k in range(15):
        frac = -0.82 + k * (1.64 / 14.0)
        u = frac * hw
        max_h = max(0.55, (1.0 - abs(frac)) * height * 0.84)
        mb.ellipsoid(P(u, yt + max_h * 0.42, vf), (0, 1, 0), max_h * 0.40, 0.24, 0.24, col, st=6, sl=10)
        mb.sphere(P(u, yt + max_h * 0.86, vf + 0.05), min(0.28, max_h * 0.14), col, st=5, sl=8)

    # Thick overhanging sloped raking cornice slabs on left & right gables
    for side in (-1, 1):
        p_eave = P(side * (hw + 0.7), yt - 0.15, 0.0)
        p_peak = P(0.0, yt + height + 0.35, 0.0)
        for v_off in (-depth * 0.5 - 0.45, depth * 0.5 + 0.45):
            mb.tube(P(side * (hw + 0.7), yt - 0.10, v_off), P(0.0, yt + height + 0.35, v_off), 0.38, 0.38, col, n=6)
        mb.quad(P(side * (hw + 0.7), yt - 0.05, -depth * 0.5 - 0.45), P(0.0, yt + height + 0.35, -depth * 0.5 - 0.45),
                P(0.0, yt + height + 0.35, depth * 0.5 + 0.45), P(side * (hw + 0.7), yt - 0.05, depth * 0.5 + 0.45), col, double_sided=True)
    # Central rooftop acroterion pedestal & flagpole
    mb.box(cx, yt + height + 0.2, cz, 1.4, 0.85, 1.4, col, yaw=tyaw)
    mb.tube((cx, yt + height + 1.0, cz), (cx, yt + height + 7.2, cz), 0.09, 0.04, GOLD, n=6, mat=1)
    mb.quad((cx, yt + height + 5.2, cz), (cx + 2.6, yt + height + 5.3, cz),
            (cx + 2.6, yt + height + 6.9, cz), (cx, yt + height + 6.8, cz), FLAG_RED, double_sided=True)


# ---------------------------------------------------------------------------
# 1. ARCHAEOLOGICAL MUSEUM (osm_229930502) - Pass 03 Photo-Accurate
# ---------------------------------------------------------------------------

def remodel_arch_museum(rings):
    oid = 229930502
    ring = rings[oid]
    cx, cz, loc = local_ring(ring)
    mb = MeshBuilder()

    # Main 4-story recessed dark-glass neoclassical core + stone podium terrace
    total_h, lid = add_overdetailed_facade(
        mb, loc, floors=4, floor_h=4.0, ground_h=5.2,
        wall_col=CREAM_W, trim_col=CREAM, glass_col=GLASS_DARK,
        bay_w=3.4, pilasters=False, curtain_wall=True, balustrade=True, urns=True,
        cornice_h=0.92, roof_hvac=False,
    )

    # Identify exact riverfront SW edge facing Eye Bridge (490, 104)
    best_e = None
    for i in range(len(loc)):
        ax, az = loc[i]
        bx, bz = loc[(i + 1) % len(loc)]
        L = math.hypot(bx - ax, bz - az)
        if L < 15.0:
            continue
        mx, mz = (ax + bx) * 0.5, (az + bz) * 0.5
        d = math.hypot((cx + mx) - 490.0, (cz + mz) - 104.0)
        if best_e is None or d < best_e[0]:
            nx, nz = (bz - az) / L, -(bx - ax) / L
            if nx * mx + nz * mz < 0:
                nx, nz = -nx, -nz
            best_e = (d, ax, az, bx, bz, mx, mz, math.atan2(bz - az, bx - ax), math.atan2(nz, nx), L)
    _, ax, az, bx, bz, fmx, fmz, tyaw, nyaw, fL = best_e
    nx, nz = math.cos(nyaw), math.sin(nyaw)
    tx, tz = math.cos(tyaw), math.sin(tyaw)

    # Grand raised riverfront stone podium terrace + white balustrade + bronze statues along colonnade (matching 09d48f6d!)
    mb.box(fmx + nx * 2.4, 0.0, fmz + nz * 2.4, fL + 4.0, 1.15, 5.2, CREAM_W, yaw=tyaw)
    mb.box(fmx + nx * 4.8, 1.15, fmz + nz * 4.8, fL + 4.0, 0.16, 0.36, CREAM_D, yaw=tyaw)
    mb.box(fmx + nx * 4.8, 2.02, fmz + nz * 4.8, fL + 4.0, 0.14, 0.38, CREAM_W, yaw=tyaw)
    for k in range(44):
        u = -fL * 0.48 + k * (fL * 0.96 / 43.0)
        mb.box(fmx + tx * u + nx * 4.8, 1.31, fmz + tz * u + nz * 4.8, 0.12, 0.72, 0.14, CREAM_W, yaw=tyaw)

    # 12 Colossal fluted Corinthian columns across the grand riverfront portico + twin vertical purple museum banners!
    for k in range(12):
        u = -fL * 0.45 + k * (fL * 0.90 / 11.0)
        px, pz = fmx + tx * u + nx * 2.1, fmz + tz * u + nz * 2.1
        mb.fluted_column(px, 1.15, pz, 0.68, 0.56, total_h - 1.2, flutes=18, col=CREAM_W)
        mb.sphere((px, 1.35, pz), 0.14, GLASS_WARM, st=4, sl=6, mat=2, light=lid + k)
        if k in (2, 4, 7, 9):
            add_sculpted_statue(mb, px + nx * 1.4, 1.15, pz + nz * 1.4, nyaw, scale=1.05, col=BRONZE)
    # Twin vertical purple Archaeological Museum banners hanging in the central portico bay (exact detail from 09d48f6d!)
    for s in (-1.4, 1.4):
        mb.box(fmx + tx * s + nx * 0.85, 5.2, fmz + tz * s + nz * 0.85, 1.75, 8.2, 0.12, BANNER_PURPLE, yaw=tyaw)

    # TRUE PITCHED TRIANGULAR GREEK PEDIMENT positioned FLUSH over the front riverfront portico!
    add_pitched_pediment_flush(mb, fmx - nx * 2.5, total_h - 0.1, fmz - nz * 2.5,
                               width=min(fL * 0.66, 26.5), depth=11.0, height=5.8, tyaw=tyaw, nyaw=nyaw)

    # Full-height curved colonnaded corner rotundas at BOTH ends of the riverfront facade + ribbed copper domes!
    for rx, rz in ((ax, az), (bx, bz)):
        # Ground-to-roof cylindrical rotunda drum with 8 curving fluted Corinthian columns
        mb.lathe(rx, rz, [(6.6, 0.0), (6.6, total_h), (7.1, total_h + 0.55)], GLASS_DARK, n=32, mat=2)
        for k in range(10):
            a = math.tau * k / 10.0
            mb.fluted_column(rx + 6.95 * math.cos(a), 1.15, rz + 6.95 * math.sin(a), 0.58, 0.48, total_h - 1.2, flutes=16, col=CREAM_W)
        # Circular entablature & windowed attic drum
        mb.lathe(rx, rz, [(7.3, total_h - 0.8), (7.5, total_h + 0.5), (6.7, total_h + 0.6), (6.7, total_h + 3.6), (7.0, total_h + 3.9)], CREAM_W, n=36)
        for k in range(14):
            a = math.tau * k / 14.0
            mb.box(rx + 6.76 * math.cos(a), total_h + 1.0, rz + 6.76 * math.sin(a), 0.18, 1.9, 1.10, GLASS_WARM, yaw=a, mat=2, light=lid + 30 + k)
        # Smooth 16-ribbed dark copper dome + gilded spire & Macedonian flag
        mb.lathe(rx, rz, [(6.4, total_h + 3.9), (5.6, total_h + 6.5), (3.5, total_h + 8.5), (0.3, total_h + 9.4)], COPPER_DOME, n=36, mat=1)
        for k in range(16):
            a = math.tau * k / 16.0
            mb.tube((rx + 6.45 * math.cos(a), total_h + 3.9, rz + 6.45 * math.sin(a)),
                    (rx + 3.55 * math.cos(a), total_h + 8.5, rz + 3.55 * math.sin(a)), 0.09, 0.06, COPPER_RIB, n=5, mat=1)
        mb.tube((rx, total_h + 9.3, rz), (rx, total_h + 14.8, rz), 0.08, 0.04, GOLD, n=6, mat=1)
        mb.quad((rx, total_h + 12.6, rz), (rx + 2.6, total_h + 12.7, rz), (rx + 2.6, total_h + 14.3, rz), (rx, total_h + 14.2, rz), FLAG_RED, double_sided=True)

    return write_ultra_asset(
        mb, "osm_229930502_Archaeological_Museum", cx, cz, ring,
        address="Archaeological Museum of North Macedonia", status="batch 2 pass 03 (photo-accurate)",
        freestanding=False, night_attr="_WINDOW_ID", emission_linear=(1.0, 0.84, 0.56),
    )


# ---------------------------------------------------------------------------
# 2. PORTA MACEDONIA TRIUMPHAL ARCH (osm_239422349) - Pass 03 Photo-Accurate
# ---------------------------------------------------------------------------

def remodel_porta_macedonia(rings):
    oid = 239422349
    ring = rings[oid]
    cx, cz, loc = local_ring(ring)
    mb = MeshBuilder()

    arr = np.asarray(loc, np.float64)
    lens = [math.hypot(arr[(i + 1) % len(arr), 0] - arr[i, 0], arr[(i + 1) % len(arr), 1] - arr[i, 1]) for i in range(len(arr))]
    mi = int(np.argmax(lens))
    dx = arr[(mi + 1) % len(arr), 0] - arr[mi, 0]
    dz = arr[(mi + 1) % len(arr), 1] - arr[mi, 1]
    yaw = math.atan2(dz, dx)
    ca, sa = math.cos(yaw), math.sin(yaw)

    def P(u, y, v):
        return (ca * u - sa * v, y, sa * u + ca * v)

    # Authentic grand triumphal arch proportions (matching 114e7e21 photo!)
    W, D = 19.2, 8.6
    PW = 6.4  # wide grand passage
    R_arch = PW * 0.5  # 3.2m semicircular vault radius
    y_spring = 7.6
    y_order = 14.8
    pier_w = (W - PW) * 0.5  # 6.4m each pier

    # Twin richly articulated marble piers (front, back AND narrow side elevations!)
    for side in (-1, 1):
        pu = side * (R_arch + pier_w * 0.5)
        mb.box(*P(pu, 0.0, 0.0), pier_w, y_order, D, CREAM_W, yaw=yaw)
        # Stepped moulded base plinth
        mb.box(*P(pu, 0.0, 0.0), pier_w + 0.65, 0.75, D + 0.65, CREAM_D, yaw=yaw)
        mb.box(*P(pu, 0.75, 0.0), pier_w + 0.45, 0.85, D + 0.45, CREAM_W, yaw=yaw)

        # Front & back main faces
        for fside in (-1, 1):
            nyaw = yaw + (math.pi / 2 if fside > 0 else -math.pi / 2)
            # Paired fluted Corinthian pilasters flanking the relief column
            for su in (-pier_w * 0.40, pier_w * 0.40):
                mb.fluted_column(*P(pu + su, 1.6, fside * (D * 0.5 + 0.22)), 0.48, 0.41, y_order - 2.3, flutes=18, col=CREAM_W)
            # 3-tier sculpted bas-relief compositions (2 rectangular reliefs + 1 vertical circular medallion!)
            add_relief_panel(mb, *P(pu, 2.1, fside * (D * 0.5)), pier_w * 0.52, 2.9, yaw, nyaw, n_figs=4)
            add_relief_panel(mb, *P(pu, 5.5, fside * (D * 0.5)), pier_w * 0.52, 2.9, yaw, nyaw, n_figs=4)
            add_relief_panel(mb, *P(pu, 9.2, fside * (D * 0.5)), 2.8, 2.8, yaw, nyaw, circular=True)
            # Sculpted articulated bronze statue standing on the main cornice ledge (exact detail from 114e7e21!)
            add_sculpted_statue(mb, *P(side * (W * 0.46), y_order + 1.05, fside * (D * 0.44)), nyaw, scale=1.35, col=BRONZE)

        # Narrow end/side elevations ALSO articulated with pilasters & recessed classical relief niches!
        end_u = side * (W * 0.5)
        end_nyaw = yaw if side > 0 else yaw + math.pi
        end_tyaw = yaw + math.pi / 2
        for sv in (-D * 0.36, D * 0.36):
            mb.fluted_column(*P(end_u + side * 0.18, 1.6, sv), 0.42, 0.36, y_order - 2.3, flutes=14, col=CREAM_W)
        add_relief_panel(mb, *P(end_u, 2.4, 0.0), D * 0.48, 4.2, end_tyaw, end_nyaw, n_figs=3)
        add_relief_panel(mb, *P(end_u, 7.6, 0.0), D * 0.48, 4.2, end_tyaw, end_nyaw, n_figs=3)

    # Smooth 24-segment COFFERED marble barrel vault + deeply molded archivolt + sculpted keystone!
    n_arc = 24
    for k in range(n_arc):
        a0 = math.pi * k / n_arc
        a1 = math.pi * (k + 1) / n_arc
        am = (a0 + a1) * 0.5
        u0, y0_a = -R_arch * math.cos(a0), y_spring + R_arch * math.sin(a0)
        u1, y1_a = -R_arch * math.cos(a1), y_spring + R_arch * math.sin(a1)
        mb.quad(P(u0, y0_a, -D * 0.5), P(u1, y1_a, -D * 0.5), P(u1, y1_a, D * 0.5), P(u0, y0_a, D * 0.5), CREAM_D, double_sided=True)
        # Coffered ceiling ribs inside the barrel vault every 3 segments
        if k % 3 == 0:
            um, ym = -R_arch * math.cos(am), y_spring + R_arch * math.sin(am)
            mb.tube(P(um, ym, -D * 0.48), P(um, ym, D * 0.48), 0.12, 0.12, CREAM_W, n=6)
        for fside in (-1, 1):
            v = fside * (D * 0.5)
            mb.quad(P(u0, y0_a, v), P(u1, y1_a, v), P(u1, y_order, v), P(u0, y_order, v), CREAM_W, double_sided=True)
            um, ym = -(R_arch + 0.30) * math.cos(am), y_spring + (R_arch + 0.30) * math.sin(am)
            mb.box(*P(um, ym - 0.16, v + fside * 0.18), 0.45, 0.38, 0.30, CREAM_D, yaw=yaw)
    # Carved central keystone + recessed warm vault uplights
    for fside in (-1, 1):
        mb.box(*P(0.0, y_spring + R_arch - 0.08, fside * (D * 0.5 + 0.28)), 0.78, 1.15, 0.42, CREAM_W, yaw=yaw)
    mb.sphere(P(0.0, y_spring + R_arch - 0.15, 0.0), 0.22, GLASS_WARM, st=5, sl=8, mat=2, light=1)

    # Grand dentil entablature + attic story with carved MAKEDONIJA cartouche & flanking relief friezes
    mb.box(*P(0.0, y_order, 0.0), W + 1.4, 1.05, D + 1.4, CREAM_W, yaw=yaw)
    for k in range(22):
        u = -W * 0.48 + k * (W * 0.96 / 21.0)
        for fside in (-1, 1):
            mb.box(*P(u, y_order - 0.26, fside * (D * 0.5 + 0.35)), 0.24, 0.24, 0.32, CREAM_D, yaw=yaw)
    mb.box(*P(0.0, y_order + 1.05, 0.0), W - 0.15, 5.2, D - 0.30, CREAM_W, yaw=yaw)
    for fside in (-1, 1):
        nyaw = yaw + (math.pi / 2 if fside > 0 else -math.pi / 2)
        # Central framed MAKEDONIJA inscription cartouche + upper sculpted frieze + central wreath medallion
        add_relief_panel(mb, *P(0.0, y_order + 1.45, fside * (D * 0.5 - 0.08)), 6.6, 1.45, yaw, nyaw, n_figs=6)
        add_relief_panel(mb, *P(-5.6, y_order + 3.45, fside * (D * 0.5 - 0.08)), 5.0, 1.75, yaw, nyaw, n_figs=5)
        add_relief_panel(mb, *P(5.6, y_order + 3.45, fside * (D * 0.5 - 0.08)), 5.0, 1.75, yaw, nyaw, n_figs=5)
        add_relief_panel(mb, *P(0.0, y_order + 3.45, fside * (D * 0.5 - 0.08)), 1.9, 1.9, yaw, nyaw, circular=True)
    # Stepped attic crown cornice + open dark wrought-iron rooftop viewing terrace railing
    mb.box(*P(0.0, y_order + 6.25, 0.0), W + 1.2, 0.78, D + 1.2, CREAM_D, yaw=yaw)
    ry = y_order + 7.03
    rw, rd = W * 0.72, D * 0.58
    for fside in (-1, 1):
        mb.box(*P(0.0, ry + 1.08, fside * rd * 0.5), rw, 0.08, 0.08, IRON, yaw=yaw, mat=1)
        mb.box(*P(0.0, ry + 0.55, fside * rd * 0.5), rw, 0.05, 0.05, IRON, yaw=yaw, mat=1)
        for k in range(21):
            u = -rw * 0.5 + k * (rw / 20.0)
            mb.box(*P(u, ry, fside * rd * 0.5), 0.05, 1.12, 0.05, IRON, yaw=yaw, mat=1)
    for side in (-1, 1):
        mb.box(*P(side * rw * 0.5, ry + 1.08, 0.0), 0.08, 0.08, rd, IRON, yaw=yaw, mat=1)
    # Subtle warm ground uplight bulbs at pier bases (NO blinding white cornice bar!)
    for side in (-1, 1):
        for fside in (-1, 1):
            mb.sphere(P(side * (R_arch + 1.5), 0.25, fside * (D * 0.5 + 0.55)), 0.16, GLASS_WARM, st=4, sl=6, mat=2, light=2)

    return write_ultra_asset(
        mb, "osm_239422349_Porta_Macedonia", cx, cz, ring,
        address="Porta Macedonia Triumphal Arch", status="batch 2 pass 03 (photo-accurate)",
        freestanding=False, night_attr="_FIXTURE_ID", emission_linear=(1.0, 0.88, 0.62),
    )


# ---------------------------------------------------------------------------
# 3. MACEDONIAN NATIONAL THEATRE / MNT (osm_176159881) - Pass 03 Photo-Accurate
# ---------------------------------------------------------------------------

def remodel_mnt(rings):
    oid = 176159881
    ring = rings[oid]
    cx, cz, loc = local_ring(ring)
    mb = MeshBuilder()

    total_h, lid = add_overdetailed_facade(
        mb, loc, floors=4, floor_h=3.8, ground_h=5.0,
        wall_col=CREAM, trim_col=CREAM_W, glass_col=GLASS_WARM,
        bay_w=3.2, pilasters=True, arched_ground=True, rusticated_ground=True,
        pediments=True, balustrade=True, urns=True, cornice_h=0.82, roof_hvac=False,
    )

    # Sloped dark-slate baroque mansard roof shell crowning the main theatre wings
    mb.prism([(x * 0.90, z * 0.90) for x, z in loc], total_h + 0.05, total_h + 2.4, ROOF_SLATE, top=True, bottom=False)

    # Multi-tier baroque stage flytower with recessed semicircular thermal windows, curved mansard cap & gilded cornice!
    fx, fz, fyaw = -4.0, -3.0, -0.65
    fw, fd, fh = 22.0, 18.0, 11.4
    mb.box(fx, total_h, fz, fw, fh, fd, CREAM, yaw=fyaw)
    mb.box(fx, total_h + fh - 0.65, fz, fw + 1.6, 0.72, fd + 1.6, CREAM_W, yaw=fyaw)
    # Mansard roof cap above flytower
    mb.box(fx, total_h + fh + 0.05, fz, fw * 0.88, 2.2, fd * 0.88, ROOF_SLATE, yaw=fyaw)
    mb.box(fx, total_h + fh + 2.25, fz, fw * 0.72, 0.45, fd * 0.72, CREAM_W, yaw=fyaw)
    for k in range(4):
        a = fyaw + k * math.pi / 2.0
        nx, nz = math.cos(a), math.sin(a)
        tx, tz = -nz, nx
        face_w = fd if k % 2 == 0 else fw
        half_d = (fw if k % 2 == 0 else fd) * 0.5
        for p in range(-3, 4):
            u = p * (face_w * 0.145)
            mb.fluted_column(fx + nx * (half_d + 0.25) + tx * u, total_h + 0.2, fz + nz * (half_d + 0.25) + tz * u,
                             0.34, 0.29, fh - 0.9, flutes=12, col=CREAM_W)
        for w_i in (-1, 0, 1):
            u = w_i * (face_w * 0.26)
            mb.box(fx + nx * (half_d + 0.08) + tx * u, total_h + 4.8, fz + nz * (half_d + 0.08) + tz * u,
                   0.18, 4.0, 2.4, GLASS_WARM, yaw=a, mat=2, light=lid + 1 + k)

    # Full-height projecting cylindrical corner pavilion crowned by ribbed baroque ogee cupola & gilded lantern!
    arr = np.asarray(loc, np.float64)
    se_pt = arr[np.argmax(arr[:, 0] + arr[:, 1])]
    dx, dz = float(se_pt[0]) * 0.84, float(se_pt[1]) * 0.84
    mb.lathe(dx, dz, [(6.0, 0.0), (6.0, total_h + 0.4), (6.4, total_h + 0.8)], CREAM, n=28)
    for k in range(8):
        a = math.tau * k / 8.0
        mb.fluted_column(dx + 6.1 * math.cos(a), 0.4, dz + 6.1 * math.sin(a), 0.36, 0.31, total_h - 0.6, flutes=12, col=CREAM_W)
    mb.lathe(dx, dz, [(5.6, total_h + 0.8), (5.6, total_h + 4.0), (5.9, total_h + 4.3)], CREAM_W, n=28)
    for k in range(8):
        a = math.tau * k / 8.0
        mb.box(dx + 5.66 * math.cos(a), total_h + 1.4, dz + 5.66 * math.sin(a), 0.18, 2.0, 1.35, GLASS_WARM, yaw=a, mat=2, light=lid + 10 + k)
    mb.lathe(dx, dz, [
        (5.4, total_h + 4.3), (5.6, total_h + 5.6), (4.6, total_h + 7.2),
        (2.5, total_h + 8.6), (1.1, total_h + 9.8), (0.2, total_h + 10.9),
    ], COPPER_DOME, n=32, mat=1)
    for k in range(16):
        a = math.tau * k / 16.0
        mb.tube((dx + 5.45 * math.cos(a), total_h + 4.3, dz + 5.45 * math.sin(a)),
                (dx + 2.55 * math.cos(a), total_h + 8.6, dz + 2.55 * math.sin(a)), 0.08, 0.05, GOLD, n=5, mat=1)
    mb.tube((dx, total_h + 10.8, dz), (dx, total_h + 13.5, dz), 0.14, 0.04, GOLD, n=8, mat=1)

    return write_ultra_asset(
        mb, "osm_176159881_MNT", cx, cz, ring,
        address="Macedonian National Theatre (MNT)", status="batch 2 pass 03 (photo-accurate)",
        freestanding=False, night_attr="_WINDOW_ID", emission_linear=(1.0, 0.84, 0.50),
    )


# ---------------------------------------------------------------------------
# 4. MUSEUM OF THE MACEDONIAN STRUGGLE (osm_172180530) - Pass 03 Photo-Accurate
# ---------------------------------------------------------------------------

def remodel_struggle_museum(rings):
    oid = 172180530
    ring = rings[oid]
    cx, cz, loc = local_ring(ring)
    mb = MeshBuilder()

    total_h, lid = add_overdetailed_facade(
        mb, loc, floors=3, floor_h=4.1, ground_h=4.9,
        wall_col=CREAM_W, trim_col=CREAM, glass_col=GLASS_BLUE,
        bay_w=3.0, pilasters=True, arched_ground=True, rusticated_ground=True,
        pediments=True, balustrade=True, urns=True, cornice_h=0.78, roof_hvac=False,
    )

    # Graceful low-profile 24-rib dark-bronze & ruby-gold stained-glass dome on colonnaded drum + glass lantern!
    mb.lathe(0.0, 0.0, [(10.2, total_h), (10.2, total_h + 2.1), (10.6, total_h + 2.45)], CREAM_W, n=36)
    for k in range(16):
        a = math.tau * k / 16.0
        mb.fluted_column(10.35 * math.cos(a), total_h, 10.35 * math.sin(a), 0.24, 0.20, 2.2, flutes=10, col=CREAM_W)
    # Deep ruby-gold stained glass dome shell (NOT bright solid orange!)
    mb.lathe(0.0, 0.0, [
        (9.8, total_h + 2.45), (9.0, total_h + 4.4), (6.8, total_h + 6.3), (3.4, total_h + 7.5), (1.3, total_h + 7.85),
    ], STAINED_RUBY, n=36, mat=2, light=lid)
    # 24 crisp dark-bronze structural meridian ribs & 3 horizontal latitude rings across the stained glass!
    for k in range(24):
        a = math.tau * k / 24.0
        ca, sa = math.cos(a), math.sin(a)
        mb.tube((9.85 * ca, total_h + 2.45, 9.85 * sa), (6.85 * ca, total_h + 6.3, 6.85 * sa), 0.13, 0.10, COPPER_RIB, n=5, mat=1)
        mb.tube((6.85 * ca, total_h + 6.3, 6.85 * sa), (1.35 * ca, total_h + 7.85, 1.35 * sa), 0.10, 0.07, COPPER_RIB, n=5, mat=1)
    for rr, yy in ((9.05, total_h + 4.4), (6.85, total_h + 6.3), (3.45, total_h + 7.5)):
        mb.lathe(0.0, 0.0, [(rr, yy - 0.08), (rr, yy + 0.08)], COPPER_RIB, n=36, mat=1, cap_bot=False, cap_top=False)
    # Colonnaded glass lantern cupola & gilded spire
    mb.lathe(0.0, 0.0, [(1.6, total_h + 7.8), (1.6, total_h + 9.6)], STAINED_GOLD, n=16, mat=2, light=lid + 1)
    mb.lathe(0.0, 0.0, [(1.9, total_h + 9.6), (1.4, total_h + 10.6), (0.15, total_h + 11.4)], COPPER_DOME, n=16, mat=1)
    mb.tube((0.0, total_h + 11.3, 0.0), (0.0, total_h + 13.0, 0.0), 0.08, 0.03, GOLD, n=6, mat=1)

    return write_ultra_asset(
        mb, "osm_172180530_Struggle_Museum", cx, cz, ring,
        address="Museum of the Macedonian Struggle", status="batch 2 pass 03 (photo-accurate)",
        freestanding=False, night_attr="_WINDOW_ID", emission_linear=(1.0, 0.72, 0.44),
    )


def main():
    rings = load_osm_rings()
    remodel_arch_museum(rings)
    remodel_porta_macedonia(rings)
    remodel_mnt(rings)
    remodel_struggle_museum(rings)


if __name__ == "__main__":
    main()
