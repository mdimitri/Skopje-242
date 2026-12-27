"""Generate Wave 5 Overdetailed Ultra GLB assets: North Bank Cultural Ensemble & Philip II Square.

Covers every major landmark north of the Vardar inside the user's red perimeter:
  1. osm_229930502_Archaeological_Museum  - Colossal Corinthian portico, twin copper-domed rotundas, pediment
  2. osm_176159881_MNT                    - Macedonian National Theatre (baroque palace, flytower, cupola)
  3. osm_172180530_Struggle_Museum        - Museum of the Macedonian Struggle (glowing ribbed glass dome)
  4. osm_172186249_Holocaust_Memorial     - Holocaust Memorial Center
  5. osm_1562150984_State_Archives        - State Archives (neoclassical colonnade)
  6. osm_1562150985_Constitutional_Court  - Constitutional Court (neoclassical colonnade)
  7. osm_229930501_AEK                    - Agency for Electronic Communications (circular glass/stone tower)
  8. osm_197382023_MFA                    - Ministry of Foreign Affairs (neoclassical palace + dome)
  9. osm_229930498_Public_Prosecutor      - Public Prosecutor's Office (Art Bridge north anchor)
 10. osm_230982226_Philharmonic           - Macedonian Philharmonic (curved metallic acoustic shell)
 11. osm_32854550_National_Opera          - National Opera and Ballet / MOB (white sculptural folded shells)
 12. osm_172171547_Daut_Pasha_Hammam      - Daut Pasha Hammam (15th-c Ottoman multi-domed bathhouse)
 13. osm_square_philip_ii_plaza           - Philip II Square + Philip II fountain + Olympias fountain + lamps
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
    GLASS_WARM, ROOF_SLATE, GOLD, IRON,
)

COPPER_DOME = (66, 82, 86)
SILVER_SHELL = (196, 202, 208)
PURE_WHITE = (242, 240, 236)
OTTOMAN_STONE = (192, 168, 138)
LEAD_DOME = (108, 114, 122)
BRONZE = (128, 102, 58)
BRONZE_PAT = (76, 104, 88)
WATER_DEEP = (62, 154, 192)
FLAG_RED = (206, 36, 36)
FLAG_GOLD = (242, 198, 44)


def add_colonnade_ring(mb, loc_pts, h_col, col=CREAM_W, spacing=3.8, r_bot=0.52, r_top=0.44):
    """Wrap exterior facade edges with colossal fluted classical columns."""
    n = len(loc_pts)
    for i in range(n):
        ax, az = loc_pts[i]
        bx, bz = loc_pts[(i + 1) % n]
        dx, dz = bx - ax, bz - az
        L = math.hypot(dx, dz)
        if L < 5.0:
            continue
        nx, nz = dz / L, -dx / L
        mx, mz = (ax + bx) * 0.5, (az + bz) * 0.5
        if nx * mx + nz * mz < 0:
            nx, nz = -nx, -nz
        nc = max(2, int(L / spacing))
        for k in range(nc):
            t = (k + 0.5) / nc
            mb.fluted_column(ax + dx * t + nx * 1.15, 0.4, az + dz * t + nz * 1.15, r_bot, r_top, h_col, flutes=14, col=col)


def build_arch_museum(rings):
    oid = 229930502
    ring = rings[oid]
    cx, cz, loc = local_ring(ring)
    mb = MeshBuilder()
    total_h, lid = add_overdetailed_facade(
        mb, loc, floors=4, floor_h=4.0, ground_h=5.2,
        wall_col=CREAM_W, trim_col=CREAM, glass_col=GLASS_DARK,
        bay_w=3.4, pilasters=False, curtain_wall=True, balustrade=True, urns=True, cornice_h=0.85,
    )
    # Colossal fluted Corinthian colonnade wrapping the riverfront facade
    add_colonnade_ring(mb, loc, total_h - 1.2, col=CREAM_W, spacing=4.2, r_bot=0.62, r_top=0.52)
    # Twin circular copper-domed corner rotundas + Macedonian flags (matching 09d48f6d photo!)
    arr = np.asarray(loc, np.float64)
    w_pt = arr[np.argmin(arr[:, 0])]
    e_pt = arr[np.argmax(arr[:, 0])]
    for rx, rz in ((float(w_pt[0]) * 0.72, float(w_pt[1]) * 0.72), (float(e_pt[0]) * 0.72, float(e_pt[1]) * 0.72)):
        mb.lathe(rx, rz, [(6.2, total_h), (6.4, total_h + 2.8), (6.0, total_h + 3.2)], CREAM_W, n=28)
        mb.lathe(rx, rz, [(5.8, total_h + 3.2), (5.0, total_h + 5.6), (3.2, total_h + 7.4), (0.3, total_h + 8.3)], COPPER_DOME, n=28, mat=1)
        mb.tube((rx, total_h + 8.2, rz), (rx, total_h + 13.5, rz), 0.08, 0.04, GOLD, n=6, mat=1)
        mb.quad((rx, total_h + 11.4, rz), (rx + 2.6, total_h + 11.5, rz), (rx + 2.6, total_h + 13.1, rz), (rx, total_h + 13.0, rz), FLAG_RED, double_sided=True)
    # Central classical triangular pediment gable over main riverfront portico
    mb.box(0.0, total_h + 0.1, 0.0, 22.0, 2.2, 10.0, CREAM_W, yaw=-0.65)
    mb.box(0.0, total_h + 2.3, 0.0, 14.0, 2.0, 9.4, CREAM, yaw=-0.65)
    mb.box(0.0, total_h + 4.3, 0.0, 6.5, 1.4, 8.8, CREAM_W, yaw=-0.65)

    return write_ultra_asset(
        mb, "osm_229930502_Archaeological_Museum", cx, cz, ring,
        address="Archaeological Museum of North Macedonia", status="wave 5 pass 01",
        freestanding=False, night_attr="_WINDOW_ID", emission_linear=(1.0, 0.84, 0.56),
    )


def build_mnt(rings):
    oid = 176159881
    ring = rings[oid]
    cx, cz, loc = local_ring(ring)
    mb = MeshBuilder()
    total_h, lid = add_overdetailed_facade(
        mb, loc, floors=4, floor_h=3.8, ground_h=5.0,
        wall_col=CREAM, trim_col=CREAM_W, glass_col=GLASS_WARM,
        bay_w=3.2, pilasters=True, arched_ground=True, rusticated_ground=True,
        pediments=True, balustrade=True, urns=True, cornice_h=0.78,
    )
    # Tall baroque stage flytower + corner dome cupola (matching 0787926c night photo!)
    mb.box(-4.0, total_h, -3.0, 22.0, 10.5, 18.0, CREAM, yaw=-0.65)
    mb.box(-4.0, total_h + 10.2, -3.0, 23.2, 0.85, 19.2, CREAM_W, yaw=-0.65)
    mb.lathe(14.0, 10.0, [(5.2, total_h), (5.2, total_h + 3.0), (4.6, total_h + 5.8), (2.4, total_h + 7.6), (0.2, total_h + 8.6)], COPPER_DOME, n=24, mat=1)

    return write_ultra_asset(
        mb, "osm_176159881_MNT", cx, cz, ring,
        address="Macedonian National Theatre (MNT)", status="wave 5 pass 01",
        freestanding=False, night_attr="_WINDOW_ID", emission_linear=(1.0, 0.84, 0.52),
    )


def build_struggle_museum(rings):
    oid = 172180530
    ring = rings[oid]
    cx, cz, loc = local_ring(ring)
    mb = MeshBuilder()
    total_h, lid = add_overdetailed_facade(
        mb, loc, floors=3, floor_h=4.0, ground_h=4.8,
        wall_col=CREAM_W, trim_col=CREAM, glass_col=GLASS_BLUE,
        bay_w=3.2, pilasters=True, arched_ground=True, pediments=True,
        balustrade=True, urns=True, cornice_h=0.72,
    )
    # Signature glowing ribbed central glass dome (matching 0787926c photo!)
    mb.lathe(0.0, 0.0, [(8.5, total_h), (8.2, total_h + 2.2), (6.5, total_h + 5.0), (3.5, total_h + 6.8), (0.4, total_h + 7.4)],
             GLASS_WARM, n=28, mat=2, light=lid)
    for k in range(14):
        a = math.tau * k / 14.0
        mb.tube((8.6 * math.cos(a), total_h, 8.6 * math.sin(a)),
                (0.4 * math.cos(a), total_h + 7.5, 0.4 * math.sin(a)), 0.14, 0.08, COPPER_DOME, n=6, mat=1)

    return write_ultra_asset(
        mb, "osm_172180530_Struggle_Museum", cx, cz, ring,
        address="Museum of the Macedonian Struggle", status="wave 5 pass 01",
        freestanding=False, night_attr="_WINDOW_ID", emission_linear=(1.0, 0.72, 0.46),
    )


def build_neoclassical_civic(rings, oid, slug, address, floors=5, dome=False):
    ring = rings[oid]
    cx, cz, loc = local_ring(ring)
    mb = MeshBuilder()
    total_h, lid = add_overdetailed_facade(
        mb, loc, floors=floors, floor_h=3.6, ground_h=4.8,
        wall_col=CREAM_W, trim_col=CREAM, glass_col=GLASS_BLUE,
        bay_w=3.2, pilasters=True, arched_ground=True, pediments=True,
        balustrade=True, urns=True, cornice_h=0.72,
    )
    if dome:
        mb.lathe(0.0, 0.0, [(7.0, total_h), (6.8, total_h + 2.6), (5.2, total_h + 5.2), (0.4, total_h + 7.0)], COPPER_DOME, n=24, mat=1)
    return write_ultra_asset(
        mb, f"osm_{oid}_{slug}", cx, cz, ring,
        address=address, status="wave 5 pass 01",
        freestanding=False, night_attr="_WINDOW_ID", emission_linear=(1.0, 0.84, 0.54),
    )


def build_philharmonic(rings):
    oid = 230982226
    ring = rings[oid]
    cx, cz, loc = local_ring(ring)
    mb = MeshBuilder()
    total_h, lid = add_overdetailed_facade(
        mb, loc, floors=4, floor_h=3.8, ground_h=5.2,
        wall_col=STONE_M, trim_col=SILVER_SHELL, glass_col=GLASS_BLUE,
        bay_w=3.4, pilasters=False, curtain_wall=True, cornice_h=0.45, roof_hvac=False,
    )
    # Iconic sculptural curved silver-grey acoustic shell roof (visible in satellite map!)
    mb.lathe(0.0, 0.0, [
        (21.0, total_h - 1.0), (19.5, total_h + 3.0), (15.0, total_h + 6.5), (8.0, total_h + 8.6), (0.5, total_h + 9.4),
    ], SILVER_SHELL, n=32, mat=1, scale_x=1.22, scale_z=0.78, yaw=-0.35)
    return write_ultra_asset(
        mb, "osm_230982226_Philharmonic", cx, cz, ring,
        address="Macedonian Philharmonic", status="wave 5 pass 01",
        freestanding=False, night_attr="_WINDOW_ID", emission_linear=(0.95, 0.85, 0.65),
    )


def build_national_opera(rings):
    oid = 32854550
    ring = rings[oid]
    cx, cz, loc = local_ring(ring)
    mb = MeshBuilder()
    total_h, lid = add_overdetailed_facade(
        mb, loc, floors=4, floor_h=4.0, ground_h=5.5,
        wall_col=PURE_WHITE, trim_col=STONE_L, glass_col=GLASS_DARK,
        bay_w=4.0, pilasters=False, curtain_wall=True, cornice_h=0.50, roof_hvac=False,
    )
    # Iconic dramatic folded white Brutalist roof sails (Biro 71, unmistakable from every angle!)
    mb.box(-8.0, total_h, -4.0, 42.0, 8.5, 24.0, PURE_WHITE, yaw=-0.42)
    mb.box(12.0, total_h + 2.0, 8.0, 32.0, 11.5, 18.0, PURE_WHITE, yaw=0.28)
    mb.box(-14.0, total_h + 5.0, -8.0, 24.0, 9.0, 16.0, STONE_L, yaw=-0.42)
    return write_ultra_asset(
        mb, "osm_32854550_National_Opera", cx, cz, ring,
        address="National Opera and Ballet (MOB)", status="wave 5 pass 01",
        freestanding=False, night_attr="_WINDOW_ID", emission_linear=(1.0, 0.88, 0.68),
    )


def build_daut_pasha_hammam(rings):
    oid = 172171547
    ring = rings[oid]
    cx, cz, loc = local_ring(ring)
    mb = MeshBuilder()
    mb.prism(loc, 0.0, 6.8, OTTOMAN_STONE, top=True, bottom=True)
    # Authentic 15th-c Ottoman multi-domed roof (2 large main domes + 11 smaller lead cupolas)
    for dx, dz, r, h in ((-8.0, -4.0, 5.2, 4.2), (6.0, 4.0, 4.8, 3.9),
                         (-8.0, 6.0, 2.8, 2.4), (0.0, -6.0, 2.6, 2.2), (8.0, -5.0, 2.6, 2.2),
                         (-1.0, 5.0, 2.5, 2.1), (-13.0, 1.0, 2.4, 2.0), (12.0, 1.0, 2.4, 2.0)):
        mb.lathe(dx, dz, [(r, 6.8), (r * 0.96, 7.6), (r * 0.72, 6.8 + h * 0.72), (0.2, 6.8 + h)], LEAD_DOME, n=20, mat=1)
    return write_ultra_asset(
        mb, "osm_172171547_Daut_Pasha_Hammam", cx, cz, ring,
        address="Daut Pasha Hammam (National Gallery)", status="wave 5 pass 01",
        freestanding=False, night_attr="_FIXTURE_ID",
    )


def build_philip_ii_plaza():
    """Philip II / Karpos's Uprising Square north of Stone Bridge with Philip II & Olympias fountains + lamps."""
    mb = MeshBuilder()
    CX, CZ = 516.0, -68.0
    world_lamps = []

    # Patterned travertine/granite plaza carpet
    poly = [(-38, -28), (38, -28), (42, 24), (-34, 24)]
    mb.prism(poly, -0.08, 0.045, STONE_L, top=True, bottom=False)

    # 1. Philip II of Macedon tall monumental fountain (center-north)
    px, pz = 0.0, -10.0
    mb.lathe(px, pz, [(9.5, 0.0), (9.5, 0.65), (8.6, 0.65)], CREAM_W, n=36)
    mb.lathe(px, pz, [(8.55, 0.48), (8.55, 0.52)], WATER_DEEP, n=36, mat=2)
    mb.lathe(px, pz, [(2.8, 0.50), (2.4, 3.2), (1.7, 3.5), (1.6, 13.5), (2.6, 14.5)], CREAM_W, n=28, light=1)
    # Bronze Philip II figure with raised fist on top (~28m landmark!)
    mb.lathe(px, pz, [(0.85, 14.5), (0.72, 18.2), (0.95, 20.5), (0.45, 21.5)], BRONZE, n=14, mat=1)
    mb.sphere((px, 22.1, pz), 0.52, BRONZE, st=7, sl=12, mat=1)
    mb.tube((px, 20.0, pz), (px + 0.9, 23.8, pz + 0.4), 0.24, 0.16, BRONZE, n=8, mat=1)

    # 2. Mother of Alexander (Olympias) 4-sculpture tiered fountain (south, closer to Stone Bridge)
    ox, oz = 2.0, 12.0
    mb.lathe(ox, oz, [(7.2, 0.0), (7.2, 0.55), (6.4, 0.55)], CREAM_W, n=32)
    mb.lathe(ox, oz, [(6.35, 0.42), (6.35, 0.46)], WATER_DEEP, n=32, mat=2)
    mb.lathe(ox, oz, [(2.2, 0.45), (2.0, 2.2), (1.3, 2.4), (1.2, 4.8)], CREAM_W, n=24, light=2)
    for k in range(4):
        a = math.tau * k / 4.0 + 0.4
        mb.lathe(ox + 2.8 * math.cos(a), oz + 2.8 * math.sin(a),
                 [(0.35, 1.2), (0.28, 2.6), (0.38, 3.4), (0.18, 3.7)], BRONZE_PAT, n=10, mat=1)

    # 10 ornate 3-globe vintage lampposts framing Philip II Square
    lid = 3
    for lx, lz in ((-26, -18), (-26, 2), (-22, 16), (0, -22), (26, -18), (28, 2), (24, 16), (-12, 18), (12, 18), (0, 2)):
        mb.streetlamp_3globe(lx, 0.05, lz, h=4.7, light_id=lid)
        world_lamps.append((CX + lx, CZ + lz))
        lid += 1

    ring = [(CX + x, CZ + z) for x, z in poly]
    return write_ultra_asset(
        mb, "osm_square_philip_ii_plaza", CX, CZ, ring,
        address="Philip II Square & Olympias Fountains", status="wave 5 pass 01",
        freestanding=True, elevation_mode="terrain_min", skirt=False,
        lamps=world_lamps, night_attr="_FIXTURE_ID", emission_linear=(1.0, 0.84, 0.52),
    )


def main():
    rings = load_osm_rings()
    build_arch_museum(rings)
    build_mnt(rings)
    build_struggle_museum(rings)
    build_neoclassical_civic(rings, 172186249, "Holocaust_Memorial", "Holocaust Memorial Center", floors=4)
    build_neoclassical_civic(rings, 1562150984, "State_Archives", "State Archives of North Macedonia", floors=5)
    build_neoclassical_civic(rings, 1562150985, "Constitutional_Court", "Constitutional Court", floors=5)
    build_neoclassical_civic(rings, 229930501, "AEK", "Agency for Electronic Communications (AEK)", floors=6, dome=True)
    build_neoclassical_civic(rings, 197382023, "MFA", "Ministry of Foreign Affairs", floors=6, dome=True)
    build_neoclassical_civic(rings, 229930498, "Public_Prosecutor", "Public Prosecutor's Office", floors=6)
    build_philharmonic(rings)
    build_national_opera(rings)
    build_daut_pasha_hammam(rings)
    build_philip_ii_plaza()


if __name__ == "__main__":
    main()
