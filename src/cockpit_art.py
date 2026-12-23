"""Split the generated cockpit sheets into the textures used by the live layers."""
import hashlib
import os
import pickle
import threading
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
import pyray as rl
from scipy import ndimage


ROOT = Path(__file__).resolve().parents[1] / "assets" / "interiors"
CACHE_DIR = Path(__file__).resolve().parents[1] / "data" / "cache" / "cockpits"
SHEETS = {int(p.parent.name[7:]): p for p in ROOT.glob("vehicle*/cockpit-atlas.png")}
PARTS = ("wheel", "turn", "lights", "gps", "left", "rear")
_CACHE_VER = 1
_MEM_CACHE = {}      # kind -> decoded raw arrays + layout (CPU-only, thread-safe)
_LOCK = threading.Lock()
_PENDING = set()
_RESOLVED = {}       # runtime kind -> closest authored kind (in SHEETS or YUGO/GOLF)

_BRAND_GROUPS = (
    ("bmw", ("bmw",)),
    ("mercedes", ("mercedes", "benz", "sprinter", "maybach")),
    ("audi", ("audi",)),
    ("vw", ("volkswagen", "vw", "golf", "passat", "polo", "tiguan", "touareg", "caddy", "transporter", "jetta", "arteon", "scirocco", "beetle")),
    ("opel", ("opel", "vauxhall", "astra", "corsa", "kadett", "zafira", "insignia", "vectra")),
    ("renault", ("renault", "clio", "megane", "scenic", "laguna", "captur", "twingo", "kangoo")),
    ("peugeot", ("peugeot",)),
    ("citroen", ("citroen", "berlingo", "ds")),
    ("fiat", ("fiat", "alfa", "lancia", "punto", "uno", "stilo", "panda", "multipla", "500")),
    ("skoda", ("skoda", "octavia", "fabia", "superb", "kodiaq")),
    ("seat", ("seat", "cupra", "leon", "ibiza")),
    ("toyota", ("toyota", "lexus", "corolla", "yaris", "camry", "rav4", "hilux", "land cruiser", "prius")),
    ("ford", ("ford", "focus", "fiesta", "mondeo", "transit", "mustang", "ranger")),
    ("volvo", ("volvo",)),
    ("hyundai", ("hyundai", "kia", "getz", "picanto", "tucson", "sportage", "i20", "i30", "ceed")),
    ("nissan", ("nissan", "infiniti", "qashqai", "juke", "micra", "x-trail", "navara", "mazda", "honda", "suzuki", "mitsubishi", "subaru")),
    ("dacia", ("dacia", "duster", "logan", "sandero")),
    ("tesla", ("tesla", "rivian", "lucid", "byd", "polestar", "ioniq", "id.3", "id.4", "taycan")),
    ("porsche", ("porsche", "cayenne", "macan", "panamera", "911", "ferrari", "lamborghini", "maserati", "aston", "mclaren", "corvette")),
    ("landrover", ("range rover", "land rover", "defender", "discovery", "jeep", "hummer")),
    ("zastava", ("zastava", "yugo", "fico", "lada", "moskvich", "trabant", "wartburg")),
)

_STYLE_NEIGHBORS = {
    "wagon": ("sedan", "hatch"),
    "sedan": ("wagon", "hatch", "taxi"),
    "hatch": ("mini", "wagon", "sedan"),
    "mini": ("hatch",),
    "taxi": ("sedan", "wagon"),
    "suv": ("pickup", "van", "wagon"),
    "pickup": ("suv", "van", "truck"),
    "van": ("suv", "pickup", "truck"),
    "truck": ("van", "pickup"),
    "limo": ("sedan",),
}


_ROLE_HINTS = (
    ("police_van", "marica"),
    ("police", "police"),
    ("ambulance", "ambulance"),
    ("fire", "fire"),
    ("mixer", "mixer"),
    ("tow_truck", "tow"),
    ("garbage", "garbage"),
    ("military_truck", "armytruck"),
    ("military", "army"),
    ("armoured", "army"),
    ("tanker", "tanker"),
    ("post_van", "post"),
    ("conetruck", "conetruck"),
)


def _role_hint(name, ex):
    if ex and ex not in ("service", "lorry"):
        return ex
    lo = name.lower()
    for key, tag in _ROLE_HINTS:
        if key in lo:
            return tag
    return ex


def _brand_of(name):
    lo = name.lower()
    for tag, keys in _BRAND_GROUPS:
        for k in keys:
            if k in lo:
                return tag
    return ""


def _wide_cabin_kinds():
    import vehicles
    out = set()
    for nm in ("Zastava Yugo", "Golf Dvojka"):
        if nm in vehicles.IDS:
            k = vehicles.IDS.index(nm)
            if (ROOT / f"vehicle{k}" / "wide-cabin.png").is_file():
                out.add(k)
    return out


def resolve(kind):
    """Return the authored cockpit kind for `kind`, inheriting the closest matching vehicle when `kind` lacks its own sprites."""
    hit = _RESOLVED.get(kind)
    if hit is not None:
        return hit
    import vehicles
    if kind < 0 or kind >= vehicles.N or kind in vehicles.NO_MODEL or kind in vehicles.BIKES:
        return None
    authored = set(SHEETS.keys()) | _wide_cabin_kinds()
    if kind in authored:
        _RESOLVED[kind] = kind
        return kind
    if not authored:
        return None
    st = vehicles.STYLE[kind]
    ex = _role_hint(vehicles.IDS[kind], vehicles.EXTRA[kind])
    L, W, _y0, _belt, H = vehicles.DIMS[kind]
    brand = _brand_of(vehicles.IDS[kind])
    neighbors = _STYLE_NEIGHBORS.get(st, ())
    # Never inherit a helicopter, APC, bike, tractor, or bus cockpit for a different vehicle class.
    strict_classes = {"heli", "apc", "bike", "tractor", "bus"}
    best_k, best_score = None, 1e9
    for c in sorted(authored):
        if c in vehicles.BIKES or c >= vehicles.N:
            continue
        cst = vehicles.STYLE[c]
        if (st in strict_classes or cst in strict_classes) and cst != st:
            continue
        cL, cW, _cy0, _cbelt, cH = vehicles.DIMS[c]
        # Base geometric distance (dimensions in metres)
        score = abs(L - cL) * 0.9 + abs(W - cW) * 2.2 + abs(H - cH) * 2.5
        if cst == st:
            score -= 10.0
        elif cst in neighbors:
            score -= 5.2
        else:
            score += 8.0
        cex = vehicles.EXTRA[c]
        if ex and ex == cex:
            score -= 9.0
        elif not ex and cex in ("police", "ambulance", "fire", "marica", "army", "armytruck", "garbage", "mixer", "tow", "burek", "post", "icecream", "ribbons", "linepaint", "arrowboard", "conetruck"):
            # Everyday cars should prefer civilian interiors over specialty service cabs
            score += 4.5
        if brand and _brand_of(vehicles.IDS[c]) == brand:
            score -= 6.5
        # Slight preference for full cockpit-atlas sheets over legacy wide-cabin plates when equally close
        if c not in SHEETS:
            score += 0.35
        if score < best_score:
            best_score, best_k = score, c
    if best_k is not None:
        _RESOLVED[kind] = best_k
    return best_k


def _texture(pixels):
    """Upload an RGBA uint8 numpy array straight to a GPU Texture2D (zero PNG encode/decode overhead)."""
    arr = np.ascontiguousarray(pixels, dtype=np.uint8)
    h, w = arr.shape[:2]
    fmt = rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8 if (arr.ndim == 3 and arr.shape[2] == 4) else rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8
    image = rl.Image(rl.ffi.from_buffer(arr), w, h, 1, fmt)
    texture = rl.load_texture_from_image(image)
    rl.set_texture_filter(texture, rl.TEXTURE_FILTER_BILINEAR)
    return texture


def _sprite(pixels):
    """Trim the cell gutters and remove pale flat backdrops from opaque or haloed sheets."""
    pixels = pixels.copy()
    alpha = pixels[..., 3]
    rgb = pixels[..., :3]
    luma = rgb.mean(axis=2)
    sat = rgb.max(axis=2) - rgb.min(axis=2)
    border = np.concatenate((pixels[0], pixels[-1], pixels[:, 0], pixels[:, -1]))
    if np.median(border[:, 3]) > 120 and np.median(border[:, :3]) > 115:
        alpha[:] = np.minimum(alpha, np.clip((165 - luma) * 5, 0, 255).astype(np.uint8))
    # Flood-fill any pale low-saturation backdrop connected to the cell border (removes white/gray halos).
    bg_cand = (alpha < 210) | ((luma > 168) & (sat < 28))
    seed = np.zeros_like(bg_cand)
    seed[0, :] = seed[-1, :] = seed[:, 0] = seed[:, -1] = True
    seed &= bg_cand
    if seed.any():
        bg = ndimage.binary_propagation(seed, mask=bg_cand)
        alpha[bg] = 0
    # Some sheets have bright vertical rules between cells. A rule at the
    # crop edge would otherwise rotate with the wheel or outline the GPS.
    dividers = np.mean((luma > 125) & (alpha > 90), axis=0) > 0.45
    margin = max(1, pixels.shape[1] // 8)
    dividers[margin:-margin] = False
    alpha[:, dividers] = 0
    alpha[alpha < 22] = 0
    yy, xx = np.where(alpha > 75)
    if len(xx):
        return pixels[yy.min():yy.max() + 1, xx.min():xx.max() + 1]
    return pixels


def _extract_glass_mask(pixels, min_frac=0.14, upper_only=False):
    """Detect the dark blank mirror/screen interior inside an opaque sprite housing.

    Returns (mask_rgba, (u0, v0, u1, v1)) where mask_rgba is an anti-aliased RGBA mask
    of the exact glass/screen contour and the tuple is its normalized bounding box.
    """
    h, w = pixels.shape[:2]
    opaque = pixels[..., 3] > 200
    n_opaque = int(opaque.sum())
    if n_opaque == 0:
        empty = np.full((h, w, 4), 255, dtype=np.uint8)
        return empty, (0.1, 0.1, 0.9, 0.9)
    luma = pixels[..., :3].mean(axis=2)
    inner = ndimage.binary_erosion(opaque, iterations=2)
    if not inner.any():
        inner = opaque
    if upper_only:
        region = np.zeros_like(inner)
        region[:int(h * 0.84), :] = True
        inner = inner & region
    best = None
    for thr in (26.0, 38.0, 52.0, 68.0, 88.0):
        cand = inner & (luma <= thr)
        if not cand.any():
            continue
        labels, n = ndimage.label(cand)
        if n == 0:
            continue
        counts = np.bincount(labels.ravel())
        counts[0] = 0
        lid = int(counts.argmax())
        if counts[lid] >= max(32, int(n_opaque * min_frac)):
            best = labels == lid
            break
    if best is None:
        best = ndimage.binary_erosion(inner, iterations=max(2, min(h, w) // 14))
        if not best.any():
            best = opaque
    best = ndimage.binary_fill_holes(best)
    shrunk = ndimage.binary_erosion(best, iterations=1)
    if shrunk.sum() >= best.sum() * 0.65:
        best = shrunk
    yy, xx = np.where(best)
    u0, u1 = float(xx.min()) / w, float(xx.max() + 1) / w
    v0, v1 = float(yy.min()) / h, float(yy.max() + 1) / h
    soft = np.clip(ndimage.uniform_filter(best.astype(np.float32), size=3) * 255.0, 0, 255).astype(np.uint8)
    mask_rgba = np.empty((h, w, 4), dtype=np.uint8)
    mask_rgba[..., :3] = soft[..., None]
    mask_rgba[..., 3] = 255
    return mask_rgba, (u0, v0, u1, v1)


def load_mirror(path):
    """Load a standalone side-mirror housing sprite, oriented canonically for the driver's left side."""
    with Image.open(path) as image:
        pixels = _sprite(np.array(image.convert("RGBA")))
    mask_rgba, box = _extract_glass_mask(pixels)
    if (box[0] + box[2]) * 0.5 > 0.5:
        pixels = pixels[:, ::-1].copy()
        mask_rgba = mask_rgba[:, ::-1].copy()
        box = (1.0 - box[2], box[1], 1.0 - box[0], box[3])
    return _texture(pixels), _texture(mask_rgba), box


def _strip_baked_wipers(cabin, ws_top, sill):
    """Erase thin baked windshield wiper blades protruding into the transparent windshield."""
    ch, cw = cabin.shape[:2]
    opaque = cabin[..., 3] >= 64
    trans = ~opaque
    mid_y = int(ch * max(0.15, min(0.42, (ws_top + sill) * 0.5)))
    row = trans[mid_y]
    cx = cw // 2
    if not row[cx]:
        return
    lx = cx
    while lx > 0 and row[lx]:
        lx -= 1
    rx = cx
    while rx < cw - 1 and row[rx]:
        rx += 1
    x0 = min(cw - 1, lx + max(12, int(cw * 0.010)))
    x1 = max(x0 + 1, rx - max(12, int(cw * 0.010)))
    y0 = int(ch * max(0.04, ws_top + 0.008))
    y1 = int(ch * min(0.72, sill + 0.025))
    if y1 <= y0 + 8 or x1 <= x0 + 40:
        return
    # Any thick solid structure (dashboard, hood, pillars, exhaust stack) survives vertical opening;
    # thin horizontal/diagonal wiper blades (including thicker bus/truck blades) do not.
    h_open = max(16, int(ch * 0.038))
    thick = ndimage.binary_opening(opaque, structure=np.ones((h_open, 1), dtype=bool))
    thin = np.zeros_like(opaque)
    thin[y0:y1, x0:x1] = opaque[y0:y1, x0:x1] & (~thick[y0:y1, x0:x1])
    if not thin.any():
        return
    labels, n = ndimage.label(thin)
    if n == 0:
        return
    min_w = max(28, int(cw * 0.022))
    wipe_mask = np.zeros_like(opaque)
    slices = ndimage.find_objects(labels)
    for idx, sl in enumerate(slices, 1):
        if sl is None:
            continue
        ys, xs = sl
        if (xs.stop - xs.start) >= min_w:
            wipe_mask[ys, xs] |= (labels[ys, xs] == idx)
    if wipe_mask.any():
        # Remove the anti-aliased fringe around the blade without biting into thick dash/headliner.
        wipe_mask = ndimage.binary_dilation(wipe_mask, iterations=2) & (~thick)
        cabin[wipe_mask, 3] = 0


def _detect_cluster(cabin, sill):
    """Locate the driver's instrument binnacle center (cluster_u, cluster_v) in normalized cabin UVs."""
    ch, cw = cabin.shape[:2]
    opaque = cabin[..., 3] >= 64
    luma = cabin[..., :3].mean(axis=2)
    # Per-column windshield sill height in the upper 72% of the cabin.
    scan_h = int(ch * 0.72)
    trans = ~opaque[:scan_h]
    # Last transparent row per column (0 if column is fully opaque).
    rev = trans[::-1]
    has_t = rev.any(axis=0)
    sill_y = np.where(has_t, (scan_h - 1 - rev.argmax(axis=0)) / float(ch), 0.0)
    # Center-dash baseline sill.
    c0, c1 = int(cw * 0.46), int(cw * 0.64)
    c_vals = sill_y[c0:c1]
    c_valid = c_vals[c_vals > 0.15]
    base_sill = float(np.median(c_valid)) if c_valid.size else sill
    # Look for the raised instrument binnacle hood arch on the driver's side.
    d0, d1 = int(cw * 0.21), int(cw * 0.45)
    drv_sill = sill_y[d0:d1]
    raised = (drv_sill > 0.12) & (drv_sill < base_sill - 0.012)
    if raised.sum() >= max(12, int(cw * 0.025)):
        xs_r = np.flatnonzero(raised) + d0
        hood_u = float(np.median(xs_r)) / cw
        hood_top = float(np.percentile(sill_y[xs_r], 15))
    else:
        hood_u = 0.330
        hood_top = base_sill
    # Refine inside the opaque dash below the hood using the dark recessed gauge cluster.
    ux0 = max(int(cw * 0.20), int((hood_u - 0.105) * cw))
    ux1 = min(int(cw * 0.46), int((hood_u + 0.105) * cw))
    vy0 = max(0, int((hood_top + 0.018) * ch))
    vy1 = min(ch - 1, int(min(0.76, base_sill + 0.165) * ch))
    cluster_u = hood_u
    cluster_v = max(hood_top + 0.055, base_sill + 0.068)
    if vy1 > vy0 + 10 and ux1 > ux0 + 20:
        sub_op = opaque[vy0:vy1, ux0:ux1]
        sub_lu = luma[vy0:vy1, ux0:ux1]
        dark = sub_op & (sub_lu < 68.0)
        if dark.sum() >= 60:
            labels, n = ndimage.label(dark)
            if n > 0:
                counts = np.bincount(labels.ravel())
                counts[0] = 0
                lid = int(counts.argmax())
                if counts[lid] >= 40:
                    yy, xx = np.where(labels == lid)
                    cand_u = (ux0 + float(xx.mean())) / cw
                    cand_v = (vy0 + float(yy.mean())) / ch
                    # Blend gently with hood_u if a clear hood arch was detected.
                    cluster_u = 0.55 * hood_u + 0.45 * cand_u if raised.sum() >= max(12, int(cw * 0.025)) else cand_u
                    cluster_v = cand_v
    cluster_u = max(0.24, min(0.41, cluster_u))
    # Guarantee the cluster sits strictly below the local dashboard top at cluster_u (never floating in windshield!).
    col_x = min(cw - 1, max(0, int(cluster_u * cw)))
    local_sill = float(sill_y[col_x]) if sill_y[col_x] > 0.12 else hood_top
    min_v = max(hood_top + 0.048, local_sill + 0.048)
    max_v = min(0.74, base_sill + 0.145)
    cluster_v = max(min_v, min(max_v, cluster_v))
    return cluster_u, cluster_v


def _detect_gauges(cabin, cu, cv, sill):
    """Detect exact circular dial recesses [(u, v, r_in_ch), ...] or a flat digital screen box inside the binnacle."""
    ch, cw = cabin.shape[:2]
    x0 = max(0, int((cu - 0.15) * cw))
    x1 = min(cw, int((cu + 0.15) * cw))
    y0 = max(0, int(max(sill - 0.09, cv - 0.13) * ch))
    y1 = min(ch, int(min(0.90, cv + 0.16) * ch))
    roi = cabin[y0:y1, x0:x1]
    s = 2
    small = roi[::s, ::s]
    sh, sw = small.shape[:2]
    if sh < 16 or sw < 20:
        return [], None
    op = small[..., 3] > 200
    if not op.any():
        return [], None
    luma = small[..., :3].mean(axis=2)
    gx = ndimage.sobel(luma, axis=1)
    gy = ndimage.sobel(luma, axis=0)
    mag = np.hypot(gx, gy)
    thr = max(6.0, float(np.percentile(mag[op], 68)))
    ey, ex = np.where(op & (mag >= thr))
    cands = []
    if ex.size >= 20:
        nx = gx[ey, ex] / np.maximum(mag[ey, ex], 1e-5)
        ny = gy[ey, ex] / np.maximum(mag[ey, ex], 1e-5)
        max_r = min(54, sh // 2)
        yy_g, xx_g = np.ogrid[:sh, :sw]
        for r in range(8, max_r):
            acc = np.zeros((sh, sw), dtype=np.float32)
            for sign in (-1.0, 1.0):
                cx = np.rint(ex + sign * r * nx).astype(np.int32)
                cy = np.rint(ey + sign * r * ny).astype(np.int32)
                ok = (cx >= r // 2) & (cx < sw - r // 2) & (cy >= r // 2) & (cy < sh - r // 2)
                np.add.at(acc, (cy[ok], cx[ok]), 1.0)
            acc = ndimage.gaussian_filter(acc, sigma=1.1)
            score_map = acc / (2.0 * np.pi * r)
            mx = ndimage.maximum_filter(score_map, size=7)
            min_sc = 0.036 if (r * s) / ch >= 0.036 else 0.052
            py, px = np.where((score_map == mx) & (score_map >= min_sc))
            for y, x in zip(py, px):
                d2 = (xx_g - x) ** 2 + (yy_g - y) ** 2
                inside = d2 <= (r * 0.72) ** 2
                if inside.sum() < 12 or not op[inside].all():
                    continue
                if float(luma[inside].std()) > 11.5 or float(np.median(luma[inside])) > 125.0:
                    continue
                ring = (d2 >= (r * 0.85) ** 2) & (d2 <= (r * 1.15) ** 2)
                if ring.any() and float(mag[ring].mean()) < float(mag[inside].mean()) * 1.45 + 3.5:
                    continue
                cands.append((float(score_map[y, x]), x, y, r))
    cands.sort(key=lambda c: c[0] * (c[3] ** 0.38), reverse=True)
    kept = []
    for sc, x, y, r in cands:
        if any(np.hypot(x - kx, y - ky) < max(r, kr) * 0.82 for _, kx, ky, kr in kept):
            continue
        kept.append((sc, x, y, r))
        if len(kept) >= 6:
            break
    dials = [((x0 + x * s) / cw, (y0 + y * s) / ch, (r * s) / ch) for _, x, y, r in kept]
    # Filter stray small knobs/switches outside the main dial cluster.
    big = [d for d in dials if d[2] >= 0.039]
    if not big:
        dials = []
    else:
        bx0 = min(d[0] for d in big) - 0.095
        bx1 = max(d[0] for d in big) + 0.095
        by0 = min(d[1] for d in big) - 0.065
        by1 = max(d[1] for d in big) + 0.065
        dials = [d for d in dials if d[2] >= 0.039 or (bx0 <= d[0] <= bx1 and by0 <= d[1] <= by1)]
        dials.sort(key=lambda d: d[0])
    # Detect flat digital/LCD screen box inside the binnacle (used for EVs and non-dial clusters).
    screen_box = None
    flat = op & (mag < max(14.0, float(np.percentile(mag[op], 50)))) & (luma < 140.0)
    flat = ndimage.binary_opening(flat, iterations=2)
    flat = ndimage.binary_fill_holes(flat)
    labels, n = ndimage.label(flat)
    if n > 0:
        counts = np.bincount(labels.ravel())
        counts[0] = 0
        lid = int(counts.argmax())
        if counts[lid] >= 90:
            yy, xx = np.where(labels == lid)
            u0 = (x0 + float(xx.min()) * s) / cw
            u1 = (x0 + float(xx.max() + 1) * s) / cw
            v0 = (y0 + float(yy.min()) * s) / ch
            v1 = (y0 + float(yy.max() + 1) * s) / ch
            if (u1 - u0) >= 0.05 and (v1 - v0) >= 0.035:
                screen_box = (u0, v0, u1, v1)
    return dials, screen_box


def _detect_infotainment(cabin, sill, cluster_u, dials):
    """Detect a large flat dark rectangular center-dash infotainment screen (u0, v0, u1, v1).

    Returns None when no sufficiently large, clean rectangular dash screen is present
    (so the caller falls back to the addon GPS attachment).
    """
    ch, cw = cabin.shape[:2]
    # Center-console / dash search region (right of driver's primary cluster, below windshield sill)
    u_min = max(0.39, cluster_u + 0.05)
    x0 = max(0, int(u_min * cw))
    x1 = min(cw, int(0.74 * cw))
    y0 = max(0, int(max(0.24, sill - 0.04) * ch))
    y1 = min(ch, int(0.88 * ch))
    roi = cabin[y0:y1, x0:x1]
    s = 2
    small = roi[::s, ::s]
    sh, sw = small.shape[:2]
    if sh < 16 or sw < 20:
        return None
    op = small[..., 3] > 200
    if op.sum() < 200:
        return None
    rgb = small[..., :3].astype(np.float32)
    luma = rgb.mean(axis=2)
    sat = rgb.max(axis=2) - rgb.min(axis=2)
    gx = ndimage.sobel(luma, axis=1)
    gy = ndimage.sobel(luma, axis=0)
    mag = np.hypot(gx, gy)

    # Mask out any detected circular dials so we never mistake a dial face for a screen
    yy_g, xx_g = np.ogrid[:sh, :sw]
    dial_mask = np.zeros((sh, sw), dtype=bool)
    for du, dv, dr in dials:
        dcx = (du * cw - x0) / s
        dcy = (dv * ch - y0) / s
        drr = (dr * ch / s) * 1.15
        dial_mask |= ((xx_g - dcx) ** 2 + (yy_g - dcy) ** 2) <= drr ** 2

    # Flat, dark, low-saturation glass interior
    flat = op & (~dial_mask) & (luma < 92.0) & (sat < 30.0) & (mag < 15.0)
    flat = ndimage.binary_opening(flat, iterations=2)
    flat = ndimage.binary_fill_holes(flat)
    labels, n = ndimage.label(flat)
    if n == 0:
        return None

    best = None
    best_score = 0.0
    for lid in range(1, n + 1):
        comp = labels == lid
        area_px = int(comp.sum())
        if area_px < 120:
            continue
        yy, xx = np.where(comp)
        rx0, rx1 = int(xx.min()), int(xx.max())
        ry0, ry1 = int(yy.min()), int(yy.max())
        bw = rx1 - rx0 + 1
        bh = ry1 - ry0 + 1
        rect_fill = area_px / float(bw * bh)
        if rect_fill < 0.74:
            continue
        # Normalized cabin UV dimensions
        u0 = (x0 + rx0 * s) / cw
        u1 = (x0 + (rx1 + 1) * s) / cw
        v0 = (y0 + ry0 * s) / ch
        v1 = (y0 + (ry1 + 1) * s) / ch
        uw = u1 - u0
        vh = v1 - v0
        # Reject screens that are too small to comfortably display the minimap
        if uw < 0.058 or vh < 0.068 or (uw * vh) < 0.0052:
            continue
        # Reject extreme aspect ratios (narrow vents, trim strips, glovebox gaps)
        aspect = (uw * cw) / max(1.0, vh * ch)
        if aspect < 0.65 or aspect > 2.65:
            continue
        # Interior must be uniformly flat (low luma std) and surrounded by a visible bezel/frame
        if float(luma[comp].std()) > 13.0:
            continue
        border = ndimage.binary_dilation(comp, iterations=2) & (~comp) & op
        if border.sum() < 20 or float(mag[border].mean()) < float(mag[comp].mean()) * 1.6 + 6.0:
            continue
        # Slight inset so the minimap sits flush inside the glass without overlapping the bezel
        ins_u = min(0.003, uw * 0.03)
        ins_v = min(0.004, vh * 0.03)
        score = (uw * vh) * rect_fill
        if score > best_score:
            best_score = score
            best = (u0 + ins_u, v0 + ins_v, u1 - ins_u, v1 - ins_v)
    return best


def _cabin(cabin):
    h, w = cabin.shape[:2]
    cabin[..., 3][cabin[..., 3] < 28] = 0
    windshield = cabin[:, w // 2, 3]
    open_rows = np.flatnonzero(windshield[:int(h * 0.68)] < 64)
    ws_top = float(open_rows[0] / h) if open_rows.size else 0.11
    sill = float(open_rows[-1] / h) if open_rows.size else 0.48
    _strip_baked_wipers(cabin, ws_top, sill)
    # Recompute sill cleanly after removing any baked wiper sitting on the center line.
    windshield = cabin[:, w // 2, 3]
    open_rows = np.flatnonzero(windshield[:int(h * 0.68)] < 64)
    ws_top = float(open_rows[0] / h) if open_rows.size else ws_top
    sill = float(open_rows[-1] / h) if open_rows.size else sill
    # Flood from the outer door glass, keeping the forward aperture outside
    # either mask even when an imperfect generated edge joins their alpha.
    alpha = Image.fromarray(cabin[..., 3]).resize((320, 180), Image.Resampling.BOX)
    window = np.array(alpha) < 70
    mask = np.zeros((180, 320, 4), dtype=np.uint8)
    mask[..., 3] = 255
    side_wins = []
    for channel, target in enumerate((28, 291)):
        isolated = window.copy()
        if channel == 0:
            isolated[:, 70:] = False
        else:
            isolated[:, :250] = False
        yy, xx = np.where(isolated[35:105])
        if xx.size:
            i = np.argmin((xx - target) ** 2 + (yy - 43) ** 2)
            filled = Image.fromarray(isolated.astype(np.uint8)).copy()
            ImageDraw.floodfill(filled, (int(xx[i]), int(yy[i]) + 35), 255)
            m = np.array(filled) == 255
            mask[..., channel] = np.where(m, 255, 0)
            my, mx = np.where(m)
            if mx.size:
                v0, v1 = float(my.min()) / 180.0, float(my.max() + 1) / 180.0
                # Measure the A-pillar edge in the lower half of the side window where the mirror mounts.
                low = my >= my.min() + (my.max() - my.min()) * 0.45
                lx = mx[low] if low.any() else mx
                u0, u1 = float(lx.min()) / 320.0, float(lx.max() + 1) / 320.0
                side_wins.append((u0, v0, u1, v1))
            else:
                side_wins.append((0.0, 0.12, 0.16, sill) if channel == 0 else (0.84, 0.12, 1.0, sill))
        else:
            side_wins.append((0.0, 0.12, 0.16, sill) if channel == 0 else (0.84, 0.12, 1.0, sill))
    cluster_u, cluster_v = _detect_cluster(cabin, sill)
    dials, screen_box = _detect_gauges(cabin, cluster_u, cluster_v, sill)
    if dials:
        # Refine cluster_u/cluster_v to the horizontal center of the primary dials so the steering wheel aligns too.
        max_r = max(d[2] for d in dials)
        prim = [d for d in dials if d[2] >= max_r * 0.70]
        cluster_u = float(np.mean([d[0] for d in prim]))
        cluster_v = float(np.mean([d[1] for d in prim]))
    elif screen_box is not None:
        cluster_u = (screen_box[0] + screen_box[2]) * 0.5
        cluster_v = (screen_box[1] + screen_box[3]) * 0.5
    info_screen = _detect_infotainment(cabin, sill, cluster_u, dials)
    # Where the open glass really ends (bus/truck windshields run lower than the clamped sill the layout uses): the first
    # transparent run from the top of the centre columns, bridging small gaps, so rain and dirt cover the whole pane.
    col = (cabin[:, int(w * 0.40):int(w * 0.60), 3] < 64).mean(axis=1) > 0.5
    glass_bottom, gap = sill, 0
    for row in range(int(ws_top * h), int(h * 0.95)):
        if col[row]:
            glass_bottom, gap = row / float(h), 0
        else:
            gap += 1
            if gap > 5:
                break
    layout = {
        "glass_bottom": max(sill, min(0.92, glass_bottom)),
        "ws_top": max(0.06, min(0.20, ws_top)),
        "cluster_u": cluster_u,
        "cluster_v": cluster_v,
        "side_wins": (side_wins[0], side_wins[1]),
        "dials": dials,
        "screen_box": screen_box,
        "info_screen": info_screen,
    }
    return cabin, max(0.35, min(0.58, sill)), mask, layout


def load_cabin(path):
    with Image.open(path) as image:
        cabin, sill, mask, layout = _cabin(np.array(image.convert("RGBA")))
    return _texture(cabin), sill, _texture(mask), layout


def _cache_path(kind):
    p = SHEETS[kind]
    st = p.stat()
    tag = hashlib.sha1(f"{_CACHE_VER}|{p.name}|{st.st_size}|{st.st_mtime_ns}".encode()).hexdigest()[:12]
    return CACHE_DIR / f"cockpit_{kind}_{tag}.pkl"


def _decode_sheet(kind):
    """Pure CPU decode + layout detection for cockpit sheet `kind`, cached in RAM and data/cache/cockpits/."""
    with _LOCK:
        hit = _MEM_CACHE.get(kind)
    if hit is not None:
        return hit
    cpath = _cache_path(kind)
    try:
        with open(cpath, "rb") as f:
            data = pickle.load(f)
        with _LOCK:
            _MEM_CACHE[kind] = data
        return data
    except (OSError, ValueError, EOFError, pickle.UnpicklingError):
        pass

    with Image.open(SHEETS[kind]) as image:
        pixels = np.array(image.convert("RGBA"))
    h, w = pixels.shape[:2]
    premultiplied = pixels[..., :3].astype(np.float32) * (pixels[..., 3:4] / 255)
    difference = np.abs(np.diff(premultiplied, axis=0)).mean(axis=(1, 2))
    start = int(h * 0.66)
    split = start + int(difference[start:int(h * 0.89)].argmax()) + 1
    cabin_arr, sill, mask_arr, layout = _cabin(pixels[:split])
    borders = [int(f * w) for f in (0, .155, .315, .48, .648, .82, 1)]
    sprites_arr = {}
    masks_arr = {}
    boxes = {}
    for part, left, right in zip(PARTS, borders, borders[1:]):
        sp = _sprite(pixels[split + 4:, left + 4:right - 4])
        if part == "left":
            m_rgba, box = _extract_glass_mask(sp)
            if (box[0] + box[2]) * 0.5 > 0.5:
                sp = sp[:, ::-1].copy()
                m_rgba = m_rgba[:, ::-1].copy()
                box = (1.0 - box[2], box[1], 1.0 - box[0], box[3])
            masks_arr["left"] = m_rgba
            boxes["left"] = box
        elif part == "rear":
            m_rgba, box = _extract_glass_mask(sp)
            masks_arr["rear"] = m_rgba
            boxes["rear"] = box
        elif part == "gps":
            _, box = _extract_glass_mask(sp, min_frac=0.18, upper_only=True)
            boxes["gps"] = box
        sprites_arr[part] = sp
    data = (cabin_arr, sprites_arr, sill, mask_arr, layout, masks_arr, boxes)
    with _LOCK:
        _MEM_CACHE[kind] = data
    try:
        cpath.parent.mkdir(parents=True, exist_ok=True)
        for old in cpath.parent.glob(f"cockpit_{kind}_*.pkl"):
            if old != cpath:
                old.unlink(missing_ok=True)
        tmp = cpath.with_name(f"{cpath.name}.{os.getpid()}.tmp")
        with open(tmp, "wb") as f:
            pickle.dump(data, f, protocol=pickle.HIGHEST_PROTOCOL)
        os.replace(tmp, cpath)
    except OSError:
        pass
    return data


def prefetch(kind):
    """Warm cockpit sheet for `kind` (or its closest inherited interior) on a background thread."""
    art_k = resolve(kind)
    if art_k is None or art_k not in SHEETS:
        return
    with _LOCK:
        if art_k in _MEM_CACHE or art_k in _PENDING:
            return
        _PENDING.add(art_k)

    def _run():
        try:
            _decode_sheet(art_k)
        except Exception:  # noqa: BLE001
            pass
        finally:
            with _LOCK:
                _PENDING.discard(art_k)

    threading.Thread(target=_run, daemon=True, name=f"cockpit-pre-{art_k}").start()


def load(kind):
    art_k = resolve(kind)
    if art_k is None or art_k not in SHEETS:
        raise KeyError(f"No cockpit sheet for vehicle kind {kind}")
    cabin_arr, sprites_arr, sill, mask_arr, layout, masks_arr, boxes = _decode_sheet(art_k)
    cabin = _texture(cabin_arr)
    mask = _texture(mask_arr)
    sprites = {k: _texture(v) for k, v in sprites_arr.items()}
    masks = {k: _texture(v) for k, v in masks_arr.items()}
    return cabin, sprites, sill, mask, layout, masks, boxes
