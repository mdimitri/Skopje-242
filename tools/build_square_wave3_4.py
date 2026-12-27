"""Generate Waves 3 & 4 Overdetailed Ultra GLB assets: Vardar Bridges, Quays, Willow Islands & 3 Galleon Ships.

Assets produced under assets/buildings/:
  1. osm_square_stone_bridge       - 15th-century Stone Bridge (12 arches, cutwaters, mihrab bastion, arch lights)
  2. osm_square_eye_bridge         - Bridge of Civilizations / Eye Bridge (pierced spandrels, 28 statues, 16 lamps)
  3. osm_square_art_bridge         - Bridge of Art (central platform, 29 bronze artist statues, 14 golden lamps)
  4. osm_square_vardar_quays       - North & South Vardar embankments, riprap, lower walk, neoclassical balustrades
  5. osm_square_vardar_willows     - Iconic mid-river concrete plinth islands with weeping willow trees
  6. osm_square_galleon_royal      - Royal Macedonia Vardar Galleon (between Stone Bridge & Eye Bridge)
  7. osm_square_galleon_senigallia - Hotel & Restaurant Senigallia Galleon (between Eye Bridge & Art Bridge)
  8. osm_square_galleon_srekja     - Third Vardar Galleon (upstream near MEPSO / MNT)
"""
import math
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from square_kit import MeshBuilder, write_ultra_asset  # noqa: E402

STONE_OLD = (188, 180, 164)
STONE_OLD_D = (146, 140, 128)
STONE_COBBLE = (158, 152, 140)
WHITE_STONE = (234, 230, 222)
WHITE_STONE_D = (204, 198, 188)
BRONZE_PAT = (76, 104, 88)
BRONZE = (128, 102, 58)
GOLD = (206, 172, 78)
WOOD_DARK = (74, 44, 26)
WOOD_MID = (108, 66, 38)
WOOD_DECK = (138, 96, 58)
CONCRETE = (148, 146, 140)
GLASS_WARM = (248, 214, 142)
GLASS_BLUE = (52, 84, 108)
IRON = (34, 38, 42)
WILLOW_LEAF = (82, 128, 62)
WILLOW_DARK = (58, 98, 46)
TRUNK = (86, 66, 48)
FLAG_RED = (206, 36, 36)
FLAG_GOLD = (242, 198, 44)
LED_WARM = (255, 224, 158)


def add_mini_statue(mb: MeshBuilder, x, y0, z, yaw, col=BRONZE_PAT, scale=1.0):
    """Compact articulated bronze statue for bridge piers (28-29 per bridge)."""
    mb.box(x, y0, z, 0.72 * scale, 0.95 * scale, 0.72 * scale, WHITE_STONE, yaw=yaw)
    mb.box(x, y0 + 0.95 * scale, z, 0.80 * scale, 0.12 * scale, 0.80 * scale, WHITE_STONE_D, yaw=yaw)
    by = y0 + 1.07 * scale
    mb.lathe(x, z, [
        (0.22 * scale, by), (0.18 * scale, by + 0.75 * scale),
        (0.24 * scale, by + 1.35 * scale), (0.12 * scale, by + 1.55 * scale),
    ], col, n=10, mat=1)
    mb.sphere((x, by + 1.72 * scale, z), 0.14 * scale, col, st=5, sl=8, mat=1)
    fx, fz = math.cos(yaw), math.sin(yaw)
    mb.tube((x, by + 1.32 * scale, z), (x + fx * 0.35 * scale, by + 1.52 * scale, z + fz * 0.35 * scale),
            0.06 * scale, 0.045 * scale, col, n=6, mat=1)


# ---------------------------------------------------------------------------
# 1. Stone Bridge (Kamen Most) - 12 semicircular arches, cutwaters, mihrab bastion
# ---------------------------------------------------------------------------

def build_stone_bridge():
    mb = MeshBuilder()
    # OSM way 411079115: South (352.6, 93.6) -> North (514.5, -52.8)
    p0 = np.array([352.6, 93.6])
    p1 = np.array([514.5, -52.8])
    ctr = (p0 + p1) * 0.5
    d = p1 - p0
    L = float(np.linalg.norm(d))  # ~218.2m
    yaw = math.atan2(d[1], d[0])
    tx, tz = d[0] / L, d[1] / L
    nx, nz = -tz, tx
    W = 6.8

    def P(u, v):
        return (tx * u + nx * v, tz * u + nz * v)

    # 12 semicircular Ottoman stone arches along the 218m length (center arches taller over Vardar!)
    n_arches = 12
    span = L / n_arches
    deck_h = 5.4
    for i in range(n_arches):
        u0 = -L * 0.5 + i * span
        um = u0 + span * 0.5
        # Camber slight arch profile toward bridge center
        camber = 1.15 * (1.0 - (um / (L * 0.5)) ** 2)
        yt = deck_h + camber
        # Pier at u0 (between arches) with triangular upstream/downstream cutwater starlings
        px, pz = P(u0, 0.0)
        mb.box(px, -3.2, pz, 2.35, yt + 2.8, W + 0.35, STONE_OLD_D, yaw=yaw)
        # Triangular cutwater noses on both river sides
        for side in (-1, 1):
            cx_, cz_ = P(u0, side * (W * 0.5 + 0.95))
            mb.lathe(cx_, cz_, [(1.35, -3.2), (1.15, yt - 1.4), (0.05, yt - 0.5)], STONE_OLD, n=4, yaw=yaw + math.pi / 4)
        # Arch ring & spandrel walls over span
        nseg = 8
        arch_r = (span - 2.2) * 0.5
        for s in range(nseg):
            a0 = math.pi * s / nseg
            a1 = math.pi * (s + 1) / nseg
            am = (a0 + a1) * 0.5
            uu = um - arch_r * math.cos(am)
            ya = (yt - 2.6) + arch_r * 0.52 * math.sin(am)
            spandrel_h = max(0.45, yt - ya)
            sx_, sz_ = P(uu, 0.0)
            mb.box(sx_, ya, sz_, (span / nseg) * 1.12, spandrel_h, W, STONE_OLD, yaw=yaw)
            # Moulded voussoir arch stone rib on both faces
            for side in (-1, 1):
                vx, vz = P(uu, side * (W * 0.5 + 0.08))
                mb.box(vx, ya - 0.12, vz, (span / nseg) * 1.15, 0.42, 0.24, STONE_OLD_D, yaw=yaw)
        # Warm night arch uplight inside each span
        ux, uz = P(um, 0.0)
        mb.sphere((ux, yt - 2.1, uz), 0.22, LED_WARM, st=4, sl=6, mat=2, light=i + 1)

    # Continuous dressed-stone pedestrian cobble deck & low stone parapets
    for s in range(36):
        u0 = -L * 0.5 + s * (L / 36.0)
        um = u0 + (L / 72.0)
        camber = 1.15 * (1.0 - (um / (L * 0.5)) ** 2)
        yt = deck_h + camber
        dx_, dz_ = P(um, 0.0)
        mb.box(dx_, yt - 0.15, dz_, (L / 36.0) + 0.15, 0.22, W + 0.15, STONE_COBBLE, yaw=yaw)
        for side in (-1, 1):
            px_, pz_ = P(um, side * (W * 0.5 - 0.22))
            mb.box(px_, yt + 0.05, pz_, (L / 36.0) + 0.08, 1.05, 0.44, STONE_OLD, yaw=yaw)
            mb.box(px_, yt + 1.10, pz_, (L / 36.0) + 0.08, 0.14, 0.52, STONE_OLD_D, yaw=yaw)

    # Iconic central south-facing Ottoman mihrab / watchtower bastion niche!
    bx, bz = P(0.0, -(W * 0.5 + 1.6))
    mb.box(bx, -3.0, bz, 5.4, deck_h + 6.4, 3.4, STONE_OLD, yaw=yaw)
    mb.box(bx, deck_h + 3.4, bz, 5.8, 0.35, 3.8, STONE_OLD_D, yaw=yaw)
    mb.lathe(bx, bz, [(1.6, deck_h + 3.75), (0.1, deck_h + 4.95)], STONE_OLD_D, n=12)

    ring = [tuple(p0 - np.array([nx, nz]) * 5), tuple(p1 - np.array([nx, nz]) * 5),
            tuple(p1 + np.array([nx, nz]) * 5), tuple(p0 + np.array([nx, nz]) * 5)]
    hide_boxes = [[min(p0[0], p1[0]) - 8, -10, min(p0[1], p1[1]) - 8,
                   max(p0[0], p1[0]) + 8, 25, max(p0[1], p1[1]) + 8]]
    return write_ultra_asset(
        mb, "osm_square_stone_bridge", float(ctr[0]), float(ctr[1]), ring,
        address="Stone Bridge (Kamen Most)", status="wave 3 pass 01",
        freestanding=True, elevation_mode="terrain_min", skirt=False,
        hide_boxes=hide_boxes, night_attr="_FIXTURE_ID", emission_linear=(1.0, 0.82, 0.48),
    )


# ---------------------------------------------------------------------------
# 2. Eye Bridge / Bridge of Civilizations (pierced spandrels, 28 statues, 16 lamps)
# ---------------------------------------------------------------------------

def build_eye_bridge():
    mb = MeshBuilder()
    p0 = np.array([463.7, 139.0])
    p1 = np.array([516.5, 69.5])
    ctr = (p0 + p1) * 0.5
    d = p1 - p0
    L = float(np.linalg.norm(d))  # ~87.3m
    yaw = math.atan2(d[1], d[0])
    tx, tz = d[0] / L, d[1] / L
    nx, nz = -tz, tx
    W = 9.2
    deck_h = 5.6
    world_lamps = []

    def P(u, v):
        return (tx * u + nx * v, tz * u + nz * v)

    # 3 graceful arched white concrete/stone spans with pierced spandrel cutouts (matching 09d48f6d photo!)
    for span_u in (-L * 0.32, 0.0, L * 0.32):
        # Twin river piers
        if span_u != 0.0:
            px, pz = P(span_u * 0.55, 0.0)
            mb.box(px, -3.5, pz, 2.4, deck_h + 2.2, W + 0.6, WHITE_STONE_D, yaw=yaw)
        for s in range(10):
            t = -0.5 + (s + 0.5) / 10.0
            uu = span_u + t * (L / 3.0)
            arch_y = deck_h - 3.0 + 2.4 * (1.0 - (t * 2.0) ** 2)
            ax_, az_ = P(uu, 0.0)
            # Curved arch rib beneath deck
            mb.box(ax_, arch_y, az_, (L / 28.0), 0.55, W - 0.4, WHITE_STONE, yaw=yaw)
            # Pierced vertical spandrel struts (leaving open triangular/arched cutouts like real photo!)
            if s % 2 == 0:
                for side in (-1, 1):
                    sx_, sz_ = P(uu, side * (W * 0.46))
                    mb.box(sx_, arch_y + 0.4, sz_, 0.55, max(0.3, deck_h - arch_y - 0.3), 0.55, WHITE_STONE, yaw=yaw)

    # Continuous white stone deck + central widened circular "Eye" platform
    mb.box(0.0, deck_h - 0.25, 0.0, L, 0.38, W, WHITE_STONE, yaw=yaw)
    mb.lathe(0.0, 0.0, [(9.2, deck_h - 0.28), (9.2, deck_h + 0.14)], WHITE_STONE, n=32)
    mb.lathe(0.0, 0.0, [(4.2, deck_h + 0.14), (4.2, deck_h + 0.18)], GLASS_BLUE, n=24, mat=2)

    # White turned-stone balustrades + 28 bronze patina statues + 16 ornate 3-globe vintage lampposts!
    lid = 1
    for side in (-1, 1):
        # Balustrade rails & turned balusters
        bx, bz = P(0.0, side * (W * 0.47))
        mb.box(bx, deck_h + 0.12, bz, L, 0.18, 0.34, WHITE_STONE_D, yaw=yaw)
        mb.box(bx, deck_h + 1.02, bz, L, 0.14, 0.38, WHITE_STONE, yaw=yaw)
        for k in range(60):
            u = -L * 0.48 + k * (L * 0.96 / 59.0)
            px, pz = P(u, side * (W * 0.47))
            mb.box(px, deck_h + 0.30, pz, 0.12, 0.72, 0.14, WHITE_STONE, yaw=yaw)
        # 14 bronze statues + 8 lamps per side (28 statues, 16 lamps total!)
        for k in range(14):
            u = -L * 0.46 + k * (L * 0.92 / 13.0)
            v = side * (W * 0.48 + (3.2 if abs(u) < 6.0 else 0.0))
            sx, sz = P(u, v)
            add_mini_statue(mb, sx, deck_h + 0.12, sz, yaw + (math.pi / 2 if side < 0 else -math.pi / 2), col=BRONZE_PAT, scale=0.95)
            if k % 2 == 0:
                lx, lz = P(u + 1.8, v)
                mb.streetlamp_3globe(lx, deck_h + 0.12, lz, h=4.4, light_id=lid)
                world_lamps.append((float(ctr[0]) + lx, float(ctr[1]) + lz, deck_h + 0.12))
                lid += 1

    ring = [tuple(p0 - np.array([nx, nz]) * 7), tuple(p1 - np.array([nx, nz]) * 7),
            tuple(p1 + np.array([nx, nz]) * 7), tuple(p0 + np.array([nx, nz]) * 7)]
    return write_ultra_asset(
        mb, "osm_square_eye_bridge", float(ctr[0]), float(ctr[1]), ring,
        address="Eye Bridge (Bridge of Civilizations)", status="wave 3 pass 01",
        freestanding=True, elevation_mode="terrain_min", skirt=False,
        lamps=world_lamps, night_attr="_FIXTURE_ID", emission_linear=(1.0, 0.84, 0.50),
    )


# ---------------------------------------------------------------------------
# 3. Art Bridge (Most na Umetnosta) - 29 bronze artist statues + 14 golden lampposts
# ---------------------------------------------------------------------------

def build_art_bridge():
    mb = MeshBuilder()
    p0 = np.array([638.3, 213.6])
    p1 = np.array([669.1, 141.3])
    ctr = (p0 + p1) * 0.5
    d = p1 - p0
    L = float(np.linalg.norm(d))  # ~78.6m
    yaw = math.atan2(d[1], d[0])
    tx, tz = d[0] / L, d[1] / L
    nx, nz = -tz, tx
    W = 8.6
    deck_h = 5.4
    world_lamps = []

    def P(u, v):
        return (tx * u + nx * v, tz * u + nz * v)

    # Graceful arched span + central widened platform
    for s in range(18):
        t = -0.5 + (s + 0.5) / 18.0
        uu = t * L
        arch_y = deck_h - 2.8 + 2.3 * (1.0 - (t * 2.0) ** 2)
        ax_, az_ = P(uu, 0.0)
        mb.box(ax_, arch_y, az_, (L / 17.0), 0.55, W - 0.3, WHITE_STONE, yaw=yaw)
    mb.box(0.0, deck_h - 0.25, 0.0, L, 0.36, W, WHITE_STONE, yaw=yaw)
    mb.box(0.0, deck_h - 0.28, 0.0, 14.0, 0.42, 13.5, WHITE_STONE, yaw=yaw)
    # Central centerpiece artist statue (Tose Proeski / Milcho Manchevski era hub)
    add_mini_statue(mb, 0.0, deck_h + 0.14, 0.0, yaw, col=BRONZE, scale=1.22)

    lid = 1
    for side in (-1, 1):
        bx, bz = P(0.0, side * (W * 0.47))
        mb.box(bx, deck_h + 0.12, bz, L, 0.18, 0.32, WHITE_STONE_D, yaw=yaw)
        mb.box(bx, deck_h + 1.00, bz, L, 0.14, 0.36, WHITE_STONE, yaw=yaw)
        for k in range(14):
            u = -L * 0.46 + k * (L * 0.92 / 13.0)
            v = side * (W * 0.48 + (2.2 if abs(u) < 6.5 else 0.0))
            sx, sz = P(u, v)
            add_mini_statue(mb, sx, deck_h + 0.12, sz, yaw + (math.pi / 2 if side < 0 else -math.pi / 2), col=BRONZE, scale=0.95)
            if k % 2 == 0:
                lx, lz = P(u + 1.6, v)
                mb.streetlamp_3globe(lx, deck_h + 0.12, lz, h=4.5, iron=GOLD, gold=GOLD, light_id=lid)
                world_lamps.append((float(ctr[0]) + lx, float(ctr[1]) + lz, deck_h + 0.12))
                lid += 1

    ring = [tuple(p0 - np.array([nx, nz]) * 7), tuple(p1 - np.array([nx, nz]) * 7),
            tuple(p1 + np.array([nx, nz]) * 7), tuple(p0 + np.array([nx, nz]) * 7)]
    return write_ultra_asset(
        mb, "osm_square_art_bridge", float(ctr[0]), float(ctr[1]), ring,
        address="Art Bridge (Most na Umetnosta)", status="wave 3 pass 01",
        freestanding=True, elevation_mode="terrain_min", skirt=False,
        lamps=world_lamps, night_attr="_FIXTURE_ID", emission_linear=(1.0, 0.84, 0.46),
    )


# ---------------------------------------------------------------------------
# 4. Vardar Quay Walls, Balustrades & Riverside Lamps (North & South banks)
# ---------------------------------------------------------------------------

def build_vardar_quays():
    mb = MeshBuilder()
    CX, CZ = 490.0, 100.0
    world_lamps = []
    lid = 1

    # South bank polyline (Kej 13 Noemvri) & North bank polyline (Archaeological Museum / MNT)
    banks = [
        [(260, -145), (350, 20), (430, 88), (520, 155), (645, 222), (740, 255)],   # South bank
        [(315, -165), (415, -45), (515, 52), (610, 118), (710, 160), (785, 195)],  # North bank
    ]
    for b_idx, pts in enumerate(banks):
        for i in range(len(pts) - 1):
            a = np.array(pts[i], float) - np.array([CX, CZ])
            b = np.array(pts[i + 1], float) - np.array([CX, CZ])
            d = b - a
            L = float(np.linalg.norm(d))
            yaw = math.atan2(d[1], d[0])
            tx, tz = d[0] / L, d[1] / L
            nx, nz = (-tz, tx) if b_idx == 0 else (tz, -tx)
            mx, mz = (a[0] + b[0]) * 0.5, (a[1] + b[1]) * 0.5
            # Dark-stone retaining wall + sloped stone riprap + lower walk + white neoclassical upper balustrade
            mb.box(mx, -2.4, mz, L, 4.2, 1.2, STONE_OLD_D, yaw=yaw)
            mb.box(mx + nx * 2.2, -1.8, mz + nz * 2.2, L, 0.45, 3.6, STONE_COBBLE, yaw=yaw)
            mb.box(mx - nx * 0.2, 1.80, mz - nz * 0.2, L, 0.20, 0.40, WHITE_STONE_D, yaw=yaw)
            mb.box(mx - nx * 0.2, 2.72, mz - nz * 0.2, L, 0.14, 0.44, WHITE_STONE, yaw=yaw)
            nb = max(4, int(L / 1.8))
            for k in range(nb):
                t = (k + 0.5) / nb
                px, pz = a[0] + d[0] * t - nx * 0.2, a[1] + d[1] * t - nz * 0.2
                mb.box(px, 2.00, pz, 0.14, 0.72, 0.16, WHITE_STONE, yaw=yaw)
            # Riverside vintage lampposts every 26m
            nl = max(1, int(L / 26.0))
            for k in range(nl):
                t = (k + 0.5) / nl
                lx, lz = a[0] + d[0] * t - nx * 1.4, a[1] + d[1] * t - nz * 1.4
                mb.streetlamp_3globe(lx, 1.80, lz, h=4.4, light_id=lid)
                world_lamps.append((CX + lx, CZ + lz, 1.80))
                lid += 1

    ring = [(250, -175), (795, -175), (795, 265), (250, 265)]
    return write_ultra_asset(
        mb, "osm_square_vardar_quays", CX, CZ, ring,
        address="Vardar River Quays & Neoclassical Balustrades", status="wave 3 pass 01",
        freestanding=True, elevation_mode="terrain_min", skirt=False,
        lamps=world_lamps, night_attr="_FIXTURE_ID", emission_linear=(1.0, 0.84, 0.50),
    )


# ---------------------------------------------------------------------------
# 5. Vardar Weeping-Willow Concrete Plinth Islands
# ---------------------------------------------------------------------------

def build_vardar_willows():
    mb = MeshBuilder()
    CX, CZ = 472.0, 65.0
    sites = [(-14.0, -12.0), (0.0, 2.0), (14.0, 15.0)]
    for lx, lz in sites:
        # Square concrete planter plinth rising from the Vardar riverbed
        mb.box(lx, -2.5, lz, 3.8, 4.4, 3.8, CONCRETE, yaw=0.6)
        mb.box(lx, 1.9, lz, 4.1, 0.22, 4.1, WHITE_STONE_D, yaw=0.6)
        # Trunk & drooping weeping willow crown
        mb.tube((lx, 2.0, lz), (lx + 0.2, 5.2, lz - 0.1), 0.34, 0.22, TRUNK, n=10)
        mb.ellipsoid((lx + 0.2, 6.2, lz), (0, 1, 0), 2.8, 2.4, 2.8, WILLOW_LEAF, st=8, sl=14)
        for k in range(14):
            a = math.tau * k / 14.0
            r = 1.9 + 0.5 * (k % 2)
            mb.tube((lx + r * math.cos(a), 6.1, lz + r * math.sin(a)),
                    (lx + (r + 0.35) * math.cos(a), 2.1 + 0.4 * (k % 3), lz + (r + 0.35) * math.sin(a)),
                    0.18, 0.06, WILLOW_DARK if k % 2 else WILLOW_LEAF, n=6)

    ring = [(CX - 20, CZ - 20), (CX + 20, CZ - 20), (CX + 20, CZ + 22), (CX - 20, CZ + 22)]
    return write_ultra_asset(
        mb, "osm_square_vardar_willows", CX, CZ, ring,
        address="Vardar River Weeping-Willow Islands", status="wave 3 pass 01",
        freestanding=True, elevation_mode="terrain_min", skirt=False,
    )


# ---------------------------------------------------------------------------
# 6-8. Three Overdetailed Vardar Galleon Ships (Royal Macedonia, Senigallia, Srekja)
# ---------------------------------------------------------------------------

def build_galleon(folder_name, address, cx, cz, yaw, hull_col=WOOD_DARK, trim_col=GOLD):
    mb = MeshBuilder()
    ca, sa = math.cos(yaw), math.sin(yaw)

    def P(f, h, s=0.0):
        return (ca * f - sa * s, h, sa * f + ca * s)

    # Concrete riverbed piers supporting the permanent galleon structure
    for fu in (-11.0, -3.5, 4.0, 11.0):
        mb.box(*P(fu, -3.5, 0.0), 2.2, 4.2, 5.4, CONCRETE, yaw=yaw)

    # Curved 3-tier timber-clad galleon hull (length 34m, beam 9.2m, rising to high ornate stern castle!)
    n_sec = 16
    for i in range(n_sec):
        t0, t1 = -1.0 + 2.0 * i / n_sec, -1.0 + 2.0 * (i + 1) / n_sec
        tm = (t0 + t1) * 0.5
        f = tm * 16.5
        # Ship beam profile: pointed bow (+f), full midship, broad raised stern (-f)
        beam = 4.6 * math.sin(math.acos(max(-0.98, min(0.98, tm * 0.88))))
        if tm < -0.55:
            beam = max(beam, 3.6)  # broad flat transom stern
        # Hull height rises dramatically toward the 3-tier stern castle
        h_top = 4.8 + (2.8 if tm < -0.45 else 1.2 if tm > 0.65 else 0.0)
        mb.box(*P(f, 0.4, 0.0), (33.5 / n_sec) * 1.12, h_top, beam * 2.0, hull_col, yaw=yaw)
        # Golden rub-rail strakes along both hull sides
        for side in (-1, 1):
            for yh in (2.2, 3.8, h_top - 0.1):
                mb.box(*P(f, yh, side * (beam + 0.06)), (33.5 / n_sec) * 1.12, 0.18, 0.16, trim_col, yaw=yaw, mat=1)
            # Illuminated cabin portholes / gallery windows along hull
            if abs(tm) < 0.78:
                mb.box(*P(f, 2.7, side * (beam + 0.08)), 1.05, 0.95, 0.14, GLASS_WARM, yaw=yaw, mat=2, light=i + 1)

    # Ornate 3-tier stern gallery windows (matching 6cd25a6b_Bridge_of_Civilizations_Skopje_1.jpg!)
    for row_y, w_row in ((3.2, 6.2), (4.8, 6.6), (6.4, 6.8)):
        for k in range(5):
            s = -w_row * 0.42 + k * (w_row * 0.84 / 4.0)
            mb.box(*P(-16.65, row_y, s), 0.18, 1.15, 0.95, GLASS_WARM, yaw=yaw, mat=2, light=20 + k)
            mb.box(*P(-16.72, row_y + 1.15, s), 0.24, 0.14, 1.12, trim_col, yaw=yaw, mat=1)
    # Stern poop-deck ornate lanterns
    for s in (-2.4, 0.0, 2.4):
        mb.lathe(*P(-16.4, 0.0, s)[::2], [(0.24, 8.2), (0.34, 8.65), (0.20, 9.05)], GLASS_WARM, n=10, mat=2, light=28)

    # Timber main deck + gunwale bulwarks + outdoor restaurant tables/awnings
    mb.box(*P(1.0, 5.15, 0.0), 22.0, 0.18, 8.2, WOOD_DECK, yaw=yaw)
    for k in range(4):
        fu = -4.0 + k * 3.8
        for s in (-2.2, 2.2):
            mb.lathe(*P(fu, 0.0, s)[::2], [(0.75, 6.1), (0.75, 6.18)], WOOD_MID, n=10)
            mb.tube(P(fu, 5.3, s), P(fu, 6.1, s), 0.08, 0.08, IRON, n=6, mat=1)

    # Long angled bowsprit + golden figurehead
    mb.tube(P(15.5, 5.4, 0.0), P(23.5, 8.2, 0.0), 0.28, 0.12, WOOD_MID, n=10)
    mb.ellipsoid(P(16.8, 4.8, 0.0), (ca, 0.2, sa), 0.75, 0.42, 0.36, trim_col, st=6, sl=10, mat=1)

    # Three tall wooden masts (fore, main, mizzen) with 3 horizontal yardarms each, crow's nests & shroud rigging!
    masts = [(8.5, 19.5, 7.6), (-0.5, 23.0, 9.2), (-10.5, 17.5, 6.4)]
    for mf, mh, yw in masts:
        mb.tube(P(mf, 5.2, 0.0), P(mf, 5.2 + mh, 0.0), 0.34, 0.14, WOOD_MID, n=12)
        # Crow's nest platform
        mb.lathe(*P(mf, 0.0, 0.0)[::2], [(1.05, 5.2 + mh * 0.56), (1.18, 5.2 + mh * 0.60), (1.05, 5.2 + mh * 0.63)], WOOD_DARK, n=12)
        # 3 horizontal yardarms per mast
        for frac, yscale in ((0.42, 1.0), (0.68, 0.78), (0.88, 0.54)):
            yy = 5.2 + mh * frac
            hw = yw * yscale * 0.5
            mb.tube(P(mf, yy, -hw), P(mf, yy, hw), 0.13, 0.13, WOOD_DARK, n=8)
        # Shroud rigging ropes from mast top to both gunwales
        for side in (-1, 1):
            for rf in (-1.2, 0.0, 1.2):
                mb.tube(P(mf + rf, 5.3, side * 4.2), P(mf, 5.2 + mh * 0.62, side * 0.35), 0.035, 0.025, IRON, n=5)
    # Macedonian flag flying from mainmast peak
    mb.quad(P(-0.5, 25.8, 0.0), P(-3.6, 25.9, 0.2), P(-3.6, 27.9, 0.2), P(-0.5, 27.8, 0.0), FLAG_RED, double_sided=True)
    mb.sphere(P(-2.0, 26.85, 0.1), 0.32, FLAG_GOLD, st=5, sl=8)

    # Wooden access gangplank connecting galleon to south quay
    mb.box(*P(0.0, 3.8, -6.8), 2.8, 0.24, 6.5, WOOD_DECK, yaw=yaw)

    ring = [
        (cx + P(-18, 0, -6)[0], cz + P(-18, 0, -6)[2]),
        (cx + P(22, 0, -6)[0], cz + P(22, 0, -6)[2]),
        (cx + P(22, 0, 6)[0], cz + P(22, 0, 6)[2]),
        (cx + P(-18, 0, 6)[0], cz + P(-18, 0, 6)[2]),
    ]
    return write_ultra_asset(
        mb, folder_name, cx, cz, ring,
        address=address, status="wave 4 pass 01",
        freestanding=True, elevation_mode="terrain_min", skirt=False,
        night_attr="_FIXTURE_ID", emission_linear=(1.0, 0.80, 0.44),
    )


def main():
    build_stone_bridge()
    build_eye_bridge()
    build_art_bridge()
    build_vardar_quays()
    build_vardar_willows()
    build_galleon("osm_square_galleon_royal", "Royal Macedonia Vardar Galleon", 452.0, 72.0, 0.72)
    build_galleon("osm_square_galleon_senigallia", "Hotel & Restaurant Senigallia Galleon", 552.0, 168.0, 0.56, hull_col=(82, 48, 28))
    build_galleon("osm_square_galleon_srekja", "Srekja Vardar Galleon", 352.0, -30.0, 0.92, hull_col=(68, 40, 24))


if __name__ == "__main__":
    main()
