"""Tiled lamp lights: every street / bridge lamp near the camera goes into a grid of cells (CELL m), each cell keeps the SLOTS lamps that
reach it (nearest the cell centre first). The world shaders read their cell from a float texture and loop over those few lamps, so the
per-pixel cost depends on how many lamps overlap one spot, not on how many lamps exist (gl3d.lampLight, texture6 = grid, texture7 = lamp data)."""
import numpy as np

CELL = 8.0
N = 128                      # cells per side: a 1024 m window around the camera
SLOTS = 8                    # lamps per cell (two RGBA texels side by side)
DATA_W = 1024                # lamp-data texture width (one texel per lamp: x, y, z, reach)
MAX_LAMPS = DATA_W * 8


def build(pos, reach, cx, cz, weight=None, indices=False):
    """pos: (M, 3) float lamp bulb positions (x, y up, z), reach: (M,) metres, weight: (M,) how much a light matters when a cell is full (street lamps 1, entrance lamps less). Returns (grid (N, N, SLOTS) float32 of lamp ids / -1,
    data (rows, DATA_W, 4) float32, origin (ox, oz)). The window is centred on (cx, cz) and snapped to whole cells."""
    half = N * CELL * 0.5
    ox = np.floor((cx - half) / CELL) * CELL
    oz = np.floor((cz - half) / CELL) * CELL
    grid = np.full((N, N, SLOTS), -1.0, np.float32)
    pos = np.asarray(pos, np.float32).reshape(-1, 3)
    reach = np.asarray(reach, np.float32)
    weight = np.ones(len(reach), np.float32) if weight is None else np.asarray(weight, np.float32)
    if len(pos):
        rmax = float(reach.max())
        keep = np.nonzero((pos[:, 0] > ox - rmax) & (pos[:, 0] < ox + N * CELL + rmax)
                          & (pos[:, 2] > oz - rmax) & (pos[:, 2] < oz + N * CELL + rmax))[0]
        if len(keep) > MAX_LAMPS:                                   # keep the ones nearest the window centre
            d2 = (pos[keep, 0] - cx) ** 2 + (pos[keep, 2] - cz) ** 2
            keep = keep[np.argsort(d2)[:MAX_LAMPS]]
    else:
        keep = np.zeros(0, np.int64)
    rows = max(1, -(-len(keep) // DATA_W))
    data = np.zeros((rows * DATA_W, 4), np.float32)
    if len(keep):
        data[:len(keep), :3] = pos[keep]
        data[:len(keep), 3] = reach[keep]
        lw = weight[keep]
        lx, lz, lr = pos[keep, 0], pos[keep, 2], reach[keep]
        ci = np.floor((lx - ox) / CELL).astype(np.int64)
        cj = np.floor((lz - oz) / CELL).astype(np.int64)
        R = int(np.ceil(float(lr.max()) / CELL)) + 1
        cell_i, cell_j, lamp_id, dist2 = [], [], [], []
        ids = np.arange(len(keep))
        for di in range(-R, R + 1):
            for dj in range(-R, R + 1):
                ii, jj = ci + di, cj + dj
                ok = (ii >= 0) & (ii < N) & (jj >= 0) & (jj < N)
                if not ok.any():
                    continue
                ii, jj, l = ii[ok], jj[ok], ids[ok]
                d2 = (ox + (ii + 0.5) * CELL - lx[l]) ** 2 + (oz + (jj + 0.5) * CELL - lz[l]) ** 2
                near = d2 < (lr[l] + CELL * 0.7072) ** 2                  # the lamp reaches some part of that cell
                cell_i.append(ii[near]); cell_j.append(jj[near]); lamp_id.append(l[near]); dist2.append(d2[near])
        if cell_i:
            ii, jj = np.concatenate(cell_i), np.concatenate(cell_j)
            l, d2 = np.concatenate(lamp_id), np.concatenate(dist2)
            cid = ii * N + jj
            gain = np.clip(1.0 - d2 / (lr[l] ** 2), 0.0, 1.0) ** 2 * lw[l]      # what the light adds at the cell centre, weighted: the biggest first
            o = np.lexsort((-gain, cid))
            cid, ii, jj, l = cid[o], ii[o], jj[o], l[o]
            first = np.r_[0, np.nonzero(np.diff(cid))[0] + 1]
            start = np.repeat(first, np.diff(np.r_[first, len(cid)]))
            rank = np.arange(len(cid)) - start
            m = rank < SLOTS
            grid[ii[m], jj[m], rank[m]] = l[m]
    result = grid, data.reshape(rows, DATA_W, 4), (float(ox), float(oz))
    return (*result, keep) if indices else result
