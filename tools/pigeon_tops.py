"""Height maps of every vehicle and tree for the pigeon to land on -> assets/pigeon/tops.npz.  Run again after changing vehicle or tree meshes.
A map covers a mesh seen from above: metres/STEP, 0 where there is nothing. Rows go along the model's x, columns along its z."""
import os
import sys

import numpy as np
from scipy.ndimage import grey_closing, uniform_filter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "src")]
STEP = .01                                                       # metres in one level of a map


def heights(pos, cell, shrink=1.):
    """Highest point of a triangle soup over each cell. shrink < 1 trims leaf cards, whose corners are transparent."""
    t = np.asarray(pos, float).reshape(-1, 3, 3)
    if shrink < 1:
        t = t.mean(1, keepdims=True)+(t-t.mean(1, keepdims=True))*shrink
    lo = np.floor(t[:, :, ::2].min((0, 1))/cell).astype(int)
    size = np.ceil(t[:, :, ::2].max((0, 1))/cell).astype(int)-lo+1
    out = np.zeros(size)
    p = t[:, :, ::2]/cell-lo-.5                                  # cell centres are whole numbers
    a, b = np.ceil(p.min(1)-1e-6).astype(int), np.floor(p.max(1)+1e-6).astype(int)
    a = np.maximum(a, 0)
    n = np.maximum(b-a+1, 0)
    count = n[:, 0]*n[:, 1]
    k = np.repeat(np.arange(len(t)), count)
    j = np.arange(len(k))-np.repeat(np.cumsum(count)-count, count)
    ix, iz = a[k, 0]+j//np.maximum(n[k, 1], 1), a[k, 1]+j % np.maximum(n[k, 1], 1)
    u, v, w = p[k, 1]-p[k, 0], p[k, 2]-p[k, 0], np.stack((ix, iz), 1)-p[k, 0]
    det = u[:, 0]*v[:, 1]-u[:, 1]*v[:, 0]
    ok = np.abs(det) > 1e-9
    det[~ok] = 1
    s, r = (w[:, 0]*v[:, 1]-w[:, 1]*v[:, 0])/det, (u[:, 0]*w[:, 1]-u[:, 1]*w[:, 0])/det
    ok &= (s >= -1e-6) & (r >= -1e-6) & (s+r <= 1+1e-6)
    y = t[k, 0, 1]+s*(t[k, 1, 1]-t[k, 0, 1])+r*(t[k, 2, 1]-t[k, 0, 1])
    np.maximum.at(out, (ix[ok], iz[ok]), y[ok])
    return lo*cell, np.clip(np.round(out/STEP), 0, 65535).astype(np.uint16)


def main():
    import gl3d
    import treegen
    import vehicles as V
    out = {}

    def add(key, pos, cell, shrink=1.):
        if len(pos):
            lo, h = heights(pos, cell, shrink)
            if shrink < 1:                                       # leaves: close the gaps between the cards
                full = grey_closing(np.pad(h, 4), 7)[4:-4, 4:-4]
                area = uniform_filter((full > 0).astype(float), 5)
                h = np.where(full > 0, uniform_filter(full.astype(float), 5)/np.maximum(area, .04), 0).astype(np.uint16)
            out[key] = h
            out[key+"@"] = np.array((*lo, cell), np.float32)
    for k in range(V.N):
        add(f"car{V.IDS[k]}", gl3d.car_scene_arrays(k, 0)[0], .1)
    for k in V.RIGS:
        add(f"trailer{V.IDS[k]}", gl3d.trailer_arrays(True, k)[0], .1)
    add("trailer"+V.IDS[V.ARTIC_BUS], gl3d._bus_section(gl3d.car_arrays(V.ARTIC_BUS, 0, steer_wheels=True), rear=True)[0], .1)
    for species, n in [(s, treegen.VARIANTS) for s in sorted({s for s, _ in treegen.URBAN+treegen.FOREST})]+[("bush", treegen.BUSH_VARIANTS)]:
        for v in range(n):
            solid, cards = treegen.tree_mesh(species, 4, v)
            add(f"branch{species}{v}", solid[0], .2)
            add(f"crown{species}{v}", cards[0], .2, .6)
    path = os.path.join(ROOT, "assets", "pigeon", "tops.npz")
    np.savez_compressed(path, **out)
    print(len(out)//2, "maps,", os.path.getsize(path)//1024, "KB")


if __name__ == "__main__":
    main()
