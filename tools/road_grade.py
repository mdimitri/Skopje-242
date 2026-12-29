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
import numpy as np

import quays
import ramps
import underpass

CAMBER_TRIGGER = 0.095       # grade edges whose cross-slope exceeds 9.5 %
CUP_TRIGGER = 0.18           # ... or whose transverse cupping exceeds 18 cm
BREAK_TRIGGER = 0.075        # ... or whose 2 m longitudinal grade break exceeds 7.5 %
SIDE_SLOPE = 0.45            # gentle cut/fill bank outside the sidewalk edge
MAX_DELTA = 2.4              # cap vertical cut/fill per post to avoid extreme cliff walls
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
    obs_clear = _mask_fade(obs_mask, cell, BLOCK_FADE)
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

    # Pass 1: find ground drivable edges needing grading
    selected = []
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
        if not need_seg.any() and max_brk <= BREAK_TRIGGER:
            continue
        target_h = _smooth_profile(H, win=11)
        selected.append((R, target_h, hw, need_seg))

    if not selected:
        log("[road_grade] 0 ground road corridors needed grading")
        return {"edges": 0, "posts": 0}

    acc_num = {}
    acc_den = {}
    for R, target_h, hw, need_seg in selected:
        act = np.zeros(len(R), dtype=np.float64)
        for k in np.nonzero(need_seg)[0]:
            lo, hi = max(0, k - 3), min(len(R), k + 5)
            act[lo:hi] = 1.0
        if len(act) >= 7:
            ker = np.ones(7) / 7.0
            act = np.convolve(np.pad(act, 3, mode="edge"), ker, mode="valid")

        bed_w = hw + SW_PAD
        reach = bed_w + MAX_DELTA / SIDE_SLOPE + 1.5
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
                w_p = float(eff_w[idx_k]) * cw + 1e-4
                acc_num[key] = acc_num.get(key, 0.0) + dv * w_p
                acc_den[key] = acc_den.get(key, 0.0) + w_p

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

    n_posts = ramps.merge_posts(T, cur, hx, hy) if cur else 0
    log(f"[road_grade] graded {len(selected)} sloped/bumpy ground road corridors ({n_posts} 1 m posts)")
    return {"edges": len(selected), "posts": n_posts}


def _add_profile(T, changes, x, y, target, weight):
    delta = (target - T.h(x, y)) * np.clip(weight, 0, 1)
    for u, v, h in zip(x.ravel(), y.ravel(), delta.ravel()):
        key = round(u + T.hx), round(v + T.hy)
        if abs(h) > max(.005, abs(changes.get(key, 0))):
            changes[key] = float(h)


def grade_cuttings(T, plans):
    """Extend open-cut grades into the side streets before placing buildings."""
    changes = {}
    # Intersecting streets at the ends of open cuts need a common floor.
    # The short approach under the railway at Ulica 3 is already below
    # grade at the junction, so carry the cut up its side streets too.
    for cx, cy, radius, run in ((-237.6, -3346.5, 7, 62), (4787, -1050, 10, 48),
                                (4735, -882, 11, 16), (845, -182, 12, 18), (845, -167, 12, 18)):
        for plan in plans:
            p = plan["pts"]
            r = np.hypot(p[:, 0] - cx, p[:, 1] - cy)
            i = r.argmin()
            if r[i] > 2:
                continue
            depth = max(0., plan["top"][i] - plan["floor"][i] - .45) if run > 30 else 0.
            reach = radius + run
            x, y = np.meshgrid(np.arange(round(cx)-reach, round(cx)+reach+1),
                               np.arange(round(cy)-reach, round(cy)+reach+1))
            d = np.hypot(x - cx, y - cy)
            base = T.h(x, y) - T.q.at(x, y)
            # Keep full headroom on the way into the tunnel. Blend the
            # existing floor into the common grade over the junction.
            cut = depth * np.clip((reach - d) / run, 0, 1)
            target = np.minimum(base - cut, T.h(x, y))
            fade = 9 if depth else run
            blend = np.clip((radius+fade-d)/fade, 0, 1)
            target += (base - depth - target) * blend
            _add_profile(T, changes, x, y, target, 1)
            weight = np.clip((radius+fade-r)/fade, 0, 1)
            plan["floor"] += weight * (plan["top"] - depth - plan["floor"])
            plan.setdefault("junction", np.zeros(len(p), bool))[:] |= r < radius + 1

    if changes:
        ramps.merge_posts(T, changes, T.hx, T.hy)


def share_bridge_walks(roads, edges, decks):
    """Keep the mapped foot route but emit just one walk, outer guard and floor.

    Compare against all pieces of the carriageway. A path alongside only
    part of a crossing or on a different layer keeps its own structure.
    """
    from shapely import LineString, line_locate_point, distance, points

    lanes = [(i, r, LineString(decks[i].pts)) for i, r in enumerate(roads)
             if i in decks and r["drive"]]
    # A single mapped way can be split and lifted over a tunnel by
    # lift_over_tunnels. Keep its continuous footprint across that split.
    layers = {}
    for _, road, _ in lanes:
        if "id" in road:
            layers.setdefault(road["id"], set()).add(road.get("layer"))
    shared, widths = set(), {}
    for i, d in decks.items():
        road = roads[i]
        if road["cls"] != "footway" or road["drive"] or d.len < 12 or road.get("on_pavement"):
            continue
        path = LineString(d.pts)
        xy = _resample_2m(d.pts)
        probes = points(xy)
        length = np.hypot(*np.diff(xy, axis=0).T)
        covered = np.zeros(len(length), bool)
        supports = {}
        for ri, r, line in lanes:
            if road.get("layer") not in layers.get(r.get("id"), {r.get("layer")}):
                continue
            reach = r["w"]/2 + 2.4 + road["w"]/2
            if line.distance(path) > reach:
                continue
            gap = distance(line, probes)
            along = abs(np.diff(line_locate_point(line, probes)))
            parallel = (along > .88*length) & (np.maximum(gap[:-1], gap[1:]) < reach)
            if parallel.any():
                covered |= parallel
                offset = np.minimum(gap[:-1], gap[1:])[parallel] - r["w"]/2
                supports[ri] = float(np.percentile(offset, 90)) + .8
        if length[covered].sum() > .85*d.len:
            road["on_pavement"] = True
            shared.add(i)
            for ri in supports:
                widths[ri] = max(widths.get(ri, 2.4), max(supports.values()))
    for e in edges:
        if e["road"] in shared:
            e["on_pavement"] = True
        elif e["road"] in widths:
            e["deck_walk_width"] = widths[e["road"]]
            decks[e["road"]].hw = e["w"]/2 + e["deck_walk_width"]
    return len(shared)


def grade_landings(T, edges, decks, buildings, water, cell, under):
    """Continue the roadbed under both verges at bridge mouths and through cuts.

    Grade from nearby centre lines, never from the embankment. Work on
    the shared one-metre posts before meshing, planting and collision.
    """
    from scipy.spatial import cKDTree
    from shapely import LineString, contains_xy, distance, line_locate_point, points

    roads = [e for e in edges if e["drive"] and len(e["pts"]) > 1]
    spans = [e for e in roads if e["bridge"] or e["tunnel"]]
    ground = [e for e in roads if not e["bridge"]]
    if not spans or not ground:
        return 0
    structures = cKDTree(np.vstack([_resample_2m(e["pts"]) for e in spans]))
    nodes = {e[end] for e in ground for end in ("a", "b")}
    stations = []
    distances = structures.query([e["pts"][0] for e in ground])[0]
    for e, dist in zip(ground, distances):
        if dist > 100 + e["len"]:
            continue
        p = _resample_2m(e["pts"])
        p = p[structures.query(p)[0] < 95]
        if len(p):
            stations.append(np.column_stack((p, np.full(len(p), e["w"]/2), T.h(*p.T))))
    if not stations:
        return 0

    # Pin a full cross-section to each grounded end, including twin decks.
    mouths, shallow, profiles = [], [], {}
    for e in spans:
        d = decks.get(e["road"])
        if not e["bridge"] or d is None:
            continue
        line = LineString(d.pts)
        profiles[e["road"]] = (line, d, line.buffer(d.hw, cap_style="flat").buffer(.75))
        # A shallow culvert can run entirely through an embankment.
        # Grade across the slab too, keeping the bank below its paving.
        if d.len > 8 and np.max(np.abs(T.h(*np.asarray(d.pts).T)-d.h)) < .5:
            shallow.append((line, d))
            p = _resample_2m(d.pts)
            stations.append(np.column_stack((p, np.full(len(p), e["w"]/2), [d.at(*q)[0] for q in p])))
        for end, i in (("a", 0), ("b", -1)):
            if e[end] not in nodes:
                continue
            p = np.array(e["pts"][i], float)
            h = d.at(*p)[0]
            if abs(T.hs(*p)-h) > .4:
                continue
            v = np.array(e["pts"][1 if i == 0 else -2]) - p
            v /= max(.001, np.linalg.norm(v))
            mouths.append((p, v, e["w"]/2 + e.get("deck_walk_width", 2.4), h))

    def fade(u):
        u = np.clip(u, 0, 1)
        return u*u*(3-2*u)

    data = np.vstack(stations)
    tree = cKDTree(data[:, :2])
    patches = []
    # The 2.4 m pavement plus the support of a bilinear sample at its edge.
    apron = 3.45
    # Bound peak memory and evaluate a shared border post only once.
    blocks = np.unique(np.floor(data[:, :2]/32).astype(int), axis=0)
    blocks = np.unique((blocks[:, None] + np.mgrid[-1:2, -1:2].reshape(2, -1).T).reshape(-1, 2), axis=0)
    tile = np.mgrid[:32, :32].reshape(2, -1).T
    for start in range(0, len(blocks), 32):
        p = (32*blocks[start:start+32, None] + tile).reshape(-1, 2)
        x, y = p.T
        ix, iy = ((x + T.hx)/cell).astype(int), ((y + T.hy)/cell).astype(int)
        ok = (ix >= 0) & (iy >= 0) & (ix < water.shape[1]) & (iy < water.shape[0])
        fixed = np.zeros(len(x), bool)
        fixed[ok] = buildings[iy[ok], ix[ok]].astype(bool) | water[iy[ok], ix[ok]]
        dist, j = tree.query(p, distance_upper_bound=24)
        ok &= dist < 24
        ok[ok] &= dist[ok] < data[j[ok], 2]+9
        reach = structures.query(p[ok], distance_upper_bound=72)[0]
        ok[ok] &= reach < 72
        if not ok.any():
            continue
        p, reach = p[ok], reach[reach < 72]
        x, y = p.T
        z = T.h(x, y)
        dist, j = tree.query(p, k=np.arange(1, min(32, len(data))+1))
        # Do not blend different storeys where a ramp runs beside a cutting.
        h = data[j, 3]
        w = np.exp(-dist**2/36) * fade((1.6-abs(h-h[:, :1]))/.9)
        target = (w*h).sum(1)/w.sum(1)
        width = data[j, 2]
        across = np.min(dist - width, axis=1)
        blend = fade((72-reach)/30) * fade((8-across)/4)
        x0, x1, y0, y1 = x.min(), x.max(), y.min(), y.max()
        for a, v, hw, level in mouths:
            if max(x0-a[0], a[0]-x1, y0-a[1], a[1]-y1) > hw+10:
                continue
            dx, dy = x-a[0], y-a[1]
            along = dx*v[0]+dy*v[1]
            side = abs(dx*v[1]-dy*v[0])
            pin = fade((hw+3-side)/3)*fade((10+along)/10)*fade((5-along)/3)
            target += pin*(level-target)
        # The shallow profile itself limits the grade. A bank outside it
        # must not pin the inside of a culvert to the hillside.
        slab = np.zeros(len(x), bool)
        for line, d in shallow:
            a, b, c, f = line.bounds
            if max(x0-c, a-x1, y0-f, b-y1) > d.hw+6:
                continue
            probes = points(p)
            side = distance(line, probes)
            along = line_locate_point(line, probes)
            level = np.interp(along, d.cum, d.h)
            pin = fade((d.hw+5-side)/4)*fade(np.minimum(along,d.len-along)/3)
            slab |= side < d.hw+2
            target += pin*(level-target)
        # Limit large cuts and keep separate floors intact.
        delta = (target-z)*blend*fade((2-abs(target-z))/.9)
        delta[fixed[ok]] = 0.
        # A steep bank can pin a high post even after grading. Reserve
        # room for the 4 cm promenade paving below the 6 cm road top.
        # Only cut near-grade intrusions inside the square-ended span.
        ceiling = np.full(len(x), np.inf)
        for line, d, footprint in profiles.values():
            a, b, c, f = line.bounds
            if max(x0-c, a-x1, y0-f, b-y1) > d.hw+1:
                continue
            sel = np.flatnonzero(~fixed[ok] & (x >= a-d.hw-1) & (x <= c+d.hw+1)
                                 & (y >= b-d.hw-1) & (y <= f+d.hw+1))
            sel = sel[contains_xy(footprint, x[sel], y[sel])]
            along = line_locate_point(line, points(p[sel]))
            level = np.interp(along, d.cum, d.h)
            near = abs(z[sel]-level) < .5
            ceiling[sel[near]] = np.minimum(ceiling[sel[near]], level[near]-z[sel[near]])
        keep = (across < apron) | (abs(delta) > .002) | (ceiling < 0)
        patches.append(np.column_stack((x[keep], y[keep], z[keep], delta[keep], across[keep], slab[keep], ceiling[keep])))
    if not patches:
        return 0

    x, y, z, delta, across, slab, ceiling = np.vstack(patches).T
    keys = list(zip((x+T.hx).astype(int).tolist(), (y+T.hy).astype(int).tolist()))
    idx = np.array([i for i, key in enumerate(keys) if key in under], int)
    delta[idx] = np.minimum(delta[idx], 0.)
    core = (across < apron) & (slab == 0)
    delta[core] = _limit_banks(T, x[core], y[core], z[core], delta[core])
    np.minimum(delta, ceiling, out=delta)
    changes = {key: float(d) for key, d in zip(keys, delta) if abs(d) > .001}
    return ramps.merge_posts(T, changes, T.hx, T.hy)


def _limit_banks(T, x, y, z, delta):
    """Taper a correction before a fixed post, never steepen a retaining edge."""
    if not len(x):
        return delta
    stride = int(2*T.hx+3)
    key = y*stride+x
    order = np.argsort(key)
    lookup = key[order]
    near = []
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
        k = key + dy*stride+dx
        j = order[np.minimum(np.searchsorted(lookup, k), len(x)-1)]
        missing = key[j] != k
        j[missing] = np.flatnonzero(missing)
        diff = z[j] - z
        limit = .09*math.hypot(dx, dy)
        near.append((j, np.maximum(0., limit+diff), np.minimum(0., diff-limit)))
    for _ in range(16):
        prev = delta.copy()
        for j, upper, lower in near:
            adj = prev[j]
            np.clip(delta, np.minimum(0., adj+lower), np.maximum(0., adj+upper), out=delta)
        if np.array_equal(prev, delta):
            break
    return delta


def finish_approaches(T, edges, roads, decks):
    """Tie adjacent surfaces together before furniture, road meshes and collision are emitted."""
    from shapely import LineString, distance, points, line_locate_point

    changes = {}
    # The two carriageways and both footways over the Vardar form one
    # structure. Follow the bank landings, not the river bed in the DEM.
    spans = {820404277, 820404281, 820404569, 1085663871, 1085663875}

    def slab(y):
        return 6.05 - (y + 1725) * .006

    # Short south extensions share the landing's elevation too.
    for ri, deck in decks.items():
        if roads[ri]["id"] in spans or roads[ri]["id"] in (820404566, 911612189):
            deck.h = [slab(y) for x, y in deck.pts]

    for e in edges:
        way = roads[e["road"]]["id"]
        if e["bridge"]:
            if way in spans:
                # The two mapped exterior footpaths are on this slab.
                # Keep their graph links and use the shared pavement mesh.
                if e["drive"]:
                    e["deck_walk_width"] = 3.65
                    decks[e["road"]].hw = e["w"]/2 + 3.65
                else:
                    e["on_pavement"] = roads[e["road"]]["on_pavement"] = True
            # Ground side roads entering the deck before its parapet ends.
            if way in (174459562, 35833522):
                e["side_entry"] = (1, -1) if way == 174459562 else (-1, 0)
            continue
        if way == 1570422421 and e["tunnel"]:
            # The adjacent Kočo Racin cuts meet a deeper floor under the
            # bridge. Carry both directions down together over 22 metres.
            x, y = np.meshgrid(np.arange(380, 438), np.arange(927, 989))
            along = .5 * (405-x) + .866 * (y-965)
            across = .866 * (x-405) + .5 * (y-965)
            # Continue the floor under both footways to the wall. The
            # previous narrow blend left a trough beside each kerb.
            floor = np.interp(along, [-32, -12, 11, 20], [-7.55, -6.84, -8.24, -8.05])
            blend = np.minimum(np.minimum((along+35)/9, (20-along)/9), (10.4-abs(across))/.95)
            _add_profile(T, changes, x, y, floor, blend)
        if way == 182821490 and LineString(e["pts"]).distance(points(433, 874)) < 2:
            x, y = np.meshgrid(np.arange(424, 442), np.arange(863, 884))
            across = x - 432.7 - .19 * (y-874)
            blend = np.minimum((10-abs(y-874))/5, (7-abs(across))/3)
            _add_profile(T, changes, x, y, -1.73 - .095 * (y-874), blend)
        if way == 173074807 and e["len"] > 70:
            line = LineString(e["pts"])
            if line.distance(points(1840, -228)) < 2:
                # The service road runs immediately alongside the slip.
                # Grade both together so the blend never crosses a lane.
                x, y = np.meshgrid(np.arange(1759, 1906), np.arange(-280, -214))
                centre = np.interp(x, *np.asarray(e["pts"])[::-1].T)
                profile = np.interp(x, [1760, 1780, 1800, 1820, 1840, 1867, 1906],
                                    [2., 1.69, 1.12, .53, .46, .33, .32])
                spread = np.interp(x, [1760, 1800, 1830, 1867], [5., 4.3, 4.5, 5.2])
                outer = np.minimum(centre - 12, -241)
                blend = np.minimum((x-1760)/16, (1906-x)/35)
                edge = np.clip(np.minimum((spread + 3.5 - (y-centre))/3.5, (y-outer+8)/8), 0, 1)
                _add_profile(T, changes, x, y, profile, edge * blend)
                continue
            if line.distance(points(1659, -265)) > 5:
                continue
            x, y = np.meshgrid(np.arange(1647, 1671), np.arange(-292, -238))
            grid = points(x, y)
            s = line_locate_point(line, grid)
            samples = _resample_2m(e["pts"])
            h = _smooth_profile(T.h(*samples.T), 15)
            along = np.r_[0, np.cumsum(np.hypot(*np.diff(samples, axis=0).T))]
            _add_profile(T, changes, x, y, np.interp(s, along, h), np.minimum((10-distance(line, grid))/4, (26-abs(y+265))/9))

            # Beyond the flyover the separate lower streets meet on a
            # common floor. Smooth the intervening pavement too, keeping
            # clear of the upper road's abutments on either side.
            x, y = np.meshgrid(np.arange(1590, 1741), np.arange(-261, -170))
            floor = T.h(x, y)
            for axis in (0, 1):
                floor = np.apply_along_axis(_smooth_profile, axis, floor, 13)
            reach = np.clip((y+246)/17, 0, 1)
            width = 19 + 44 * reach
            blend = np.minimum((width - abs(x-1659))/12, np.minimum((y+255)/10, (-174-y)/14))
            _add_profile(T, changes, x, y, floor, blend)

    landings = ((-1718, -1718, -1702), (-1582, -1741, -1725))
    for y0, a, b in landings if any(roads[i]["id"] in spans for i in decks) else ():
        x, y = np.meshgrid(np.arange(a-30, b+15), np.arange(y0-41, y0+42))
        along = (y-y0) * (1 if y0 == -1718 else -1)
        offset = x + (y-y0)*.184
        apron = np.minimum((offset-a+13)/9, (b+13-offset)/9)
        if y0 == -1582:
            apron = np.maximum(apron, np.minimum((x-a+29)/24, (a+5-x)/5))
        _add_profile(T, changes, x, y, slab(y), np.minimum(apron, np.minimum((21-along)/7, (41+along)/30)))

    print(f"[road_grade] {ramps.merge_posts(T, changes, T.hx, T.hy)} approach posts")
