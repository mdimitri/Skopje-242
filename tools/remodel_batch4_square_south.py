"""Batch 4 Pass 02 — Bespoke Photo-Accurate Remodel of 6 Macedonia Square & Ulica Makedonija Landmarks:
  1. osm_1370697124_Pelister             - Hotel & Cafe Pelister: warm salmon-ochre/cream 5-story neoclassical-eclectic palace right on Macedonia Square, dark green-and-cream cafe awning & glazed winter-garden terrace, ornate window pediments & wrought-iron balconies, terracotta pitched hipped roof with dormers & golden rooftop "PELISTER" sign
  2. osm_28212898_City_Gallery           - Former NAMA / City Gallery: 3-story smooth grey-beige curved retail podium with giant blue-grey retail curtain walls, ground-floor shopfront strip, vertical black-and-white glowing "CITY GALLERY" corner sign, 3 recessed cream-stone office stories with rhythmic narrow punched windows, and 2 steel-truss rooftop billboards
  3. osm_1366550563_EVN_Macedonia        - EVN Macedonia HQ on Macedonia Square: sleek 10-story blue-grey reflective glass-and-silver-aluminum curtain-wall tower, glazed corporate ground lobby with cantilevered canopy, and iconic giant rooftop red neon "EVN" + starburst truss sign
  4. osm_176051871_Mother_Teresa         - Memorial House of Mother Teresa: pale cool-silver-grey 2-story stone base with arched windows & Macedonian/EU flags, cantilevered sculptural pavilion clad in 3D white dove bas-relief tiles with circular golden-mirror porthole & sphere-capital columns, luminous turquoise-green upper glass chapel cube with monumental central illuminated CROSS, glass pyramid skylight & curved circular steel crown
  5. osm_1551877723_St_Constantine_Helena - Church of Saints Constantine & Helena: pale warm carved travertine cross-in-square Byzantine cathedral with recessed blind semicircular arches & circular stone rosettes, 5 gleaming bright-gold scalloped domes on arched drums crowned with golden Orthodox crosses, and towering travertine bell tower with arched belfry & golden cupola
  6. osm_32688908_ARM_House              - Army Hall (Dom na ARM): 1960s Yugoslav Modernist white-marble & limestone civic palace with ceremonial stone terrace steps, monumental double-height white-marble colonnaded loggia along Ulica Makedonija, recessed dark-bronze glazed foyer, horizontal ribbon windows with brise-soleil fins, cantilevered roof slab cornice & rear auditorium flytower
"""
import math
from pathlib import Path
import sys

import numpy as np
from shapely.geometry import Point, Polygon

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from square_kit import MeshBuilder, write_ultra_asset  # noqa: E402
from build_square_wave2 import (  # noqa: E402
    load_osm_rings, local_ring, add_overdetailed_facade,
    CREAM, CREAM_W, CREAM_D, STONE_L, STONE_M, GLASS_BLUE, GLASS_DARK,
    GLASS_WARM, MULLION_W, IRON, GOLD, ROOF_SLATE,
)

# ── Palette tuned directly from real Skopje photos ───────────────────────────
PELISTER_OCHRE = (218, 174, 134)   # Warm salmon-ochre/peach Hotel Pelister facade
PELISTER_TRIM = (238, 232, 220)    # Crisp cream neoclassical cornices & pediments
PELISTER_ROOF = (158, 72, 52)      # Terracotta clay-tile hipped roof
AWN_GREEN = (32, 74, 52)           # Classic dark-green Cafe Pelister awning
GALLERY_STONE = (188, 184, 174)    # Smooth grey-beige lower NAMA/City Gallery podium
GALLERY_UPPER = (224, 218, 204)    # Warm cream recessed upper office stories
GALLERY_GLASS = (118, 146, 162)    # Reflective retail curtain-wall glazing
EVN_GLASS = (58, 88, 110)          # Sleek blue-grey corporate curtain-wall glass
EVN_ALU = (176, 184, 192)          # Crisp silver-aluminum grid mullions/spandrels
EVN_RED = (214, 34, 38)            # Iconic glowing red EVN rooftop sign & starburst
MT_SILVER = (178, 184, 192)        # Cool pale silver-grey Mother Teresa stone base
MT_DOVE = (224, 228, 234)          # Raised 3D white-silver dove bas-relief tiles
MT_TURQ = (84, 142, 138)           # Luminous turquoise/sea-green upper chapel glass
MT_GOLD = (218, 184, 72)           # Golden mirror porthole & trim accents
TRAV_LIGHT = (220, 212, 196)       # Pale warm carved travertine (St. Constantine & Helena)
TRAV_DARK = (176, 168, 152)        # Recessed travertine arch niches & carved grooves
CHURCH_GOLD = (232, 184, 34)       # Gleaming bright-gold domes & scalloped roof eaves
ARM_MARBLE = (230, 228, 222)       # Bright white Yugoslav Modernist marble (ARM House)
ARM_STONE = (196, 192, 184)        # Limestone podium & terrace steps
DARK_FRAME = (38, 42, 48)
FLAG_RED = (206, 36, 36)
FLAG_BLUE = (34, 68, 148)


class WinSeq:
    def __init__(self, start=1):
        self.v = start

    def __call__(self):
        out = self.v
        self.v += 1
        return out


def _site_ring(rings, osm_id):
    ring = rings[osm_id]
    cx, cz, pts = local_ring(ring)
    return cx, cz, ring, pts


def _mrr_frame(pts):
    poly = Polygon(pts)
    mrr = list(poly.minimum_rotated_rectangle.exterior.coords)[:4]
    edges = sorted(
        [(math.hypot(mrr[(i + 1) % 4][0] - mrr[i][0], mrr[(i + 1) % 4][1] - mrr[i][1]),
          math.atan2(mrr[(i + 1) % 4][1] - mrr[i][1], mrr[(i + 1) % 4][0] - mrr[i][0]))
         for i in range(4)],
        reverse=True,
    )
    L, yaw = edges[0]
    W = edges[2][0]
    mx = sum(p[0] for p in mrr) / 4.0
    mz = sum(p[1] for p in mrr) / 4.0
    return mx, mz, yaw, L, W, poly


def _outward_normal(poly, x0, z0, x1, z1):
    dx, dz = x1 - x0, z1 - z0
    elen = math.hypot(dx, dz)
    if elen < 1e-6:
        return 0.0, 1.0, 0.0
    tx, tz = dx / elen, dz / elen
    nx, nz = tz, -tx
    midx, midz = 0.5 * (x0 + x1), 0.5 * (z0 + z1)
    if poly.contains(Point(midx + nx * 0.5, midz + nz * 0.5)):
        nx, nz = -nx, -nz
    return nx, nz, elen


# ═════════════════════════════════════════════════════════════════════════════
# 1. HOTEL & CAFÉ PELISTER — Warm Salmon-Ochre Neoclassical Palace on Square
# ═════════════════════════════════════════════════════════════════════════════
def build_pelister(rings):
    stem = "osm_1370697124_Pelister"
    wcx, wcz, ring, pts = _site_ring(rings, 1370697124)
    mb = MeshBuilder()
    mx, mz, yaw, L, W, poly = _mrr_frame(pts)

    # Rich 4-story neoclassical facade + rusticated ground floor + pediments & balconies
    total_h, lid = add_overdetailed_facade(
        mb, pts, floors=4, floor_h=3.6, ground_h=4.6,
        wall_col=PELISTER_OCHRE, trim_col=PELISTER_TRIM, glass_col=GLASS_DARK,
        bay_w=3.0, pilasters=True, arched_ground=True, rusticated_ground=True,
        pediments=True, balustrade=True, urns=False, cornice_h=0.68, roof_hvac=False,
    )
    next_win = WinSeq(lid + 2)

    # Pitched terracotta clay-tile hipped roof + attic dormers along the principal axis
    ux, uz = math.cos(yaw), math.sin(yaw)
    vx, vz = -uz, ux
    # Ensure +v points toward Macedonia Square (North-East: +X, -Z)
    if vx * 0.7 + vz * (-0.7) < 0:
        vx, vz = -vx, -vz
        ux, uz = -ux, -uz
        yaw += math.pi

    def P(u, y, v):
        return (mx + ux * u + vx * v, y, mz + uz * u + vz * v)

    hl, hw = L * 0.48, W * 0.47
    rl = L * 0.30
    y0, y_ridge = total_h - 0.1, total_h + 3.6
    c0, c1, c2, c3 = P(-hl, y0, -hw), P(hl, y0, -hw), P(hl, y0, hw), P(-hl, y0, hw)
    r0, r1 = P(-rl, y_ridge, 0.0), P(rl, y_ridge, 0.0)
    mb.quad(c0, c1, r1, r0, PELISTER_ROOF)
    mb.quad(c2, c3, r0, r1, PELISTER_ROOF)
    mb.tri(c1, c2, r1, (142, 62, 44))
    mb.tri(c3, c0, r0, (142, 62, 44))
    mb.tube(r0, r1, 0.16, 0.16, PELISTER_TRIM, n=6)

    # Dormer windows along the front roof slope + wrought-iron balconies on floors 2-3
    for u in np.linspace(-hl * 0.65, hl * 0.65, 5):
        mb.box(*P(float(u), y0 + 0.2, hw * 0.56), 2.1, 1.9, 2.2, PELISTER_TRIM, yaw=yaw)
        wid = next_win()
        mb.box(*P(float(u), y0 + 0.45, hw * 0.56 + 1.12), 1.35, 1.35, 0.16, GLASS_WARM, yaw=yaw, light=wid, mat=2)
        mb.box(*P(float(u), y0 + 2.1, hw * 0.56), 2.4, 0.26, 2.5, PELISTER_ROOF, yaw=yaw)

    # Iconic ground-floor Café Pelister glazed winter-garden terrace & dark-green striped awning facing the square!
    terrace_v = hw + 2.3
    mb.box(*P(0.0, 0.0, terrace_v), L * 0.88, 0.22, 4.4, STONE_L, yaw=yaw)
    mb.box(*P(0.0, 3.25, terrace_v), L * 0.90, 0.34, 4.7, AWN_GREEN, yaw=yaw)
    # Cream scalloped awning trim stripe + glowing café terrace glass
    mb.box(*P(0.0, 3.02, terrace_v + 2.32), L * 0.90, 0.24, 0.16, PELISTER_TRIM, yaw=yaw)
    for k in range(8):
        u = -L * 0.39 + k * (L * 0.78 / 7.0)
        mb.box(*P(u, 0.22, terrace_v + 2.15), 0.14, 3.0, 0.14, IRON, yaw=yaw, mat=1)
        if k < 7:
            wid = next_win()
            mb.box(*P(u + L * 0.39 / 7.0, 0.35, terrace_v + 2.05), L * 0.78 / 7.0 - 0.25, 2.6, 0.14, GLASS_WARM, yaw=yaw, light=wid, mat=2)

    # Rooftop golden "PELISTER" hotel crest sign facing Macedonia Square
    for k in range(8):
        u = -5.6 + k * 1.6
        mb.box(*P(u, total_h + 0.65, hw - 0.25), 0.95, 1.25, 0.22, GOLD, yaw=yaw, mat=1, light=next_win())

    return write_ultra_asset(
        mb, stem, wcx, wcz, ring,
        address="Hotel & Cafe Pelister",
        status="batch 4 pass 02 — bespoke salmon-ochre Pelister Palace with green cafe terrace",
        freestanding=False, night_attr="_WINDOW_ID", emission_linear=(1.0, 0.84, 0.56),
    )


# ═════════════════════════════════════════════════════════════════════════════
# 2. CITY GALLERY / FORMER NAMA — Curved Retail Podium + Recessed Office Block
# ═════════════════════════════════════════════════════════════════════════════
def build_city_gallery(rings):
    stem = "osm_28212898_City_Gallery"
    wcx, wcz, ring, pts = _site_ring(rings, 28212898)
    mb = MeshBuilder()
    next_win = WinSeq()
    mx, mz, yaw, L, W, poly = _mrr_frame(pts)

    # 1) Lower 3-story smooth grey-beige curved retail podium following exact 42-point OSM footprint (y=0..12.8m)
    mb.prism(pts, -2.5, 0.3, DARK_FRAME)
    mb.prism(pts, 0.3, 12.6, GALLERY_STONE)
    mb.prism(pts, 12.6, 13.1, STONE_M)

    # 2) Upper 3 recessed cream-ivory office stories (set back 3.2m from podium edge, y=13.1..23.2m, matching 0f6cd2ca!)
    poly_up = poly.buffer(-3.2, join_style=2)
    if poly_up.geom_type == "MultiPolygon":
        poly_up = max(poly_up.geoms, key=lambda g: g.area)
    pts_up = list(poly_up.exterior.coords)[:-1] if not poly_up.is_empty else pts
    mb.prism(pts_up, 13.0, 23.0, GALLERY_UPPER)
    mb.prism(pts_up, 23.0, 23.5, DARK_FRAME)

    # 3) Articulate lower retail podium: ground-floor glazed shopfronts + giant 2-story blue-grey retail curtain walls!
    n_pts = len(pts)
    corner_placed = False
    for i in range(n_pts):
        x0, z0 = pts[i]
        x1, z1 = pts[(i + 1) % n_pts]
        nx, nz, elen = _outward_normal(poly, x0, z0, x1, z1)
        if elen < 2.2:
            continue
        eyaw = math.atan2(z1 - z0, x1 - x0)
        midx, midz = 0.5 * (x0 + x1), 0.5 * (z0 + z1)

        # Ground-floor dark horizontal retail sign fascia (y=3.5..4.1m) + glazed storefront
        mb.box(midx + nx * 0.14, 3.55, midz + nz * 0.14, elen, 0.62, 0.24, DARK_FRAME, yaw=eyaw)
        nb = max(1, int(round(elen / 4.2)))
        bw = elen / nb
        for b in range(nb):
            bx = x0 + (x1 - x0) * ((b + 0.5) / nb)
            bz = z0 + (z1 - z0) * ((b + 0.5) / nb)
            wid_g = next_win()
            mb.box(bx + nx * 0.08, 0.4, bz + nz * 0.08, bw * 0.86, 3.05, 0.18, GLASS_WARM, yaw=eyaw, light=wid_g, mat=2)
            # Giant 2-story retail curtain-wall bays on floors 2-3 (y=4.5..11.8m)
            for fl_y in (4.6, 8.2):
                wid_r = next_win()
                mb.box(bx + nx * 0.10, fl_y, bz + nz * 0.10, bw * 0.88, 3.35, 0.18, GALLERY_GLASS, yaw=eyaw, light=wid_r, mat=2)
            # Vertical aluminum mullion
            mxp = x0 + (x1 - x0) * (b / nb) + nx * 0.14
            mzp = z0 + (z1 - z0) * (b / nb) + nz * 0.14
            mb.box(mxp, 4.5, mzp, 0.18, 7.4, 0.22, EVN_ALU, yaw=eyaw, mat=1)

        # Iconic vertical black-and-white glowing "CITY GALLERY" corner tower sign on the prominent NW square corner!
        if (not corner_placed) and (x0 < -5.0 and z0 < 5.0):
            corner_placed = True
            mb.box(x0 + nx * 0.55, 3.8, z0 + nz * 0.55, 1.75, 10.6, 1.75, DARK_FRAME, yaw=eyaw)
            for k in range(11):
                wid_s = next_win()
                mb.box(x0 + nx * 0.55, 4.1 + k * 0.90, z0 + nz * 0.55, 1.88, 0.52, 1.88, CREAM_W, yaw=eyaw, light=wid_s, mat=2)

    # 4) Articulate upper 3 recessed office floors with dense rhythmic narrow vertical punched windows (exact 0f6cd2ca look!)
    n_up = len(pts_up)
    for i in range(n_up):
        x0, z0 = pts_up[i]
        x1, z1 = pts_up[(i + 1) % n_up]
        nx, nz, elen = _outward_normal(poly_up, x0, z0, x1, z1)
        if elen < 2.2:
            continue
        eyaw = math.atan2(z1 - z0, x1 - x0)
        nb = max(1, int(round(elen / 2.2)))
        for b in range(nb):
            bx = x0 + (x1 - x0) * ((b + 0.5) / nb)
            bz = z0 + (z1 - z0) * ((b + 0.5) / nb)
            for fl_y in (13.8, 17.0, 20.1):
                wid_u = next_win()
                mb.box(bx + nx * 0.10, fl_y, bz + nz * 0.10, 1.15, 2.05, 0.20, GLASS_DARK, yaw=eyaw, light=wid_u, mat=2)

    # 5) Two iconic steel-truss rooftop billboards (matching 0f6cd2ca!)
    ux, uz = math.cos(yaw), math.sin(yaw)
    vx, vz = -uz, ux
    for u_off, v_off, byaw, bcol in [(-14.0, -6.0, yaw, (230, 234, 240)), (8.0, 2.0, yaw + 0.45, (44, 134, 96))]:
        bx = mx + ux * u_off + vx * v_off
        bz = mz + uz * u_off + vz * v_off
        for sx in (-5.5, 0.0, 5.5):
            mb.tube((bx + math.cos(byaw) * sx, 23.2, bz + math.sin(byaw) * sx),
                    (bx + math.cos(byaw) * sx, 29.8, bz + math.sin(byaw) * sx), 0.16, 0.14, EVN_ALU, n=6, mat=1)
        mb.box(bx, 24.4, bz, 13.5, 5.8, 0.36, DARK_FRAME, yaw=byaw)
        mb.box(bx, 24.7, bz, 12.8, 5.2, 0.44, bcol, yaw=byaw, light=next_win(), mat=2)

    return write_ultra_asset(
        mb, stem, wcx, wcz, ring,
        address="City Gallery (Former NAMA)",
        status="batch 4 pass 02 — bespoke curved NAMA/City Gallery with vertical sign & rooftop billboards",
        freestanding=False, night_attr="_WINDOW_ID", emission_linear=(1.0, 0.90, 0.72),
    )


# ═════════════════════════════════════════════════════════════════════════════
# 3. EVN MACEDONIA HQ — 10-Story Glass Curtain-Wall Tower + Red EVN Rooftop Sign
# ═════════════════════════════════════════════════════════════════════════════
def build_evn_macedonia(rings):
    stem = "osm_1366550563_EVN_Macedonia"
    wcx, wcz, ring, pts = _site_ring(rings, 1366550563)
    mb = MeshBuilder()
    next_win = WinSeq()
    mx, mz, yaw, L, W, poly = _mrr_frame(pts)

    n_floors = 10
    fl_h = 3.35
    gnd_h = 4.4
    tot_h = gnd_h + (n_floors - 1) * fl_h  # ~34.5m

    # Structural core + silver aluminum crown cornice
    mb.prism(pts, -2.5, 0.3, DARK_FRAME)
    mb.prism(pts, 0.3, tot_h, EVN_GLASS)
    mb.prism(pts, tot_h, tot_h + 0.95, EVN_ALU)
    mb.prism(pts, tot_h + 0.95, tot_h + 1.25, DARK_FRAME)

    # Crisp 10-story silver-aluminum curtain-wall grid on ALL 4 facades (exact 0f6cd2ca look!)
    n_pts = len(pts)
    for i in range(n_pts):
        x0, z0 = pts[i]
        x1, z1 = pts[(i + 1) % n_pts]
        nx, nz, elen = _outward_normal(poly, x0, z0, x1, z1)
        if elen < 2.0:
            continue
        eyaw = math.atan2(z1 - z0, x1 - x0)
        midx, midz = 0.5 * (x0 + x1), 0.5 * (z0 + z1)

        # Horizontal silver-aluminum floor spandrel bands
        for fl in range(n_floors):
            yf = 0.3 if fl == 0 else (gnd_h + (fl - 1) * fl_h)
            mb.box(midx + nx * 0.14, yf, midz + nz * 0.14, elen + 0.18, 0.58, 0.22, EVN_ALU, yaw=eyaw, mat=1)

        # Vertical mullions + illuminated blue-grey curtain-wall glass bays
        nb = max(2, int(round(elen / 2.4)))
        bw = elen / nb
        for b in range(nb):
            bx = x0 + (x1 - x0) * ((b + 0.5) / nb)
            bz = z0 + (z1 - z0) * ((b + 0.5) / nb)
            mxp = x0 + (x1 - x0) * (b / nb) + nx * 0.16
            mzp = z0 + (z1 - z0) * (b / nb) + nz * 0.16
            mb.box(mxp, 0.3, mzp, 0.16, tot_h, 0.24, EVN_ALU, yaw=eyaw, mat=1)
            for fl in range(n_floors):
                yf = 0.9 if fl == 0 else (gnd_h + (fl - 1) * fl_h + 0.60)
                yh = (gnd_h - 0.95) if fl == 0 else (fl_h - 0.65)
                wid = next_win()
                mb.box(bx + nx * 0.10, yf, bz + nz * 0.10, bw * 0.88, yh, 0.14, EVN_GLASS, yaw=eyaw, light=wid, mat=2)

        # Cantilevered corporate entrance canopy on the main long square-facing facade
        if elen > 25.0 and nx < 0.2:
            mb.box(midx + nx * 2.2, 4.1, midz + nz * 2.2, 11.0, 0.42, 4.2, DARK_FRAME, yaw=eyaw)
            mb.box(midx + nx * 2.2, 4.45, midz + nz * 2.2, 10.8, 0.18, 4.0, EVN_ALU, yaw=eyaw, mat=1)

    # ICONIC GIANT ROOFTOP RED NEON "EVN" + STARBURST SIGN ON STEEL TRUSS (exact detail from 0f6cd2ca!)
    ux, uz = math.cos(yaw), math.sin(yaw)
    vx, vz = -uz, ux
    # Face toward Macedonia Square (West-Southwest: -X)
    if vx * (-1.0) < 0:
        vx, vz = -vx, -vz
        ux, uz = -ux, -uz
        yaw += math.pi
    rx, rz = -vz, vx  # left-to-right when viewed from outside (+v)

    def P(u, y, v):
        return (mx + rx * u + vx * v, y, mz + rz * u + vz * v)

    sy0 = tot_h + 1.25
    # Open silver steel truss frame behind the EVN letters
    for u in np.linspace(-10.5, 10.5, 9):
        mb.tube(P(float(u), sy0, 0.0), P(float(u), sy0 + 5.2, 0.0), 0.11, 0.11, EVN_ALU, n=6, mat=1)
    for hy in (sy0 + 1.2, sy0 + 3.2, sy0 + 5.0):
        mb.tube(P(-10.5, hy, 0.0), P(10.5, hy, 0.0), 0.11, 0.11, EVN_ALU, n=6, mat=1)

    # Giant glowing RED 3D letters "E  V  N" + radial red starburst emblem!
    # E
    wid_evn = next_win()
    mb.box(*P(-7.8, sy0 + 0.8, 0.32), 0.72, 4.4, 0.42, EVN_RED, yaw=yaw, light=wid_evn, mat=2)
    for hy in (0.8, 2.7, 4.65):
        mb.box(*P(-6.6, sy0 + hy, 0.32), 2.8, 0.65, 0.42, EVN_RED, yaw=yaw, light=wid_evn, mat=2)
    # V
    mb.tube(P(-3.4, sy0 + 5.1, 0.32), P(-2.0, sy0 + 0.9, 0.32), 0.38, 0.38, EVN_RED, n=6, light=wid_evn, mat=2)
    mb.tube(P(-0.6, sy0 + 5.1, 0.32), P(-2.0, sy0 + 0.9, 0.32), 0.38, 0.38, EVN_RED, n=6, light=wid_evn, mat=2)
    # N
    mb.box(*P(1.2, sy0 + 0.8, 0.32), 0.72, 4.4, 0.42, EVN_RED, yaw=yaw, light=wid_evn, mat=2)
    mb.box(*P(3.8, sy0 + 0.8, 0.32), 0.72, 4.4, 0.42, EVN_RED, yaw=yaw, light=wid_evn, mat=2)
    mb.tube(P(1.3, sy0 + 5.0, 0.32), P(3.7, sy0 + 1.0, 0.32), 0.34, 0.34, EVN_RED, n=6, light=wid_evn, mat=2)
    # Iconic EVN red starburst wheel to the right of N
    sc = P(7.6, sy0 + 3.0, 0.32)
    for k in range(8):
        ang = k * (math.pi / 4.0)
        p_out = P(7.6 + math.cos(ang) * 2.1, sy0 + 3.0 + math.sin(ang) * 2.1, 0.32)
        mb.tube(sc, p_out, 0.22, 0.14, EVN_RED, n=6, light=wid_evn, mat=2)

    return write_ultra_asset(
        mb, stem, wcx, wcz, ring,
        address="EVN Macedonia HQ",
        status="batch 4 pass 02 — bespoke 10-story glass EVN HQ with glowing red EVN rooftop sign",
        freestanding=False, night_attr="_WINDOW_ID", emission_linear=(0.95, 0.90, 0.78),
    )


# ═════════════════════════════════════════════════════════════════════════════
# 4. MEMORIAL HOUSE OF MOTHER TERESA — Silver Dove Pavilion & Turquoise Cross Chapel
# ═════════════════════════════════════════════════════════════════════════════
def build_mother_teresa(rings):
    stem = "osm_176051871_Mother_Teresa"
    wcx, wcz, ring, pts = _site_ring(rings, 176051871)
    mb = MeshBuilder()
    next_win = WinSeq()
    mx, mz, yaw, L, W, poly = _mrr_frame(pts)

    ux, uz = math.cos(yaw), math.sin(yaw)
    vx, vz = -uz, ux
    def P(u, y, v):
        return (mx + ux * u + vx * v, y, mz + uz * u + vz * v)

    # 1) Ground stone plinth & 2-story pale cool-silver-grey base following OSM footprint (y=0..7.2m)
    mb.prism(pts, -2.5, 0.6, STONE_M)
    mb.prism(pts, 0.6, 7.0, MT_SILVER)
    mb.prism(pts, 7.0, 7.55, MT_DOVE)

    # Tall slender dark-bronze arched windows along the base perimeter (seen in c5e733ba!)
    for i in range(len(pts)):
        x0, z0 = pts[i]
        x1, z1 = pts[(i + 1) % len(pts)]
        nx, nz, elen = _outward_normal(poly, x0, z0, x1, z1)
        if elen < 2.8:
            continue
        eyaw = math.atan2(z1 - z0, x1 - x0)
        nb = max(1, int(round(elen / 2.6)))
        for b in range(nb):
            bx = x0 + (x1 - x0) * ((b + 0.5) / nb)
            bz = z0 + (z1 - z0) * ((b + 0.5) / nb)
            wid = next_win()
            mb.box(bx + nx * 0.12, 1.4, bz + nz * 0.12, 1.15, 3.6, 0.22, DARK_FRAME, yaw=eyaw)
            mb.box(bx + nx * 0.18, 1.55, bz + nz * 0.18, 0.92, 3.25, 0.14, GLASS_WARM, yaw=eyaw, light=wid, mat=2)

    # 2) CANTILEVERED SCULPTURAL DOVE-RELIEF PAVILION BOX + CIRCULAR GOLDEN PORTHOLE + SPHERE-CAPITAL COLUMNS!
    # Pulled cleanly outward on the +v flank so the 3D dove tiles, golden porthole & sphere columns are 100% visible!
    mb.box(*P(-4.5, 4.6, 8.2), 7.8, 3.8, 5.4, MT_SILVER, yaw=yaw)
    mb.box(*P(-4.5, 8.4, 8.2), 8.4, 0.45, 6.0, MT_DOVE, yaw=yaw)
    # Sculpted white-silver columns with dark metallic spheres at the capitals supporting the cantilever!
    for su in (-7.4, -1.6):
        mb.tube(P(su, 0.6, 10.2), P(su, 4.1, 10.2), 0.34, 0.28, MT_DOVE, n=12)
        mb.sphere(P(su, 4.35, 10.2), 0.44, DARK_FRAME, st=6, sl=10, mat=1)
    # Raised 3D dove-silhouette geometric relief tiles across the cantilever facade
    for du in np.linspace(-7.6, -1.4, 7):
        for dy in (5.2, 6.2, 7.2):
            if abs(float(du) - (-4.5)) < 1.2 and abs(dy - 6.4) < 1.1:
                continue  # Leave space for circular golden porthole!
            mb.box(*P(float(du), dy, 10.98), 0.65, 0.48, 0.18, MT_DOVE, yaw=yaw + 0.35)
    # Signature circular golden-mirror porthole window right in the center of the dove relief wall!
    mb.ellipsoid(P(-4.5, 6.5, 11.02), (vx, 0, vz), 0.22, 1.05, 1.05, DARK_FRAME, st=6, sl=16, mat=1)
    mb.ellipsoid(P(-4.5, 6.5, 11.12), (vx, 0, vz), 0.16, 0.86, 0.86, MT_GOLD, st=6, sl=16, light=next_win(), mat=2)
    # Small glass pyramid skylight atop the dove pavilion (visible at top-left of c5e733ba!)
    mb.box(*P(-4.5, 8.85, 8.2), 2.4, 1.1, 2.4, MT_DOVE, yaw=yaw)
    pyr_top = P(-4.5, 11.8, 8.2)
    for k in range(4):
        a0 = k * math.pi * 0.5 + 0.785
        a1 = (k + 1) * math.pi * 0.5 + 0.785
        mb.tri(P(-4.5 + math.cos(a0) * 1.4, 9.95, 8.2 + math.sin(a0) * 1.4),
               P(-4.5 + math.cos(a1) * 1.4, 9.95, 8.2 + math.sin(a1) * 1.4), pyr_top, GLASS_BLUE, mat=2)

    # 3) LUMINOUS TURQUOISE-GREEN UPPER GLASS CHAPEL CUBE WITH MONUMENTAL ILLUMINATED CROSS (signature icon!)
    cu, cv = 2.5, -0.5
    cw, cd, ch = 10.6, 10.6, 7.2
    cy0 = 7.4
    # Corner cream-stone structural piers + crowning cornice
    for su in (-1, 1):
        for sv in (-1, 1):
            mb.box(*P(cu + su * (cw * 0.46), cy0, cv + sv * (cd * 0.46)), 1.6, ch, 1.6, CREAM_W, yaw=yaw)
    mb.box(*P(cu, cy0 + ch, cv), cw + 1.2, 0.72, cd + 1.2, CREAM_W, yaw=yaw)

    # Luminous turquoise-green structural glass walls on all 4 sides + giant framed CROSS on front & back!
    wid_ch = next_win()
    mb.box(*P(cu, cy0, cv), cw - 0.5, ch, cd - 0.5, MT_TURQ, yaw=yaw, light=wid_ch, mat=2)
    for side_v in (-1, 1):
        vf = cv + side_v * (cd * 0.5 + 0.08)
        # Giant dark-bronze framed illuminated Christian Cross (matches c5e733ba!)
        mb.box(*P(cu, cy0 + 0.6, vf), 0.92, 5.6, 0.34, DARK_FRAME, yaw=yaw)
        mb.box(*P(cu, cy0 + 3.9, vf), 3.6, 0.92, 0.34, DARK_FRAME, yaw=yaw)
        mb.box(*P(cu, cy0 + 0.75, vf + side_v * 0.14), 0.54, 5.3, 0.18, CREAM_W, yaw=yaw, light=next_win(), mat=2)
        mb.box(*P(cu, cy0 + 4.08, vf + side_v * 0.14), 3.3, 0.54, 0.18, CREAM_W, yaw=yaw, light=next_win(), mat=2)

    # Curved circular steel-ribbed crown atop the glass chapel (visible in c5e733ba!)
    for r_ring, y_r in [(3.4, cy0 + ch + 0.9), (3.4, cy0 + ch + 1.55)]:
        mb.lathe(*P(cu, 0.0, cv)[::2], [(r_ring, y_r), (r_ring, y_r + 0.14)], DARK_FRAME, n=24, mat=1, cap_bot=False, cap_top=False)
    # Angled Macedonian & EU flags on front terrace parapet
    for du, col_f in [(1.5, FLAG_RED), (3.2, FLAG_BLUE)]:
        p0 = P(cu + du, 7.4, cv + cd * 0.5 + 2.2)
        p1 = P(cu + du + 1.2, 10.4, cv + cd * 0.5 + 3.6)
        mb.tube(p0, p1, 0.05, 0.04, EVN_ALU, n=6, mat=1)
        mb.box(p1[0], p1[1] - 0.9, p1[2], 1.4, 0.9, 0.08, col_f, yaw=yaw)

    return write_ultra_asset(
        mb, stem, wcx, wcz, ring,
        address="Memorial House of Mother Teresa",
        status="batch 4 pass 02 — bespoke silver dove pavilion & turquoise glass cross chapel",
        freestanding=False, night_attr="_WINDOW_ID", emission_linear=(0.76, 1.0, 0.96),
    )


# ═════════════════════════════════════════════════════════════════════════════
# 5. CHURCH OF SAINTS CONSTANTINE & HELENA — Carved Travertine & 5 Golden Domes
# ═════════════════════════════════════════════════════════════════════════════
def build_st_constantine_helena(rings):
    stem = "osm_1551877723_St_Constantine_Helena"
    wcx, wcz, ring, pts = _site_ring(rings, 1551877723)
    mb = MeshBuilder()
    next_win = WinSeq()
    mx, mz, yaw, L, W, poly = _mrr_frame(pts)

    ux, uz = math.cos(yaw), math.sin(yaw)
    vx, vz = -uz, ux
    def P(u, y, v):
        return (mx + ux * u + vx * v, y, mz + uz * u + vz * v)

    # 1) Carved travertine base following exact 53-point Byzantine apsed OSM footprint (y=0..11.5m)
    mb.prism(pts, -2.5, 1.0, TRAV_DARK)
    mb.prism(pts, 1.0, 11.2, TRAV_LIGHT)
    mb.prism(pts, 11.2, 11.75, CHURCH_GOLD, mat=1)  # Gleaming golden roof-eave cornice trim (matching 30b58e65!)

    # Deep recessed blind travertine arches + 4 circular carved stone rosettes along perimeter (exact 89301407 look!)
    for i in range(len(pts)):
        x0, z0 = pts[i]
        x1, z1 = pts[(i + 1) % len(pts)]
        nx, nz, elen = _outward_normal(poly, x0, z0, x1, z1)
        if elen < 2.2:
            continue
        eyaw = math.atan2(z1 - z0, x1 - x0)
        nb = max(1, int(round(elen / 3.0)))
        for b in range(nb):
            bx = x0 + (x1 - x0) * ((b + 0.5) / nb)
            bz = z0 + (z1 - z0) * ((b + 0.5) / nb)
            # Blind recessed arch niche
            mb.box(bx + nx * 0.12, 1.6, bz + nz * 0.12, 1.75, 7.6, 0.24, TRAV_DARK, yaw=eyaw)
            mb.box(bx + nx * 0.18, 2.0, bz + nz * 0.18, 1.25, 6.8, 0.18, TRAV_LIGHT, yaw=eyaw)
            # 4 stacked carved circular rosettes (or slender illuminated church window)
            if (i + b) % 2 == 0:
                wid = next_win()
                mb.box(bx + nx * 0.24, 3.2, bz + nz * 0.24, 0.65, 4.4, 0.12, GLASS_WARM, yaw=eyaw, light=wid, mat=2)
            else:
                for ry in (3.2, 4.5, 5.8, 7.1):
                    mb.ellipsoid((bx + nx * 0.26, ry, bz + nz * 0.26), (nx, 0, nz), 0.12, 0.34, 0.34, TRAV_DARK, st=4, sl=8)

    # 2) Elevated Cross-in-Square Byzantine Gabled Nave Arms with Golden Scalloped Ridge Trim!
    for arm_w, arm_d in [(22.0, 10.5), (10.5, 22.0)]:
        mb.box(*P(0.0, 11.2, 0.0), arm_w, 5.4, arm_d, TRAV_LIGHT, yaw=yaw)
        mb.box(*P(0.0, 16.6, 0.0), arm_w + 0.5, 0.55, arm_d + 0.5, CHURCH_GOLD, yaw=yaw, mat=1)

    # Helper to build a Byzantine travertine arched drum + gleaming bright-gold dome + Orthodox Cross!
    def add_byzantine_dome(du, dv, y_base, r_drum, h_drum, h_dome, n_win=12):
        cx_d, _, cz_d = P(du, 0.0, dv)
        # Tall polygonal/cylindrical carved travertine drum with arched windows & pilasters
        mb.lathe(cx_d, cz_d, [(r_drum + 0.25, y_base), (r_drum, y_base + 0.4), (r_drum, y_base + h_drum)], TRAV_LIGHT, n=24)
        for k in range(n_win):
            ang = (k / n_win) * math.tau
            wx = cx_d + math.cos(ang) * (r_drum + 0.06)
            wz = cz_d + math.sin(ang) * (r_drum + 0.06)
            wyaw = ang + math.pi * 0.5
            # Engaged travertine colonnette pilaster between windows
            mb.box(cx_d + math.cos(ang + math.pi / n_win) * (r_drum + 0.14), y_base + 0.4,
                   cz_d + math.sin(ang + math.pi / n_win) * (r_drum + 0.14), 0.34, h_drum - 0.5, 0.32, TRAV_DARK, yaw=wyaw)
            wid = next_win()
            mb.box(wx, y_base + 1.1, wz, (math.tau * r_drum / n_win) * 0.48, h_drum - 2.0, 0.20, GLASS_WARM, yaw=wyaw, light=wid, mat=2)
        # Golden scalloped cornice ring + gleaming bright-gold hemispherical dome!
        yd0 = y_base + h_drum
        mb.lathe(cx_d, cz_d, [(r_drum + 0.35, yd0), (r_drum + 0.35, yd0 + 0.45)], CHURCH_GOLD, n=24, mat=1)
        prof = []
        for s in range(11):
            t = s / 10.0
            a = t * (math.pi * 0.5)
            prof.append((max(0.05, (r_drum + 0.12) * math.cos(a)), yd0 + 0.4 + h_dome * math.sin(a)))
        mb.lathe(cx_d, cz_d, prof, CHURCH_GOLD, n=24, mat=1)
        # Golden Orthodox Cross finial
        yt = yd0 + 0.4 + h_dome
        mb.tube((cx_d, yt - 0.2, cz_d), (cx_d, yt + 3.2, cz_d), 0.12, 0.08, CHURCH_GOLD, n=6, mat=1)
        mb.box(cx_d, yt + 2.1, cz_d, 1.55, 0.20, 0.18, CHURCH_GOLD, yaw=yaw, mat=1)
        mb.box(cx_d, yt + 2.65, cz_d, 0.85, 0.14, 0.14, CHURCH_GOLD, yaw=yaw, mat=1)

    # 3) 5 GLEAMING GOLDEN DOMES (1 towering central cupola + 4 flanking corner cupolas!)
    add_byzantine_dome(0.0, 0.0, 16.8, r_drum=5.2, h_drum=7.2, h_dome=4.6, n_win=12)
    for su in (-7.2, 7.2):
        for sv in (-7.2, 7.2):
            add_byzantine_dome(su, sv, 11.4, r_drum=2.7, h_drum=4.4, h_dome=2.5, n_win=8)

    # 4) TOWERING SLENDER TRAVERTINE BELL TOWER WITH ARCHED BELFRY & GOLDEN DOME (iconic Ulica Makedonija spire!)
    bu, bv = -11.5, 0.0
    mb.box(*P(bu, 0.5, bv), 5.8, 26.0, 5.8, TRAV_LIGHT, yaw=yaw)
    for by in (8.0, 14.5, 20.5, 26.2):
        mb.box(*P(bu, by, bv), 6.25, 0.45, 6.25, TRAV_DARK, yaw=yaw)
    # Open arched belfry chamber (y=26.5..32.0m) with golden bell visible inside!
    for su in (-2.2, 2.2):
        for sv in (-2.2, 2.2):
            mb.box(*P(bu + su, 26.5, bv + sv), 1.15, 5.6, 1.15, TRAV_LIGHT, yaw=yaw)
    mb.box(*P(bu, 32.0, bv), 6.1, 0.65, 6.1, CHURCH_GOLD, yaw=yaw, mat=1)
    bx_t, _, bz_t = P(bu, 0.0, bv)
    mb.lathe(bx_t, bz_t, [(0.95, 27.8), (0.62, 29.4), (0.35, 30.2)], GOLD, n=12, mat=1)
    add_byzantine_dome(bu, bv, 32.6, r_drum=2.2, h_drum=2.6, h_dome=2.4, n_win=8)

    return write_ultra_asset(
        mb, stem, wcx, wcz, ring,
        address="Church of Saints Constantine and Helena",
        status="batch 4 pass 02 — bespoke carved travertine cathedral with 5 golden domes & bell tower",
        freestanding=False, night_attr="_WINDOW_ID", emission_linear=(1.0, 0.84, 0.44),
    )


# ═════════════════════════════════════════════════════════════════════════════
# 6. ARMY HALL (DOM NA ARM) — Yugoslav Modernist White-Marble Colonnaded Palace
# ═════════════════════════════════════════════════════════════════════════════
def build_arm_house(rings):
    stem = "osm_32688908_ARM_House"
    wcx, wcz, ring, pts = _site_ring(rings, 32688908)
    mb = MeshBuilder()
    next_win = WinSeq()
    mx, mz, yaw, L, W, poly = _mrr_frame(pts)

    ux, uz = math.cos(yaw), math.sin(yaw)
    vx, vz = -uz, ux
    # Ensure +v points toward Ulica Makedonija (North-East: +X, -Z)
    if vx * 0.5 + vz * (-0.85) < 0:
        vx, vz = -vx, -vz
        ux, uz = -ux, -uz
        yaw += math.pi

    def P(u, y, v):
        return (mx + ux * u + vx * v, y, mz + uz * u + vz * v)

    # 1) Ceremonial limestone plinth & recessed main building mass following exact 33-point OSM footprint
    mb.prism(pts, -2.5, 1.4, ARM_STONE)
    poly_in = poly.buffer(-2.6, join_style=2)
    if poly_in.geom_type == "MultiPolygon":
        poly_in = max(poly_in.geoms, key=lambda g: g.area)
    pts_in = list(poly_in.exterior.coords)[:-1] if not poly_in.is_empty else pts

    mb.prism(pts_in, 1.4, 15.6, ARM_MARBLE)
    # Crisp cantilevered white-marble Modernist roof slab cornice overhanging the colonnade!
    mb.prism(pts, 14.8, 16.3, ARM_MARBLE)
    mb.prism(pts, 16.3, 16.75, DARK_FRAME)

    # 2) MONUMENTAL DOUBLE-HEIGHT WHITE-MARBLE COLONNADED LOGGIA & RIBBON WINDOWS AROUND PERIMETER
    for i in range(len(pts)):
        x0, z0 = pts[i]
        x1, z1 = pts[(i + 1) % len(pts)]
        nx, nz, elen = _outward_normal(poly, x0, z0, x1, z1)
        if elen < 3.5:
            continue
        eyaw = math.atan2(z1 - z0, x1 - x0)
        midx, midz = 0.5 * (x0 + x1), 0.5 * (z0 + z1)

        # Ceremonial marble entrance steps along the longest Ulica Makedonija frontage
        if elen > 35.0 and (nx * vx + nz * vz) > 0.4:
            for st in range(5):
                mb.box(midx + nx * (0.8 + st * 0.65), 1.4 - st * 0.28, midz + nz * (0.8 + st * 0.65),
                       elen * 0.72, 0.30, 0.72, ARM_STONE if st % 2 == 0 else ARM_MARBLE, yaw=eyaw)

        # Slender square white-marble modernist colonnade piers every ~4.5m + recessed glowing dark-bronze glazing!
        nb = max(2, int(round(elen / 4.5)))
        bw = elen / nb
        for b in range(nb + 1):
            px = x0 + (x1 - x0) * (b / nb) - nx * 0.45
            pz = z0 + (z1 - z0) * (b / nb) - nz * 0.45
            mb.box(px, 1.4, pz, 0.62, 13.5, 0.62, ARM_MARBLE, yaw=eyaw)
            if b < nb:
                bx = x0 + (x1 - x0) * ((b + 0.5) / nb)
                bz = z0 + (z1 - z0) * ((b + 0.5) / nb)
                # Double-height ground foyer glass + 2 upper horizontal ribbon window bands
                for yf, yh in [(1.6, 5.2), (7.6, 2.8), (11.2, 2.8)]:
                    wid = next_win()
                    mb.box(bx - nx * 2.45, yf, bz - nz * 2.45, bw * 0.88, yh, 0.22, GLASS_DARK, yaw=eyaw, light=wid, mat=2)
                # Horizontal white-marble brise-soleil floor spandrels between ribbon windows
                for yf in (6.95, 10.55):
                    mb.box(bx - nx * 1.9, yf, bz - nz * 1.9, bw, 0.55, 1.2, ARM_STONE, yaw=eyaw)

    # 3) Rear sculptural white-marble auditorium flytower volume rising above the main slab (y=16.3..23.5m)
    mb.box(*P(-8.0, 16.2, -6.0), 34.0, 7.2, 22.0, ARM_MARBLE, yaw=yaw)
    mb.box(*P(-8.0, 23.4, -6.0), 35.0, 0.65, 23.0, DARK_FRAME, yaw=yaw)
    # Clerestory ribbon around flytower
    for u in np.linspace(-22.0, 6.0, 8):
        wid = next_win()
        mb.box(*P(float(u), 20.6, 5.08), 2.8, 1.6, 0.22, GLASS_WARM, yaw=yaw, light=wid, mat=2)

    return write_ultra_asset(
        mb, stem, wcx, wcz, ring,
        address="Army Hall (Dom na ARM)",
        status="batch 4 pass 02 — bespoke Yugoslav Modernist white-marble colonnaded ARM House",
        freestanding=False, night_attr="_WINDOW_ID", emission_linear=(1.0, 0.88, 0.64),
    )


def main():
    print("Building Batch 4 Pass 02 (Square Ring Remaining & Ulica Makedonija)...")
    rings = load_osm_rings()
    build_pelister(rings)
    build_city_gallery(rings)
    build_evn_macedonia(rings)
    build_mother_teresa(rings)
    build_st_constantine_helena(rings)
    build_arm_house(rings)
    print("Batch 4 Pass 02 complete.")


if __name__ == "__main__":
    main()
