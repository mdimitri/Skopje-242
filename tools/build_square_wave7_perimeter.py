"""Generate Wave 7 Overdetailed Ultra GLBs for ALL remaining ~240 OSM buildings inside the user's red perimeter
plus curated perimeter greenery (Maksim Gorki pink cherry trees, Kej 13 Noemvri canopy, Ulica Makedonija trees).

Skips any OSM ID that already has a bespoke hero Ultra asset in Waves 2, 5, or 6 so zero bespoke models are overwritten.
"""
import json
import math
from pathlib import Path
import re
import sys

import numpy as np
import shapely.geometry as sg

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))
import geo  # noqa: E402
from square_kit import MeshBuilder, write_ultra_asset  # noqa: E402
from build_square_wave2 import (  # noqa: E402
    local_ring, add_overdetailed_facade,
    CREAM, CREAM_W, CREAM_D, OCHRE, STONE_L, STONE_M,
    GRANITE_DARK, GRANITE_CHAR, GLASS_BLUE, GLASS_DARK, ROOF_SLATE,
)

# Exact user red-perimeter polygon (lat, lon)
RED_LATLON = [
    (42.0002, 21.4282),
    (42.0005, 21.4342),
    (41.9999, 21.4394),
    (41.9958, 21.4384),
    (41.9936, 21.4368),
    (41.9922, 21.4345),
    (41.9925, 21.4328),
    (41.9941, 21.4306),
    (41.9949, 21.4272),
    (41.9978, 21.4268),
]

# Hero OSM IDs already authored in Waves 2, 5, 6 (never overwrite)
BESPOKE_IDS = {
    1363071273, 223386513, 1370697124, 1447160519, 182149674, 28212898, 1366550563, 411092501,
    229930502, 176159881, 172180530, 172186249, 1562150984, 1562150985, 229930501, 197382023,
    229930498, 230982226, 32854550, 172171547,
    28212881, 1459100261, 1373264751, 1459332359, 1111175157, 1459379765, 28212860, 28212854,
    239422349, 176051871, 1551877723, 32490009, 175288375, 175288373, 32688908,
    # Construction sub-ways inside Officers' Hall footprint
    411092502, 411092504, 411092499,
}

# Authentic Skopje Centar architectural style presets
STYLES = [
    # 0: Pre-war / Neoclassical cream-ochre Centar apartment block
    dict(wall=CREAM, trim=CREAM_W, glass=GLASS_BLUE, pilasters=True, arched=True, pediments=True, juliette=True, cw=False, bal=True),
    # 1: Warm terracotta / ochre Skopje townhouse
    dict(wall=(214, 178, 132), trim=CREAM_W, glass=GLASS_BLUE, pilasters=True, arched=False, pediments=True, juliette=True, cw=False, bal=False),
    # 2: Yugoslav modernist / Gradski Zid concrete-cream residential block
    dict(wall=(218, 214, 204), trim=STONE_M, glass=GLASS_BLUE, pilasters=True, arched=False, pediments=False, juliette=True, cw=False, bal=False),
    # 3: Contemporary Centar dark-glass & granite office/commercial
    dict(wall=GRANITE_DARK, trim=ROOF_SLATE, glass=GLASS_DARK, pilasters=False, arched=False, pediments=False, juliette=False, cw=True, bal=False),
    # 4: Soft sandstone / beige embassy & Maksim Gorki villa style
    dict(wall=(226, 212, 186), trim=CREAM_W, glass=GLASS_BLUE, pilasters=True, arched=True, pediments=True, juliette=False, cw=False, bal=True),
]


def safe_slug(name, oid):
    s = re.sub(r"[^A-Za-z0-9]+", "_", name).strip("_")[:28]
    return f"osm_{oid}_{s}" if s else f"osm_{oid}_Centar"


def build_remaining_perimeter_buildings():
    red_poly = sg.Polygon([geo.project(lat, lon) for lat, lon in RED_LATLON])
    data = json.load(open(ROOT / "data/osm/buildings.json", encoding="utf-8"))
    built = 0
    total_tris = 0

    for e in data["elements"]:
        oid = e["id"]
        if oid in BESPOKE_IDS:
            continue
        g = e.get("geometry")
        if not g or len(g) < 3:
            continue
        pts = [geo.project(p["lat"], p["lon"]) for p in g]
        if len(pts) > 2 and pts[0] == pts[-1]:
            pts = pts[:-1]
        if len(pts) < 3:
            continue
        arr = np.asarray(pts, np.float64)
        cx, cz = float(arr[:, 0].mean()), float(arr[:, 1].mean())
        if not red_poly.contains(sg.Point(cx, cz)):
            continue
        area = 0.5 * np.sum(arr[:, 0] * np.roll(arr[:, 1], -1) - arr[:, 1] * np.roll(arr[:, 0], -1))
        if abs(area) < 18.0:
            continue
        if area < 0:
            pts = pts[::-1]

        t = e.get("tags", {})
        bkind = t.get("building", "yes")
        if bkind in ("construction", "ruins", "roof"):
            continue
        lvl_str = str(t.get("building:levels", "")).strip()
        try:
            floors = max(2, min(12, int(float(lvl_str))))
        except Exception:
            # Infer realistic Skopje Centar floor count from footprint area & kind
            if bkind in ("office", "hotel", "commercial"):
                floors = 6 if abs(area) > 450 else 5
            elif bkind in ("apartments", "residential"):
                floors = 6 if abs(area) > 350 else 4
            elif bkind in ("house", "retail"):
                floors = 3
            else:
                floors = 5 if abs(area) > 300 else 3

        st = STYLES[oid % len(STYLES)]
        if bkind in ("office", "commercial", "hotel") and oid % 2 == 0:
            st = STYLES[3]

        _, _, loc = local_ring(pts)
        mb = MeshBuilder()
        add_overdetailed_facade(
            mb, loc, floors=floors, floor_h=3.25, ground_h=4.1,
            wall_col=st["wall"], trim_col=st["trim"], glass_col=st["glass"],
            bay_w=3.2, pilasters=st["pilasters"], arched_ground=st["arched"],
            pediments=st["pediments"], juliette=st["juliette"],
            curtain_wall=st["cw"], balustrade=st["bal"], cornice_h=0.52,
            roof_hvac=(abs(area) > 180.0),
        )
        folder = safe_slug(t.get("name:en") or t.get("name") or "", oid)
        write_ultra_asset(
            mb, folder, cx, cz, pts,
            address=t.get("name") or t.get("addr:street") or f"Centar Block {oid}",
            district="Centar - Red Perimeter",
            status="wave 7 pass 01",
            freestanding=False,
            night_attr="_WINDOW_ID",
            emission_linear=(1.0, 0.80, 0.46),
        )
        built += 1
        total_tris += mb.triangle_count()

    print(f"[wave7] built {built} perimeter Ultra buildings, {total_tris:,} total tris", flush=True)


def build_perimeter_greenery():
    """Curated signature Skopje Centar greenery: Maksim Gorki cherry blossoms, Kej 13 Noemvri & Makedonija St trees."""
    mb = MeshBuilder()
    CX, CZ = 286.65, 152.30
    CHERRY_PINK = (238, 146, 178)
    CHERRY_LIGHT = (248, 184, 206)
    LEAF_GREEN = (74, 122, 56)
    LEAF_GOLD = (188, 150, 56)
    TRUNK = (88, 66, 48)

    def tree(wx, wz, h, r, leaf_col):
        lx, lz = wx - CX, wz - CZ
        mb.tube((lx, 0.0, lz), (lx, h, lz), 0.24, 0.14, TRUNK, n=8)
        mb.ellipsoid((lx, h + r * 0.6, lz), (0, 1, 0), r, r * 0.82, r, leaf_col, st=6, sl=10)

    # 1. Iconic Maksim Gorki Street Japanese Cherry Blossom avenue (18 pink-blossoming trees!)
    for k in range(9):
        t = k / 8.0
        bx = 45.0 + 135.0 * t
        bz = 112.0 + 24.0 * t
        tree(bx, bz - 5.5, 3.6, 2.5, CHERRY_PINK if k % 2 == 0 else CHERRY_LIGHT)
        tree(bx, bz + 5.5, 3.8, 2.6, CHERRY_LIGHT if k % 2 == 0 else CHERRY_PINK)

    # 2. Golden/green deciduous trees framing Pelister / Tsar Samoil & Ulica Makedonija
    for k in range(12):
        t = k / 11.0
        ux = 264.0 - 28.0 * t
        uz = 205.0 + 175.0 * t
        tree(ux - 8.5, uz, 4.4, 2.7, LEAF_GOLD if k < 2 else LEAF_GREEN)
        tree(ux + 8.5, uz, 4.2, 2.6, LEAF_GREEN)

    # 3. Kej 13 Noemvri riverside deciduous canopy lining the south quay from Telekom to Holiday Inn
    for k in range(14):
        t = k / 13.0
        kx = 385.0 + 255.0 * t
        kz = 110.0 + 130.0 * t
        tree(kx, kz + 6.5, 4.8, 3.0, LEAF_GREEN if k % 4 else LEAF_GOLD)

    ring = [(30.0, 90.0), (650.0, 90.0), (650.0, 390.0), (30.0, 390.0)]
    return write_ultra_asset(
        mb, "osm_square_perimeter_greenery", CX, CZ, ring,
        address="Skopje Center Signature Greenery (Maksim Gorki Cherry Blossoms, Makedonija St, Kej 13 Noemvri)",
        status="wave 7 pass 01",
        freestanding=True, elevation_mode="terrain_mean", skirt=False,
    )


def main():
    build_remaining_perimeter_buildings()
    build_perimeter_greenery()


if __name__ == "__main__":
    main()
