"""First-person hero arms, articulated 5-finger hands, cigarette, and smoke for the Yugo cockpit view.

Each playable hero in characters.LIKOVI gets its own extra high-LOD skinned arm/hand mesh
matching its skin tone, arm build, sleeves/cuffs, gloves (Kumplung), or wristband (Fitka).
Stances switch randomly every 10-15 seconds between two-handed grip, left-hand-only grip,
and left arm propped on the left window while steering with the right hand.
"""
import math
import random

import numpy as np
import pyray as rl

import characterart
import characters
import fastpath
import vehicles

ffi = rl.ffi

# Driving stances
TWO_HANDS = 0
LEFT_ONLY = 1
WINDOW_CIG = 2
STANCE_NAMES = ("two_hands", "left_only", "window_cig")

# Punchy honk reactions (right arm)
HONK_NONE = 0
HONK_SLAM = 1      # angrily slamming/pounding the steering wheel horn pad
HONK_BIRD = 2      # flipping the middle finger toward the windshield
HONK_NAMES = ("none", "slam", "bird")
HONK_SLAM_DUR = 0.96
HONK_BIRD_DUR = 1.15

STANCE_MIN_S = 10.0
STANCE_MAX_S = 15.0
TRANSITION_S = 0.70

# Canonical 3D cockpit camera matching cockpit.py's 1672x941 plate and steering wheel.
# ARM_PAD expands the offscreen arm render frustum and draw quad identically around the
# controls center so arms extend well past every screen edge and never show cutouts.
ASPECT = 1672.0 / 941.0
FOVY = 48.0
TAN_HALF_Y = math.tan(math.radians(FOVY * 0.5))
ARM_PAD = 1.65
FOVY_CAM = math.degrees(2.0 * math.atan(ARM_PAD * TAN_HALF_Y))
WHEEL_Z = -0.65
WHEEL_U, WHEEL_V = 0.311, 0.949
WHEEL_R_V = 0.325

_FEMALE_KEYS = frozenset({
    "maca", "influenserka", "tetkica", "baba",
    "fitka", "shmizla", "administratorka", "nastavnica",
})
_NAIL_POLISH = {
    "shmizla": (238, 72, 138),
    "maca": (212, 34, 48),
    "influenserka": (228, 146, 154),
    "administratorka": (148, 34, 62),
    "nastavnica": (208, 128, 132),
    "fitka": (236, 118, 96),
}
_BRACELET_KEYS = frozenset({"shmizla", "maca", "influenserka", "administratorka"})
_WATCH_KEYS = frozenset({"mile", "doktor", "pandur", "dedo"})

# Bone layout per arm (19 bones each -> 38 total, plus 1 bone for the cigarette = 39 bones)
_ARM_BONES = (
    "upper", "fore", "palm",
    "thumb0", "thumb1",
    "index0", "index1", "index2",
    "middle0", "middle1", "middle2",
    "ring0", "ring1", "ring2",
    "pinky0", "pinky1", "pinky2",
)
BONES = tuple(f"L_{b}" for b in _ARM_BONES) + tuple(f"R_{b}" for b in _ARM_BONES) + ("cig",)
BONE_ID = {name: i for i, name in enumerate(BONES)}

_KEY_LIGHT = np.array([-0.35, 0.72, 0.60], np.float32)
_KEY_LIGHT /= np.linalg.norm(_KEY_LIGHT)
_FILL_LIGHT = np.array([0.65, 0.25, 0.45], np.float32)
_FILL_LIGHT /= np.linalg.norm(_FILL_LIGHT)
_RIM_LIGHT = np.array([-0.55, 0.50, -0.66], np.float32)
_RIM_LIGHT /= np.linalg.norm(_RIM_LIGHT)
_LIGHTS = np.stack((_KEY_LIGHT, _FILL_LIGHT, _RIM_LIGHT)).astype(np.float32)


def _unit(v):
    if v.ndim == 1:
        return v / max(math.sqrt(float(v.dot(v))), 1e-6)
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.maximum(n, 1e-6)


def _basis_from_dir(axis_y, hint_z):
    """Right-handed orthonormal 3x3 basis with local +Y = axis_y and local +Z near hint_z."""
    yx, yy, yz = map(float, axis_y)                          # plain floats: np.cross on single vectors costs 70 us a call
    k = 1.0 / max(math.sqrt(yx * yx + yy * yy + yz * yz), 1e-6)
    yx, yy, yz = yx * k, yy * k, yz * k
    hx, hy, hz = map(float, hint_z)
    xx, xy, xz = yy * hz - yz * hy, yz * hx - yx * hz, yx * hy - yy * hx
    n = math.sqrt(xx * xx + xy * xy + xz * xz)
    if n < 1e-5:
        xx, xy, xz = 0.0, yz, -yy
        n = math.sqrt(xy * xy + xz * xz)
    k = 1.0 / max(n, 1e-6)
    xx, xy, xz = xx * k, xy * k, xz * k
    zx, zy, zz = xy * yz - xz * yy, xz * yx - xx * yz, xx * yy - xy * yx
    k = 1.0 / max(math.sqrt(zx * zx + zy * zy + zz * zz), 1e-6)
    return np.array(((xx, yx, zx * k), (xy, yy, zy * k), (xz, yz, zz * k)), np.float32)


def _rot_x(deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return np.array(((1.0, 0.0, 0.0), (0.0, c, s), (0.0, -s, c)), np.float32)


def _rot_z(deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return np.array(((c, -s, 0.0), (s, c, 0.0), (0.0, 0.0, 1.0)), np.float32)


def _uv_to_3d(u, v, z):
    d = -z
    full_h = 2.0 * d * TAN_HALF_Y
    full_w = full_h * ASPECT
    return np.array([(u - 0.5) * full_w, (0.5 - v) * full_h, z], np.float32)


def _project_to_plate_uv(pt3):
    d = max(0.05, float(-pt3[2]))
    full_h = 2.0 * d * TAN_HALF_Y
    full_w = full_h * ASPECT
    return float(0.5 + pt3[0] / full_w), float(0.5 - pt3[1] / full_h)


def _blend_basis(f0, f1, u):
    """Smoothly blend two orthonormal 3x3 frames and re-orthonormalize."""
    y = _unit(f0[:, 1] * (1.0 - u) + f1[:, 1] * u)
    z = _unit(f0[:, 2] * (1.0 - u) + f1[:, 2] * u)
    return _basis_from_dir(y, z)


def _solve_arm_ik(shoulder, wrist, l_upper, l_fore, pole_hint):
    d_vec = wrist - shoulder
    dist = float(np.linalg.norm(d_vec))
    max_d = (l_upper + l_fore) * 0.995
    min_d = abs(l_upper - l_fore) + 0.02
    dist_c = max(min_d, min(max_d, dist))
    dir_sw = d_vec / max(dist, 1e-6)
    cos_a = (l_upper * l_upper + dist_c * dist_c - l_fore * l_fore) / (2.0 * l_upper * dist_c)
    cos_a = max(-1.0, min(1.0, cos_a))
    sin_a = math.sqrt(max(0.0, 1.0 - cos_a * cos_a))
    p = pole_hint - dir_sw * float(np.dot(pole_hint, dir_sw))
    pn = float(np.linalg.norm(p))
    p = p / pn if pn > 1e-5 else np.array([0.0, -1.0, 0.0], np.float32)
    return shoulder + dir_sw * (l_upper * cos_a) + p * (l_upper * sin_a)


def hero_arm_style(lik_idx):
    """Extract per-hero arm/sleeve/hand/skin styling from characterart for any hero in characters.LIKOVI."""
    arch = 100 + (lik_idx % len(characters.LIKOVI))
    index = characterart.DESIGNS[arch]
    key, _, sc, *_ = characterart._CAST[index]
    look = characterart._ALL_LOOKS.get(key)
    outfit = look.outfit if look else ""
    top, trim, _, _, _, skin = characterart._PALETTES[index]
    midriff = index == 9 or outfit == "crop"
    sleeve = skin if index in (6, 9) or midriff else trim if index in (7, 8) or outfit == "vest" else top
    bare_fore = index in (3, 6, 7, 8, 9) or outfit in ("shirt", "crop", "tee", "shorts", "apron") or key == "pandur"
    wide = 1.42 if key == "bilder" else 1.21 if index in (3, 5, 7, 8) or key == "pandur" else 0.94
    cuff = trim if index in (1, 4, 5) else sleeve
    hand_col = "2e2926" if index == 5 else skin  # kumplung wears dark gloves
    wear = 0.14 if key in ("baba", "dedo") or index == 0 else 0.10 if key in ("radnik", "burek", "boza") or index == 5 else 0.045
    female = key in _FEMALE_KEYS
    kid = key in ("mali", "palavko")
    glove = index == 5
    skin_rgb = np.array(characterart.rgb(skin), np.float32)
    if glove:
        nail_col = None
        nail_len = 0.0
        nail_gloss = False
    elif key in _NAIL_POLISH:
        nail_col = np.array(_NAIL_POLISH[key], np.float32)
        nail_len = 1.48 if key in ("shmizla", "maca", "influenserka", "administratorka") else 1.18
        nail_gloss = True
    elif female:
        nail_col = np.clip(skin_rgb * 0.90 + np.array([34.0, 26.0, 28.0], np.float32), 0, 255)
        nail_len = 0.95
        nail_gloss = False
    else:
        nail_col = np.clip(skin_rgb * 0.92 + np.array([26.0, 20.0, 18.0], np.float32), 0, 255)
        nail_len = 0.68
        nail_gloss = False
    if female:
        arm_slim = 0.83 if key in ("maca", "influenserka", "fitka", "shmizla") else 0.89 if key in ("administratorka", "nastavnica") else 0.95
        palm_w_mul = 0.86
        finger_r_mul = 0.85
        finger_len_mul = 1.06
    elif kid:
        arm_slim = 0.84
        palm_w_mul = 0.88
        finger_r_mul = 0.88
        finger_len_mul = 0.96
    elif key == "bilder":
        arm_slim = 1.10
        palm_w_mul = 1.12
        finger_r_mul = 1.10
        finger_len_mul = 1.00
    else:
        arm_slim = 1.00
        palm_w_mul = 1.04 if wide > 1.1 else 0.98
        finger_r_mul = 1.04 if wide > 1.1 else 0.98
        finger_len_mul = 1.00
    return dict(
        lik=lik_idx % len(characters.LIKOVI),
        key=key,
        scale=float(sc),
        wide=float(wide),
        female=bool(female),
        kid=bool(kid),
        arm_slim=float(arm_slim),
        palm_w_mul=float(palm_w_mul),
        finger_r_mul=float(finger_r_mul),
        finger_len_mul=float(finger_len_mul),
        skin=skin_rgb,
        hand=np.array(characterart.rgb(hand_col), np.float32),
        sleeve=np.array(characterart.rgb(sleeve), np.float32),
        cuff=np.array(characterart.rgb(cuff), np.float32),
        bare_fore=bool(bare_fore),
        short_sleeve=bool(look and bare_fore and sleeve != skin),
        bare_arm=(sleeve == skin),
        wear=float(wear),
        glove=bool(glove),
        wristband=(index == 9),
        bracelet=(key in _BRACELET_KEYS),
        watch=(key in _WATCH_KEYS),
        nail_col=nail_col,
        nail_len=float(nail_len),
        nail_gloss=bool(nail_gloss),
    )


def _loft_skinned(rings, sides, cap_start=False, cap_end=False):
    """Loft a smooth 3D tube with 2-bone linear blend skinning weights.

    Each ring is (center, frame3x3, rx, rz, color3, tile, bone_a_id, bone_b_id, weight_b).
    Returns (pos, nrm, uv, col, ba, bb, wb, is_ember).
    """
    n_r = len(rings)
    theta = np.linspace(0.0, math.tau, sides + 1, dtype=np.float32)
    ct, st = np.cos(theta), np.sin(theta)
    P = np.empty((n_r, sides + 1, 3), np.float32)
    centers = np.empty((n_r, 3), np.float32)
    for i, (ctr, fr, rx, rz, *_rest) in enumerate(rings):
        centers[i] = ctr
        local = np.stack((rx * ct, np.zeros_like(ct), rz * st), axis=-1)
        P[i] = local @ fr.T + ctr
    d_theta = np.gradient(P, axis=1)
    d_row = np.gradient(P, axis=0)
    N = _unit(np.cross(d_theta, d_row))
    N = np.where(((N * (P - centers[:, None, :])).sum(-1, keepdims=True)) < 0, -N, N)
    N[:, 0] = N[:, -1] = _unit(N[:, 0] + N[:, -1])

    pos, nrm, uvs, cols, ba, bb, wb = [], [], [], [], [], [], []
    for s in range(n_r - 1):
        tile = rings[s][5]
        v0 = s / max(1, n_r - 1)
        v1 = (s + 1) / max(1, n_r - 1)
        tv0 = (tile // 4 + 0.045 + (1.0 - v0) * 0.91) / 2.0
        tv1 = (tile // 4 + 0.045 + (1.0 - v1) * 0.91) / 2.0
        for k in range(sides):
            u0 = (tile % 4 + 0.045 + (k / sides) * 0.91) / 4.0
            u1 = (tile % 4 + 0.045 + ((k + 1) / sides) * 0.91) / 4.0
            for tri in (
                ((s, k, u0, tv0), (s + 1, k, u0, tv1), (s, k + 1, u1, tv0)),
                ((s, k + 1, u1, tv0), (s + 1, k, u0, tv1), (s + 1, k + 1, u1, tv1)),
            ):
                for r_i, c_i, uu, vv in tri:
                    ring = rings[r_i]
                    pos.append(P[r_i, c_i])
                    nrm.append(N[r_i, c_i])
                    uvs.append((uu, vv))
                    cols.append(ring[4])
                    ba.append(ring[6])
                    bb.append(ring[7])
                    wb.append(ring[8])

    if cap_start:
        ring = rings[0]
        c0, n0 = ring[0], -ring[1][:, 1]
        tu = (ring[5] % 4 + 0.5) / 4.0
        tv = (ring[5] // 4 + 0.5) / 2.0
        for k in range(sides):
            for p_pt, n_pt in ((c0, n0), (P[0, k], N[0, k]), (P[0, k + 1], N[0, k + 1])):
                pos.append(p_pt); nrm.append(n_pt); uvs.append((tu, tv))
                cols.append(ring[4]); ba.append(ring[6]); bb.append(ring[7]); wb.append(ring[8])
    if cap_end:
        ring = rings[-1]
        ce, ne = ring[0], ring[1][:, 1]
        tu = (ring[5] % 4 + 0.5) / 4.0
        tv = (ring[5] // 4 + 0.5) / 2.0
        for k in range(sides):
            for p_pt, n_pt in ((ce, ne), (P[-1, k + 1], N[-1, k + 1]), (P[-1, k], N[-1, k])):
                pos.append(p_pt); nrm.append(n_pt); uvs.append((tu, tv))
                cols.append(ring[4]); ba.append(ring[6]); bb.append(ring[7]); wb.append(ring[8])

    return (
        np.array(pos, np.float32),
        np.array(nrm, np.float32),
        np.array(uvs, np.float32),
        np.array(cols, np.float32),
        np.array(ba, np.int16),
        np.array(bb, np.int16),
        np.array(wb, np.float32),
    )


def _rest_bones(sc):
    """Canonical rest-pose transforms for both arms, 10 fingers, and cigarette."""
    l_upper = 0.31 * sc
    l_fore = 0.27 * sc
    palm_len = 0.088 * sc
    palm_w = 0.044 * sc
    I = np.eye(3, dtype=np.float32)
    rest = {}

    for side, pfx in ((-1, "L_"), (1, "R_")):
        inner = -side
        # Place left and right rest arms separated in X so rest geometry never overlaps
        x0 = side * 0.50
        sh = np.array([x0, 0.0, 0.0], np.float32)
        el = sh + np.array([0.0, l_upper, 0.0], np.float32)
        wr = el + np.array([0.0, l_fore, 0.0], np.float32)
        rest[pfx + "upper"] = (I.copy(), sh)
        rest[pfx + "fore"] = (I.copy(), el)
        rest[pfx + "palm"] = (I.copy(), wr)

        # Thumb rest (2 segments)
        th_b = wr + np.array([0.90 * inner * palm_w, 0.36 * palm_len, -0.008 * sc], np.float32)
        rest[pfx + "thumb0"] = (I.copy(), th_b)
        rest[pfx + "thumb1"] = (I.copy(), th_b + np.array([0.0, 0.032 * sc, 0.0], np.float32))

        # 4 fingers rest (3 segments each)
        specs = (
            ("index",  0.72 * inner, 0.98, (0.036, 0.025, 0.019)),
            ("middle", 0.24 * inner, 1.02, (0.040, 0.028, 0.020)),
            ("ring",  -0.26 * inner, 0.98, (0.037, 0.025, 0.019)),
            ("pinky", -0.74 * inner, 0.90, (0.029, 0.020, 0.016)),
        )
        for fname, xf, yf, slens in specs:
            fb = wr + np.array([xf * palm_w, yf * palm_len, 0.0], np.float32)
            p = fb.copy()
            for j, sl in enumerate(slens):
                rest[f"{pfx}{fname}{j}"] = (I.copy(), p.copy())
                p = p + np.array([0.0, sl * sc, 0.0], np.float32)

    rest["cig"] = (I.copy(), np.zeros(3, np.float32))
    return rest


def build_hero_arm_mesh(lik_idx):
    """Build the shared close-up mesh for driving and first-person activities.

    Returns a dict with rest-pose arrays, rest bone transforms, and hero style metadata.
    """
    style = hero_arm_style(lik_idx)
    sc = 0.88 * style["scale"]
    wd = style["wide"] * style["arm_slim"]
    skin = style["skin"]
    hand_col = style["hand"]
    sleeve = style["sleeve"]
    cuff = style["cuff"]
    l_upper = 0.31 * sc
    l_fore = 0.27 * sc
    palm_len = 0.088 * sc
    palm_w = 0.044 * sc * style["palm_w_mul"]
    palm_t = 0.019 * sc * (0.90 if style["female"] else 1.0)
    r_sh = 0.062 * wd * sc
    r_bi = 0.056 * wd * sc
    r_el = 0.045 * wd * sc
    r_fo = 0.046 * wd * sc
    r_wr = 0.031 * sc * style["arm_slim"]
    f_rmul = style["finger_r_mul"]
    f_lmul = style["finger_len_mul"]

    rest = _rest_bones(sc)
    I = np.eye(3, dtype=np.float32)
    chunks = []
    nail_chunks = []

    def _arm_col_tile(t_a):
        if style["bare_arm"]:
            return skin, 7
        if style["short_sleeve"]:
            return (sleeve, 1) if t_a < 0.36 else (skin, 7)
        if style["bare_fore"]:
            return (sleeve, 1) if t_a < 0.52 else (skin, 7)
        if t_a > 0.90:
            return cuff, 2
        return sleeve, 1

    for side, pfx in ((-1, "L_"), (1, "R_")):
        b_up = BONE_ID[pfx + "upper"]
        b_fo = BONE_ID[pfx + "fore"]
        b_pa = BONE_ID[pfx + "palm"]
        sh = rest[pfx + "upper"][1]
        el = rest[pfx + "fore"][1]
        wr = rest[pfx + "palm"][1]

        # Continuous proximal torso/shoulder continuation -> upper arm -> elbow -> forearm -> wrist
        # Extending behind the shoulder ensures no open arm cutout is ever visible during bobbing or panning.
        arm_spec = (
            (sh - (el - sh) * 0.72,        r_sh * 1.18, r_sh * 1.24, 0.00, b_up, b_up, 0.0),
            (sh - (el - sh) * 0.32,        r_sh * 1.10, r_sh * 1.15, 0.00, b_up, b_up, 0.0),
            (sh,                           r_sh,        r_sh * 1.06, 0.00, b_up, b_up, 0.0),
            (sh + (el - sh) * 0.35,        r_bi,        r_bi * 1.05, 0.18, b_up, b_up, 0.0),
            (sh + (el - sh) * 0.72,        r_el * 1.08, r_el * 1.12, 0.36, b_up, b_fo, 0.15),
            (el,                           r_el,        r_el * 1.04, 0.50, b_up, b_fo, 0.50),
            (el + (wr - el) * 0.25,        r_fo,        r_fo * 1.04, 0.62, b_fo, b_fo, 0.0),
            (el + (wr - el) * 0.62,        r_fo * 0.84, r_fo * 0.88, 0.81, b_fo, b_fo, 0.0),
            (el + (wr - el) * 0.88,        r_wr * 1.06, r_wr * 0.92, 0.92, b_fo, b_pa, 0.25),
            (wr,                           r_wr * 1.02, r_wr * 0.78, 1.00, b_fo, b_pa, 0.55),
        )
        rings = []
        for pt, rx, rz, t_a, b0, b1, wb in arm_spec:
            col, tile = _arm_col_tile(t_a)
            if not style["bare_arm"] and not style["bare_fore"] and 0.88 <= t_a <= 0.94:
                rx *= 1.05
                rz *= 1.05
            rings.append((pt, I, rx, rz, col, tile, b0, b1, wb))
        chunks.append(_loft_skinned(rings, sides=24, cap_start=True, cap_end=False))

        # Fitka's wristband on right forearm
        if style["wristband"] and side == 1:
            w_pos = el + (wr - el) * 0.87
            w_col = np.array([39, 35, 49], np.float32)
            w_rings = [
                (w_pos + np.array([0.0, dy, 0.0], np.float32), I, r_wr * 1.14, r_wr * 1.02, w_col, 0, b_fo, b_fo, 0.0)
                for dy in (-0.012, 0.0, 0.012)
            ]
            chunks.append(_loft_skinned(w_rings, sides=14))

        # Slim metallic bracelet on left wrist for stylish female heroes
        if style["bracelet"] and side == -1:
            b_pos = el + (wr - el) * 0.90
            b_col = np.array([224, 188, 96], np.float32) if style["key"] in ("shmizla", "maca") else np.array([204, 210, 218], np.float32)
            b_rings = [
                (b_pos + np.array([0.0, dy * sc, 0.0], np.float32), I, r_wr * 1.15, r_wr * 0.96, b_col, 0, b_fo, b_pa, 0.25)
                for dy in (-0.0045, 0.0, 0.0045)
            ]
            chunks.append(_loft_skinned(b_rings, sides=14, cap_start=True, cap_end=True))

        # Classic wristwatch on left wrist
        if style["watch"] and side == -1:
            w_pos = el + (wr - el) * 0.88
            strap_col = np.array([46, 38, 34], np.float32) if style["key"] != "doktor" else np.array([175, 182, 188], np.float32)
            w_rings = [
                (w_pos + np.array([0.0, dy * sc, 0.0], np.float32), I, r_wr * 1.10, r_wr * 0.94, strap_col, 0, b_fo, b_pa, 0.20)
                for dy in (-0.009, 0.0, 0.009)
            ]
            chunks.append(_loft_skinned(w_rings, sides=14, cap_start=True, cap_end=True))
            # Dorsal watch bezel face
            dial_col = np.array([220, 224, 230], np.float32)
            d_rings = [
                (w_pos + np.array([0.0, dy * sc, r_wr * 0.96], np.float32), I, r_wr * 0.44 * r_m, r_wr * 0.16 * r_m, dial_col, 0, b_fo, b_pa, 0.20)
                for dy, r_m in ((-0.011, 0.65), (-0.005, 1.0), (0.005, 1.0), (0.011, 0.65))
            ]
            chunks.append(_loft_skinned(d_rings, sides=12, cap_start=True, cap_end=True))

        # Sculpted palm
        # Blend forearm rotation into the heel of the hand. The thumb pad and
        # knuckles then widen independently of the wrist as the palm cups.
        palm_rings = [(wr, I, r_wr*1.02, r_wr*.78, hand_col, 7, b_fo, b_pa, .55)]
        for t, width, thickness, heel, shade in (
                (.09,.80,1.08,-.06,.92), (.17,.86,1.12,-.08,.96),
                (.29,.94,1.15,-.12,1.), (.43,1.01,1.17,-.16,.98),
                (.56,1.04,1.10,-.13,.97), (.69,1.07,1.04,-.05,1.),
                (.81,1.08,1.03,0.,.99), (.91,1.06,1.02,0.,1.02),
                (.97,.97,.87,0.,.94), (1.025,.78,.62,0.,.88), (1.064,.49,.35,0.,.83)):
            ctr = wr+np.array((0.,t*palm_len,heel*palm_t),np.float32)
            palm_rings.append((ctr,I,palm_w*width,palm_t*thickness,hand_col*shade,
                               7,b_fo if t<.29 else b_pa,b_pa,min(1.,.55+t*2.)))
        chunks.append(_loft_skinned(palm_rings, sides=32, cap_end=True))
        # Thenar pad spans the base of the thumb even when opposed to the index.
        pad = []
        for t,w in ((.09,.24),(.22,.74),(.38,1.),(.52,.92),(.66,.62),(.72,.18)):
            center = wr+np.array((-side*palm_w*.58,palm_len*t,-palm_t*.56),np.float32)
            pad.append((center,I,palm_w*.48*w,palm_t*.83*w,hand_col,7,b_pa,BONE_ID[pfx+"thumb0"],.18*w))
        chunks.append(_loft_skinned(pad, sides=20, cap_start=True, cap_end=True))

        # 5 articulated fingers (4 x 3-segment + 1 x 2-segment thumb)
        finger_defs = (
            ("index",  (0.036, 0.025, 0.019), 0.0098),
            ("middle", (0.040, 0.028, 0.020), 0.0102),
            ("ring",   (0.037, 0.025, 0.019), 0.0094),
            ("pinky",  (0.029, 0.020, 0.016), 0.0080),
            ("thumb",  (0.032, 0.027),        0.0112),
        )
        nail_col = style["nail_col"]
        nail_len_k = style["nail_len"]
        for fname, slens, rb in finger_defs:
            base_r = rb * sc * f_rmul
            b0_id = BONE_ID[f"{pfx}{fname}0"]
            p = rest[f"{pfx}{fname}0"][1].copy()
            f_rings = [(p.copy(), I, base_r * 1.08, base_r * 1.02, hand_col, 7, b_pa, b0_id, 0.50)]
            last_b = b0_id
            last_seg = slens[-1] * sc
            for j, sl in enumerate(slens):
                bj = BONE_ID[f"{pfx}{fname}{j}"]
                bn = BONE_ID[f"{pfx}{fname}{j + 1}"] if j + 1 < len(slens) else bj
                seg_l = sl * sc * (f_lmul if j == len(slens) - 1 else 1.0)
                end_p = p + np.array([0.0, seg_l, 0.0], np.float32)
                # Fleshy pads alternate with narrow flexion folds. Blend through
                # each joint on both sides so a tight grip retains its volume.
                prev = BONE_ID[f"{pfx}{fname}{j-1}"] if j else b_pa
                for t,r,shade in ((.13,1.05,1.01),(.32,.97,.98),(.58,.98,1.),
                                  (.79,.96,.96),(.91,1.035,.91),(1.,1.08,1.)):
                    radius = base_r*(1.-.13*(j+t))*r
                    if bj==bn:
                        radius *= 1.-.16*max(0.,(t-.68)/.32)
                    pt = p+(end_p-p)*t
                    pt[2] -= .08*base_r*math.sin(math.pi*t)
                    if t<.32:
                        a,b,weight = prev,bj,.84
                    elif t>.75 and bj!=bn:
                        a,b,weight = bj,bn,(.06 if t<.9 else .26 if t<1. else .50)
                    else:
                        a,b,weight = bj,bj,0.
                    f_rings.append((pt,I,radius,radius*.92,hand_col*shade,7,a,b,weight))
                p = end_p
                last_b = bj
                last_seg = seg_l
            tip_r = base_r * (1.0 - 0.15 * len(slens))
            for f_step, r_mul in ((.23,.95),(.48,.81),(.69,.61),(.84,.33),(.9,.13)):
                f_rings.append((p + np.array([0.0, tip_r * f_step, 0.0], np.float32), I, tip_r * r_mul, tip_r * r_mul * 0.82, hand_col, 7, last_b, last_b, 0.0))
            chunks.append(_loft_skinned(f_rings, sides=22, cap_start=True, cap_end=True))

            # Sculpted dorsal fingernail plate (longer + painted for female heroes, subtle natural for bare males)
            if nail_col is not None:
                n_w = tip_r * (0.84 if style["female"] else 0.78)
                n_t = tip_r * 0.24
                n_start = p - np.array([0.0, last_seg * 0.46, 0.0], np.float32)
                n_tip = p + np.array([0.0, tip_r * nail_len_k, 0.0], np.float32)
                n_rings = []
                for t,w,z in ((0.,.45,.95),(.10,.86,1.02),(.31,1.,1.05),(.58,1.,1.02),
                              (.81,.94,.96),(.94,.77,.86),(1.,.39,.76)):
                    pt = n_start*(1.-t)+n_tip*t+np.array((0.,0.,tip_r*z),np.float32)
                    n_rings.append((pt,I,n_w*w,n_t*(.35+.53*w),nail_col,0,last_b,last_b,0.))
                nail_chunks.append(_loft_skinned(n_rings, sides=18, cap_start=True, cap_end=True))

    # Cigarette mesh on bone "cig" (local +Y along cigarette, anchor at 0)
    b_cig = BONE_ID["cig"]
    r_c = 0.0044
    col_filter = np.array([218, 152, 76], np.float32)
    col_paper = np.array([242, 238, 228], np.float32)
    col_ash = np.array([82, 78, 76], np.float32)
    col_ember = np.array([255, 112, 26], np.float32)
    cig_segs = (
        (-0.016, 0.010, r_c, r_c, col_filter, True, False),
        (0.010,  0.062, r_c, r_c, col_paper,  False, False),
        (0.062,  0.068, r_c, r_c * 0.95, col_ash, False, False),
        (0.068,  0.074, r_c * 0.95, r_c * 0.65, col_ember, False, True),
    )
    for y0, y1, r0, r1, col_c, cs, ce in cig_segs:
        c_rings = [
            (np.array([0.0, y0, 0.0], np.float32), I, r0, r0, col_c, 0, b_cig, b_cig, 0.0),
            (np.array([0.0, y1, 0.0], np.float32), I, r1, r1, col_c, 0, b_cig, b_cig, 0.0),
        ]
        chunks.append(_loft_skinned(c_rings, sides=10, cap_start=cs, cap_end=ce))

    all_chunks = chunks + nail_chunks
    pos = np.concatenate([c[0] for c in all_chunks], axis=0)
    nrm = np.concatenate([c[1] for c in all_chunks], axis=0)
    uv = np.concatenate([c[2] for c in all_chunks], axis=0)
    col = np.concatenate([c[3] for c in all_chunks], axis=0)
    ba = np.concatenate([c[4] for c in all_chunks], axis=0)
    bb = np.concatenate([c[5] for c in all_chunks], axis=0)
    wb = np.concatenate([c[6] for c in all_chunks], axis=0)
    n_body = sum(len(c[0]) for c in chunks)
    is_nail = np.zeros(len(pos), dtype=bool)
    is_nail[n_body:] = True
    is_ember = (col[:, 0] > 245) & (col[:, 2] < 50) & (~is_nail)
    return dict(
        style=style,
        sc=sc,
        rest=rest,
        pos=pos,
        nrm=nrm,
        uv=uv,
        col=col,
        ba=ba,
        bb=bb,
        wb=wb,
        is_ember=is_ember,
        is_nail=is_nail,
    )


def _wheel_grip_target(side, theta_rad):
    """Target (wrist_pos, hand_frame) for gripping the steering wheel rim at angle theta_rad (0=12 o'clock, +CW)."""
    d = -WHEEL_Z
    full_h = 2.0 * d * TAN_HALF_Y
    r_w = WHEEL_R_V * full_h
    center = _uv_to_3d(WHEEL_U, WHEEL_V, WHEEL_Z)
    radial_out = np.array([math.sin(theta_rad), math.cos(theta_rad), 0.0], np.float32)
    rim_pt = center + radial_out * r_w
    fore_origin = center + np.array([side * 0.24, -0.26, 0.56], np.float32)
    approach = _unit(rim_pt - fore_origin)
    dorsal = _unit(np.array([radial_out[0] * 0.35, radial_out[1] * 0.35 + 0.25, 0.85], np.float32))
    wrist = rim_pt - approach * 0.048 + dorsal * 0.012
    hand_y = _unit(approach * 0.85 + np.array([0.0, 0.0, -0.35], np.float32))
    return wrist, _basis_from_dir(hand_y, dorsal)


def _window_prop_target():
    """Target (wrist_pos, hand_frame) for left arm propped on the left window sill, clear of the steering wheel."""
    wrist = _uv_to_3d(0.015, 0.68, -0.44)
    hand_y = _unit(np.array([-0.18, 0.14, -0.97], np.float32))
    dorsal = _unit(np.array([-0.35, 0.91, 0.20], np.float32))
    return wrist, _basis_from_dir(hand_y, dorsal)


def _right_rest_target():
    """Off-screen resting target for the right arm when driving with only the left hand."""
    wrist = _uv_to_3d(0.56, 1.24, -0.46)
    hand_y = _unit(np.array([-0.10, -0.30, -0.94], np.float32))
    dorsal = _unit(np.array([0.25, 0.85, 0.45], np.float32))
    return wrist, _basis_from_dir(hand_y, dorsal)


def _horn_slam_target():
    """Target (wrist_pos, hand_frame) for angrily slamming the center horn pad of the Yugo steering wheel."""
    wrist = _uv_to_3d(WHEEL_U + 0.032, WHEEL_V - 0.035, WHEEL_Z + 0.035)
    hand_y = _unit(np.array([-0.38, 0.34, -0.86], np.float32))
    dorsal = _unit(np.array([0.15, 0.58, 0.80], np.float32))
    return wrist, _basis_from_dir(hand_y, dorsal)


def _bird_flip_target():
    """Target (wrist_pos, hand_frame) for flipping the middle finger toward the windshield (palm & curled fingers facing driver)."""
    wrist = _uv_to_3d(0.46, 0.63, -0.45)
    # Palm & curled fingers face inward toward the driver (-dorsal); back of hand faces forward toward the windshield (-Z)
    hand_y = _unit(np.array([-0.06, 0.91, -0.40], np.float32))
    dorsal = _unit(np.array([0.28, -0.34, -0.90], np.float32))
    return wrist, _basis_from_dir(hand_y, dorsal)


def _ease_out_back(t, s=1.85):
    t = max(0.0, min(1.0, t))
    u = t - 1.0
    return 1.0 + (s + 1.0) * (u ** 3) + s * (u ** 2)


def _honk_right_pose(kind, t, base_w, base_f):
    """Compute punchy right-arm (wrist, frame, gesture_weight, gesture_kind) during a honk reaction."""
    if kind == HONK_SLAM:
        tw, tf = _horn_slam_target()
        # Wind-up -> slam #1 -> bounce -> slam #2 -> angry press hold -> snappy return
        if t < 0.07:
            u = t / 0.07
            u = u * u
            wind_w = base_w * (1.0 - u) + (tw + np.array([0.04, 0.06, 0.11], np.float32)) * u
            return wind_w, _blend_basis(base_f, tf, u * 0.65), u, HONK_SLAM
        if t < 0.15:
            u = (t - 0.07) / 0.08
            u_p = u * u * u
            wind_w = tw + np.array([0.04, 0.06, 0.11], np.float32)
            return wind_w * (1.0 - u_p) + tw * u_p, _blend_basis(base_f, tf, 0.65 + 0.35 * u_p), 1.0, HONK_SLAM
        if t < 0.25:
            u = (t - 0.15) / 0.10
            lift = math.sin(math.pi * u)
            w = tw + np.array([0.015 * lift, 0.032 * lift, 0.068 * lift], np.float32)
            return w, tf, 1.0, HONK_SLAM
        if t < 0.33:
            u = (t - 0.25) / 0.08
            u_p = u * u
            lift_w = tw + np.array([0.01, 0.025, 0.055], np.float32)
            return lift_w * (1.0 - u_p) + tw * u_p, tf, 1.0, HONK_SLAM
        if t < 0.62:
            # Angry press with frustrated high-frequency tremor
            shake = np.array([0.0028 * math.sin(t * 62.0), 0.0025 * math.cos(t * 54.0), -0.008], np.float32)
            return tw + shake, tf, 1.0, HONK_SLAM
        u = min(1.0, (t - 0.62) / (HONK_SLAM_DUR - 0.62))
        e = u * u * (3.0 - 2.0 * u)
        return tw * (1.0 - e) + base_w * e, _blend_basis(tf, base_f, e), 1.0 - e, HONK_SLAM

    if kind == HONK_BIRD:
        tw, tf = _bird_flip_target()
        if t < 0.14:
            # Explosive whip-up with spring overshoot
            e = _ease_out_back(t / 0.14, s=2.1)
            w = base_w + (tw - base_w) * e
            f = _blend_basis(base_f, tf, min(1.0, max(0.0, e)))
            return w, f, min(1.0, t / 0.10), HONK_BIRD
        if t < 0.36:
            # Punchy angry jab forward toward the windshield
            u = (t - 0.14) / 0.22
            jab = math.sin(math.pi * u) ** 0.7
            w = tw + np.array([-0.008 * jab, 0.028 * jab, -0.055 * jab], np.float32)
            return w, tf, 1.0, HONK_BIRD
        if t < 0.84:
            # Proud angry hold with slight impatient shake
            u = (t - 0.36) / 0.48
            shake = np.array([0.004 * math.sin(t * 28.0), 0.003 * math.cos(t * 22.0), -0.006 * math.sin(u * math.pi)], np.float32)
            return tw + shake, tf, 1.0, HONK_BIRD
        u = min(1.0, (t - 0.84) / (HONK_BIRD_DUR - 0.84))
        e = u * u * (3.0 - 2.0 * u)
        return tw * (1.0 - e) + base_w * e, _blend_basis(tf, base_f, e), 1.0 - e, HONK_BIRD

    return base_w, base_f, 0.0, HONK_NONE


def _stance_targets(stance, track_rad):
    """Return (l_wrist, l_frame, l_window_k, r_wrist, r_frame) for a stance at wheel tracking angle track_rad."""
    if stance == TWO_HANDS:
        lw, lf = _wheel_grip_target(-1, math.radians(-56.0) + track_rad)
        rw, rf = _wheel_grip_target(1, math.radians(56.0) + track_rad)
        return lw, lf, 0.0, rw, rf
    if stance == LEFT_ONLY:
        lw, lf = _wheel_grip_target(-1, math.radians(-18.0) + track_rad)
        rw, rf = _right_rest_target()
        return lw, lf, 0.0, rw, rf
    # WINDOW_CIG
    lw, lf = _window_prop_target()
    rw, rf = _wheel_grip_target(1, math.radians(38.0) + track_rad)
    return lw, lf, 1.0, rw, rf


def _heli_stick_target(steer, pitch, now):
    """Target (wrist_pos, hand_frame) for right hand gripping the 40%-scale cyclic joystick."""
    # Rotor vibration micro-tremor so the stick feels alive
    vib_x = 0.0014 * math.sin(now * 27.0)
    vib_y = 0.0012 * math.cos(now * 31.0)
    u = WHEEL_U + 0.032 + steer * 0.018
    v = WHEEL_V + 0.012 - pitch * 0.045
    z = WHEEL_Z + 0.042 + pitch * 0.14
    wrist = _uv_to_3d(u, v, z) + np.array([vib_x, vib_y, 0.0], np.float32)
    hand_y = _unit(np.array([-0.42 + steer * 0.18, 0.24 - pitch * 0.40, -0.87], np.float32))
    dorsal = _unit(np.array([0.84, 0.42 - steer * 0.15, 0.34], np.float32))
    return wrist, _basis_from_dir(hand_y, dorsal)


def _heli_left_smoke_fidget(now):
    """Target (wrist_pos, hand_frame, puff_k, flick_k) for left hand smoking and fidgeting in the heli cabin."""
    # Relaxed idle base on the left side of the cabin with restless figure-8 fidget drift
    fidget_u = 0.018 * math.sin(now * 0.85) + 0.009 * math.sin(now * 2.15 + 0.7)
    fidget_v = 0.014 * math.cos(now * 1.15) + 0.006 * math.sin(now * 2.7)
    base_w = _uv_to_3d(0.068 + fidget_u, 0.78 + fidget_v, -0.46)
    roll = 0.18 * math.sin(now * 1.4 + 0.4)
    base_y = _unit(np.array([0.16 + 0.12 * math.sin(now * 1.1), 0.24 + 0.10 * math.cos(now * 1.6), -0.95], np.float32))
    base_d = _unit(np.array([-0.48 + roll, 0.84, 0.22], np.float32))
    base_f = _basis_from_dir(base_y, base_d)

    # Periodic cigarette drag/puff: lift toward mouth, hold briefly, then lower back
    puff_cycle = now % 9.5
    puff_k = 0.0
    if puff_cycle < 2.8:
        if puff_cycle < 0.85:
            t = puff_cycle / 0.85
            puff_k = t * t * (3.0 - 2.0 * t)
        elif puff_cycle < 1.85:
            puff_k = 1.0
        else:
            t = (puff_cycle - 1.85) / 0.95
            puff_k = 1.0 - t * t * (3.0 - 2.0 * t)

    # Periodic crisp ash-flick when not taking a drag
    flick_cycle = (now + 2.1) % 4.2
    flick_k = math.sin(math.pi * flick_cycle / 0.30) if (puff_k < 0.05 and flick_cycle < 0.30) else 0.0

    if puff_k > 0.001:
        puff_w = _uv_to_3d(0.205, 0.645, -0.34)
        puff_y = _unit(np.array([0.42, 0.56, -0.71], np.float32))
        puff_d = _unit(np.array([-0.68, 0.58, -0.45], np.float32))
        puff_f = _basis_from_dir(puff_y, puff_d)
        wrist = base_w * (1.0 - puff_k) + puff_w * puff_k
        frame = _blend_basis(base_f, puff_f, puff_k)
        return wrist, frame, puff_k, 0.0

    if flick_k > 0.001:
        flick_w = base_w + np.array([-0.008 * flick_k, -0.014 * flick_k, -0.006 * flick_k], np.float32)
        flick_y = _unit(base_y + np.array([-0.14 * flick_k, -0.28 * flick_k, 0.0], np.float32))
        return flick_w, _basis_from_dir(flick_y, base_d), 0.0, flick_k

    return base_w, base_f, 0.0, 0.0


def _lerp3(a, b, t):
    return (
        a[0] * (1.0 - t) + b[0] * t,
        a[1] * (1.0 - t) + b[1] * t,
        a[2] * (1.0 - t) + b[2] * t,
    )


def _add3(a, d):
    return (a[0] + d, a[1] + d * 0.9, a[2] + d * 0.65)


def _pose_arm_bones(posed, side, pfx, sc, shoulder, wrist, hand_frame, window_k=0.0,
                    finger_fx=None, honk_kind=HONK_NONE, honk_w=0.0):
    """Populate bone transforms for one arm + 5 animated fingers; returns (cig_anchor, cig_dir) for left arm."""
    l_upper = 0.31 * sc
    l_fore = 0.27 * sc
    palm_len = 0.088 * sc
    palm_w = 0.044 * sc
    fx = finger_fx or {}

    pole_wheel = np.array([side * 0.65, -0.78, 0.18], np.float32)
    pole_win = np.array([-0.85, -0.55, 0.15], np.float32)
    pole = _unit(pole_wheel * (1.0 - window_k) + pole_win * window_k) if side == -1 else pole_wheel
    if side == 1 and honk_w > 0.01:
        pole_honk = np.array([0.42, -0.88, 0.20], np.float32) if honk_kind == HONK_BIRD else np.array([0.78, -0.60, 0.15], np.float32)
        pole = _unit(pole * (1.0 - honk_w) + pole_honk * honk_w)
    elbow = _solve_arm_ik(shoulder, wrist, l_upper, l_fore, pole)

    u_dir = _unit(elbow - shoulder)
    f_dir = _unit(wrist - elbow)
    u_frame = _basis_from_dir(u_dir, hand_frame[:, 2])
    f_frame = _basis_from_dir(f_dir, hand_frame[:, 2])
    posed[pfx + "upper"] = (u_frame, shoulder)
    posed[pfx + "fore"] = (f_frame, elbow)
    posed[pfx + "palm"] = (hand_frame, wrist)

    hx, hy, hz = hand_frame[:, 0], hand_frame[:, 1], hand_frame[:, 2]
    inner = -side

    grip_tight = fx.get("grip_tight", 0.0)
    reach_open = fx.get("reach_open", 0.0)
    drum = fx.get("drum", (0.0, 0.0, 0.0, 0.0))
    win_sway = fx.get("win_sway", (0.0, 0.0))
    cig_flick = fx.get("cig_flick", 0.0)
    steer_bal = fx.get("steer_bal", 0.0)
    heli_stick = fx.get("heli_stick", False)

    if side == 1:
        if heli_stick:
            # Snug cylindrical grip around the helicopter cyclic joystick
            base_d = 10.0 * grip_tight
            curls = {
                "index":  _add3((78.0, 86.0, 62.0), base_d),
                "middle": _add3((82.0, 90.0, 66.0), base_d),
                "ring":   _add3((84.0, 92.0, 68.0), base_d),
                "pinky":  _add3((80.0, 86.0, 62.0), base_d),
            }
            splays = {"index": -2.0 * inner, "middle": 0.0, "ring": 2.0 * inner, "pinky": 5.0 * inner}
            th_curls = (42.0 + 8.0 * grip_tight, 46.0 + 8.0 * grip_tight)
        else:
            # Base right-hand wheel grip with dynamic steering/braking clench, reach uncurl, and idle rim tapping
            base_d = 14.0 * grip_tight - 26.0 * reach_open
            curls = {
                "index":  _add3((58.0, 62.0, 42.0), base_d - drum[0]),
                "middle": _add3((62.0, 66.0, 44.0), base_d - drum[1]),
                "ring":   _add3((64.0, 68.0, 45.0), base_d - drum[2]),
                "pinky":  _add3((62.0, 64.0, 42.0), base_d - drum[3]),
            }
            splays = {"index": -4.0 * inner, "middle": 0.0, "ring": 3.0 * inner, "pinky": 7.0 * inner}
            th_curls = (28.0 + 10.0 * grip_tight - 16.0 * reach_open, 32.0 + 10.0 * grip_tight - 16.0 * reach_open)

        if honk_w > 0.001:
            if honk_kind == HONK_SLAM:
                # Tight angry fist / heel-of-palm horn slam
                t_curls = {
                    "index":  (88.0, 96.0, 72.0),
                    "middle": (90.0, 98.0, 74.0),
                    "ring":   (90.0, 98.0, 74.0),
                    "pinky":  (86.0, 94.0, 70.0),
                }
                t_splays = {"index": -2.0 * inner, "middle": 0.0, "ring": 2.0 * inner, "pinky": 4.0 * inner}
                t_th = (46.0, 52.0)
            else:  # HONK_BIRD: middle finger ramrod straight, all other fingers tightly curled!
                t_curls = {
                    "index":  (95.0, 102.0, 74.0),
                    "middle": (-4.0, -2.0, -2.0),
                    "ring":   (96.0, 104.0, 74.0),
                    "pinky":  (94.0, 100.0, 72.0),
                }
                t_splays = {"index": -6.0 * inner, "middle": 0.0, "ring": 6.0 * inner, "pinky": 10.0 * inner}
                t_th = (52.0, 56.0)
            for k in curls:
                curls[k] = _lerp3(curls[k], t_curls[k], honk_w)
                splays[k] = splays[k] * (1.0 - honk_w) + t_splays[k] * honk_w
            th_curls = (
                th_curls[0] * (1.0 - honk_w) + t_th[0] * honk_w,
                th_curls[1] * (1.0 - honk_w) + t_th[1] * honk_w,
            )
    else:
        # Left hand: index & middle ALWAYS hold the cigarette snugly while subtly balancing/flicking;
        # ring, pinky, and thumb dynamically grip/relax/tap to match wheel turning, transitions, or window rest.
        on_wheel = 1.0 - window_k
        grip_d = (14.0 * grip_tight - 24.0 * reach_open) * on_wheel
        curls = {
            "index":  _add3(_lerp3((14.0, 16.0, 12.0), (10.0, 14.0, 10.0), window_k), -5.0 * cig_flick + 3.0 * steer_bal),
            "middle": _add3(_lerp3((18.0, 18.0, 14.0), (14.0, 18.0, 12.0), window_k), -5.0 * cig_flick + 3.0 * steer_bal),
            "ring":   _add3(_lerp3((64.0, 68.0, 46.0), (42.0, 48.0, 32.0), window_k), grip_d - drum[2] * on_wheel + win_sway[0] * window_k),
            "pinky":  _add3(_lerp3((66.0, 66.0, 44.0), (48.0, 52.0, 34.0), window_k), grip_d - drum[3] * on_wheel + win_sway[1] * window_k),
        }
        splays = {
            "index":  (-13.0 * on_wheel - 12.0 * window_k) * inner,
            "middle": 10.0 * inner,
            "ring":   (4.0 * on_wheel + 5.0 * window_k) * inner,
            "pinky":  (8.0 * on_wheel + 9.0 * window_k) * inner,
        }
        th_d = (10.0 * grip_tight - 14.0 * reach_open) * on_wheel
        th_curls = (
            26.0 * on_wheel + 18.0 * window_k + th_d,
            30.0 * on_wheel + 22.0 * window_k + th_d,
        )

    # Minigames use the same joints without inheriting the driver's cigarette pinch.
    if "object_curl" in fx:
        pressure = min(1.,max(0.,fx["object_curl"]))
        for i,k in enumerate(("index","middle","ring","pinky")):
            flex = min(1.,pressure*(1.+.045*i))
            curls[k] = _lerp3((8.+i*3,11.+i*3,6.+i*2),fx["grip_angles"],flex)
            splays[k] = (6.,2.,-2.,-7.)[i]*side*(1.-.86*pressure)
        if fx.get("point"):
            curls["index"] = (4.+pressure*8,6.+pressure*12,4.+pressure*5)
        th_curls = (12.+33.*pressure,9.+35.*pressure)
    else:
        pressure = min(1.,max(0.,.48+.38*grip_tight-.37*reach_open))
    # Oppose the thumb across the palm as the other fingers take the load.
    th_base = wrist + hx * ((.90-.085*pressure) * inner * palm_w) + hy * (.36*palm_len) - hz * (.008*sc)
    th_dir = _unit(hy*.72+hx*((.58-.43*pressure)*inner)-hz*(.31+.17*pressure))
    th_f = _basis_from_dir(th_dir, _unit(hz+hx*((.3+.64*pressure)*inner)))
    th_f0 = th_f @ _rot_x(th_curls[0])
    th_p1 = th_base + th_f0[:, 1] * (0.032 * sc)
    th_f1 = th_f0 @ _rot_x(th_curls[1])
    posed[pfx + "thumb0"] = (th_f0, th_base)
    posed[pfx + "thumb1"] = (th_f1, th_p1)

    # 4 fingers
    f_specs = (
        ("index",  0.72 * inner, 0.98, (0.036, 0.025, 0.019)),
        ("middle", 0.24 * inner, 1.02, (0.040, 0.028, 0.020)),
        ("ring",  -0.26 * inner, 0.98, (0.037, 0.025, 0.019)),
        ("pinky", -0.74 * inner, 0.90, (0.029, 0.020, 0.016)),
    )
    bases = {}
    for fname, xf, yf, slens in f_specs:
        fb = wrist + hx * (xf * palm_w) + hy * (yf * palm_len)
        bases[fname] = fb
        cur_f = hand_frame @ _rot_z(splays[fname])
        cur_p = fb
        for j, (sl, cd) in enumerate(zip(slens, curls[fname])):
            cur_f = cur_f @ _rot_x(cd)
            posed[f"{pfx}{fname}{j}"] = (cur_f, cur_p)
            cur_p = cur_p + cur_f[:, 1] * (sl * sc)

    if side == -1:
        # Attach cigarette right between the posed index & middle proximal phalanges so it tracks finger motion
        idx_f0, idx_p0 = posed["L_index0"]
        mid_f0, mid_p0 = posed["L_middle0"]
        cig_anchor = (idx_p0 + mid_p0) * 0.5 + (idx_f0[:, 1] + mid_f0[:, 1]) * (0.5 * 0.026 * sc) + hz * (0.002 * sc)
        d_wheel = _unit(hz * 0.55 + hy * 0.45 - hx * 0.52 + np.array([0.0, 0.35, 0.0], np.float32))
        d_win = _unit(np.array([0.28, 0.88 + 0.12 * cig_flick, -0.35], np.float32))
        cig_dir = _unit(d_wheel * (1.0 - window_k) + d_win * window_k)
        return cig_anchor, cig_dir
    return None, None


class CockpitArms:
    """Manages per-hero high-LOD cockpit arm meshes, 10-15s random stance switching, and cigarette smoke."""

    _SHADER = None

    @classmethod
    def _ensure_shader(cls):
        if cls._SHADER is not None:
            return cls._SHADER or None
        n_rows = len(BONES) * 3
        vs = f"""#version 330
in vec3 vertexPosition;
in vec2 vertexTexCoord;
in vec3 vertexNormal;
in vec4 vertexColor;
in vec4 vertexTangent;
uniform mat4 mvp;
uniform vec4 uBoneRows[{n_rows}];
uniform vec4 uArmLight;
out vec2 fragTexCoord;
out vec4 fragColor;
void main(){{
    int ba = int(vertexTangent.x + 0.5) * 3;
    int bb = int(vertexTangent.y + 0.5) * 3;
    float wb = vertexTangent.z;
    float wa = 1.0 - wb;
    vec4 r0 = uBoneRows[ba] * wa + uBoneRows[bb] * wb;
    vec4 r1 = uBoneRows[ba + 1] * wa + uBoneRows[bb + 1] * wb;
    vec4 r2 = uBoneRows[ba + 2] * wa + uBoneRows[bb + 2] * wb;
    vec4 p4 = vec4(vertexPosition, 1.0);
    vec3 pos = vec3(dot(r0, p4), dot(r1, p4), dot(r2, p4));
    vec3 nrm = vec3(dot(r0.xyz, vertexNormal), dot(r1.xyz, vertexNormal), dot(r2.xyz, vertexNormal));
    float nl = length(nrm);
    nrm = nl > 1e-6 ? nrm / nl : vec3(0.0, 1.0, 0.0);
    float nd_k = max(0.0, dot(nrm, normalize(vec3(-0.35, 0.72, 0.60))));
    float nd_f = max(0.0, dot(nrm, normalize(vec3(0.65, 0.25, 0.45))));
    float nd_r = max(0.0, dot(nrm, normalize(vec3(-0.55, 0.50, -0.66))));
    float shade = 0.58 + 0.36 * nd_k + 0.15 * nd_f + 0.06 * nd_r;
    int fl = int(vertexTangent.w + 0.5);
    if ((fl & 1) != 0 && uArmLight.z > 0.5) {{
        float k2 = nd_k * nd_k;
        shade += k2 * k2 * k2 * 0.28;
    }}
    float night_k = uArmLight.x;
    shade = (fl & 2) != 0 ? uArmLight.y : shade * night_k;
    fragColor = vec4(clamp(vertexColor.rgb * shade + vec3(6.0 / 255.0 * night_k), 0.0, 1.0), 1.0);
    fragTexCoord = vertexTexCoord;
    gl_Position = mvp * vec4(pos, 1.0);
}}
"""
        fs = """#version 330
in vec2 fragTexCoord;
in vec4 fragColor;
uniform sampler2D texture0;
out vec4 finalColor;
void main(){
    finalColor = texture(texture0, fragTexCoord) * fragColor;
}
"""
        sh = rl.load_shader_from_memory(vs, fs)
        if sh.id and sh.id != rl.rl_get_shader_id_default():
            cls._SHADER = (
                sh,
                rl.get_shader_location(sh, "uBoneRows[0]"),
                rl.get_shader_location(sh, "uArmLight"),
            )
        else:
            cls._SHADER = False
        return cls._SHADER or None

    def __init__(self, rng=None):
        self.rng = rng or random.Random()
        self.stance = TWO_HANDS
        self.prev_stance = TWO_HANDS
        self.blend = 1.0
        self.hold_t = self.rng.uniform(STANCE_MIN_S, STANCE_MAX_S)
        self.lik = None
        self.rig = None
        self.model = None
        self.ped_tex = None
        self._own_ped_tex = False
        self.rt = None
        self._pos = None
        self._col = None
        self._M = np.empty((len(BONES), 3, 3), np.float32)
        self._T = np.empty((len(BONES), 3), np.float32)
        self._bone_rows = np.zeros((len(BONES) * 3, 4), np.float32)
        self._light_buf = ffi.new("float[4]")
        self._gpu_skin = False
        self.ember_uv = (0.15, 0.65)
        self.smoke = []          # list of [u, v, vx, vy, age, life, phase]
        self._smoke_acc = 0.0
        self.honk_kind = HONK_NONE
        self.honk_anim_t = 0.0
        self.honk_dur = 0.0
        self._prev_honk_t = 0.0
        self._prev_wheel_deg = 0.0
        self._wheel_vel = 0.0
        self._render_acc = 1.0
        self._cam = rl.Camera3D(
            rl.Vector3(0.0, 0.0, 0.0),
            rl.Vector3(0.0, 0.0, -1.0),
            rl.Vector3(0.0, 1.0, 0.0),
            FOVY_CAM,
            rl.CAMERA_PERSPECTIVE,
        )

    def reset(self):
        self.stance = TWO_HANDS
        self.prev_stance = TWO_HANDS
        self.blend = 1.0
        self.hold_t = self.rng.uniform(STANCE_MIN_S, STANCE_MAX_S)
        self.smoke.clear()
        self._smoke_acc = 0.0
        self.honk_kind = HONK_NONE
        self.honk_anim_t = 0.0
        self.honk_dur = 0.0
        self._prev_honk_t = 0.0
        self._prev_wheel_deg = 0.0
        self._wheel_vel = 0.0
        self._render_acc = 1.0

    def trigger_honk(self, kind=None):
        """Start a punchy honk animation: either angrily slamming the horn or flipping the bird."""
        self.honk_kind = self.rng.choice((HONK_SLAM, HONK_BIRD)) if kind is None else kind
        self.honk_anim_t = 0.0
        self.honk_dur = HONK_SLAM_DUR if self.honk_kind == HONK_SLAM else HONK_BIRD_DUR

    def step_honk(self, car, dt):
        """Detect fresh car.honk_t rising edge and advance active honk reaction."""
        dt = max(0.0, min(0.1, float(dt)))
        ht = float(getattr(car, "honk_t", 0.0)) if car is not None else 0.0
        if ht > self._prev_honk_t + 0.15:
            self.trigger_honk()
        self._prev_honk_t = ht
        if self.honk_kind != HONK_NONE:
            self.honk_anim_t += dt
            if self.honk_anim_t >= self.honk_dur:
                self.honk_kind = HONK_NONE
                self.honk_anim_t = 0.0
                self.honk_dur = 0.0

    def _ensure_hero(self, lik_idx):
        lik_idx = int(lik_idx) % len(characters.LIKOVI)
        if self.lik == lik_idx and self.rig is not None:
            return
        self._free_model()
        self.lik = lik_idx
        self.rig = build_hero_arm_mesh(lik_idx)
        n = len(self.rig["pos"])
        # Reorder triangle-soup vertices into contiguous ba-bone slices? No: mesh is unindexed triangles, so keep triangle order,
        # but deduplicate unique (pos, nrm, ba, bb, wb) vertices so skinning runs on ~4x fewer vertices!
        pos_all = self.rig["pos"]
        nrm_all = self.rig["nrm"]
        ba_all = self.rig["ba"]
        bb_all = self.rig["bb"]
        wb_all = self.rig["wb"]
        keys = np.column_stack((pos_all, nrm_all, ba_all.astype(np.float32), bb_all.astype(np.float32), wb_all))
        keys_view = np.ascontiguousarray(keys).view(np.dtype((np.void, keys.dtype.itemsize * keys.shape[1]))).ravel()
        _, uniq_idx, inv_idx = np.unique(keys_view, return_index=True, return_inverse=True)
        nu = len(uniq_idx)
        u_pos = np.ascontiguousarray(pos_all[uniq_idx], np.float32)
        u_nrm = np.ascontiguousarray(nrm_all[uniq_idx], np.float32)
        u_ba = ba_all[uniq_idx]
        u_bb = bb_all[uniq_idx]
        u_wb = wb_all[uniq_idx]
        self._u_pos = np.empty((nu, 3), np.float32)
        self._u_nrm = np.empty((nu, 3), np.float32)
        self._inv = inv_idx
        self._pos = np.empty((n, 3), np.float32)
        self._col = np.full((n, 4), 255, np.uint8)
        self._u_col_base = np.ascontiguousarray(self.rig["col"][uniq_idx], np.float32)
        self._u_is_nail = self.rig["is_nail"][uniq_idx]
        self._u_is_ember = self.rig["is_ember"][uniq_idx]
        self._u_col_out = np.full((nu, 4), 255, np.uint8)
        self._skin_in = (u_pos, u_nrm, u_ba.astype(np.int64), u_bb.astype(np.int64), np.ascontiguousarray(u_wb, np.float32))
        self._ba_groups = []
        self._bb_groups = []
        for bi in range(len(BONES)):
            ia = np.flatnonzero(u_ba == bi)
            if len(ia):
                self._ba_groups.append((bi, ia, u_pos[ia], u_nrm[ia], (1.0 - u_wb[ia])[:, None].astype(np.float32)))
            ib = np.flatnonzero((u_bb == bi) & (u_wb > 1e-5))
            if len(ib):
                self._bb_groups.append((bi, ib, u_pos[ib], u_nrm[ib], u_wb[ib][:, None].astype(np.float32)))
        self._render_acc = 1.0

    def _ensure_gpu(self):
        if self.rt is None:
            self.rt = rl.load_render_texture(960, 540)
            rl.set_texture_filter(self.rt.texture, rl.TEXTURE_FILTER_BILINEAR)
        if self.ped_tex is None:
            try:
                import gl3d
                self.ped_tex = gl3d.ped_atlas(2)
                self._own_ped_tex = False
            except Exception:
                size = 1024
                pixels = characterart.atlas(size)
                img = rl.Image()
                img.data = ffi.from_buffer(pixels)
                img.width = img.height = size
                img.mipmaps = 1
                img.format = rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8
                self.ped_tex = rl.load_texture_from_image(img)
                rl.gen_texture_mipmaps(ffi.addressof(self.ped_tex))
                rl.set_texture_filter(self.ped_tex, rl.TEXTURE_FILTER_TRILINEAR)
                self._own_ped_tex = True

    def _free_model(self):
        if self.model is not None:
            rl.unload_model(self.model)
            self.model = None
        self._gpu_skin = False

    def close(self):
        self._free_model()
        if self.rt is not None:
            rl.unload_render_texture(self.rt)
            self.rt = None
        if self.ped_tex is not None and self._own_ped_tex:
            rl.unload_texture(self.ped_tex)
        self.ped_tex = None
        self._own_ped_tex = False

    def step_stance(self, dt):
        """Advance the 10-15 second random stance switch timer and smooth transition."""
        dt = max(0.0, min(0.1, float(dt)))
        if self.blend < 1.0:
            self.blend = min(1.0, self.blend + dt / TRANSITION_S)
        else:
            self.hold_t -= dt
            if self.hold_t <= 0.0:
                choices = [s for s in (TWO_HANDS, LEFT_ONLY, WINDOW_CIG) if s != self.stance]
                self.prev_stance = self.stance
                self.stance = self.rng.choice(choices)
                self.blend = 0.0
                self.hold_t = self.rng.uniform(STANCE_MIN_S, STANCE_MAX_S)

    def _pose_cpu(self, car, now, dt, dark):
        """Pose the active hero's arm/hand/cigarette mesh in CPU arrays and update ember_uv."""
        rig = self.rig
        sc = rig["sc"]
        is_heli = car is not None and getattr(car, "kind", -1) in vehicles.FLY
        puff_k = 0.0

        if is_heli:
            steer = float(getattr(car, "steer", 0.0))
            pitch = float(getattr(car, "pitch", 0.0))
            rw, rf = _heli_stick_target(steer, pitch, now)
            lw, lf, puff_k, cig_flick = _heli_left_smoke_fidget(now)
            wk = 1.0
            honk_w, honk_k = 0.0, HONK_NONE
            grip_tight = min(1.0, abs(steer) * 0.75 + abs(pitch) * 3.0)
            # Restless left-hand finger fidgeting (ring & pinky tapping/curling) while smoking
            fidget_r = 16.0 * math.sin(now * 3.3) + 6.0 * math.sin(now * 5.7)
            fidget_p = 18.0 * math.sin(now * 3.3 - 0.85) + 7.0 * math.cos(now * 4.9)
            finger_fx = dict(
                grip_tight=grip_tight,
                reach_open=0.0,
                drum=(0.0, 0.0, 0.0, 0.0),
                win_sway=(fidget_r * (1.0 - puff_k), fidget_p * (1.0 - puff_k)),
                cig_flick=cig_flick,
                steer_bal=0.0,
                heli_stick=True,
            )
        else:
            wheel_deg = math.degrees(car.wheel) * 9.0 if car is not None else 0.0
            if dt > 1e-4:
                raw_vel = (wheel_deg - self._prev_wheel_deg) / dt
                self._wheel_vel += (raw_vel - self._wheel_vel) * min(1.0, dt * 12.0)
            self._prev_wheel_deg = wheel_deg
            # Soft-clamp wheel tracking so hands follow turns naturally without crossing/twisting at extreme lock
            track_rad = math.radians(48.0 * math.tanh(wheel_deg / 52.0))

            u = self.blend * self.blend * (3.0 - 2.0 * self.blend)
            lw1, lf1, wk1, rw1, rf1 = _stance_targets(self.stance, track_rad)
            if u < 1.0:
                lw0, lf0, wk0, rw0, rf0 = _stance_targets(self.prev_stance, track_rad)
                lw = lw0 * (1.0 - u) + lw1 * u
                lf = _blend_basis(lf0, lf1, u)
                wk = wk0 * (1.0 - u) + wk1 * u
                rw = rw0 * (1.0 - u) + rw1 * u
                rf = _blend_basis(rf0, rf1, u)
            else:
                lw, lf, wk, rw, rf = lw1, lf1, wk1, rw1, rf1

            # Subtle alive idle breathing / engine micro-motion
            breath = 0.0022 * math.sin(now * 2.1)
            lw = lw + np.array([0.0, breath, 0.0], np.float32)
            rw = rw + np.array([0.0, breath * 0.8, 0.0], np.float32)

            # Punchy honk override on the right arm (horn slam or windshield bird flip)
            honk_w, honk_k = 0.0, HONK_NONE
            if self.honk_kind != HONK_NONE:
                rw, rf, honk_w, honk_k = _honk_right_pose(self.honk_kind, self.honk_anim_t, rw, rf)

            # Compute dynamic finger animation matching live driving actions
            steer_load = min(1.0, abs(wheel_deg) / 48.0 + abs(self._wheel_vel) / 150.0)
            brake_load = 1.0 if (car is not None and getattr(car, "braking", False)) else 0.0
            grip_tight = min(1.0, steer_load * 0.85 + brake_load * 0.55)
            reach_open = math.sin(math.pi * self.blend) if self.blend < 1.0 else 0.0

            # Relaxed finger drumming on wheel rim when stopped or cruising steadily
            speed = float(getattr(car, "speed", 0.0)) if car is not None else 0.0
            drum_amp = max(0.0, 1.0 - speed / 5.0) * max(0.0, 1.0 - steer_load * 3.0) * (1.0 - reach_open) * (1.0 - honk_w)
            drum = tuple(
                13.0 * drum_amp * max(0.0, math.sin(now * 4.2 - i * 0.75)) ** 2
                for i in range(4)
            )
            # Relaxed window-sill finger sway + periodic subtle ash-flick while keeping cigarette held
            win_sway = (
                8.0 * math.sin(now * 2.4),
                10.0 * math.sin(now * 2.4 - 0.65),
            )
            flick_cycle = now % 4.6
            cig_flick = math.sin(math.pi * flick_cycle / 0.28) if (wk > 0.5 and flick_cycle < 0.28) else 0.0
            steer_bal = max(-1.0, min(1.0, wheel_deg / 45.0))
            finger_fx = dict(
                grip_tight=grip_tight,
                reach_open=reach_open,
                drum=drum,
                win_sway=win_sway,
                cig_flick=cig_flick,
                steer_bal=steer_bal,
            )

        center = _uv_to_3d(WHEEL_U, WHEEL_V, WHEEL_Z)
        sh_l = np.array([center[0] - 0.27, -0.44, 0.06], np.float32)
        sh_r = np.array([center[0] + 0.27, -0.44, 0.06], np.float32)

        posed = {}
        cig_a, cig_d = _pose_arm_bones(posed, -1, "L_", sc, sh_l, lw, lf, wk, finger_fx=finger_fx)
        _pose_arm_bones(posed, 1, "R_", sc, sh_r, rw, rf, 0.0, finger_fx=finger_fx, honk_kind=honk_k, honk_w=honk_w)
        cig_frame = _basis_from_dir(cig_d, np.array([0.0, 1.0, 0.0], np.float32))
        posed["cig"] = (cig_frame, cig_a)

        ember_3d = cig_a + cig_d * 0.074
        self.ember_uv = _project_to_plate_uv(ember_3d)

        # Bone affine matrices (39 bones)
        rest = rig["rest"]
        M, T = self._M, self._T
        for i, bname in enumerate(BONES):
            pr, pt = posed[bname]
            rr, rt_ = rest[bname]
            M[i] = pr @ rr.T
            T[i] = pt - M[i] @ rt_

        night_k = 1.0 - 0.42 * float(dark)
        ember_pulse = 1.05 + 0.20 * math.sin(now * 2.6) + 0.35 * puff_k
        self._last_light = (night_k, ember_pulse, 1.0 if rig["style"]["nail_gloss"] else 0.0, 0.0)
        if self._gpu_skin:
            rows = self._bone_rows.reshape(len(BONES), 3, 4)
            rows[:, :, :3] = M
            rows[:, :, 3] = T
            return
        if fastpath.HAVE:
            fastpath.skin_arms(*self._skin_in, M, T, self._u_col_base, self._u_is_nail, self._u_is_ember, _LIGHTS,
                               bool(rig["style"]["nail_gloss"]), night_k, ember_pulse, self._inv, self._pos, self._col)
            return

        pos_out = self._u_pos
        nrm_out = self._u_nrm
        for bi, ia, vp, vn, wa in self._ba_groups:
            mt = M[bi].T
            pos_out[ia] = (vp @ mt + T[bi]) * wa
            nrm_out[ia] = (vn @ mt) * wa
        for bi, ib, vp, vn, wb_ in self._bb_groups:
            mt = M[bi].T
            pos_out[ib] += (vp @ mt + T[bi]) * wb_
            nrm_out[ib] += (vn @ mt) * wb_
        nrm = _unit(nrm_out)

        # Option A warm game-matched lighting, dimmed at night while keeping cigarette ember glowing bright
        nd_k = np.maximum(0.0, nrm @ _KEY_LIGHT)
        nd_f = np.maximum(0.0, nrm @ _FILL_LIGHT)
        nd_r = np.maximum(0.0, nrm @ _RIM_LIGHT)
        shade = 0.58 + 0.36 * nd_k + 0.15 * nd_f + 0.06 * nd_r
        if rig["style"]["nail_gloss"]:
            k2 = nd_k * nd_k
            spec = k2 * k2 * k2 * 0.28
            shade = np.where(self._u_is_nail, shade + spec, shade)
        shade = np.where(self._u_is_ember, ember_pulse, shade * night_k)

        self._u_col_out[:, :3] = np.clip(self._u_col_base * shade[:, None] + 6.0 * night_k, 0, 255).astype(np.uint8)
        inv = self._inv
        self._pos[:] = pos_out[inv]
        self._col[:] = self._u_col_out[inv]

    def _update_smoke(self, car, dt, now):
        dt = max(0.0, min(0.1, float(dt)))
        eu, ev = self.ember_uv
        self._smoke_acc += dt * 16.0
        while self._smoke_acc >= 1.0:
            self._smoke_acc -= 1.0
            self.smoke.append([
                eu + self.rng.uniform(-0.0012, 0.0012),
                ev - 0.002,
                self.rng.uniform(-0.004, 0.008),
                -self.rng.uniform(0.075, 0.105),
                0.0,
                self.rng.uniform(1.4, 2.1),
                self.rng.uniform(0.0, math.tau),
            ])
        steer_drift = -(getattr(car, "steer", 0.0) if (car is not None and getattr(car, "kind", -1) in vehicles.FLY) else (car.wheel if car is not None else 0.0)) * 0.035
        speed_k = min(1.0, (car.speed if car is not None else 0.0) / 18.0)
        alive = []
        for p in self.smoke:
            p[4] += dt
            if p[4] < p[5]:
                age = p[4] / p[5]
                curl = 0.014 * math.sin(age * 6.5 + now * 2.1 + p[6])
                p[0] += (p[2] + curl + steer_drift + 0.008 * speed_k) * dt
                p[1] += p[3] * (1.0 - 0.35 * age) * dt
                alive.append(p)
        self.smoke = alive[-42:]

    def render_pass(self, lik_idx, car, now, dt, dark):
        """Update stance, honk reaction, skin the hero's arm mesh, and render to the offscreen transparent RenderTexture."""
        self._ensure_hero(lik_idx)
        self._ensure_gpu()
        is_heli = car is not None and getattr(car, "kind", -1) in vehicles.FLY
        if not is_heli:
            self.step_stance(dt)
            self.step_honk(car, dt)
        self._update_smoke(car, dt, now)
        self._render_acc += max(0.0, float(dt))
        if self.model is not None and not self._gpu_skin and self.honk_kind == HONK_NONE and self.blend >= 1.0 and self._render_acc < (1.0 / 24.0):
            return
        self._render_acc = 0.0
        sh_info = self._ensure_shader()
        if self.model is None:
            if sh_info is not None:
                self._gpu_skin = True
                rig = self.rig
                n = len(rig["pos"])
                pos0 = np.ascontiguousarray(rig["pos"], np.float32)
                nrm0 = np.ascontiguousarray(rig["nrm"], np.float32)
                uv0 = np.ascontiguousarray(rig["uv"], np.float32)
                col0 = np.full((n, 4), 255, np.uint8)
                col0[:, :3] = np.clip(rig["col"], 0, 255).astype(np.uint8)
                flags = rig["is_nail"].astype(np.float32) + 2.0 * rig["is_ember"].astype(np.float32)
                skin4 = np.ascontiguousarray(
                    np.column_stack((rig["ba"].astype(np.float32), rig["bb"].astype(np.float32),
                                     rig["wb"].astype(np.float32), flags)),
                    np.float32,
                )
                m = rl.Mesh()
                m.vertexCount, m.triangleCount = n, n // 3
                m.vertices = ffi.cast("float *", ffi.from_buffer(pos0))
                m.normals = ffi.cast("float *", ffi.from_buffer(nrm0))
                m.texcoords = ffi.cast("float *", ffi.from_buffer(uv0))
                m.colors = ffi.cast("unsigned char *", ffi.from_buffer(col0))
                m.tangents = ffi.cast("float *", ffi.from_buffer(skin4))
                rl.upload_mesh(ffi.addressof(m), False)
                m.vertices = m.normals = m.texcoords = m.colors = m.tangents = ffi.NULL
                self.model = rl.load_model_from_mesh(m)
                self.model.materials[0].shader = sh_info[0]
                rl.set_material_texture(self.model.materials[0], rl.MATERIAL_MAP_DIFFUSE, self.ped_tex)
            else:
                self._gpu_skin = False
        self._pose_cpu(car, now, dt, dark)

        if self._gpu_skin and sh_info is not None:
            sh, loc_rows, loc_light = sh_info
            rl.set_shader_value_v(sh, loc_rows, ffi.cast("void *", ffi.from_buffer(self._bone_rows)),
                                  rl.SHADER_UNIFORM_VEC4, len(BONES) * 3)
            self._light_buf[0:4] = self._last_light
            rl.set_shader_value(sh, loc_light, self._light_buf, rl.SHADER_UNIFORM_VEC4)
        elif self.model is None:
            m = rl.Mesh()
            n = len(self._pos)
            m.vertexCount, m.triangleCount = n, n // 3
            m.vertices = ffi.cast("float *", ffi.from_buffer(self._pos))
            m.texcoords = ffi.cast("float *", ffi.from_buffer(self.rig["uv"]))
            m.colors = ffi.cast("unsigned char *", ffi.from_buffer(self._col))
            rl.upload_mesh(ffi.addressof(m), True)
            m.vertices = ffi.NULL
            m.texcoords = ffi.NULL
            m.colors = ffi.NULL
            self.model = rl.load_model_from_mesh(m)
            rl.set_material_texture(self.model.materials[0], rl.MATERIAL_MAP_DIFFUSE, self.ped_tex)
        else:
            mesh = self.model.meshes[0]
            rl.update_mesh_buffer(mesh, 0, ffi.cast("void *", ffi.from_buffer(self._pos)), self._pos.nbytes, 0)
            rl.update_mesh_buffer(mesh, 3, ffi.cast("void *", ffi.from_buffer(self._col)), self._col.nbytes, 0)

        rl.rl_set_texture(0)
        rl.end_shader_mode()
        rl.end_blend_mode()
        rl.end_scissor_mode()
        rl.rl_enable_depth_test()
        rl.rl_enable_depth_mask()
        rl.rl_enable_color_blend()
        rl.begin_texture_mode(self.rt)
        try:
            rl.clear_background(rl.Color(0, 0, 0, 0))
            clip = rl.rl_get_cull_distance_near(), rl.rl_get_cull_distance_far()
            rl.rl_set_clip_planes(0.05, 10.0)
            rl.begin_mode_3d(self._cam)
            rl.rl_disable_backface_culling()
            rl.draw_model(self.model, rl.Vector3(0.0, 0.0, 0.0), 1.0, rl.WHITE)
            rl.rl_draw_render_batch_active()
            rl.rl_enable_backface_culling()
            rl.end_mode_3d()
        finally:
            rl.end_texture_mode()
            rl.rl_set_clip_planes(*clip)

    def draw_overlay(self, plate, now, dark):
        """Composite the rendered 3D arms + glowing ember + rising cigarette smoke in plate space (inside mode_2d)."""
        if self.rt is None:
            return
        src = rl.Rectangle(0, 0, self.rt.texture.width, -self.rt.texture.height)
        arm_rect = rl.Rectangle(
            plate.x + plate.width * (1.0 - ARM_PAD) * 0.5,
            plate.y + plate.height * (1.0 - ARM_PAD) * 0.5,
            plate.width * ARM_PAD,
            plate.height * ARM_PAD,
        )
        rl.draw_texture_pro(self.rt.texture, src, arm_rect, rl.Vector2(0, 0), 0.0, rl.WHITE)

        # Glowing cigarette ember halo
        eu, ev = self.ember_uv
        ex = plate.x + eu * plate.width
        ey = plate.y + ev * plate.height
        h = plate.height
        pulse = 0.88 + 0.12 * math.sin(now * 2.6)
        rl.draw_circle_v(rl.Vector2(ex, ey), h * 0.0082 * pulse, rl.Color(255, 108, 28, int(115 + 45 * dark)))
        rl.draw_circle_v(rl.Vector2(ex, ey), h * 0.0038 * pulse, rl.Color(255, 212, 115, 215))

        # Soft rising smoke wisps
        smoke_luma = int(222 - 55 * dark)
        for p in self.smoke:
            age = p[4] / p[5]
            sx = plate.x + p[0] * plate.width
            sy = plate.y + p[1] * plate.height
            rad = h * (0.0042 + 0.022 * (age ** 0.85))
            alpha = int(72 * math.sin(math.pi * min(1.0, age * 1.15)) * (1.0 - 0.55 * age))
            if alpha > 2:
                rl.draw_circle_v(rl.Vector2(sx, sy), rad, rl.Color(smoke_luma, smoke_luma + 4, min(255, smoke_luma + 12), alpha))
