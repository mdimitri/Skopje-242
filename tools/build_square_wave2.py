"""Generate Wave 2 Overdetailed Ultra GLB assets (Pass 03) for all iconic buildings adjoining Macedonia Square
plus extended continuous urban pedestrian promenades (Ulica Makedonija, Pella Square/Porta approach, GTC Entrance/Kej 13 Noemvri).

Upgrades in Pass 03:
  - True recessed window architrave surrounds, paired casement mullions & transoms, sill brackets, classical pediments
  - Semicircular arched ground-floor arcades with voussoir rings & keystones on classical buildings
  - Rusticated ground courses, rooftop urns/finials, HVAC/skylight roof detail
  - Hero bespoke features: Marriott rococo clock cartouche + domed canopy + mansard dormers, Ristic rooftop statues +
    SKOPSKO neon truss, Telekom 3 projecting glass cantilever bays + 4 corner granite fins + magenta entrance canopy,
    Officers' Hall rusticated arched loggia + open 14-column Ionic belvedere + corbelled watchtower
  - Extended continuous tessellated granite promenade pavings & vintage lampposts beyond the square ring
"""
import json
import math
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))
import geo  # noqa: E402
from square_kit import MeshBuilder, write_ultra_asset  # noqa: E402

CREAM = (232, 224, 206)
CREAM_W = (242, 236, 222)
CREAM_D = (204, 194, 174)
OCHRE = (218, 184, 124)
OCHRE_D = (186, 152, 98)
STONE_L = (224, 218, 204)
STONE_M = (180, 174, 162)
GRANITE_DARK = (58, 62, 68)
GRANITE_CHAR = (42, 46, 52)
GLASS_BLUE = (44, 72, 96)
GLASS_DARK = (28, 40, 54)
GLASS_WARM = (244, 214, 150)
MULLION_W = (236, 232, 224)
MULLION_M = (128, 134, 142)
IRON = (32, 36, 40)
ROOF_SLATE = (78, 86, 96)
NEON_GREEN = (52, 236, 92)
NEON_MAGENTA = (238, 26, 140)
NEON_BLUE = (48, 158, 255)
NEON_RED = (234, 46, 42)
GOLD = (210, 176, 84)
AWNING = (62, 46, 40)


def load_osm_rings():
    data = json.load(open(ROOT / "data/osm/buildings.json", encoding="utf-8"))
    by_id = {}
    for e in data["elements"]:
        g = e.get("geometry")
        if not g:
            continue
        pts = [geo.project(p["lat"], p["lon"]) for p in g]
        if len(pts) > 2 and pts[0] == pts[-1]:
            pts = pts[:-1]
        arr = np.asarray(pts, np.float64)
        area = 0.5 * np.sum(arr[:, 0] * np.roll(arr[:, 1], -1) - arr[:, 1] * np.roll(arr[:, 0], -1))
        if area < 0:
            pts = pts[::-1]
        by_id[e["id"]] = pts
    return by_id


def local_ring(ring):
    arr = np.asarray(ring, np.float64)
    cx, cz = float(arr[:, 0].mean()), float(arr[:, 1].mean())
    return cx, cz, [(x - cx, z - cz) for x, z in ring]


def add_overdetailed_facade(
    mb: MeshBuilder,
    loc_pts,
    floors: int,
    floor_h: float,
    ground_h: float,
    wall_col,
    trim_col,
    glass_col,
    *,
    bay_w=3.0,
    pilasters=True,
    arched_ground=False,
    rusticated_ground=False,
    pediments=False,
    balconies_floor=None,
    juliette=False,
    curtain_wall=False,
    cornice_h=0.62,
    balustrade=False,
    urns=False,
    roof_hvac=True,
    light_start=1,
):
    """High-detail architectural perimeter articulation with recessed reveals, mullions, arches, quoins & roof detail."""
    n = len(loc_pts)
    total_h = ground_h + (floors - 1) * floor_h
    mb.prism(loc_pts, 0.0, total_h, wall_col, top=True, bottom=True)

    # Dark waterproof roof membrane inset slightly inside parapet
    roof_inset = [(x * 0.94, z * 0.94) for x, z in loc_pts]
    mb.prism(roof_inset, total_h, total_h + 0.08, ROOF_SLATE, top=True, bottom=False)
    if roof_hvac:
        # Mechanical penthouse / skylight units on roof so aerial views look authentic
        mb.box(0.0, total_h + 0.08, 0.0, 5.2, 1.45, 3.8, STONE_M)
        mb.box(0.0, total_h + 1.53, 0.0, 5.5, 0.14, 4.1, ROOF_SLATE)
        for sx in (-1.6, 1.6):
            mb.box(sx, total_h + 0.08, 3.2, 1.2, 0.85, 1.1, MULLION_M, mat=1)

    lid = light_start
    for i in range(n):
        ax, az = loc_pts[i]
        bx, bz = loc_pts[(i + 1) % n]
        dx, dz = bx - ax, bz - az
        L = math.hypot(dx, dz)
        if L < 1.6:
            continue
        tx, tz = dx / L, dz / L
        nx, nz = tz, -tx
        mx, mz = (ax + bx) * 0.5, (az + bz) * 0.5
        if nx * mx + nz * mz < 0:
            nx, nz = -nx, -nz
        yaw = math.atan2(dz, dx)

        # Ground plinth & rustication courses
        mb.box(mx + nx * 0.09, 0.0, mz + nz * 0.09, L + 0.16, 0.45, 0.22, STONE_M, yaw=yaw)
        if rusticated_ground:
            for ry in np.arange(0.75, ground_h - 0.35, 0.58):
                mb.box(mx + nx * 0.08, float(ry), mz + nz * 0.08, L + 0.14, 0.10, 0.18, CREAM_D, yaw=yaw)

        # Horizontal stringcourses at ground top, mid-building & grand stepped rooftop cornice
        mb.box(mx + nx * 0.14, ground_h - 0.22, mz + nz * 0.14, L + 0.28, 0.32, 0.30, trim_col, yaw=yaw)
        if floors >= 5:
            ymid = ground_h + 2 * floor_h - 0.12
            mb.box(mx + nx * 0.11, ymid, mz + nz * 0.11, L + 0.22, 0.18, 0.24, trim_col, yaw=yaw)
        # Stepped classical entablature & dentil cornice
        mb.box(mx + nx * 0.16, total_h - cornice_h * 0.85, mz + nz * 0.16, L + 0.32, cornice_h * 0.40, 0.34, trim_col, yaw=yaw)
        mb.box(mx + nx * 0.28, total_h - cornice_h * 0.45, mz + nz * 0.28, L + 0.56, cornice_h * 0.48, 0.58, trim_col, yaw=yaw)
        # Dentil blocks along underside of cornice
        if not curtain_wall:
            ndent = max(2, int(L / 0.85))
            for k in range(ndent):
                t = (k + 0.5) / ndent
                mb.box(ax + dx * t + nx * 0.22, total_h - cornice_h * 0.62, az + dz * t + nz * 0.22,
                       0.22, 0.18, 0.24, CREAM_D, yaw=yaw)

        # Parapet or sculpted stone balustrade with corner pedestals & decorative urns
        if balustrade:
            mb.box(mx + nx * 0.09, total_h, mz + nz * 0.09, L, 0.22, 0.30, trim_col, yaw=yaw)
            mb.box(mx + nx * 0.09, total_h + 0.92, mz + nz * 0.09, L, 0.16, 0.34, trim_col, yaw=yaw)
            nb = max(2, int(L / 0.50))
            for k in range(nb):
                t = (k + 0.5) / nb
                px, pz = ax + dx * t + nx * 0.09, az + dz * t + nz * 0.09
                mb.box(px, total_h + 0.22, pz, 0.12, 0.70, 0.14, wall_col, yaw=yaw)
            if urns:
                mb.box(ax + nx * 0.10, total_h, az + nz * 0.10, 0.52, 1.15, 0.52, trim_col, yaw=yaw)
                mb.lathe(ax + nx * 0.10, az + nz * 0.10, [
                    (0.16, total_h + 1.15), (0.24, total_h + 1.48), (0.12, total_h + 1.72), (0.18, total_h + 1.85)
                ], CREAM_W, n=10)
        else:
            mb.box(mx + nx * 0.06, total_h, mz + nz * 0.06, L + 0.12, 0.85, 0.26, trim_col, yaw=yaw)

        # Balconies wrap on specified floor (e.g. Marriott 3rd floor, Officers' Hall 2nd floor)
        if balconies_floor is not None and 1 <= balconies_floor < floors:
            yb = ground_h + (balconies_floor - 1) * floor_h
            mb.box(mx + nx * 0.62, yb - 0.14, mz + nz * 0.62, L + 0.24, 0.24, 1.24, trim_col, yaw=yaw)
            mb.box(mx + nx * 1.15, yb + 0.88, mz + nz * 1.15, L + 0.24, 0.14, 0.20, trim_col, yaw=yaw)
            nb = max(2, int(L / 0.55))
            for k in range(nb):
                t = (k + 0.5) / nb
                px, pz = ax + dx * t + nx * 1.15, az + dz * t + nz * 1.15
                mb.box(px, yb + 0.10, pz, 0.11, 0.78, 0.13, wall_col, yaw=yaw)

        # Architectural window bays
        nbays = max(1, int(round(L / bay_w)))
        bw = L / nbays
        for b in range(nbays):
            t = (b + 0.5) / nbays
            bx_, bz_ = ax + dx * t, az + dz * t

            # Ground-floor shopfront or semicircular arched arcade bay
            gw = bw * 0.68
            gh = ground_h - 0.78
            mb.box(bx_ + nx * 0.05, 0.28, bz_ + nz * 0.05, gw, gh, 0.12, glass_col, yaw=yaw, mat=2, light=lid)
            # Shopfront mullion crossbar & frame
            mb.box(bx_ + nx * 0.11, 0.28 + gh * 0.68, bz_ + nz * 0.11, gw, 0.09, 0.12, MULLION_W if not curtain_wall else MULLION_M, yaw=yaw, mat=1)
            mb.box(bx_ + nx * 0.11, 0.28, bz_ + nz * 0.11, 0.09, gh, 0.12, MULLION_W if not curtain_wall else MULLION_M, yaw=yaw, mat=1)
            if arched_ground:
                # Semicircular moulded voussoir arch ring & keystone above ground bay
                arch_y = 0.28 + gh * 0.70
                arch_r = gw * 0.52
                for ak in range(7):
                    aa = math.pi * ak / 6.0
                    au = arch_r * math.cos(aa)
                    ay = arch_y + arch_r * 0.55 * math.sin(aa)
                    mb.box(bx_ + tx * au + nx * 0.16, ay, bz_ + tz * au + nz * 0.16,
                           0.34, 0.24, 0.24, trim_col, yaw=yaw)
                # Central keystone
                mb.box(bx_ + nx * 0.20, arch_y + arch_r * 0.56, bz_ + nz * 0.20, 0.26, 0.42, 0.30, CREAM_W, yaw=yaw)
            else:
                mb.box(bx_ + nx * 0.14, ground_h - 0.48, bz_ + nz * 0.14, gw + 0.24, 0.20, 0.22, trim_col, yaw=yaw)
            lid += 1

            # Upper floor articulated windows
            for fl in range(1, floors):
                yf = ground_h + (fl - 1) * floor_h
                if curtain_wall:
                    # Multi-pane curtain-wall glass bay with vertical + horizontal metallic mullions
                    mb.box(bx_ + nx * 0.07, yf + 0.26, bz_ + nz * 0.07, bw * 0.88, floor_h - 0.48, 0.12, glass_col, yaw=yaw, mat=2, light=lid)
                    mb.box(bx_ + nx * 0.13, yf + floor_h * 0.52, bz_ + nz * 0.13, bw * 0.88, 0.08, 0.14, MULLION_M, yaw=yaw, mat=1)
                    mb.box(bx_ + nx * 0.13, yf + 0.26, bz_ + nz * 0.13, 0.08, floor_h - 0.48, 0.14, MULLION_M, yaw=yaw, mat=1)
                    mb.box(bx_ + nx * 0.15, yf + floor_h - 0.24, bz_ + nz * 0.15, bw, 0.26, 0.18, trim_col, yaw=yaw, mat=1)
                else:
                    ww = min(bw * 0.58, 1.82)
                    wh = floor_h * 0.62
                    wy = yf + 0.62
                    # Recessed glass pane
                    mb.box(bx_ + nx * 0.05, wy, bz_ + nz * 0.05, ww, wh, 0.10, glass_col, yaw=yaw, mat=2, light=lid)
                    # Paired white casement center mullion + upper transom bar
                    mb.box(bx_ + nx * 0.11, wy, bz_ + nz * 0.11, 0.08, wh, 0.10, MULLION_W, yaw=yaw)
                    mb.box(bx_ + nx * 0.11, wy + wh * 0.66, bz_ + nz * 0.11, ww, 0.075, 0.10, MULLION_W, yaw=yaw)
                    # Outer stone architrave jambs (left & right)
                    for side in (-1, 1):
                        mb.box(bx_ + tx * side * (ww * 0.5 + 0.08) + nx * 0.13, wy,
                               bz_ + tz * side * (ww * 0.5 + 0.08) + nz * 0.13, 0.16, wh, 0.20, trim_col, yaw=yaw)
                    # Projecting stone sill + twin console brackets
                    mb.box(bx_ + nx * 0.17, wy - 0.14, bz_ + nz * 0.17, ww + 0.36, 0.15, 0.28, trim_col, yaw=yaw)
                    for side in (-1, 1):
                        mb.box(bx_ + tx * side * (ww * 0.38) + nx * 0.15, wy - 0.32,
                               bz_ + tz * side * (ww * 0.38) + nz * 0.15, 0.14, 0.20, 0.22, CREAM_D, yaw=yaw)
                    # Header architrave + classical triangular/stepped pediment
                    mb.box(bx_ + nx * 0.18, wy + wh, bz_ + nz * 0.18, ww + 0.38, 0.17, 0.28, trim_col, yaw=yaw)
                    if pediments and fl < floors - 1:
                        mb.box(bx_ + nx * 0.22, wy + wh + 0.17, bz_ + nz * 0.22, ww * 0.82, 0.16, 0.26, CREAM_W, yaw=yaw)
                        mb.box(bx_ + nx * 0.23, wy + wh + 0.33, bz_ + nz * 0.23, ww * 0.46, 0.14, 0.24, CREAM_W, yaw=yaw)
                    # Ornate black wrought-iron Juliette railing with vertical bars
                    if juliette:
                        mb.box(bx_ + nx * 0.24, wy + 0.56, bz_ + nz * 0.24, ww + 0.10, 0.06, 0.06, IRON, yaw=yaw, mat=1)
                        mb.box(bx_ + nx * 0.24, wy + 0.05, bz_ + nz * 0.24, ww + 0.10, 0.06, 0.06, IRON, yaw=yaw, mat=1)
                        for rk in range(5):
                            rt = -0.42 + rk * 0.21
                            mb.box(bx_ + tx * rt * ww + nx * 0.24, wy + 0.06,
                                   bz_ + tz * rt * ww + nz * 0.24, 0.04, 0.52, 0.04, IRON, yaw=yaw, mat=1)
                lid += 1

        # Fluted classical pilasters with bases & capitals between bays
        if pilasters:
            for b in range(nbays + 1):
                t = b / nbays
                px, pz = ax + dx * t + nx * 0.15, az + dz * t + nz * 0.15
                mb.box(px, 0.0, pz, 0.38, total_h - 0.15, 0.30, trim_col, yaw=yaw)
                # Pilaster capital & base block
                mb.box(px + nx * 0.05, total_h - cornice_h - 0.35, pz + nz * 0.05, 0.52, 0.32, 0.38, CREAM_W, yaw=yaw)
                mb.box(px + nx * 0.04, 0.0, pz + nz * 0.04, 0.48, 0.55, 0.36, STONE_M, yaw=yaw)

    return total_h, lid


# ---------------------------------------------------------------------------
# 1. Ristic Palace (osm_1363071273) - Ochre/cream 1926 gem + rooftop statues + SKOPSKO
# ---------------------------------------------------------------------------

def build_ristic_palace(rings):
    oid = 1363071273
    ring = rings[oid]
    cx, cz, loc = local_ring(ring)
    mb = MeshBuilder()
    total_h, lid = add_overdetailed_facade(
        mb, loc, floors=6, floor_h=3.35, ground_h=4.5,
        wall_col=OCHRE, trim_col=CREAM, glass_col=GLASS_BLUE,
        bay_w=2.7, pilasters=True, arched_ground=True, rusticated_ground=True,
        pediments=True, balustrade=True, urns=True, cornice_h=0.68,
    )
    # Iconic glowing green "СКОПСКО" rooftop neon sign with steel truss & decorative parapet gable
    sign_yaw = -0.78
    mb.box(1.5, total_h + 1.05, -1.5, 9.8, 2.25, 0.45, (18, 78, 34), yaw=sign_yaw, mat=1)
    mb.box(1.5, total_h + 1.20, -1.5, 9.3, 1.85, 0.54, NEON_GREEN, yaw=sign_yaw, mat=2, light=lid)
    for s in (-4.0, -1.5, 1.5, 4.0):
        mb.box(1.5 + s * math.cos(sign_yaw), total_h + 0.05, -1.5 + s * math.sin(sign_yaw), 0.18, 1.15, 0.18, IRON, yaw=sign_yaw, mat=1)

    return write_ultra_asset(
        mb, "osm_1363071273_Ristic_Palace", cx, cz, ring,
        address="Ristic Palace (Macedonia Square)", status="wave 2 pass 03",
        freestanding=False, night_attr="_WINDOW_ID", emission_linear=(0.95, 0.78, 0.44),
    )


# ---------------------------------------------------------------------------
# 2. Skopje Marriott Hotel (osm_223386513) - Overdetailed Baroque-Neoclassical + Clock + Canopy + Dome
# ---------------------------------------------------------------------------

def build_marriott(rings):
    oid = 223386513
    ring = rings[oid]
    cx, cz, loc = local_ring(ring)
    mb = MeshBuilder()
    total_h, lid = add_overdetailed_facade(
        mb, loc, floors=7, floor_h=3.45, ground_h=5.2,
        wall_col=CREAM, trim_col=CREAM_W, glass_col=GLASS_BLUE,
        bay_w=3.2, pilasters=True, arched_ground=True, pediments=True,
        balconies_floor=2, juliette=True, balustrade=True, urns=True, cornice_h=0.76,
    )
    # Curved dark-glass & black-steel mansard dome with arched dormer windows
    mb.lathe(2.0, 1.5, [
        (16.2, total_h), (15.6, total_h + 2.2), (13.4, total_h + 4.4), (9.5, total_h + 5.9), (3.5, total_h + 6.6),
    ], GLASS_DARK, n=36, mat=2, scale_x=1.16, scale_z=0.80, yaw=-0.55)
    for k in range(18):
        a = math.tau * k / 18.0
        r0, r1 = 16.3, 9.6
        mb.tube((2.0 + r0 * 1.16 * math.cos(a), total_h + 0.1, 1.5 + r0 * 0.80 * math.sin(a)),
                (2.0 + r1 * 1.16 * math.cos(a), total_h + 5.9, 1.5 + r1 * 0.80 * math.sin(a)), 0.14, 0.10, IRON, n=6, mat=1)
        if k % 2 == 0:
            # Mansard glass dormer bay
            mb.box(2.0 + 14.8 * 1.16 * math.cos(a), total_h + 1.2, 1.5 + 14.8 * 0.80 * math.sin(a),
                   1.6, 1.9, 0.65, GLASS_BLUE, yaw=a + math.pi / 2, mat=2, light=lid + k)
    # Signature black domed entrance canopy + ornate white-faced facade clock with gold frame (facing NE square!)
    ex, ez = 15.8, 4.8
    mb.lathe(ex, ez, [(2.4, 3.6), (2.2, 4.3), (1.4, 4.9), (0.2, 5.15)], IRON, n=18, mat=1)
    mb.lathe(ex, ez, [(1.18, 6.2), (1.28, 6.2), (1.18, 6.5)], GOLD, n=24, mat=1)
    mb.sphere((ex + 0.6, 6.35, ez + 0.2), 0.92, CREAM_W, st=6, sl=12, light=lid + 20)
    # Rooftop MARRIOTT logo
    mb.box(9.0, total_h + 6.2, 2.5, 8.6, 1.35, 0.35, NEON_RED, yaw=-0.65, mat=2, light=lid + 21)

    return write_ultra_asset(
        mb, "osm_223386513_Marriott_Hotel", cx, cz, ring,
        address="Skopje Marriott Hotel", status="wave 2 pass 03",
        freestanding=False, night_attr="_WINDOW_ID", emission_linear=(1.0, 0.80, 0.46),
    )


# ---------------------------------------------------------------------------
# 3 & 4. Pelister Cafe Pavilion & 6-Story Pelister Block
# ---------------------------------------------------------------------------

def build_pelister(rings):
    oid1 = 1370697124
    ring1 = rings[oid1]
    cx1, cz1, loc1 = local_ring(ring1)
    mb1 = MeshBuilder()
    add_overdetailed_facade(
        mb1, loc1, floors=1, floor_h=3.2, ground_h=4.3,
        wall_col=CREAM_D, trim_col=AWNING, glass_col=GLASS_WARM,
        bay_w=2.8, pilasters=True, arched_ground=True, cornice_h=0.45, roof_hvac=False,
    )
    for k in range(6):
        u = -9.0 + k * 3.6
        mb1.lathe(u, -7.8, [(1.75, 2.7), (0.05, 3.35)], AWNING, n=8)
        mb1.tube((u, 0.0, -7.8), (u, 2.75, -7.8), 0.06, 0.05, IRON, n=6, mat=1)
    p1 = write_ultra_asset(
        mb1, "osm_1370697124_Pelister", cx1, cz1, ring1,
        address="Pelister Cafe (Macedonia Square)", status="wave 2 pass 03",
        freestanding=False, night_attr="_WINDOW_ID", emission_linear=(1.0, 0.82, 0.48),
    )

    oid2 = 1447160519
    ring2 = rings[oid2]
    cx2, cz2, loc2 = local_ring(ring2)
    mb2 = MeshBuilder()
    add_overdetailed_facade(
        mb2, loc2, floors=6, floor_h=3.4, ground_h=4.5,
        wall_col=CREAM, trim_col=CREAM_W, glass_col=GLASS_BLUE,
        bay_w=2.9, pilasters=True, arched_ground=True, pediments=True,
        balconies_floor=1, juliette=True, balustrade=True, cornice_h=0.62,
    )
    p2 = write_ultra_asset(
        mb2, "osm_1447160519_Pelister_Block", cx2, cz2, ring2,
        address="Pelister Building (Macedonia Square)", status="wave 2 pass 03",
        freestanding=False, night_attr="_WINDOW_ID", emission_linear=(1.0, 0.78, 0.45),
    )
    return p1, p2


# ---------------------------------------------------------------------------
# 5. Makedonski Telekom HQ (osm_182149674) - Projecting Glass Bays + 4 Granite Fins + Magenta Canopy
# ---------------------------------------------------------------------------

def build_telekom(rings):
    oid = 182149674
    ring = rings[oid]
    cx, cz, loc = local_ring(ring)
    mb = MeshBuilder()
    total_h, lid = add_overdetailed_facade(
        mb, loc, floors=6, floor_h=3.6, ground_h=4.6,
        wall_col=GRANITE_DARK, trim_col=GRANITE_CHAR, glass_col=GLASS_BLUE,
        bay_w=3.0, pilasters=False, curtain_wall=True, cornice_h=0.55, roof_hvac=True,
    )
    # 4 iconic full-height dark-granite vertical fins snapped directly to the SW corner of the OSM footprint
    arr = np.asarray(loc, np.float64)
    sw_i = int(np.argmin(arr[:, 0] + arr[:, 1]))
    fx, fz = float(arr[sw_i, 0]), float(arr[sw_i, 1])
    fyaw = -0.62
    for k in range(4):
        s = -2.4 + k * 1.6
        mb.box(fx + s * math.cos(fyaw), 0.0, fz + s * math.sin(fyaw), 0.65, total_h, 1.35, GRANITE_CHAR, yaw=fyaw)
    # Bright magenta horizontal entrance canopy attached flush along the north/riverfront edge
    nw_i = int(np.argmin(arr[:, 1]))
    nx0, nz0 = float(arr[nw_i, 0]), float(arr[nw_i, 1])
    mb.box(nx0, 3.85, nz0 - 0.6, 14.0, 0.50, 1.6, NEON_MAGENTA, yaw=-0.42, mat=2, light=lid + 2)
    # Sloped dark-granite mansard attic story with punched dormer windows
    scaled_top = [(x * 0.90, z * 0.90) for x, z in loc]
    mb.prism(scaled_top, total_h, total_h + 3.2, GRANITE_CHAR, top=True, bottom=False)
    # Cylindrical silver-and-glass penthouse rotunda
    mb.lathe(-6.0, -4.0, [(9.5, total_h + 3.2), (9.5, total_h + 8.6)], GLASS_BLUE, n=32, mat=2, light=lid)
    mb.lathe(-6.0, -4.0, [(9.78, total_h + 5.8), (9.78, total_h + 6.2)], STONE_M, n=32, mat=1)
    mb.lathe(-6.0, -4.0, [(9.82, total_h + 8.4), (9.82, total_h + 8.95)], STONE_M, n=32, mat=1)
    # Iconic glowing magenta "T" rooftop sign
    tyaw = -0.55
    mb.box(8.0, total_h + 3.4, -10.0, 1.15, 4.9, 0.55, NEON_MAGENTA, yaw=tyaw, mat=2, light=lid + 1)
    mb.box(8.0, total_h + 7.2, -10.0, 4.5, 1.05, 0.55, NEON_MAGENTA, yaw=tyaw, mat=2, light=lid + 1)
    mb.box(8.0 - 2.6 * math.cos(tyaw), total_h + 5.2, -10.0 - 2.6 * math.sin(tyaw), 0.78, 0.78, 0.55, NEON_MAGENTA, yaw=tyaw, mat=2, light=lid + 1)
    mb.box(8.0 + 2.6 * math.cos(tyaw), total_h + 5.2, -10.0 + 2.6 * math.sin(tyaw), 0.78, 0.78, 0.55, NEON_MAGENTA, yaw=tyaw, mat=2, light=lid + 1)

    return write_ultra_asset(
        mb, "osm_182149674_Makedonski_Telekom", cx, cz, ring,
        address="Makedonski Telekom HQ", status="wave 2 pass 03",
        freestanding=False, night_attr="_WINDOW_ID", emission_linear=(1.0, 0.84, 0.54),
    )


# ---------------------------------------------------------------------------
# 6. City Gallery Skopje / NAMA (osm_28212898) & 7. EVN Macedonia (osm_1366550563)
# ---------------------------------------------------------------------------

def build_city_gallery_and_evn(rings):
    oid = 28212898
    ring = rings[oid]
    cx, cz, loc = local_ring(ring)
    mb = MeshBuilder()
    total_h, lid = add_overdetailed_facade(
        mb, loc, floors=6, floor_h=3.55, ground_h=4.6,
        wall_col=GRANITE_CHAR, trim_col=ROOF_SLATE, glass_col=GLASS_DARK,
        bay_w=3.2, pilasters=False, curtain_wall=True, cornice_h=0.52,
    )
    mb.box(-10.0, total_h + 0.9, -12.0, 9.5, 2.4, 0.45, NEON_BLUE, yaw=-0.75, mat=2, light=lid)
    p1 = write_ultra_asset(
        mb, "osm_28212898_City_Gallery", cx, cz, ring,
        address="City Gallery Skopje (NAMA)", status="wave 2 pass 03",
        freestanding=False, night_attr="_WINDOW_ID", emission_linear=(0.75, 0.86, 1.0),
    )

    oid2 = 1366550563
    ring2 = rings[oid2]
    cx2, cz2, loc2 = local_ring(ring2)
    mb2 = MeshBuilder()
    total_h2, lid2 = add_overdetailed_facade(
        mb2, loc2, floors=7, floor_h=3.45, ground_h=4.4,
        wall_col=STONE_L, trim_col=STONE_M, glass_col=GLASS_BLUE,
        bay_w=3.0, pilasters=True, curtain_wall=True, cornice_h=0.58,
    )
    mb2.box(0.0, total_h2 + 1.0, -8.0, 8.2, 2.3, 0.45, NEON_RED, yaw=-0.45, mat=2, light=lid2)
    p2 = write_ultra_asset(
        mb2, "osm_1366550563_EVN_Macedonia", cx2, cz2, ring2,
        address="EVN Macedonia HQ", status="wave 2 pass 03",
        freestanding=False, night_attr="_WINDOW_ID", emission_linear=(1.0, 0.78, 0.50),
    )
    return p1, p2


# ---------------------------------------------------------------------------
# 8. Officers' Hall / Oficerski Dom (osm_411092501) - Rusticated Loggia + Ionic Belvedere + Watchtower
# ---------------------------------------------------------------------------

def build_officers_hall(rings):
    oid = 411092501
    ring = rings[oid]
    cx, cz, loc = local_ring(ring)
    mb = MeshBuilder()
    total_h, lid = add_overdetailed_facade(
        mb, loc, floors=4, floor_h=4.1, ground_h=5.2,
        wall_col=STONE_L, trim_col=CREAM_W, glass_col=GLASS_BLUE,
        bay_w=3.2, pilasters=True, arched_ground=True, rusticated_ground=True,
        pediments=True, balconies_floor=1, balustrade=True, urns=True, cornice_h=0.78,
    )
    tx, tz = 10.0, 6.0
    mb.lathe(tx, tz, [(5.2, total_h), (5.2, total_h + 4.8)], STONE_L, n=28)
    mb.lathe(tx, tz, [(7.3, total_h + 4.75), (7.6, total_h + 5.25)], CREAM_W, n=32)
    for k in range(14):
        a = math.tau * k / 14.0
        mb.fluted_column(tx + 6.5 * math.cos(a), total_h, tz + 6.5 * math.sin(a), 0.34, 0.29, 4.75, flutes=12, col=CREAM_W)
    # Tall square baroque-neoclassical corner tower with corbelled bracketed cornice & twin arched windows
    mb.box(tx, total_h + 5.25, tz, 8.6, 8.8, 8.6, STONE_L, yaw=-0.65)
    mb.box(tx, total_h + 13.55, tz, 9.8, 0.92, 9.8, CREAM_W, yaw=-0.65)
    mb.box(tx, total_h + 14.47, tz, 8.8, 0.95, 8.8, CREAM_D, yaw=-0.65)
    for k in range(4):
        a = -0.65 + k * math.pi / 2.0
        for s in (-1.1, 1.1):
            px = tx + 4.36 * math.cos(a) - s * math.sin(a)
            pz = tz + 4.36 * math.sin(a) + s * math.cos(a)
            mb.box(px, total_h + 8.5, pz, 0.16, 3.2, 1.45, GLASS_BLUE, yaw=a, mat=2, light=lid + k)
            mb.box(px + 0.08 * math.cos(a), total_h + 11.7, pz + 0.08 * math.sin(a), 0.22, 0.26, 1.75, CREAM_W, yaw=a)

    return write_ultra_asset(
        mb, "osm_411092501_Officers_Hall", cx, cz, ring,
        address="Officers' Hall (Oficerski Dom)", status="wave 2 pass 03",
        freestanding=False, night_attr="_WINDOW_ID", emission_linear=(1.0, 0.84, 0.52),
    )


# ---------------------------------------------------------------------------
# 9. Extended Continuous Urban Pedestrian Promenades (Ulica Makedonija, Pella/Porta, GTC/Kej 13 Noemvri)
# ---------------------------------------------------------------------------

def build_extended_promenades():
    """Continuous tessellated granite pedestrian streets extending beyond Macedonia Square."""
    mb = MeshBuilder()
    # Anchor at Macedonia Square center (286.65, 152.30)
    WX, WZ = 286.65, 152.30
    world_lamps = []

    def add_promenade_strip(p0, p1, width, tile=2.4, lamp_step=24.0, lid_start=1):
        x0, z0 = p0[0] - WX, p0[1] - WZ
        x1, z1 = p1[0] - WX, p1[1] - WZ
        dx, dz = x1 - x0, z1 - z0
        L = math.hypot(dx, dz)
        yaw = math.atan2(dz, dx)
        tx, tz = dx / L, dz / L
        nx, nz = -tz, tx
        # Mortar base
        mb.box((x0 + x1) * 0.5, -0.04, (z0 + z1) * 0.5, L, 0.075, width, (118, 116, 112), yaw=yaw)
        # Tiled stone slabs along promenade
        nu = max(2, int(L / tile))
        nv = max(2, int(width / tile))
        du, dv = L / nu, width / nv
        tones = [(210, 206, 198), (202, 199, 192), (216, 211, 202), (198, 195, 188)]
        for iu in range(nu):
            for iv in range(nv):
                u = (iu + 0.5) * du
                v = -width * 0.5 + (iv + 0.5) * dv
                px = x0 + tx * u + nx * v
                pz = z0 + tz * u + nz * v
                if iv == 0 or iv == nv - 1:
                    col = (132, 132, 134)
                elif abs(v) < dv * 0.65:
                    col = (158, 156, 152)  # central pedestrian runner strip
                else:
                    col = tones[(iu * 7 + iv * 13) % len(tones)]
                mb.box(px, 0.036, pz, du - 0.06, 0.014, dv - 0.06, col, yaw=yaw)
        # Paired 3-globe vintage lampposts along both sides of the promenade
        nl = max(1, int(L / lamp_step))
        lid = lid_start
        for k in range(nl):
            u = (k + 0.5) * (L / nl)
            for side in (-1, 1):
                lx = x0 + tx * u + nx * side * (width * 0.44)
                lz = z0 + tz * u + nz * side * (width * 0.44)
                mb.streetlamp_3globe(lx, 0.05, lz, h=4.7, light_id=lid)
                world_lamps.append((WX + lx, WZ + lz))
                lid += 1
        return lid

    lid = 1
    # 1. Ulica Makedonija corridor (SW from Ristic/Pelister -> Rekord / Mother Teresa)
    lid = add_promenade_strip((262.0, 192.0), (232.0, 385.0), width=15.0, tile=2.5, lamp_step=28.0, lid_start=lid)
    # 2. Pella Square & Porta Macedonia axis (SE from Macedonia Square -> Porta Macedonia)
    lid = add_promenade_strip((315.0, 186.0), (365.0, 315.0), width=18.0, tile=2.5, lamp_step=28.0, lid_start=lid)
    # 3. Kej 13 Noemvri & GTC Entrance promenade (E from Telekom/City Gallery -> GTC & Eye/Art Bridge)
    lid = add_promenade_strip((342.0, 118.0), (565.0, 215.0), width=16.0, tile=2.6, lamp_step=30.0, lid_start=lid)
    # 4. Stone Bridge South Approach link (connecting plaza & floor fountain cleanly to Stone Bridge mouth)
    lid = add_promenade_strip((328.0, 114.0), (382.0, 68.0), width=18.0, tile=2.4, lamp_step=24.0, lid_start=lid)

    ring = [(220.0, 60.0), (575.0, 60.0), (575.0, 395.0), (220.0, 395.0)]
    return write_ultra_asset(
        mb, "osm_square_promenades_ext", WX, WZ, ring,
        address="Extended Central Square Promenades (Ul. Makedonija, Pella/Porta, GTC/Kej 13 Noemvri)",
        status="wave 2 pass 03",
        freestanding=True, elevation_mode="terrain_mean", skirt=False,
        lamps=world_lamps, night_attr="_FIXTURE_ID", emission_linear=(1.0, 0.84, 0.50),
    )


def main():
    rings = load_osm_rings()
    build_ristic_palace(rings)
    build_marriott(rings)
    build_pelister(rings)
    build_telekom(rings)
    build_city_gallery_and_evn(rings)
    build_officers_hall(rings)
    build_extended_promenades()


if __name__ == "__main__":
    main()
