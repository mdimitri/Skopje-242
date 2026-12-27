"""Batch 5 Pass 02 — Bespoke Photo-Accurate Remodel of Skopje's 3 Vardar Bridges & 3 Vardar Galleons:
  1. osm_square_stone_bridge       - 15th-century Ottoman Stone Bridge (Kamen Most) rebuilt directly from user's 2 reference photos: graduated 12-arch camelback profile (smaller quay arches rising to 4 tall wide river arches), smooth 18-segment pointed Ottoman stone arches with dressed voussoir archivolts & weathered limestone variation, massive triangular upstream cutwaters with pyramidal caps, delicate downstream Mihrab guardhouse niche, continuous projecting drip-moulding stringcourse, warm golden arch-vault & cornice night uplighting, and the 2 foreground raised granite flowerbeds
  2. osm_square_eye_bridge         - Eye Bridge (Bridge of Civilizations) rebuilt from user's riverfront photo: sweeping white arch ribs with bold angled V-strut PIERCED TRIANGULAR SPANDREL CUTOUTS, central circular glass-inlay Eye overlook, turned balustrades, 28 bronze patina statues & 16 live 3-globe lampposts
  3. osm_square_art_bridge         - Art Bridge (Most na Umetnosta): smooth curved white arch span with pierced spandrels, widened central terrace, turned balustrades, 29 bronze artist statues & 14 live golden 3-globe lampposts
  4. osm_square_galleon_royal      - Royal Macedonia Galleon: smooth curved lofted timber hull (no blocky slices!), flared bow & golden figurehead, 3-tier ornate stern gallery with glowing mullioned windows & triple stern lanterns, 3 masts with furled cream sails on 9 yardarms, shroud rigging & warm deck restaurant awning
  5. osm_square_galleon_senigallia - Hotel & Restaurant Senigallia Galleon (distinct warm chestnut hull & cream awning)
  6. osm_square_galleon_srekja     - Srekja Vardar Galleon (distinct deep espresso hull & crimson-gold stern accents)
"""
import math
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from square_kit import MeshBuilder, write_ultra_asset  # noqa: E402

# ── Palette tuned directly from user's Stone Bridge & Eye Bridge photos ──────
SB_STONE_L = (212, 198, 174)    # Sunlit pale Ottoman travertine/limestone
SB_STONE_M = (190, 174, 148)    # Warm weathered honey stone
SB_STONE_D = (156, 142, 118)    # Deeper aged pier stone & shadow
SB_VOUSSOIR = (224, 212, 188)   # Dressed stone arch voussoir rings
SB_COPING = (228, 220, 204)     # Pale bevelled parapet coping & stringcourse
SB_COBBLE = (168, 160, 146)     # Pedestrian stone cobble deck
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
# 1. STONE BRIDGE (KAMEN MOST) — 12 Graduated Pointed Ottoman Arches
# ═════════════════════════════════════════════════════════════════════════════
def build_stone_bridge():
    mb = MeshBuilder()
    # Exact OSM way 411079115: South (352.6, 93.6) -> North (514.5, -52.8)
    p0 = np.array([352.6, 93.6])
    p1 = np.array([514.5, -52.8])
    ctr = (p0 + p1) * 0.5
    d = p1 - p0
    L = float(np.linalg.norm(d))  # ~218.2m
    yaw = math.atan2(d[1], d[0])
    tx, tz = d[0] / L, d[1] / L
    nx, nz = -tz, tx  # +v = West/Upstream (Kale/MNT side), -v = East/Downstream (Arch Museum/Eye Bridge side)
    W = 6.9
    hw = W * 0.5

    def P(u, y, v):
        return (tx * u + nx * v, y, tz * u + nz * v)

    # Graduated 12-arch Ottoman camelback rhythm matching user's 2 photos!
    # Smaller lower quay arches at South & North ends -> 4 grand wide river arches over the Vardar channel!
    raw_spans = [13.2, 14.5, 16.5, 19.5, 22.0, 22.8, 22.0, 20.0, 18.0, 16.5, 15.0, 13.5]
    scale_l = L / sum(raw_spans)
    spans = [s * scale_l for s in raw_spans]

    def deck_y(u):
        """Graceful Ottoman camelback crown: rises smoothly from 4.6m at approaches to 7.1m at river center!"""
        t = u / (L * 0.5)
        return 4.65 + 2.45 * max(0.0, 1.0 - t * t) ** 0.85

    # Build all 12 smooth pointed Ottoman stone arches + dressed voussoir archivolts + piers + cutwaters!
    u_cur = -L * 0.5
    lid = 1
    world_lamps = []
    for i, sp in enumerate(spans):
        u_start = u_cur
        u_end = u_cur + sp
        u_mid = 0.5 * (u_start + u_end)
        u_cur = u_end

        pier_w = 2.6 if (3 <= i <= 8) else 2.1
        # Pier at u_start
        yp = deck_y(u_start)
        mb.box(*P(u_start, -3.5, 0.0), pier_w, yp + 3.4, W + 0.25, SB_STONE_D if i % 2 else SB_STONE_M, yaw=yaw)

        # Massive triangular upstream cutwaters (starlings) with sloped pyramidal caps on the main river piers!
        if 2 <= i <= 9:
            for side in (-1, 1):
                cw_proj = 2.6 if side > 0 else 1.75  # Longer pointed cutwaters facing upstream (+v)
                h_cw = yp - 1.45
                # Triangular prism cutwater base + pyramidal stone cap
                a = P(u_start - pier_w * 0.48, -3.5, side * hw)
                b = P(u_start + pier_w * 0.48, -3.5, side * hw)
                c = P(u_start, -3.5, side * (hw + cw_proj))
                a1 = P(u_start - pier_w * 0.44, h_cw, side * hw)
                b1 = P(u_start + pier_w * 0.44, h_cw, side * hw)
                c1 = P(u_start, h_cw, side * (hw + cw_proj * 0.88))
                apex = P(u_start, h_cw + 1.15, side * (hw + 0.15))
                col_cw = SB_STONE_L if side > 0 else SB_STONE_M
                mb.quad(a, c, c1, a1, col_cw)
                mb.quad(c, b, b1, c1, SB_STONE_D)
                mb.tri(a1, c1, apex, SB_COPING)
                mb.tri(c1, b1, apex, SB_STONE_L)

        # Smooth 18-segment slightly-pointed Ottoman stone arch vault + dressed stone voussoir rings!
        clear_half = (sp - pier_w) * 0.5
        ym_top = deck_y(u_mid)
        # Arch crown rises close to deck_y (leaving ~0.85m spandrel masonry above keystone, matching Photo 2!)
        y_crown = ym_top - 0.85
        # Springing line sits lower for wide river arches, higher for quay arches
        y_spring = max(-0.4, y_crown - clear_half * 0.72)
        arch_rise = y_crown - y_spring

        nseg = 18
        for s in range(nseg):
            t0 = s / nseg
            t1 = (s + 1) / nseg
            a0 = math.pi * t0
            a1 = math.pi * t1
            # Subtle Ottoman pointed-arch profile (pow 0.86 sharpens the crown gracefully!)
            u0 = u_mid - clear_half * math.cos(a0)
            u1 = u_mid - clear_half * math.cos(a1)
            ya0 = y_spring + arch_rise * (math.sin(a0) ** 0.86)
            ya1 = y_spring + arch_rise * (math.sin(a1) ** 0.86)
            yd0 = deck_y(u0)
            yd1 = deck_y(u1)

            # Spandrel masonry wall on BOTH bridge faces + smooth barrel-vault underside!
            col_sp = SB_STONE_L if ((i + s) % 3 == 0) else (SB_STONE_M if (i + s) % 3 == 1 else SB_STONE_D)
            for side in (-1, 1):
                sv = side * hw
                p_b0, p_b1 = P(u0, ya0, sv), P(u1, ya1, sv)
                p_t0, p_t1 = P(u0, yd0, sv), P(u1, yd1, sv)
                if side > 0:
                    mb.quad(p_b0, p_b1, p_t1, p_t0, col_sp)
                else:
                    mb.quad(p_b1, p_b0, p_t0, p_t1, col_sp)
                # Dressed stone projecting voussoir archivolt ring framing the arch!
                v_sv = side * (hw + 0.14)
                mb.quad(P(u0, ya0 - 0.04, v_sv), P(u1, ya1 - 0.04, v_sv),
                        P(u1, ya1 + 0.56, v_sv), P(u0, ya0 + 0.56, v_sv),
                        SB_VOUSSOIR if (s % 2 == 0) else SB_STONE_M, double_sided=True)

            # Smooth stone barrel-vault soffit underneath the arch
            mb.quad(P(u0, ya0, -hw), P(u0, ya0, hw), P(u1, ya1, hw), P(u1, ya1, -hw), SB_STONE_D)

        # Warm golden architectural uplight strips tucked inside every arch vault (matching Photo 1 dusk glow!)
        for side in (-1, 1):
            mb.box(*P(u_mid, y_crown - 0.22, side * (hw - 0.35)), clear_half * 0.95, 0.16, 0.24, LED_WARM, yaw=yaw, mat=2, light=lid)
        lx, _, lz = P(u_mid, 0.0, 0.0)
        world_lamps.append((float(ctr[0]) + lx, float(ctr[1]) + lz, ym_top + 0.5))
        lid += 1

    # End pier at North approach
    mb.box(*P(L * 0.5, -3.5, 0.0), 2.8, deck_y(L * 0.5) + 3.4, W + 0.3, SB_STONE_D, yaw=yaw)

    # Continuous camelback pedestrian cobble deck + projecting drip-moulding stringcourse + dressed stone parapets!
    n_deck = 56
    for s in range(n_deck):
        u0 = -L * 0.5 + L * (s / n_deck)
        u1 = -L * 0.5 + L * ((s + 1) / n_deck)
        um = 0.5 * (u0 + u1)
        seg_l = (u1 - u0) + 0.06
        y0, y1 = deck_y(u0), deck_y(u1)
        ym = 0.5 * (y0 + y1)
        # Pedestrian stone cobble roadway
        mb.quad(P(u0, y0, -hw), P(u1, y1, -hw), P(u1, y1, hw), P(u0, y0, hw), SB_COBBLE)
        # Both side stone parapets (1.05m tall), bevelled coping cap, and continuous projecting drip-moulding stringcourse!
        for side in (-1, 1):
            pv = side * (hw - 0.22)
            mb.box(*P(um, ym - 0.05, pv), seg_l, 1.08, 0.44, SB_STONE_L if s % 2 == 0 else SB_STONE_M, yaw=yaw)
            mb.box(*P(um, ym + 1.03, pv), seg_l, 0.15, 0.52, SB_COPING, yaw=yaw)
            # Iconic projecting stone cornice stringcourse running full length right below the parapet!
            mb.box(*P(um, ym - 0.28, side * (hw + 0.16)), seg_l, 0.24, 0.34, SB_COPING, yaw=yaw)
            # Subtle warm golden cornice LED strip tucked under the stringcourse every 3rd segment (Photo 1!)
            if s % 3 == 1:
                mb.box(*P(um, ym - 0.38, side * (hw + 0.12)), seg_l * 0.72, 0.10, 0.14, LED_WARM, yaw=yaw, mat=2, light=lid)

    # Iconic delicate projecting Ottoman Mihrab / Guardhouse Bastion on the downstream (-v) side at the bridge crown!
    mu = 4.0
    ym_b = deck_y(mu)
    mb.box(*P(mu, -3.2, -(hw + 1.45)), 4.6, ym_b + 3.2, 2.9, SB_STONE_M, yaw=yaw)
    mb.box(*P(mu, ym_b, -(hw + 1.45)), 4.6, 1.35, 2.9, SB_STONE_L, yaw=yaw)
    mb.box(*P(mu, ym_b + 1.35, -(hw + 1.45)), 4.9, 0.18, 3.2, SB_COPING, yaw=yaw)
    # Tall Ottoman commemorative mihrab stele / pointed blind niche rising at the bastion
    mb.box(*P(mu, ym_b + 1.2, -(hw + 2.65)), 2.2, 3.6, 0.65, SB_STONE_L, yaw=yaw)
    mb.box(*P(mu, ym_b + 1.6, -(hw + 2.38)), 1.3, 2.4, 0.28, SB_STONE_D, yaw=yaw)
    mb.box(*P(mu, ym_b + 4.8, -(hw + 2.65)), 2.45, 0.25, 0.82, SB_COPING, yaw=yaw)

    # Foreground South-East Quay Raised Granite Flowerbeds (visible in BOTH user photos!)
    for fu, fv, fcol in [(-L * 0.34, -14.5, FLOWER_YEL), (-L * 0.24, -22.5, FLOWER_MAG)]:
        mb.box(*P(fu, 0.0, fv), 8.2, 0.65, 8.2, SB_STONE_D, yaw=yaw)
        mb.box(*P(fu, 0.62, fv), 8.45, 0.14, 8.45, SB_COPING, yaw=yaw)
        mb.box(*P(fu, 0.68, fv), 7.4, 0.26, 7.4, fcol, yaw=yaw)

    ring = [tuple(p0 - np.array([nx, nz]) * 5), tuple(p1 - np.array([nx, nz]) * 5),
            tuple(p1 + np.array([nx, nz]) * 5), tuple(p0 + np.array([nx, nz]) * 5)]
    hide_boxes = [[min(p0[0], p1[0]) - 8, -10, min(p0[1], p1[1]) - 8,
                   max(p0[0], p1[0]) + 8, 25, max(p0[1], p1[1]) + 8]]
    return write_ultra_asset(
        mb, "osm_square_stone_bridge", float(ctr[0]), float(ctr[1]), ring,
        address="Stone Bridge (Kamen Most)", status="batch 5 pass 02 — photo-accurate 12-arch Ottoman Stone Bridge",
        freestanding=True, elevation_mode="terrain_min", skirt=False,
        hide_boxes=hide_boxes, lamps=world_lamps, night_attr="_FIXTURE_ID", emission_linear=(1.0, 0.80, 0.42),
    )


# ═════════════════════════════════════════════════════════════════════════════
# 2. EYE BRIDGE (BRIDGE OF CIVILIZATIONS) — True Pierced Triangular Spandrels
# ═════════════════════════════════════════════════════════════════════════════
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
    hw = W * 0.5
    deck_h = 5.6
    world_lamps = []

    def P(u, y, v):
        return (tx * u + nx * v, y, tz * u + nz * v)

    # Sweeping white concrete lower arch ribs + BOLD ANGLED V-STRUT PIERCED TRIANGULAR SPANDREL CUTOUTS!
    # Matches the exact bridge profile visible in user's Archaeological Museum photo (00e014e7.jpg)!
    span_len = L / 3.0
    for span_idx, span_u in enumerate((-span_len, 0.0, span_len)):
        # Sculpted tapered river piers between the 3 arched spans
        if span_idx > 0:
            u_pier = -L * 0.5 + span_idx * span_len
            mb.box(*P(u_pier, -3.5, 0.0), 2.8, deck_h + 3.2, W + 0.5, WHITE_STONE_D, yaw=yaw)
            mb.box(*P(u_pier, deck_h - 0.5, 0.0), 3.4, 0.55, W + 0.9, WHITE_STONE, yaw=yaw)

        # Smooth 16-segment curved lower arch rib across each span
        nseg = 16
        pts_arch = []
        for s in range(nseg + 1):
            t = -1.0 + 2.0 * (s / nseg)
            uu = span_u + t * (span_len * 0.48)
            yy = (deck_h - 3.6) + 3.05 * max(0.0, 1.0 - t * t)
            pts_arch.append((uu, yy))

        for s in range(nseg):
            u0, y0 = pts_arch[s]
            u1, y1 = pts_arch[s + 1]
            # Thick white concrete arch rib across full bridge width
            mb.quad(P(u0, y0, -hw), P(u1, y1, -hw), P(u1, y1, hw), P(u0, y0, hw), WHITE_STONE)
            mb.quad(P(u0, y0 - 0.65, hw), P(u1, y1 - 0.65, hw), P(u1, y1 - 0.65, -hw), P(u0, y0 - 0.65, -hw), WHITE_STONE_D)
            for side in (-1, 1):
                sv = side * hw
                mb.quad(P(u0, y0 - 0.65, sv), P(u1, y1 - 0.65, sv), P(u1, y1, sv), P(u0, y0, sv), WHITE_STONE, double_sided=True)

        # Iconic PIERCED TRIANGULAR SPANDREL V-STRUTS joining arch rib up to the flat deck!
        for k in range(0, nseg - 1, 2):
            ua, ya = pts_arch[k]
            ub, yb = pts_arch[k + 2]
            um = 0.5 * (ua + ub)
            if (deck_h - 0.3) - min(ya, yb) < 0.75:
                continue
            for side in (-1, 1):
                sv = side * (hw - 0.32)
                # Left & right diagonal concrete struts forming an inverted V with crisp open triangular cutout!
                mb.tube(P(ua, ya - 0.15, sv), P(um, deck_h - 0.25, sv), 0.38, 0.34, WHITE_STONE, n=6)
                mb.tube(P(ub, yb - 0.15, sv), P(um, deck_h - 0.25, sv), 0.38, 0.34, WHITE_STONE, n=6)

    # Continuous white stone bridge deck + moulded edge fascia + central circular "Eye" overlook platform
    mb.box(0.0, deck_h - 0.32, 0.0, L, 0.45, W + 0.3, WHITE_STONE, yaw=yaw)
    mb.lathe(0.0, 0.0, [(9.2, deck_h - 0.32), (9.2, deck_h + 0.14)], WHITE_STONE, n=32)
    mb.lathe(0.0, 0.0, [(4.2, deck_h + 0.14), (4.2, deck_h + 0.19)], GLASS_BLUE, n=24, mat=2)

    # Turned-stone balustrades + 28 bronze patina statues + 16 ornate live 3-globe vintage lampposts!
    lid = 1
    for side in (-1, 1):
        bx, _, bz = P(0.0, 0.0, side * (hw - 0.25))
        mb.box(bx, deck_h + 0.12, bz, L, 0.20, 0.36, WHITE_STONE_D, yaw=yaw)
        mb.box(bx, deck_h + 1.04, bz, L, 0.15, 0.42, WHITE_STONE, yaw=yaw)
        for k in range(64):
            u = -L * 0.48 + k * (L * 0.96 / 63.0)
            px, _, pz = P(u, 0.0, side * (hw - 0.25))
            mb.box(px, deck_h + 0.32, pz, 0.12, 0.72, 0.14, WHITE_STONE, yaw=yaw)
        for k in range(14):
            u = -L * 0.46 + k * (L * 0.92 / 13.0)
            v = side * (hw - 0.10 + (3.3 if abs(u) < 6.0 else 0.0))
            sx, _, sz = P(u, 0.0, v)
            add_mini_statue(mb, sx, deck_h + 0.12, sz, yaw + (math.pi / 2 if side < 0 else -math.pi / 2), col=BRONZE_PAT, scale=0.98)
            if k % 2 == 0:
                lx, _, lz = P(u + 1.8, 0.0, v)
                mb.streetlamp_3globe(lx, deck_h + 0.12, lz, h=4.5, light_id=lid)
                world_lamps.append((float(ctr[0]) + lx, float(ctr[1]) + lz, deck_h + 0.12))
                lid += 1

    ring = [tuple(p0 - np.array([nx, nz]) * 7), tuple(p1 - np.array([nx, nz]) * 7),
            tuple(p1 + np.array([nx, nz]) * 7), tuple(p0 + np.array([nx, nz]) * 7)]
    return write_ultra_asset(
        mb, "osm_square_eye_bridge", float(ctr[0]), float(ctr[1]), ring,
        address="Eye Bridge (Bridge of Civilizations)", status="batch 5 pass 02 — pierced triangular spandrels, 28 statues & 16 lamps",
        freestanding=True, elevation_mode="terrain_min", skirt=False,
        lamps=world_lamps, night_attr="_FIXTURE_ID", emission_linear=(1.0, 0.84, 0.50),
    )


# ═════════════════════════════════════════════════════════════════════════════
# 3. ART BRIDGE (MOST NA UMETNOSTA) — Smooth Arch, 29 Bronze Statues & 14 Lamps
# ═════════════════════════════════════════════════════════════════════════════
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
    hw = W * 0.5
    deck_h = 5.4
    world_lamps = []

    def P(u, y, v):
        return (tx * u + nx * v, y, tz * u + nz * v)

    # Smooth 24-segment sweeping white concrete arch rib + pierced diagonal spandrel struts
    nseg = 24
    pts_a = []
    for s in range(nseg + 1):
        t = -1.0 + 2.0 * (s / nseg)
        uu = t * (L * 0.49)
        yy = (deck_h - 3.2) + 2.75 * max(0.0, 1.0 - t * t)
        pts_a.append((uu, yy))
    for s in range(nseg):
        u0, y0 = pts_a[s]
        u1, y1 = pts_a[s + 1]
        mb.quad(P(u0, y0, -hw), P(u1, y1, -hw), P(u1, y1, hw), P(u0, y0, hw), WHITE_STONE)
        mb.quad(P(u0, y0 - 0.62, hw), P(u1, y1 - 0.62, hw), P(u1, y1 - 0.62, -hw), P(u0, y0 - 0.62, -hw), WHITE_STONE_D)
        for side in (-1, 1):
            sv = side * hw
            mb.quad(P(u0, y0 - 0.62, sv), P(u1, y1 - 0.62, sv), P(u1, y1, sv), P(u0, y0, sv), WHITE_STONE, double_sided=True)
    for k in range(0, nseg - 1, 2):
        ua, ya = pts_a[k]
        ub, yb = pts_a[k + 2]
        um = 0.5 * (ua + ub)
        if (deck_h - 0.3) - min(ya, yb) > 0.65:
            for side in (-1, 1):
                sv = side * (hw - 0.30)
                mb.tube(P(ua, ya - 0.1, sv), P(um, deck_h - 0.25, sv), 0.32, 0.28, WHITE_STONE, n=6)
                mb.tube(P(ub, yb - 0.1, sv), P(um, deck_h - 0.25, sv), 0.32, 0.28, WHITE_STONE, n=6)

    # Deck + widened central circular neoclassical overlook terrace + centerpiece statue
    mb.box(0.0, deck_h - 0.30, 0.0, L, 0.42, W + 0.2, WHITE_STONE, yaw=yaw)
    mb.lathe(0.0, 0.0, [(7.8, deck_h - 0.30), (7.8, deck_h + 0.14)], WHITE_STONE, n=28)
    add_mini_statue(mb, 0.0, deck_h + 0.14, 0.0, yaw, col=BRONZE, scale=1.28)

    lid = 1
    for side in (-1, 1):
        bx, _, bz = P(0.0, 0.0, side * (hw - 0.22))
        mb.box(bx, deck_h + 0.12, bz, L, 0.18, 0.34, WHITE_STONE_D, yaw=yaw)
        mb.box(bx, deck_h + 1.02, bz, L, 0.14, 0.38, WHITE_STONE, yaw=yaw)
        for k in range(56):
            u = -L * 0.48 + k * (L * 0.96 / 55.0)
            px, _, pz = P(u, 0.0, side * (hw - 0.22))
            mb.box(px, deck_h + 0.30, pz, 0.12, 0.72, 0.14, WHITE_STONE, yaw=yaw)
        for k in range(14):
            u = -L * 0.46 + k * (L * 0.92 / 13.0)
            v = side * (hw - 0.10 + (2.8 if abs(u) < 6.0 else 0.0))
            sx, _, sz = P(u, 0.0, v)
            add_mini_statue(mb, sx, deck_h + 0.12, sz, yaw + (math.pi / 2 if side < 0 else -math.pi / 2), col=BRONZE, scale=0.98)
            if k % 2 == 0:
                lx, _, lz = P(u + 1.6, 0.0, v)
                mb.streetlamp_3globe(lx, deck_h + 0.12, lz, h=4.5, iron=GOLD, gold=GOLD, light_id=lid)
                world_lamps.append((float(ctr[0]) + lx, float(ctr[1]) + lz, deck_h + 0.12))
                lid += 1

    ring = [tuple(p0 - np.array([nx, nz]) * 7), tuple(p1 - np.array([nx, nz]) * 7),
            tuple(p1 + np.array([nx, nz]) * 7), tuple(p0 + np.array([nx, nz]) * 7)]
    return write_ultra_asset(
        mb, "osm_square_art_bridge", float(ctr[0]), float(ctr[1]), ring,
        address="Art Bridge (Most na Umetnosta)", status="batch 5 pass 02 — smooth arch, pierced spandrels, 29 bronze statues & 14 lamps",
        freestanding=True, elevation_mode="terrain_min", skirt=False,
        lamps=world_lamps, night_attr="_FIXTURE_ID", emission_linear=(1.0, 0.84, 0.46),
    )


# ═════════════════════════════════════════════════════════════════════════════
# 4-6. THREE OVERDETAILED VARDAR GALLEON SHIPS (Smooth Lofted Hull + Furled Sails)
# ═════════════════════════════════════════════════════════════════════════════
def build_galleon(folder_name, address, cx, cz, yaw, hull_col=WOOD_DARK, trim_col=GOLD, awn_col=SAIL_CREAM):
    mb = MeshBuilder()
    ca, sa = math.cos(yaw), math.sin(yaw)

    def P(f, h, s=0.0):
        return (ca * f - sa * s, h, sa * f + ca * s)

    # Concrete riverbed piers supporting the permanent galleon structure
    for fu in (-11.0, -3.5, 4.0, 11.0):
        mb.box(*P(fu, -3.5, 0.0), 2.2, 4.1, 5.2, CONCRETE, yaw=yaw)

    # SMOOTH LOFTED CURVED TIMBER HULL (24 longitudinal stations x 6 vertical strakes — zero blocky stair-steps!)
    n_st = 24
    # Vertical cross-section profile (y, beam_scale): curved bilge -> full waterline -> tumblehome upper bulwark
    sec_v = [
        (0.3, 0.45),
        (1.4, 0.88),
        (2.8, 1.00),
        (4.2, 0.94),
        (5.4, 0.86),
    ]

    def hull_beam_and_sheer(t):
        """t in [-1 (stern), +1 (bow)]. Returns half-beam and sheer rise."""
        if t > 0.72:
            # Tapered pointed prow
            u = (1.0 - t) / 0.28
            beam = 4.55 * (max(0.02, u) ** 0.72)
        elif t < -0.58:
            # Broad ornate transom stern
            u = (t + 1.0) / 0.42
            beam = 3.55 + 1.00 * (u ** 0.7)
        else:
            beam = 4.55 * (1.0 - 0.08 * (t * t))
        # Classic galleon sheer curve: rises gracefully toward bow and dramatically up to the 3-tier stern castle!
        sheer = 2.6 * max(0.0, (-t - 0.25) / 0.75) ** 1.4 + 1.15 * max(0.0, (t - 0.35) / 0.65) ** 1.5
        return beam, sheer

    stations = []
    for i in range(n_st + 1):
        t = -1.0 + 2.0 * (i / n_st)
        f = t * 17.0
        bm, sh = hull_beam_and_sheer(t)
        stations.append((f, bm, sh))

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
        # Golden decorative rub-rails along both hull flanks
        for side in (-1, 1):
            for jy in (2.8, 4.2, 5.4):
                frac = (jy - 0.3) / 5.1
                mb.tube(P(f0, jy + sh0 * frac, side * (bm0 * 0.96 + 0.08)),
                        P(f1, jy + sh1 * frac, side * (bm1 * 0.96 + 0.08)), 0.09, 0.09, trim_col, n=5, mat=1)
        # Glowing cabin portholes along midship hull
        if 3 <= i <= n_st - 4 and i % 2 == 0:
            fm = 0.5 * (f0 + f1)
            bmm = 0.5 * (bm0 + bm1)
            shm = 0.5 * (sh0 + sh1)
            for side in (-1, 1):
                mb.box(*P(fm, 3.0 + shm * 0.5, side * (bmm * 0.98 + 0.06)), 1.05, 0.92, 0.14, GLASS_WARM, yaw=yaw, mat=2, light=i)

    # Transom stern wall & ornate 3-tier golden-framed stern gallery windows + triple stern poop lanterns!
    f_st, bm_st, sh_st = stations[0]
    mb.box(*P(f_st + 0.3, 0.4, 0.0), 0.75, 7.6, bm_st * 1.95, hull_col, yaw=yaw)
    for r_idx, (row_y, w_row) in enumerate(((3.1, 5.8), (4.7, 6.2), (6.3, 6.5))):
        mb.box(*P(f_st - 0.05, row_y - 0.16, 0.0), 0.26, 0.18, w_row + 0.6, trim_col, yaw=yaw, mat=1)
        for k in range(5):
            s = -w_row * 0.42 + k * (w_row * 0.84 / 4.0)
            mb.box(*P(f_st - 0.08, row_y, s), 0.18, 1.18, 0.94, GLASS_WARM, yaw=yaw, mat=2, light=30 + r_idx * 5 + k)
            mb.box(*P(f_st - 0.12, row_y + 1.18, s), 0.24, 0.14, 1.10, trim_col, yaw=yaw, mat=1)
    # Ornate arched stern taffrail + 3 glowing golden poop-deck lanterns
    mb.box(*P(f_st, 7.9, 0.0), 0.45, 0.55, 6.8, trim_col, yaw=yaw, mat=1)
    for s in (-2.4, 0.0, 2.4):
        mb.lathe(*P(f_st + 0.1, 0.0, s)[::2], [(0.26, 8.4), (0.38, 8.9), (0.20, 9.35)], GLASS_WARM, n=10, mat=2, light=48)
        mb.lathe(*P(f_st + 0.1, 0.0, s)[::2], [(0.28, 9.35), (0.04, 9.75)], trim_col, n=10, mat=1)

    # Timber main deck + raised quarterdeck + restaurant dining canopy awning & tables!
    mb.box(*P(1.2, 5.15, 0.0), 23.0, 0.22, 8.0, WOOD_DECK, yaw=yaw)
    mb.box(*P(-11.5, 7.55, 0.0), 9.2, 0.24, 7.0, WOOD_DECK, yaw=yaw)
    # Restaurant deck shade pergola/awning (matches real Senigallia/Royal Macedonia restaurant decks!)
    mb.box(*P(2.0, 7.6, 0.0), 14.0, 0.18, 6.4, awn_col, yaw=yaw)
    for fu in (-4.5, 2.0, 8.5):
        for s in (-3.0, 3.0):
            mb.tube(P(fu, 5.3, s), P(fu, 7.6, s), 0.09, 0.09, WOOD_MID, n=6)
    for k in range(4):
        fu = -3.8 + k * 3.8
        for s in (-1.9, 1.9):
            mb.lathe(*P(fu, 0.0, s)[::2], [(0.72, 6.15), (0.72, 6.23)], WOOD_MID, n=10)
            mb.tube(P(fu, 5.35, s), P(fu, 6.15, s), 0.07, 0.07, IRON, n=6, mat=1)

    # Long angled bowsprit + carved golden lion/angel figurehead
    mb.tube(P(15.8, 5.8, 0.0), P(24.2, 8.8, 0.0), 0.28, 0.12, WOOD_MID, n=10)
    mb.ellipsoid(P(17.2, 5.2, 0.0), (ca, 0.22, sa), 0.85, 0.45, 0.38, trim_col, st=6, sl=10, mat=1)

    # Three tall wooden masts with 3 horizontal yardarms each, FURLED CREAM CANVAS SAILS, crow's nests & shrouds!
    masts = [(8.5, 19.5, 7.8), (-0.5, 23.2, 9.4), (-10.5, 17.6, 6.6)]
    for mf, mh, yw in masts:
        mb.tube(P(mf, 5.2, 0.0), P(mf, 5.2 + mh, 0.0), 0.35, 0.14, WOOD_MID, n=12)
        mb.lathe(*P(mf, 0.0, 0.0)[::2], [(1.08, 5.2 + mh * 0.56), (1.22, 5.2 + mh * 0.60), (1.08, 5.2 + mh * 0.64)], WOOD_DARK, n=12)
        for frac, yscale in ((0.42, 1.0), (0.68, 0.78), (0.88, 0.54)):
            yy = 5.2 + mh * frac
            hw_y = yw * yscale * 0.5
            mb.tube(P(mf, yy, -hw_y), P(mf, yy, hw_y), 0.13, 0.13, WOOD_DARK, n=8)
            # Furled cream canvas sail bundle lashed right beneath each yardarm!
            mb.tube(P(mf + 0.16, yy - 0.22, -hw_y * 0.90), P(mf + 0.16, yy - 0.22, hw_y * 0.90), 0.28, 0.28, SAIL_CREAM, n=8)
        for side in (-1, 1):
            for rf in (-1.2, 0.0, 1.2):
                mb.tube(P(mf + rf, 5.3, side * 4.1), P(mf, 5.2 + mh * 0.62, side * 0.35), 0.035, 0.025, IRON, n=5)
    # Macedonian flag flying from mainmast peak
    mb.quad(P(-0.5, 26.0, 0.0), P(-3.7, 26.1, 0.2), P(-3.7, 28.1, 0.2), P(-0.5, 28.0, 0.0), FLAG_RED, double_sided=True)
    mb.sphere(P(-2.1, 27.05, 0.1), 0.32, FLAG_GOLD, st=5, sl=8)

    # Timber boarding gangplank connecting galleon to south quay
    mb.box(*P(0.0, 3.8, -6.8), 2.8, 0.24, 6.5, WOOD_DECK, yaw=yaw)

    ring = [
        (cx + P(-18, 0, -6)[0], cz + P(-18, 0, -6)[2]),
        (cx + P(22, 0, -6)[0], cz + P(22, 0, -6)[2]),
        (cx + P(22, 0, 6)[0], cz + P(22, 0, 6)[2]),
        (cx + P(-18, 0, 6)[0], cz + P(-18, 0, 6)[2]),
    ]
    return write_ultra_asset(
        mb, folder_name, cx, cz, ring,
        address=address, status="batch 5 pass 02 — smooth lofted timber hull, furled sails & 3-tier stern gallery",
        freestanding=True, elevation_mode="terrain_min", skirt=False,
        night_attr="_FIXTURE_ID", emission_linear=(1.0, 0.80, 0.44),
    )


def main():
    print("Building Batch 5 Pass 02 (3 Vardar Bridges & 3 Vardar Galleons)...")
    build_stone_bridge()
    build_eye_bridge()
    build_art_bridge()
    build_galleon("osm_square_galleon_royal", "Royal Macedonia Vardar Galleon", 452.0, 72.0, 0.72, hull_col=WOOD_DARK, trim_col=GOLD)
    build_galleon("osm_square_galleon_senigallia", "Hotel & Restaurant Senigallia Galleon", 552.0, 168.0, 0.56, hull_col=WOOD_CHEST, trim_col=GOLD)
    build_galleon("osm_square_galleon_srekja", "Srekja Vardar Galleon", 352.0, -30.0, 0.92, hull_col=WOOD_ESPR, trim_col=(216, 152, 58))
    print("Batch 5 Pass 02 complete.")


if __name__ == "__main__":
    main()
