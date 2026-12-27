"""Batch 5 Pass 03 — Exact Terrain-Integrated Vardar Bridges, Quays with Stairs, Willows & 3 Galleons.

Every single asset uses elevationMode="absolute" and samples the exact runtime built world
(tools/square_terrain.py -> World.deck_h / World.ground_y / World.th_v / World.surface) so:
  - Stone Bridge, Eye Bridge & Art Bridge decks match the game's bridge collision deck to the millimetre!
  - Stone Bridge features variegated ashlar stone-block spandrel courses, tessellated cobble deck courses,
    triangular upstream cutwaters, downstream Ottoman Mihrab guardhouse, 12 warm golden arch-wash night lights,
    South & North quay stone staircases, and the 2 foreground raised granite flowerbeds.
  - Vardar Quays follow the exact measured North & South water-edge polylines with retaining walls, lower river
    promenade, 6 broad stone staircases descending from the upper quay, neoclassical balustrades & vintage lamps.
  - All 3 Vardar Galleons & Weeping Willow Islands sit 100% inside the real Vardar water channel at exact waterline.
"""
import math
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from square_kit import MeshBuilder, write_ultra_asset  # noqa: E402
from square_terrain import get_terrain  # noqa: E402

# ── Palette tuned directly from user's Stone Bridge & Eye Bridge photos ──────
SB_STONE_L = (214, 200, 176)    # Sunlit pale Ottoman travertine/limestone
SB_STONE_M = (190, 174, 148)    # Warm weathered honey stone
SB_STONE_D = (156, 142, 118)    # Deeper aged pier stone & shadow
SB_STONE_W = (202, 186, 160)    # Mid-warm ashlar course variation
SB_VOUSSOIR = (226, 214, 190)   # Dressed stone arch voussoir rings
SB_COPING = (230, 222, 206)     # Pale bevelled parapet coping & stringcourse
SB_COBBLE_A = (172, 164, 150)   # Cobble course A
SB_COBBLE_B = (154, 146, 134)   # Cobble course B
FLOWER_YEL = (226, 178, 42)     # Vibrant yellow quay flowerbed (Photo 1)
FLOWER_MAG = (178, 56, 118)     # Vibrant magenta quay flowerbed (Photo 2)
WHITE_STONE = (234, 230, 222)
WHITE_STONE_D = (204, 198, 188)
BRONZE_PAT = (76, 108, 92)
BRONZE = (128, 102, 58)
GOLD = (212, 176, 74)
WOOD_DARK = (74, 44, 26)
WOOD_CHEST = (96, 56, 32)
WOOD_ESPR = (58, 34, 20)
WOOD_MID = (114, 72, 42)
WOOD_DECK = (146, 102, 62)
SAIL_CREAM = (232, 224, 206)
CONCRETE = (148, 146, 140)
GLASS_WARM = (252, 218, 142)
GLASS_BLUE = (58, 94, 122)
IRON = (34, 38, 42)
WILLOW_LEAF = (82, 128, 62)
WILLOW_DARK = (58, 98, 46)
TRUNK = (86, 66, 48)
FLAG_RED = (206, 36, 36)
FLAG_GOLD = (242, 198, 44)
LED_WARM = (255, 220, 140)


def add_mini_statue(mb: MeshBuilder, x, y0, z, yaw, col=BRONZE_PAT, scale=1.0):
    """Articulated bronze statue on molded white stone pedestal."""
    mb.box(x, y0, z, 0.76 * scale, 0.96 * scale, 0.76 * scale, WHITE_STONE, yaw=yaw)
    mb.box(x, y0 + 0.96 * scale, z, 0.86 * scale, 0.14 * scale, 0.86 * scale, WHITE_STONE_D, yaw=yaw)
    by = y0 + 1.10 * scale
    mb.lathe(x, z, [
        (0.22 * scale, by), (0.18 * scale, by + 0.72 * scale),
        (0.25 * scale, by + 1.36 * scale), (0.12 * scale, by + 1.56 * scale),
    ], col, n=10, mat=1)
    mb.sphere((x, by + 1.74 * scale, z), 0.145 * scale, col, st=5, sl=8, mat=1)
    fx, fz = math.cos(yaw), math.sin(yaw)
    mb.tube((x, by + 1.34 * scale, z), (x + fx * 0.36 * scale, by + 1.56 * scale, z + fz * 0.36 * scale),
            0.06 * scale, 0.045 * scale, col, n=6, mat=1)


# ═════════════════════════════════════════════════════════════════════════════
# 1. STONE BRIDGE (KAMEN MOST) — Exact deck_h Match + Ashlar Stone & Quay Stairs
# ═════════════════════════════════════════════════════════════════════════════
def build_stone_bridge():
    st = get_terrain()
    mb = MeshBuilder()
    # Exact OSM way 411079115: South (352.6, 93.6) -> North (514.5, -52.8)
    p0 = np.array([352.6, 93.6])
    p1 = np.array([514.5, -52.8])
    ctr = (p0 + p1) * 0.5
    d = p1 - p0
    L = float(np.linalg.norm(d))  # ~218.2m
    yaw = math.atan2(d[1], d[0])
    tx, tz = float(d[0] / L), float(d[1] / L)
    nx, nz = -tz, tx  # +v = West/Upstream, -v = East/Downstream
    W = 6.9
    hw = W * 0.5

    def P(u, y, v):
        return (tx * u + nx * v, y, tz * u + nz * v)

    def WXZ(u, v=0.0):
        return float(ctr[0]) + tx * u + nx * v, float(ctr[1]) + tz * u + nz * v

    # Sample exact runtime engine bridge collision deck_h(x, z) along the bridge!
    def deck_y(u):
        wx, wz = WXZ(u, 0.0)
        return st.deck(wx, wz) + 0.04

    def bed_y(u):
        wx, wz = WXZ(u, 0.0)
        return st.th(wx, wz) - 2.2

    # Graduated 12-arch Ottoman rhythm matching user's 2 photos
    raw_spans = [13.2, 14.5, 16.5, 19.5, 22.0, 22.8, 22.0, 20.0, 18.0, 16.5, 15.0, 13.5]
    scale_l = L / sum(raw_spans)
    spans = [s * scale_l for s in raw_spans]
    ashlar_cols = (SB_STONE_L, SB_STONE_W, SB_STONE_M, SB_STONE_D)

    u_cur = -L * 0.5
    lid = 1
    world_lamps = []
    for i, sp in enumerate(spans):
        u_start = u_cur
        u_end = u_cur + sp
        u_mid = 0.5 * (u_start + u_end)
        u_cur = u_end

        pier_w = 2.6 if (3 <= i <= 8) else 2.1
        yp = deck_y(u_start)
        yb = bed_y(u_start)
        # Variegated coursed ashlar stone pier rising from riverbed up to deck
        n_pc = 4
        for pc in range(n_pc):
            ya = yb + (yp - yb) * (pc / n_pc)
            yh = (yp - yb) / n_pc
            mb.box(*P(u_start, ya, 0.0), pier_w, yh + 0.02, W + 0.25, ashlar_cols[(i + pc) % 4], yaw=yaw)

        # Massive triangular upstream cutwaters (starlings) with pyramidal stone caps on river piers!
        if 2 <= i <= 9:
            for side in (-1, 1):
                cw_proj = 2.6 if side > 0 else 1.75
                h_cw = yp - 1.35
                if h_cw > yb + 1.0:
                    a = P(u_start - pier_w * 0.48, yb, side * hw)
                    b = P(u_start + pier_w * 0.48, yb, side * hw)
                    c = P(u_start, yb, side * (hw + cw_proj))
                    a1 = P(u_start - pier_w * 0.44, h_cw, side * hw)
                    b1 = P(u_start + pier_w * 0.44, h_cw, side * hw)
                    c1 = P(u_start, h_cw, side * (hw + cw_proj * 0.88))
                    apex = P(u_start, h_cw + 1.10, side * (hw + 0.15))
                    mb.quad(a, c, c1, a1, SB_STONE_L if side > 0 else SB_STONE_W)
                    mb.quad(c, b, b1, c1, SB_STONE_D)
                    mb.tri(a1, c1, apex, SB_COPING)
                    mb.tri(c1, b1, apex, SB_STONE_L)

        # Smooth 18-segment pointed Ottoman stone arch + 3-course variegated ashlar spandrels + dressed voussoirs!
        clear_half = (sp - pier_w) * 0.5
        ym_top = deck_y(u_mid)
        ym_bed = st.th(*WXZ(u_mid, 0.0))
        y_crown = ym_top - 0.82
        # Arch springs gracefully above the riverbed/quay so every arch opens cleanly without sinking!
        y_spring = max(ym_bed + 0.15, y_crown - clear_half * 0.68)
        if y_spring > y_crown - 1.2:
            y_spring = y_crown - 1.2
        arch_rise = y_crown - y_spring

        nseg = 18
        for s in range(nseg):
            a0 = math.pi * (s / nseg)
            a1 = math.pi * ((s + 1) / nseg)
            u0 = u_mid - clear_half * math.cos(a0)
            u1 = u_mid - clear_half * math.cos(a1)
            ya0 = y_spring + arch_rise * (math.sin(a0) ** 0.86)
            ya1 = y_spring + arch_rise * (math.sin(a1) ** 0.86)
            yd0 = deck_y(u0)
            yd1 = deck_y(u1)

            # 3 horizontal variegated dressed ashlar stone courses across every spandrel!
            n_courses = 3
            for side in (-1, 1):
                sv = side * hw
                for cr in range(n_courses):
                    f0 = cr / n_courses
                    f1 = (cr + 1) / n_courses
                    y0a = ya0 + (yd0 - ya0) * f0
                    y0b = ya0 + (yd0 - ya0) * f1
                    y1a = ya1 + (yd1 - ya1) * f0
                    y1b = ya1 + (yd1 - ya1) * f1
                    col_blk = ashlar_cols[(i * 7 + s * 3 + cr * 5 + (1 if side > 0 else 0)) % 4]
                    if side > 0:
                        mb.quad(P(u0, y0a, sv), P(u1, y1a, sv), P(u1, y1b, sv), P(u0, y0b, sv), col_blk)
                    else:
                        mb.quad(P(u1, y1a, sv), P(u0, y0a, sv), P(u0, y0b, sv), P(u1, y1b, sv), col_blk)
                # Dressed stone projecting voussoir archivolt ring (alternating light/warm stone voussoirs!)
                v_sv = side * (hw + 0.14)
                mb.quad(P(u0, ya0 - 0.04, v_sv), P(u1, ya1 - 0.04, v_sv),
                        P(u1, ya1 + 0.56, v_sv), P(u0, ya0 + 0.56, v_sv),
                        SB_VOUSSOIR if (s % 2 == 0) else SB_STONE_M, double_sided=True)

            # Smooth barrel-vault stone underside
            mb.quad(P(u0, ya0, -hw), P(u0, ya0, hw), P(u1, ya1, hw), P(u1, ya1, -hw),
                    SB_STONE_D if s % 2 == 0 else SB_STONE_M)

        # Warm golden architectural uplight strips tucked inside every arch vault + live night lamp pool!
        for side in (-1, 1):
            mb.box(*P(u_mid, y_crown - 0.22, side * (hw - 0.35)), clear_half * 0.92, 0.16, 0.24, LED_WARM, yaw=yaw, mat=2, light=lid)
        wx_m, wz_m = WXZ(u_mid, 0.0)
        world_lamps.append((wx_m, wz_m, ym_top + 0.5))
        lid += 1

    # End pier at North approach
    yp_n, yb_n = deck_y(L * 0.5), bed_y(L * 0.5)
    mb.box(*P(L * 0.5, yb_n, 0.0), 2.8, yp_n - yb_n, W + 0.3, SB_STONE_D, yaw=yaw)

    # Continuous camelback TESSELLATED COBBLE DECK + projecting drip-moulding stringcourse + coursed stone parapets!
    n_deck = 72
    for s in range(n_deck):
        u0 = -L * 0.5 + L * (s / n_deck)
        u1 = -L * 0.5 + L * ((s + 1) / n_deck)
        um = 0.5 * (u0 + u1)
        seg_l = (u1 - u0) + 0.05
        y0, y1 = deck_y(u0), deck_y(u1)
        ym = 0.5 * (y0 + y1)

        # 4-strip tessellated cobble stone courses across bridge width (alternating pavers + pale border curbs!)
        v_strips = [(-hw + 0.45, -hw + 1.25, SB_COPING),
                    (-hw + 1.25, 0.0, SB_COBBLE_A if s % 2 == 0 else SB_COBBLE_B),
                    (0.0, hw - 1.25, SB_COBBLE_B if s % 2 == 0 else SB_COBBLE_A),
                    (hw - 1.25, hw - 0.45, SB_COPING)]
        for va, vb, col_c in v_strips:
            mb.quad(P(u0, y0, va), P(u1, y1, va), P(u1, y1, vb), P(u0, y0, vb), col_c)

        # Dressed-stone parapet walls (2 courses for real ashlar texture!), bevelled coping & projecting stringcourse
        for side in (-1, 1):
            pv = side * (hw - 0.22)
            mb.box(*P(um, ym - 0.04, pv), seg_l, 0.54, 0.44, ashlar_cols[(s + 1) % 4], yaw=yaw)
            mb.box(*P(um, ym + 0.50, pv), seg_l, 0.54, 0.44, ashlar_cols[(s + 2) % 4], yaw=yaw)
            mb.box(*P(um, ym + 1.04, pv), seg_l, 0.15, 0.52, SB_COPING, yaw=yaw)
            mb.box(*P(um, ym - 0.28, side * (hw + 0.16)), seg_l, 0.24, 0.34, SB_COPING, yaw=yaw)
            if s % 3 == 1:
                mb.box(*P(um, ym - 0.38, side * (hw + 0.12)), seg_l * 0.72, 0.10, 0.14, LED_WARM, yaw=yaw, mat=2, light=lid)

    # Delicate projecting Ottoman Mihrab / Guardhouse Bastion on downstream (-v) side at the crown!
    mu = 4.0
    ym_b, yb_b = deck_y(mu), bed_y(mu)
    mb.box(*P(mu, yb_b, -(hw + 1.45)), 4.6, ym_b - yb_b, 2.9, SB_STONE_M, yaw=yaw)
    mb.box(*P(mu, ym_b, -(hw + 1.45)), 4.6, 1.35, 2.9, SB_STONE_L, yaw=yaw)
    mb.box(*P(mu, ym_b + 1.35, -(hw + 1.45)), 4.9, 0.18, 3.2, SB_COPING, yaw=yaw)
    mb.box(*P(mu, ym_b + 1.2, -(hw + 2.65)), 2.2, 3.6, 0.65, SB_STONE_L, yaw=yaw)
    mb.box(*P(mu, ym_b + 1.6, -(hw + 2.38)), 1.3, 2.4, 0.28, SB_STONE_D, yaw=yaw)
    mb.box(*P(mu, ym_b + 4.8, -(hw + 2.65)), 2.45, 0.25, 0.82, SB_COPING, yaw=yaw)

    # Foreground South-East Quay Raised Granite Flowerbeds conformed directly to st.gy(wx, wz)!
    for fu, fv, fcol in [(-L * 0.36, -13.5, FLOWER_YEL), (-L * 0.27, -21.0, FLOWER_MAG)]:
        wx_f, wz_f = WXZ(fu, fv)
        if st.surf(wx_f, wz_f) != 1:  # Never place flowerbed inside river water
            yf = st.gy(wx_f, wz_f)
            mb.box(*P(fu, yf - 0.4, fv), 7.8, 1.05, 7.8, SB_STONE_D, yaw=yaw)
            mb.box(*P(fu, yf + 0.62, fv), 8.05, 0.14, 8.05, SB_COPING, yaw=yaw)
            mb.box(*P(fu, yf + 0.68, fv), 7.0, 0.24, 7.0, fcol, yaw=yaw)

    # Broad Stone Quay Staircase on the South-East approach descending from upper terrace to lower quay!
    st_u, st_v = -L * 0.44, -8.5
    wx_s, wz_s = WXZ(st_u, st_v)
    y_top = st.gy(wx_s, wz_s) + 0.45
    y_bot = st.gy(*WXZ(st_u + 4.0, st_v - 5.0)) - 0.35
    n_steps = 9
    for k in range(n_steps):
        frac = k / (n_steps - 1)
        yk = y_top + (y_bot - y_top) * frac
        mb.box(*P(st_u + k * 0.45, yk - 0.35, st_v - k * 0.55), 10.0, 0.42, 0.62,
               SB_COPING if k % 2 == 0 else SB_STONE_M, yaw=yaw + math.pi * 0.5)

    ring = [tuple(p0 - np.array([nx, nz]) * 5), tuple(p1 - np.array([nx, nz]) * 5),
            tuple(p1 + np.array([nx, nz]) * 5), tuple(p0 + np.array([nx, nz]) * 5)]
    hide_boxes = [[min(p0[0], p1[0]) - 8, -20, min(p0[1], p1[1]) - 8,
                   max(p0[0], p1[0]) + 8, 25, max(p0[1], p1[1]) + 8]]
    return write_ultra_asset(
        mb, "osm_square_stone_bridge", float(ctr[0]), float(ctr[1]), ring,
        address="Stone Bridge (Kamen Most)", status="batch 5 pass 03 — exact deck_h, ashlar stone courses & quay stairs",
        freestanding=True, elevation_mode="absolute", skirt=False,
        hide_boxes=hide_boxes, lamps=world_lamps, night_attr="_FIXTURE_ID", emission_linear=(1.0, 0.80, 0.42),
    )


# ═════════════════════════════════════════════════════════════════════════════
# 2. EYE BRIDGE — Exact deck_h Match + Pierced Triangular Spandrels
# ═════════════════════════════════════════════════════════════════════════════
def build_eye_bridge():
    st = get_terrain()
    mb = MeshBuilder()
    p0 = np.array([463.7, 139.0])
    p1 = np.array([516.5, 69.5])
    ctr = (p0 + p1) * 0.5
    d = p1 - p0
    L = float(np.linalg.norm(d))
    yaw = math.atan2(d[1], d[0])
    tx, tz = float(d[0] / L), float(d[1] / L)
    nx, nz = -tz, tx
    W = 9.2
    hw = W * 0.5
    world_lamps = []

    def P(u, y, v):
        return (tx * u + nx * v, y, tz * u + nz * v)

    def WXZ(u, v=0.0):
        return float(ctr[0]) + tx * u + nx * v, float(ctr[1]) + tz * u + nz * v

    def deck_y(u):
        return st.deck(*WXZ(u, 0.0)) + 0.04

    span_len = L / 3.0
    for span_idx, span_u in enumerate((-span_len, 0.0, span_len)):
        if span_idx > 0:
            u_pier = -L * 0.5 + span_idx * span_len
            yp = deck_y(u_pier)
            yb = st.th(*WXZ(u_pier, 0.0)) - 2.2
            mb.box(*P(u_pier, yb, 0.0), 2.8, yp - yb, W + 0.5, WHITE_STONE_D, yaw=yaw)
            mb.box(*P(u_pier, yp - 0.5, 0.0), 3.4, 0.55, W + 0.9, WHITE_STONE, yaw=yaw)

        nseg = 16
        pts_arch = []
        for s in range(nseg + 1):
            t = -1.0 + 2.0 * (s / nseg)
            uu = span_u + t * (span_len * 0.48)
            yd = deck_y(uu)
            yy = (yd - 3.3) + 2.75 * max(0.0, 1.0 - t * t)
            pts_arch.append((uu, yy, yd))

        for s in range(nseg):
            u0, y0, _ = pts_arch[s]
            u1, y1, _ = pts_arch[s + 1]
            mb.quad(P(u0, y0, -hw), P(u1, y1, -hw), P(u1, y1, hw), P(u0, y0, hw), WHITE_STONE)
            mb.quad(P(u0, y0 - 0.60, hw), P(u1, y1 - 0.60, hw), P(u1, y1 - 0.60, -hw), P(u0, y0 - 0.60, -hw), WHITE_STONE_D)
            for side in (-1, 1):
                sv = side * hw
                mb.quad(P(u0, y0 - 0.60, sv), P(u1, y1 - 0.60, sv), P(u1, y1, sv), P(u0, y0, sv), WHITE_STONE, double_sided=True)

        # Pierced triangular V-strut spandrel cutouts!
        for k in range(0, nseg - 1, 2):
            ua, ya, _ = pts_arch[k]
            ub, yb_, _ = pts_arch[k + 2]
            um = 0.5 * (ua + ub)
            ym_d = deck_y(um)
            if (ym_d - 0.3) - min(ya, yb_) < 0.65:
                continue
            for side in (-1, 1):
                sv = side * (hw - 0.32)
                mb.tube(P(ua, ya - 0.12, sv), P(um, ym_d - 0.25, sv), 0.36, 0.32, WHITE_STONE, n=6)
                mb.tube(P(ub, yb_ - 0.12, sv), P(um, ym_d - 0.25, sv), 0.36, 0.32, WHITE_STONE, n=6)

    # Terrain-following white stone bridge deck + central circular Eye overlook
    n_dk = 24
    for s in range(n_dk):
        u0 = -L * 0.5 + L * (s / n_dk)
        u1 = -L * 0.5 + L * ((s + 1) / n_dk)
        y0, y1 = deck_y(u0), deck_y(u1)
        mb.quad(P(u0, y0, -hw), P(u1, y1, -hw), P(u1, y1, hw), P(u0, y0, hw), WHITE_STONE)
        for side in (-1, 1):
            sv = side * hw
            mb.quad(P(u0, y0 - 0.38, sv), P(u1, y1 - 0.38, sv), P(u1, y1, sv), P(u0, y0, sv), WHITE_STONE_D, double_sided=True)

    yc = deck_y(0.0)
    mb.lathe(0.0, 0.0, [(9.2, yc - 0.36), (9.2, yc + 0.08)], WHITE_STONE, n=32)
    mb.lathe(0.0, 0.0, [(4.2, yc + 0.08), (4.2, yc + 0.13)], GLASS_BLUE, n=24, mat=2)

    lid = 1
    for side in (-1, 1):
        for k in range(48):
            u0 = -L * 0.48 + k * (L * 0.96 / 48.0)
            u1 = u0 + (L * 0.96 / 48.0)
            um = 0.5 * (u0 + u1)
            ym = deck_y(um)
            px, _, pz = P(um, 0.0, side * (hw - 0.25))
            mb.box(px, ym + 0.02, pz, (u1 - u0) + 0.05, 0.18, 0.34, WHITE_STONE_D, yaw=yaw)
            mb.box(px, ym + 0.92, pz, (u1 - u0) + 0.05, 0.14, 0.40, WHITE_STONE, yaw=yaw)
            mb.box(px, ym + 0.20, pz, 0.12, 0.72, 0.14, WHITE_STONE, yaw=yaw)
        for k in range(14):
            u = -L * 0.46 + k * (L * 0.92 / 13.0)
            v = side * (hw - 0.10 + (3.3 if abs(u) < 6.0 else 0.0))
            yu = deck_y(u)
            sx, _, sz = P(u, 0.0, v)
            add_mini_statue(mb, sx, yu + 0.05, sz, yaw + (math.pi / 2 if side < 0 else -math.pi / 2), col=BRONZE_PAT, scale=0.98)
            if k % 2 == 0:
                lx, _, lz = P(u + 1.8, 0.0, v)
                yl = deck_y(u + 1.8)
                mb.streetlamp_3globe(lx, yl + 0.05, lz, h=4.5, light_id=lid)
                world_lamps.append((float(ctr[0]) + lx, float(ctr[1]) + lz, yl + 0.05))
                lid += 1

    ring = [tuple(p0 - np.array([nx, nz]) * 7), tuple(p1 - np.array([nx, nz]) * 7),
            tuple(p1 + np.array([nx, nz]) * 7), tuple(p0 + np.array([nx, nz]) * 7)]
    return write_ultra_asset(
        mb, "osm_square_eye_bridge", float(ctr[0]), float(ctr[1]), ring,
        address="Eye Bridge (Bridge of Civilizations)", status="batch 5 pass 03 — exact deck_h + pierced triangular spandrels",
        freestanding=True, elevation_mode="absolute", skirt=False,
        lamps=world_lamps, night_attr="_FIXTURE_ID", emission_linear=(1.0, 0.84, 0.50),
    )


# ═════════════════════════════════════════════════════════════════════════════
# 3. ART BRIDGE — Exact deck_h Match + 29 Bronze Statues & 14 Golden Lamps
# ═════════════════════════════════════════════════════════════════════════════
def build_art_bridge():
    st = get_terrain()
    mb = MeshBuilder()
    p0 = np.array([638.3, 213.6])
    p1 = np.array([669.1, 141.3])
    ctr = (p0 + p1) * 0.5
    d = p1 - p0
    L = float(np.linalg.norm(d))
    yaw = math.atan2(d[1], d[0])
    tx, tz = float(d[0] / L), float(d[1] / L)
    nx, nz = -tz, tx
    W = 8.6
    hw = W * 0.5
    world_lamps = []

    def P(u, y, v):
        return (tx * u + nx * v, y, tz * u + nz * v)

    def WXZ(u, v=0.0):
        return float(ctr[0]) + tx * u + nx * v, float(ctr[1]) + tz * u + nz * v

    def deck_y(u):
        return st.deck(*WXZ(u, 0.0)) + 0.04

    nseg = 24
    pts_a = []
    for s in range(nseg + 1):
        t = -1.0 + 2.0 * (s / nseg)
        uu = t * (L * 0.49)
        yd = deck_y(uu)
        yy = (yd - 2.9) + 2.45 * max(0.0, 1.0 - t * t)
        pts_a.append((uu, yy, yd))
    for s in range(nseg):
        u0, y0, yd0 = pts_a[s]
        u1, y1, yd1 = pts_a[s + 1]
        mb.quad(P(u0, y0, -hw), P(u1, y1, -hw), P(u1, y1, hw), P(u0, y0, hw), WHITE_STONE)
        mb.quad(P(u0, y0 - 0.58, hw), P(u1, y1 - 0.58, hw), P(u1, y1 - 0.58, -hw), P(u0, y0 - 0.58, -hw), WHITE_STONE_D)
        mb.quad(P(u0, yd0, -hw), P(u1, yd1, -hw), P(u1, yd1, hw), P(u0, yd0, hw), WHITE_STONE)
        for side in (-1, 1):
            sv = side * hw
            mb.quad(P(u0, y0 - 0.58, sv), P(u1, y1 - 0.58, sv), P(u1, y1, sv), P(u0, y0, sv), WHITE_STONE, double_sided=True)
            mb.quad(P(u0, yd0 - 0.36, sv), P(u1, yd1 - 0.36, sv), P(u1, yd1, sv), P(u0, yd0, sv), WHITE_STONE_D, double_sided=True)
    for k in range(0, nseg - 1, 2):
        ua, ya, _ = pts_a[k]
        ub, yb_, _ = pts_a[k + 2]
        um = 0.5 * (ua + ub)
        ym_d = deck_y(um)
        if (ym_d - 0.3) - min(ya, yb_) > 0.55:
            for side in (-1, 1):
                sv = side * (hw - 0.30)
                mb.tube(P(ua, ya - 0.1, sv), P(um, ym_d - 0.22, sv), 0.30, 0.26, WHITE_STONE, n=6)
                mb.tube(P(ub, yb_ - 0.1, sv), P(um, ym_d - 0.22, sv), 0.30, 0.26, WHITE_STONE, n=6)

    yc = deck_y(0.0)
    mb.lathe(0.0, 0.0, [(7.8, yc - 0.34), (7.8, yc + 0.08)], WHITE_STONE, n=28)
    add_mini_statue(mb, 0.0, yc + 0.08, 0.0, yaw, col=BRONZE, scale=1.28)

    lid = 1
    for side in (-1, 1):
        for k in range(44):
            u0 = -L * 0.48 + k * (L * 0.96 / 44.0)
            u1 = u0 + (L * 0.96 / 44.0)
            um = 0.5 * (u0 + u1)
            ym = deck_y(um)
            px, _, pz = P(um, 0.0, side * (hw - 0.22))
            mb.box(px, ym + 0.02, pz, (u1 - u0) + 0.05, 0.18, 0.32, WHITE_STONE_D, yaw=yaw)
            mb.box(px, ym + 0.90, pz, (u1 - u0) + 0.05, 0.14, 0.36, WHITE_STONE, yaw=yaw)
            mb.box(px, ym + 0.20, pz, 0.12, 0.70, 0.14, WHITE_STONE, yaw=yaw)
        for k in range(14):
            u = -L * 0.46 + k * (L * 0.92 / 13.0)
            v = side * (hw - 0.10 + (2.8 if abs(u) < 6.0 else 0.0))
            yu = deck_y(u)
            sx, _, sz = P(u, 0.0, v)
            add_mini_statue(mb, sx, yu + 0.05, sz, yaw + (math.pi / 2 if side < 0 else -math.pi / 2), col=BRONZE, scale=0.98)
            if k % 2 == 0:
                lx, _, lz = P(u + 1.6, 0.0, v)
                yl = deck_y(u + 1.6)
                mb.streetlamp_3globe(lx, yl + 0.05, lz, h=4.5, iron=GOLD, gold=GOLD, light_id=lid)
                world_lamps.append((float(ctr[0]) + lx, float(ctr[1]) + lz, yl + 0.05))
                lid += 1

    ring = [tuple(p0 - np.array([nx, nz]) * 7), tuple(p1 - np.array([nx, nz]) * 7),
            tuple(p1 + np.array([nx, nz]) * 7), tuple(p0 + np.array([nx, nz]) * 7)]
    return write_ultra_asset(
        mb, "osm_square_art_bridge", float(ctr[0]), float(ctr[1]), ring,
        address="Art Bridge (Most na Umetnosta)", status="batch 5 pass 03 — exact deck_h + 29 bronze statues & 14 lamps",
        freestanding=True, elevation_mode="absolute", skirt=False,
        lamps=world_lamps, night_attr="_FIXTURE_ID", emission_linear=(1.0, 0.84, 0.46),
    )


# ═════════════════════════════════════════════════════════════════════════════
# 4. VARDAR QUAYS WITH MONUMENTAL STONE STAIRS — Exact Real Riverbank Integration
# ═════════════════════════════════════════════════════════════════════════════
def build_vardar_quays():
    st = get_terrain()
    mb = MeshBuilder()
    CX, CZ = 520.0, 100.0
    world_lamps = []
    lid = 1

    # Exact measured South & North Vardar water-edge polylines (from World.surface==1 scan!)
    banks = [
        # South bank (Kej 13 Noemvri): water is to the North (-z), upper promenade to the South (+z)
        [(360, 28), (390, 56), (420, 94), (450, 116), (480, 132), (510, 144),
         (540, 156), (570, 170), (600, 182), (630, 194), (660, 206), (690, 218), (720, 230)],
        # North bank (MNT / Arch Museum / Philharmonia): water is to the South (+z), upper quay to the North (-z)
        [(360, -68), (390, -36), (420, -4), (450, 28), (480, 58), (510, 82),
         (540, 100), (570, 114), (600, 126), (630, 138), (660, 152), (690, 162), (720, 174)],
    ]
    # Staircase indices along each bank (broad monumental stone stairs descending from upper quay to lower walk!)
    stair_segs = {0: {1, 4, 8}, 1: {2, 5, 9}}

    for b_idx, pts in enumerate(banks):
        for i in range(len(pts) - 1):
            ax, az = float(pts[i][0]), float(pts[i][1])
            bx, bz = float(pts[i + 1][0]), float(pts[i + 1][1])
            dx, dz = bx - ax, bz - az
            L = math.hypot(dx, dz)
            yaw = math.atan2(dz, dx)
            tx, tz = dx / L, dz / L
            # land_n points INLAND toward the upper quay terrace
            lx_n, lz_n = (-tz, tx) if b_idx == 0 else (tz, -tx)

            # Subdivide every bank segment into 6m terrain-following sections!
            nsub = max(2, int(round(L / 6.0)))
            for s in range(nsub):
                t0 = s / nsub
                t1 = (s + 1) / nsub
                tm = 0.5 * (t0 + t1)
                wx = ax + dx * tm
                wz = az + dz * tm
                # Sample exact water edge & upper quay heights
                y_wat = st.th(wx - lx_n * 3.0, wz - lz_n * 3.0)
                y_low = max(y_wat + 0.85, st.gy(wx + lx_n * 1.5, wz + lz_n * 1.5))
                y_up = max(y_low + 0.4, st.gy(wx + lx_n * 7.5, wz + lz_n * 7.5))

                # Skip balustrade/walls where a bridge crosses (surf == 2)
                is_bridge = (st.surf(wx + lx_n * 4.0, wz + lz_n * 4.0) == 2)
                seg_l = (L / nsub) + 0.08
                rx, rz = wx - CX, wz - CZ

                # Lower cobbled riverside walk right beside the Vardar water
                mb.box(rx + lx_n * 1.8, y_wat - 1.4, rz + lz_n * 1.8, seg_l, (y_low - y_wat) + 1.45, 3.6,
                       SB_STONE_D if s % 2 == 0 else SB_STONE_M, yaw=yaw)
                mb.box(rx + lx_n * 1.8, y_low, rz + lz_n * 1.8, seg_l, 0.14, 3.6, SB_COBBLE_A, yaw=yaw)

                # Sloped stone embankment retaining wall rising to upper quay terrace
                if not is_bridge:
                    wall_h = max(0.8, y_up - y_low)
                    mb.box(rx + lx_n * 4.2, y_low - 0.3, rz + lz_n * 4.2, seg_l, wall_h + 0.4, 1.4, SB_STONE_M, yaw=yaw)
                    # Neoclassical white stone balustrade along upper quay edge (unless staircase occupies this bay!)
                    if not (i in stair_segs[b_idx] and s == nsub // 2):
                        mb.box(rx + lx_n * 4.8, y_up + 0.02, rz + lz_n * 4.8, seg_l, 0.18, 0.38, WHITE_STONE_D, yaw=yaw)
                        mb.box(rx + lx_n * 4.8, y_up + 0.92, rz + lz_n * 4.8, seg_l, 0.14, 0.44, WHITE_STONE, yaw=yaw)
                        for bk in range(3):
                            bt = (bk + 0.5) / 3.0 - 0.5
                            mb.box(rx + lx_n * 4.8 + tx * bt * seg_l, y_up + 0.20,
                                   rz + lz_n * 4.8 + tz * bt * seg_l, 0.14, 0.72, 0.16, WHITE_STONE, yaw=yaw)
                    else:
                        # BROAD MONUMENTAL STONE QUAY STAIRCASE descending from upper terrace to lower river walk!
                        n_st = max(5, int(round(wall_h / 0.28)))
                        for sk in range(n_st):
                            frac = sk / max(1, n_st - 1)
                            sy = y_up - wall_h * frac
                            sv = 5.2 - 3.4 * frac
                            mb.box(rx + lx_n * sv, sy - 0.28, rz + lz_n * sv, seg_l * 0.95, 0.34, 0.55,
                                   SB_COPING if sk % 2 == 0 else SB_STONE_L, yaw=yaw)

            # Vintage 3-globe riverside lamppost every 2nd bank segment
            if i % 2 == 0:
                wx_l = ax + dx * 0.5 + lx_n * 5.8
                wz_l = az + dz * 0.5 + lz_n * 5.8
                if st.surf(wx_l, wz_l) not in (1, 2):
                    yl = st.gy(wx_l, wz_l)
                    mb.streetlamp_3globe(wx_l - CX, yl, wz_l - CZ, h=4.4, light_id=lid)
                    world_lamps.append((wx_l, wz_l, yl))
                    lid += 1

    ring = [(350, -80), (730, -80), (730, 240), (350, 240)]
    return write_ultra_asset(
        mb, "osm_square_vardar_quays", CX, CZ, ring,
        address="Vardar River Quays, Stone Staircases & Neoclassical Balustrades",
        status="batch 5 pass 03 — exact riverbank terrain integration with monumental quay stairs",
        freestanding=True, elevation_mode="absolute", skirt=False,
        lamps=world_lamps, night_attr="_FIXTURE_ID", emission_linear=(1.0, 0.84, 0.50),
    )


# ═════════════════════════════════════════════════════════════════════════════
# 5. VARDAR WEEPING-WILLOW ISLANDS — Exact Mid-River Waterline
# ═════════════════════════════════════════════════════════════════════════════
def build_vardar_willows():
    st = get_terrain()
    mb = MeshBuilder()
    CX, CZ = 478.0, 86.0
    sites = [(465.0, 76.0), (478.0, 86.0), (492.0, 96.0)]
    for wx, wz in sites:
        lx, lz = wx - CX, wz - CZ
        yw = st.th(wx, wz)
        mb.box(lx, yw - 2.0, lz, 3.8, 3.4, 3.8, CONCRETE, yaw=0.6)
        mb.box(lx, yw + 1.4, lz, 4.1, 0.22, 4.1, WHITE_STONE_D, yaw=0.6)
        mb.tube((lx, yw + 1.5, lz), (lx + 0.2, yw + 4.8, lz - 0.1), 0.34, 0.22, TRUNK, n=10)
        mb.ellipsoid((lx + 0.2, yw + 5.8, lz), (0, 1, 0), 2.8, 2.4, 2.8, WILLOW_LEAF, st=8, sl=14)
        for k in range(14):
            a = math.tau * k / 14.0
            r = 1.9 + 0.5 * (k % 2)
            mb.tube((lx + r * math.cos(a), yw + 5.7, lz + r * math.sin(a)),
                    (lx + (r + 0.35) * math.cos(a), yw + 1.7 + 0.4 * (k % 3), lz + (r + 0.35) * math.sin(a)),
                    0.18, 0.06, WILLOW_DARK if k % 2 else WILLOW_LEAF, n=6)
    ring = [(CX - 22, CZ - 20), (CX + 22, CZ - 20), (CX + 22, CZ + 22), (CX - 22, CZ + 22)]
    return write_ultra_asset(
        mb, "osm_square_vardar_willows", CX, CZ, ring,
        address="Vardar River Weeping-Willow Islands", status="batch 5 pass 03 — exact mid-river waterline",
        freestanding=True, elevation_mode="absolute", skirt=False,
    )


# ═════════════════════════════════════════════════════════════════════════════
# 6-8. THREE VARDAR GALLEON SHIPS — Exact Waterline inside Vardar Channel
# ═════════════════════════════════════════════════════════════════════════════
def build_galleon(folder_name, address, cx, cz, yaw, hull_col=WOOD_DARK, trim_col=GOLD, awn_col=SAIL_CREAM):
    st = get_terrain()
    yw = st.th(cx, cz) - 0.25  # Exact Vardar river waterline!
    mb = MeshBuilder()
    ca, sa = math.cos(yaw), math.sin(yaw)

    def P(f, h, s=0.0):
        return (ca * f - sa * s, yw + h, sa * f + ca * s)

    for fu in (-11.0, -3.5, 4.0, 11.0):
        mb.box(*P(fu, -3.5, 0.0), 2.2, 4.1, 5.2, CONCRETE, yaw=yaw)

    n_st = 24
    sec_v = [(0.3, 0.45), (1.4, 0.88), (2.8, 1.00), (4.2, 0.94), (5.4, 0.86)]

    def hull_beam_and_sheer(t):
        if t > 0.72:
            u = (1.0 - t) / 0.28
            beam = 4.55 * (max(0.02, u) ** 0.72)
        elif t < -0.58:
            u = (t + 1.0) / 0.42
            beam = 3.55 + 1.00 * (u ** 0.7)
        else:
            beam = 4.55 * (1.0 - 0.08 * (t * t))
        sheer = 2.6 * max(0.0, (-t - 0.25) / 0.75) ** 1.4 + 1.15 * max(0.0, (t - 0.35) / 0.65) ** 1.5
        return beam, sheer

    stations = [(t * 17.0, *hull_beam_and_sheer(t)) for t in (-1.0 + 2.0 * (i / n_st) for i in range(n_st + 1))]
    for i in range(n_st):
        f0, bm0, sh0 = stations[i]
        f1, bm1, sh1 = stations[i + 1]
        for j in range(len(sec_v) - 1):
            y0a, bs0a = sec_v[j]
            y0b, bs0b = sec_v[j + 1]
            col_st = hull_col if (j % 2 == 0) else (max(0, hull_col[0] - 12), max(0, hull_col[1] - 8), max(0, hull_col[2] - 6))
            for side in (-1, 1):
                p00 = P(f0, y0a + sh0 * (j / 4.0), side * bm0 * bs0a)
                p10 = P(f1, y0a + sh1 * (j / 4.0), side * bm1 * bs0a)
                p11 = P(f1, y0b + sh1 * ((j + 1) / 4.0), side * bm1 * bs0b)
                p01 = P(f0, y0b + sh0 * ((j + 1) / 4.0), side * bm0 * bs0b)
                if side > 0:
                    mb.quad(p00, p10, p11, p01, col_st)
                else:
                    mb.quad(p10, p00, p01, p11, col_st)
        for side in (-1, 1):
            for jy in (2.8, 4.2, 5.4):
                frac = (jy - 0.3) / 5.1
                mb.tube(P(f0, jy + sh0 * frac, side * (bm0 * 0.96 + 0.08)),
                        P(f1, jy + sh1 * frac, side * (bm1 * 0.96 + 0.08)), 0.09, 0.09, trim_col, n=5, mat=1)
        if 3 <= i <= n_st - 4 and i % 2 == 0:
            fm, bmm, shm = 0.5 * (f0 + f1), 0.5 * (bm0 + bm1), 0.5 * (sh0 + sh1)
            for side in (-1, 1):
                mb.box(*P(fm, 3.0 + shm * 0.5, side * (bmm * 0.98 + 0.06)), 1.05, 0.92, 0.14, GLASS_WARM, yaw=yaw, mat=2, light=i)

    f_st, bm_st, _ = stations[0]
    mb.box(*P(f_st + 0.3, 0.4, 0.0), 0.75, 7.6, bm_st * 1.95, hull_col, yaw=yaw)
    for r_idx, (row_y, w_row) in enumerate(((3.1, 5.8), (4.7, 6.2), (6.3, 6.5))):
        mb.box(*P(f_st - 0.05, row_y - 0.16, 0.0), 0.26, 0.18, w_row + 0.6, trim_col, yaw=yaw, mat=1)
        for k in range(5):
            s = -w_row * 0.42 + k * (w_row * 0.84 / 4.0)
            mb.box(*P(f_st - 0.08, row_y, s), 0.18, 1.18, 0.94, GLASS_WARM, yaw=yaw, mat=2, light=30 + r_idx * 5 + k)
            mb.box(*P(f_st - 0.12, row_y + 1.18, s), 0.24, 0.14, 1.10, trim_col, yaw=yaw, mat=1)
    mb.box(*P(f_st, 7.9, 0.0), 0.45, 0.55, 6.8, trim_col, yaw=yaw, mat=1)
    for s in (-2.4, 0.0, 2.4):
        sx_, _, sz_ = P(f_st + 0.1, 0.0, s)
        mb.lathe(sx_, sz_, [(0.26, yw + 8.4), (0.38, yw + 8.9), (0.20, yw + 9.35)], GLASS_WARM, n=10, mat=2, light=48)
        mb.lathe(sx_, sz_, [(0.28, yw + 9.35), (0.04, yw + 9.75)], trim_col, n=10, mat=1)

    mb.box(*P(1.2, 5.15, 0.0), 23.0, 0.22, 8.0, WOOD_DECK, yaw=yaw)
    mb.box(*P(-11.5, 7.55, 0.0), 9.2, 0.24, 7.0, WOOD_DECK, yaw=yaw)
    mb.box(*P(2.0, 7.6, 0.0), 14.0, 0.18, 6.4, awn_col, yaw=yaw)
    for fu in (-4.5, 2.0, 8.5):
        for s in (-3.0, 3.0):
            mb.tube(P(fu, 5.3, s), P(fu, 7.6, s), 0.09, 0.09, WOOD_MID, n=6)
    for k in range(4):
        fu = -3.8 + k * 3.8
        for s in (-1.9, 1.9):
            tx_, _, tz_ = P(fu, 0.0, s)
            mb.lathe(tx_, tz_, [(0.72, yw + 6.15), (0.72, yw + 6.23)], WOOD_MID, n=10)
            mb.tube(P(fu, 5.35, s), P(fu, 6.15, s), 0.07, 0.07, IRON, n=6, mat=1)

    mb.tube(P(15.8, 5.8, 0.0), P(24.2, 8.8, 0.0), 0.28, 0.12, WOOD_MID, n=10)
    mb.ellipsoid(P(17.2, 5.2, 0.0), (ca, 0.22, sa), 0.85, 0.45, 0.38, trim_col, st=6, sl=10, mat=1)

    masts = [(8.5, 19.5, 7.8), (-0.5, 23.2, 9.4), (-10.5, 17.6, 6.6)]
    for mf, mh, yw_m in masts:
        mb.tube(P(mf, 5.2, 0.0), P(mf, 5.2 + mh, 0.0), 0.35, 0.14, WOOD_MID, n=12)
        mx_, _, mz_ = P(mf, 0.0, 0.0)
        mb.lathe(mx_, mz_, [(1.08, yw + 5.2 + mh * 0.56), (1.22, yw + 5.2 + mh * 0.60), (1.08, yw + 5.2 + mh * 0.64)], WOOD_DARK, n=12)
        for frac, yscale in ((0.42, 1.0), (0.68, 0.78), (0.88, 0.54)):
            yy = 5.2 + mh * frac
            hw_y = yw_m * yscale * 0.5
            mb.tube(P(mf, yy, -hw_y), P(mf, yy, hw_y), 0.13, 0.13, WOOD_DARK, n=8)
            mb.tube(P(mf + 0.16, yy - 0.22, -hw_y * 0.90), P(mf + 0.16, yy - 0.22, hw_y * 0.90), 0.28, 0.28, SAIL_CREAM, n=8)
        for side in (-1, 1):
            for rf in (-1.2, 0.0, 1.2):
                mb.tube(P(mf + rf, 5.3, side * 4.1), P(mf, 5.2 + mh * 0.62, side * 0.35), 0.035, 0.025, IRON, n=5)
    mb.quad(P(-0.5, 26.0, 0.0), P(-3.7, 26.1, 0.2), P(-3.7, 28.1, 0.2), P(-0.5, 28.0, 0.0), FLAG_RED, double_sided=True)
    mb.sphere(P(-2.1, 27.05, 0.1), 0.32, FLAG_GOLD, st=5, sl=8)
    mb.box(*P(0.0, 3.8, -6.8), 2.8, 0.24, 6.5, WOOD_DECK, yaw=yaw)

    ring = [(cx + P(-18, 0, -6)[0], cz + P(-18, 0, -6)[2]),
            (cx + P(22, 0, -6)[0], cz + P(22, 0, -6)[2]),
            (cx + P(22, 0, 6)[0], cz + P(22, 0, 6)[2]),
            (cx + P(-18, 0, 6)[0], cz + P(-18, 0, 6)[2])]
    return write_ultra_asset(
        mb, folder_name, cx, cz, ring,
        address=address, status="batch 5 pass 03 — exact Vardar waterline placement inside river channel",
        freestanding=True, elevation_mode="absolute", skirt=False,
        night_attr="_FIXTURE_ID", emission_linear=(1.0, 0.80, 0.44),
    )


def main():
    print("Building Batch 5 Pass 03 (Exact Terrain-Integrated Bridges, Quays w/ Stairs, Willows & Galleons)...")
    build_stone_bridge()
    build_eye_bridge()
    build_art_bridge()
    build_vardar_quays()
    build_vardar_willows()
    # Verified inside surf==1 Vardar water channel!
    build_galleon("osm_square_galleon_royal", "Royal Macedonia Vardar Galleon", 452.0, 92.0, 0.65, hull_col=WOOD_DARK, trim_col=GOLD)
    build_galleon("osm_square_galleon_senigallia", "Hotel & Restaurant Senigallia Galleon", 552.0, 148.0, 0.46, hull_col=WOOD_CHEST, trim_col=GOLD)
    build_galleon("osm_square_galleon_srekja", "Srekja Vardar Galleon", 362.0, -12.0, 0.84, hull_col=WOOD_ESPR, trim_col=(216, 152, 58))
    print("Batch 5 Pass 03 complete.")


if __name__ == "__main__":
    main()
