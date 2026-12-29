"""Road underpasses: an OSM carriageway tagged tunnel=yes is dug into the ground instead of being drawn on it.

Before this the tunnel road lay on the surface: it drove straight into the buildings standing over it (the department
store over Бул. Гоце Делчев), and every street over it became a hump of a bridge.  Now, per chain of tunnel pieces:
  * the covered length runs DEPTH below the street level (4.6 m headroom + the roof), and the roads continuing from
    both mouths ramp down to it at G_RAMP (steeper, up to G_STEEP, when a junction comes sooner) in an open cutting,
    with vertical curves (a moving average of the floor),
  * the floor is written into the fine height overlay (quays.Overlay, retaining walls at the edge of the carriageway),
  * a concrete roof slab covers the tunnel at street level, with headwalls over the mouths; the roof is also a walkable
    deck (physics) so people and cars above stay on top,
  * the side walls are collision posts with a height band (only what is down in the cutting hits them), the open
    cutting has a parapet at the top, and the stretches of building walls over the tunnel stop only what is up on
    the roof (World reads "underpass" for that).

plan() runs before lift_over_tunnels (the deep part of an open cutting is crossed by bridges too), cut() after the
quays overlay exists; roof() adds the meshes / posts / decks."""
import bisect
import math

import numpy as np
from shapely import STRtree
from shapely.geometry import LineString, Point
import roads3d

DEPTH = 5.4            # street level -> tunnel floor (4.4 m headroom, 1.0 m roof)
ROOF = 1.0
G_RAMP = 0.06          # ramp grade where the road allows it
G_STEEP = 0.10         # steepest ramp when a junction is close to the mouth
FULL = 12.0            # full depth continues this far out of the mouth (open cut before the ramp starts)
SMOOTH = 36            # metres of the moving average on the floor: the vertical curves at both ends of a ramp
SIDE = 1.6             # pavement / kerb either side of the carriageway inside the walls
BRIDGE_DEPTH = 3.5     # an open cutting at least this deep is crossed on a bridge (like the covered part)
MEDIAN_NAME = "Булевар Гоце Делчев"
MEDIAN_HEIGHT = 2 * 0.16
MEDIAN_TAPER = 25.0
MEDIAN_MIN = 0.5


def _key(p):
    return (round(p[0], 1), round(p[1], 1))


def infer_layered_underpasses(roads):
    """Use an explicit negative layer and a crossing upper deck as evidence of a lower carriageway."""
    bridges = [rd for rd in roads if rd["bridge"] and rd["drive"] and len(rd["pts"]) >= 2]
    index = STRtree([LineString(rd["pts"]) for rd in bridges])
    for rd in roads:
        if (rd["bridge"] or not rd["drive"] or rd.get("tunnel") or rd.get("layer", 0) >= 0
                or len(rd["pts"]) < 2 or len(rd["nodes"]) != len(rd["pts"])):
            continue
        path = LineString(rd["pts"])
        nodes = set(rd["nodes"])
        if path.length >= 8.0 and any(
            bridges[i].get("layer", 1) > rd["layer"] and not nodes.intersection(bridges[i]["nodes"])
            for i in index.query(path, predicate="crosses")
        ):
            rd["tunnel"] = True


def _resample(pts, step=1.0):
    out = [tuple(pts[0])]
    for a, b in zip(pts, pts[1:]):
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        n = max(1, int(math.ceil(L / step)))
        for k in range(1, n + 1):
            out.append((a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n))
    return out


def _chains(tun):
    """Tunnel pieces joined end to end (shared end node) -> [[(road, reversed?), ...]]."""
    ends = {}
    for i, rd in enumerate(tun):
        ends.setdefault(rd["nodes"][0], []).append((i, 0))
        ends.setdefault(rd["nodes"][-1], []).append((i, 1))
    seen, out = set(), []
    for i in range(len(tun)):
        if i in seen:
            continue
        a, e_free = i, 0                                   # walk back to a free end
        for _ in range(len(tun)):
            nb = [q for q in ends.get(tun[a]["nodes"][0 if e_free == 0 else -1], ()) if q[0] != a]
            if len(nb) != 1 or nb[0][0] == i:
                break
            a, e_free = nb[0][0], 1 - nb[0][1]
        chain, cur, e_in = [], a, e_free
        while cur is not None and cur not in seen:
            seen.add(cur)
            chain.append((tun[cur], e_in == 1))           # entered at its end 1: walk it reversed
            out_node = tun[cur]["nodes"][-1 if e_in == 0 else 0]
            nb = [q for q in ends.get(out_node, ()) if q[0] != cur and q[0] not in seen]
            cur, e_in = (nb[0][0], nb[0][1]) if len(nb) == 1 else (None, 0)
        out.append(chain)
    return out


def _ramp_road(roads, by_node, node, away, limit):
    """The road leaving a tunnel mouth (node) -> (points from the mouth, nodes, distance to the first junction)."""
    best = None
    for ri, vi in by_node.get(node, ()):
        rd = roads[ri]
        for st in (1, -1):
            j = vi + st
            if 0 <= j < len(rd["pts"]):
                dx, dy = rd["pts"][j][0] - rd["pts"][vi][0], rd["pts"][j][1] - rd["pts"][vi][1]
                c = (dx * away[0] + dy * away[1]) / (math.hypot(dx, dy) or 1e-9)
                if c > 0.5 and (best is None or c > best[0]):
                    best = (c, ri, vi, st)
    if best is None:
        return [], [], 0.0
    _, ri, vi, st = best
    pts, nds, used, tot, junction = [tuple(roads[ri]["pts"][vi])], [node], {ri}, 0.0, None
    while tot < limit:
        P, N = roads[ri]["pts"], roads[ri]["nodes"]
        j = vi + st
        while 0 <= j < len(P) and tot < limit:
            tot += math.hypot(P[j][0] - pts[-1][0], P[j][1] - pts[-1][1])
            pts.append(tuple(P[j]))
            nds.append(N[j])
            if junction is None and len(by_node.get(N[j], ())) > 2:
                junction = tot
            j += st
        if tot >= limit:
            break
        nxt = [(r_, v_) for r_, v_ in by_node.get(nds[-1], ()) if r_ not in used]
        if len(nxt) != 1:
            if junction is None:
                junction = tot
            break
        ri, vi = nxt[0]
        st = 1 if vi == 0 else -1
        used.add(ri)
    return pts, nds, tot if junction is None else junction


def plan(roads, T, log=print):
    """-> [{"pts": (k, 2), "top": street level (k,), "floor": (k,), "cover": bool (k,), "hw": .., "nodes": set}]"""
    tun = [rd for rd in roads if rd.get("tunnel") and rd["drive"] and len(rd["pts"]) >= 2 and len(rd["nodes"]) == len(rd["pts"])]
    if not tun:
        return []
    by_node = {}
    for ri, rd in enumerate(roads):
        if rd.get("tunnel") or rd["bridge"] or not rd["drive"] or len(rd["nodes"]) != len(rd["pts"]):
            continue
        for vi, nd in enumerate(rd["nodes"]):
            by_node.setdefault(nd, []).append((ri, vi))
    out = []
    for chain in _chains(tun):
        C, nodes = [], set()
        for rd, rev in chain:
            pts = rd["pts"][::-1] if rev else rd["pts"]
            C += pts if not C else pts[1:]
            nodes.update(rd["nodes"])
        n_in = (chain[0][0]["nodes"][-1] if chain[0][1] else chain[0][0]["nodes"][0],
                chain[-1][0]["nodes"][0] if chain[-1][1] else chain[-1][0]["nodes"][-1])
        hw = max(rd["w"] for rd, _ in chain) / 2 + SIDE
        Pc = _resample(C)
        Lc = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(Pc, Pc[1:]))
        if Lc < 12.0:
            continue
        ramps = []
        for end in (0, 1):
            p, q = (Pc[0], Pc[min(3, len(Pc) - 1)]) if end == 0 else (Pc[-1], Pc[max(0, len(Pc) - 4)])
            n_ = math.hypot(p[0] - q[0], p[1] - q[1]) or 1.0
            A, An, room = _ramp_road(roads, by_node, n_in[end], ((p[0] - q[0]) / n_, (p[1] - q[1]) / n_),
                                     FULL + DEPTH / G_RAMP + SMOOTH)
            g = min(G_STEEP, max(G_RAMP, DEPTH / max(1.0, room - FULL))) if A else G_STEEP
            ramps.append((_resample(A) if len(A) >= 2 else [tuple(p)], An, g))
            nodes.update(An)
        A0 = ramps[0][0][::-1]
        X = np.array(A0[:-1] + Pc + ramps[1][0][1:], np.float64)
        n0, n1 = len(A0) - 1, len(A0) - 1 + len(Pc) - 1          # mouths
        s = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(X, axis=0).T))])
        top = np.array([T.hs(x, y) for x, y in X])
        d_out = np.where(np.arange(len(X)) < n0, s[n0] - s, np.where(np.arange(len(X)) > n1, s - s[n1], 0.0))
        g = np.where(np.arange(len(X)) < n0, ramps[0][2], ramps[1][2])
        depth = np.clip(DEPTH - np.maximum(0.0, d_out - FULL) * g, 0.0, DEPTH)
        pad = SMOOTH
        ext = np.concatenate([np.full(pad, depth[0]), depth, np.full(pad, depth[-1])])
        depth = np.convolve(ext, np.ones(pad) / pad, mode="same")[pad:pad + len(depth)]
        depth[n0:n1 + 1] = DEPTH
        floor = top - depth
        fl = np.concatenate([np.full(pad, floor[0]), floor, np.full(pad, floor[-1])])   # smooth the floor along its length
        floor = np.minimum(np.convolve(fl, np.ones(8) / 8, mode="same")[pad:pad + len(floor)], top)
        cover = np.zeros(len(X), bool)
        cover[n0:n1 + 1] = True
        median_road = next((rd for rd, _ in chain if rd.get("name") == MEDIAN_NAME), None)
        name = MEDIAN_NAME if median_road else ""
        out.append({"pts": X, "top": top, "floor": floor, "cover": cover, "hw": hw, "nodes": nodes,
                    "median_name": name, "median_road_y": roads3d.y_of(median_road) if median_road else 0.0})
    log(f"[underpass] {len(out)} road tunnels dug in: "
        + ", ".join(f"{int(p['cover'].sum())} m covered, {len(p['pts']) - int(p['cover'].sum())} m of ramps" for p in out[:6]))
    return out


def _median_strips(plans):
    """Concrete, raised divider between parallel Goce Delcev underpass carriageways,
    spanning both the covered tunnel and the open approach ramps (>= 0.35 m deep) so no
    jagged dirt cliff stands between the two sunken lanes."""
    pair = [p for p in plans if p.get("median_name") == MEDIAN_NAME]
    if len(pair) != 2:
        return []
    a, b = pair
    A, B = np.asarray(a["pts"], float), np.asarray(b["pts"], float)
    line_b = LineString(B)
    cum_b = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(B, axis=0).T))])
    samples = []
    for i, pa in enumerate(A):
        ta = a["top"][i] - a["floor"][i]
        if ta < 0.35:
            samples.append(None)
            continue
        sb = line_b.project(Point(float(pa[0]), float(pa[1])))
        j = max(0, min(len(B) - 2, bisect.bisect_right(cum_b, sb) - 1))
        seg_len = cum_b[j + 1] - cum_b[j]
        u = 0.0 if seg_len < 1e-6 else (sb - cum_b[j]) / seg_len
        pb = B[j] + (B[j + 1] - B[j]) * u
        floor_b = b["floor"][j] + (b["floor"][j + 1] - b["floor"][j]) * u
        top_b = b["top"][j] + (b["top"][j + 1] - b["top"][j]) * u
        if top_b - floor_b < 0.35 or abs(floor_b - a["floor"][i]) > 0.8:
            samples.append(None)
            continue
        delta = pb - pa
        distance = float(np.linalg.norm(delta))
        if not 12.0 < distance < 30.0:
            samples.append(None)
            continue
        va = A[min(i + 1, len(A) - 1)] - A[max(i - 1, 0)]
        vb = B[min(j + 1, len(B) - 1)] - B[max(j - 1, 0)]
        parallel = abs(float(np.dot(va, vb))) / ((np.linalg.norm(va) * np.linalg.norm(vb)) or 1.0)
        gap = distance - a["hw"] - b["hw"]
        if parallel < 0.9 or gap < MEDIAN_MIN:
            samples.append(None)
            continue
        samples.append({"pt": (pa + pb) * 0.5, "normal": delta / distance, "half": gap * 0.5,
                        "base": (a["floor"][i] + floor_b) * 0.5,
                        "road_y": (a["median_road_y"] + b["median_road_y"]) * 0.5})

    groups, run = [], []
    for sample in samples + [None]:
        if sample is None:
            if len(run) >= 2:
                groups.append(run)
            run = []
        else:
            run.append(sample)
    strips = []
    for group in groups:
        points = np.asarray([s["pt"] for s in group])
        lengths = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(points, axis=0).T))])
        total = lengths[-1]
        if total < 10.0:
            continue
        strips.append({"pts": [tuple(p) for p in points],
                       "normal": [tuple(s["normal"]) for s in group],
                       "half": [s["half"] * max(0.0, min(1.0, lengths[i] / MEDIAN_TAPER,
                                                           (total - lengths[i]) / MEDIAN_TAPER))
                                for i, s in enumerate(group)],
                       "base": [s["base"] for s in group], "road_y": group[0]["road_y"]})
    return strips


def bridge_lines(plans):
    """The deep open parts of the cuttings, as pseudo tunnel roads for lift_over_tunnels (crossings there become bridges)."""
    out = []
    for p in plans:
        deep = (~p["cover"]) & (p["top"] - p["floor"] >= BRIDGE_DEPTH)
        k = 0
        while k < len(deep):
            if deep[k]:
                j = k
                while j + 1 < len(deep) and deep[j + 1]:
                    j += 1
                if j > k:
                    out.append({"pts": [tuple(v) for v in p["pts"][k:j + 1]], "nodes": list(p["nodes"]), "w": 2 * p["hw"]})
                k = j + 1
            else:
                k += 1
    return out


def grid(plans, cell=16.0):
    """Lookup of cutting corridors (dug >= 0.4 m) AND covered roof slabs (with margin), so no trees/shrubs/props
    spawn inside cuttings or poke through underpass roof slabs."""
    g = {}
    for p in plans:
        X, hw = p["pts"], p["hw"] + 1.8
        dug = (p["top"] - p["floor"] >= 0.4) | np.asarray(p.get("cover", np.zeros(len(X), bool)), bool)
        for k in range(len(X) - 1):
            if not (dug[k] or dug[k + 1]):
                continue
            (ax, ay), (bx, by) = X[k], X[k + 1]
            for cx in range(int((min(ax, bx) - hw) // cell), int((max(ax, bx) + hw) // cell) + 1):
                for cy in range(int((min(ay, by) - hw) // cell), int((max(ay, by) + hw) // cell) + 1):
                    g.setdefault((cx, cy), []).append((ax, ay, bx, by, hw))
    for median in _median_strips(plans):
        P, H = median["pts"], median["half"]
        for k, ((ax, ay), (bx, by)) in enumerate(zip(P, P[1:])):
            hw = max(H[k], H[k + 1]) + 1.0
            for cx in range(int((min(ax, bx) - hw) // cell), int((max(ax, bx) + hw) // cell) + 1):
                for cy in range(int((min(ay, by) - hw) // cell), int((max(ay, by) + hw) // cell) + 1):
                    g.setdefault((cx, cy), []).append((ax, ay, bx, by, hw))
    return g


def inside(g, x, y, cell=16.0):
    for ax, ay, bx, by, hw in g.get((int(x // cell), int(y // cell)), ()):
        dx, dy = bx - ax, by - ay
        t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy or 1e-9)))
        if math.hypot(x - ax - dx * t, y - ay - dy * t) <= hw + 0.5:
            return True
    return False


def street_grid(plans, cell=16.0):
    """Lookup of the covered stretches (the roof slab) with the street level over them: cell -> [(ax, ay, bx, by, hw, top_a, top_b)]."""
    g = {}
    for p in plans:
        X, hw, top, cov = p["pts"], p["hw"] + 1.5, p["top"], p["cover"]       # + the dug margin outside the retaining walls
        for k in range(len(X) - 1):
            if not (cov[k] and cov[k + 1]):
                continue
            (ax, ay), (bx, by) = X[k], X[k + 1]
            for cx in range(int((min(ax, bx) - hw) // cell), int((max(ax, bx) + hw) // cell) + 1):
                for cy in range(int((min(ay, by) - hw) // cell), int((max(ay, by) + hw) // cell) + 1):
                    g.setdefault((cx, cy), []).append((ax, ay, bx, by, hw + 0.3, float(top[k]), float(top[k + 1])))
    return g


def street(g, x, y, cell=16.0):
    """Street level over a covered stretch at (x, y), or None when (x, y) is not over one."""
    for ax, ay, bx, by, hw, ta, tb in g.get((int(x // cell), int(y // cell)), ()):
        dx, dy = bx - ax, by - ay
        t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy or 1e-9)))
        if math.hypot(x - ax - dx * t, y - ay - dy * t) <= hw:
            return ta + (tb - ta) * t
    return None


class StreetTerrain:
    """The terrain as buildings see it: over a covered underpass the ground is the roof slab (the street), not the dug floor, so a
    building standing over the road sits on the slab and leaves the road open below it instead of walling it in."""

    def __init__(self, T, g):
        self._T, self._g = T, g

    def __getattr__(self, name):
        if name in ("_T", "_g"):                  # not set yet (unpickling in a worker)
            raise AttributeError(name)
        return getattr(self._T, name)

    def hs(self, x, y):
        v = self._T.hs(x, y)
        st = street(self._g, x, y)
        return v if st is None else st

    def h(self, x, y):
        v = self._T.h(x, y)
        if np.ndim(v) == 0:
            return self.hs(x, y) if street(self._g, x, y) is not None else v
        v = np.array(v, np.float64)
        for i, (px, py) in enumerate(zip(np.ravel(x), np.ravel(y))):
            st = street(self._g, px, py)
            if st is not None:
                v.flat[i] = st
        return v


def open_under_decks(plans, edges, extra=2.5, min_run=8.0):
    """A covered stretch that is only a street crossing over the cutting is carried by that street's deck: the roof
    slab is dropped where a driven deck passes (its footprint + `extra`), and so are covered leftovers shorter than
    `min_run`.  -> metres opened."""
    from shapely.geometry import LineString, Point
    from shapely.ops import unary_union
    feet = [LineString(e["pts"]).buffer(e["w"] / 2 + 2.4 + extra) for e in edges
            if e["drive"] and e["bridge"] and len(e["pts"]) >= 2]
    if not feet:
        return 0.0
    U = unary_union(feet)
    opened = 0.0
    for p in plans:
        X, cov = np.asarray(p["pts"]), np.asarray(p["cover"], bool).copy()
        under = np.zeros(len(cov), bool)
        for k in np.nonzero(cov)[0]:
            if U.contains(Point(X[k][0], X[k][1])):
                cov[k] = False
                under[k] = True
                opened += 1.0
        k = 0
        while k < len(cov):                                   # leftovers too short to be a tunnel
            if cov[k]:
                j = k
                while j < len(cov) and cov[j]:
                    j += 1
                if np.hypot(*(X[j - 1] - X[k])) < min_run:
                    cov[k:j] = False
                    under[k:j] = True
                    opened += j - k
                k = j
            else:
                k += 1
        p["cover"], p["under_deck"] = cov, under             # walls there stop under the deck slab, no parapet
    return opened


def cut(T, plans, hx, hy):
    """Dig the floors into T's fine overlay (vertical walls at hw).  -> posts changed."""
    import quays
    import ramps
    S = quays.QSTEP
    want = {}
    for p in plans:
        X, fl, hw = p["pts"], p["floor"], p["hw"]
        for k in range(len(X) - 1):
            (ax, ay), (bx, by) = X[k], X[k + 1]
            x0, x1 = min(ax, bx) - hw - 3, max(ax, bx) + hw + 3
            y0, y1 = min(ay, by) - hw - 3, max(ay, by) + hw + 3
            dx, dy = bx - ax, by - ay
            l2 = dx * dx + dy * dy or 1e-9
            for px in range(int(math.floor((x0 + hx) / S)), int(math.ceil((x1 + hx) / S)) + 1):
                x = px * S - hx
                for py in range(int(math.floor((y0 + hy) / S)), int(math.ceil((y1 + hy) / S)) + 1):
                    y = py * S - hy
                    t = ((x - ax) * dx + (y - ay) * dy) / l2
                    tc = min(1.0, max(0.0, t))
                    if math.hypot(x - ax - dx * tc, y - ay - dy * tc) > hw + 1.2:          # the floor runs under the retaining wall (at hw + 0.3)
                        continue
                    if p.get("keep") and p["keep"](x, y):            # (a railway's cutting stops at the street beside it)
                        continue
                    f = fl[k] + (fl[k + 1] - fl[k]) * tc
                    if f < want.get((px, py), 1e9):
                        want[(px, py)] = f
    add = {}
    for (px, py), f in want.items():
        v = f - T.hs(px * S - hx, py * S - hy)
        if v < -0.02:
            add[(px, py)] = v
    medians = _median_strips(plans)
    for median in medians:
        P, H, F = median["pts"], median["half"], median["base"]
        for k, ((ax, ay), (bx, by)) in enumerate(zip(P, P[1:])):
            dx, dy = bx - ax, by - ay
            l2 = dx * dx + dy * dy or 1e-9
            reach = max(H[k], H[k + 1])
            for px in range(int(math.floor((min(ax, bx) - reach + hx) / S)), int(math.ceil((max(ax, bx) + reach + hx) / S)) + 1):
                x = px * S - hx
                for py in range(int(math.floor((min(ay, by) - reach + hy) / S)), int(math.ceil((max(ay, by) + reach + hy) / S)) + 1):
                    y = py * S - hy
                    t = ((x - ax) * dx + (y - ay) * dy) / l2
                    tc = max(0.0, min(1.0, t))
                    half = H[k] + (H[k + 1] - H[k]) * tc
                    if math.hypot(x - ax - dx * tc, y - ay - dy * tc) > half:
                        continue
                    base = F[k] + (F[k + 1] - F[k]) * tc
                    target = base + median["road_y"] + MEDIAN_HEIGHT
                    if (px, py) in want and want[(px, py)] < target:
                        continue
                    change = target - T.hs(x, y)
                    if abs(change) > 0.02:
                        add[(px, py)] = change
    return ramps.merge_posts(T, add, hx, hy) if add else 0


def _slab(pos, a, b, c, d):
    pos += [a, b, c, a, c, d]


def _smooth_mask(mask, min_solid=12, min_open=8):
    """Morphological run-length cleanup so twin-carriageway cuttings never leave isolated concrete wall shards."""
    m = np.asarray(mask, bool).copy()
    n = len(m)
    if n < 4:
        return m
    for target, min_len in ((False, min_solid), (True, min_open)):
        k = 0
        while k < n:
            if m[k] == target:
                j = k
                while j < n and m[j] == target:
                    j += 1
                if j - k < min_len and k > 0 and j < n:
                    m[k:j] = not target
                k = j
            else:
                k += 1
    return m


def _box_slab(q, p0, p1, q0, q1, y0, y1):
    """3D rectangular concrete prism between front (p0..p1) and back (q0..q1) from y0 to y1."""
    a0, b0, c0, d0 = (p0[0], y0, p0[1]), (p1[0], y0, p1[1]), (q1[0], y0, q1[1]), (q0[0], y0, q0[1])
    a1, b1, c1, d1 = (p0[0], y1, p0[1]), (p1[0], y1, p1[1]), (q1[0], y1, q1[1]), (q0[0], y1, q0[1])
    _slab(q, a1, b1, c1, d1)            # top
    _slab(q, a0, d0, c0, b0)            # bottom soffit
    _slab(q, a0, b0, b1, a1)            # front
    _slab(q, b0, a0, a1, b1)
    _slab(q, c0, d0, d1, c1)            # back
    _slab(q, d0, c0, c1, d1)
    _slab(q, d0, a0, a1, d1)            # left
    _slab(q, b0, c0, c1, b1)            # right


def roof(plans, add_abs, chunk_of, mat, T=None):
    """Roof slabs, 3D concrete portal headwalls, thickened parapet walls, and wall posts.  -> (posts, decks, underpass records)."""
    posts, decks, recs = [], [], []
    for p in plans:
        X, top, fl, cov, hw = p["pts"], p["top"], p["floor"], p["cover"], p["hw"]
        n = len(X)
        tang = np.gradient(X, axis=0)
        tang /= np.linalg.norm(tang, axis=1, keepdims=True) + 1e-9
        # smooth tangent frame on curves so retaining walls and coping never fold over themselves
        if n >= 5:
            ker = np.ones(5) / 5.0
            tx = np.convolve(np.pad(tang[:, 0], 2, mode="edge"), ker, mode="valid")
            ty = np.convolve(np.pad(tang[:, 1], 2, mode="edge"), ker, mode="valid")
            tang = np.stack([tx, ty], 1)
            tang /= np.linalg.norm(tang, axis=1, keepdims=True) + 1e-9
        nrm = np.stack([-tang[:, 1], tang[:, 0]], 1)
        L_, R_ = X + nrm * (hw + 0.3), X - nrm * (hw + 0.3)
        cov = np.asarray(cov, bool)
        ud = np.asarray(p.get("under_deck", np.zeros(n, bool)), bool)
        runs, k = [], 0                                        # covered runs (open_under_decks may leave none, or split one)
        while k < n:
            if cov[k]:
                j = k
                while j + 1 < n and cov[j + 1]:
                    j += 1
                runs.append((k, j))
                k = j + 1
            else:
                k += 1
        # with T: a wall whose outside is dug as well (two carriageways in one cutting) is left out, and the others
        # get a coping strip over the 1-2 m the fine grid needs to climb back to the ground behind the wall
        sides = []
        for S_, sg in ((L_, 1.0), (R_, -1.0)):
            if T is None:
                sides.append((S_, np.zeros(n, bool), None, sg))
                continue
            far1 = S_ + nrm * sg * 1.6
            far2 = S_ + nrm * sg * 3.2
            ground = S_ + nrm * sg * 2.6
            hout = np.minimum(np.array([T.hs(x, y) for x, y in far1]), np.array([T.hs(x, y) for x, y in far2]))
            hgr = np.array([T.hs(x, y) for x, y in ground])
            opn = _smooth_mask((np.asarray(top) - hout) > 1.0)
            if "junction" in p:
                opn |= p["junction"] & ~cov & ~ud
            sides.append((S_, opn, (S_ + nrm * sg * 2.2, hgr), sg))
        opn_L, opn_R = sides[0][1], sides[1][1]
        by_chunk = {}
        # roof slabs: extend outer edge +1.4 m to bridge the 1 m overlay moat, and inner edge +2.4 m when parallel to a twin tunnel
        for k in (k for k0, k1 in runs for k in range(k0, k1)):
            ext_L0 = 2.4 if opn_L[k] else 1.4
            ext_L1 = 2.4 if opn_L[k + 1] else 1.4
            ext_R0 = 2.4 if opn_R[k] else 1.4
            ext_R1 = 2.4 if opn_R[k + 1] else 1.4
            rl0, rl1 = L_[k] + nrm[k] * ext_L0, L_[k + 1] + nrm[k + 1] * ext_L1
            rr0, rr1 = R_[k] - nrm[k] * ext_R0, R_[k + 1] - nrm[k + 1] * ext_R1
            for (ya, yb, up) in ((top[k] + 0.02, top[k + 1] + 0.02, True), (top[k] - ROOF, top[k + 1] - ROOF, False)):
                a = (rl0[0], ya, rl0[1])
                b = (rr0[0], ya, rr0[1])
                c = (rr1[0], yb, rr1[1])
                d = (rl1[0], yb, rl1[1])
                _slab(by_chunk.setdefault(chunk_of(X[k][0], X[k][1]), []), *((a, b, c, d) if up else (a, d, c, b)))
        for k in range(n - 1):                                 # retaining walls along both sides (+ thickened parapet on open part)
            if min(top[k] - fl[k], top[k + 1] - fl[k + 1]) < 0.25:
                continue
            q = by_chunk.setdefault(chunk_of(X[k][0], X[k][1]), [])
            ya0, yb0 = fl[k] - 0.35, fl[k + 1] - 0.35
            open_k = not (cov[k] or ud[k])
            open_k1 = not (cov[k + 1] or ud[k + 1])
            ya1 = top[k] + (0.95 if open_k else -ROOF)
            yb1 = top[k + 1] + (0.95 if open_k1 else -ROOF)
            for S_, opn, cap, sg in sides:
                if opn[k] and opn[k + 1]:
                    continue
                a_ = (S_[k][0], ya0, S_[k][1])
                b_ = (S_[k + 1][0], yb0, S_[k + 1][1])
                c_ = (S_[k + 1][0], yb1, S_[k + 1][1])
                d_ = (S_[k][0], ya1, S_[k][1])
                _slab(q, a_, b_, c_, d_)
                _slab(q, a_, d_, c_, b_)
                # thickened 0.45 m concrete parapet cap on the open cutting wall
                if open_k and open_k1:
                    O0 = S_[k] + nrm[k] * sg * 0.45
                    O1 = S_[k + 1] + nrm[k + 1] * sg * 0.45
                    _slab(q, (S_[k][0], ya1, S_[k][1]), (S_[k + 1][0], yb1, S_[k + 1][1]),
                          (O1[0], yb1, O1[1]), (O0[0], ya1, O0[1]))
                    _slab(q, (O0[0], top[k], O0[1]), (O1[0], top[k + 1], O1[1]),
                          (O1[0], yb1, O1[1]), (O0[0], ya1, O0[1]))
                    _slab(q, (O0[0], ya1, O0[1]), (O1[0], yb1, O1[1]),
                          (O1[0], top[k + 1], O1[1]), (O0[0], top[k], O0[1]))
                if cap is not None and not (cov[k] or cov[k + 1]):
                    C_, hg = cap
                    # skip outer skirt if curved offset reverses direction (prevents curve self-intersection spikes)
                    if np.dot(C_[k + 1] - C_[k], S_[k + 1] - S_[k]) > 0.0:
                        ya2, yb2 = top[k] + 0.03, top[k + 1] + 0.03
                        a2, b2 = (S_[k][0], ya2, S_[k][1]), (S_[k + 1][0], yb2, S_[k + 1][1])
                        c2, d2 = (C_[k + 1][0], yb2, C_[k + 1][1]), (C_[k][0], ya2, C_[k][1])
                        _slab(q, a2, b2, c2, d2)
                        _slab(q, a2, d2, c2, b2)
        # architectural 3D concrete portal lintels + pilasters over tunnel mouths
        for r0, r1 in runs:
            for k, into in ((r0, 1.0), (r1, -1.0)):
                q = by_chunk.setdefault(chunk_of(X[k][0], X[k][1]), [])
                ext_L = 1.6 if not opn_L[k] else 0.4
                ext_R = 1.6 if not opn_R[k] else 0.4
                pL = L_[k] + nrm[k] * ext_L
                pR = R_[k] - nrm[k] * ext_R
                depth_v = tang[k] * into * 1.8
                qL, qR = pL + depth_v, pR + depth_v
                # massive 1.8 m deep concrete lintel beam + safety parapet over mouth
                _box_slab(q, pL, pR, qL, qR, top[k] - ROOF, top[k] + 0.95)
                # side concrete portal pilasters framing the tunnel entrance
                for base_pt, sgn_p, is_opn in ((L_[k], 1.0, opn_L[k]), (R_[k], -1.0, opn_R[k])):
                    if not is_opn:
                        pi0 = base_pt
                        pi1 = base_pt + nrm[k] * sgn_p * 0.9
                        _box_slab(q, pi0, pi1, pi0 + depth_v, pi1 + depth_v, fl[k] - 0.3, top[k] - ROOF + 0.05)
        for key, tri in by_chunk.items():
            pos = np.array(tri, np.float32)
            nr = np.cross(pos[1::3] - pos[0::3], pos[2::3] - pos[0::3])
            nr /= np.linalg.norm(nr, axis=1, keepdims=True) + 1e-9
            lum = np.repeat(0.62 + 0.38 * np.abs(nr[:, 1]), 3)
            col = np.zeros((len(pos), 4), np.uint8)
            col[:, 0] = (150 * lum).astype(np.uint8)
            col[:, 1] = (148 * lum).astype(np.uint8)
            col[:, 2] = (142 * lum).astype(np.uint8)
            col[:, 3] = 255
            uv = np.zeros((len(pos), 2), np.float32)
            add_abs(key, mat, pos, uv, col)
        # the roof is a walkable deck; the cutting's walls stop what is down in it, a parapet guards the open part
        for k0, k1 in runs:
            decks.append({"pts": [(float(x), float(y)) for x, y in X[k0:k1 + 1]], "h": [float(v) for v in top[k0:k1 + 1]],
                          "hw": float(hw + 0.3)})
        for k in range(n):
            depth = top[k] - fl[k]
            if depth < 0.8:
                continue
            for side, opn, _cap, _sg in sides:
                if opn[k]:
                    continue
                x, y = float(side[k][0]), float(side[k][1])
                if cov[k] or ud[k]:
                    posts.append((x, y, 0.35, float(fl[k] - 1.0), float(top[k] - ROOF)))
                else:
                    posts.append((x, y, 0.35, float(fl[k] - 1.0), float(top[k] + 1.1)))
        for k0, k1 in runs:
            recs.append({"pts": [(float(x), float(y)) for x, y in X[k0:k1 + 1]], "hw": float(hw + 0.3),
                         "roof": [float(v) for v in top[k0:k1 + 1]],
                         "camera_pts": [(float(x), float(y)) for x, y in X],
                         "camera_roof": [float(v) for v in top]})
    medians = _median_strips(plans)
    median_mesh = {}
    for median in medians:
        P, N, H, F = median["pts"], median["normal"], median["half"], median["base"]
        for k, ((ax, ay), (bx, by)) in enumerate(zip(P, P[1:])):
            key = chunk_of((ax + bx) * 0.5, (ay + by) * 0.5)
            tri = median_mesh.setdefault(key, [])
            a0 = (ax - N[k][0] * H[k], ay - N[k][1] * H[k])
            b0 = (ax + N[k][0] * H[k], ay + N[k][1] * H[k])
            a1 = (bx - N[k + 1][0] * H[k + 1], by - N[k + 1][1] * H[k + 1])
            b1 = (bx + N[k + 1][0] * H[k + 1], by + N[k + 1][1] * H[k + 1])
            base_y0, base_y1 = F[k] + median["road_y"], F[k + 1] + median["road_y"]
            top_y0, top_y1 = base_y0 + MEDIAN_HEIGHT + 0.01, base_y1 + MEDIAN_HEIGHT + 0.01
            a0b, b0b = (a0[0], base_y0, a0[1]), (b0[0], base_y0, b0[1])
            a1b, b1b = (a1[0], base_y1, a1[1]), (b1[0], base_y1, b1[1])
            a0t, b0t = (a0[0], top_y0, a0[1]), (b0[0], top_y0, b0[1])
            a1t, b1t = (a1[0], top_y1, a1[1]), (b1[0], top_y1, b1[1])
            _slab(tri, a0t, a1t, b1t, b0t)
            _slab(tri, a0b, a1b, a1t, a0t)
            _slab(tri, a0t, a1t, a1b, a0b)
            _slab(tri, b0b, b1b, b1t, b0t)
            _slab(tri, b0t, b1t, b1b, b0b)
    for key, tri in median_mesh.items():
        from roads3d import _stored_faces
        pos = np.asarray(tri, np.float32)
        col = np.tile(np.array((174, 170, 164, 255), np.uint8), (len(pos), 1))
        pos, col = _stored_faces(pos, col)
        uv = np.zeros((len(pos), 2), np.float32)
        add_abs(key, mat, pos, uv, col)
    if recs and medians:
        recs[0]["medians"] = [{"pts": [(float(x), float(y)) for x, y in median["pts"]],
                               "half": [float(v) for v in median["half"]]} for median in medians]
    return posts, decks, recs
