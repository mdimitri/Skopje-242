"""Thin and pointed things a pigeon can hold on to -> assets/pigeon/perches.npz.  Run again after adding or changing Ultra models.
Every Ultra model is cut into small cubes; what stands free and is too narrow for a square of WIDE cubes, or a lone small top, is a perch: railings, statues, lamps,
antennas, crosses, spikes. For each model: x, y, z in its own space and the direction of a railing (nan = a point). The rest of the city near
them (signs, traffic lights, poles) goes in by map square. Only what changed is looked at again. Opens no window."""
import math
import os
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor

import numba
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "src")]
from sandboxes.activities.pigeon.perches import placements, square   # noqa: E402

OUT, WORLD = os.path.join(ROOT, "assets", "pigeon", "perches.npz"), os.path.join(ROOT, "data", "cache", "world")
CELL, WIDE, HEAD, DEEP, CLEAR = .1, 4, 9, 3, 6                   # metres; the narrowest flat place, the widest lone top, how far a perch
                                                                 # rises and the free air above it, in cells
TILE, RIM = 256, 16                                              # cells handled at once, and their overlap
NEAR, WORKERS = 500., 6                                          # how far from an Ultra building the rest of the city is looked at; processes (memory!)
SKIP = "_inside", "_dining", "_goods", "_seats", "_willows", "_greenery", "_gardens", "_market_"      # indoors, or leaves


@numba.njit(cache=True)
def splat(t, lo, occ, which, best):
    """Marks the cells that triangles (n, 3, 3) pass through; or, given the numbers of some cells, keeps their highest point."""
    step = CELL*.8
    for q in t:
        a, u, v = q[0], q[1]-q[0], q[2]-q[0]
        n = max(1, math.ceil(math.sqrt(max((u*u).sum(), (v*v).sum(), ((u-v)**2).sum()))/step))
        for i in range(n+1):
            for j in range(n+1-i):
                x, y, z = a[0]+(u[0]*i+v[0]*j)/n, a[1]+(u[1]*i+v[1]*j)/n, a[2]+(u[2]*i+v[2]*j)/n
                cx, cy, cz = math.floor((x-lo[0])/CELL), math.floor((y-lo[1])/CELL), math.floor((z-lo[2])/CELL)
                if 0 <= cx < occ.shape[0] and 0 <= cy < occ.shape[1] and 0 <= cz < occ.shape[2]:
                    if not len(best):
                        occ[cx, cy, cz] = True
                    elif which[cx, cy, cz] >= 0 and y > best[which[cx, cy, cz], 1]+.004:
                        best[which[cx, cy, cz]] = x, y, z


@numba.njit(cache=True)
def shut(occ, x, y, z):
    """Is there something close above a cell?"""
    for i in range(x-2, x+3):
        for k in range(z-2, z+3):
            for j in range(y+2, y+CLEAR+1):
                if occ[i, j, k]:
                    return True
    return False


@numba.njit(cache=True)
def full(occ, a, y, b, r):
    """Is a level square of r x r cells solid, but for steps of DEEP cells?"""
    for i in range(a, a+r):
        for k in range(b, b+r):
            if not (occ[i, y, k] or occ[i, y-1, k] or occ[i, y-2, k] or occ[i, y-3, k]):
                return False
    return True


@numba.njit(cache=True)
def alone(occ, x, y, z):
    """Is there little else around a cell on its level? Less than at the corner of a ledge."""
    n = 0
    for i in range(-12, 13):
        for k in range(-12, 13):
            if i*i+k*k <= 144 and (occ[x+i, y, z+k] or occ[x+i, y-1, z+k] or occ[x+i, y-2, z+k] or occ[x+i, y-3, z+k]):
                n += 1
    return n < 95


@numba.njit(cache=True)
def slim(occ):
    """Cells that stand free at the top of something: x, y, z and 1 when it is thin (no solid square of WIDE cells on it), 0 for a small top like a
    head (no square of HEAD cells)."""
    nx, ny, nz = occ.shape
    out = [(0, 0, 0, 0)]
    for x in range(12, nx-12):
        for y in range(DEEP, ny-CLEAR):
            for z in range(12, nz-12):
                if not occ[x, y, z] or occ[x, y+1, z] or shut(occ, x, y, z):
                    continue
                kind = 1
                for r in (WIDE, HEAD):
                    flat = False
                    for a in range(x-r, x+2):                    # a square that covers the cell or one beside it
                        for b in range(z-r, z+2):
                            if full(occ, a, y, b, r):
                                flat = True
                                break
                        if flat:
                            break
                    if not flat and (kind or alone(occ, x, y, z)):
                        out.append((x, y, z, kind))
                        break
                    kind = 0
    return out[1:]


def tile(tris, lo, size):
    """Perches in a box of cells: [(x, y, z, direction, how pointed)]"""
    occ = np.zeros(size, bool)
    splat(tris, lo, occ, np.zeros((0, 0, 0), np.int32), np.zeros((0, 3)))
    at = np.array(slim(occ), int).reshape(-1, 4)
    at, thin = at[:, :3], at[:, 3] == 1
    if not len(at):
        return []
    from scipy.spatial import cKDTree
    tree, out = cKDTree(at), []
    near = tree.query_ball_point(at, 7)
    n = np.array([len(q) for q in near])
    free = np.ones(len(at), bool)
    for i in np.lexsort((n, -at[:, 1], thin & (n > 7))):         # points first, from the highest
        if not free[i]:
            continue
        free[tree.query_ball_point(at[i], 6 if n[i] <= 7 else 13)] = False
        q = at[near[i]][:, ::2]-at[i, ::2]
        w, v = np.linalg.eigh(q.T @ q/len(q))
        line = thin[i] and w[1] > 4 and w[1] > 8*w[0]
        out.append((*at[i], np.arctan2(v[1, 1], v[0, 1]) if line else np.nan))
    return out


def exact(tris, cells, lo, size):
    """The highest point of the model in and around each cell."""
    which = np.full(size, -1, np.int32)
    c = cells.astype(int)
    for dx in (1, -1, 0):
        for dz in (1, -1, 0):
            if dx == 0 or dz == 0:
                a, b = np.clip(c[:, 0]+dx, 0, size[0]-1), np.clip(c[:, 2]+dz, 0, size[2]-1)
                which[a, c[:, 1], b] = np.arange(len(c))
    best = np.column_stack((c[:, 0], np.full(len(c), -1e9), c[:, 2])).astype(float)
    splat(tris, lo, np.zeros(size, bool), which, best)
    return best


def scan(job):
    """(key, perches) of a model: its file and spans, or a file of corners."""
    key, path, spans = job
    if spans is None:
        t = np.load(path).astype(float).reshape(-1, 3, 3)
    else:
        data = np.memmap(path, np.uint8, "r")
        t = np.concatenate([np.frombuffer(data[o:o+n//3*36], np.float32).reshape(-1, 3, 3) for o, n in spans]).astype(float)
    t = t[np.isfinite(t).all((1, 2)) & (np.ptp(t, 1).max(1) > 0)]
    if not len(t):
        return key, np.zeros((0, 4), np.float32)
    a, b, out = t.min(1), t.max(1), []
    lo, hi = a.min(0)-1.4, b.max(0)+1.4
    step, rim = (TILE-2*RIM)*CELL, RIM*CELL
    for x in np.arange(lo[0], hi[0], step):
        for z in np.arange(lo[2], hi[2], step):
            hit = ((a < (x+step+rim, 1e9, z+step+rim)) & (b > (x-rim, -1e9, z-rim))).all(1)
            column, c, d = t[hit], a[hit], b[hit]
            for y in np.arange(lo[1], hi[1], step) if len(column) else ():
                corner, end = np.array((x, y, z))-rim, np.array((x, y, z))+step+rim
                part = column[(c[:, 1] < end[1]) & (d[:, 1] > corner[1])]
                if not len(part):
                    continue
                corner, end = np.maximum(corner, part.min((0, 1))-1.3), np.minimum(end, part.max((0, 1))+1.4)
                size = np.ceil((end-corner)/CELL).astype(int)
                got = np.array(tile(part, corner, size)).reshape(-1, 4)
                q = corner+got[:, :3]*CELL-(x, y, z)
                got = got[((q >= 0) & (q < step)).all(1)]
                if len(got):
                    out.append(np.column_stack((exact(part, got[:, :3], corner, size), got[:, 3])))
    out = np.concatenate(out) if out else np.zeros((0, 4))
    return key, out[out[:, 1] > -1e8].astype(np.float32)


def look(folder):
    """Runs in its own process, so that the loaded world does not stay in memory: what there is to scan."""
    import world
    w = world.World(WORLD)
    models = {k: v[1:] for k, v in placements(w).items() if not any(s in k for s in SKIP)}
    middle = np.array([np.mean(w.buildings[i]["ring"], 0) for i in w.ultra_roofs])
    old, squares = known(), {}
    for k in w.chunks:
        q = square(w, k) if np.hypot(*(middle-(np.array(k)+.5)*w.chunk).T).min() < NEAR else None
        if q:
            key, off, n, e = q
            squares[key] = os.path.join(folder, f"{len(squares)}.npy"), None
            if key not in old:
                if e and (e[1] or e[3]):
                    off = w._ultra.add(e[0], e[1], [], e[3])     # as drawn, without the houses that Ultra models replace
                np.save(squares[key][0], np.array(w.mesh_arrays(off, n)[0], np.float32))
    return {**models, **squares}


def known():
    if not os.path.isfile(OUT):
        return {}
    f = np.load(OUT)
    end = np.cumsum(f["count"])
    return {k: f["points"][b-n:b] for k, b, n in zip(f["keys"].tolist(), end.tolist(), f["count"].tolist())}


def save(out):
    np.savez_compressed(OUT, keys=np.array(list(out)), count=np.array([len(p) for p in out.values()]), points=np.concatenate(list(out.values())))


def calm():
    """Below normal priority, for the processes started from here too: the computer stays usable."""
    import ctypes
    from ctypes import wintypes
    k = ctypes.WinDLL("kernel32")
    k.GetCurrentProcess.restype, k.SetPriorityClass.argtypes = wintypes.HANDLE, (wintypes.HANDLE, wintypes.DWORD)
    k.SetPriorityClass(k.GetCurrentProcess(), 0x4000)


def run(jobs):
    """jobs: {key: (file, spans)}"""
    calm()
    old = known()
    out = {k: old[k] for k in jobs if k in old}
    todo = [(k, *j) for k, j in jobs.items() if k not in old]
    print(len(jobs), "models and squares,", len(todo), "to do", flush=True)
    t0 = time.time()
    tile(np.eye(3)[None], np.zeros(3), np.array((20, 20, 20)))    # compiled once, before the processes all try to
    with ProcessPoolExecutor(WORKERS) as pool:
        for i, (key, p) in enumerate(pool.map(scan, todo), 1):
            out[key] = p
            if i % 100 == 0 or i == len(todo):
                print(f"{i}/{len(todo)}  {sum(map(len, out.values()))} perches  {time.time()-t0:.0f} s", flush=True)
                save(out)
    return out


def main():
    with tempfile.TemporaryDirectory() as folder:
        with ProcessPoolExecutor(1) as pool:
            jobs = pool.submit(look, folder).result()
        run(jobs)


if __name__ == "__main__":
    main()
