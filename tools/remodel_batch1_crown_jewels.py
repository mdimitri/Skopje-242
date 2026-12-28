"""Two buildings of Macedonia Square after their reference photos, without company names or logos:
  osm_223386513_Marriott_Hotel      domed entrance canopy and gilded clock, ribbed glass vault over the penthouse
  osm_182149674_Makedonski_Telekom  dark granite front with a cylindrical prow, columns and glass boxes over the river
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
    CREAM, CREAM_W, CREAM_D, GRANITE_DARK, GRANITE_CHAR, GLASS_BLUE, GLASS_DARK, GLASS_WARM,
    MULLION_M, IRON, GOLD,
)

# Macedonia Square center in world coords (for orienting square-facing hero elevations!)
SQ_X, SQ_Z = 286.65, 152.30


def find_square_facing_point(loc_pts, cx, cz):
    """Return (x, z, yaw_out) on the building's perimeter closest to Macedonia Square center."""
    best = None
    for i in range(len(loc_pts)):
        ax, az = loc_pts[i]
        bx, bz = loc_pts[(i + 1) % len(loc_pts)]
        mx, mz = (ax + bx) * 0.5, (az + bz) * 0.5
        d = math.hypot((cx + mx) - SQ_X, (cz + mz) - SQ_Z)
        if best is None or d < best[0]:
            dx, dz = bx - ax, bz - az
            L = math.hypot(dx, dz) or 1.0
            nx, nz = dz / L, -dx / L
            if nx * mx + nz * mz < 0:
                nx, nz = -nx, -nz
            best = (d, mx, mz, math.atan2(nz, nx), math.atan2(dz, dx), L)
    return best[1:]  # (mx, mz, normal_yaw, tangent_yaw, edge_len)


# ---------------------------------------------------------------------------
# 2. SKOPJE MARRIOTT HOTEL (osm_223386513) - Bespoke Pass 04
# ---------------------------------------------------------------------------

def remodel_marriott(rings):
    oid = 223386513
    ring = rings[oid]
    cx, cz, loc = local_ring(ring)
    mb = MeshBuilder()

    # 7-story baroque-neoclassical body: double-height arched ground arcade, 3rd-floor balustrade wrap, Juliette railings
    total_h, lid = add_overdetailed_facade(
        mb, loc, floors=7, floor_h=3.45, ground_h=5.4,
        wall_col=CREAM, trim_col=CREAM_W, glass_col=GLASS_BLUE,
        bay_w=3.2, pilasters=True, arched_ground=True, pediments=True,
        balconies_floor=2, juliette=True, balustrade=True, urns=True, cornice_h=0.78,
        roof_hvac=False,
    )

    # Exact square-facing NE grand entrance bay (matching 0ff696b3, 2719086f, e1857278!)
    mx, mz, nyaw, tyaw, _ = find_square_facing_point(loc, cx, cz)
    nx, nz = math.cos(nyaw), math.sin(nyaw)
    tx, tz = math.cos(tyaw), math.sin(tyaw)

    # 1. Black curved domed entrance canopy + glazed vestibule doors centered on square frontage
    ex, ez = mx + nx * 1.15, mz + nz * 1.15
    mb.lathe(ex, ez, [(2.6, 3.65), (2.4, 4.35), (1.5, 4.95), (0.2, 5.20)], IRON, n=22, mat=1)
    mb.box(mx + nx * 0.35, 0.0, mz + nz * 0.35, 4.4, 3.7, 0.65, GLASS_WARM, yaw=tyaw, mat=2, light=lid)

    # 2. Ornate baroque scrollwork relief & circular white-faced gilded facade clock directly above canopy!
    cx_cl, cz_cl = mx + nx * 0.42, mz + nz * 0.42
    mb.box(cx_cl, 5.35, cz_cl, 9.6, 3.8, 0.45, CREAM_W, yaw=tyaw)
    # Sculpted baroque scroll crest above clock
    mb.box(mx + nx * 0.56, 8.85, mz + nz * 0.56, 5.2, 0.72, 0.48, CREAM_D, yaw=tyaw)
    # Circular clock ring & illuminated white clock face + black hands
    mb.ellipsoid((mx + nx * 0.64, 7.15, mz + nz * 0.64), (nx, 0, nz), 0.24, 1.18, 1.18, GOLD, st=8, sl=18, mat=1)
    mb.ellipsoid((mx + nx * 0.74, 7.15, mz + nz * 0.74), (nx, 0, nz), 0.14, 0.96, 0.96, CREAM_W, st=6, sl=16, mat=2, light=lid + 1)

    # 3. Warm upward architectural cornice lighting along the 3rd-floor balcony & ground arches (matching e1857278 night!)
    for s in (-14, -9, -4.5, 0, 4.5, 9, 14):
        mb.box(mx + tx * s + nx * 1.15, 8.85, mz + tz * s + nz * 1.15, 2.2, 0.16, 0.22, GLASS_WARM, yaw=tyaw, mat=2, light=lid + 3)

    # 4. TRANSPARENT CURVED BLACK-STEEL-AND-GLASS BARREL-VAULT ROOF over recessed illuminated penthouse (matching 6c6f2dc3!)
    # Recessed glazed 8th-floor penthouse core visible INSIDE the steel rib cage
    pent_inset = [(x * 0.76, z * 0.76) for x, z in loc]
    mb.prism(pent_inset, total_h, total_h + 5.6, GLASS_BLUE, mat=2, light=lid + 4, top=True, bottom=False)
    # Horizontal silver penthouse slab rings
    for yh in (total_h + 2.8, total_h + 5.5):
        mb.prism([(x * 0.78, z * 0.78) for x, z in loc], yh, yh + 0.24, MULLION_M, mat=1, top=True, bottom=False)

    # Open arched black-steel exoskeleton ribs curving over the glass penthouse (NO opaque solid black blob!)
    dcx, dcz = 2.0, 1.5
    sx_d, sz_d = 1.16, 0.80
    n_ribs = 22
    for k in range(n_ribs):
        a = math.tau * k / n_ribs
        ca, sa = math.cos(a), math.sin(a)
        pts = [
            (dcx + 16.4 * sx_d * ca, total_h + 0.1, dcz + 16.4 * sz_d * sa),
            (dcx + 15.8 * sx_d * ca, total_h + 2.6, dcz + 15.8 * sz_d * sa),
            (dcx + 13.6 * sx_d * ca, total_h + 4.9, dcz + 13.6 * sz_d * sa),
            (dcx + 9.4 * sx_d * ca, total_h + 6.4, dcz + 9.4 * sz_d * sa),
            (dcx + 3.0 * sx_d * ca, total_h + 6.9, dcz + 3.0 * sz_d * sa),
        ]
        for s_i in range(len(pts) - 1):
            mb.tube(pts[s_i], pts[s_i + 1], 0.18, 0.15, IRON, n=6, mat=1)
    # 3 horizontal black-steel purlin rings tying the arched ribs together
    for rr, yy in ((16.2, total_h + 0.3), (15.5, total_h + 2.6), (13.4, total_h + 4.9), (9.4, total_h + 6.4)):
        for k in range(n_ribs):
            a0, a1 = math.tau * k / n_ribs, math.tau * (k + 1) / n_ribs
            mb.tube((dcx + rr * sx_d * math.cos(a0), yy, dcz + rr * sz_d * math.sin(a0)),
                    (dcx + rr * sx_d * math.cos(a1), yy, dcz + rr * sz_d * math.sin(a1)), 0.13, 0.13, IRON, n=6, mat=1)

    return write_ultra_asset(
        mb, "osm_223386513_Marriott_Hotel", cx, cz, ring,
        address="Skopje Marriott Hotel", status="batch 1 pass 04 (bespoke)",
        freestanding=False, night_attr="_WINDOW_ID", emission_linear=(1.0, 0.82, 0.48),
    )


# ---------------------------------------------------------------------------
# 3. MAKEDONSKI TELEKOM HQ (osm_182149674) - Bespoke Pass 04
# ---------------------------------------------------------------------------

def remodel_telekom(rings):
    oid = 182149674
    ring = rings[oid]
    cx, cz, loc = local_ring(ring)
    mb = MeshBuilder()

    # Main dark-granite & reflective curtain-wall shell
    total_h, lid = add_overdetailed_facade(
        mb, loc, floors=6, floor_h=3.6, ground_h=4.6,
        wall_col=GRANITE_DARK, trim_col=GRANITE_CHAR, glass_col=GLASS_BLUE,
        bay_w=3.0, pilasters=False, curtain_wall=True, cornice_h=0.55, roof_hvac=True,
    )

    # 1. ICONIC SQUARE-FACING CYLINDRICAL DARK-GRANITE PROW (matching 7807ed89 close-up photo!)
    mx, mz, nyaw, tyaw, _ = find_square_facing_point(loc, cx, cz)
    nx, nz = math.cos(nyaw), math.sin(nyaw)
    tx, tz = math.cos(tyaw), math.sin(tyaw)
    # Center the monumental cylindrical prow drum right at the SW square-facing nose
    px, pz = mx - nx * 3.2, mz - nz * 3.2
    R_drum = 8.4

    # Recessed glazed ground entrance + 4 massive round dark-granite drum columns
    mb.lathe(px, pz, [(R_drum - 1.4, 0.0), (R_drum - 1.4, 4.4)], GLASS_WARM, n=28, mat=2, light=lid)
    for a_off in (-0.65, -0.22, 0.22, 0.65):
        aa = nyaw + a_off
        mb.lathe(px + (R_drum - 0.4) * math.cos(aa), pz + (R_drum - 0.4) * math.sin(aa),
                 [(0.62, 0.0), (0.62, 4.4)], GRANITE_CHAR, n=16)
    # Curved cantilevered dark-granite mezzanine band + curved panoramic 2nd-floor ribbon window!
    mb.lathe(px, pz, [(R_drum + 0.35, 4.4), (R_drum + 0.35, 5.55)], GRANITE_DARK, n=32)
    mb.lathe(px, pz, [(R_drum + 0.15, 5.55), (R_drum + 0.15, 8.20)], GLASS_BLUE, n=32, mat=2, light=lid + 1)
    mb.lathe(px, pz, [(R_drum + 0.35, 8.20), (R_drum + 0.35, 9.15)], GRANITE_DARK, n=32)

    # 4 COLOSSAL FULL-HEIGHT ROUND CYLINDRICAL DARK-GRANITE COLUMNS framing 3 recessed vertical blue-glass slots!
    mb.lathe(px, pz, [(R_drum - 1.0, 9.15), (R_drum - 1.0, total_h)], GLASS_BLUE, n=28, mat=2, light=lid + 2)
    for a_off in (-0.52, -0.18, 0.18, 0.52):
        aa = nyaw + a_off
        mb.lathe(px + (R_drum - 0.1) * math.cos(aa), pz + (R_drum - 0.1) * math.sin(aa),
                 [(0.68, 9.15), (0.68, total_h)], GRANITE_DARK, n=16)
    # Framing monumental dark-granite portal flanks on left & right of the 4 round columns
    for s in (-1, 1):
        aa = nyaw + s * 0.85
        mb.box(px + (R_drum - 0.4) * math.cos(aa), 9.15, pz + (R_drum - 0.4) * math.sin(aa),
               2.4, total_h - 9.15, 2.2, GRANITE_CHAR, yaw=nyaw)
    # Cantilevered circular dark-granite cornice ring + recessed clerestory + 2-tier silver-and-glass penthouse rotunda!
    mb.lathe(px, pz, [(R_drum + 0.8, total_h), (R_drum + 0.8, total_h + 1.8)], GRANITE_DARK, n=36)
    mb.lathe(px, pz, [(R_drum - 0.3, total_h + 1.8), (R_drum - 0.3, total_h + 3.2)], GLASS_BLUE, n=32, mat=2, light=lid + 3)
    mb.lathe(px, pz, [(R_drum + 0.5, total_h + 3.2), (R_drum + 0.5, total_h + 4.4)], GRANITE_CHAR, n=36)
    mb.lathe(px, pz, [(R_drum - 0.6, total_h + 4.4), (R_drum - 0.6, total_h + 8.8)], GLASS_BLUE, n=32, mat=2, light=lid + 4)
    mb.lathe(px, pz, [(R_drum - 0.3, total_h + 8.6), (R_drum - 0.3, total_h + 9.2)], MULLION_M, n=32, mat=1)

    # 2. THREE PROJECTING CANTILEVERED GLASS CURTAIN-WALL BOXES along the Vardar riverfront (matching 0078ded2!)
    arr = np.asarray(loc, np.float64)
    n_i = int(np.argmin(arr[:, 1]))
    rn_x, rn_z = float(arr[n_i, 0]), float(arr[n_i, 1])
    for k, bw in enumerate((7.5, 8.5, 9.5)):
        bx = rn_x - 10.0 + k * 10.5
        bz = rn_z + 1.8 + k * 2.2
        mb.box(bx, 5.0, bz, bw, total_h - 6.0, 3.2, GLASS_DARK, yaw=-0.38, mat=2, light=lid + 6 + k)
    # Sloped dark-granite mansard attic story
    scaled_top = [(x * 0.90, z * 0.90) for x, z in loc]
    mb.prism(scaled_top, total_h, total_h + 3.2, GRANITE_CHAR, top=True, bottom=False)

    return write_ultra_asset(
        mb, "osm_182149674_Makedonski_Telekom", cx, cz, ring,
        address="Makedonski Telekom HQ", status="batch 1 pass 04 (bespoke)",
        freestanding=False, night_attr="_WINDOW_ID", emission_linear=(1.0, 0.84, 0.54),
    )


def main():
    rings = load_osm_rings()
    remodel_marriott(rings)
    remodel_telekom(rings)


if __name__ == "__main__":
    main()
