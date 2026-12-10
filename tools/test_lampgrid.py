"""Gate: lampgrid.build must give each cell the lamps that reach it (compared with a brute-force sum over all lamps)."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
import numpy as np
import lampgrid as L

rng = np.random.default_rng(1)
M = 1300                                                  # about the density of the real city (0.4 lamps per 1000 m2)
pos = np.c_[rng.uniform(-900, 900, M), np.full(M, 5.0), rng.uniform(-900, 900, M)]
r = rng.uniform(31, 48, M)
g, d, o = L.build(pos, r, 0, 0)
D = d.reshape(-1, 4)
miss, tot = [], []
for _ in range(1500):
    p = rng.uniform(-400, 400, 2)
    i, j = int((p[0] - o[0]) // L.CELL), int((p[1] - o[1]) // L.CELL)
    got = 0.0
    for k in g[i, j]:
        if k >= 0:
            x, y, z, rr = D[int(k)]
            dd = (x - p[0]) ** 2 + (z - p[1]) ** 2 + 16
            if dd < rr * rr:
                got += (1 - dd / rr ** 2) ** 2
    dd = (pos[:, 0] - p[0]) ** 2 + (pos[:, 2] - p[1]) ** 2 + 16
    m = dd < r ** 2
    exp = ((1 - dd[m] / r[m] ** 2) ** 2).sum()
    miss.append(exp - got); tot.append(exp)
mean_miss = float(np.mean(miss)) / float(np.mean(tot))
print(f"light missed: mean {100 * mean_miss:.2f}% of the total, worst {max(miss):.2f}")
assert mean_miss < 0.03, "the grid loses too much light"
assert (g >= -1).all() and g.max() < M
print("lampgrid OK")
