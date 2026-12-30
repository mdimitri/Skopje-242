"""Thin and pointed things the pigeon can hold on to: railings, statues, lamps, signs, antennas, spikes. tools/pigeon_perches.py finds them on
the drawn meshes; here they are put into the world as it is loaded. Metres."""
import math
import os

import numpy as np

from .bird import ASSETS

FILE, MAT, CELL = ASSETS / "perches.npz", 3, 32.                  # MAT: the solid parts of a map square
LAMP = -.55, 6.5, -.28                                           # the head of a street lamp from its foot


def placements(w):
    """{key: ([(dx, base, dz)], file, spans)} of the Ultra models in the world that keep their shape."""
    parts, out = {}, {}
    ultra = getattr(w, "_ultra", None)
    for _, _, adds, _ in ultra.entries.values() if ultra else ():
        for a in adds:
            if a[0] == "bin" and a[4][1] is not None:
                parts.setdefault((a[1], a[4]), set()).add((a[2], a[3]))
    for (path, move), spans in parts.items():
        name = os.path.splitext(os.path.basename(ultra.sources[path]))[0]
        out.setdefault(f"{name}@{sum(n for _, n in spans)}", ([], path, sorted(spans)))[0].append(move)
    return out


def square(w, k):
    """(key, offset, corners, Ultra entry) of a map square's solid mesh, or None. The key changes with what is drawn there."""
    off, n = w.chunks[k]["m"].get(MAT, (0, 0)) if k in w.chunks else (0, 0)
    e = w._ultra.entries.get(off) if getattr(w, "_ultra", None) else None
    if e:
        off, n = e[0] or (0, 0)
    return (f"{k[0]},{k[1]}@{n}"+(f".{len(e[1])}.{len(e[3])}" if e else ""), off, n, e) if n else None


class Perches:
    """near() gives rows of x, y, z and the direction of a railing (nan = a point)."""
    def __init__(self, world):
        self.w, self.ver, rows = world, -1, []
        if FILE.is_file():
            f = np.load(FILE)
            keys, end, points = f["keys"].tolist(), np.cumsum(f["count"]), f["points"].astype(float)
            at = {k: points[b-n:b] for k, b, n in zip(keys, end.tolist(), f["count"].tolist())}
            for key, (moves, *_) in placements(world).items():
                p = at.get(key, ())
                rows += [p+(*m, 0) for m in moves if len(p)]
            for k in world.chunks:
                q = square(world, k)
                if q and len(at.get(q[0], ())):
                    rows.append(at[q[0]])
        lamps = [(x[0]+LAMP[0], (x[2] if len(x) > 2 else world.th(x[0], x[1]))+LAMP[1], x[1]+LAMP[2], np.nan)
                 for x in world.lamps if (x[0], x[1]) not in world.ultra_lamps]
        found = np.concatenate(rows) if rows else np.zeros((0, 4))
        if lamps:                                                # those that the scan has not seen
            lamps = np.array(lamps, float)
            if len(found):
                from scipy.spatial import cKDTree
                lamps = lamps[cKDTree(found[:, :3]).query(lamps[:, :3])[0] > .7]
            found = np.concatenate((found, lamps))
        found = found[found[:, 1]-world.th_v(found[:, 0], found[:, 2]) > .5]
        cell = np.floor(found[:, ::2]/CELL).astype(int)
        order = np.lexsort((cell[:, 1], cell[:, 0]))
        self.all, cell = found[order], cell[order]
        first = np.flatnonzero(np.r_[True, (np.diff(cell, axis=0) != 0).any(1)]) if len(cell) else np.zeros(0, int)
        self.cells = {tuple(cell[a].tolist()): slice(a, b) for a, b in zip(first.tolist(), np.r_[first[1:], len(cell)].astype(int).tolist())}
        self.spot, self.rows = None, self.all[:0]

    def near(self, x, z):
        """The perches within about 45 m, without what has been knocked over."""
        spot = math.floor(x/8), math.floor(z/8), getattr(self.w, "broken_ver", 0)
        if spot != self.spot:
            self.spot = spot
            r = 50.
            got = [self.all[s] for i in range(math.floor((x-r)/CELL), math.floor((x+r)/CELL)+1)
                   for j in range(math.floor((z-r)/CELL), math.floor((z+r)/CELL)+1) if (s := self.cells.get((i, j)))]
            q = np.concatenate(got) if got else self.all[:0]
            for bx, bz, br, *_ in getattr(self.w, "broken", ()):
                if abs(bx-x) < r+5 and abs(bz-z) < r+5:
                    q = q[np.hypot(q[:, 0]-bx, q[:, 2]-bz) > br+.4]
            self.rows = q
        return self.rows
