"""Bronze and marble figures shared by the Centar monuments: lions, phalanx soldiers, riders, standing and seated men."""
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from square_kit import MeshBuilder  # noqa: E402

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
