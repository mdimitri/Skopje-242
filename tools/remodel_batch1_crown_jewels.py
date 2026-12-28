"""Batch 1 Bespoke Architectural Remodel (Pass 04) for the 4 Macedonia Square Crown Jewels.

Independently models each building to match its audited real-life reference photos:
  1. osm_1363071273_Ristic_Palace     - Curved ochre/cream 1926 facade, rooftop statues, attic gable, arched SKOPSKO sign, cafe awnings
  2. osm_223386513_Marriott_Hotel     - Centered domed entrance canopy & gilded clock, transparent ribbed glass-steel barrel vault + glazed penthouse, M MARRIOTT crest, night cornice uplights
  3. osm_182149674_Makedonski_Telekom - Iconic cylindrical dark-granite front prow w/ 4 colossal round columns, curved ribbon window, 3 projecting riverfront glass boxes, stepped rotunda, magenta T
  4. osm_411092501_Officers_Hall      - Protruding semicircular corner rotunda, 5-arch double-height Vardar colonnade loggia, open 14-col Ionic belvedere, 4-clock corbelled watchtower & flagpole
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
    CREAM, CREAM_W, CREAM_D, OCHRE, OCHRE_D, STONE_L, STONE_M,
    GRANITE_DARK, GRANITE_CHAR, GLASS_BLUE, GLASS_DARK, GLASS_WARM,
    MULLION_W, MULLION_M, IRON, ROOF_SLATE, NEON_GREEN, NEON_MAGENTA,
    NEON_RED, GOLD, AWNING,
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


# Crisp 5x7 pixel-grid uppercase & digit font for big 3D rooftop neon billboards ("SKOPJE 242")
FONT_5X7 = {
    "S": ["01110", "10001", "10000", "01110", "00001", "10001", "01110"],
    "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "J": ["00111", "00010", "00010", "00010", "10010", "10010", "01100"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "2": ["01110", "10001", "00001", "00110", "01000", "10000", "11111"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    " ": ["00000", "00000", "00000", "00000", "00000", "00000", "00000"],
}


def add_neon_text(mb: MeshBuilder, text, cx, y0, cz, tyaw, nyaw, px_w=0.22, px_h=0.28, depth=0.24, col=CREAM_W, light=1):
    """Build crisp 3D raised glowing block letters facing outward along nyaw."""
    tx, tz = math.cos(tyaw), math.sin(tyaw)
    nx, nz = math.cos(nyaw), math.sin(nyaw)
    char_step = 6.2 * px_w
    total_w = len(text) * char_step - 1.2 * px_w
    # Determine sign so text reads left-to-right when viewed from outside (+normal)
    # Cross(up=(0,1,0), normal=(nx,0,nz)) = (nz, 0, -nx) points right for a viewer facing -normal
    rx, rz = nz, -nx
    if rx * tx + rz * tz < 0:
        tx, tz = -tx, -tz
    for ci, ch in enumerate(text.upper()):
        grid = FONT_5X7.get(ch, FONT_5X7[" "])
        u_char = -total_w * 0.5 + ci * char_step
        for r_idx, row in enumerate(grid):
            y_row = y0 + (6 - r_idx) * px_h
            for c_idx, bit in enumerate(row):
                if bit == "1":
                    u = u_char + (c_idx + 0.5) * px_w
                    px = cx + tx * u + nx * (depth * 0.5)
                    pz = cz + tz * u + nz * (depth * 0.5)
                    mb.box(px, y_row, pz, px_w * 0.98, px_h * 0.98, depth, col, yaw=tyaw, mat=2, light=light)


def add_rooftop_statue(mb: MeshBuilder, x, y0, z, yaw, scale=1.0, col=CREAM_W):
    """Classical sculpted stone rooftop caryatid/urn figure (for Ristic Palace & Officers' Hall)."""
    mb.box(x, y0, z, 0.62 * scale, 0.45 * scale, 0.62 * scale, CREAM_D, yaw=yaw)
    by = y0 + 0.45 * scale
    mb.lathe(x, z, [
        (0.28 * scale, by), (0.22 * scale, by + 0.75 * scale),
        (0.30 * scale, by + 1.35 * scale), (0.14 * scale, by + 1.55 * scale),
    ], col, n=12)
    mb.sphere((x, by + 1.72 * scale, z), 0.16 * scale, col, st=6, sl=10)


# ---------------------------------------------------------------------------
# 1. RISTIC PALACE (osm_1363071273) - Bespoke Pass 04
# ---------------------------------------------------------------------------

def remodel_ristic_palace(rings):
    oid = 1363071273
    ring = rings[oid]
    cx, cz, loc = local_ring(ring)
    mb = MeshBuilder()

    # Base 5-story ochre-and-cream classical facade with arched ground shopfronts & paired mullions
    total_h, lid = add_overdetailed_facade(
        mb, loc, floors=5, floor_h=3.45, ground_h=4.6,
        wall_col=OCHRE, trim_col=CREAM_W, glass_col=GLASS_BLUE,
        bay_w=2.65, pilasters=True, arched_ground=True, rusticated_ground=True,
        pediments=True, balconies_floor=3, juliette=True,
        balustrade=True, urns=False, cornice_h=0.72,
    )

    # Identify exact square-facing NE frontage
    mx, mz, nyaw, tyaw, _ = find_square_facing_point(loc, cx, cz)
    nx, nz = math.cos(nyaw), math.sin(nyaw)
    tx, tz = math.cos(tyaw), math.sin(tyaw)

    # Ground-floor dark sloped cafe awnings along square-facing shopfronts
    for s in (-5.5, -1.8, 1.8, 5.5):
        px, pz = mx + tx * s + nx * 0.9, mz + tz * s + nz * 0.9
        mb.box(px, 3.35, pz, 3.1, 0.22, 1.75, AWNING, yaw=tyaw)

    # Ornate carved baroque central attic gable & 6 sculpted rooftop cornice statues (matching 202cdd7b night photo!)
    mb.box(mx + nx * 0.15, total_h + 0.95, mz + nz * 0.15, 7.6, 1.85, 0.65, CREAM_W, yaw=tyaw)
    mb.box(mx + nx * 0.20, total_h + 2.80, mz + nz * 0.20, 4.4, 0.85, 0.55, CREAM_W, yaw=tyaw)
    for s in (-7.2, -4.4, -2.0, 2.0, 4.4, 7.2):
        add_rooftop_statue(mb, mx + tx * s + nx * 0.18, total_h + 0.95, mz + tz * s + nz * 0.18, nyaw, scale=0.95, col=CREAM_W)

    # Iconic arched-top rooftop neon billboard saying "SKOPJE 242" in big glowing 3D letters on a steel truss!
    sx, sz = mx - nx * 0.85, mz - nz * 0.85
    # Steel support trusses
    for s in (-6.2, -3.1, 0.0, 3.1, 6.2):
        mb.box(sx + tx * s, total_h + 0.08, sz + tz * s, 0.20, 2.5, 0.20, IRON, yaw=tyaw, mat=1)
    # Deep dark-green & gold-trimmed rooftop billboard backing panel (14.4m wide x 3.2m tall!)
    mb.box(sx, total_h + 2.15, sz, 14.4, 3.25, 0.44, (14, 58, 28), yaw=tyaw, mat=1)
    mb.box(sx, total_h + 5.35, sz, 8.6, 0.72, 0.44, (14, 58, 28), yaw=tyaw, mat=1)
    # Glowing emerald top/bottom neon border bars
    mb.box(sx + nx * 0.24, total_h + 2.22, sz + nz * 0.24, 14.0, 0.16, 0.16, NEON_GREEN, yaw=tyaw, mat=2, light=lid)
    mb.box(sx + nx * 0.24, total_h + 5.18, sz + nz * 0.24, 14.0, 0.16, 0.16, NEON_GREEN, yaw=tyaw, mat=2, light=lid)
    # Big 3D raised glowing white/gold letters: "SKOPJE 242" (front & back so readable from every angle!)
    add_neon_text(mb, "SKOPJE 242", sx + nx * 0.24, total_h + 2.68, sz + nz * 0.24, tyaw, nyaw,
                  px_w=0.22, px_h=0.32, depth=0.26, col=CREAM_W, light=lid + 1)
    add_neon_text(mb, "SKOPJE 242", sx - nx * 0.24, total_h + 2.68, sz - nz * 0.24, tyaw, nyaw + math.pi,
                  px_w=0.22, px_h=0.32, depth=0.26, col=CREAM_W, light=lid + 1)

    # Warm golden architectural uplight strip under the main cornice (gives Ristic its iconic night glow!)
    mb.box(mx + nx * 0.30, total_h - 0.55, mz + nz * 0.30, 16.0, 0.16, 0.18, GLASS_WARM, yaw=tyaw, mat=2, light=lid + 2)

    return write_ultra_asset(
        mb, "osm_1363071273_Ristic_Palace", cx, cz, ring,
        address="Ristic Palace (Macedonia Square)", status="batch 1 pass 04 (bespoke)",
        freestanding=False, night_attr="_WINDOW_ID", emission_linear=(1.0, 0.82, 0.44),
    )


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
    # Red glowing cafe script fascia right above 3rd-floor cornice (matching 6c6f2dc3!)
    mb.box(mx + nx * 1.25, 11.8, mz + nz * 1.25, 11.5, 0.75, 0.22, NEON_RED, yaw=tyaw, mat=2, light=lid + 2)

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

    # Slender illuminated "M MARRIOTT" rooftop crest letters (NOT a thick red block!)
    rx, rz = dcx + nx * 10.5, dcz + nz * 10.5
    mb.box(rx - tx * 4.4, total_h + 7.1, rz - tz * 4.4, 1.4, 1.45, 0.20, NEON_RED, yaw=tyaw, mat=2, light=lid + 5)
    for k in range(7):
        s = -2.4 + k * 1.15
        mb.box(rx + tx * s, total_h + 7.1, rz + tz * s, 0.65, 1.05, 0.18, CREAM_W, yaw=tyaw, mat=2, light=lid + 6)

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

    # Glowing magenta "T" + 4 dots directly above the curved 2nd-floor window on the front prow!
    tpx, tpz = px + (R_drum + 0.55) * nx, pz + (R_drum + 0.55) * nz
    mb.box(tpx, 9.4, tpz, 0.72, 3.0, 0.35, NEON_MAGENTA, yaw=tyaw, mat=2, light=lid + 5)
    mb.box(tpx, 11.8, tpz, 2.8, 0.68, 0.35, NEON_MAGENTA, yaw=tyaw, mat=2, light=lid + 5)
    for s in (-1.3, 1.3):
        mb.box(tpx + tx * s, 10.6, tpz + tz * s, 0.45, 0.45, 0.35, NEON_MAGENTA, yaw=tyaw, mat=2, light=lid + 5)

    # 2. THREE PROJECTING CANTILEVERED GLASS CURTAIN-WALL BOXES along the Vardar riverfront (matching 0078ded2!)
    arr = np.asarray(loc, np.float64)
    n_i = int(np.argmin(arr[:, 1]))
    rn_x, rn_z = float(arr[n_i, 0]), float(arr[n_i, 1])
    for k, bw in enumerate((7.5, 8.5, 9.5)):
        bx = rn_x - 10.0 + k * 10.5
        bz = rn_z + 1.8 + k * 2.2
        mb.box(bx, 5.0, bz, bw, total_h - 6.0, 3.2, GLASS_DARK, yaw=-0.38, mat=2, light=lid + 6 + k)
    # Bright magenta ground entrance fascia along riverfront
    mb.box(rn_x - 2.0, 3.8, rn_z + 0.5, 16.0, 0.55, 1.4, NEON_MAGENTA, yaw=-0.38, mat=2, light=lid + 10)
    # Sloped dark-granite mansard attic story + large glowing rooftop magenta "T"
    scaled_top = [(x * 0.90, z * 0.90) for x, z in loc]
    mb.prism(scaled_top, total_h, total_h + 3.2, GRANITE_CHAR, top=True, bottom=False)
    mb.box(8.0, total_h + 3.4, -8.0, 1.15, 4.9, 0.55, NEON_MAGENTA, yaw=-0.55, mat=2, light=lid + 11)
    mb.box(8.0, total_h + 7.2, -8.0, 4.5, 1.05, 0.55, NEON_MAGENTA, yaw=-0.55, mat=2, light=lid + 11)

    return write_ultra_asset(
        mb, "osm_182149674_Makedonski_Telekom", cx, cz, ring,
        address="Makedonski Telekom HQ", status="batch 1 pass 04 (bespoke)",
        freestanding=False, night_attr="_WINDOW_ID", emission_linear=(1.0, 0.84, 0.54),
    )


# ---------------------------------------------------------------------------
# 4. OFFICERS' HALL / OFICERSKI DOM (osm_411092501) - Bespoke Pass 04
# ---------------------------------------------------------------------------

def remodel_officers_hall(rings):
    oid = 411092501
    ring = rings[oid]
    cx, cz, loc = local_ring(ring)
    mb = MeshBuilder()

    # Main 4-story neoclassical palace wings with rusticated arched ground floor & pitched roof ridge
    total_h, lid = add_overdetailed_facade(
        mb, loc, floors=4, floor_h=4.1, ground_h=5.2,
        wall_col=STONE_L, trim_col=CREAM_W, glass_col=GLASS_BLUE,
        bay_w=3.2, pilasters=True, arched_ground=True, rusticated_ground=True,
        pediments=True, balconies_floor=1, balustrade=True, urns=True, cornice_h=0.78,
        roof_hvac=False,
    )
    # Classical hipped roof massing behind rooftop balustrade
    mb.prism([(x * 0.82, z * 0.82) for x, z in loc], total_h + 0.1, total_h + 2.8, ROOF_SLATE, top=True, bottom=False)

    # 1. PROTRUDING SEMICIRCULAR CORNER ROTUNDA facing Macedonia Square (matching 3730d585 photo!)
    mx, mz, nyaw, tyaw, _ = find_square_facing_point(loc, cx, cz)
    nx, nz = math.cos(nyaw), math.sin(nyaw)
    tx, tz = math.cos(tyaw), math.sin(tyaw)
    rx, rz = mx - nx * 2.5, mz - nz * 2.5

    # Rusticated ground rotunda drum + upper piano nobile rotunda drum with 8 giant fluted Ionic columns
    mb.lathe(rx, rz, [(9.2, 0.0), (9.2, 5.2), (9.5, 5.5)], STONE_M, n=32)
    mb.lathe(rx, rz, [(8.6, 5.5), (8.6, total_h), (9.1, total_h + 0.6)], STONE_L, n=32)
    for k in range(10):
        a = nyaw - 1.35 + k * (2.70 / 9.0)
        mb.fluted_column(rx + 8.85 * math.cos(a), 5.5, rz + 8.85 * math.sin(a), 0.42, 0.36, total_h - 5.5, flutes=14, col=CREAM_W)
        # Tall arched rotunda windows between giant columns
        if k < 9:
            am = a + 0.15
            mb.box(rx + 8.55 * math.cos(am), 7.2, rz + 8.55 * math.sin(am), 0.25, 4.2, 1.65, GLASS_BLUE, yaw=am, mat=2, light=lid + k)
            mb.box(rx + 8.55 * math.cos(am), 12.6, rz + 8.55 * math.sin(am), 0.25, 3.6, 1.55, GLASS_BLUE, yaw=am, mat=2, light=lid + 10 + k)

    # Semicircular balustraded roof terrace + open 14-column circular Ionic belvedere drum
    mb.lathe(rx, rz, [(5.4, total_h + 0.5), (5.4, total_h + 5.4)], STONE_L, n=28)
    mb.lathe(rx, rz, [(7.8, total_h + 5.35), (8.1, total_h + 5.85)], CREAM_W, n=32)
    for k in range(14):
        a = math.tau * k / 14.0
        mb.fluted_column(rx + 6.9 * math.cos(a), total_h + 0.6, rz + 6.9 * math.sin(a), 0.35, 0.30, 4.75, flutes=12, col=CREAM_W)

    # Tall square baroque-neoclassical corner watchtower with 4 ILLUMINATED CIRCULAR CLOCK FACES, twin arched windows, corbelled cornice & flagpole!
    tw = 8.8
    mb.box(rx, total_h + 5.85, rz, tw, 9.2, tw, STONE_L, yaw=tyaw)
    mb.box(rx, total_h + 14.55, rz, tw + 1.5, 0.95, tw + 1.5, CREAM_W, yaw=tyaw)
    mb.box(rx, total_h + 15.50, rz, tw + 0.4, 0.95, tw + 0.4, CREAM_D, yaw=tyaw)
    # Flagpole crowning the watchtower
    mb.tube((rx, total_h + 16.4, rz), (rx, total_h + 23.0, rz), 0.12, 0.05, IRON, n=8, mat=1)
    mb.flag(rx, total_h + 23.0, rz, 2.0)                           # the national flag: the game draws the cloth
    for k in range(4):
        a = tyaw + k * math.pi / 2.0
        ca, sa = math.cos(a), math.sin(a)
        # Twin arched belvedere windows
        for s in (-1.2, 1.2):
            wx_ = rx + (tw * 0.5 + 0.08) * ca - s * sa
            wz_ = rz + (tw * 0.5 + 0.08) * sa + s * ca
            mb.box(wx_, total_h + 7.8, wz_, 0.18, 3.0, 1.35, GLASS_BLUE, yaw=a, mat=2, light=lid + 25 + k)
        # Illuminated circular tower clock face on each of the 4 faces (matching 098ad6e7 historic photo!)
        mb.ellipsoid((rx + (tw * 0.5 + 0.14) * ca, total_h + 12.6, rz + (tw * 0.5 + 0.14) * sa),
                     (ca, 0, sa), 0.18, 1.15, 1.15, GOLD, st=6, sl=14, mat=1)
        mb.ellipsoid((rx + (tw * 0.5 + 0.22) * ca, total_h + 12.6, rz + (tw * 0.5 + 0.22) * sa),
                     (ca, 0, sa), 0.10, 0.92, 0.92, CREAM_W, st=6, sl=14, mat=2, light=lid + 30 + k)

    # 2. GRAND 5-ARCH DOUBLE-HEIGHT VARDAR RIVERFRONT COLONNADE LOGGIA (matching 098ad6e7!)
    arr = np.asarray(loc, np.float64)
    ne_i = int(np.argmax(arr[:, 0] - arr[:, 1]))
    lx, lz = float(arr[ne_i, 0]), float(arr[ne_i, 1])
    for k in range(6):
        s = -10.0 + k * 4.0
        mb.fluted_column(lx + tx * s * 0.5 + 1.5, 0.4, lz + tz * s * 0.5 - 1.5, 0.52, 0.44, 11.2, flutes=14, col=CREAM_W)

    return write_ultra_asset(
        mb, "osm_411092501_Officers_Hall", cx, cz, ring,
        address="Officers' Hall (Oficerski Dom)", status="batch 1 pass 04 (bespoke)",
        freestanding=False, night_attr="_WINDOW_ID", emission_linear=(1.0, 0.84, 0.52),
    )


def main():
    rings = load_osm_rings()
    remodel_ristic_palace(rings)
    remodel_marriott(rings)
    remodel_telekom(rings)
    remodel_officers_hall(rings)


if __name__ == "__main__":
    main()
