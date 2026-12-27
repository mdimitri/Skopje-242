"""Offscreen OpenGL 6-view + night + ensemble contact-sheet renderer for Skopje Central Square Ultra assets.

Usage:
    d:\\GTA\\.runtime\\venv\\Scripts\\python.exe tools/render_square_ultra.py osm_square_warrior_fountain ...
    d:\\GTA\\.runtime\\venv\\Scripts\\python.exe tools/render_square_ultra.py --ensemble wave1 osm_square_*
"""
import argparse
import json
import math
import os
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import ultrabld  # noqa: E402


def load_ultra_mesh(folder: Path, night: bool = False, extra_lamps=()):
    """Load an Ultra GLB through ultrabld._geometry + ultrabld._place (exact runtime path)."""
    manifest_path = folder / "manifest.json"
    asset, = json.loads(manifest_path.read_text(encoding="utf-8"))
    glb_path = folder / asset["name"]
    finishes = []
    pos, normals, rgb, idx, lights, channel = ultrabld._geometry(glb_path.read_bytes(), asset, finishes)
    pos_w, _ring, shade = ultrabld._place(asset, pos, normals)
    # Gamma-convert linear RGB just like ultrabld._bake_file
    srgb = np.where(rgb <= 0.0031308, 12.92 * rgb, 1.055 * np.maximum(rgb, 0.0) ** (1.0 / 2.4) - 0.055)
    if night:
        # Night ambient + warm fixture/window emission + real radial lamp-pole pools
        lit = (lights > 0.5).astype(np.float32)
        if channel == "_WINDOW_ID":
            # Realistic ~65% evening window occupancy using deterministic opening ID hash
            occ = ((np.floor(lights + 0.5).astype(np.int64) * 2654435761) & 255) < 165
            lit = lit * occ.astype(np.float32)
        em = np.asarray(asset.get("nightLighting", {}).get("emissionLinear", [1.0, 0.78, 0.45]), np.float32)
        base = srgb * (0.16 + 0.12 * shade[:, None])
        # Simulate real night.py lamp-pole pools on nearby surfaces
        all_lamps = list(asset.get("lamps") or ()) + list(extra_lamps)
        if all_lamps:
            pool = np.zeros(len(pos_w), np.float32)
            for lp in all_lamps:
                dx = pos_w[:, 0] - lp[0]
                dz = pos_w[:, 2] - lp[1]
                dy = np.maximum(0.0, pos_w[:, 1] - 5.2)
                d2 = dx * dx + dz * dz + dy * dy * 2.0
                pool = np.maximum(pool, np.exp(-d2 / (14.5 * 14.5)))
            warm = np.array([1.0, 0.78, 0.46], np.float32)
            base = base + srgb * warm[None, :] * (pool[:, None] * 0.72)
        glow = np.maximum(srgb * 1.15, em[None, :] * 0.92)
        rgb_out = np.clip(base * (1.0 - lit[:, None]) + glow * lit[:, None], 0.0, 1.0)
        col = np.full((len(pos_w), 4), 255, np.uint8)
        col[:, :3] = np.clip(rgb_out * 255.0, 0, 255)
    else:
        col = np.full((len(pos_w), 4), 255, np.uint8)
        col[:, :3] = np.clip(srgb * shade[:, None] * 255.0, 0, 255)
    p = pos_w[idx]
    uv = np.zeros((len(p), 2), np.float32)
    c = col[idx]
    return asset, p, uv, c


def render_asset_sheet(folder: Path, out_png: Path):
    import pyray as rl
    import gl3d

    asset, p_day, uv, c_day = load_ultra_mesh(folder, night=False)
    _, p_ngt, _, c_ngt = load_ultra_mesh(folder, night=True)

    lo = p_day.min(axis=0)
    hi = p_day.max(axis=0)
    ctr = (lo + hi) * 0.5
    span = hi - lo
    p_day_c = p_day - np.array([ctr[0], lo[1], ctr[2]], np.float32)
    p_ngt_c = p_ngt - np.array([ctr[0], lo[1], ctr[2]], np.float32)
    cy = float(span[1]) * 0.46
    rad = max(float(np.linalg.norm(span)) * 0.68, float(span[1]) * 0.92, 4.0)

    W, H = 1800, 1200
    cols, rows = 3, 2
    cw, ch = W // cols, H // rows

    rl.set_config_flags(rl.FLAG_MSAA_4X_HINT | rl.FLAG_WINDOW_HIDDEN)
    rl.init_window(W, H, "Square Ultra Sheet")
    rl.rl_disable_backface_culling()

    m_day = gl3d.make_model(p_day_c, uv, c_day)
    m_ngt = gl3d.make_model(p_ngt_c, uv, c_ngt)
    rt = rl.load_render_texture(W, H)
    tile_rt = rl.load_render_texture(cw, ch)

    V3 = rl.Vector3
    views = [
        ("Front (South)", V3(0, cy + rad * 0.28, rad * 1.25), m_day, rl.Color(156, 184, 214, 255)),
        ("Right (East)", V3(rad * 1.25, cy + rad * 0.28, 0), m_day, rl.Color(156, 184, 214, 255)),
        ("Back (North)", V3(0, cy + rad * 0.28, -rad * 1.25), m_day, rl.Color(156, 184, 214, 255)),
        ("Left (West)", V3(-rad * 1.25, cy + rad * 0.28, 0), m_day, rl.Color(156, 184, 214, 255)),
        ("3/4 Hero Daylight", V3(rad * 0.92, cy + rad * 0.62, rad * 0.92), m_day, rl.Color(148, 178, 212, 255)),
        ("3/4 Hero Night", V3(rad * 0.92, cy + rad * 0.56, rad * 0.92), m_ngt, rl.Color(14, 18, 32, 255)),
    ]

    rl.begin_texture_mode(rt)
    rl.clear_background(rl.Color(26, 30, 38, 255))
    rl.end_texture_mode()
    for i, (label, eye, model, bg) in enumerate(views):
        gx, gy = i % cols, i // cols
        rl.begin_texture_mode(tile_rt)
        rl.clear_background(bg)
        cam = rl.Camera3D(eye, V3(0.0, cy, 0.0), V3(0.0, 1.0, 0.0), 38.0, rl.CAMERA_PERSPECTIVE)
        rl.begin_mode_3d(cam)
        rl.draw_model(model, V3(0, 0, 0), 1.0, rl.WHITE)
        rl.end_mode_3d()
        rl.end_texture_mode()

        rl.begin_texture_mode(rt)
        rl.draw_texture_rec(tile_rt.texture, rl.Rectangle(0, 0, cw, -ch), rl.Vector2(gx * cw, gy * ch), rl.WHITE)
        rl.draw_rectangle_lines(gx * cw, gy * ch, cw, ch, rl.Color(255, 255, 255, 110))
        rl.draw_rectangle(gx * cw + 10, gy * ch + 10, 260, 28, rl.Color(12, 16, 22, 195))
        rl.draw_text(label, gx * cw + 18, gy * ch + 16, 18, rl.WHITE)
        rl.end_texture_mode()

    rl.begin_texture_mode(rt)
    info = f"{folder.name}  |  {asset['triangles']:,} tris  |  {span[0]:.1f} x {span[1]:.1f} x {span[2]:.1f} m"
    rl.draw_rectangle(10, H - 36, 980, 28, rl.Color(12, 16, 22, 210))
    rl.draw_text(info, 18, H - 30, 18, rl.Color(245, 230, 170, 255))
    rl.end_texture_mode()

    out_png.parent.mkdir(parents=True, exist_ok=True)
    img = rl.load_image_from_texture(rt.texture)
    rl.image_flip_vertical(img)
    rl.export_image(img, str(out_png))
    rl.unload_image(img)
    rl.unload_render_texture(tile_rt)
    rl.unload_render_texture(rt)
    rl.unload_model(m_day)
    rl.unload_model(m_ngt)
    rl.close_window()
    print(f"[render] saved {out_png}", flush=True)


def render_ensemble(folders, out_png: Path, title="Ensemble"):
    import pyray as rl
    import gl3d

    # Gather all lamp-pole world positions across the ensemble so every nearby building/plaza gets night pools
    all_lamps = []
    for f in folders:
        a_, = json.loads((f / "manifest.json").read_text(encoding="utf-8"))
        all_lamps.extend(a_.get("lamps") or ())

    day_parts, ngt_parts = [], []
    total_tris = 0
    for f in folders:
        asset, pd, uv, cd = load_ultra_mesh(f, night=False)
        _, pn, _, cn = load_ultra_mesh(f, night=True, extra_lamps=all_lamps)
        day_parts.append((pd, uv, cd))
        ngt_parts.append((pn, uv, cn))
        total_tris += asset["triangles"]

    P_day = np.concatenate([x[0] for x in day_parts], axis=0)
    U_all = np.concatenate([x[1] for x in day_parts], axis=0)
    C_day = np.concatenate([x[2] for x in day_parts], axis=0)
    P_ngt = np.concatenate([x[0] for x in ngt_parts], axis=0)
    C_ngt = np.concatenate([x[2] for x in ngt_parts], axis=0)

    # Center around Warrior on a Horse (287.3, 151.6)
    CX, CZ = 287.3, 151.6
    P_day = P_day - np.array([CX, 0.0, CZ], np.float32)
    P_ngt = P_ngt - np.array([CX, 0.0, CZ], np.float32)

    W, H = 1800, 1200
    cols, rows = 2, 2
    cw, ch = W // cols, H // rows

    rl.set_config_flags(rl.FLAG_MSAA_4X_HINT | rl.FLAG_WINDOW_HIDDEN)
    rl.init_window(W, H, "Square Ensemble")
    rl.rl_disable_backface_culling()

    m_day = gl3d.make_model(P_day, U_all, C_day)
    m_ngt = gl3d.make_model(P_ngt, U_all, C_ngt)
    rt = rl.load_render_texture(W, H)
    tile_rt = rl.load_render_texture(cw, ch)

    V3 = rl.Vector3
    cams = [
        ("Aerial Oblique (NE -> SW)", V3(78, 58, -72), V3(0, 8, 0), m_day, rl.Color(148, 180, 216, 255)),
        ("Pedestrian: Stone Bridge -> Square", V3(54, 4.2, -50), V3(-5, 9.5, 5), m_day, rl.Color(156, 186, 218, 255)),
        ("Pedestrian: Open Square SW -> NE", V3(-22, 3.8, 22), V3(12, 10.5, -14), m_day, rl.Color(156, 186, 218, 255)),
        ("Night Panorama (Stone Bridge -> Square)", V3(58, 16.0, -54), V3(-6, 9.0, 6), m_ngt, rl.Color(12, 16, 30, 255)),
    ]

    rl.begin_texture_mode(rt)
    rl.clear_background(rl.Color(20, 24, 30, 255))
    rl.end_texture_mode()
    for i, (label, eye, tgt, model, bg) in enumerate(cams):
        gx, gy = i % cols, i // cols
        rl.begin_texture_mode(tile_rt)
        rl.clear_background(bg)
        cam = rl.Camera3D(eye, tgt, V3(0, 1, 0), 42.0, rl.CAMERA_PERSPECTIVE)
        rl.begin_mode_3d(cam)
        rl.draw_model(model, V3(0, 0, 0), 1.0, rl.WHITE)
        rl.end_mode_3d()
        rl.end_texture_mode()

        rl.begin_texture_mode(rt)
        rl.draw_texture_rec(tile_rt.texture, rl.Rectangle(0, 0, cw, -ch), rl.Vector2(gx * cw, gy * ch), rl.WHITE)
        rl.draw_rectangle_lines(gx * cw, gy * ch, cw, ch, rl.Color(255, 255, 255, 110))
        rl.draw_rectangle(gx * cw + 10, gy * ch + 10, 400, 28, rl.Color(12, 16, 22, 200))
        rl.draw_text(label, gx * cw + 18, gy * ch + 16, 18, rl.WHITE)
        rl.end_texture_mode()

    rl.begin_texture_mode(rt)
    rl.draw_rectangle(10, H - 36, 760, 28, rl.Color(12, 16, 22, 215))
    rl.draw_text(f"{title}  |  {len(folders)} assets  |  {total_tris:,} total tris", 18, H - 30, 18, rl.Color(245, 230, 170, 255))
    rl.end_texture_mode()

    out_png.parent.mkdir(parents=True, exist_ok=True)
    img = rl.load_image_from_texture(rt.texture)
    rl.image_flip_vertical(img)
    rl.export_image(img, str(out_png))
    rl.unload_image(img)
    rl.unload_render_texture(tile_rt)
    rl.unload_render_texture(rt)
    rl.unload_model(m_day)
    rl.unload_model(m_ngt)
    rl.close_window()
    print(f"[render] saved ensemble {out_png}", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folders", nargs="+", help="Folder names under assets/buildings/")
    ap.add_argument("--ensemble", default=None, help="Also render combined ensemble sheet with this tag")
    ap.add_argument("--out", type=Path, default=ROOT / "output" / "square_reviews")
    args = ap.parse_args()

    base = ROOT / "assets" / "buildings"
    paths = [base / f for f in args.folders]
    for p in paths:
        render_asset_sheet(p, args.out / f"{p.name}_sheet.png")
    if args.ensemble:
        render_ensemble(paths, args.out / f"ensemble_{args.ensemble}.png", title=f"Skopje Square {args.ensemble}")


if __name__ == "__main__":
    main()
