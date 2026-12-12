"""Optional numba-compiled kernels (pure-Python/numpy fallbacks live next to the callers).

SK242_NUMBA=0 turns them off.  If numba is missing, fails to import or fails to compile, HAVE stays False and the callers use their numpy
code.  Compiled code is cached under data/cache/numba, so only the very first start pays the compile (about a second per kernel)."""
import math
import os

import numpy as np

HAVE = False
hero_hits = skin_arms = ribbon_tops = None

if os.environ.get("SK242_NUMBA") != "0":
    try:
        os.environ.setdefault("NUMBA_CACHE_DIR", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "cache", "numba"))
        from numba import njit

        @njit(cache=True)
        def _hero_hits(x0, z0, dx, dy, el, gy0, ax, ay, sx, sy, top, obbs, circs):
            """Per ray: distance to the first building wall (taller than the road), pedestrian/tree circle or vehicle box (night._hero_hits)."""
            n = el.shape[0]
            hit = el.copy()
            for r in range(n):
                best = el[r]
                ddx = dx[r]
                ddy = dy[r]
                for w in range(ax.shape[0]):
                    if top[w] < gy0 + 0.5:
                        continue
                    den = ddx * sy[w] - ddy * sx[w]
                    if -1e-9 < den < 1e-9:
                        continue
                    t = ((ax[w] - x0) * sy[w] - (ay[w] - z0) * sx[w]) / den
                    if not (0.0 < t < best):
                        continue
                    u = ((ax[w] - x0) * ddy - (ay[w] - z0) * ddx) / den
                    if 0.0 <= u <= 1.0:
                        best = t
                for c in range(circs.shape[0]):
                    vx = circs[c, 0] - x0
                    vy = circs[c, 1] - z0
                    proj = vx * ddx + vy * ddy
                    if proj <= 0.0 or proj >= best + circs[c, 2]:
                        continue
                    d2 = vx * vx + vy * vy - proj * proj
                    rr = circs[c, 2] * circs[c, 2]
                    if d2 < rr:
                        t = proj - math.sqrt(rr - d2)
                        if 0.15 < t < best:
                            best = t
                for b in range(obbs.shape[0]):
                    cx, cy, ca, sa, hl, hw = obbs[b, 0], obbs[b, 1], obbs[b, 2], obbs[b, 3], obbs[b, 4], obbs[b, 5]
                    rx0 = x0 - cx
                    ry0 = z0 - cy
                    lx0 = rx0 * ca + ry0 * sa
                    ly0 = -rx0 * sa + ry0 * ca
                    ldx = ddx * ca + ddy * sa
                    ldy = -ddx * sa + ddy * ca
                    if abs(ldx) < 1e-7:
                        if abs(lx0) > hl:
                            continue
                        txmin = -1e9
                        txmax = 1e9
                    else:
                        inv = 1.0 / ldx
                        t1 = (-hl - lx0) * inv
                        t2 = (hl - lx0) * inv
                        txmin = min(t1, t2)
                        txmax = max(t1, t2)
                    if abs(ldy) < 1e-7:
                        if abs(ly0) > hw:
                            continue
                        tymin = -1e9
                        tymax = 1e9
                    else:
                        inv = 1.0 / ldy
                        t1 = (-hw - ly0) * inv
                        t2 = (hw - ly0) * inv
                        tymin = min(t1, t2)
                        tymax = max(t1, t2)
                    tmin = max(txmin, tymin)
                    tmax = min(txmax, tymax)
                    if tmax >= tmin and 0.15 < tmin < best:
                        best = tmin
                hit[r] = best
            return hit

        @njit(cache=True)
        def _skin_arms(pos, nrm, ba, bb, wb, M, T, col, nail, ember, lights, gloss, night, pulse, inv, pos_out, col_out):
            """Skin and light the cockpit arms (CockpitArms._pose_cpu): unique vertices first, then the triangle soup the GPU gets."""
            n = pos.shape[0]
            p = np.empty((n, 3), np.float32)
            c = np.empty((n, 3), np.uint8)
            for i in range(n):
                nx = ny = nz = 0.0
                px = py = pz = 0.0
                for s in range(2):
                    b = bb[i] if s else ba[i]
                    w = float(wb[i]) if s else 1.0 - wb[i]
                    if w <= 1e-5:
                        continue
                    m = M[b]
                    x, y, z = pos[i, 0], pos[i, 1], pos[i, 2]
                    px += (m[0, 0] * x + m[0, 1] * y + m[0, 2] * z + T[b, 0]) * w
                    py += (m[1, 0] * x + m[1, 1] * y + m[1, 2] * z + T[b, 1]) * w
                    pz += (m[2, 0] * x + m[2, 1] * y + m[2, 2] * z + T[b, 2]) * w
                    x, y, z = nrm[i, 0], nrm[i, 1], nrm[i, 2]
                    nx += (m[0, 0] * x + m[0, 1] * y + m[0, 2] * z) * w
                    ny += (m[1, 0] * x + m[1, 1] * y + m[1, 2] * z) * w
                    nz += (m[2, 0] * x + m[2, 1] * y + m[2, 2] * z) * w
                p[i, 0], p[i, 1], p[i, 2] = px, py, pz
                if ember[i]:
                    shade = pulse
                else:
                    k = 1.0 / max(math.sqrt(nx * nx + ny * ny + nz * nz), 1e-6)
                    key = max(0.0, (nx * lights[0, 0] + ny * lights[0, 1] + nz * lights[0, 2]) * k)
                    fill = max(0.0, (nx * lights[1, 0] + ny * lights[1, 1] + nz * lights[1, 2]) * k)
                    rim = max(0.0, (nx * lights[2, 0] + ny * lights[2, 1] + nz * lights[2, 2]) * k)
                    shade = 0.58 + 0.36 * key + 0.15 * fill + 0.06 * rim
                    if gloss and nail[i]:
                        shade += key ** 6 * 0.28
                    shade *= night
                for j in range(3):
                    c[i, j] = int(min(255.0, max(0.0, col[i, j] * shade + 6.0 * night)))
            for k in range(inv.shape[0]):
                i = inv[k]
                for j in range(3):
                    pos_out[k, j] = p[i, j]
                    col_out[k, j] = c[i, j]

        @njit(cache=True)
        def _ribbon_tops(x0, y0, step, segs, out):
            """The road ribbons over 4 x 4 points (World._hsub_cell): highest asphalt top, -1 bare ground, -2 pavement only."""
            for j in range(4):
                y = y0 + j * step
                for i in range(4):
                    x = x0 + i * step
                    top = -1.0
                    for s in range(segs.shape[0]):
                        if not (segs[s, 0] <= x <= segs[s, 1] and segs[s, 2] <= y <= segs[s, 3]):
                            continue
                        px, py, dx, dy = x - segs[s, 4], y - segs[s, 5], segs[s, 6], segs[s, 7]
                        t = max(0.0, min(1.0, (px * dx + py * dy) / segs[s, 8]))
                        d = math.hypot(px - dx * t, py - dy * t)
                        hw = segs[s, 9]
                        if segs[s, 13] >= 0.0 and d < hw:
                            top = max(top, segs[s, 13])
                        elif top == -1.0 and d < hw + segs[s, 12] and segs[s, 11 if dx * py > dy * px else 10] > 0.0:
                            top = -2.0
                    out[j * 4 + i] = top

        _e = np.empty(0)
        _hero_hits(0.0, 0.0, np.ones(2), np.zeros(2), np.ones(2), 0.0, _e, _e, _e, _e, _e, np.empty((0, 6)), np.empty((0, 3)))      # compile (or load the cache) now, not mid-frame
        _f3, _i1, _b1 = np.zeros((1, 3), np.float32), np.zeros(1, np.int64), np.zeros(1, np.bool_)
        _skin_arms(_f3, _f3, _i1, _i1, np.zeros(1, np.float32), np.zeros((1, 3, 3), np.float32), _f3, _f3, _b1, _b1, np.zeros((3, 3), np.float32),
                   True, 1.0, 1.0, _i1, np.zeros((1, 3), np.float32), np.zeros((1, 4), np.uint8))
        _ribbon_tops(0.0, 0.0, 0.5, np.ones((1, 14)), np.empty(16))
        hero_hits, skin_arms, ribbon_tops = _hero_hits, _skin_arms, _ribbon_tops
        HAVE = True
    except Exception:  # noqa: BLE001 - no numba / no compiler cache: the numpy paths are used
        HAVE = False
        hero_hits = skin_arms = ribbon_tops = None
