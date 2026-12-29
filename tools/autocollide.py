"""Collision from what is drawn: close the two gaps the per-builder posts leave.

    extra, kept = autocollide.run(mesh_path, chunks, buildings, posts, hs, chunk=120.0)

* every piece of standing non-building mesh (sheds, shacks, fence runs, ...) that stands on the ground (lowest vertex within 35 cm
  of it), reaches 0.7-3 m above it and has no collision post or wall within reach gets solid posts (1.5 m cells, r 0.5);
* building mesh that sticks out more than 0.6 m past the outline (balconies, bay glass) gets them too;
* default-height posts (x, y, r only, 3.4 m tall) with nothing standing drawn near them are dropped (phantoms).
Posts are solid only up to the top of the drawn geometry. Overhead paths remain usable.
Checked by tools/phantom_audit.py and tools/propwalk_audit.py.
"""
import math

import numpy as np

CELL = 1.5
R = 0.5


def _ring_dist_grid(buildings):
    g = {}
    for b in buildings:
        r = b["ring"]
        for i in range(len(r)):
            a, c = r[i], r[(i + 1) % len(r)]
            for cx in range(int(min(a[0], c[0]) // 8) - 1, int(max(a[0], c[0]) // 8) + 2):
                for cy in range(int(min(a[1], c[1]) // 8) - 1, int(max(a[1], c[1]) // 8) + 2):
                    g.setdefault((cx, cy), []).append((a[0], a[1], c[0], c[1]))
    return g


def _near_wall(g, x, y, reach):
    for ax, ay, bx, by in g.get((int(x // 8), int(y // 8)), ()):
        dx, dy = bx - ax, by - ay
        t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy or 1e-9)))
        if math.hypot(x - ax - dx * t, y - ay - dy * t) <= reach:
            return True
    return False


def _inside(buildings_by_cell, x, y):
    for r in buildings_by_cell.get((int(x // 32), int(y // 32)), ()):
        ins, j = False, len(r) - 1
        for i in range(len(r)):
            if (r[i][1] > y) != (r[j][1] > y) and x < (r[j][0] - r[i][0]) * (y - r[i][1]) / ((r[j][1] - r[i][1]) or 1e-9) + r[i][0]:
                ins = not ins
            j = i
        if ins:
            return True
    return False


def run(mesh_path, chunks, buildings, posts, hs, edges=()):
    mm = np.memmap(mesh_path, dtype=np.uint8, mode="r")
    wall = _ring_dist_grid(buildings)
    bcell = {}
    for b in buildings:
        x0, y0, x1, y1 = b["bb"]
        for cx in range(int(x0 // 32), int(x1 // 32) + 1):
            for cy in range(int(y0 // 32), int(y1 // 32) + 1):
                bcell.setdefault((cx, cy), []).append(b["ring"])
    egrid = {}                                                  # carriageways: nothing may be added on the asphalt
    for e in edges:
        if not (e.get("drive") or e.get("bridge") and e.get("walk")):
            continue
        hw = e["w"] / 2 + R
        # A flush turn apron is part of the drivable bridge. Its fascia
        # and abutment below the deck are not standing roadside objects.
        if e.get("side_entry"):
            side, end = e["side_entry"]
            x, y = e["pts"][end]
            u, v = e["pts"][1 if end == 0 else -2]
            scale = 9 / (math.hypot(u-x, v-y) or 1)
            dx, dy = (u-x)*scale, (v-y)*scale
            sign = side if end == 0 else -side
            ax, ay = x - sign * dy * .3, y + sign * dx * .3
            for cx in range(int((x-18)//8), int((x+18)//8)+1):
                for cy in range(int((y-18)//8), int((y+18)//8)+1):
                    egrid.setdefault((cx, cy), []).append((ax, ay, ax+dx, ay+dy, hw))
        for (ax, ay), (bx, by) in zip(e["pts"], e["pts"][1:]):
            for cx in range(int((min(ax, bx) - hw) // 8), int((max(ax, bx) + hw) // 8) + 1):
                for cy in range(int((min(ay, by) - hw) // 8), int((max(ay, by) + hw) // 8) + 1):
                    egrid.setdefault((cx, cy), []).append((ax, ay, bx, by, hw))

    def on_road(x, y):
        for ax, ay, bx, by, hw in egrid.get((int(x // 8), int(y // 8)), ()):
            dx, dy = bx - ax, by - ay
            t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy or 1e-9)))
            if math.hypot(x - ax - dx * t, y - ay - dy * t) < hw:
                return True
        return False
    pgrid = {}
    for p in posts:
        pgrid.setdefault((int(p[0] // 4), int(p[1] // 4)), []).append(p)

    def covered(x, y, reach):
        for i in (-1, 0, 1):
            for j in (-1, 0, 1):
                for p in pgrid.get((int(x // 4) + i, int(y // 4) + j), ()):
                    if math.hypot(x - p[0], y - p[1]) <= p[2] + reach:
                        return True
        return False

    cells, stand = {}, {}                                      # new-post cells; all standing-mesh centroids per 4 m cell (phantom test)
    for key, ch in chunks.items():
        if not ch:
            continue
        own = {}
        for _lo, _hi, sp in ch.get("lod", ()):
            for m, s, n in sp:
                own.setdefault(m, []).append((s, n))
        for m, (off, n) in ch["m"].items():
            t = np.frombuffer(mm[off: off + n * 12], dtype=np.float32).reshape(-1, 3, 3)
            isb = np.zeros(len(t), bool)
            for s, k in own.get(m, ()):
                isb[s // 3: (s + k) // 3] = True
            span = t[:, :, 1].max(1) - t[:, :, 1].min(1)
            sel = np.nonzero(span > 0.1)[0]
            if not len(sel):
                continue
            c = t[sel].mean(1)
            for q in np.unique(np.floor(c[:, [0, 2]] / 4).astype(np.int64), axis=0):
                stand[(int(q[0]), int(q[1]))] = True
            cx_, cz_ = np.floor(c[:, 0] / CELL).astype(np.int64), np.floor(c[:, 2] / CELL).astype(np.int64)
            ck = cx_ * 1000003 + cz_
            for u in np.unique(ck):
                idx = sel[ck == u]
                tt = t[idx]
                ctr = tt.mean(axis=(0, 1))
                g = hs(float(ctr[0]), float(ctr[2]))
                lo, top = float(tt[:, :, 1].min()) - g, float(tt[:, :, 1].max()) - g
                if lo > 0.35 or top < 0.7 or top > 3.0:
                    continue                                    # not standing on the ground / too low / a tall thing: roofs, decks, tall frames
                e1, e2 = tt[:, 1] - tt[:, 0], tt[:, 2] - tt[:, 0]
                area = float(0.5 * np.linalg.norm(np.cross(e1, e2), axis=1).sum())
                if area < 1.2:
                    continue
                x, y = float(ctr[0]), float(ctr[2])
                bld = bool(isb[idx].all())
                if bld and (_near_wall(wall, x, y, 0.6) or _inside(bcell, x, y)):
                    continue                                    # facade relief within 60 cm of the wall is part of the wall
                if _inside(bcell, x, y) or covered(x, y, 0.6) or _near_wall(wall, x, y, 0.5) or on_road(x, y):
                    continue
                # A kerb or a sloping pavement can span metres of elevation
                # without standing high above its own local terrain.
                peak = tt.reshape(-1, 3)[tt[:, :, 1].argmax()]
                if peak[1] - hs(float(peak[0]), float(peak[2])) < .7:
                    continue
                cells[(int(u), key)] = (x, y, g, g + top)
    extra = []
    for (x, y, g, top) in cells.values():
        extra.append((x, y, R, g - 1.0, top, "solid"))
    kept = []
    dropped = 0
    for p in posts:
        if len(p) == 5 and p[2] < 1.3 and 3.2 < p[4] - p[3] < 3.6:
            x, y = p[0], p[1]
            if not any(stand.get((int(x // 4) + i, int(y // 4) + j)) for i in (-1, 0, 1) for j in (-1, 0, 1)):
                dropped += 1
                continue
        kept.append(p)
    print(f"[build] autocollide: {len(extra)} posts added for drawn-but-walkable props, {dropped} phantom posts dropped")
    return extra, kept
