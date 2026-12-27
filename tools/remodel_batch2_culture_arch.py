"""Batch 2 Bespoke Architectural Remodel (Pass 02) for 4 Iconic Cultural & Civic Landmarks:
  1. osm_229930502_Archaeological_Museum - True pitched triangular sculpted pediment, fluted Corinthian portico, ribbed copper domes w/ drum windows & flags
  2. osm_176159881_MNT                   - Articulated pilastered flytower w/ arched clerestory, ribbed baroque ogee cupola, rooftop urns & warm pilaster uplighting
  3. osm_172180530_Struggle_Museum       - Symmetrical arched neoclassical wings + wide glowing ribbed stained-glass central dome w/ lantern
  4. osm_239422349_Porta_Macedonia       - Smooth 24-segment semicircular coffered marble vault, molded archivolt & keystone, vertical 3-tier reliefs & medallions, bronze cornice figures, open wrought-iron rooftop railing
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
    GLASS_WARM, IRON, GOLD, ROOF_SLATE,
)
from remodel_batch1_crown_jewels import add_rooftop_statue  # noqa: E402

COPPER_DOME = (64, 78, 84)
COPPER_RIB = (46, 56, 62)
BRONZE = (128, 102, 58)
FLAG_RED = (206, 36, 36)
FLAG_GOLD = (242, 198, 44)


def add_pitched_pediment(mb: MeshBuilder, cx, y0, cz, width, depth, height, yaw, col=CREAM_W, trim=CREAM_D):
    """True pitched triangular Greek classical pediment with raking cornice & sculpted tympanum reliefs."""
    ca, sa = math.cos(yaw), math.sin(yaw)

    def P(u, y, v):
        return (cx + ca * u - sa * v, y, cz + sa * u + ca * v)

    hw, hd = width * 0.5, depth * 0.5
    # Horizontal geison base cornice
    mb.box(cx, y0, cz, width + 1.0, 0.55, depth + 0.8, col, yaw=yaw)
    # Front & back triangular tympanum walls
    for side in (-1, 1):
        v = side * hd
        if side > 0:
            mb.tri(P(-hw, y0 + 0.55, v), P(hw, y0 + 0.55, v), P(0.0, y0 + 0.55 + height, v), trim)
        else:
            mb.tri(P(hw, y0 + 0.55, v), P(-hw, y0 + 0.55, v), P(0.0, y0 + 0.55 + height, v), trim)
        # Sculpted white classical relief figures inside the triangular tympanum!
        for k in range(7):
            u = -hw * 0.62 + k * (width * 0.62 / 3.0)
            fh = max(0.6, (1.0 - abs(u) / hw) * height * 0.72)
            mb.ellipsoid(P(u, y0 + 0.55 + fh * 0.45, v + side * 0.16), (0, 1, 0), fh * 0.44, 0.28, 0.24, col, st=5, sl=8)
    # Left & right sloped roof planes + overhanging raking cornices
    mb.quad(P(-hw - 0.5, y0 + 0.45, -hd - 0.4), P(0.0, y0 + 0.65 + height, -hd - 0.4),
            P(0.0, y0 + 0.65 + height, hd + 0.4), P(-hw - 0.5, y0 + 0.45, hd + 0.4), col, double_sided=True)
    mb.quad(P(0.0, y0 + 0.65 + height, -hd - 0.4), P(hw + 0.5, y0 + 0.45, -hd - 0.4),
            P(hw + 0.5, y0 + 0.45, hd + 0.4), P(0.0, y0 + 0.65 + height, hd + 0.4), col, double_sided=True)


# ---------------------------------------------------------------------------
# 1. ARCHAEOLOGICAL MUSEUM (osm_229930502) - Bespoke Pass 02
# ---------------------------------------------------------------------------

def remodel_arch_museum(rings):
    oid = 229930502
    ring = rings[oid]
    cx, cz, loc = local_ring(ring)
    mb = MeshBuilder()

    total_h, lid = add_overdetailed_facade(
        mb, loc, floors=4, floor_h=4.0, ground_h=5.2,
        wall_col=CREAM_W, trim_col=CREAM, glass_col=GLASS_DARK,
        bay_w=3.4, pilasters=False, curtain_wall=True, balustrade=True, urns=True,
        cornice_h=0.90, roof_hvac=False,
    )

    # Colossal fluted Corinthian colonnade + warm night column uplights around riverfront portico
    n = len(loc)
    for i in range(n):
        ax, az = loc[i]
        bx, bz = loc[(i + 1) % n]
        dx, dz = bx - ax, bz - az
        L = math.hypot(dx, dz)
        if L < 5.0:
            continue
        nx, nz = dz / L, -dx / L
        mx, mz = (ax + bx) * 0.5, (az + bz) * 0.5
        if nx * mx + nz * mz < 0:
            nx, nz = -nx, -nz
        nc = max(2, int(L / 4.0))
        for k in range(nc):
            t = (k + 0.5) / nc
            px, pz = ax + dx * t + nx * 1.25, az + dz * t + nz * 1.25
            mb.fluted_column(px, 0.4, pz, 0.64, 0.54, total_h - 1.2, flutes=16, col=CREAM_W)
            mb.sphere((px, 0.65, pz), 0.14, GLASS_WARM, st=4, sl=6, mat=2, light=lid + k)

    # True pitched triangular Greek classical pediment with sculpted tympanum reliefs + central flagpole (matching 09d48f6d!)
    add_pitched_pediment(mb, 0.0, total_h + 0.05, 0.0, width=26.0, depth=14.0, height=5.8, yaw=-0.62, col=CREAM_W, trim=CREAM_D)
    mb.tube((0.0, total_h + 6.3, 0.0), (0.0, total_h + 12.2, 0.0), 0.09, 0.04, GOLD, n=6, mat=1)
    mb.quad((0.0, total_h + 10.2, 0.0), (2.6, total_h + 10.3, 0.0), (2.6, total_h + 11.9, 0.0), (0.0, total_h + 11.8, 0.0), FLAG_RED, double_sided=True)

    # Twin circular corner rotundas with windowed drums, 16-ribbed copper domes, golden finials & Macedonian flags!
    arr = np.asarray(loc, np.float64)
    w_pt = arr[np.argmin(arr[:, 0])]
    e_pt = arr[np.argmax(arr[:, 0])]
    for rx, rz in ((float(w_pt[0]) * 0.72, float(w_pt[1]) * 0.72), (float(e_pt[0]) * 0.72, float(e_pt[1]) * 0.72)):
        # Windowed circular drum
        mb.lathe(rx, rz, [(6.4, total_h), (6.5, total_h + 3.2), (6.7, total_h + 3.5)], CREAM_W, n=32)
        for k in range(12):
            a = math.tau * k / 12.0
            mb.box(rx + 6.45 * math.cos(a), total_h + 0.85, rz + 6.45 * math.sin(a), 0.18, 1.8, 1.15, GLASS_WARM, yaw=a, mat=2, light=lid + 30 + k)
        # Ribbed dark copper dome
        mb.lathe(rx, rz, [(6.1, total_h + 3.5), (5.3, total_h + 6.1), (3.4, total_h + 8.0), (0.3, total_h + 8.9)], COPPER_DOME, n=32, mat=1)
        for k in range(16):
            a = math.tau * k / 16.0
            mb.tube((rx + 6.15 * math.cos(a), total_h + 3.5, rz + 6.15 * math.sin(a)),
                    (rx + 3.45 * math.cos(a), total_h + 8.0, rz + 3.45 * math.sin(a)), 0.09, 0.06, COPPER_RIB, n=5, mat=1)
        mb.tube((rx, total_h + 8.8, rz), (rx, total_h + 14.2, rz), 0.08, 0.04, GOLD, n=6, mat=1)
        mb.quad((rx, total_h + 12.0, rz), (rx + 2.6, total_h + 12.1, rz), (rx + 2.6, total_h + 13.7, rz), (rx, total_h + 13.6, rz), FLAG_RED, double_sided=True)

    return write_ultra_asset(
        mb, "osm_229930502_Archaeological_Museum", cx, cz, ring,
        address="Archaeological Museum of North Macedonia", status="batch 2 pass 02 (bespoke)",
        freestanding=False, night_attr="_WINDOW_ID", emission_linear=(1.0, 0.84, 0.56),
    )


# ---------------------------------------------------------------------------
# 2. MACEDONIAN NATIONAL THEATRE / MNT (osm_176159881) - Bespoke Pass 02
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
        pediments=True, balustrade=True, urns=True, cornice_h=0.80, roof_hvac=False,
    )

    # Articulated baroque-neoclassical stage flytower (pilasters, arched clerestory windows, corniced crown & night uplights!)
    fx, fz, fyaw = -4.0, -3.0, -0.65
    fw, fd, fh = 22.0, 18.0, 11.2
    mb.box(fx, total_h, fz, fw, fh, fd, CREAM, yaw=fyaw)
    mb.box(fx, total_h + fh - 0.7, fz, fw + 1.4, 0.75, fd + 1.4, CREAM_W, yaw=fyaw, light=lid)
    mb.box(fx, total_h + fh + 0.05, fz, fw + 0.4, 0.95, fd + 0.4, CREAM_D, yaw=fyaw)
    # Pilasters & thermal clerestory windows on all 4 flytower faces (matching 0787926c night photo!)
    ca, sa = math.cos(fyaw), math.sin(fyaw)
    for k in range(4):
        a = fyaw + k * math.pi / 2.0
        nx, nz = math.cos(a), math.sin(a)
        tx, tz = -nz, nx
        face_w = fd if k % 2 == 0 else fw
        half_d = (fw if k % 2 == 0 else fd) * 0.5
        for p in range(-2, 3):
            u = p * (face_w * 0.19)
            mb.box(fx + nx * (half_d + 0.14) + tx * u, total_h, fz + nz * (half_d + 0.14) + tz * u,
                   0.34, fh - 0.6, 0.48, CREAM_W, yaw=a)
        for w_i in (-1, 0, 1):
            u = w_i * (face_w * 0.25)
            mb.box(fx + nx * (half_d + 0.08) + tx * u, total_h + 5.4, fz + nz * (half_d + 0.08) + tz * u,
                   0.18, 3.4, 2.2, GLASS_WARM, yaw=a, mat=2, light=lid + 1 + k)

    # Ornate ribbed baroque ogee/bell-shaped corner dome cupola on windowed drum + gilded finial!
    dx, dz = 14.0, 10.0
    mb.lathe(dx, dz, [(5.4, total_h), (5.4, total_h + 3.4), (5.7, total_h + 3.7)], CREAM_W, n=28)
    for k in range(8):
        a = math.tau * k / 8.0
        mb.box(dx + 5.45 * math.cos(a), total_h + 0.8, dz + 5.45 * math.sin(a), 0.18, 2.0, 1.3, GLASS_WARM, yaw=a, mat=2, light=lid + 10 + k)
    mb.lathe(dx, dz, [
        (5.2, total_h + 3.7), (5.4, total_h + 5.0), (4.4, total_h + 6.6),
        (2.4, total_h + 8.0), (1.1, total_h + 9.2), (0.2, total_h + 10.2),
    ], COPPER_DOME, n=28, mat=1)
    mb.tube((dx, total_h + 10.1, dz), (dx, total_h + 12.6, dz), 0.14, 0.04, GOLD, n=8, mat=1)
    # Rooftop statues cresting the riverfront cornice
    for k in range(6):
        s = -14.0 + k * 5.6
        add_rooftop_statue(mb, fx + ca * s + 9.0, total_h + 0.95, fz + sa * s + 9.0, fyaw, scale=0.9, col=CREAM_W)

    return write_ultra_asset(
        mb, "osm_176159881_MNT", cx, cz, ring,
        address="Macedonian National Theatre (MNT)", status="batch 2 pass 02 (bespoke)",
        freestanding=False, night_attr="_WINDOW_ID", emission_linear=(1.0, 0.84, 0.50),
    )


# ---------------------------------------------------------------------------
# 3. MUSEUM OF THE MACEDONIAN STRUGGLE (osm_172180530) - Bespoke Pass 02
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
        pediments=True, balustrade=True, urns=True, cornice_h=0.76, roof_hvac=False,
    )

    # Signature wide, glowing ribbed stained-glass central dome on circular colonnaded drum + lantern cupola!
    mb.lathe(0.0, 0.0, [(9.8, total_h), (9.8, total_h + 1.8), (10.2, total_h + 2.1)], CREAM_W, n=32)
    mb.lathe(0.0, 0.0, [
        (9.5, total_h + 2.1), (8.9, total_h + 4.4), (6.8, total_h + 6.6), (3.4, total_h + 8.0), (1.2, total_h + 8.4),
    ], (238, 128, 92), n=32, mat=2, light=lid)
    for k in range(16):
        a = math.tau * k / 16.0
        mb.tube((9.6 * math.cos(a), total_h + 2.1, 9.6 * math.sin(a)),
                (3.5 * math.cos(a), total_h + 8.0, 3.5 * math.sin(a)), 0.14, 0.09, COPPER_RIB, n=6, mat=1)
    # Lantern cupola & finial
    mb.lathe(0.0, 0.0, [(1.5, total_h + 8.3), (1.5, total_h + 10.0), (0.2, total_h + 11.2)], CREAM_W, n=16)

    return write_ultra_asset(
        mb, "osm_172180530_Struggle_Museum", cx, cz, ring,
        address="Museum of the Macedonian Struggle", status="batch 2 pass 02 (bespoke)",
        freestanding=False, night_attr="_WINDOW_ID", emission_linear=(1.0, 0.68, 0.42),
    )


# ---------------------------------------------------------------------------
# 4. PORTA MACEDONIA TRIUMPHAL ARCH (osm_239422349) - Bespoke Pass 02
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

    W, D = 18.6, 8.8
    PW = 5.6
    R_arch = PW * 0.5  # 2.8m smooth semicircular vault radius
    y_spring = 8.4
    y_order = 14.8
    pier_w = (W - PW) * 0.5

    # Twin solid marble piers flanking the open passage
    for side in (-1, 1):
        pu = side * (R_arch + pier_w * 0.5)
        mb.box(*P(pu, 0.0, 0.0), pier_w, y_order, D, CREAM_W, yaw=yaw)
        mb.box(*P(pu, 0.0, 0.0), pier_w + 0.55, 1.4, D + 0.55, CREAM_D, yaw=yaw)
        for fside in (-1, 1):
            for su in (-pier_w * 0.38, pier_w * 0.38):
                mb.fluted_column(*P(pu + su, 1.4, fside * (D * 0.5 + 0.16)), 0.44, 0.38, y_order - 2.0, flutes=16, col=CREAM_W)
            # 3-tier vertical carved relief panels + vertical sculpted circular medallion (matching 114e7e21 photo!)
            for ry, rh in ((2.5, 2.6), (5.8, 2.6)):
                mb.box(*P(pu, ry, fside * (D * 0.5 + 0.12)), pier_w * 0.46, rh, 0.24, CREAM_D, yaw=yaw)
            # True VERTICAL circular relief medallion facing outward along +/-v!
            mb.ellipsoid(P(pu, 10.6, fside * (D * 0.5 + 0.14)), (-sa * fside, 0, ca * fside),
                         0.20, 1.25, 1.25, CREAM_D, st=8, sl=20)
            # Bronze corner statue standing on the main cornice ledge
            add_rooftop_statue(mb, *P(side * (W * 0.45), y_order + 0.95, fside * (D * 0.45)), yaw, scale=1.15, col=BRONZE)

    # SMOOTH 24-segment semicircular coffered marble vault + molded projecting archivolt & carved keystone!
    n_arc = 24
    for k in range(n_arc):
        a0 = math.pi * k / n_arc
        a1 = math.pi * (k + 1) / n_arc
        u0, y0_a = -R_arch * math.cos(a0), y_spring + R_arch * math.sin(a0)
        u1, y1_a = -R_arch * math.cos(a1), y_spring + R_arch * math.sin(a1)
        # Coffered underside soffit quad
        mb.quad(P(u0, y0_a, -D * 0.5), P(u1, y1_a, -D * 0.5), P(u1, y1_a, D * 0.5), P(u0, y0_a, D * 0.5), CREAM_D, double_sided=True)
        # Smooth spandrel face quads on front & back up to y_order
        for fside in (-1, 1):
            v = fside * (D * 0.5)
            mb.quad(P(u0, y0_a, v), P(u1, y1_a, v), P(u1, y_order, v), P(u0, y_order, v), CREAM_W, double_sided=True)
            # Molded projecting archivolt ring along the semicircle
            am = (a0 + a1) * 0.5
            um, ym = -(R_arch + 0.28) * math.cos(am), y_spring + (R_arch + 0.28) * math.sin(am)
            mb.box(*P(um, ym - 0.18, v + fside * 0.16), 0.42, 0.36, 0.28, CREAM_D, yaw=yaw)
    # Carved central keystone at crown of arch on both faces
    for fside in (-1, 1):
        mb.box(*P(0.0, y_spring + R_arch - 0.1, fside * (D * 0.5 + 0.24)), 0.72, 1.05, 0.38, CREAM_W, yaw=yaw)

    # Stepped classical entablature, attic story with carved MAKEDONIJA relief cartouche & OPEN wrought-iron viewing railing!
    mb.box(*P(0.0, y_order, 0.0), W + 1.2, 0.95, D + 1.2, CREAM_W, yaw=yaw, light=1)
    mb.box(*P(0.0, y_order + 0.95, 0.0), W - 0.15, 4.85, D - 0.35, CREAM_W, yaw=yaw)
    for fside in (-1, 1):
        mb.box(*P(0.0, y_order + 1.5, fside * (D * 0.5 - 0.05)), 7.2, 1.45, 0.28, CREAM_D, yaw=yaw)
        mb.box(*P(0.0, y_order + 3.4, fside * (D * 0.5 - 0.05)), 11.4, 1.55, 0.24, CREAM_D, yaw=yaw)
    mb.box(*P(0.0, y_order + 5.8, 0.0), W + 1.0, 0.72, D + 1.0, CREAM_D, yaw=yaw)

    # Open wrought-iron rooftop viewing terrace railing (top rail + vertical iron balusters, NOT a solid box!)
    ry = y_order + 6.52
    rw, rd = W * 0.72, D * 0.58
    for fside in (-1, 1):
        mb.box(*P(0.0, ry + 1.05, fside * rd * 0.5), rw, 0.08, 0.08, IRON, yaw=yaw, mat=1)
        for k in range(17):
            u = -rw * 0.5 + k * (rw / 16.0)
            mb.box(*P(u, ry, fside * rd * 0.5), 0.05, 1.08, 0.05, IRON, yaw=yaw, mat=1)
    for side in (-1, 1):
        mb.box(*P(side * rw * 0.5, ry + 1.05, 0.0), 0.08, 0.08, rd, IRON, yaw=yaw, mat=1)

    return write_ultra_asset(
        mb, "osm_239422349_Porta_Macedonia", cx, cz, ring,
        address="Porta Macedonia Triumphal Arch", status="batch 2 pass 02 (bespoke)",
        freestanding=False, night_attr="_FIXTURE_ID", emission_linear=(1.0, 0.88, 0.62),
    )


def main():
    rings = load_osm_rings()
    remodel_arch_museum(rings)
    remodel_mnt(rings)
    remodel_struggle_museum(rings)
    remodel_porta_macedonia(rings)


if __name__ == "__main__":
    main()
