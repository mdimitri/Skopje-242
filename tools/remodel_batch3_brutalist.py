"""Batch 3 Pass 02 — Bespoke Photo-Accurate Remodel of 4 Skopje Brutalist & Modernist Icons:
  1. osm_32490009_Central_Post_Office - Janko Konstantinov's iconic concrete lotus Counter Hall (16 flaring sculptural hyperbolic concrete petals, 6 cylindrical stair/service towers with porthole windows, deep vertical clerestory glazing, cantilevered compression ring, ribbed cupola dome & glowing skylight oculus)
  2. osm_32854550_National_Opera      - Biro 71's dramatic folded-plate white concrete origami roof sails with raised precast panel seam ribs, cantilevered triangular prow peak, horizontal white entrance marquee with 3D lettering, crimson foyer curtains, ticket vestibule, and broad stepped marble amphitheater plaza stairs
  3. osm_230982226_Philharmonic       - Dark gunmetal-grey ribbed multi-arch curved metal roof shell (grand plaza arch + twin-arch W-curve side vault) with thick pewter-grey fascia arch bands, full-height blue-tinted curtain-wall glazing, thick dark cylindrical foyer columns, and wide monumental stone entrance staircase
  4. osm_28212881_GTC                 - Zivko Popovski's open-air terraced Brutalist shopping gallery with tall cream vertically-ribbed upper parapet fascia, signature bright-yellow vertical steel brackets, 3D blue-grey Cyrillic GTC + grid logo signage, colorful shop awnings, cascading balcony planters, sculptural cantilevered exterior concrete stairs, and landscaped Green Roof with pergolas & pavilions
"""
import json
import math
from pathlib import Path
import sys

import numpy as np
from shapely.geometry import Point, Polygon

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from square_kit import MeshBuilder, write_ultra_asset  # noqa: E402
from build_square_wave2 import (  # noqa: E402
    load_osm_rings, local_ring,
    CREAM, CREAM_W, CREAM_D, STONE_L, STONE_M, GLASS_BLUE, GLASS_DARK,
    GLASS_WARM, MULLION_W, IRON, GOLD, ROOF_SLATE,
)

# ── Palette tuned directly from real Skopje reference photos ──────────────────
CONC_RAW = (152, 148, 140)      # Board-marked Brutalist concrete (Post Office)
CONC_DARK = (116, 112, 105)     # Weathered concrete shadow / reveals
CONC_LIGHT = (182, 178, 170)    # Sunlit precast concrete
OPERA_WHITE = (224, 226, 228)   # White precast concrete origami sails (MOB)
OPERA_RIB = (196, 200, 204)     # Vertical precast concrete seam ribs
OPERA_SHAD = (168, 172, 178)    # Under-soffit / shaded concrete
MARBLE_STEP = (200, 202, 205)   # Stepped marble plaza stairs
VELVET_RED = (148, 28, 36)      # Crimson red foyer curtains behind MOB glass
PHIL_METAL = (60, 66, 74)       # Dark gunmetal ribbed Philharmonic shell
PHIL_RIB = (44, 49, 56)         # Corrugated dark metal rib ridges
PHIL_FASCIA = (108, 114, 122)   # Smooth pewter-grey curved arch fascia band
PHIL_GLASS = (74, 114, 140)     # Blue-tinted reflective curtain wall glass
PHIL_GLASS_D = (42, 68, 86)     # Deeper glass bays
PHIL_PLINTH = (198, 194, 186)   # Pale limestone ground plinth
GTC_FASCIA = (218, 212, 198)    # Off-white/cream ribbed concrete upper parapet
GTC_GROOVE = (184, 178, 166)    # Vertical concrete panel joints
GTC_YELLOW = (216, 180, 28)     # Iconic bright-yellow vertical steel brackets
GTC_LOGO_BLUE = (72, 92, 118)   # Classic blue-grey 3D GTC signage
GTC_AWN_BLUE = (34, 72, 134)    # Navy blue shop awning
GTC_AWN_CREAM = (214, 208, 194) # Cream shop awning
GTC_AWN_DARK = (46, 50, 56)     # Charcoal shop awning
GTC_AWN_TERRA = (156, 72, 52)   # Terracotta shop awning
GRASS_L = (86, 136, 62)         # Green Roof sunlit lawn
GRASS_D = (62, 106, 46)         # Green Roof deeper foliage / shrubs
TREE_LEAF_1 = (66, 118, 48)
TREE_LEAF_2 = (82, 134, 56)
TIMBER = (138, 96, 58)          # Green Roof timber pergolas & planters
DARK_MULLION = (42, 46, 52)


def _site_ring(rings, osm_id):
    ring = rings[osm_id]
    cx, cz, pts = local_ring(ring)
    return cx, cz, ring, pts


class WinSeq:
    def __init__(self, start=1):
        self.v = start

    def __call__(self):
        out = self.v
        self.v += 1
        return out


def _mrr_frame(pts):
    """Compute minimum rotated rectangle center (mx, mz), long-axis yaw, length L, width W."""
    poly = Polygon(pts)
    mrr = list(poly.minimum_rotated_rectangle.exterior.coords)[:4]
    edges = []
    for i in range(4):
        dx = mrr[(i + 1) % 4][0] - mrr[i][0]
        dz = mrr[(i + 1) % 4][1] - mrr[i][1]
        edges.append((math.hypot(dx, dz), math.atan2(dz, dx)))
    edges.sort(reverse=True)
    L, yaw = edges[0]
    W = edges[2][0]
    mx = sum(p[0] for p in mrr) / 4.0
    mz = sum(p[1] for p in mrr) / 4.0
    return mx, mz, yaw, L, W, poly


def _add_polygon_prism(mb: MeshBuilder, pts, y0, y1, col, cap_top=True, cap_bot=False, mat=0, col_top=None):
    """Extrude an arbitrary 2D polygon ring [(x,z), ...] with optional distinct top color."""
    mb.prism(pts, y0, y1, col, mat=mat)
    if cap_top and col_top is not None and col_top != col:
        mb.prism(pts, y1 - 0.06, y1 + 0.02, col_top, mat=mat)


def _add_tree(mb: MeshBuilder, x, y0, z, h=5.5, r=2.0, seed=0):
    """Multi-lobe ornamental urban tree with tapered trunk and layered foliage clusters."""
    rng = np.random.default_rng(seed)
    trunk_h = h * 0.42
    mb.tube((x, y0, z), (x, y0 + trunk_h, z), 0.18, 0.11, (92, 68, 48), n=7)
    for k in range(5):
        ang = k * 1.256 + float(rng.uniform(-0.2, 0.2))
        rad = r * (0.35 if k < 4 else 0.0)
        dy = trunk_h + r * (0.45 + 0.22 * (k % 2) + (0.38 if k == 4 else 0.0))
        cr = r * (0.62 if k < 4 else 0.72)
        col = TREE_LEAF_1 if (k + seed) % 2 == 0 else TREE_LEAF_2
        mb.ellipsoid((x + math.cos(ang) * rad, y0 + dy, z + math.sin(ang) * rad),
                     (0, 1, 0), cr * 0.82, cr, cr, col, st=5, sl=8)


def _add_3d_letter_bars(mb: MeshBuilder, cx, y0, cz, yaw, nyaw, text_width, letter_h, n_glyphs, col, depth=0.22):
    """Crisp geometric 3D fascia signage letters/bars readable at architectural distance."""
    tx, tz = math.cos(yaw), math.sin(yaw)
    nx, nz = math.cos(nyaw), math.sin(nyaw)
    step = text_width / max(1, n_glyphs)
    gw = step * 0.68
    for i in range(n_glyphs):
        u = -text_width * 0.5 + (i + 0.5) * step
        px = cx + tx * u + nx * (depth * 0.5)
        pz = cz + tz * u + nz * (depth * 0.5)
        # Alternate solid/split letterforms so the silhouette reads as crisp lettering, not a solid bar
        kind = i % 5
        if kind == 0:  # H / П / Н
            for s in (-0.34, 0.34):
                mb.box(px + tx * s * gw, y0, pz + tz * s * gw, gw * 0.26, letter_h, depth, col, yaw=yaw)
            mb.box(px, y0 + letter_h * 0.45, pz, gw * 0.85, letter_h * 0.20, depth, col, yaw=yaw)
        elif kind == 1:  # O / Д / А
            for s in (-0.35, 0.35):
                mb.box(px + tx * s * gw, y0, pz + tz * s * gw, gw * 0.24, letter_h, depth, col, yaw=yaw)
            mb.box(px, y0, pz, gw * 0.90, letter_h * 0.20, depth, col, yaw=yaw)
            mb.box(px, y0 + letter_h * 0.80, pz, gw * 0.90, letter_h * 0.20, depth, col, yaw=yaw)
        elif kind == 2:  # E / Б
            mb.box(px - tx * 0.34 * gw, y0, pz - tz * 0.34 * gw, gw * 0.26, letter_h, depth, col, yaw=yaw)
            for frac in (0.0, 0.42, 0.80):
                mb.box(px, y0 + letter_h * frac, pz, gw * 0.88, letter_h * 0.19, depth, col, yaw=yaw)
        elif kind == 3:  # T / Г
            mb.box(px, y0, pz, gw * 0.28, letter_h, depth, col, yaw=yaw)
            mb.box(px, y0 + letter_h * 0.80, pz, gw * 0.96, letter_h * 0.20, depth, col, yaw=yaw)
        else:  # И / N
            for s in (-0.34, 0.34):
                mb.box(px + tx * s * gw, y0, pz + tz * s * gw, gw * 0.24, letter_h, depth, col, yaw=yaw)
            mb.box(px, y0 + letter_h * 0.78, pz, gw * 0.90, letter_h * 0.20, depth, col, yaw=yaw)


# ═════════════════════════════════════════════════════════════════════════════
# 1. CENTRAL POST OFFICE — Janko Konstantinov's Iconic Brutalist Lotus Hall
# ═════════════════════════════════════════════════════════════════════════════
def build_central_post_office(rings):
    stem = "osm_32490009_Central_Post_Office"
    wcx, wcz, ring, pts = _site_ring(rings, 32490009)
    mb = MeshBuilder()
    next_win = WinSeq()

    # Exact footprint center (from the 76-point circular lotus + towers ring)
    mx, mz, _, _, _, poly = _mrr_frame(pts)
    cx, cz = 0.0, 0.0  # Footprint is already centered near (1.7, 1.8)
    cx, cz = mx, mz

    # 1) Ground Brutalist podium & basement skirt following exact 76-point OSM ring
    mb.prism(pts, -2.5, 1.8, CONC_DARK)
    mb.prism(pts, 1.8, 2.3, CONC_RAW)
    # Recessed dark shadow band under the lotus base
    mb.lathe(cx, cz, [(22.5, 1.8), (22.0, 2.5), (17.5, 2.5), (17.2, 4.2)], CONC_DARK, n=36)

    # 2) Inner circular glazed Counter Hall drum (deeply recessed behind the lotus petals!)
    r_drum = 16.8
    # Horizontal concrete gallery slabs inside the drum
    for y_slab in (2.4, 6.8, 11.2, 14.8):
        mb.lathe(cx, cz, [(r_drum + 0.35, y_slab), (r_drum + 0.35, y_slab + 0.55)], CONC_RAW, n=36)
    # 32-bay floor-to-ceiling dark-bronze glazed curtain wall around the rotunda drum
    n_bays = 32
    for i in range(n_bays):
        a0 = (i / n_bays) * 2.0 * math.pi
        a1 = ((i + 1) / n_bays) * 2.0 * math.pi
        am = 0.5 * (a0 + a1)
        bay_w = 2.0 * r_drum * math.sin(math.pi / n_bays)
        px = cx + math.cos(am) * (r_drum - 0.15)
        pz = cz + math.sin(am) * (r_drum - 0.15)
        tyaw = am + math.pi * 0.5
        # Two stacked illuminated window tiers per bay
        for tier, (ya, yb) in enumerate([(2.95, 6.75), (7.35, 11.15), (11.75, 14.75)]):
            wid = next_win()
            mb.box(px, ya, pz, bay_w * 0.84, yb - ya, 0.24, GLASS_DARK, yaw=tyaw, light=wid, mat=2)
        # Dark vertical structural mullion between bays
        mxp = cx + math.cos(a0) * (r_drum + 0.08)
        mzp = cz + math.sin(a0) * (r_drum + 0.08)
        mb.box(mxp, 2.4, mzp, 0.24, 12.6, 0.42, DARK_MULLION, yaw=a0 + math.pi * 0.5)

    # 3) ICONIC 16-PETAL SCULPTURAL CONCRETE LOTUS CROWN (8 primary massive buttress-petals + 8 secondary flared petals)
    tower_specs = [
        (cx + 4.0, cz - 24.5, 4.4, 15.8),   # North-East lobe
        (cx + 26.5, cz + 2.5, 4.8, 16.8),   # East lobe (tallest stair tower)
        (cx - 2.0, cz + 26.0, 4.6, 15.4),   # South lobe
        (cx - 26.8, cz - 2.0, 4.5, 16.2),   # West lobe
        (cx - 19.5, cz - 19.5, 4.2, 14.8),  # North-West lobe
    ]
    tower_angs = [math.atan2(tz - cz, tx - cx) for tx, tz, _, _ in tower_specs]

    n_petals = 16
    for k in range(n_petals):
        ang = (k / n_petals) * 2.0 * math.pi + 0.12
        is_primary = (k % 2 == 0)
        # Keep petals clear of the 5 cylindrical stair towers so zero tips clip into tower roofs!
        near_tower = any(abs((ang - ta + math.pi) % (2 * math.pi) - math.pi) < 0.28 for ta in tower_angs)
        r_top = (21.6 if near_tower else 26.8) if is_primary else (20.8 if near_tower else 23.8)
        h_top = (14.4 if near_tower else 15.8) if is_primary else 14.7
        w_base = 2.6 if is_primary else 1.8
        w_top = 5.4 if is_primary else 3.8
        thick = 1.45 if is_primary else 1.05
        ca, sa = math.cos(ang), math.sin(ang)
        tx, tz = -sa, ca  # tangent

        # Build smooth curved flaring petal from 7 stacked sloped segments
        n_seg = 7
        for s in range(n_seg):
            t0 = s / n_seg
            t1 = (s + 1) / n_seg
            # Smooth outward-flaring lotus curve (parabolic flare)
            r0 = 16.2 + (r_top - 16.2) * (t0 ** 1.35)
            r1 = 16.2 + (r_top - 16.2) * (t1 ** 1.35)
            y0 = 2.0 + (h_top - 2.0) * t0
            y1 = 2.0 + (h_top - 2.0) * t1
            w0 = w_base + (w_top - w_base) * (t0 ** 0.9)
            w1 = w_base + (w_top - w_base) * (t1 ** 0.9)

            # 4 corners of inner & outer face of this petal slice
            def _pt(r, y, u):
                return (cx + ca * r + tx * u, y, cz + sa * r + tz * u)

            # Outer sculptural face (slightly lighter concrete)
            p00 = _pt(r0, y0, -w0 * 0.5)
            p10 = _pt(r0, y0, +w0 * 0.5)
            p11 = _pt(r1, y1, +w1 * 0.5)
            p01 = _pt(r1, y1, -w1 * 0.5)
            # Inner face (recessed inward by thick)
            q00 = _pt(r0 - thick, y0, -w0 * 0.42)
            q10 = _pt(r0 - thick, y0, +w0 * 0.42)
            q11 = _pt(r1 - thick, y1, +w1 * 0.42)
            q01 = _pt(r1 - thick, y1, -w1 * 0.42)

            c_out = CONC_LIGHT if is_primary else CONC_RAW
            mb.quad(p00, p10, p11, p01, c_out)
            mb.quad(q10, q00, q01, q11, CONC_DARK)
            mb.quad(q00, p00, p01, q01, CONC_RAW)
            mb.quad(p10, q10, q11, p11, CONC_RAW)
            if s == n_seg - 1:
                mb.quad(p01, p11, q11, q01, CONC_LIGHT)
                # Pointed triangular lotus crown tip cap above each primary petal
                if is_primary:
                    tip = _pt(r1 + 0.9, y1 + 1.35, 0.0)
                    tip_in = _pt(r1 - thick * 0.7, y1 + 1.05, 0.0)
                    mb.tri(p01, p11, tip, CONC_LIGHT)
                    mb.tri(q11, q01, tip_in, CONC_DARK)
                    mb.quad(q01, p01, tip, tip_in, CONC_RAW)
                    mb.quad(p11, q11, tip_in, tip, CONC_RAW)

        # Diagonal structural concrete rib strut tying each primary petal back to the upper ring beam
        if is_primary:
            mb.tube(
                (cx + ca * 17.0, 14.5, cz + sa * 17.0),
                (cx + ca * (r_top - 1.2), h_top - 0.6, cz + sa * (r_top - 1.2)),
                0.55, 0.42, CONC_DARK, n=8,
            )

    # 4) HEAVY CANTILEVERED CONCRETE COMPRESSION RING BEAM & RIBBED CUPOLA DOME
    mb.lathe(cx, cz, [
        (16.2, 14.6), (22.8, 14.6), (23.4, 15.6), (22.6, 16.9),
        (19.8, 17.1), (19.6, 18.2),
    ], CONC_RAW, n=48)
    # Recessed clerestory ring glazing below the cupola dome
    n_cl = 24
    r_cl = 18.8
    for i in range(n_cl):
        a0 = (i / n_cl) * 2.0 * math.pi
        am = a0 + math.pi / n_cl
        bw = 2.0 * r_cl * math.sin(math.pi / n_cl)
        wid = next_win()
        mb.box(cx + math.cos(am) * r_cl, 17.15, cz + math.sin(am) * r_cl,
               bw * 0.80, 1.55, 0.26, GLASS_WARM, yaw=am + math.pi * 0.5, light=wid, mat=2)
        mb.box(cx + math.cos(a0) * (r_cl + 0.12), 17.0, cz + math.sin(a0) * (r_cl + 0.12),
               0.42, 1.9, 0.65, CONC_DARK, yaw=a0 + math.pi * 0.5)

    # Sculptural ribbed cupola dome (intact peak Skopje cupola with 16 radiating concrete ribs & glowing oculus!)
    dome_prof = []
    for s in range(13):
        t = s / 12.0
        ang = t * (math.pi * 0.44)
        rr = 19.4 * math.cos(ang)
        yy = 18.7 + 6.2 * math.sin(ang)
        dome_prof.append((max(3.6, rr), yy))
    mb.lathe(cx, cz, dome_prof, CONC_LIGHT, n=48)
    # 16 radiating external concrete dome ribs
    for k in range(16):
        ang = (k / 16.0) * 2.0 * math.pi + 0.12
        ca, sa = math.cos(ang), math.sin(ang)
        for s in range(8):
            t0, t1 = s / 8.0, (s + 1) / 8.0
            a0, a1 = t0 * math.pi * 0.43, t1 * math.pi * 0.43
            p0 = (cx + ca * (19.55 * math.cos(a0)), 18.7 + 6.25 * math.sin(a0), cz + sa * (19.55 * math.cos(a0)))
            p1 = (cx + ca * (19.55 * math.cos(a1)), 18.7 + 6.25 * math.sin(a1), cz + sa * (19.55 * math.cos(a1)))
            mb.tube(p0, p1, 0.28, 0.22, CONC_DARK, n=6)
    # Central glazed skylight oculus crown
    mb.lathe(cx, cz, [(4.2, 24.5), (4.2, 25.6), (3.4, 26.2), (0.01, 26.5)], CONC_RAW, n=24)
    for i in range(12):
        am = (i + 0.5) / 12.0 * 2.0 * math.pi
        wid = next_win()
        mb.box(cx + math.cos(am) * 3.85, 24.65, cz + math.sin(am) * 3.85,
               1.55, 0.85, 0.25, GLASS_WARM, yaw=am + math.pi * 0.5, light=wid, mat=2)

    # 5) 5 SIGNATURE CYLINDRICAL CONCRETE STAIR/UTILITY TOWERS WITH PORTHOLE WINDOWS
    for tx, tz, tr, th in tower_specs:
        # Board-marked concrete cylinder with horizontal expansion grooves
        mb.lathe(tx, tz, [
            (tr + 0.25, -1.5), (tr + 0.25, 2.0), (tr, 2.1),
            (tr, th - 0.8), (tr + 0.35, th - 0.6), (tr + 0.35, th), (0.01, th + 0.05),
        ], CONC_RAW, n=24)
        for y_ring in (5.5, 9.2, 12.8):
            mb.lathe(tx, tz, [(tr + 0.14, y_ring), (tr + 0.14, y_ring + 0.22)], CONC_DARK, n=24)
        # Signature Brutalist circular porthole windows on the outward side of each tower
        out_ang = math.atan2(tz - cz, tx - cx)
        for da in (-0.55, 0.0, 0.55):
            pa = out_ang + da
            for py in (4.8, 8.5, 12.2):
                if py < th - 1.5:
                    px = tx + math.cos(pa) * (tr + 0.06)
                    pz = tz + math.sin(pa) * (tr + 0.06)
                    nx, nz = math.cos(pa), math.sin(pa)
                    mb.ellipsoid((px, py, pz), (nx, 0, nz), 0.22, 0.68, 0.68, CONC_DARK, st=5, sl=12)
                    wid = next_win()
                    mb.ellipsoid((px + nx * 0.08, py, pz + nz * 0.08), (nx, 0, nz),
                                 0.14, 0.48, 0.48, GLASS_DARK, st=4, sl=10, light=wid, mat=2)

    # 6) WIDE BRUTALIST ENTRANCE STAIRCASE & CANTILEVERED CANOPY (South-East side facing plaza/Vardar)
    ent_ang = 0.72
    ecx = cx + math.cos(ent_ang) * 23.5
    ecz = cz + math.sin(ent_ang) * 23.5
    eyaw = ent_ang + math.pi * 0.5
    for st in range(6):
        mb.box(ecx + math.cos(ent_ang) * (st * 0.55), 1.8 - st * 0.32, ecz + math.sin(ent_ang) * (st * 0.55),
               11.0, 0.34, 0.62, CONC_LIGHT if st % 2 == 0 else CONC_RAW, yaw=eyaw)
    # Dramatic cantilevered concrete entrance canopy
    mb.box(ecx - math.cos(ent_ang) * 0.8, 5.4, ecz - math.sin(ent_ang) * 0.8, 12.5, 0.75, 5.2, CONC_LIGHT, yaw=eyaw)

    return write_ultra_asset(
        mb, stem, wcx, wcz, ring,
        address="Central Post Office (Janko Konstantinov)",
        status="batch 3 pass 02 — bespoke Janko Konstantinov concrete lotus Counter Hall",
        freestanding=False, night_attr="_WINDOW_ID", emission_linear=(1.0, 0.82, 0.52),
    )


# ═════════════════════════════════════════════════════════════════════════════
# 2. NATIONAL OPERA & BALLET (MOB) — Biro 71 Folded White Concrete Origami
# ═════════════════════════════════════════════════════════════════════════════
def build_national_opera(rings):
    stem = "osm_32854550_National_Opera"
    wcx, wcz, ring, pts = _site_ring(rings, 32854550)
    mb = MeshBuilder()
    next_win = WinSeq()

    mx, mz, yaw, L, W, poly = _mrr_frame(pts)
    # Principal axis vectors: u along length (NW-SE), v along width (SW plaza <-> NE back)
    ux, uz = math.cos(yaw), math.sin(yaw)
    vx, vz = -uz, ux
    # Ensure +v points toward the South-West plaza (-X, +Z) where the main entrance & steps are!
    if vx * (-0.7) + vz * (0.7) < 0:
        vx, vz = -vx, -vz
        ux, uz = -ux, -uz
        yaw += math.pi

    def P(u, y, v):
        return (mx + ux * u + vx * v, y, mz + uz * u + vz * v)

    # 1) Broad stepped white-grey marble amphitheater podium following exact OSM footprint
    mb.prism(pts, -2.5, 1.4, CONC_DARK)
    mb.prism(pts, 1.4, 2.2, MARBLE_STEP)

    # Cascading wide amphitheater plaza steps along the entire South-West front (projecting clearly out onto plaza!)
    v_front = W * 0.48
    for st in range(7):
        step_v = v_front + 5.5 + st * 1.15
        step_y = 2.2 - st * 0.30
        mb.box(*P(4.0, step_y, step_v), L * 0.62, 0.34, 1.25, MARBLE_STEP if st % 2 == 0 else CONC_LIGHT, yaw=yaw)

    # 2) Lower white precast concrete base walls following exact OSM footprint (y=2.2..9.4m)
    mb.prism(pts, 2.2, 9.2, OPERA_WHITE)
    mb.prism(pts, 9.2, 9.8, OPERA_RIB)

    # 3) ICONIC FRONT ENTRANCE MARQUEE ("НАЦИОНАЛНА ОПЕРА И БАЛЕТ") + DEEP RECESSED FOYER + CRIMSON CURTAINS
    # Placed clearly OUTSIDE the base prism on the SW plaza front so 100% visible & unoccluded!
    mb.box(*P(16.0, 6.8, v_front + 0.5), 52.0, 2.7, 11.0, OPERA_WHITE, yaw=yaw)
    mb.box(*P(16.0, 6.35, v_front + 0.5), 52.4, 0.45, 11.4, OPERA_SHAD, yaw=yaw)
    # 3 rows of crisp dark 3D lettering on the marquee face (Macedonian, Albanian, English — matching photo 058b97de!)
    nyaw_plaza = math.atan2(vz, vx)
    _add_3d_letter_bars(mb, *P(16.0, 8.55, v_front + 6.08), yaw, nyaw_plaza, 42.0, 0.64, 24, DARK_MULLION)
    _add_3d_letter_bars(mb, *P(16.0, 7.78, v_front + 6.08), yaw, nyaw_plaza, 39.0, 0.58, 23, DARK_MULLION)
    _add_3d_letter_bars(mb, *P(16.0, 7.08, v_front + 6.08), yaw, nyaw_plaza, 32.0, 0.46, 21, DARK_MULLION)

    # Deep recessed foyer glass wall & doors under the marquee (warm night glow!)
    for i in range(13):
        u = -6.0 + i * 3.6
        wid = next_win()
        mb.box(*P(u, 2.2, v_front - 2.6), 3.1, 4.3, 0.35, GLASS_DARK, yaw=yaw, light=wid, mat=2)
        mb.box(*P(u - 1.75, 2.2, v_front - 2.45), 0.24, 4.4, 0.55, DARK_MULLION, yaw=yaw)
    # Sloping white concrete side cheek walls & low sculptural entrance parapet wall (seen in 058b97de!)
    mb.box(*P(14.0, 2.2, v_front + 5.8), 22.0, 1.55, 0.70, CONC_RAW, yaw=yaw)
    mb.box(*P(43.2, 2.2, v_front + 0.5), 3.6, 7.2, 11.2, OPERA_WHITE, yaw=yaw)

    # Right-wing tall foyer windows with visible CRIMSON RED VELVET CURTAINS (signature detail in 058b97de!)
    for i in range(8):
        u = 48.0 + i * 3.4
        mb.box(*P(u, 2.3, v_front + 1.8), 2.9, 4.9, 0.35, VELVET_RED, yaw=yaw)
        wid = next_win()
        mb.box(*P(u, 2.3, v_front + 2.18), 3.0, 4.9, 0.14, GLASS_BLUE, yaw=yaw, light=wid, mat=2)
        mb.box(*P(u - 1.65, 2.2, v_front + 2.22), 0.24, 5.1, 0.45, OPERA_WHITE, yaw=yaw)
    mb.box(*P(60.0, 7.2, v_front + 1.6), 30.0, 2.0, 4.2, OPERA_WHITE, yaw=yaw)

    # Left-wing Ticket Office ("БИЛЕТАРНИЦА") glazed vestibule & sloping concrete ramp (seen in 6a38ca80!)
    mb.box(*P(-22.0, 2.2, v_front + 1.8), 18.0, 4.8, 5.5, OPERA_WHITE, yaw=yaw)
    for i in range(4):
        wid = next_win()
        mb.box(*P(-28.0 + i * 3.8, 2.3, v_front + 4.65), 3.2, 3.7, 0.25, GLASS_DARK, yaw=yaw, light=wid, mat=2)
    mb.box(*P(-22.0, 6.1, v_front + 4.8), 17.6, 0.90, 0.35, DARK_MULLION, yaw=yaw)

    # 4) DRAMATIC FOLDED-PLATE WHITE CONCRETE ORIGAMI ROOF SAILS (with PARALLEL precast panel seam ribs!)
    def add_origami_facet(a, b, c, d=None, col=OPERA_WHITE, n_ribs=10):
        """Add a thick sculpted triangular or quad origami concrete sail with parallel vertical seam ribs."""
        pts_top = [a, b, c] if d is None else [a, b, c, d]
        pts_bot = [(p[0], p[1] - 0.70, p[2]) for p in pts_top]
        if d is None:
            mb.tri(a, b, c, col)
            mb.tri(pts_bot[2], pts_bot[1], pts_bot[0], OPERA_SHAD)
        else:
            mb.quad(a, b, c, d, col)
            mb.quad(pts_bot[3], pts_bot[2], pts_bot[1], pts_bot[0], OPERA_SHAD)
        n = len(pts_top)
        for i in range(n):
            p0, p1 = pts_top[i], pts_top[(i + 1) % n]
            q0, q1 = pts_bot[i], pts_bot[(i + 1) % n]
            mb.quad(p0, p1, q1, q0, OPERA_RIB)
        # Parallel precast concrete panel seam ribs (NO converging spiderweb fan on triangles!)
        for r in range(1, n_ribs):
            t = r / n_ribs
            r0 = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t + 0.08, a[2] + (b[2] - a[2]) * t)
            if d is None:
                # Project parallel from edge (a->b) to either edge (a->c) or (b->c)
                if t <= 0.5:
                    s = t * 2.0
                    r1 = (a[0] + (c[0] - a[0]) * s, a[1] + (c[1] - a[1]) * s + 0.08, a[2] + (c[2] - a[2]) * s)
                else:
                    s = (1.0 - t) * 2.0
                    r1 = (b[0] + (c[0] - b[0]) * s, b[1] + (c[1] - b[1]) * s + 0.08, b[2] + (c[2] - b[2]) * s)
            else:
                r1 = (d[0] + (c[0] - d[0]) * t, d[1] + (c[1] - d[1]) * t + 0.08, d[2] + (c[2] - d[2]) * t)
            mb.tube(r0, r1, 0.09, 0.08, OPERA_RIB, n=4)

    # Key origami ridge & eave vertices in (u, y, v) coordinates matching photo 6a38ca80!
    peak_main = P(-26.0, 31.5, -6.0)      # Highest central-west stage flytower peak
    ridge_mid = P(18.0, 25.5, -14.0)      # Central spine ridge sloping east
    ridge_east = P(64.0, 19.2, -10.0)     # Eastern ridge shoulder
    prow_peak = P(18.0, 22.8, 16.0)       # Iconic dramatic triangular cantilevered prow over the plaza!
    prow_valley = P(-6.0, 14.5, 19.0)     # Deep fold valley between main slope and prow
    eave_w_front = P(-82.0, 9.6, 22.0)    # Far-west front eave
    eave_w_mid = P(-46.0, 9.8, 28.0)      # West-center front eave
    eave_c_front = P(4.0, 10.2, 31.0)     # Center front eave above marquee
    eave_e_front = P(56.0, 9.6, 29.0)     # East front eave
    eave_far_e = P(90.0, 9.5, 10.0)       # Far-east tip
    eave_w_back = P(-86.0, 10.5, -24.0)   # West back eave
    eave_c_back = P(-12.0, 12.0, -40.0)   # Center back eave
    eave_e_back = P(68.0, 11.2, -36.0)    # East back eave

    # Front dramatic origami sails facing the plaza
    add_origami_facet(eave_w_front, eave_w_mid, peak_main, col=OPERA_WHITE, n_ribs=12)
    add_origami_facet(eave_w_mid, prow_valley, peak_main, col=(216, 218, 222), n_ribs=10)
    add_origami_facet(prow_valley, prow_peak, ridge_mid, peak_main, col=OPERA_WHITE, n_ribs=14)
    add_origami_facet(eave_c_front, eave_e_front, prow_peak, col=(230, 232, 234), n_ribs=12)
    add_origami_facet(prow_valley, eave_c_front, prow_peak, col=OPERA_SHAD, n_ribs=8)
    add_origami_facet(eave_e_front, eave_far_e, ridge_east, prow_peak, col=OPERA_WHITE, n_ribs=12)
    add_origami_facet(prow_peak, ridge_east, ridge_mid, col=(218, 220, 224), n_ribs=10)

    # Rear & side origami sails (closing the entire volume cleanly with zero gaps!)
    add_origami_facet(eave_w_back, eave_w_front, peak_main, col=OPERA_RIB, n_ribs=10)
    add_origami_facet(eave_c_back, eave_w_back, peak_main, col=OPERA_WHITE, n_ribs=12)
    add_origami_facet(eave_e_back, eave_c_back, peak_main, ridge_mid, col=(214, 218, 222), n_ribs=14)
    add_origami_facet(eave_far_e, eave_e_back, ridge_east, col=OPERA_RIB, n_ribs=10)
    add_origami_facet(eave_e_back, ridge_mid, ridge_east, col=OPERA_WHITE, n_ribs=10)

    # Solid core drum under the origami folds so no gaps ever peek through from any low angle
    mb.box(*P(-6.0, 9.2, -6.0), 118.0, 10.5, 42.0, OPERA_SHAD, yaw=yaw)
    # Glazed backstage / rehearsal room ribbon windows along the rear & side elevations
    for side_v in (-35.0, 28.0):
        for i in range(10):
            u = -55.0 + i * 11.5
            wid = next_win()
            mb.box(*P(u, 4.2, side_v), 8.2, 3.2, 0.35, GLASS_DARK, yaw=yaw, light=wid, mat=2)

    return write_ultra_asset(
        mb, stem, wcx, wcz, ring,
        address="National Opera and Ballet (MOB)",
        status="batch 3 pass 02 — bespoke Biro 71 white folded-concrete origami Opera & Ballet",
        freestanding=False, night_attr="_WINDOW_ID", emission_linear=(1.0, 0.88, 0.68),
    )


# ═════════════════════════════════════════════════════════════════════════════
# 3. MACEDONIAN PHILHARMONIC — Dark Gunmetal Ribbed Multi-Arch Acoustic Shell
# ═════════════════════════════════════════════════════════════════════════════
def build_philharmonic(rings):
    stem = "osm_230982226_Philharmonic"
    wcx, wcz, ring, pts = _site_ring(rings, 230982226)
    mb = MeshBuilder()
    next_win = WinSeq()

    mx, mz, yaw, L, W, poly = _mrr_frame(pts)
    # u = longitudinal axis (approx N-S along the shell length ~66m)
    # v = transverse arch span (~54m)
    ux, uz = math.cos(yaw), math.sin(yaw)
    vx, vz = -uz, ux
    # Ensure +u points South-Southwest toward the main plaza staircase
    if ux * (-0.2) + uz * (0.98) < 0:
        ux, uz = -ux, -uz
        vx, vz = -vx, -vz
        yaw += math.pi

    def P(u, y, v):
        return (mx + ux * u + vx * v, y, mz + uz * u + vz * v)

    # 1) Raised pale limestone/concrete plinth following exact 7-point OSM footprint
    mb.prism(pts, -2.5, 2.4, PHIL_PLINTH)
    mb.prism(pts, 2.4, 2.8, CONC_DARK)

    # 2) Monumental wide stone entrance staircase on the +u plaza front (seen in 97221adb!)
    for st in range(9):
        su = L * 0.42 + st * 0.72
        sy = 2.6 - st * 0.30
        mb.box(*P(su, sy, -5.0), 0.78, 0.34, 22.0, MARBLE_STEP if st % 2 == 0 else PHIL_PLINTH, yaw=yaw)
    # Dark-grey angled cheek walls flanking the monumental stairs
    for sv in (-16.4, 6.4):
        mb.box(*P(L * 0.45, 0.2, sv), 7.2, 2.5, 0.85, CONC_DARK, yaw=yaw)

    # 3) Parametric Dark Gunmetal-Grey Ribbed Curved Metal Shell
    # Profile matches BOTH 6b97b626 (single grand parabolic arch across front) AND 97221adb (twin-arch W-curve along side!)
    hl = L * 0.46   # half-length (~32.5m)
    hw = W * 0.45   # half-width (~28.0m)

    def side_arch_height(u_norm):
        """Twin W-curve side arch profile (matches 97221adb!): roof edge itself arches up over the 2 side glass bays!"""
        # Rear arch centered at u=-0.46 (span 0.46, height 10.5m); front arch centered at u=+0.34 (span 0.58, height 12.8m)
        h1 = 10.5 * max(0.0, 1.0 - ((u_norm + 0.46) / 0.46) ** 2)
        h2 = 12.8 * max(0.0, 1.0 - ((u_norm - 0.34) / 0.58) ** 2)
        return 3.0 + max(h1, h2)

    def shell_height(u_norm, v_norm):
        """u_norm in [-1, 1] (back..front), v_norm in [-1, 1] (left..right)."""
        # Smooth blend from the tall central grand dome crown (v=0) down to the twin W-curve side arches (|v|=1)!
        arch_v = max(0.0, 1.0 - v_norm * v_norm)
        lobe1 = math.exp(-((u_norm - 0.18) / 0.72) ** 2) * 1.00
        lobe2 = math.exp(-((u_norm + 0.62) / 0.42) ** 2) * 0.78
        env_u = max(0.58, min(1.06, lobe1 + 0.42 * lobe2))
        end_dip = 1.0 - 0.20 * (u_norm ** 4)
        h_crown = 3.0 + 20.2 * env_u * end_dip
        h_edge = side_arch_height(u_norm)
        return h_edge + (h_crown - h_edge) * (arch_v ** 0.75)

    nu, nv = 26, 28
    thick = 1.15
    # Outer & inner shell mesh
    for iu in range(nu):
        u0 = -1.0 + 2.0 * (iu / nu)
        u1 = -1.0 + 2.0 * ((iu + 1) / nu)
        # Alternate slightly darker/lighter transverse bands for the corrugated metal rib texture!
        col_band = PHIL_METAL if (iu % 2 == 0) else (72, 78, 86)
        for iv in range(nv):
            v0 = -1.0 + 2.0 * (iv / nv)
            v1 = -1.0 + 2.0 * ((iv + 1) / nv)
            h00 = shell_height(u0, v0)
            h10 = shell_height(u1, v0)
            h11 = shell_height(u1, v1)
            h01 = shell_height(u0, v1)
            p00 = P(u0 * hl, h00, v0 * hw)
            p10 = P(u1 * hl, h10, v0 * hw)
            p11 = P(u1 * hl, h11, v1 * hw)
            p01 = P(u0 * hl, h01, v1 * hw)
            q00 = P(u0 * hl, h00 - thick, v0 * hw)
            q10 = P(u1 * hl, h10 - thick, v0 * hw)
            q11 = P(u1 * hl, h11 - thick, v1 * hw)
            q01 = P(u0 * hl, h01 - thick, v1 * hw)
            mb.quad(p00, p10, p11, p01, col_band)
            mb.quad(q10, q00, q01, q11, PHIL_RIB)

        # Raised transverse corrugated metal rib every 2nd slice!
        if iu % 2 == 0:
            um = 0.5 * (u0 + u1)
            for iv in range(0, nv, 2):
                v0 = -1.0 + 2.0 * (iv / nv)
                v1 = -1.0 + 2.0 * ((iv + 2) / nv)
                r0 = P(um * hl, shell_height(um, v0) + 0.16, v0 * hw)
                r1 = P(um * hl, shell_height(um, v1) + 0.16, v1 * hw)
                mb.tube(r0, r1, 0.16, 0.16, PHIL_RIB, n=4)

    # 4) BOLD SMOOTH PEWTER-GREY CURVED FASCIA ARCH BANDS AT FRONT (+u) AND BACK (-u) OPENINGS
    for u_end in (-1.0, 1.0):
        du = 1.65 * (1.0 if u_end > 0 else -1.0)
        for iv in range(nv):
            v0 = -1.0 + 2.0 * (iv / nv)
            v1 = -1.0 + 2.0 * ((iv + 1) / nv)
            h0 = shell_height(u_end, v0)
            h1 = shell_height(u_end, v1)
            # Thick smooth pewter fascia lip projecting slightly beyond the dark ribbed shell
            p0 = P(u_end * hl + du, h0 + 0.25, v0 * hw)
            p1 = P(u_end * hl + du, h1 + 0.25, v1 * hw)
            b0 = P(u_end * hl + du, h0 - 1.45, v0 * hw)
            b1 = P(u_end * hl + du, h1 - 1.45, v1 * hw)
            i0 = P(u_end * hl, h0 + 0.25, v0 * hw)
            i1 = P(u_end * hl, h1 + 0.25, v1 * hw)
            mb.quad(p0, p1, b1, b0, PHIL_FASCIA)
            mb.quad(i0, i1, p1, p0, PHIL_FASCIA)

    # Side W-curve pewter arch fascia trims FLUSH with the actual curved roof shell edge!
    for side_v in (-1.0, 1.0):
        n_arc = 28
        for k in range(n_arc):
            u0 = -1.0 + 2.0 * (k / n_arc)
            u1 = -1.0 + 2.0 * ((k + 1) / n_arc)
            ya0 = side_arch_height(u0)
            ya1 = side_arch_height(u1)
            vv = side_v * (hw + 0.15)
            mb.tube(P(u0 * hl, ya0, vv), P(u1 * hl, ya1, vv), 0.78, 0.78, PHIL_FASCIA, n=8)

    # 5) FULL-HEIGHT BLUE-TINTED REFLECTIVE CURTAIN-WALL GLASS FACADES (front, back, and FULL-HEIGHT side W-arches!)
    for u_face, inset in [(1.0, -2.2), (-1.0, 1.2)]:
        u_pos = u_face * hl + inset
        n_cols = 14
        for ic in range(n_cols):
            v0 = -0.90 + 1.80 * (ic / n_cols)
            v1 = -0.90 + 1.80 * ((ic + 1) / n_cols)
            vm = 0.5 * (v0 + v1)
            h_max = shell_height(u_face * 0.92, vm) - 0.8
            bw = (v1 - v0) * hw
            y_cur = 2.8
            while y_cur < h_max - 1.0:
                yh = min(3.8, h_max - y_cur)
                wid = next_win()
                col_g = PHIL_GLASS if (ic % 3 != 0) else PHIL_GLASS_D
                mb.box(*P(u_pos, y_cur, vm * hw), 0.28, yh - 0.16, bw - 0.16, col_g, yaw=yaw, light=wid, mat=2)
                y_cur += 3.8
            mb.box(*P(u_pos + (0.12 if u_face > 0 else -0.12), 2.8, v0 * hw),
                   0.36, max(1.0, h_max - 2.8), 0.22, DARK_MULLION, yaw=yaw)

    # Side curtain-wall glass bays rising smoothly ALL THE WAY UP to the W-arch fascia underside!
    for side_v in (-1.0, 1.0):
        n_sb = 20
        for iu in range(n_sb):
            u_norm = -0.92 + 1.84 * ((iu + 0.5) / n_sb)
            h_side = side_arch_height(u_norm) - 0.65
            if h_side > 3.6:
                bw_u = (1.84 * hl / n_sb) * 0.90
                y_cur = 2.8
                while y_cur < h_side - 0.8:
                    yh = min(3.6, h_side - y_cur)
                    wid = next_win()
                    mb.box(*P(u_norm * hl, y_cur, side_v * (hw - 1.1)),
                           bw_u, yh - 0.14, 0.28, PHIL_GLASS, yaw=yaw, light=wid, mat=2)
                    y_cur += 3.6
                mb.box(*P((u_norm - 0.92 / n_sb) * hl, 2.8, side_v * (hw - 0.95)),
                       0.22, h_side - 2.8, 0.34, DARK_MULLION, yaw=yaw)

    # 6) Thick dark-grey cylindrical entrance columns under the front arch + rooftop lightning spire
    for sv in (-22.0, -14.0, 14.0, 22.0):
        h_col = shell_height(0.95, sv / hw) - 1.0
        if h_col > 4.0:
            mb.tube(P(hl - 0.4, 2.6, sv), P(hl - 0.4, h_col, sv), 0.82, 0.78, PHIL_RIB, n=12)
    # Rooftop lightning mast spire (visible in 6b97b626!)
    mb.tube(P(4.0, shell_height(0.12, 0.0), 0.0), P(4.0, shell_height(0.12, 0.0) + 5.5, 0.0), 0.08, 0.03, DARK_MULLION, n=6)

    return write_ultra_asset(
        mb, stem, wcx, wcz, ring,
        address="Macedonian Philharmonic",
        status="batch 3 pass 02 — bespoke gunmetal ribbed multi-arch Macedonian Philharmonic",
        freestanding=False, night_attr="_WINDOW_ID", emission_linear=(0.95, 0.86, 0.68),
    )


# ═════════════════════════════════════════════════════════════════════════════
# 4. GRADSKI TRGOVSKI CENTAR (GTC) & GREEN ROOF — Živko Popovski Brutalist Mall
# ═════════════════════════════════════════════════════════════════════════════
def build_gtc(rings):
    stem = "osm_28212881_GTC"
    wcx, wcz, ring, pts = _site_ring(rings, 28212881)
    mb = MeshBuilder()
    next_win = WinSeq()

    mx, mz, yaw, L, W, poly = _mrr_frame(pts)
    ux, uz = math.cos(yaw), math.sin(yaw)
    vx, vz = -uz, ux

    # Compute inset polygons for the recessed ground & 1st-floor open-air shopping arcades!
    poly_gnd = poly.buffer(-3.8, join_style=2)
    poly_lvl1 = poly.buffer(-2.4, join_style=2)
    poly_roof_in = poly.buffer(-3.0, join_style=2)

    def _ring_of(g):
        if g.is_empty:
            return pts
        if g.geom_type == "MultiPolygon":
            g = max(g.geoms, key=lambda p: p.area)
        return list(g.exterior.coords)[:-1]

    pts_gnd = _ring_of(poly_gnd)
    pts_lvl1 = _ring_of(poly_lvl1)
    pts_roof_in = _ring_of(poly_roof_in)

    # 1) Ground slab + recessed open-air Ground & Level-1 shopping gallery cores
    mb.prism(pts, -2.5, 0.35, CONC_DARK)
    mb.prism(pts_gnd, 0.35, 4.6, CONC_RAW)         # Recessed ground arcade shop core
    mb.prism(pts, 4.55, 5.15, CONC_LIGHT)          # Projecting Level-1 open-air gallery floor slab
    mb.prism(pts_lvl1, 5.15, 9.2, CONC_RAW)        # Recessed Level-1 gallery shop core

    # 2) SIGNATURE TALL OFF-WHITE/CREAM RIBBED CONCRETE UPPER PARAPET FASCIA (y = 9.1..14.1m)
    mb.prism(pts, 9.1, 14.05, GTC_FASCIA)
    # OPEN-TOP Green Roof stone plaza deck (NO black cap burying the park!)
    mb.prism(pts_roof_in, 14.02, 14.22, MARBLE_STEP)

    # 3) WALK EVERY PERIMETER EDGE OF GTC TO ADD:
    #    - Open-air Brutalist ground columns & Level-1 balcony parapet + cascading green planters
    #    - Colorful shopfront awnings (navy blue, cream, charcoal, terracotta) + glowing shop windows
    #    - Vertical concrete panel grooves + ICONIC BRIGHT-YELLOW VERTICAL STEEL BRACKETS every ~12m!
    #    - Prominent 3D blue-grey Cyrillic "ГТЦ" + grid-logo signage on the 3 main long facades!
    awn_colors = [GTC_AWN_BLUE, GTC_AWN_CREAM, GTC_AWN_DARK, GTC_AWN_CREAM, GTC_AWN_TERRA]
    signed_edges = 0
    n_pts = len(pts)
    for i in range(n_pts):
        x0, z0 = pts[i]
        x1, z1 = pts[(i + 1) % n_pts]
        dx, dz = x1 - x0, z1 - z0
        elen = math.hypot(dx, dz)
        if elen < 3.5:
            continue
        eyaw = math.atan2(dz, dx)
        tx, tz = dx / elen, dz / elen
        # Outward normal (test midpoint + eps against polygon)
        nx, nz = tz, -tx
        midx, midz = 0.5 * (x0 + x1), 0.5 * (z0 + z1)
        if poly.contains(Point(midx + nx * 0.8, midz + nz * 0.8)):
            nx, nz = -nx, -nz
        nyaw = math.atan2(nz, nx)

        # Level-1 continuous open-air balcony parapet (y=5.15..6.35m) + cascading green planter boxes!
        mb.box(midx + nx * 0.05, 5.15, midz + nz * 0.05, elen, 1.18, 0.36, CONC_LIGHT, yaw=eyaw)
        # Lush cascading planter greenery along the balcony top
        n_planters = max(1, int(elen / 6.5))
        for p_idx in range(n_planters):
            frac = (p_idx + 0.5) / n_planters
            px, pz = x0 + dx * frac + nx * 0.16, z0 + dz * frac + nz * 0.16
            mb.box(px, 6.28, pz, min(4.8, (elen / n_planters) * 0.78), 0.42, 0.55, GRASS_D, yaw=eyaw)

        # Ground & Level-1 structural arcade columns + recessed glowing storefronts + colorful awnings!
        n_bays = max(1, int(round(elen / 6.0)))
        bay_w = elen / n_bays
        for b in range(n_bays):
            bx = x0 + dx * ((b + 0.5) / n_bays)
            bz = z0 + dz * ((b + 0.5) / n_bays)
            # Ground-floor structural Brutalist concrete pier
            px0 = x0 + dx * (b / n_bays) - nx * 0.4
            pz0 = z0 + dz * (b / n_bays) - nz * 0.4
            mb.box(px0, 0.35, pz0, 0.65, 4.25, 0.65, CONC_LIGHT, yaw=eyaw)
            # Ground-floor glowing storefront window (recessed 3.5m inside arcade)
            wid_g = next_win()
            mb.box(bx - nx * 3.55, 0.55, bz - nz * 3.55, bay_w * 0.82, 3.4, 0.22, GLASS_WARM, yaw=eyaw, light=wid_g, mat=2)
            # Level-1 glowing storefront window (recessed 2.2m inside open-air gallery)
            wid_1 = next_win()
            mb.box(bx - nx * 2.15, 5.35, bz - nz * 2.15, bay_w * 0.82, 3.2, 0.22, GLASS_WARM, yaw=eyaw, light=wid_1, mat=2)
            # Colorful sloped shopfront awning projecting over the Level-1 gallery (seen in 8800c472!)
            awn_col = awn_colors[(i + b) % len(awn_colors)]
            mb.box(bx - nx * 0.55, 8.35, bz - nz * 0.55, bay_w * 0.90, 0.26, 2.3, awn_col, yaw=eyaw)

        # Upper cream ribbed concrete parapet articulation: vertical panel joints every 3m
        n_grooves = max(1, int(elen / 3.2))
        for g in range(1, n_grooves):
            gx = x0 + dx * (g / n_grooves) + nx * 0.08
            gz = z0 + dz * (g / n_grooves) + nz * 0.08
            mb.box(gx, 9.2, gz, 0.12, 5.05, 0.14, GTC_GROOVE, yaw=eyaw)

        # ICONIC BRIGHT-YELLOW VERTICAL STEEL STRUCTURAL BRACKETS every ~12m (exact detail from 8800c472!)
        n_yel = max(1, int(round(elen / 12.0)))
        for yk in range(n_yel + 1):
            frac = yk / max(1, n_yel)
            if elen < 10.0 and yk > 0:
                continue
            yx = x0 + dx * frac + nx * 0.24
            yz = z0 + dz * frac + nz * 0.24
            # Tall yellow vertical steel I-beam bracket + top & bottom gusset tabs
            mb.box(yx, 8.75, yz, 0.42, 5.55, 0.48, GTC_YELLOW, yaw=eyaw)
            mb.box(yx + nx * 0.16, 13.6, yz + nz * 0.16, 0.58, 0.65, 0.32, GTC_YELLOW, yaw=eyaw)
            mb.box(yx + nx * 0.16, 9.0, yz + nz * 0.16, 0.58, 0.55, 0.32, GTC_YELLOW, yaw=eyaw)

        # Perimeter dark roof parapet coping rim (leaves Green Roof interior 100% open & visible!)
        mb.box(midx - nx * 0.35, 14.05, midz - nz * 0.35, elen, 0.65, 0.75, DARK_MULLION, yaw=eyaw)

        # Classic 3D Blue-Grey "[grid] ГТЦ" Signage oriented LEFT-TO-RIGHT when viewed from outside!
        if elen > 35.0 and signed_edges < 4:
            signed_edges += 1
            # Right-hand vector when facing the facade from outside: rx = nz, rz = -nx
            rx, rz = nz, -nx
            # Grid emblem (left of ГТЦ, matching 8800c472!)
            lx = midx - rx * 5.2 + nx * 0.28
            lz = midz - rz * 5.2 + nz * 0.28
            mb.box(lx, 10.6, lz, 4.4, 2.5, 0.24, GTC_LOGO_BLUE, yaw=eyaw)
            for gx_off in (-1.2, 0.0, 1.2):
                mb.box(lx + rx * gx_off + nx * 0.08, 10.8, lz + rz * gx_off + nz * 0.08,
                       0.82, 2.05, 0.20, GTC_FASCIA, yaw=eyaw)
            mb.box(lx + nx * 0.12, 11.75, lz + nz * 0.12, 4.2, 0.22, 0.20, GTC_LOGO_BLUE, yaw=eyaw)
            # Cyrillic "ГТЦ" bold 3D letters reading cleanly left-to-right!
            # Г
            px_g = midx + rx * 0.2 + nx * 0.30
            pz_g = midz + rz * 0.2 + nz * 0.30
            mb.box(px_g - rx * 0.7, 10.5, pz_g - rz * 0.7, 0.55, 2.7, 0.34, GTC_LOGO_BLUE, yaw=eyaw)
            mb.box(px_g + rx * 0.15, 12.7, pz_g + rz * 0.15, 2.2, 0.52, 0.34, GTC_LOGO_BLUE, yaw=eyaw)
            # Т
            px_t = midx + rx * 3.1 + nx * 0.30
            pz_t = midz + rz * 3.1 + nz * 0.30
            mb.box(px_t, 10.5, pz_t, 0.55, 2.7, 0.34, GTC_LOGO_BLUE, yaw=eyaw)
            mb.box(px_t, 12.7, pz_t, 2.5, 0.52, 0.34, GTC_LOGO_BLUE, yaw=eyaw)
            # Ц
            px_c = midx + rx * 6.2 + nx * 0.30
            pz_c = midz + rz * 6.2 + nz * 0.30
            mb.box(px_c - rx * 0.9, 10.5, pz_c - rz * 0.9, 0.52, 2.7, 0.34, GTC_LOGO_BLUE, yaw=eyaw)
            mb.box(px_c + rx * 0.9, 10.5, pz_c + rz * 0.9, 0.52, 2.7, 0.34, GTC_LOGO_BLUE, yaw=eyaw)
            mb.box(px_c, 10.5, pz_c, 2.4, 0.52, 0.34, GTC_LOGO_BLUE, yaw=eyaw)
            mb.box(px_c + rx * 1.15, 10.05, pz_c + rz * 1.15, 0.48, 0.65, 0.34, GTC_LOGO_BLUE, yaw=eyaw)

            # Sculptural cantilevered white concrete exterior staircase projecting out from the main facades!
            sx = midx + rx * 15.0 + nx * 3.8
            sz = midz + rz * 15.0 + nz * 3.8
            for st in range(10):
                mb.box(sx + rx * (st * 0.72), 0.35 + st * 0.48, sz + rz * (st * 0.72),
                       0.85, 0.52, 3.2, CONC_LIGHT, yaw=eyaw)
            mb.box(sx + rx * 3.4 + nx * 1.55, 2.2, sz + rz * 3.4 + nz * 1.55, 8.2, 2.6, 0.42, OPERA_WHITE, yaw=eyaw)

    # 4) FAMOUS LANDSCAPED GREEN ROOF (y = 14.1m across interior of OSM polygon!)
    # Sculpted lawn islands, raised timber planters, shade pergolas, glass-and-timber rooftop cafe pavilions, and trees!
    minx, minz, maxx, maxz = poly_roof_in.bounds
    seed_i = 100
    # Grid of landscaped lawn beds, walkways, pergolas, and trees clipped strictly inside poly_roof_in!
    for gx in np.arange(minx + 8.0, maxx - 8.0, 18.0):
        for gz in np.arange(minz + 8.0, maxz - 8.0, 18.0):
            pt = Point(float(gx), float(gz))
            if not poly_roof_in.contains(pt):
                continue
            seed_i += 1
            # Raised lawn bed with timber border
            mb.box(float(gx), 14.1, float(gz), 11.5, 0.35, 9.5, TIMBER, yaw=yaw)
            mb.box(float(gx), 14.42, float(gz), 10.8, 0.14, 8.8, GRASS_L if seed_i % 2 == 0 else GRASS_D, yaw=yaw)
            # Ornamental trees on alternating beds
            if seed_i % 2 == 0:
                _add_tree(mb, float(gx) - 2.5, 14.5, float(gz) - 1.5, h=4.8, r=1.8, seed=seed_i)
                _add_tree(mb, float(gx) + 2.8, 14.5, float(gz) + 1.8, h=4.2, r=1.5, seed=seed_i + 77)
            # Wooden shade pergolas on every 4th bed
            if seed_i % 4 == 1:
                for px_o in (-3.2, 3.2):
                    for pz_o in (-2.4, 2.4):
                        mb.box(float(gx) + ux * px_o + vx * pz_o, 14.4, float(gz) + uz * px_o + vz * pz_o,
                               0.22, 3.0, 0.22, TIMBER, yaw=yaw)
                for sl in range(7):
                    off = -2.6 + sl * 0.86
                    mb.box(float(gx) + vx * off, 17.3, float(gz) + vz * off, 7.2, 0.16, 0.18, TIMBER, yaw=yaw)

    # Two sleek glass-and-timber rooftop cafe pavilions on the Green Roof
    for u_off in (-42.0, 38.0):
        px = mx + ux * u_off
        pz = mz + uz * u_off
        if poly_roof_in.contains(Point(px, pz)):
            mb.box(px, 14.1, pz, 16.0, 0.35, 10.0, TIMBER, yaw=yaw)
            wid_p = next_win()
            mb.box(px, 14.45, pz, 14.5, 3.6, 8.5, GLASS_WARM, yaw=yaw, light=wid_p, mat=2)
            mb.box(px, 18.05, pz, 17.6, 0.55, 11.4, DARK_MULLION, yaw=yaw)

    return write_ultra_asset(
        mb, stem, wcx, wcz, ring,
        address="Gradski Trgovski Centar (GTC) & Green Roof",
        status="batch 3 pass 02 — bespoke Zivko Popovski Brutalist GTC with yellow brackets, GTC signage & Green Roof",
        freestanding=False, night_attr="_WINDOW_ID", emission_linear=(1.0, 0.86, 0.58),
    )


def main():
    print("Building Batch 3 Pass 02 (Brutalist & Modernist Icons)...")
    rings = load_osm_rings()
    build_central_post_office(rings)
    build_national_opera(rings)
    build_philharmonic(rings)
    build_gtc(rings)
    print("Batch 3 Pass 02 complete.")


if __name__ == "__main__":
    main()
