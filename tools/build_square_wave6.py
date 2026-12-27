"""Generate Wave 6 Overdetailed Ultra GLB assets: GTC Complex, Holiday Inn, Porta Macedonia, Woman Warrior Park,
Ulica Makedonija landmarks (Mother Teresa, St. Constantine & Helena, ARM House), and West Ring (Central Post Office, MEPSO, ELEM).

Assets produced under assets/buildings/:
  1. osm_28212881_GTC                     - Gradski Trgovski Centar (Brutalist shopping gallery + Green Roof!)
  2. osm_1459100261_GTC_Tower_1 .. 5      - Five iconic 10-story GTC residential towers
  3. osm_28212860_Holiday_Inn             - Holiday Inn Skopje (tall white-and-glass landmark hotel)
  4. osm_28212854_Soravia                 - Soravia Business Center
  5. osm_239422349_Porta_Macedonia        - Overdetailed Porta Macedonia triumphal arch (carved pilasters, reliefs, railing)
  6. osm_square_zena_borec_park           - Woman Warrior Park (birch/deciduous grove, paths, Fallen Heroes pavilion, benches, lamps)
  7. osm_176051871_Mother_Teresa          - Mother Teresa Memorial House (ornate contemporary glass/stone shrine + chapel)
  8. osm_1551877723_St_Constantine_Helena - Church of St. Constantine & Helena (golden multi-domed Orthodox cathedral)
  9. osm_32688908_ARM_House               - ARM House (Dom na ARM)
 10. osm_32490009_Central_Post_Office     - Kenzo Tange / Janko Konstantinov iconic Brutalist lotus-petal Post Office!
 11. osm_175288375_MEPSO & osm_175288373_ELEM - MEPSO & ELEM riverfront administrative towers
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
    GLASS_WARM, ROOF_SLATE, GOLD, IRON, GRANITE_CHAR,
)

CONCRETE = (176, 174, 168)
CONCRETE_D = (138, 138, 134)
BRUTAL_W = (212, 208, 200)
GRASS = (76, 128, 62)
GRASS_D = (58, 104, 48)
BIRCH_TRUNK = (224, 220, 214)
OAK_TRUNK = (92, 70, 50)
LEAF_GREEN = (74, 122, 56)
LEAF_GOLD = (182, 146, 56)
GOLD_DOME = (224, 184, 62)
BRICK_ORTH = (176, 114, 84)
BRONZE = (128, 102, 58)
NEON_GREEN = (44, 198, 92)


def build_gtc_and_towers(rings):
    # Main GTC Brutalist shopping gallery + iconic Green Roof (Zelen pokriv na GTC)
    oid = 28212881
    ring = rings[oid]
    cx, cz, loc = local_ring(ring)
    mb = MeshBuilder()
    total_h, lid = add_overdetailed_facade(
        mb, loc, floors=3, floor_h=4.0, ground_h=5.2,
        wall_col=BRUTAL_W, trim_col=CONCRETE_D, glass_col=GLASS_BLUE,
        bay_w=4.2, pilasters=True, curtain_wall=True, cornice_h=0.65, roof_hvac=False,
    )
    # Iconic GTC Green Roof (lush lawn beds, planters, wooden pergolas & rooftop cafe pavilions!)
    roof_green = [(x * 0.88, z * 0.88) for x, z in loc]
    mb.prism(roof_green, total_h + 0.08, total_h + 0.24, GRASS, top=True, bottom=False)
    for k in range(10):
        tx = -45.0 + k * 10.0
        tz = -12.0 + (k % 3) * 12.0
        mb.tube((tx, total_h + 0.24, tz), (tx, total_h + 2.6, tz), 0.18, 0.12, OAK_TRUNK, n=7)
        mb.ellipsoid((tx, total_h + 3.4, tz), (0, 1, 0), 1.8, 1.5, 1.8, LEAF_GREEN, st=6, sl=10)
    write_ultra_asset(
        mb, "osm_28212881_GTC", cx, cz, ring,
        address="Gradski Trgovski Centar (GTC) & Green Roof", status="wave 6 pass 01",
        freestanding=False, night_attr="_WINDOW_ID", emission_linear=(1.0, 0.86, 0.58),
    )

    # 5 GTC Residential Towers (10-12 floors each, iconic Skopje Brutalist skyline)
    for idx, toid in enumerate((1459100261, 1373264751, 1459332359, 1111175157, 1459379765), start=1):
        if toid not in rings:
            continue
        tr = rings[toid]
        tcx, tcz, tloc = local_ring(tr)
        tmb = MeshBuilder()
        add_overdetailed_facade(
            tmb, tloc, floors=11, floor_h=3.05, ground_h=4.2,
            wall_col=BRUTAL_W, trim_col=CONCRETE_D, glass_col=GLASS_BLUE,
            bay_w=3.0, pilasters=True, juliette=True, cornice_h=0.50,
        )
        write_ultra_asset(
            tmb, f"osm_{toid}_GTC_Tower_{idx}", tcx, tcz, tr,
            address=f"GTC Tower {idx}", status="wave 6 pass 01",
            freestanding=False, night_attr="_WINDOW_ID", emission_linear=(1.0, 0.80, 0.46),
        )


def build_holiday_inn_and_soravia(rings):
    # Holiday Inn Skopje (tall white-and-glass hotel landmark on Philip II Blvd)
    if 28212860 in rings:
        ring = rings[28212860]
        cx, cz, loc = local_ring(ring)
        mb = MeshBuilder()
        th, lid = add_overdetailed_facade(
            mb, loc, floors=9, floor_h=3.25, ground_h=4.8,
            wall_col=CREAM_W, trim_col=STONE_M, glass_col=GLASS_BLUE,
            bay_w=3.2, pilasters=True, curtain_wall=True, cornice_h=0.60,
        )
        mb.box(0.0, th + 0.9, -6.0, 12.0, 2.2, 0.5, NEON_GREEN, yaw=-0.3, mat=2, light=lid)
        write_ultra_asset(
            mb, "osm_28212860_Holiday_Inn", cx, cz, ring,
            address="Holiday Inn Skopje", status="wave 6 pass 01",
            freestanding=False, night_attr="_WINDOW_ID", emission_linear=(1.0, 0.84, 0.56),
        )
    if 28212854 in rings:
        ring = rings[28212854]
        cx, cz, loc = local_ring(ring)
        mb = MeshBuilder()
        add_overdetailed_facade(
            mb, loc, floors=7, floor_h=3.45, ground_h=4.6,
            wall_col=GRANITE_CHAR, trim_col=STONE_M, glass_col=GLASS_DARK,
            bay_w=3.2, pilasters=False, curtain_wall=True, cornice_h=0.55,
        )
        write_ultra_asset(
            mb, "osm_28212854_Soravia", cx, cz, ring,
            address="Soravia Business Center", status="wave 6 pass 01",
            freestanding=False, night_attr="_WINDOW_ID", emission_linear=(0.85, 0.90, 1.0),
        )


def build_porta_macedonia(rings):
    """Overdetailed Porta Macedonia triumphal arch (OSM 239422349, 21m white marble arch with reliefs & railing)."""
    oid = 239422349
    ring = rings[oid]
    cx, cz, loc = local_ring(ring)
    mb = MeshBuilder()
    # Align with footprint longest edge
    arr = np.asarray(loc, np.float64)
    lens = [math.hypot(arr[(i + 1) % len(arr), 0] - arr[i, 0], arr[(i + 1) % len(arr), 1] - arr[i, 1]) for i in range(len(arr))]
    mi = int(np.argmax(lens))
    dx = arr[(mi + 1) % len(arr), 0] - arr[mi, 0]
    dz = arr[(mi + 1) % len(arr), 1] - arr[mi, 1]
    yaw = math.atan2(dz, dx)
    ca, sa = math.cos(yaw), math.sin(yaw)

    def P(u, y, v):
        return (ca * u - sa * v, y, sa * u + ca * v)

    W, D, H = 18.4, 8.8, 21.0
    PW = 5.6  # open central triumphal passage width
    pier_w = (W - PW) * 0.5

    # Twin solid marble piers flanking the open central passage (y = 0 -> 14.5)
    for side in (-1, 1):
        pu = side * (PW * 0.5 + pier_w * 0.5)
        mb.box(*P(pu, 0.0, 0.0), pier_w, 14.5, D, CREAM_W, yaw=yaw)
        # Molded stone base plinth & cornice band
        mb.box(*P(pu, 0.0, 0.0), pier_w + 0.5, 1.35, D + 0.5, CREAM_D, yaw=yaw)
        # Fluted engaged Corinthian pilasters on front & back faces
        for fside in (-1, 1):
            for su in (-pier_w * 0.38, pier_w * 0.38):
                mb.fluted_column(*P(pu + su, 1.35, fside * (D * 0.5 + 0.15)), 0.42, 0.36, 12.6, flutes=14, col=CREAM_W)
            # 3-tier sculpted relief panels + top relief cartouche on each pier face (matching 114e7e21 photo!)
            for ry, rh in ((2.6, 2.6), (6.0, 2.6), (9.6, 2.3)):
                mb.box(*P(pu, ry, fside * (D * 0.5 + 0.12)), pier_w * 0.46, rh, 0.22, CREAM_D, yaw=yaw)
            # Bronze corner figure atop the outer cornice ledge
            mb.lathe(*P(side * (W * 0.46), 0.0, fside * (D * 0.46))[::2],
                     [(0.32, 15.2), (0.26, 16.8), (0.36, 17.8), (0.18, 18.2)], BRONZE, n=10, mat=1)

    # Semicircular vaulted arch spandrel & keystone over the 5.6m passage (y = 8.0 -> 14.5)
    for k in range(11):
        a = math.pi * k / 10.0
        au = -(PW * 0.5) * math.cos(a)
        ay = 8.2 + (PW * 0.5) * math.sin(a)
        mb.box(*P(au, ay, 0.0), 1.05, max(0.5, 14.5 - ay), D, CREAM_W, yaw=yaw)
    # Main entablature cornice + attic story (y = 14.5 -> 21.0) with MAKEDONIJA cartouche & rooftop iron railing
    mb.box(*P(0.0, 14.5, 0.0), W + 1.1, 0.95, D + 1.1, CREAM_W, yaw=yaw, light=1)
    mb.box(*P(0.0, 15.45, 0.0), W - 0.2, 4.9, D - 0.4, CREAM_W, yaw=yaw)
    mb.box(*P(0.0, 20.35, 0.0), W + 0.9, 0.65, D + 0.9, CREAM_D, yaw=yaw)
    # Rooftop wrought-iron viewing terrace railing
    mb.box(*P(0.0, 21.0, 0.0), W * 0.68, 1.15, D * 0.55, IRON, yaw=yaw, mat=1)

    return write_ultra_asset(
        mb, "osm_239422349_Porta_Macedonia", cx, cz, ring,
        address="Porta Macedonia Triumphal Arch", status="wave 6 pass 01",
        freestanding=False, night_attr="_FIXTURE_ID", emission_linear=(1.0, 0.88, 0.62),
    )


def build_zena_borec_park():
    """Woman Warrior Park (Park Zena-Borec) - lawns, paths, Fallen Heroes pavilion, birch/oak grove, benches, lamps."""
    mb = MeshBuilder()
    CX, CZ = 459.0, 369.0
    world_lamps = []

    poly = [(-74, -46), (68, -54), (78, 42), (-62, 52)]
    mb.prism(poly, -0.06, 0.05, GRASS, top=True, bottom=False)

    # Winding stone park paths crossing Woman Warrior Park
    for p0, p1, w in (((-68, -10), (70, 6), 5.2), ((-12, -48), (18, 46), 4.6), ((-52, 34), (54, -36), 4.0)):
        dx, dz = p1[0] - p0[0], p1[1] - p0[1]
        L = math.hypot(dx, dz)
        mb.box((p0[0] + p1[0]) * 0.5, 0.055, (p0[1] + p1[1]) * 0.5, L, 0.03, w, STONE_L, yaw=math.atan2(dz, dx))

    # Fallen Heroes of Macedonia colonnaded marble pavilion & eternal flame (park centerpiece!)
    mb.lathe(0.0, -4.0, [(7.5, 0.05), (7.5, 0.55), (6.8, 0.95)], CREAM_W, n=32)
    for k in range(10):
        a = math.tau * k / 10.0
        mb.fluted_column(5.2 * math.cos(a), 0.95, -4.0 + 5.2 * math.sin(a), 0.34, 0.29, 6.2, flutes=12, col=CREAM_W)
    mb.lathe(0.0, -4.0, [(6.0, 7.15), (6.2, 7.85), (5.2, 9.6), (0.4, 10.8)], CREAM_W, n=28, light=1)
    # Bronze Prometheus / Fallen Heroes central statue
    mb.lathe(0.0, -4.0, [(0.8, 0.95), (0.65, 3.2), (0.85, 4.4), (0.4, 4.9)], BRONZE, n=12, mat=1)

    # Authentic mature silver birch & deciduous grove (46 trees, matching 044ba05d photo!)
    for k in range(46):
        ang = k * 2.399963
        r = 12.0 + 52.0 * math.sqrt((k + 0.5) / 46.0)
        tx, tz = r * math.cos(ang), r * math.sin(ang) * 0.72
        if abs(tx) > 64 or abs(tz) > 42:
            continue
        is_birch = (k % 3 != 0)
        h_tr = 4.2 + (k % 4) * 0.85
        mb.tube((tx, 0.05, tz), (tx + 0.2 * math.sin(k), h_tr, tz), 0.24 if is_birch else 0.34, 0.14,
                BIRCH_TRUNK if is_birch else OAK_TRUNK, n=8)
        crown_r = 2.6 + (k % 3) * 0.75
        mb.ellipsoid((tx, h_tr + crown_r * 0.65, tz), (0, 1, 0), crown_r, crown_r * 0.85, crown_r,
                     LEAF_GREEN if k % 5 else LEAF_GOLD, st=6, sl=10)

    # 12 vintage park lamps + stone seat blocks
    lid = 2
    for lx, lz in ((-48, -8), (-24, -6), (24, 2), (48, 4), (-8, -32), (8, 28), (-34, 22), (36, -24), (-14, 14), (18, -18)):
        mb.streetlamp_3globe(lx, 0.06, lz, h=4.3, light_id=lid)
        world_lamps.append((CX + lx, CZ + lz))
        lid += 1

    ring = [(CX + x, CZ + z) for x, z in poly]
    return write_ultra_asset(
        mb, "osm_square_zena_borec_park", CX, CZ, ring,
        address="Woman Warrior Park (Park Zena-Borec)", status="wave 6 pass 01",
        freestanding=True, elevation_mode="terrain_mean", skirt=False,
        lamps=world_lamps, night_attr="_FIXTURE_ID", emission_linear=(1.0, 0.84, 0.52),
    )


def build_makedonija_st_and_west_ring(rings):
    # 1. Mother Teresa Memorial House (osm_176051871)
    if 176051871 in rings:
        ring = rings[176051871]
        cx, cz, loc = local_ring(ring)
        mb = MeshBuilder()
        th, lid = add_overdetailed_facade(
            mb, loc, floors=3, floor_h=3.6, ground_h=4.6,
            wall_col=CREAM_W, trim_col=STONE_M, glass_col=GLASS_BLUE,
            bay_w=2.8, pilasters=True, arched_ground=True, balustrade=True, cornice_h=0.60,
        )
        # Signature upper glass chapel dome & doves filigree crown
        mb.lathe(0.0, 0.0, [(5.5, th), (5.5, th + 3.2), (3.8, th + 5.4), (0.3, th + 6.4)], GLASS_WARM, n=24, mat=2, light=lid)
        write_ultra_asset(
            mb, "osm_176051871_Mother_Teresa", cx, cz, ring,
            address="Mother Teresa Memorial House", status="wave 6 pass 01",
            freestanding=False, night_attr="_WINDOW_ID", emission_linear=(1.0, 0.88, 0.62),
        )

    # 2. Church of St. Constantine & Helena (osm_1551877723) - golden multi-domed Orthodox cathedral
    if 1551877723 in rings:
        ring = rings[1551877723]
        cx, cz, loc = local_ring(ring)
        mb = MeshBuilder()
        th, _ = add_overdetailed_facade(
            mb, loc, floors=3, floor_h=3.6, ground_h=4.8,
            wall_col=CREAM, trim_col=BRICK_ORTH, glass_col=GLASS_WARM,
            bay_w=3.0, pilasters=True, arched_ground=True, cornice_h=0.65, roof_hvac=False,
        )
        # Central golden Orthodox drum & dome + 4 corner cupolas + tall belfry
        mb.lathe(0.0, 0.0, [(4.6, th), (4.6, th + 5.2)], CREAM_W, n=24)
        mb.lathe(0.0, 0.0, [(4.7, th + 5.2), (4.0, th + 7.6), (2.2, th + 9.2), (0.2, th + 10.2)], GOLD_DOME, n=24, mat=1)
        mb.tube((0.0, th + 10.1, 0.0), (0.0, th + 13.0, 0.0), 0.12, 0.08, GOLD_DOME, n=8, mat=1)
        mb.box(0.0, th + 11.8, 0.0, 1.8, 0.22, 0.22, GOLD_DOME, mat=1)
        for sx in (-6.5, 6.5):
            for sz in (-5.5, 5.5):
                mb.lathe(sx, sz, [(2.1, th), (2.1, th + 2.6), (1.7, th + 4.2), (0.15, th + 5.0)], GOLD_DOME, n=16, mat=1)
        write_ultra_asset(
            mb, "osm_1551877723_St_Constantine_Helena", cx, cz, ring,
            address="Church of St. Constantine and Helena", status="wave 6 pass 01",
            freestanding=False, night_attr="_WINDOW_ID", emission_linear=(1.0, 0.84, 0.45),
        )

    # 3. Central Post Office (osm_32490009) - Janko Konstantinov iconic Brutalist lotus-petal masterpiece!
    if 32490009 in rings:
        ring = rings[32490009]
        cx, cz, loc = local_ring(ring)
        mb = MeshBuilder()
        # Circular concrete plinth + dramatic flared concrete lotus petals radiating outward!
        mb.lathe(0.0, 0.0, [(21.0, 0.0), (21.5, 5.5), (19.0, 6.0)], CONCRETE, n=36)
        mb.lathe(0.0, 0.0, [(14.5, 6.0), (16.5, 14.5), (12.0, 18.0)], CONCRETE_D, n=32)
        for k in range(12):
            a = math.tau * k / 12.0
            px, pz = 18.0 * math.cos(a), 18.0 * math.sin(a)
            mb.box(px, 5.5, pz, 8.5, 11.5, 3.2, BRUTAL_W, yaw=a)
            mb.box(21.5 * math.cos(a), 11.0, 21.5 * math.sin(a), 5.5, 6.8, 2.8, CONCRETE, yaw=a)
            mb.box(16.2 * math.cos(a), 7.0, 16.2 * math.sin(a), 2.4, 7.5, 2.2, GLASS_DARK, yaw=a, mat=2, light=k + 1)
        # Central circular skylight dome
        mb.lathe(0.0, 0.0, [(11.5, 18.0), (8.5, 21.2), (2.0, 22.8)], GLASS_BLUE, n=24, mat=2, light=13)
        write_ultra_asset(
            mb, "osm_32490009_Central_Post_Office", cx, cz, ring,
            address="Central Post Office (Janko Konstantinov)", status="wave 6 pass 01",
            freestanding=False, night_attr="_FIXTURE_ID", emission_linear=(1.0, 0.84, 0.56),
        )

    # 4. MEPSO (175288375), ELEM (175288373), ARM House (32688908)
    for oid, slug, addr, fl, wall, cw in (
        (175288375, "MEPSO", "MEPSO HQ", 7, CREAM_W, False),
        (175288373, "ELEM", "ELEM / AD ESM HQ", 6, CREAM, False),
        (32688908, "ARM_House", "ARM House (Dom na ARM)", 4, BRUTAL_W, True),
    ):
        if oid not in rings:
            continue
        r = rings[oid]
        cx_, cz_, loc_ = local_ring(r)
        mb_ = MeshBuilder()
        add_overdetailed_facade(
            mb_, loc_, floors=fl, floor_h=3.5, ground_h=4.6,
            wall_col=wall, trim_col=CREAM_D, glass_col=GLASS_BLUE,
            bay_w=3.2, pilasters=not cw, arched_ground=not cw, curtain_wall=cw,
            pediments=not cw, balustrade=not cw, cornice_h=0.65,
        )
        write_ultra_asset(
            mb_, f"osm_{oid}_{slug}", cx_, cz_, r,
            address=addr, status="wave 6 pass 01",
            freestanding=False, night_attr="_WINDOW_ID", emission_linear=(1.0, 0.82, 0.50),
        )


def main():
    rings = load_osm_rings()
    build_gtc_and_towers(rings)
    build_holiday_inn_and_soravia(rings)
    build_porta_macedonia(rings)
    build_zena_borec_park()
    build_makedonija_st_and_west_ring(rings)


if __name__ == "__main__":
    main()
