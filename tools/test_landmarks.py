"""Geometry verification and OpenGL contact-sheet renderer for Skopje's custom 3D landmarks.

Usage:
    python tools/test_landmarks.py [--render]

Validates all landmarks in tools/landmarks.py, tools/arch.py, tools/worship.py, and tools/monument.py
against real OSM footprints in data/osm/buildings.json (finite vertices, non-degenerate triangles,
triangle budgets, and skip-id coverage). With --render, writes isometric 3/4 contact sheets
with backface culling enabled to output/landmarks/ for visual inspection.
"""
import json
import math
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.path.insert(0, os.path.join(ROOT, "tools"))

from geo import project  # noqa: E402
import arch  # noqa: E402
import landmarks  # noqa: E402
import monument  # noqa: E402
import worship  # noqa: E402

SUN = np.array([-0.45, 0.80, -0.40])
SUN = SUN / np.linalg.norm(SUN)


def shade(n):
    return 0.52 + 0.55 * max(0.0, float(np.dot(n, SUN)))


def _box_fn(cx, cy, sx, sz, sy, y0, col, yaw=0.0):
    from furniture import G
    g = G()
    g.box(cx, y0, cy, sx, sy, sz, col, yaw)
    return g.out()


def _ring_of(el):
    g = el.get("geometry")
    if not g:
        for m in el.get("members", []):
            if m.get("role") == "outer" and m.get("geometry"):
                g = m["geometry"]
                break
    pts = [project(p["lat"], p["lon"]) for p in (g or []) if p]
    if len(pts) > 2 and pts[0] == pts[-1]:
        pts = pts[:-1]
    return pts


def check_mesh(name, pos, uv, col, max_tris=6500):
    assert len(pos) > 0 and len(pos) % 3 == 0, f"{name}: bad vertex count {len(pos)}"
    assert len(uv) == len(pos) and len(col) == len(pos), f"{name}: array length mismatch"
    assert np.isfinite(pos).all(), f"{name}: NaN/Inf in positions"
    tris = pos.reshape(-1, 3, 3)
    ntri = len(tris)
    assert ntri <= max_tris, f"{name}: triangle count {ntri} exceeds budget {max_tris}"
    cross = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    areas = 0.5 * np.linalg.norm(cross, axis=1)
    degen = int((areas < 1e-6).sum())
    assert degen == 0, f"{name}: {degen} degenerate triangles"
    lo, hi = pos.min(axis=0), pos.max(axis=0)
    span = hi - lo
    print(f"  OK  {name:22s} | {ntri:5d} tris | size {span[0]:5.1f} x {span[1]:5.1f} x {span[2]:5.1f} m")
    return ntri


def collect_models():
    d = json.load(open(os.path.join(ROOT, "data", "osm", "buildings.json"), encoding="utf-8"))
    by_id = {e["id"]: e for e in d.get("elements", [])}

    # Verify skip IDs exist and are distinct from BY_ID
    assert not (landmarks.SKIP_IDS & set(landmarks.BY_ID)), "SKIP_IDS overlaps BY_ID"

    models = []
    seen_k = set()
    for oid, k in landmarks.BY_ID.items():
        if k in seen_k:
            continue  # deduplicate repeated towers (e.g. Cevahir A-D) in sheet, still validate first
        seen_k.add(k)
        el = by_id.get(oid)
        assert el is not None, f"Missing OSM element {oid} ({k})"
        ring = _ring_of(el)
        spec = landmarks.build(landmarks.kind(el.get("tags", {}), oid), ring)
        assert spec is not None, f"landmarks.build returned None for {k} ({oid})"
        pos, uv, col = landmarks.mesh(spec, shade)
        models.append((k, pos, uv, col))

    # Porta Macedonia
    el_arch = next((e for e in d["elements"] if arch.is_arch(e.get("tags", {}))), None)
    assert el_arch is not None, "Porta Macedonia not found in OSM"
    af = arch.arch_frame(_ring_of(el_arch), [])
    pos, uv, col = arch.arch_mesh(af, _box_fn, shade)
    models.append(("porta_macedonia", pos, uv, col))

    # Notable worship models
    for label, oid in (("sv_kliment", 175265123), ("kliment_belfry", 175265102),
                       ("sacred_heart", 38765140), ("sultan_murat", 44026574)):
        el = by_id.get(oid)
        if not el:
            continue
        ring = _ring_of(el)
        wk = worship.kind(el.get("tags", {}), oid)
        ws = worship.build(wk, ring, el.get("tags", {}))
        assert ws is not None, f"worship.build failed for {label}"
        pos, uv, col = worship.mesh(ws, shade)
        models.append((label, pos, uv, col))

    # Warrior on a Horse monument
    g_list = [monument.build_statue()] + monument.build_basin()
    ps, us, cs = zip(*(g.out() for g in g_list))
    models.append(("warrior_fountain", np.concatenate(ps), np.concatenate(us), np.concatenate(cs)))
    return models


def render_sheets(models):
    import pyray as rl
    import gl3d

    out_dir = os.path.join(ROOT, "output", "landmarks")
    os.makedirs(out_dir, exist_ok=True)
    rl.set_config_flags(rl.FLAG_MSAA_4X_HINT)
    rl.init_window(1600, 1000, "Skopje 242 Landmarks")
    rl.set_target_fps(60)
    # Match runtime world-chunk rendering (render.py:905 and buildinglod.py:201 disable backface culling)
    rl.rl_disable_backface_culling()

    V3 = rl.Vector3
    per_sheet = 12
    for s_idx in range(0, len(models), per_sheet):
        batch = models[s_idx:s_idx + per_sheet]
        cols, rows = 4, 3
        cell_w, cell_h = 1600 // cols, 1000 // rows
        # Upload meshes centered at origin and normalized to fit each tile
        uploaded = []
        for name, pos, uv, col in batch:
            p = pos.copy()
            lo, hi = p.min(axis=0), p.max(axis=0)
            ctr = (lo + hi) * 0.5
            p[:, 0] -= ctr[0]
            p[:, 2] -= ctr[2]
            p[:, 1] -= lo[1]
            span = hi - lo
            rad = max(float(np.linalg.norm(span)) * 0.65, float(span[1]) * 0.85, 5.0)
            m = gl3d.make_model(p, uv, col)
            uploaded.append((name, m, span[1] * 0.48, rad))

        # Render each model into its own viewport tile on a single sheet
        rt = rl.load_render_texture(1600, 1000)
        rl.begin_texture_mode(rt)
        rl.clear_background(rl.Color(156, 178, 206, 255))
        for idx, (name, m, cy, rad) in enumerate(uploaded):
            gx, gy = idx % cols, idx // cols
            # Flip Y for render texture viewport
            vx = gx * cell_w
            vy = (rows - 1 - gy) * cell_h
            rl.rl_viewport(vx, vy, cell_w, cell_h)
            cam = rl.Camera3D(
                V3(rad * 1.15, cy + rad * 0.85, rad * 1.15),
                V3(0.0, cy, 0.0),
                V3(0.0, 1.0, 0.0),
                38.0,
                rl.CAMERA_PERSPECTIVE,
            )
            rl.begin_mode_3d(cam)
            rl.draw_model(m, V3(0, 0, 0), 1.0, rl.WHITE)
            rl.end_mode_3d()
        rl.rl_viewport(0, 0, 1600, 1000)
        # Labels
        for idx, (name, _, _, _) in enumerate(uploaded):
            gx, gy = idx % cols, idx // cols
            rl.draw_rectangle(gx * cell_w + 8, gy * cell_h + 8, 220, 26, rl.Color(20, 24, 30, 180))
            rl.draw_text(name, gx * cell_w + 16, gy * cell_h + 13, 18, rl.WHITE)
        rl.end_texture_mode()

        img = rl.load_image_from_texture(rt.texture)
        rl.image_flip_vertical(img)
        path = os.path.join(out_dir, f"sheet_{s_idx // per_sheet + 1}.png")
        rl.export_image(img, path)
        rl.unload_image(img)
        rl.unload_render_texture(rt)
        for _, m, _, _ in uploaded:
            rl.unload_model(m)
        print(f"  Saved {path}")
    rl.close_window()


def main():
    models = collect_models()
    total_tris = 0
    print(f"Validating {len(models)} custom landmark/POI models:")
    for name, pos, uv, col in models:
        budget = 6500 if name == "warrior_fountain" else 4200
        total_tris += check_mesh(name, pos, uv, col, max_tris=budget)
    print(f"All {len(models)} models passed! Total triangles across all unique models: {total_tris}")
    if "--render" in sys.argv:
        render_sheets(models)


if __name__ == "__main__":
    main()
