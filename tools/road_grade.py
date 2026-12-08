"""CS2-style roadbed grading: level cross-sections and smooth longitudinal profiles for ground streets.

Drivable ground edges on hillsides, embankment flanks, or near quay walls often inherit harsh cross-slopes
(15-100%), transverse cupping, or sharp longitudinal grade breaks from the 10 m terrain grid or adjacent cuts.
This pass selectively grades ONLY those offending corridors in the 1 m height overlay (T.q):
  * Smooth longitudinal centerline profile (pinned at shared junction nodes so intersecting streets meet cleanly)
  * Level carriageway + sidewalk cross-section (within hw + 2.0 m)
  * Smooth 1:2 cut/fill transition slopes back into natural terrain outside the sidewalk
  * Smooth distance-faded exclusion around buildings, water, underpasses, and bridge ends + 2D Laplacian
    smoothing of the delta field so grading NEVER creates a sharp 1 m cliff step beside a building or joint.
"""
import math
import os
import numpy as np

import quays
import ramps
import underpass

CAMBER_TRIGGER = 0.095       # grade edges whose cross-slope exceeds 9.5 %
CUP_TRIGGER = 0.18           # ... or whose transverse cupping exceeds 18 cm
BREAK_TRIGGER = 0.075        # ... or whose 2 m longitudinal grade break exceeds 7.5 %
SIDE_SLOPE = 0.45            # gentle cut/fill bank outside the sidewalk edge
MAX_DELTA = 8.0              # cap vertical cut/fill per post; what a retaining wall absorbs is part of it
G_COUNTRY = 0.12             # steepest street grade outside the built-up area (Martin 2026-12-08)
G_CITY = 0.06                # ... and inside it
G_MARGIN = 0.7              # the profile aims a little under the limit so the smoothing never overshoots it
WALL_FROM = 1.8              # a cut/fill deeper than this at the roadbed edge is held by a retaining wall ...
WALL_MAX = 3.5               # ... up to this tall (the bank above / below it eases out as before)
WALL_OFF = 0.5               # the wall stands this far outside the sidewalk edge
PIN_RAMP = 60.0              # m over which the profile eases back onto the ground at a bridge end / tunnel mouth / map edge
DEV_FIX = 2.5                # a street whose limit-profile lies within this of the ground is graded fully ...
DEV_FIX_MAX = 5.0            # ... and not at all beyond this (too steep to fix by cutting: the grade stays natural)
DEV_MAX = 5.0                # the roadbed never leaves the ground by more than this (cut / fill + wall)
WALL_COL = (176, 172, 164)
SW_PAD = 2.0                 # level roadbed extends this far past carriageway edge (sidewalk)
BLOCK_FADE = 6.0             # smooth fade distance (m) before any building, water, bridge end, or underpass


def _resample_2m(pts):
    out = [pts[0]]
    for a, b in zip(pts, pts[1:]):
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        n = max(1, int(math.ceil(L / 2.0)))
        for k in range(1, n + 1):
            out.append((a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n))
    return np.asarray(out, dtype=np.float64)


def _smooth_profile(h, win=11):
    """Smooth 1D elevation array while pinning endpoints and easing smoothly into them."""
    n = len(h)
    if n < 5:
        return h.copy()
    k = min(win, n if n % 2 == 1 else n - 1)
    if k < 3:
        return h.copy()
    pad = k // 2
    ext = np.concatenate([np.full(pad, h[0]), h, np.full(pad, h[-1])])
    sm = np.convolve(ext, np.ones(k) / k, mode="same")[pad:pad + n]
    m = min(6, n // 2)
    u = np.linspace(0.0, 1.0, m)
    w = u * u * (3.0 - 2.0 * u)
    out = sm.copy()
    out[:m] = h[:m] * (1.0 - w) + sm[:m] * w
    out[-m:] = h[-m:] * (1.0 - w[::-1]) + sm[-m:] * w[::-1]
    out[0], out[-1] = h[0], h[-1]
    return out


def _mask_fade(mask_arr, cell, fade_m):
    """Compute a [0..1] smoothstep clearance field from a boolean obstacle mask (0 on obstacle, 1 beyond fade_m)."""
    if mask_arr is None or not mask_arr.any():
        return None
    steps = max(1, int(math.ceil(fade_m / max(cell, 0.25))))
    # Fast L-infinity / chamfer distance transform in `steps` iterations (only needs distances 0..steps)
    dist = np.where(mask_arr, 0, steps + 1).astype(np.int16)
    for _ in range(steps):
        d = dist.copy()
        d[1:, :] = np.minimum(d[1:, :], dist[:-1, :] + 1)
        d[:-1, :] = np.minimum(d[:-1, :], dist[1:, :] + 1)
        d[:, 1:] = np.minimum(d[:, 1:], dist[:, :-1] + 1)
        d[:, :-1] = np.minimum(d[:, :-1], dist[:, 1:] + 1)
        dist = d
    u = np.clip((dist.astype(np.float32) * float(cell)) / float(fade_m), 0.0, 1.0)
    return (u * u * (3.0 - 2.0 * u)).astype(np.float32)



def _cityness(bld_arr, cell, win_m=160.0, share=0.07):
    """Boolean raster: True where buildings cover more than `share` of the window around (built-up area)."""
    if bld_arr is None:
        return None
    b = np.asarray(bld_arr, np.float32)
    r = max(1, int(win_m / 2 / max(cell, 0.25)))
    ii = np.pad(b, ((1, 0), (1, 0))).cumsum(0).cumsum(1)
    h, w = b.shape
    y0 = np.clip(np.arange(h) - r, 0, h); y1 = np.clip(np.arange(h) + r + 1, 0, h)
    x0 = np.clip(np.arange(w) - r, 0, w); x1 = np.clip(np.arange(w) + r + 1, 0, w)
    tot = ii[y1][:, x1] - ii[y0][:, x1] - ii[y1][:, x0] + ii[y0][:, x0]
    area = (y1 - y0)[:, None] * (x1 - x0)[None, :]
    return (tot / np.maximum(area, 1)) > share


def _envelope(H, c, na, nb, nn, upper):
    """Lowest (upper=True) / highest g-Lipschitz profile still above / below every ground sample, over a graph of chains.
    H, c: per-edge arrays (height, cumulative grade allowance along the edge); na, nb: node of each end; nn: node count."""
    sg = 1.0 if upper else -1.0
    Hs = [sg * h for h in H]
    n_u = np.full(nn, -1e18)
    loc = []
    for h, c_, a, b in zip(Hs, c, na, nb):
        f = np.maximum.accumulate(h + c_) - c_                     # from samples before / at i, seen at i
        r = (np.maximum.accumulate((h - c_)[::-1]))[::-1] + c_      # from samples after / at i
        e = np.maximum(f, r)
        loc.append(e)
        n_u[a] = max(n_u[a], e[0]); n_u[b] = max(n_u[b], e[-1])
    tot = np.array([c_[-1] for c_ in c])
    na_, nb_ = np.asarray(na), np.asarray(nb)
    for _ in range(100000):                                         # node values: one hop per round
        old = n_u.copy()
        np.maximum.at(n_u, nb_, n_u[na_] - tot)
        np.maximum.at(n_u, na_, n_u[nb_] - tot)
        if np.array_equal(old, n_u):
            break
    out = []
    for e, c_, a, b, t in zip(loc, c, na, nb, tot):
        out.append(sg * np.maximum(e, np.maximum(n_u[a] - c_, n_u[b] - (t - c_))))
    return out


def _profiles(H_list, ds_list, city_list, na, nb, keys_list, pins=(), ramp=PIN_RAMP, iters=140):
    """One smooth profile per edge: within G_CITY / G_COUNTRY, as close to the ground as possible, shared at nodes."""
    nn = max(max(na), max(nb)) + 1
    c = [np.concatenate([[0.0], np.cumsum(np.where(ct[:-1] | ct[1:], G_CITY, G_COUNTRY) * G_MARGIN * ds)])
         for ds, ct in zip(ds_list, city_list)]
    U = _envelope(H_list, c, na, nb, nn, True)
    L = _envelope(H_list, c, na, nb, nn, False)
    def _fix(H, u, l):
        d = 0.5 * (u + l) - H
        t = np.clip((DEV_FIX_MAX - np.abs(d)) / (DEV_FIX_MAX - DEV_FIX), 0.0, 1.0)
        return H + d * t * t * (3.0 - 2.0 * t)                     # a street that would need a deep cut stays on its natural slope
    h0 = [_fix(H, u, l) for H, u, l in zip(H_list, U, L)]
    # the profile eases back onto the ground towards every pinned node (a bridge end, tunnel mouth or the map edge continues there)
    if len(pins):
        s_list = [np.concatenate([[0.0], np.cumsum(ds)]) for ds in ds_list]
        nd = np.full(max(max(na), max(nb)) + 1, 1e9)
        pin_a = np.asarray(sorted(pins))
        nd[pin_a] = 0.0
        tot = np.array([s_[-1] for s_ in s_list])
        na_, nb_ = np.asarray(na), np.asarray(nb)
        for _ in range(100000):
            old_ = nd.copy()
            np.minimum.at(nd, nb_, nd[na_] + tot)
            np.minimum.at(nd, na_, nd[nb_] + tot)
            if np.array_equal(old_, nd):
                break
        out_ = []
        for h, H, s_, a, b, t in zip(h0, H_list, s_list, na, nb, tot):
            u = np.clip(np.minimum(nd[a] + s_, nd[b] + t - s_) / ramp, 0.0, 1.0)
            out_.append(H + (h - H) * (u * u * (3.0 - 2.0 * u)))
        h0 = out_
    # global smoothing over the shared-sample graph (an average of g-Lipschitz profiles is g-Lipschitz)
    gid = {}
    arrs = []
    for k, keys in enumerate(keys_list):
        arrs.append(np.array([gid.setdefault(q, len(gid)) for q in keys]))
    h = np.zeros(len(gid))
    for a, v in zip(arrs, h0):
        h[a] = v
    A = np.concatenate([a[:-1] for a in arrs]); B = np.concatenate([a[1:] for a in arrs])
    deg = np.bincount(np.concatenate([A, B]), minlength=len(h)).astype(np.float64)
    for _ in range(iters):
        nbs = np.bincount(A, h[B], len(h)) + np.bincount(B, h[A], len(h))
        h = np.where(deg > 0, 0.5 * h + 0.5 * nbs / np.maximum(deg, 1.0), h)
    return [h[a] for a in arrs]


def grade_roads(T, edges, decks, upass, bld_arr, water_arr, cell, hx, hy, log=print):
    """Selectively grade ground drivable edges with harsh cross-slope, cupping, or sharp grade breaks.
    Modifies T.q in place and returns stats dict."""
    S = quays.QSTEP
    ug = underpass.grid(upass) if upass else {}

    # Combine building + water masks into one smooth clearance weight field [0..1]
    obs_mask = None
    if bld_arr is not None:
        obs_mask = np.asarray(bld_arr, bool)
    if water_arr is not None:
        wm = np.asarray(water_arr, bool)
        obs_mask = wm if obs_mask is None else (obs_mask | wm)
    obs_clear = _mask_fade(obs_mask if not os.environ.get('SK242_GRADE_NOOBS') else None, cell, BLOCK_FADE)
    oh, ow = obs_clear.shape if obs_clear is not None else (0, 0)

    # Spatial index of elevated bridge decks & bridge endpoints
    deck_grid = {}
    br_end_grid = {}
    for d in (decks.values() if isinstance(decks, dict) else decks or ()):
        if d.hw < 2.5:
            continue
        for p_e in (d.pts[0], d.pts[-1]):
            br_end_grid.setdefault((int(p_e[0] // 16), int(p_e[1] // 16)), []).append(p_e)
        hi = [h_ - T.hs(x_, y_) >= 1.5 for (x_, y_), h_ in zip(d.pts, d.h)]
        for k in range(len(d.pts) - 1):
            if not (hi[k] or hi[k + 1]):
                continue
            (ax, ay), (bx, by) = d.pts[k], d.pts[k + 1]
            r_ = d.hw + 2.0
            for cx in range(int((min(ax, bx) - r_) // 24), int((max(ax, bx) + r_) // 24) + 1):
                for cy in range(int((min(ay, by) - r_) // 24), int((max(ay, by) + r_) // 24) + 1):
                    deck_grid.setdefault((cx, cy), []).append((ax, ay, bx, by, r_))

    def clear_weight(x, y):
        """Smooth [0..1] allowance factor: 0 on buildings/water/underpasses/bridge-ends, 1 safely clear."""
        w_ = 1.0
        if obs_clear is not None:
            ix = max(0, min(ow - 1, int((x + hx) / cell)))
            iy = max(0, min(oh - 1, int((y + hy) / cell)))
            w_ = float(obs_clear[iy, ix])
            if w_ <= 0.0:
                return 0.0
        # Smooth fade away from bridge ends (0 within 4 m, 1 beyond 10 m)
        for cx in range(int((x - 11) // 16), int((x + 11) // 16) + 1):
            for cy in range(int((y - 11) // 16), int((y + 11) // 16) + 1):
                for px, py in br_end_grid.get((cx, cy), ()):
                    dist_e = math.hypot(x - px, y - py)
                    if dist_e < 10.0:
                        u = max(0.0, min(1.0, (dist_e - 4.0) / 6.0))
                        w_ = min(w_, u * u * (3.0 - 2.0 * u))
                        if w_ <= 0.0:
                            return 0.0
        # Smooth fade away from underpass cuttings
        for ax, ay, bx, by, hw in ug.get((int(x // 16), int(y // 16)), ()):
            dx, dy = bx - ax, by - ay
            t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy or 1e-9)))
            dist_u = math.hypot(x - ax - dx * t, y - ay - dy * t) - hw
            if dist_u < 8.0:
                u = max(0.0, min(1.0, (dist_u - 2.0) / 6.0))
                w_ = min(w_, u * u * (3.0 - 2.0 * u))
                if w_ <= 0.0:
                    return 0.0
        return w_

    def under_elevated_deck(x, y):
        for ax, ay, bx, by, r_ in deck_grid.get((int(x // 24), int(y // 24)), ()):
            dx, dy = bx - ax, by - ay
            t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy or 1e-9)))
            if math.hypot(x - ax - dx * t, y - ay - dy * t) <= r_:
                return True
        return False

    # Pass 1: every ground drivable edge, resampled; one network-wide profile within the grade limits (shared at nodes)
    city_r = _cityness(bld_arr, cell)

    def in_city(x, y):
        if city_r is None:
            return False
        return bool(city_r[max(0, min(city_r.shape[0] - 1, int((y + hy) / cell))), max(0, min(city_r.shape[1] - 1, int((x + hx) / cell)))])
    cand = []
    for e in edges:
        if not e.get("drive") or e.get("bridge") or e.get("tunnel") or len(e["pts"]) < 2:
            continue
        if e.get("cls") in ("footway", "path", "steps", "cycleway", "pedestrian", "track"):
            continue
        R = _resample_2m(e["pts"])
        if len(R) < 3:
            continue
        if np.any(np.abs(R[:, 0]) > hx - 30) or np.any(np.abs(R[:, 1]) > hy - 30):
            continue
        H = T.h(R[:, 0], R[:, 1]).astype(np.float64)
        ds = np.hypot(np.diff(R[:, 0]), np.diff(R[:, 1]))
        ct = np.array([in_city(x_, y_) for x_, y_ in R[::4]])
        ct = np.repeat(ct, 4)[:len(R)]
        cand.append((e, R, H, ds, ct))
    if not cand:
        log("[road_grade] 0 ground road corridors needed grading")
        return {"edges": 0, "posts": 0}
    in_cand = {id(e_) for e_, *_ in cand}
    ends = set()
    for e_ in edges:
        if e_.get("drive") and id(e_) not in in_cand and e_.get("cls") not in ("footway", "path", "steps", "cycleway", "pedestrian", "track"):
            ends.add(e_["a"]); ends.add(e_["b"])
    ids = {}
    na = [ids.setdefault(e["a"], len(ids)) for e, *_ in cand]
    nb = [ids.setdefault(e["b"], len(ids)) for e, *_ in cand]
    keys = [[("n", e["a"])] + [(id(e), k) for k in range(1, len(R) - 1)] + [("n", e["b"])] for e, R, *_ in cand]
    pins = {ids[n_] for n_ in ends if n_ in ids}
    prof = _profiles([c_[2] for c_ in cand], [c_[3] for c_ in cand], [c_[4] for c_ in cand], na, nb, keys, pins)

    selected = []
    walls = []
    for (e, R, H, ds, ct), target_h in zip(cand, prof):
        grades = np.diff(H) / np.maximum(ds, 1e-6)
        max_brk = float(np.max(np.abs(np.diff(grades)))) if len(grades) > 1 else 0.0
        hw = max(2.2, float(e.get("w", 6.0)) * 0.5)
        tang = np.diff(R, axis=0)
        tl = np.hypot(tang[:, 0], tang[:, 1]) + 1e-9
        nx, ny = -tang[:, 1] / tl, tang[:, 0] / tl
        mids = 0.5 * (R[:-1] + R[1:])
        probe = hw + 1.4
        hl = T.h(mids[:, 0] + nx * probe, mids[:, 1] + ny * probe).astype(np.float64)
        hr = T.h(mids[:, 0] - nx * probe, mids[:, 1] - ny * probe).astype(np.float64)
        hm = 0.5 * (H[:-1] + H[1:])
        camber = np.abs(hl - hr) / (2.0 * probe)
        cup = np.abs(hm - 0.5 * (hl + hr))
        need_seg = (camber > CAMBER_TRIGGER) | (cup > CUP_TRIGGER)
        if len(grades) > 1:
            brk_arr = np.abs(np.diff(grades)) > BREAK_TRIGGER
            need_seg[:-1] |= brk_arr
            need_seg[1:] |= brk_arr
        gl = np.where(ct[:-1] | ct[1:], G_CITY, G_COUNTRY)
        need_seg |= np.abs(grades) > gl                             # steeper than allowed: the profile is the fix
        if not need_seg.any() and max_brk <= BREAK_TRIGGER and float(np.max(np.abs(target_h - H))) < 0.03:
            continue
        selected.append((R, target_h, hw, need_seg))

    if not selected:
        log("[road_grade] 0 ground road corridors needed grading")
        return {"edges": 0, "posts": 0}

    def run_pass(sel, want_walls):
        acc_num = {}
        acc_den = {}
        for R, target_h, hw, need_seg in sel:
            own = {}
            act = np.ones(len(R), dtype=np.float64)                   # the whole edge follows the network profile (it is smooth and shared at nodes)

            bed_w = hw + SW_PAD
            tg = np.diff(R, axis=0)
            tn = np.hypot(tg[:, 0], tg[:, 1]) + 1e-9
            tg = np.vstack([tg, tg[-1:]]) / np.append(tn, tn[-1])[:, None]
            for side in ((1.0, -1.0) if want_walls else ()):
                px_ = R[:, 0] - tg[:, 1] * side * (bed_w + WALL_OFF)
                py_ = R[:, 1] + tg[:, 0] * side * (bed_w + WALL_OFF)
                cur_ = T.h(px_, py_).astype(np.float64)
                raw_ = np.clip(target_h - cur_, -MAX_DELTA, MAX_DELTA)
                wh = np.clip(np.abs(raw_) - WALL_FROM, 0.0, WALL_MAX) * act
                run = []
                for k in range(len(R)):
                    ok = wh[k] > 0.2 and clear_weight(float(px_[k]), float(py_[k])) > 0.9 and not under_elevated_deck(float(px_[k]), float(py_[k]))
                    if ok:
                        run.append((float(px_[k]), float(py_[k]), float(target_h[k]), float(np.sign(raw_[k])), float(wh[k])))
                    if (not ok or k == len(R) - 1) and len(run) > 1:
                        walls.append(run)
                    if not ok:
                        run = []
            reach = bed_w + WALL_OFF + 1.5 + (MAX_DELTA - WALL_MAX) / SIDE_SLOPE
            for s0 in range(0, len(R) - 1, 15):
                sub_R = R[s0:s0 + 16]
                sub_H = target_h[s0:s0 + 16]
                sub_A = act[s0:s0 + 16]
                if sub_A.max() < 0.05 or len(sub_R) < 2:
                    continue
                x0, y0 = sub_R.min(0) - reach
                x1, y1 = sub_R.max(0) + reach
                gx = np.arange(math.floor((x0 + hx) / S), math.ceil((x1 + hx) / S) + 1)
                gy = np.arange(math.floor((y0 + hy) / S), math.ceil((y1 + hy) / S) + 1)
                GX, GY = np.meshgrid(gx * S - hx, gy * S - hy)
                best_d = np.full(GX.shape, 1e9)
                best_th = np.zeros(GX.shape)
                best_a = np.zeros(GX.shape)
                for k in range(len(sub_R) - 1):
                    ax, ay = sub_R[k]
                    bx, by = sub_R[k + 1]
                    dx, dy = bx - ax, by - ay
                    l2 = dx * dx + dy * dy or 1e-9
                    t = np.clip(((GX - ax) * dx + (GY - ay) * dy) / l2, 0.0, 1.0)
                    d = np.hypot(GX - ax - dx * t, GY - ay - dy * t)
                    closer = d < best_d
                    if closer.any():
                        best_d = np.where(closer, d, best_d)
                        best_th = np.where(closer, sub_H[k] + (sub_H[k + 1] - sub_H[k]) * t, best_th)
                        best_a = np.where(closer, sub_A[k] + (sub_A[k + 1] - sub_A[k]) * t, best_a)
                near = (best_d < reach) & (best_a > 0.05)
                if not near.any():
                    continue
                iy_arr, ix_arr = np.nonzero(near)
                wx_arr = gx[ix_arr] * S - hx
                wy_arr = gy[iy_arr] * S - hy
                cur_h = T.h(wx_arr, wy_arr).astype(np.float64)
                raw_delta = np.clip(best_th[iy_arr, ix_arr] - cur_h, -MAX_DELTA, MAX_DELTA)
                d_arr = best_d[iy_arr, ix_arr]
                wh_ = np.clip(np.abs(raw_delta) - WALL_FROM, 0.0, WALL_MAX) * (d_arr > bed_w)     # the part a retaining wall holds
                raw_delta = raw_delta - np.sign(raw_delta) * wh_
                a_arr = best_a[iy_arr, ix_arr]
                bank_span = np.maximum(2.5, np.abs(raw_delta) / SIDE_SLOPE)
                u = np.clip(1.0 - np.maximum(0.0, d_arr - bed_w) / bank_span, 0.0, 1.0)
                lat_w = u * u * (3.0 - 2.0 * u)
                eff_w = lat_w * a_arr
                eff_delta = raw_delta * eff_w
                keep = np.abs(eff_delta) > 0.04
                for idx_k in np.nonzero(keep)[0]:
                    px, py = int(gx[ix_arr[idx_k]]), int(gy[iy_arr[idx_k]])
                    x_p, y_p = float(wx_arr[idx_k]), float(wy_arr[idx_k])
                    cw = clear_weight(x_p, y_p)
                    if cw <= 0.01:
                        continue
                    dv = float(eff_delta[idx_k]) * cw
                    if abs(dv) < 0.04:
                        continue
                    if dv > 0.0 and under_elevated_deck(x_p, y_p):
                        continue
                    key = (px, py)
                    dk = float(d_arr[idx_k])
                    w_p = (float(eff_w[idx_k]) * cw + 1e-4) / (dk + 0.7) ** 3       # the nearest road's centreline dominates where beds overlap
                    if key not in own or dk < own[key][0]:                 # each post follows the NEAREST part of its own edge (a far chunk's bank must not dilute the bed)
                        own[key] = (dk, dv * w_p, w_p)

            for key, (_d, nv, wv) in own.items():
                acc_num[key] = acc_num.get(key, 0.0) + nv
                acc_den[key] = acc_den.get(key, 0.0) + wv

        raw_add = {}
        for key, num in acc_num.items():
            dv = num / acc_den[key]
            if abs(dv) > 0.04:
                raw_add[key] = max(-MAX_DELTA, min(MAX_DELTA, dv))

        # 3-pass 3x3 Laplacian smoothing over the sparse delta field (zero-padded outside raw_add)
        # guarantees zero 1-metre vertical cliff steps where graded regions meet ungraded or blocked posts.
        cur = raw_add
        for _ in range(3):
            nxt = {}
            for (px, py), v in cur.items():
                s_nb = (cur.get((px - 1, py), 0.0) + cur.get((px + 1, py), 0.0)
                        + cur.get((px, py - 1), 0.0) + cur.get((px, py + 1), 0.0))
                v2 = 0.5 * v + 0.125 * s_nb
                if abs(v2) > 0.03:
                    nxt[(px, py)] = v2
            cur = nxt

        return ramps.merge_posts(T, cur, hx, hy) if cur else 0

    n_posts = run_pass(selected, True)
    for rnd in (2, 3):                                              # what a pass left off the profile gets pulled in again (small residuals only)
        again = [c_ for c_ in selected if float(np.max(np.abs(T.h(c_[0][:, 0], c_[0][:, 1]) - c_[1]))) > 0.06]
        if not again:
            break
        n_posts += run_pass(again, False)
        log(f"[road_grade] pass {rnd}: {len(again)} corridors were still off the profile")
    T.walls = walls
    T.dbg_sel = selected if os.environ.get('SK242_GRADE_DEBUG') else None
    if os.environ.get("SK242_GRADE_DEBUG"):
        dev, gr, pg = [], [], []
        dbg = {}
        if os.environ.get('SK242_GRADE_DEBUG') == '2':
            from scipy.spatial import cKDTree
            PX = np.vstack([R_ for R_, *_ in selected]); PH = np.concatenate([t_ for _, t_, *_ in selected])
            pr = cKDTree(PX).query_pairs(2.5, output_type='ndarray')
            dd = np.abs(PH[pr[:, 0]] - PH[pr[:, 1]])
            log(f"[road_grade] debug: {len(pr)} sample pairs within 2.5 m, profile differs >0.3 m in {(dd > 0.3).sum()}, >1 m in {(dd > 1).sum()}")
        for R, th, hw, ns in selected:
            hh = T.h(R[:, 0], R[:, 1]).astype(np.float64)
            dev.extend(np.abs(hh - th))
            if os.environ.get('SK242_GRADE_DEBUG') == '2':
                bad_ = np.nonzero(np.abs(hh - th) > 0.8)[0]
                for k in bad_:
                    c_ = dbg.setdefault('n', [0, 0, 0, 0])
                    c_[0] += 1; c_[1] += hh[k] < th[k]
                    c_[2] += under_elevated_deck(float(R[k, 0]), float(R[k, 1]))
                    c_[3] += clear_weight(float(R[k, 0]), float(R[k, 1])) < 0.9
            if os.environ.get('SK242_GRADE_DEBUG') == '2':
                for k in np.nonzero(np.abs(hh - th) > 0.8)[0][:2]:
                    log(f'   dev {hh[k]-th[k]:+.2f} at ({R[k,0]:.0f},{R[k,1]:.0f}) bed {th[k]:.2f} built {hh[k]:.2f} hw {hw:.1f} n {len(R)}')
            pg.extend(np.abs(np.diff(th)) / np.maximum(np.hypot(*np.diff(R, axis=0).T), 1e-6))
            gr.extend(np.abs(np.diff(hh)) / np.maximum(np.hypot(*np.diff(R, axis=0).T), 1e-6))
        dev, gr = np.array(dev), np.array(gr)
        log(f"[road_grade] debug bad(>0.8): n,below,underdeck,lowclear,bigcut {dbg.get('n')}")
        log(f"[road_grade] debug: |built - profile| p50 {np.percentile(dev, 50):.2f} p90 {np.percentile(dev, 90):.2f} p99 {np.percentile(dev, 99):.2f} "
            f"max {dev.max():.2f}; profile grade p90 {np.percentile(pg, 90):.3f} p99 {np.percentile(pg, 99):.3f}; built grade p90 {np.percentile(gr, 90):.3f} p99 {np.percentile(gr, 99):.3f}")
    log(f"[road_grade] graded {len(selected)} sloped/bumpy ground road corridors ({n_posts} 1 m posts), "
        f"{len(walls)} retaining walls ({sum(len(w_) - 1 for w_ in walls) * 2} m)")
    return {"edges": len(selected), "posts": n_posts, "walls": len(walls)}


def wall_mesh(T, add, chunk_of, mat):
    """Concrete retaining walls along the graded roadbeds (T.walls from grade_roads): absolute heights, both faces."""
    n = 0
    for run in getattr(T, "walls", None) or ():
        for p, q in zip(run, run[1:]):
            def v(r):
                top, bot = (r[2] + 0.12, r[2] - r[4] - 0.25) if r[3] > 0 else (r[2] + r[4] + 0.12, r[2] - 0.05)
                return top, bot
            (ta, ba), (tb, bb) = v(p), v(q)
            A_, B_ = (p[0], ta, p[1]), (q[0], tb, q[1])
            C_, D_ = (q[0], bb, q[1]), (p[0], ba, p[1])
            col = (WALL_COL[0] * 0.85, WALL_COL[1] * 0.85, WALL_COL[2] * 0.85, 255)
            tri = [A_, B_, C_, A_, C_, D_, A_, C_, B_, A_, D_, C_]
            add(chunk_of((p[0] + q[0]) / 2, (p[1] + q[1]) / 2), mat, np.array(tri, np.float32), np.zeros((12, 2), np.float32),
                np.array([col] * 12, np.uint8))
            n += 1
    return n
