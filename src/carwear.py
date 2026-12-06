"""GPU texture atlas for the 100 car wear decals in assets/car_wear/."""
import hashlib
import os
from pathlib import Path

import numpy as np
from PIL import Image
import pyray as rl

DIRECTORY = Path(__file__).resolve().parents[1] / "assets" / "car_wear"
GRID = 10
COUNT = GRID * GRID
TILE = 128
WEAR_MAP = 1  # texture1 (MATERIAL_MAP_METALNESS), unused on CAR_FS and OBJECT_FS

_atlas = None
_tried = False
_strength = 0.2
_strength_locs = {}


def _extract_tile(path, idx):
    """Load one wear_XX.png and separate authentic wear RGB from its neutral grey backdrop."""
    with Image.open(path) as image:
        w, h = image.size
        # Trim the outer ~6% of sheet-1/2 tiles to remove any residual AI-sheet grid borders.
        if idx < 50 and w >= 128 and h >= 128:
            pad_x, pad_y = w // 14, h // 14
            image = image.crop((pad_x, pad_y, w - pad_x, h - pad_y))
        if image.size != (TILE, TILE):
            image = image.resize((TILE, TILE), Image.Resampling.LANCZOS)
        rgb = np.asarray(image.convert("RGB"), dtype=np.float32) / 255.0

    # Fit a smooth bilinear backdrop from the 4 corners/edges so slight lighting gradients
    # across the AI-generated grey sheets do not leak into the alpha mask.
    top = np.median(rgb[:4, :, :], axis=0)
    bot = np.median(rgb[-4:, :, :], axis=0)
    left = np.median(rgb[:, :4, :], axis=1)
    right = np.median(rgb[:, -4:, :], axis=1)
    t = np.linspace(0.0, 1.0, TILE, dtype=np.float32)
    bg_y = top[None, :, :] * (1.0 - t[:, None, None]) + bot[None, :, :] * t[:, None, None]
    bg_x = left[:, None, :] * (1.0 - t[None, :, None]) + right[:, None, :] * t[None, :, None]
    bg = 0.5 * (bg_y + bg_x)
    # Keep backdrop strictly neutral so rust/mud touching an edge does not cancel itself out.
    bg_lum = (bg[..., 0] * 0.299 + bg[..., 1] * 0.587 + bg[..., 2] * 0.114)[..., None]
    bg = np.clip(bg_lum, 0.38, 0.62)

    diff = np.abs(rgb - bg)
    lum = rgb[..., 0] * 0.299 + rgb[..., 1] * 0.587 + rgb[..., 2] * 0.114
    lum_dev = np.abs(lum - bg_lum[..., 0])
    chroma = np.max(rgb, axis=-1) - np.min(rgb, axis=-1)

    # Fine micro-wear (50..99: swirls, water spots, pin chips) has subtler contrast on flat grey.
    fine = idx >= 50
    if fine:
        signal = np.maximum(lum_dev * 3.8, chroma * 3.0)
        lo, hi = 0.048, 0.28
    else:
        signal = np.maximum(np.max(diff, axis=-1) * 2.1, chroma * 2.6)
        lo, hi = 0.095, 0.42

    alpha = np.clip((signal - lo) / (hi - lo), 0.0, 1.0)
    alpha = alpha * alpha * (3.0 - 2.0 * alpha)

    # Soft border fade guarantees zero seams at atlas cell boundaries even with mipmaps.
    edge = np.minimum(t, 1.0 - t)
    margin = 0.11 if fine else 0.18
    fade_1d = np.clip(edge / margin, 0.0, 1.0)
    fade_1d = fade_1d * fade_1d * (3.0 - 2.0 * fade_1d)
    alpha *= fade_1d[:, None] * fade_1d[None, :]

    # Store clean wear RGB (neutral grey where transparent to prevent dark mipmap fringes).
    out_rgb = rgb * alpha[..., None] + 0.5 * (1.0 - alpha[..., None])
    out = np.empty((TILE, TILE, 4), dtype=np.uint8)
    out[..., :3] = np.clip(out_rgb * 255.0 + 0.5, 0, 255).astype(np.uint8)
    out[..., 3] = np.clip(alpha * 255.0 + 0.5, 0, 255).astype(np.uint8)
    return out


def _atlas_pixels():
    """Decode and cache the 10x10 car wear atlas in data/cache/carwear-<hash>.npy."""
    paths = [DIRECTORY / f"wear_{i:02d}.png" for i in range(COUNT)]
    if not all(p.is_file() for p in paths):
        return None
    stamp = hashlib.sha1(Path(__file__).read_bytes())
    for p in paths:
        st = p.stat()
        stamp.update(f"{p.name}|{st.st_size}|{st.st_mtime_ns}".encode())
    cache = Path(__file__).resolve().parents[1] / "data" / "cache" / f"carwear-{stamp.hexdigest()[:12]}.npy"
    try:
        arr = np.load(cache)
        if arr.shape == (GRID * TILE, GRID * TILE, 4) and arr.dtype == np.uint8:
            return arr
    except (OSError, ValueError):
        pass

    atlas = np.empty((GRID * TILE, GRID * TILE, 4), dtype=np.uint8)
    for i, p in enumerate(paths):
        r, c = divmod(i, GRID)
        atlas[r * TILE:(r + 1) * TILE, c * TILE:(c + 1) * TILE] = _extract_tile(p, i)

    try:
        cache.parent.mkdir(parents=True, exist_ok=True)
        for old in cache.parent.glob("carwear-*.npy"):
            old.unlink(missing_ok=True)
        tmp = cache.with_name(f"{cache.name}.{os.getpid()}.tmp")
        with open(tmp, "wb") as f:
            np.save(f, atlas)
        os.replace(tmp, cache)
    except OSError:
        pass
    return atlas


def atlas():
    """Lazily upload and return the shared 10x10 car wear GPU texture (or None if unavailable)."""
    global _atlas, _tried
    if _atlas is not None:
        return _atlas
    if _tried:
        return None
    _tried = True
    try:
        px = _atlas_pixels()
        if px is None:
            return None
        h, w = px.shape[:2]
        image = rl.Image(rl.ffi.from_buffer(px), w, h, 1, rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8)
        tex = rl.load_texture_from_image(image)
        if not tex.id:
            return None
        rl.gen_texture_mipmaps(tex)
        rl.set_texture_filter(tex, rl.TEXTURE_FILTER_TRILINEAR)
        rl.set_texture_wrap(tex, rl.TEXTURE_WRAP_CLAMP)
        _atlas = tex
    except Exception as exc:  # noqa: BLE001
        print(f"[gfx] car wear atlas unavailable: {exc}")
        _atlas = None
    return _atlas


def register(shader):
    """Bind the car wear sampler, readiness flag, and strength uniform on a vehicle shader."""
    tex = atlas()
    loc_t = rl.get_shader_location(shader, "texture1")
    loc_on = rl.get_shader_location(shader, "carWearReady")
    loc_k = rl.get_shader_location(shader, "carWearStrength")
    if loc_t >= 0:
        rl.set_shader_value(shader, loc_t, rl.ffi.new("int *", WEAR_MAP), rl.SHADER_UNIFORM_INT)
    if loc_on >= 0:
        rl.set_shader_value(shader, loc_on, rl.ffi.new("int *", 1 if tex is not None else 0), rl.SHADER_UNIFORM_INT)
    if loc_k >= 0:
        rl.set_shader_value(shader, loc_k, rl.ffi.new("float *", _strength), rl.SHADER_UNIFORM_FLOAT)
        _strength_locs[shader.id] = (shader, loc_k)


def set_strength(value):
    """Set global vehicle wear visibility (0.0 = clean, 0.2 = default, 1.0 = heavily rundown)."""
    global _strength
    v = max(0.0, min(1.0, float(value)))
    if abs(v - _strength) < 1e-4:
        return
    _strength = v
    buf = rl.ffi.new("float *", _strength)
    for shader, loc in _strength_locs.values():
        rl.set_shader_value(shader, loc, buf, rl.SHADER_UNIFORM_FLOAT)


def bind(model):
    """Attach the shared car wear atlas to a vehicle model's material slot 1."""
    tex = atlas()
    if model is not None and tex is not None:
        model.materials[0].maps[WEAR_MAP].texture = tex


def close():
    global _atlas, _tried
    if _atlas is not None:
        rl.unload_texture(_atlas)
        _atlas = None
    _tried = False
    _strength_locs.clear()
