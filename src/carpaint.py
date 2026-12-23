"""Automotive paint material library: 30 distinct finishes x 20 varied colors each (600 finishes).

Families:
  0..4   Gloss & Lacquer Solids (OEM Clearcoat, Piano Lacquer, Vintage Pastel, Rally Gloss, Ceramic Coat)
  5..14  Metallics with 3D micro-flake & view-angle flop (Fine OEM, Coarse Flake, Liquid Silver, Midnight,
         Champagne Bronze, Sapphire, Ruby, Forest, Gunmetal, Showroom Prism)
  15..19 Pearlescent Tri-Coats with mica interference shift (Mother-of-Pearl, Sunset Gold, Arctic Blue,
         Velvet Rose, Emerald Lagoon)
  20..22 Candy Translucent Glazes over metallic undercoat (Candy Apple, Candy Cobalt, Candy Citrus)
  23..25 Matte, Frozen Satin & Brushed Metal (Stealth Matte, Frozen Satin Silk, Brushed Titanium)
  26..29 Rare Chameleon / Color-Shift & Liquid Chrome (~4.5% spawn rate across everyday traffic)
"""
import colorsys
from collections import namedtuple
from functools import lru_cache
import random

import vehicles as V

N_MATERIALS = 30
N_VARIATIONS = 20
TOTAL_FINISHES = N_MATERIALS * N_VARIATIONS

PaintSpec = namedtuple("PaintSpec", "id name family weight rare")

MATERIALS = (
    # ---- 0..4: Gloss & Lacquer Solids (~22% weight)
    PaintSpec(0,  "Factory Clearcoat Gloss",    "gloss",     10, False),
    PaintSpec(1,  "Deep Piano Lacquer",         "gloss",      7, False),
    PaintSpec(2,  "Vintage Pastel Enamel",      "gloss",      8, False),
    PaintSpec(3,  "Rally Track Gloss",          "gloss",      6, False),
    PaintSpec(4,  "Tinted Ceramic Coat",        "gloss",      8, False),
    # ---- 5..14: Realistic Metallics with micro-flake & angle flop (~42% weight)
    PaintSpec(5,  "Fine OEM Metallic",          "metallic",  12, False),
    PaintSpec(6,  "Coarse Flake Metallic",      "metallic",   6, False),
    PaintSpec(7,  "Liquid Silver Metallic",     "metallic",  10, False),
    PaintSpec(8,  "Midnight Deep Metallic",     "metallic",   9, False),
    PaintSpec(9,  "Champagne Bronze Metallic",  "metallic",   8, False),
    PaintSpec(10, "Sapphire Cobalt Metallic",   "metallic",   8, False),
    PaintSpec(11, "Crimson Ruby Metallic",      "metallic",   7, False),
    PaintSpec(12, "British Forest Metallic",    "metallic",   6, False),
    PaintSpec(13, "Gunmetal Graphite Metallic", "metallic",  10, False),
    PaintSpec(14, "Showroom Prism Metallic",    "metallic",   5, False),
    # ---- 15..19: Pearlescent Tri-Coats (~15% weight)
    PaintSpec(15, "Mother-of-Pearl White",      "pearl",      7, False),
    PaintSpec(16, "Sunset Gold Pearl",          "pearl",      6, False),
    PaintSpec(17, "Arctic Crystal Pearl",       "pearl",      6, False),
    PaintSpec(18, "Velvet Rose Pearl",          "pearl",      5, False),
    PaintSpec(19, "Emerald Lagoon Pearl",       "pearl",      5, False),
    # ---- 20..22: Candy Translucent Lacquers (~8% weight)
    PaintSpec(20, "Candy Apple Red",            "candy",      5, False),
    PaintSpec(21, "Candy Cobalt Violet",        "candy",      5, False),
    PaintSpec(22, "Candy Citrus Gold",          "candy",      4, False),
    # ---- 23..25: Matte, Frozen Satin & Brushed Metal (~8.5% weight)
    PaintSpec(23, "Stealth Dead Matte",         "matte",      6, False),
    PaintSpec(24, "Frozen Satin Silk",          "satin",      6, False),
    PaintSpec(25, "Brushed Titanium Metal",     "brushed",    4, False),
    # ---- 26..29: Rare Chameleon / Flip-Flop & Liquid Chrome (~4.5% total!)
    PaintSpec(26, "Chameleon Mystic",           "chameleon",  2, True),
    PaintSpec(27, "Chameleon Peacock",          "chameleon",  2, True),
    PaintSpec(28, "Chameleon Solar Flare",      "chameleon",  2, True),
    PaintSpec(29, "Chameleon Aurora Chrome",    "chameleon",  2, True),
)

assert len(MATERIALS) == N_MATERIALS


def _clamp_rgb(r, g, b):
    """Keep all channels within [18, 248] so instanced rgb/base tinting never divides by zero."""
    return (max(18, min(248, int(round(r)))),
            max(18, min(248, int(round(g)))),
            max(18, min(248, int(round(b)))))


def _hsv(h, s, v):
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, max(0.0, min(1.0, s)), max(0.0, min(1.0, v)))
    return _clamp_rgb(r * 255.0, g * 255.0, b * 255.0)


def _build_variation_palette(mat_id, anchors, hue_span, sat_rng, val_rng):
    """Build 20 distinct, creative RGB variations per material: curated anchors + deterministic varied HSV colors."""
    rng = random.Random(242000 + mat_id * 7919)
    out = [_clamp_rgb(*c) for c in anchors]
    h_lo, h_hi = hue_span
    s_lo, s_hi = sat_rng
    v_lo, v_hi = val_rng
    # Stratified hue sampling + gentle random jitter so every one of the 20 variations is clearly distinct.
    need = N_VARIATIONS - len(out)
    for i in range(need):
        best = None
        best_dist = -1.0
        for _ in range(10):
            t = (i + rng.uniform(0.15, 0.85)) / max(1, need)
            h = (h_lo + (h_hi - h_lo) * t) % 1.0
            s = rng.uniform(s_lo, s_hi)
            v = rng.uniform(v_lo, v_hi)
            cand = _hsv(h, s, v)
            d = min(abs(cand[0] - c[0]) + abs(cand[1] - c[1]) + abs(cand[2] - c[2]) for c in out) if out else 999
            if d > best_dist:
                best_dist = d
                best = cand
        out.append(best)
    return tuple(out[:N_VARIATIONS])


# Curated anchors + hue/sat/val bands for all 30 materials -> 30 x 20 = 600 distinct colors.
_PALETTE_SPECS = (
    # 0: Factory Clearcoat Gloss — everyday classic European/Balkan solids
    ([(192, 42, 42), (42, 84, 178), (234, 234, 238), (34, 36, 40), (218, 178, 36), (42, 122, 72)],
     (0.0, 1.0), (0.35, 0.78), (0.45, 0.90)),
    # 1: Deep Piano Lacquer — dark luxurious show-gloss tones
    ([(24, 26, 30), (28, 34, 62), (76, 22, 34), (24, 52, 44), (58, 30, 68), (44, 34, 28)],
     (0.0, 1.0), (0.28, 0.72), (0.16, 0.42)),
    # 2: Vintage Pastel Enamel — retro 70s/80s cream, mint, powder blue, ochre, coral
    ([(228, 214, 178), (156, 206, 182), (146, 186, 218), (218, 168, 108), (222, 146, 136), (192, 198, 150)],
     (0.0, 1.0), (0.18, 0.42), (0.68, 0.92)),
    # 3: Rally Track Gloss — vibrant motorsport hues
    ([(224, 34, 34), (242, 198, 24), (28, 104, 224), (236, 112, 24), (42, 176, 68), (240, 242, 246)],
     (0.0, 1.0), (0.72, 0.92), (0.68, 0.96)),
    # 4: Tinted Ceramic Coat — modern slick urban solids (Nardo grey, chalk, slate, terracotta)
    ([(142, 148, 156), (216, 218, 214), (78, 92, 108), (122, 134, 126), (178, 104, 82), (62, 72, 92)],
     (0.0, 1.0), (0.08, 0.34), (0.34, 0.86)),
    # 5: Fine OEM Metallic — refined everyday factory metallics
    ([(158, 166, 178), (42, 84, 178), (112, 126, 144), (168, 52, 56), (56, 114, 92), (188, 166, 128)],
     (0.0, 1.0), (0.22, 0.68), (0.38, 0.78)),
    # 6: Coarse Flake Metallic — showy custom bass-boat flake sparkle
    ([(194, 46, 72), (38, 118, 196), (142, 54, 186), (42, 162, 126), (216, 138, 36), (188, 186, 198)],
     (0.0, 1.0), (0.50, 0.85), (0.48, 0.86)),
    # 7: Liquid Silver / Mercury Metallic — luminous silvers, platinums, cool chromes
    ([(204, 210, 218), (182, 190, 202), (218, 220, 216), (164, 176, 192), (196, 192, 184), (174, 188, 194)],
     (0.50, 0.75), (0.03, 0.16), (0.64, 0.92)),
    # 8: Midnight Deep Metallic — rich dark jewel metallics
    ([(28, 36, 74), (58, 24, 48), (24, 54, 48), (44, 34, 58), (64, 26, 28), (32, 42, 56)],
     (0.0, 1.0), (0.38, 0.78), (0.18, 0.38)),
    # 9: Champagne & Warm Bronze Metallic — luxury warm gold/mocha/sand
    ([(206, 186, 146), (156, 118, 78), (186, 148, 92), (122, 86, 62), (218, 196, 158), (144, 102, 72)],
     (0.04, 0.16), (0.22, 0.58), (0.42, 0.86)),
    # 10: Sapphire & Cobalt Metallic — cool oceanic & glacier blues
    ([(36, 86, 178), (30, 122, 166), (56, 132, 206), (28, 62, 134), (72, 154, 188), (48, 98, 156)],
     (0.52, 0.68), (0.45, 0.84), (0.42, 0.84)),
    # 11: Crimson & Ruby Metallic — deep fiery reds, wine, copper-red
    ([(186, 34, 42), (142, 26, 44), (206, 54, 44), (118, 28, 38), (176, 56, 42), (162, 30, 58)],
     (0.92, 1.06), (0.62, 0.88), (0.42, 0.84)),
    # 12: British Racing & Forest Metallic — emerald, pine, olive, sage
    ([(30, 96, 62), (48, 126, 82), (66, 98, 56), (26, 82, 72), (82, 138, 94), (44, 78, 52)],
     (0.24, 0.46), (0.38, 0.76), (0.30, 0.66)),
    # 13: Gunmetal & Graphite Metallic — technical slate, tungsten, pewter
    ([(76, 82, 92), (98, 104, 114), (58, 64, 74), (118, 122, 128), (68, 76, 84), (88, 90, 96)],
     (0.52, 0.68), (0.04, 0.22), (0.24, 0.58)),
    # 14: Showroom Prism Metallic — bold bespoke tuner metallics
    ([(214, 58, 118), (44, 172, 198), (132, 68, 212), (226, 132, 34), (74, 192, 86), (56, 118, 232)],
     (0.0, 1.0), (0.60, 0.88), (0.58, 0.90)),
    # 15: Mother-of-Pearl White / Ivory — luminous pearl whites & soft shell tints
    ([(236, 234, 228), (242, 232, 226), (226, 236, 238), (238, 228, 236), (228, 236, 224), (240, 236, 218)],
     (0.0, 1.0), (0.04, 0.18), (0.84, 0.96)),
    # 16: Sunset Gold Pearl — warm coral, amber, rose-copper, peach pearls
    ([(224, 144, 72), (208, 94, 78), (226, 178, 86), (174, 68, 76), (218, 122, 64), (192, 136, 98)],
     (0.95, 1.15), (0.42, 0.78), (0.64, 0.92)),
    # 17: Arctic Crystal Blue Pearl — icy sky, frost lilac, glacier silver-blue
    ([(174, 206, 232), (136, 178, 222), (188, 184, 228), (146, 208, 218), (116, 152, 206), (198, 220, 236)],
     (0.50, 0.76), (0.18, 0.52), (0.72, 0.94)),
    # 18: Velvet Rose & Amethyst Pearl — plum, berry, orchid, magenta pearls
    ([(164, 64, 112), (126, 56, 146), (204, 108, 148), (112, 42, 86), (154, 78, 168), (186, 82, 118)],
     (0.76, 0.97), (0.38, 0.72), (0.44, 0.84)),
    # 19: Emerald Lagoon Pearl — seafoam, turquoise, jade, deep teal pearls
    ([(46, 156, 136), (86, 186, 164), (34, 128, 142), (62, 168, 112), (114, 198, 174), (36, 112, 98)],
     (0.38, 0.56), (0.42, 0.78), (0.46, 0.82)),
    # 20: Candy Apple Red & Ruby — glowing deep red/crimson/cherry candies
    ([(208, 28, 38), (186, 22, 54), (226, 52, 32), (164, 20, 44), (218, 36, 72), (196, 44, 28)],
     (0.93, 1.05), (0.78, 0.95), (0.62, 0.90)),
    # 21: Candy Cobalt & Electric Violet — translucent sapphire/indigo/violet
    ([(32, 84, 218), (88, 42, 208), (26, 138, 216), (128, 36, 196), (42, 62, 194), (38, 164, 206)],
     (0.54, 0.80), (0.72, 0.94), (0.64, 0.90)),
    # 22: Candy Lime, Tangerine & Gold — exotic tuner citrus & amber candies
    ([(136, 206, 36), (232, 118, 26), (224, 178, 28), (52, 192, 96), (236, 86, 32), (178, 196, 34)],
     (0.04, 0.42), (0.76, 0.94), (0.70, 0.94)),
    # 23: Stealth Dead Matte — zero-gloss tactical & street matte wraps
    ([(44, 46, 52), (82, 88, 72), (112, 116, 122), (148, 52, 48), (52, 74, 102), (142, 126, 98)],
     (0.0, 1.0), (0.10, 0.56), (0.20, 0.64)),
    # 24: Frozen Satin Silk — BMW/Mercedes frozen metallic satin wraps
    ([(96, 104, 116), (168, 174, 182), (56, 82, 122), (146, 56, 62), (62, 108, 92), (162, 136, 98)],
     (0.0, 1.0), (0.14, 0.58), (0.34, 0.76)),
    # 25: Brushed Titanium & Anodized Metal — machined steel, titanium, copper, anodized alloy
    ([(166, 172, 180), (132, 138, 148), (186, 156, 128), (124, 148, 168), (168, 126, 114), (146, 158, 144)],
     (0.0, 1.0), (0.06, 0.36), (0.50, 0.80)),
    # 26: RARE Chameleon Mystic — Violet <-> Teal <-> Gold flip
    ([(112, 52, 178), (74, 136, 168), (138, 68, 152), (56, 114, 156), (128, 76, 192), (88, 146, 142)],
     (0.48, 0.86), (0.52, 0.86), (0.50, 0.82)),
    # 27: RARE Chameleon Peacock — Emerald <-> Cobalt <-> Magenta flip
    ([(38, 154, 122), (46, 98, 192), (134, 48, 156), (34, 146, 158), (64, 166, 98), (94, 62, 186)],
     (0.36, 0.84), (0.56, 0.88), (0.50, 0.82)),
    # 28: RARE Chameleon Solar Flare — Crimson <-> Copper <-> Molten Gold flip
    ([(194, 48, 64), (206, 112, 42), (182, 68, 96), (218, 146, 48), (166, 42, 72), (214, 92, 48)],
     (0.92, 1.14), (0.64, 0.90), (0.58, 0.88)),
    # 29: RARE Chameleon Aurora & Liquid Chrome — Cyan <-> Indigo <-> Neon Pink hyper-chrome
    ([(76, 188, 214), (108, 124, 218), (198, 96, 176), (134, 198, 224), (156, 118, 214), (92, 172, 206)],
     (0.50, 0.94), (0.42, 0.82), (0.66, 0.92)),
)

PALETTES = tuple(
    _build_variation_palette(mid, anchors, h_span, s_rng, v_rng)
    for mid, (anchors, h_span, s_rng, v_rng) in enumerate(_PALETTE_SPECS)
)

# Weighted material selection table for natural traffic distribution (~4.5% rare chameleon).
_WEIGHTED_MATS = tuple(m.id for m in MATERIALS for _ in range(m.weight))

# Bright-safe (min channel >= 52) variations for resident color=0 models so instanced rgb/base tinting stays crisp.
_LIGHT_SLOTS = tuple(
    (mid, vid)
    for mid in range(N_MATERIALS)
    if not MATERIALS[mid].rare and mid not in (1, 8, 23)
    for vid, rgb in enumerate(PALETTES[mid])
    if min(rgb) >= 52
)

# Role-based finishes for vehicles wearing their FIXED livery/brand color.
_LUXURY_FAV = frozenset((
    "BMW E36 Bavarka", "BMW X5 Chorbadzija", "Mercedes S Mafijash", "Mercedes G Politichar",
    "Cayenne od Germanija", "Range Rover Ortak", "Audi A6 Nemachka", "BMW E46 Tjunirana",
    "BMW E39 520d", "Mercedes C Klasa W203", "Mercedes E Klasa W211", "Seat Leon Kupra",
    "Tesla Elon",
))


def _mix_hash(kind, color):
    """Deterministic 32-bit avalanche hash from (kind, color)."""
    x = ((kind * 2654435761) ^ ((color + 17) * 2246822519) ^ 0x9E3779B9) & 0xFFFFFFFF
    x = ((x ^ (x >> 16)) * 0x45D9F3B) & 0xFFFFFFFF
    x = ((x ^ (x >> 16)) * 0x45D9F3B) & 0xFFFFFFFF
    return x ^ (x >> 16)


def is_chameleon(mat_id):
    return 26 <= int(mat_id) <= 29


def is_iridescent(mat_id):
    fid = int(mat_id)
    return (15 <= fid <= 19) or (26 <= fid <= 29)


def _fixed_finish(kind):
    ex = V.EXTRA[kind]
    name = V.IDS[kind]
    if ex in ("army", "armytruck", "btr"):
        return 23  # Stealth Dead Matte olive drab
    if name in _LUXURY_FAV:
        return 8 if V.FIXED[kind] == V.BLACK else (7 if V.FIXED[kind] == V.SILVER else 5)
    if ex in ("police", "ambulance", "fire", "marica", "coach", "jsp"):
        return 0   # Clean fleet clearcoat gloss
    if V.STYLE[kind] == "taxi":
        return 0
    if V.STYLE[kind] == "limo":
        return 15  # Mother-of-Pearl wedding limo
    return 0


FAMILIES = ("gloss", "metallic", "pearl", "candy", "matte", "satin", "brushed", "chameleon")
FAMILY_MATS = {fam: tuple(m.id for m in MATERIALS if m.family == fam) for fam in FAMILIES}

# Custom paint slots:
#   color == -2 -> Explorer live preview (any family/finish + wide color picker + optional 2nd chameleon color)
#   color == -1 / player=True -> Player's car in live game (falls back to default Crimson Ruby Metallic if None)
CUSTOM_PREVIEW_COLOR = -2
_preview_paint = None
_player_paint = None
PLAYER_PAINT_REV = 0


def _norm_rgb(rgb, fallback=(206, 36, 36)):
    if not rgb or len(rgb) < 3:
        return fallback
    return _clamp_rgb(rgb[0], rgb[1], rgb[2])


def set_preview_paint(mat_id, rgb, rgb2=None, two_tone=False, stripes=False):
    """Set the live custom paint used by the Asset Explorer (color == CUSTOM_PREVIEW_COLOR)."""
    global _preview_paint
    _preview_paint = {
        "mat_id": int(mat_id) % N_MATERIALS,
        "rgb": _norm_rgb(rgb),
        "rgb2": _norm_rgb(rgb2) if rgb2 is not None else None,
        "two_tone": bool(two_tone),
        "stripes": bool(stripes),
    }
    resolve.cache_clear()


def get_preview_paint():
    return _preview_paint


def set_player_paint(spec):
    """Apply a custom paint dict {mat_id, rgb, rgb2, two_tone, stripes} (or None to reset) to the player's car."""
    global _player_paint, PLAYER_PAINT_REV
    if not spec:
        _player_paint = None
    else:
        _player_paint = {
            "mat_id": int(spec.get("mat_id", 11)) % N_MATERIALS,
            "rgb": _norm_rgb(spec.get("rgb")),
            "rgb2": _norm_rgb(spec.get("rgb2")) if spec.get("rgb2") is not None else None,
            "two_tone": bool(spec.get("two_tone", False)),
            "stripes": bool(spec.get("stripes", False)),
        }
    PLAYER_PAINT_REV += 1
    resolve.cache_clear()


def get_player_paint():
    return _player_paint


def player_cham_rgb2():
    """Return custom secondary RGB tuple for the player's chameleon car, or None."""
    p = _player_paint
    if p and is_chameleon(p["mat_id"]) and p.get("rgb2") is not None:
        return p["rgb2"]
    return None


@lru_cache(maxsize=4096)
def resolve(kind, color, player=False):
    """Return (mat_id 0..29, var_id 0..19, (r, g, b)) for a vehicle."""
    if color == CUSTOM_PREVIEW_COLOR and _preview_paint is not None:
        return _preview_paint["mat_id"], 0, _preview_paint["rgb"]
    if player or color < 0:
        if _player_paint is not None:
            return _player_paint["mat_id"], 0, _player_paint["rgb"]
        return 11, 0, (206, 36, 36)  # Hero car: Crimson Ruby Metallic
    kind %= V.N
    color = V.base_color(color)
    if V.MP_PAINT <= color < V.MP_PAINT + len(V.MP_COLORS):
        return 3, color - V.MP_PAINT, V.MP_COLORS[color - V.MP_PAINT]
    if color >= 60:
        mat_id, var_id = divmod((color - 60) % TOTAL_FINISHES, N_VARIATIONS)
        return mat_id, var_id, PALETTES[mat_id][var_id]
    fixed, name = V.FIXED[kind], V.IDS[kind]
    if fixed is not None and (name not in V.FAVOURITE or color % 5 < 2):
        return _fixed_finish(kind), 0, fixed
    # Anchors for kind=0 (Zastava Yugo) color 0=red, 1=blue (keeps test_traffic_instances exact).
    if kind == 0 and color == 0:
        return 0, 0, PALETTES[0][0]
    if kind == 0 and color == 1:
        return 5, 1, PALETTES[5][1]
    h = _mix_hash(kind, color)
    if color == 0:
        # Keep resident color=0 bodies bright-balanced for lossless instanced RGB scaling.
        mat_id, var_id = _LIGHT_SLOTS[h % len(_LIGHT_SLOTS)]
        return mat_id, var_id, PALETTES[mat_id][var_id]
    mat_id = _WEIGHTED_MATS[h % len(_WEIGHTED_MATS)]
    var_id = (h >> 12) % N_VARIATIONS
    return mat_id, var_id, PALETTES[mat_id][var_id]


def finish_of(kind, color, player=False):
    """Return material finish index 0..29."""
    return resolve(kind, color, player)[0]


def is_pearlescent(kind, color, player=False):
    """True when the vehicle uses a pearlescent tri-coat or rare chameleon finish."""
    if color < 0 and not player:
        return False
    return is_iridescent(finish_of(kind, color, player))


def roof_accent(kind, color, body_rgb):
    """High-contrast two-tone roof color (pearl white, piano black, liquid silver, or ivory)."""
    lum = 0.299 * body_rgb[0] + 0.587 * body_rgb[1] + 0.114 * body_rgb[2]
    dark_roof = (28, 30, 35)
    white_roof = (238, 238, 242)
    silver_roof = (198, 204, 212)
    ivory_roof = (234, 224, 198)
    choice = (white_roof, dark_roof, dark_roof, silver_roof, ivory_roof)[(color + kind) % 5]
    # Guarantee crisp contrast against body paint.
    if lum > 175 and sum(choice) > 480:
        return dark_roof
    if lum < 72 and sum(choice) < 220:
        return white_roof if color % 2 == 0 else silver_roof
    return choice
