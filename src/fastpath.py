"""Optional numba-compiled kernels (pure-Python/numpy fallbacks live next to the callers).

SK242_NUMBA=0 turns them off.  If numba is missing, fails to import or fails to compile, HAVE stays False and the callers use their numpy
code.  Compiled code is cached under data/cache/numba, so only the very first start pays the compile (about a second per kernel)."""
import math
import os

import numpy as np

HAVE = False
hero_hits = None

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

        _e = np.empty(0)
        _hero_hits(0.0, 0.0, np.ones(2), np.zeros(2), np.ones(2), 0.0, _e, _e, _e, _e, _e, np.empty((0, 6)), np.empty((0, 3)))      # compile (or load the cache) now, not mid-frame
        hero_hits = _hero_hits
        HAVE = True
    except Exception:  # noqa: BLE001 - no numba / no compiler cache: the numpy paths are used
        HAVE = False
        hero_hits = None
