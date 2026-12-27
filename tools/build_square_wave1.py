"""Generate Wave 1 Overdetailed Ultra GLB assets for Skopje Central Square (Macedonia Square Core).

Assets produced under assets/buildings/:
  1. osm_square_warrior_fountain  - Warrior on a Horse (Alexander the Great) 22m fountain monument
  2. osm_square_floor_fountain    - Dry-deck ground-level jet fountain (OSM 1579814381) + stone bollards
  3. osm_square_plaza_paving      - Macedonia Square stone paving, inlaid medallions, kerbs & perimeter lamps
  4. osm_square_statues_north     - Goce Delcev, Dame Gruev, Justinian I, Gemidzii & flagpole
  5. osm_square_statues_south     - Tsar Samoil, Metodija Andonov-Cento, Dimitrija Cupovski & lamps
"""
import math
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from square_kit import MeshBuilder, write_ultra_asset  # noqa: E402

# World-space anchor of Warrior on a Horse (OSM fountain basin 176160189 centroid)
WX, WZ = 286.65, 152.30

# Authentic real-life Skopje Central Square color palette (sRGB 0..255)
MARBLE_W = (232, 226, 214)
MARBLE_C = (214, 206, 192)
MARBLE_D = (182, 174, 160)
TRAVERTINE = (220, 208, 186)
GRANITE_L = (196, 192, 184)
GRANITE_M = (148, 146, 142)
GRANITE_D = (96, 98, 102)
CHARCOAL = (64, 66, 72)
BRONZE = (128, 102, 58)
BRONZE_D = (84, 68, 42)
BRONZE_PAT = (76, 104, 88)
GOLD_REL = (188, 150, 68)
STEEL = (192, 198, 204)
WATER_DEEP = (62, 154, 192)
WATER_JET = (212, 238, 250)
LED_CYAN = (120, 224, 255)
LED_WARM = (255, 226, 164)
FLAG_RED = (206, 36, 36)
FLAG_GOLD = (242, 198, 44)


# ---------------------------------------------------------------------------
# Sculptural helpers (lions, phalanx warriors, horses, riders, standing figures)
# ---------------------------------------------------------------------------

def add_lion(mb: MeshBuilder, cx, y0, cz, yaw, scale=1.0, seated=True):
    """High-detail sculpted bronze lion (seated upright or striding/roaring)."""
    fx, fz = math.cos(yaw), math.sin(yaw)
    sx, sz = -fz, fx

    def P(f, h, s=0.0):
        return (cx + scale * (fx * f + sx * s), y0 + scale * h, cz + scale * (fz * f + sz * s))

    if seated:
        # Muscular haunches & torso rising forward
        mb.ellipsoid(P(-0.35, 0.52), (fx * 0.9, 0.4, fz * 0.9), 0.72 * scale, 0.44 * scale, 0.42 * scale, BRONZE, st=8, sl=14, mat=1)
        mb.ellipsoid(P(0.28, 1.05), (fx * 0.5, 0.85, fz * 0.5), 0.52 * scale, 0.48 * scale, 0.44 * scale, BRONZE, st=8, sl=14, mat=1)
        # Layered sculpted mane tufts
        mb.ellipsoid(P(0.56, 1.48), (fx, 0.15, fz), 0.42 * scale, 0.44 * scale, 0.40 * scale, BRONZE_D, st=8, sl=14, mat=1)
        for k in range(10):
            a = math.tau * k / 10
            mb.ellipsoid(P(0.46 + 0.12 * math.cos(a), 1.44 + 0.24 * math.sin(a), 0.28 * math.cos(a)),
                         (fx, 0.2, fz), 0.22 * scale, 0.14 * scale, 0.14 * scale, BRONZE_D, st=5, sl=8, mat=1)
        # Head, muzzle, brow, ears
        mb.ellipsoid(P(0.84, 1.46), (fx, -0.05, fz), 0.26 * scale, 0.24 * scale, 0.22 * scale, BRONZE, st=7, sl=12, mat=1)
        mb.ellipsoid(P(1.04, 1.38), (fx, -0.1, fz), 0.14 * scale, 0.12 * scale, 0.14 * scale, BRONZE, st=6, sl=10, mat=1)
        for s in (-0.16, 0.16):
            mb.ellipsoid(P(0.74, 1.70, s), (0, 1, 0), 0.08 * scale, 0.07 * scale, 0.05 * scale, BRONZE_D, st=5, sl=8, mat=1)
            # Upright forelegs & paws
            mb.tube(P(0.46, 0.92, s * 1.4), P(0.56, 0.45, s * 1.3), 0.13 * scale, 0.10 * scale, BRONZE, n=10, mat=1)
            mb.tube(P(0.56, 0.45, s * 1.3), P(0.60, 0.08, s * 1.3), 0.10 * scale, 0.085 * scale, BRONZE, n=10, mat=1)
            mb.ellipsoid(P(0.70, 0.08, s * 1.3), (fx, 0, fz), 0.16 * scale, 0.08 * scale, 0.10 * scale, BRONZE_D, st=5, sl=8, mat=1)
            # Seated hind thighs & paws
            mb.ellipsoid(P(-0.55, 0.36, s * 2.0), (fx, 0.2, fz), 0.34 * scale, 0.24 * scale, 0.16 * scale, BRONZE, st=6, sl=10, mat=1)
            mb.tube(P(-0.35, 0.22, s * 2.1), P(0.05, 0.08, s * 2.0), 0.11 * scale, 0.08 * scale, BRONZE, n=8, mat=1)
            mb.ellipsoid(P(0.15, 0.08, s * 2.0), (fx, 0, fz), 0.15 * scale, 0.07 * scale, 0.09 * scale, BRONZE_D, st=5, sl=8, mat=1)
        # Curled tail
        mb.tube(P(-0.95, 0.36, 0.0), P(-1.18, 0.22, 0.18), 0.065 * scale, 0.05 * scale, BRONZE_D, n=8, mat=1)
        mb.tube(P(-1.18, 0.22, 0.18), P(-1.05, 0.10, 0.34), 0.05 * scale, 0.04 * scale, BRONZE_D, n=8, mat=1)
        mb.ellipsoid(P(-1.00, 0.12, 0.38), (fx, 0, fz), 0.10 * scale, 0.07 * scale, 0.07 * scale, BRONZE_D, st=5, sl=8, mat=1)
    else:
        # Striding / roaring inner basin lion
        mb.ellipsoid(P(-0.15, 0.78), (fx, 0.08, fz), 0.85 * scale, 0.42 * scale, 0.38 * scale, BRONZE, st=8, sl=14, mat=1)
        mb.ellipsoid(P(0.45, 0.96), (fx, 0.25, fz), 0.48 * scale, 0.46 * scale, 0.44 * scale, BRONZE_D, st=8, sl=14, mat=1)
        mb.ellipsoid(P(0.92, 1.04), (fx, -0.05, fz), 0.26 * scale, 0.24 * scale, 0.22 * scale, BRONZE, st=7, sl=12, mat=1)
        mb.ellipsoid(P(1.12, 0.96), (fx, -0.1, fz), 0.14 * scale, 0.12 * scale, 0.13 * scale, BRONZE, st=6, sl=10, mat=1)
        for s, stride in ((-0.22, 0.18), (0.22, -0.14)):
            mb.tube(P(0.42, 0.78, s), P(0.48 + stride, 0.08, s), 0.12 * scale, 0.085 * scale, BRONZE, n=9, mat=1)
            mb.ellipsoid(P(0.56 + stride, 0.08, s), (fx, 0, fz), 0.15 * scale, 0.08 * scale, 0.09 * scale, BRONZE_D, st=5, sl=8, mat=1)
            mb.tube(P(-0.68, 0.72, s), P(-0.82 - stride, 0.08, s), 0.13 * scale, 0.085 * scale, BRONZE, n=9, mat=1)
            mb.ellipsoid(P(-0.74 - stride, 0.08, s), (fx, 0, fz), 0.15 * scale, 0.08 * scale, 0.09 * scale, BRONZE_D, st=5, sl=8, mat=1)
        mb.tube(P(-0.92, 0.82), P(-1.35, 1.02), 0.06 * scale, 0.04 * scale, BRONZE_D, n=8, mat=1)


def add_phalanx_warrior(mb: MeshBuilder, cx, y0, cz, yaw, pose=0, scale=1.0):
    """Sculpted bronze Macedonian phalanx soldier with crested helmet, shield & sarissa/sword."""
    fx, fz = math.cos(yaw), math.sin(yaw)
    sx, sz = -fz, fx

    def P(f, h, s=0.0):
        return (cx + scale * (fx * f + sx * s), y0 + scale * h, cz + scale * (fz * f + sz * s))

    # Legs with greaves
    stride = 0.16 if pose % 2 == 0 else -0.12
    mb.tube(P(stride, 0.0, -0.18), P(stride * 0.5, 0.55, -0.16), 0.095 * scale, 0.105 * scale, BRONZE, n=10, mat=1)
    mb.tube(P(stride * 0.5, 0.55, -0.16), P(0.0, 1.05, -0.14), 0.115 * scale, 0.135 * scale, BRONZE, n=10, mat=1)
    mb.tube(P(-stride, 0.0, 0.18), P(-stride * 0.5, 0.55, 0.16), 0.095 * scale, 0.105 * scale, BRONZE, n=10, mat=1)
    mb.tube(P(-stride * 0.5, 0.55, 0.16), P(0.0, 1.05, 0.14), 0.115 * scale, 0.135 * scale, BRONZE, n=10, mat=1)
    # Pleated pteruges kilt
    mb.lathe(cx, cz, [(0.34 * scale, y0 + 0.82 * scale), (0.28 * scale, y0 + 1.15 * scale)], BRONZE_D, n=14, mat=1)
    # Cuirass torso + shoulders
    mb.ellipsoid(P(0.0, 1.48), (0, 1, 0), 0.40 * scale, 0.24 * scale, 0.30 * scale, BRONZE, st=7, sl=12, mat=1)
    # Head & crested Corinthian helmet
    mb.sphere(P(0.02, 2.02), 0.16 * scale, BRONZE, st=7, sl=12, mat=1)
    mb.lathe(cx + scale * fx * 0.02, cz + scale * fz * 0.02, [
        (0.17 * scale, y0 + 2.00 * scale), (0.19 * scale, y0 + 2.16 * scale), (0.14 * scale, y0 + 2.28 * scale), (0.04 * scale, y0 + 2.34 * scale)
    ], BRONZE_D, n=12, mat=1)
    # Helmet crest plume
    mb.ellipsoid(P(-0.04, 2.36), (fx, 0.2, fz), 0.24 * scale, 0.11 * scale, 0.05 * scale, BRONZE_D, st=5, sl=8, mat=1)
    # Left arm + round Macedonian hoplite shield
    mb.tube(P(0.0, 1.66, -0.32), P(0.24, 1.38, -0.36), 0.085 * scale, 0.075 * scale, BRONZE, n=8, mat=1)
    mb.ellipsoid(P(0.32, 1.36, -0.38), (fx * 0.85 - sx * 0.5, 0, fz * 0.85 - sz * 0.5),
                 0.06 * scale, 0.42 * scale, 0.42 * scale, GOLD_REL, st=6, sl=14, mat=1)
    # Right arm + weapon (alternating diagonal sarissa spear vs raised sword)
    if pose % 3 == 0:
        mb.tube(P(0.0, 1.66, 0.32), P(0.32, 2.06, 0.38), 0.085 * scale, 0.07 * scale, BRONZE, n=8, mat=1)
        mb.tube(P(0.32, 2.06, 0.38), P(0.54, 2.95, 0.42), 0.04 * scale, 0.015 * scale, STEEL, n=6, mat=1)
    else:
        mb.tube(P(0.0, 1.66, 0.32), P(0.34, 1.46, 0.36), 0.085 * scale, 0.07 * scale, BRONZE, n=8, mat=1)
        mb.tube(P(-0.65, 1.15, 0.36), P(2.25, 2.45, 0.36), 0.032 * scale, 0.024 * scale, STEEL, n=6, mat=1)


def add_equestrian_statue(mb: MeshBuilder, cx, y0, cz, yaw, scale=1.0, rearing=False, col=BRONZE, col2=BRONZE_D):
    """High-detail bronze horse & rider (rearing for Warrior on a Horse, trotting for Delcev/Gruev)."""
    fx, fz = math.cos(yaw), math.sin(yaw)
    sx, sz = -fz, fx

    def P(f, h, s=0.0):
        return (cx + scale * (fx * f + sx * s), y0 + scale * h, cz + scale * (fz * f + sz * s))

    if rearing:
        # High-detail monumental rearing Bucephalus (true 14.5m-class proportions & rich muscle/mane/head anatomy)
        ax = (fx * 0.64, 0.77, fz * 0.64)
        # Ribcage/barrel, deep muscular chest, sculpted hindquarters & flank
        mb.ellipsoid(P(-0.12, 3.35), ax, 2.38 * scale, 1.06 * scale, 0.90 * scale, col, st=14, sl=20, mat=1)
        mb.ellipsoid(P(0.92, 4.38), ax, 1.18 * scale, 1.12 * scale, 0.98 * scale, col, st=12, sl=18, mat=1)
        mb.ellipsoid(P(0.55, 3.85), (fx * 0.85, 0.52, fz * 0.85), 1.25 * scale, 0.88 * scale, 0.86 * scale, col, st=10, sl=16, mat=1)
        mb.ellipsoid(P(-1.38, 2.55), ax, 1.22 * scale, 1.10 * scale, 0.98 * scale, col, st=12, sl=18, mat=1)
        # Powerfully arched neck (3 tapered muscle segments) + sculpted horse head, jaw, nostrils, bridle
        mb.tube(P(0.95, 4.55), P(1.68, 5.65), 0.74 * scale, 0.56 * scale, col, n=16, mat=1)
        mb.tube(P(1.68, 5.65), P(2.22, 6.55), 0.56 * scale, 0.42 * scale, col, n=16, mat=1)
        mb.tube(P(2.22, 6.55), P(2.50, 6.85), 0.42 * scale, 0.34 * scale, col, n=14, mat=1)
        # Skull, cheek/jowl, bridge of nose, flared muzzle & open roaring jaw
        mb.ellipsoid(P(2.62, 6.68), (fx * 0.86, -0.50, fz * 0.86), 0.62 * scale, 0.36 * scale, 0.28 * scale, col, st=10, sl=16, mat=1)
        mb.ellipsoid(P(2.42, 6.42), (fx * 0.5, -0.85, fz * 0.5), 0.34 * scale, 0.28 * scale, 0.26 * scale, col, st=8, sl=12, mat=1)
        mb.tube(P(2.96, 6.45), P(3.68, 6.02), 0.30 * scale, 0.19 * scale, col, n=14, mat=1)
        mb.tube(P(2.85, 6.24), P(3.52, 5.76), 0.18 * scale, 0.11 * scale, col2, n=10, mat=1)  # open lower jaw
        for s in (-0.16, 0.16):
            mb.sphere(P(2.92, 6.62, s * 1.4), 0.075 * scale, col2, st=5, sl=8, mat=1)  # eye brow
            mb.sphere(P(3.62, 6.06, s * 0.85), 0.07 * scale, col2, st=5, sl=8, mat=1)  # flared nostril
            # Bridle cheekstrap
            mb.tube(P(2.52, 6.82, s * 1.6), P(3.45, 6.02, s * 1.1), 0.032 * scale, 0.028 * scale, GOLD_REL, n=6, mat=1)
        # Layered flowing bronze mane locks along crest of neck
        for k in range(14):
            t = k / 13.0
            mb.ellipsoid(P(0.75 + 1.65 * t, 5.05 + 1.98 * t, 0.08 * math.sin(k * 1.3)),
                         (fx * 0.5, 0.86, fz * 0.5), 0.30 * scale, 0.16 * scale, 0.13 * scale, col2, st=6, sl=10, mat=1)
        # Ears, deeply articulated raised bent forelegs (with fetlocks/hooves), braced hind legs
        for s, lift in ((-0.26, 0.18), (0.26, -0.14)):
            mb.tube(P(2.44, 6.96, s), P(2.34, 7.46, s * 1.15), 0.095 * scale, 0.022 * scale, col2, n=8, mat=1)
            # Foreleg: shoulder -> upper arm -> knee -> cannon -> fetlock -> hoof
            mb.ellipsoid(P(1.12, 4.32, s * 1.72), (fx * 0.7, 0.7, fz * 0.7), 0.42 * scale, 0.28 * scale, 0.24 * scale, col, st=7, sl=10, mat=1)
            mb.tube(P(1.12, 4.32, s * 1.72), P(2.26 + lift * 0.6, 5.42 + lift, s * 1.75), 0.31 * scale, 0.20 * scale, col, n=12, mat=1)
            mb.sphere(P(2.26 + lift * 0.6, 5.42 + lift, s * 1.75), 0.21 * scale, col, st=7, sl=10, mat=1)
            mb.tube(P(2.26 + lift * 0.6, 5.42 + lift, s * 1.75), P(3.04 + lift * 0.5, 4.72 + lift * 0.8, s * 1.75), 0.19 * scale, 0.125 * scale, col, n=12, mat=1)
            mb.sphere(P(3.04 + lift * 0.5, 4.72 + lift * 0.8, s * 1.75), 0.135 * scale, col2, st=6, sl=8, mat=1)
            mb.tube(P(3.04 + lift * 0.5, 4.72 + lift * 0.8, s * 1.75), P(3.26 + lift * 0.4, 4.38 + lift * 0.8, s * 1.75), 0.13 * scale, 0.175 * scale, col2, n=10, mat=1)
            # Hind leg: muscular thigh -> gaskin -> hock -> cannon -> fetlock -> hoof
            mb.ellipsoid(P(-1.52, 2.55, s * 1.82), (fx * 0.5, 0.85, fz * 0.5), 0.56 * scale, 0.36 * scale, 0.28 * scale, col, st=7, sl=10, mat=1)
            mb.tube(P(-1.58, 2.55, s * 1.85), P(-2.36, 1.52, s * 1.85), 0.42 * scale, 0.24 * scale, col, n=12, mat=1)
            mb.sphere(P(-2.36, 1.52, s * 1.85), 0.24 * scale, col, st=7, sl=10, mat=1)
            mb.tube(P(-2.36, 1.52, s * 1.85), P(-1.72, 0.24, s * 1.85), 0.22 * scale, 0.135 * scale, col, n=12, mat=1)
            mb.box(*P(-1.68, 0.0, s * 1.85), 0.48 * scale, 0.24 * scale, 0.46 * scale, col2, yaw=yaw, mat=1)
        # Billowing multi-strand sculpted bronze tail
        for s_off, r_mul in ((0.0, 1.0), (-0.12, 0.65), (0.12, 0.65)):
            mb.tube(P(-2.05, 3.08, s_off), P(-3.18, 2.32, s_off * 1.4), 0.25 * r_mul * scale, 0.17 * r_mul * scale, col2, n=10, mat=1)
            mb.tube(P(-3.18, 2.32, s_off * 1.4), P(-3.58, 1.12, s_off * 1.8), 0.17 * r_mul * scale, 0.085 * r_mul * scale, col2, n=10, mat=1)
            mb.tube(P(-3.58, 1.12, s_off * 1.8), P(-3.36, 0.18, s_off * 2.0), 0.085 * r_mul * scale, 0.035 * r_mul * scale, col2, n=8, mat=1)
        # Alexander the Great: Greek muscle cuirass, pleated pteruges skirt, sculpted head/hair, billowing cloak, raised broadsword
        mb.ellipsoid(P(-0.15, 5.45), (fx * 0.2, 0.98, fz * 0.2), 0.94 * scale, 0.48 * scale, 0.58 * scale, col, st=10, sl=16, mat=1)
        # Pleated battle skirt (pteruges) around hips
        mb.lathe(cx + scale * fx * (-0.22), cz + scale * fz * (-0.22),
                 [(0.62 * scale, y0 + 4.45 * scale), (0.52 * scale, y0 + 4.95 * scale)], col2, n=16, mat=1)
        # Sculpted head, neck & flowing wind-swept hair
        mb.tube(P(0.05, 6.28), P(0.16, 6.54), 0.18 * scale, 0.16 * scale, col, n=10, mat=1)
        mb.ellipsoid(P(0.18, 6.76), (0, 1, 0), 0.34 * scale, 0.30 * scale, 0.28 * scale, col, st=10, sl=16, mat=1)
        for k in range(7):
            a = -0.9 + k * 0.30
            mb.ellipsoid(P(0.02 - 0.14 * abs(a), 6.96 - 0.06 * abs(a), 0.22 * math.sin(a)),
                         (fx, 0.4, fz), 0.22 * scale, 0.16 * scale, 0.14 * scale, col2, st=6, sl=8, mat=1)
        for s in (-0.58, 0.58):
            mb.tube(P(-0.22, 4.65, s * 0.55), P(0.38, 4.35, s * 1.25), 0.28 * scale, 0.21 * scale, col, n=10, mat=1)
            mb.tube(P(0.38, 4.35, s * 1.25), P(0.08, 2.95, s * 1.32), 0.21 * scale, 0.13 * scale, col, n=10, mat=1)
            mb.box(*P(0.16, 2.86, s * 1.32), 0.38 * scale, 0.16 * scale, 0.20 * scale, col2, yaw=yaw, mat=1)
        # Raised sword arm + sculpted double-edged broadsword with crossguard & pommel
        mb.sphere(P(0.02, 6.02, 0.44), 0.22 * scale, col, st=6, sl=10, mat=1)
        mb.tube(P(0.02, 6.02, 0.44), P(0.52, 6.85, 0.64), 0.19 * scale, 0.15 * scale, col, n=10, mat=1)
        mb.tube(P(0.52, 6.85, 0.64), P(0.92, 7.68, 0.76), 0.15 * scale, 0.12 * scale, col, n=10, mat=1)
        mb.box(*P(0.94, 7.72, 0.77), 0.48 * scale, 0.09 * scale, 0.12 * scale, GOLD_REL, yaw=yaw + 0.4, mat=1)
        mb.tube(P(0.92, 7.72, 0.76), P(1.26, 10.35, 0.90), 0.075 * scale, 0.015 * scale, STEEL, n=8, mat=1)
        # Left arm holding bronze reins
        mb.sphere(P(0.02, 5.95, -0.44), 0.21 * scale, col, st=6, sl=10, mat=1)
        mb.tube(P(0.02, 5.95, -0.44), P(0.88, 5.65, -0.58), 0.18 * scale, 0.13 * scale, col, n=10, mat=1)
        mb.tube(P(0.88, 5.65, -0.58), P(3.38, 6.02, -0.22), 0.032 * scale, 0.032 * scale, GOLD_REL, n=6, mat=1)
        # Billowing multi-fold heroic cloak behind shoulders
        for k in range(7):
            t0, t1 = k / 7.0, (k + 1) / 7.0
            wave0 = 0.18 * math.sin(t0 * math.pi * 2.0)
            wave1 = 0.18 * math.sin(t1 * math.pi * 2.0)
            a = P(-0.38 - 1.55 * t0, 6.18 - 2.35 * t0 + wave0, -0.48 - 0.20 * t0)
            b = P(-0.38 - 1.55 * t0, 6.18 - 2.35 * t0 - wave0, 0.50 + 0.30 * t0)
            c = P(-0.38 - 1.55 * t1, 6.18 - 2.35 * t1 - wave1, 0.50 + 0.30 * t1)
            d = P(-0.38 - 1.55 * t1, 6.18 - 2.35 * t1 + wave1, -0.48 - 0.20 * t1)
            mb.quad(a, b, c, d, col2, mat=1, double_sided=True)
    else:
        # Standing / trotting equestrian statue (Goce Delcev, Dame Gruev)
        mb.ellipsoid(P(0.0, 1.72), (fx, 0, fz), 1.05 * scale, 0.48 * scale, 0.42 * scale, col, st=9, sl=14, mat=1)
        mb.tube(P(0.75, 1.85), P(1.28, 2.55), 0.30 * scale, 0.20 * scale, col, n=10, mat=1)
        mb.ellipsoid(P(1.48, 2.48), (fx * 0.85, -0.4, fz * 0.85), 0.34 * scale, 0.18 * scale, 0.15 * scale, col, st=7, sl=10, mat=1)
        for s, f_off in ((-0.22, 0.08), (0.22, -0.10)):
            mb.tube(P(0.68, 1.52, s), P(0.74 + f_off, 0.0, s), 0.11 * scale, 0.075 * scale, col, n=9, mat=1)
            mb.tube(P(-0.72, 1.52, s), P(-0.76 - f_off, 0.0, s), 0.12 * scale, 0.075 * scale, col, n=9, mat=1)
        mb.tube(P(-0.98, 1.75), P(-1.35, 0.85), 0.10 * scale, 0.05 * scale, col2, n=8, mat=1)
        # Rider seated upright in revolutionary coat
        mb.ellipsoid(P(-0.05, 2.65), (0, 1, 0), 0.44 * scale, 0.24 * scale, 0.28 * scale, col, st=8, sl=12, mat=1)
        mb.sphere(P(-0.02, 3.24), 0.17 * scale, col, st=7, sl=12, mat=1)
        mb.tube(P(0.0, 2.88, 0.22), P(0.75, 2.82, 0.28), 0.09 * scale, 0.07 * scale, col, n=8, mat=1)
        mb.tube(P(0.0, 2.85, -0.22), P(0.55, 2.58, -0.26), 0.09 * scale, 0.07 * scale, col, n=8, mat=1)
        for s in (-0.28, 0.28):
            mb.tube(P(-0.05, 2.25, s), P(0.12, 1.38, s * 1.3), 0.11 * scale, 0.08 * scale, col, n=8, mat=1)


def add_standing_figure(mb: MeshBuilder, cx, y0, cz, yaw, scale=1.0, col=BRONZE_PAT, seated=False, hat=False):
    """Articulated standing or seated historical statue figure."""
    fx, fz = math.cos(yaw), math.sin(yaw)
    sx, sz = -fz, fx

    def P(f, h, s=0.0):
        return (cx + scale * (fx * f + sx * s), y0 + scale * h, cz + scale * (fz * f + sz * s))

    if seated:
        # Seated regal figure on stone throne (Tsar Samoil / Justinian I)
        mb.box(cx, y0, cz, 1.55 * scale, 0.95 * scale, 1.45 * scale, MARBLE_C, yaw=yaw)
        mb.box(*P(-0.55, 0.95), 0.35 * scale, 1.65 * scale, 1.45 * scale, MARBLE_W, yaw=yaw)
        for s in (-0.62, 0.62):
            mb.box(*P(0.05, 0.95, s), 1.15 * scale, 0.55 * scale, 0.22 * scale, MARBLE_W, yaw=yaw)
        mb.ellipsoid(P(0.05, 1.55), (0, 1, 0), 0.62 * scale, 0.38 * scale, 0.44 * scale, col, st=8, sl=14)
        mb.sphere(P(0.10, 2.38), 0.22 * scale, col, st=8, sl=12)
        # Crown
        mb.lathe(cx + scale * fx * 0.10, cz + scale * fz * 0.10,
                 [(0.22 * scale, y0 + 2.52 * scale), (0.26 * scale, y0 + 2.74 * scale), (0.18 * scale, y0 + 2.78 * scale)],
                 GOLD_REL, n=12, mat=1)
        for s in (-0.28, 0.28):
            mb.tube(P(0.10, 1.12, s), P(0.68, 1.05, s), 0.16 * scale, 0.13 * scale, col, n=8)
            mb.tube(P(0.68, 1.05, s), P(0.72, 0.15, s), 0.13 * scale, 0.10 * scale, col, n=8)
            mb.tube(P(0.05, 1.85, s * 1.4), P(0.55, 1.52, s * 1.5), 0.12 * scale, 0.10 * scale, col, n=8)
    else:
        # Articulated standing statesman / revolutionary in tailored coat with lapels, bent arms & boots
        for s in (-0.13, 0.13):
            mb.box(*P(0.04, 0.0, s), 0.24 * scale, 0.09 * scale, 0.13 * scale, col, yaw=yaw, mat=1)
            mb.tube(P(0.0, 0.08, s), P(0.02, 0.52, s), 0.085 * scale, 0.098 * scale, col, n=10, mat=1)
            mb.tube(P(0.02, 0.52, s), P(0.0, 1.02, s), 0.10 * scale, 0.115 * scale, col, n=10, mat=1)
        # Flared long coat skirt + sculpted torso + broad shoulders
        mb.lathe(cx, cz, [
            (0.28 * scale, y0 + 0.62 * scale), (0.24 * scale, y0 + 1.05 * scale),
            (0.22 * scale, y0 + 1.48 * scale), (0.28 * scale, y0 + 1.72 * scale), (0.14 * scale, y0 + 1.80 * scale),
        ], col, n=16, mat=1, scale_x=0.78, scale_z=1.18, yaw=yaw)
        # Neck, sculpted head, nose/brow ridge
        mb.tube(P(0.0, 1.76), P(0.02, 1.92), 0.085 * scale, 0.08 * scale, col, n=10, mat=1)
        mb.ellipsoid(P(0.02, 2.04), (0, 1, 0), 0.155 * scale, 0.135 * scale, 0.125 * scale, col, st=8, sl=14, mat=1)
        mb.sphere(P(0.14, 2.03), 0.032 * scale, col, st=4, sl=6, mat=1)
        if hat:
            mb.lathe(cx + scale * fx * 0.02, cz + scale * fz * 0.02,
                     [(0.23 * scale, y0 + 2.12 * scale), (0.15 * scale, y0 + 2.15 * scale), (0.14 * scale, y0 + 2.28 * scale)],
                     col, n=14, mat=1)
        # Articulated upper + lower arms + hands
        mb.sphere(P(0.0, 1.68, -0.26), 0.095 * scale, col, st=5, sl=8, mat=1)
        mb.tube(P(0.0, 1.68, -0.26), P(0.10, 1.32, -0.28), 0.082 * scale, 0.068 * scale, col, n=9, mat=1)
        mb.tube(P(0.10, 1.32, -0.28), P(0.24, 1.08, -0.24), 0.068 * scale, 0.055 * scale, col, n=9, mat=1)
        mb.sphere(P(0.0, 1.68, 0.26), 0.095 * scale, col, st=5, sl=8, mat=1)
        mb.tube(P(0.0, 1.68, 0.26), P(0.14, 1.38, 0.28), 0.082 * scale, 0.068 * scale, col, n=9, mat=1)
        mb.tube(P(0.14, 1.38, 0.28), P(0.36, 1.48, 0.22), 0.068 * scale, 0.052 * scale, col, n=9, mat=1)


# ---------------------------------------------------------------------------
# Asset 1: Warrior on a Horse (Alexander the Great) 22 m Fountain Monument
# ---------------------------------------------------------------------------

def build_warrior_fountain():
    mb = MeshBuilder()
    # Local origin (0, 0, 0) maps to (WX, terrain, WZ); faces ENE toward Stone Bridge
    YAW = -0.72  # facing NE toward Stone Bridge (+X east, -Z north -> atan2(-1, 1) ~ -0.78)

    # 1. Five wide concentric marble plinth steps (outer R = 14.8m -> 12.6m)
    for k in range(5):
        r_out = 14.8 - k * 0.44
        y_step = k * 0.18
        col = MARBLE_W if k % 2 == 0 else MARBLE_C
        mb.lathe(0.0, 0.0, [(r_out, y_step), (r_out, y_step + 0.18)], col, n=48, cap_bot=(k == 0))

    # 2. Circular fountain basin rim wall & water sheet (y = 0.90 -> 1.52)
    y_rim = 0.90
    mb.lathe(0.0, 0.0, [
        (12.55, y_rim), (12.65, y_rim + 0.10), (12.50, y_rim + 0.50), (12.68, y_rim + 0.60),
        (12.68, y_rim + 0.68), (11.45, y_rim + 0.68), (11.45, y_rim + 0.15),
    ], MARBLE_W, n=48, cap_bot=False, cap_top=False)
    # Reflective turquoise water surface inside basin + glowing underwater LED ring
    mb.lathe(0.0, 0.0, [(11.44, y_rim + 0.44), (11.44, y_rim + 0.48)], WATER_DEEP, n=48, mat=2, cap_bot=False)
    mb.lathe(0.0, 0.0, [(6.2, y_rim + 0.49), (6.5, y_rim + 0.49)], LED_CYAN, n=40, mat=2, light=1, cap_bot=False)
    mb.lathe(0.0, 0.0, [(9.8, y_rim + 0.49), (10.1, y_rim + 0.49)], LED_CYAN, n=48, mat=2, light=2, cap_bot=False)

    # 3. 32 parabolic translucent water-jet arcs springing from outer basin toward center
    for k in range(32):
        ang = math.tau * k / 32.0
        ca, sa = math.cos(ang), math.sin(ang)
        r_start, r_end = 10.6, 5.8
        segs = 7
        pts = []
        for s in range(segs + 1):
            t = s / segs
            r = r_start + (r_end - r_start) * t
            y = y_rim + 0.48 + 3.2 * (4.0 * t * (1.0 - t))
            pts.append((r * ca, y, r * sa))
        for s in range(segs):
            mb.tube(pts[s], pts[s + 1], 0.055, 0.045, WATER_JET, n=5, mat=2, light=3 if s % 2 == 0 else 0, cap0=False, cap1=False)

    # 4. Eight bronze lions: 4 seated outer rim lions + 4 inner striding basin lions
    for k in range(4):
        ang_out = YAW + k * math.pi / 2.0
        ox, oz = 12.95 * math.cos(ang_out), 12.95 * math.sin(ang_out)
        # Outer stone pedestal interrupting the basin rim with stepped cap
        mb.box(ox, 0.18, oz, 2.55, 1.60, 1.68, MARBLE_W, yaw=ang_out)
        mb.box(ox, 1.78, oz, 2.75, 0.16, 1.86, MARBLE_D, yaw=ang_out)
        add_lion(mb, ox, 1.94, oz, ang_out, scale=1.12, seated=True)

        ang_in = ang_out + math.pi / 4.0
        ix, iz = 8.4 * math.cos(ang_in), 8.4 * math.sin(ang_in)
        mb.box(ix, y_rim, iz, 2.6, 1.15, 1.5, MARBLE_C, yaw=ang_in)
        add_lion(mb, ix, y_rim + 1.15, iz, ang_in, scale=1.18, seated=False)

    # 5. Central oak-leaf sculpted bronze drum rising from basin water (y = 0.90 -> 2.75)
    mb.lathe(0.0, 0.0, [
        (3.85, y_rim), (3.95, y_rim + 0.35), (3.80, y_rim + 1.70), (3.95, y_rim + 1.85),
    ], BRONZE_D, n=36, mat=1, cap_bot=False)
    # Sculpted oak-leaf relief bosses around the bronze drum
    for k in range(28):
        a = math.tau * k / 28.0
        for row_y in (1.45, 2.15):
            mb.ellipsoid((3.90 * math.cos(a), row_y, 3.90 * math.sin(a)),
                         (math.cos(a), 0.3, math.sin(a)), 0.18, 0.30, 0.24, BRONZE, st=5, sl=8, mat=1)

    # 6. Eight bronze phalanx warriors standing around the gilded Vergina Sunburst drum (y = 2.75 -> 5.45)
    mb.lathe(0.0, 0.0, [(2.45, 2.75), (2.42, 5.45)], GOLD_REL, n=32, mat=1, light=4, cap_bot=False)
    # Sunburst rays sculpted around the golden drum
    for k in range(24):
        a = math.tau * k / 24.0
        mb.tube((2.42 * math.cos(a), 4.65, 2.42 * math.sin(a)),
                (2.58 * math.cos(a + 0.05), 3.05, 2.58 * math.sin(a + 0.05)), 0.07, 0.04, GOLD_REL, n=6, mat=1)
    for k in range(8):
        a = YAW + k * math.tau / 8.0 + math.pi / 8.0
        wx_, wz_ = 3.25 * math.cos(a), 3.25 * math.sin(a)
        add_phalanx_warrior(mb, wx_, 2.75, wz_, a, pose=k, scale=1.05)

    # 7. Authentically proportioned sturdy white-marble column with 3 sculpted relief drums & 2 bronze floral rings (y = 5.45 -> 10.65)
    mb.lathe(0.0, 0.0, [
        (2.48, 5.45), (2.58, 5.62), (2.32, 5.80), (2.26, 10.48), (2.38, 10.65)
    ], MARBLE_W, n=40, light=6, cap_bot=False)
    # Two dark-bronze floral/acanthus relief separator rings
    for y_band in (7.15, 8.92):
        mb.lathe(0.0, 0.0, [
            (2.28, y_band), (2.42, y_band + 0.10), (2.42, y_band + 0.52), (2.28, y_band + 0.62)
        ], BRONZE_D, n=40, mat=1, cap_bot=False, cap_top=False)
        for k in range(28):
            a = math.tau * k / 28.0
            mb.ellipsoid((2.44 * math.cos(a), y_band + 0.31, 2.44 * math.sin(a)),
                         (math.cos(a), 0, math.sin(a)), 0.11, 0.20, 0.17, BRONZE, st=4, sl=6, mat=1)
    # High-relief marble figure clusters on the 3 white drums
    for y_drum in (6.45, 8.32, 9.98):
        for k in range(22):
            a = math.tau * k / 22.0
            mb.ellipsoid((2.32 * math.cos(a), y_drum, 2.32 * math.sin(a)),
                         (0, 1, 0), 0.46, 0.15, 0.21, MARBLE_C, st=4, sl=6, light=6)

    # 8. Flared circular ribbed acanthus/lotus capital with 24 underside LED downlights (y = 10.65 -> 12.05)
    mb.lathe(0.0, 0.0, [
        (2.34, 10.65), (2.95, 10.90), (3.92, 11.22), (4.48, 11.45),
        (4.58, 11.52), (4.58, 12.02), (4.42, 12.05),
    ], MARBLE_W, n=48, light=7, cap_bot=False)
    # 24 sculpted radial lotus/acanthus ribs underneath the flared capital
    for k in range(24):
        a = math.tau * k / 24.0
        mb.tube((2.32 * math.cos(a), 10.72, 2.32 * math.sin(a)),
                (3.98 * math.cos(a), 11.30, 3.98 * math.sin(a)), 0.17, 0.08, MARBLE_D, n=6)
    # 24 circular LED downlights ringing the underside rim of the capital
    for k in range(24):
        a = math.tau * k / 24.0
        mb.sphere((4.16 * math.cos(a), 11.44, 4.16 * math.sin(a)), 0.12, LED_CYAN, st=4, sl=6, mat=2, light=5)

    # 9. Monumental bronze rearing horse & Alexander (true real-life ~12.8m sculpture -> ~24.8m total!)
    add_equestrian_statue(mb, 0.0, 12.05, 0.0, YAW, scale=1.24, rearing=True, col=BRONZE, col2=BRONZE_D)

    # Footprint ring (15m radius octagon) + hideBoxes suppressing legacy monument.py Warrior on a Horse
    ring = [(WX + 15.0 * math.cos(math.tau * i / 12), WZ + 15.0 * math.sin(math.tau * i / 12)) for i in range(12)]
    hide_boxes = [[WX - 15.5, -5.0, WZ - 15.5, WX + 15.5, 35.0, WZ + 15.5]]
    return write_ultra_asset(
        mb,
        "osm_square_warrior_fountain",
        WX, WZ, ring,
        address="Warrior on a Horse (Macedonia Square)",
        status="wave 1 pass 03",
        freestanding=True,
        elevation_mode="terrain_min",
        skirt=False,
        hide_boxes=hide_boxes,
        night_attr="_FIXTURE_ID",
        emission_linear=(0.55, 0.80, 1.0),
    )


# ---------------------------------------------------------------------------
# Asset 2: Dry-Deck Ground-Level Jet Fountain (OSM 1579814381) + Stone Bollards
# ---------------------------------------------------------------------------

def build_floor_fountain():
    mb = MeshBuilder()
    # Exact OSM area 1579814381 center & rotation toward Stone Bridge
    CX, CZ = 322.22, 118.74
    YAW = math.atan2(124.0 - 110.3, 310.5 - 325.5)  # long axis (~20.3m) along SW-NE
    L, W = 20.4, 10.0

    ca, sa = math.cos(YAW), math.sin(YAW)

    def loc(u, v):
        return (ca * u - sa * v, sa * u + ca * v)

    # Raised dark-granite perimeter kerb & inner recessed tile bed
    mb.box(0.0, 0.0, 0.0, L + 0.6, 0.08, W + 0.6, GRANITE_L, yaw=YAW)
    mb.box(0.0, 0.06, 0.0, L, 0.04, W, GRANITE_D, yaw=YAW)

    # 16 x 8 granite slab grid with subtle alternating tone
    nx, nz = 16, 8
    dx, dz = L / nx, W / nz
    for ix in range(nx):
        for iz in range(nz):
            u = -L / 2 + (ix + 0.5) * dx
            v = -W / 2 + (iz + 0.5) * dz
            px, pz = loc(u, v)
            tone = GRANITE_M if (ix + iz) % 2 == 0 else (138, 138, 136)
            mb.box(px, 0.09, pz, dx - 0.05, 0.025, dz - 0.05, tone, yaw=YAW)

    # 7 x 3 array of stainless-steel recessed nozzle rings + vertical water jet plumes + LED night rings
    for ix in range(7):
        for iz in range(3):
            u = -L * 0.39 + ix * (L * 0.78 / 6.0)
            v = -W * 0.30 + iz * (W * 0.60 / 2.0)
            px, pz = loc(u, v)
            mb.lathe(px, pz, [(0.24, 0.115), (0.24, 0.135), (0.14, 0.135)], STEEL, n=12, mat=1, cap_bot=False)
            mb.lathe(px, pz, [(0.13, 0.138), (0.13, 0.145)], LED_CYAN, n=10, mat=2, light=1, cap_bot=False)
            # Translucent dancing water jet column
            jh = 1.4 + 0.65 * math.sin(ix * 1.1 + iz * 1.7)
            mb.tube((px, 0.14, pz), (px, 0.14 + jh, pz), 0.055, 0.095, WATER_JET, n=8, mat=2, light=2)

    # 12 spherical stone bollards on cylindrical pedestals along both long edges (just like real photo!)
    for side in (-1, 1):
        for k in range(6):
            u = -L * 0.44 + k * (L * 0.88 / 5.0)
            v = side * (W * 0.5 + 0.65)
            px, pz = loc(u, v)
            mb.bollard_sphere(px, 0.04, pz, stone=GRANITE_L, dark=GRANITE_M)

    ring = [
        (CX + loc(-L / 2 - 1, -W / 2 - 1)[0], CZ + loc(-L / 2 - 1, -W / 2 - 1)[1]),
        (CX + loc(L / 2 + 1, -W / 2 - 1)[0], CZ + loc(L / 2 + 1, -W / 2 - 1)[1]),
        (CX + loc(L / 2 + 1, W / 2 + 1)[0], CZ + loc(L / 2 + 1, W / 2 + 1)[1]),
        (CX + loc(-L / 2 - 1, W / 2 + 1)[0], CZ + loc(-L / 2 - 1, W / 2 + 1)[1]),
    ]
    return write_ultra_asset(
        mb,
        "osm_square_floor_fountain",
        CX, CZ, ring,
        address="Macedonia Square Dry-Deck Fountain",
        status="wave 1 pass 01",
        freestanding=True,
        elevation_mode="terrain_mean",
        skirt=False,
        night_attr="_FIXTURE_ID",
        emission_linear=(0.45, 0.85, 1.0),
    )


# ---------------------------------------------------------------------------
# Asset 3: Macedonia Square Patterned Stone Plaza Paving & Perimeter Lamps
# ---------------------------------------------------------------------------

def build_plaza_paving():
    import shapely.geometry as sg

    mb = MeshBuilder()
    # Centered at Warrior on a Horse (WX, WZ), spanning the open pedestrian square
    poly = [
        (-46.0, -34.0),  # NW toward Officers' Hall
        (26.0, -56.0),   # N toward Vardar / Stone Bridge approach
        (56.0, -32.0),   # NE toward Stone Bridge / Telekom
        (48.0, 26.0),    # E toward City Gallery
        (8.0, 44.0),     # S toward Pelister
        (-34.0, 28.0),   # SW toward Ristic Palace
        (-48.0, -4.0),   # W toward Marriott
    ]
    plaza_shp = sg.Polygon(poly)

    # Dark mortar grout bed directly underneath the tessellated stone pavers
    mb.prism(poly, -0.08, 0.035, (118, 116, 112), top=True, bottom=False)

    # Authentic Skopje Macedonia Square stone-slab paver mosaic (aligned with square's ~42deg NE-SW axis!)
    # Each 2.15m x 2.15m granite slab has fine mortar joints and subtle natural stone tonal variation,
    # with subtle inlaid charcoal-grey ornamental borders & floral scrollwork bands (matching 019645e6 photo!)
    ang = -0.74
    ca, sa = math.cos(ang), math.sin(ang)
    tile = 2.15
    gap = 0.06
    stone_tones = [
        (210, 206, 198), (204, 200, 192), (216, 211, 202),
        (198, 195, 188), (213, 208, 199), (206, 203, 196),
    ]
    border_dark = (126, 126, 128)
    scroll_dark = (102, 104, 108)

    for iu in range(-28, 29):
        for iv in range(-26, 27):
            u = iu * tile
            v = iv * tile
            # Rotate into local plaza (x, z)
            wx = ca * u - sa * v
            wz = sa * u + ca * v
            r = math.hypot(wx, wz)
            if r < 14.3:
                continue  # under Warrior plinth
            if not plaza_shp.contains(sg.Point(wx, wz)):
                continue
            # Determine tile color: authentic subtle stone mosaic with ornamental grey bands & scrollwork
            h = (iu * 73856093 ^ iv * 19349663) & 255
            col = stone_tones[h % len(stone_tones)]
            # Subtle concentric ornamental grey stone bands around Warrior (15.5m & 25.5m)
            if 15.0 <= r <= 16.5 or 25.0 <= r <= 26.2:
                col = border_dark if (iu + iv) % 2 == 0 else (152, 150, 148)
            # Subtle promenade framing strips along the Stone Bridge / Makedonija St axis (v ~ +/- 5.5m)
            elif abs(abs(v) - 6.4) < 1.1 and abs(u) > 16.0:
                col = border_dark
            # Subtle geometric corner-scroll accents in the outer plaza quadrants
            elif 28.0 <= r <= 35.5 and ((abs(iu) % 6 == 0 and abs(iv) % 6 <= 1) or (abs(iv) % 6 == 0 and abs(iu) % 6 <= 1)):
                col = scroll_dark
            mb.box(wx, 0.036, wz, tile - gap, 0.014, tile - gap, col, yaw=ang)

    # 16 authentic 3-globe ornate vintage lampposts ringing the square (kept clear of dry-deck fountain!)
    lamp_positions = [
        (-36, -12), (-38, 6), (-26, 22), (-8, 34), (12, 34), (30, 24), (40, 8),
        (42, -12), (24, -44), (48, -24), (-6, -40), (-26, -28), (18, -14), (-18, 16),
        (26, -22), (44, -36),
    ]
    world_lamps = []
    for idx, (lx, lz) in enumerate(lamp_positions, start=1):
        mb.streetlamp_3globe(lx, 0.05, lz, h=4.8, light_id=idx)
        world_lamps.append((WX + lx, WZ + lz))

    # Ornate cast-iron & wood benches paired along the outer promenade
    for bx, bz, byaw in ((-32, -2, 0.2), (-22, 18, 0.7), (4, 32, 1.5), (26, 20, 2.2), (36, 2, 2.9), (-16, -32, -0.8)):
        mb.box(bx, 0.46, bz, 1.85, 0.07, 0.48, (112, 74, 46), yaw=byaw)
        mb.box(bx - 0.18 * math.sin(byaw), 0.78, bz + 0.18 * math.cos(byaw), 1.85, 0.38, 0.06, (112, 74, 46), yaw=byaw)
        for end in (-0.78, 0.78):
            mb.box(bx + end * math.cos(byaw), 0.05, bz + end * math.sin(byaw), 0.08, 0.45, 0.46, (38, 42, 46), yaw=byaw, mat=1)

    # Perimeter stone bollards along the western & southern promenade borders
    for k in range(10):
        t = k / 9.0
        bx = -42.0 + 14.0 * t
        bz = -24.0 + 48.0 * t
        mb.bollard_sphere(bx, 0.05, bz)

    ring = [(WX + x, WZ + z) for x, z in poly]
    return write_ultra_asset(
        mb,
        "osm_square_plaza_paving",
        WX, WZ, ring,
        address="Macedonia Square Paving & Perimeter Lamps",
        status="wave 1 pass 03",
        freestanding=True,
        elevation_mode="terrain_mean",
        skirt=False,
        lamps=world_lamps,
        night_attr="_FIXTURE_ID",
        emission_linear=(1.0, 0.84, 0.50),
    )


# ---------------------------------------------------------------------------
# Asset 4: North Approach Monuments (Goce Delcev, Dame Gruev, Justinian I, Gemidzii)
# ---------------------------------------------------------------------------

def build_statues_north():
    mb = MeshBuilder()
    # Anchor centered near Stone Bridge south approach (348.0, 96.0)
    CX, CZ = 348.0, 96.0

    def add_equestrian_pedestal(lx, lz, yaw, light_id):
        # Stepped travertine oval-ish pedestal with dark bronze relief wrap-around band (matching real photo!)
        mb.lathe(lx, lz, [
            (2.35, 0.0), (2.35, 0.28), (2.10, 0.36), (1.92, 0.65),
            (1.88, 2.25), (2.06, 2.40), (2.14, 2.75), (1.95, 2.95),
        ], TRAVERTINE, n=28, scale_x=1.28, scale_z=0.88, yaw=yaw)
        # Dark bronze bas-relief wrap band
        mb.lathe(lx, lz, [(1.94, 0.85), (1.96, 2.05)], BRONZE_D, n=28, mat=1,
                 scale_x=1.28, scale_z=0.88, yaw=yaw, cap_bot=False, cap_top=False)
        # 4 ground LED uplights around pedestal base
        for k in range(4):
            a = yaw + k * math.pi / 2 + math.pi / 4
            mb.sphere((lx + 2.8 * math.cos(a), 0.06, lz + 2.2 * math.sin(a)), 0.12, LED_WARM, st=4, sl=6, mat=2, light=light_id)
        add_equestrian_statue(mb, lx, 2.95, lz, yaw, scale=1.18, rearing=False, col=BRONZE_PAT, col2=BRONZE_D)

    # Goce Delcev (west of Stone Bridge axis) & Dame Gruev (east of Stone Bridge axis)
    bridge_yaw = -0.78  # facing SW toward Warrior on a Horse
    add_equestrian_pedestal(-9.5, -8.5, bridge_yaw + math.pi, 1)
    add_equestrian_pedestal(9.5, 8.5, bridge_yaw + math.pi, 2)

    # Tall Macedonian flagpole rising between Delcev & Gruev
    mb.tube((0.0, 0.0, 0.0), (0.0, 18.5, 0.0), 0.16, 0.07, STEEL, n=12, mat=1)
    mb.sphere((0.0, 18.65, 0.0), 0.18, GOLD_REL, st=6, sl=10, mat=1)
    # Waving Macedonian flag cloth with central golden sun + 8 radiating golden rays
    mb.quad((0.05, 15.2, 0.0), (4.0, 15.35, 0.35), (4.0, 17.85, 0.35), (0.05, 17.7, 0.0), FLAG_RED, double_sided=True)
    mb.sphere((2.0, 16.55, 0.18), 0.38, FLAG_GOLD, st=6, sl=10)
    for rx, ry in ((1.95, 0.0), (-1.95, 0.0), (0.0, 1.22), (0.0, -1.22), (1.9, 1.2), (-1.9, 1.2), (1.9, -1.2), (-1.9, -1.2)):
        mb.tube((2.0, 16.55, 0.18), (2.0 + rx, 16.55 + ry, 0.18 + rx * 0.088), 0.05, 0.11, FLAG_GOLD, n=6)

    # Justinian I seated white-marble monument on tall marble pedestal (near quay)
    jx, jz = -18.5, -18.0
    mb.box(jx, 0.0, jz, 3.8, 0.45, 3.8, MARBLE_C, yaw=-0.6)
    mb.box(jx, 0.45, jz, 2.8, 3.2, 2.8, MARBLE_W, yaw=-0.6)
    mb.box(jx, 3.65, jz, 3.1, 0.30, 3.1, MARBLE_D, yaw=-0.6)
    add_standing_figure(mb, jx, 3.95, jz, 2.3, scale=1.25, col=MARBLE_W, seated=True)

    # Gemidzii (Boatmen of Thessaloniki): 5 bronze patina figures on staggered travertine pedestals
    gx, gz = 18.0, -14.0
    mb.lathe(gx, gz, [(3.2, 0.0), (3.0, 0.35), (2.6, 0.55)], TRAVERTINE, n=24)
    offsets = [(0.0, 0.0, 1.35, True), (-1.1, 0.7, 0.85, False), (1.1, 0.6, 0.85, False),
               (-0.7, -0.9, 1.05, False), (0.9, -0.8, 1.15, False)]
    for k, (ox, oz, ph, hat) in enumerate(offsets):
        mb.lathe(gx + ox, gz + oz, [(0.55, 0.55), (0.52, 0.55 + ph)], MARBLE_W, n=14)
        add_standing_figure(mb, gx + ox, 0.55 + ph, gz + oz, 2.2 + 0.25 * k, scale=1.08, col=BRONZE_PAT, hat=hat)

    ring = [(CX - 22, CZ - 22), (CX + 22, CZ - 22), (CX + 22, CZ + 14), (CX - 22, CZ + 14)]
    return write_ultra_asset(
        mb,
        "osm_square_statues_north",
        CX, CZ, ring,
        address="Macedonia Square North Monuments (Delcev, Gruev, Justinian, Gemidzii)",
        status="wave 1 pass 01",
        freestanding=True,
        elevation_mode="terrain_min",
        skirt=False,
        night_attr="_FIXTURE_ID",
        emission_linear=(1.0, 0.86, 0.58),
    )


# ---------------------------------------------------------------------------
# Asset 5: South & West Perimeter Monuments (Tsar Samoil, Cento, Cupovski)
# ---------------------------------------------------------------------------

def build_statues_south():
    mb = MeshBuilder()
    # Anchor centered near Pelister / Ristic / Marriott south-west quadrant (268.0, 184.0)
    CX, CZ = 268.0, 184.0

    # 1. Tsar Samoil: monumental white marble seated figure on stepped pedestal (near Pelister, east side)
    sx, sz = 22.0, 8.0
    mb.box(sx, 0.0, sz, 4.6, 0.45, 4.6, MARBLE_C, yaw=-0.4)
    mb.box(sx, 0.45, sz, 3.8, 0.35, 3.8, MARBLE_W, yaw=-0.4)
    mb.box(sx, 0.80, sz, 2.9, 3.40, 2.9, MARBLE_W, yaw=-0.4)
    mb.box(sx, 4.20, sz, 3.3, 0.32, 3.3, MARBLE_D, yaw=-0.4)
    add_standing_figure(mb, sx, 4.52, sz, -1.9, scale=1.45, col=MARBLE_W, seated=True)
    for k in range(4):
        a = k * math.pi / 2 + 0.3
        mb.sphere((sx + 2.6 * math.cos(a), 0.12, sz + 2.6 * math.sin(a)), 0.12, LED_WARM, st=4, sl=6, mat=2, light=1)

    # 2. Metodija Andonov-Cento: tall marble column pedestal + bronze standing statesman
    mx, mz = -6.0, -8.0
    mb.lathe(mx, mz, [
        (2.4, 0.0), (2.4, 0.30), (1.9, 0.55), (1.35, 0.85), (1.28, 4.40), (1.55, 4.65), (1.45, 4.85)
    ], MARBLE_W, n=24)
    mb.lathe(mx, mz, [(1.34, 1.5), (1.36, 2.6)], BRONZE_D, n=24, mat=1, cap_bot=False, cap_top=False)
    add_standing_figure(mb, mx, 4.85, mz, -0.7, scale=1.55, col=BRONZE_PAT)
    mb.sphere((mx + 1.8, 0.10, mz - 1.2), 0.12, LED_WARM, st=4, sl=6, mat=2, light=2)

    # 3. Dimitrija Cupovski: bronze standing figure on travertine pedestal near Marriott corner
    dx_, dz_ = -26.0, -24.0
    mb.box(dx_, 0.0, dz_, 2.4, 0.35, 2.4, TRAVERTINE, yaw=0.3)
    mb.box(dx_, 0.35, dz_, 1.65, 2.65, 1.65, MARBLE_W, yaw=0.3)
    mb.box(dx_, 3.00, dz_, 1.85, 0.22, 1.85, MARBLE_D, yaw=0.3)
    add_standing_figure(mb, dx_, 3.22, dz_, 0.4, scale=1.32, col=BRONZE_D)
    mb.sphere((dx_ + 1.4, 0.10, dz_ + 1.1), 0.12, LED_WARM, st=4, sl=6, mat=2, light=3)

    ring = [(CX - 30, CZ - 28), (CX + 26, CZ - 28), (CX + 26, CZ + 14), (CX - 30, CZ + 14)]
    return write_ultra_asset(
        mb,
        "osm_square_statues_south",
        CX, CZ, ring,
        address="Macedonia Square South Monuments (Tsar Samoil, Cento, Cupovski)",
        status="wave 1 pass 01",
        freestanding=True,
        elevation_mode="terrain_min",
        skirt=False,
        night_attr="_FIXTURE_ID",
        emission_linear=(1.0, 0.86, 0.58),
    )


def main():
    build_warrior_fountain()
    build_floor_fountain()
    build_plaza_paving()
    build_statues_north()
    build_statues_south()


if __name__ == "__main__":
    main()
