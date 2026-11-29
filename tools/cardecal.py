"""Project outlined photo features (glass, lamps, grille, intakes, plates ...) onto a fitted car body as flat decal polygons.

    python tools/cardecal.py "Fiat Stilo"          # reads tools/cardecals/Fiat Stilo.json, writes the decals into src/carfit_data.py

The annotation file holds, per photo, the camera (from tools/carfit.py) and polygons in the coordinates of an 800 px wide copy of the photo:
    {"photos": {"stilo_f": {"cam": [az, el, roll, logD, logf, du, dv], "polys": [["glass", [[x, y], ...]], ["lamp", [...]]]}}}
Every polygon is ray-cast onto the body through the photo's camera, subdivided so it follows the curved surface, lifted 12 mm off it, mirrored
to the far side of the car, and stored as 3-D triangles with a colour.  Nothing is computed at game time.
"""
import json
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import carfit  # noqa: E402
import carbody  # noqa: E402
import vehicles as V  # noqa: E402

COLOURS = {"glass": (58, 76, 98), "lamp": (214, 218, 222), "grille": (24, 24, 28), "dark": (30, 30, 34), "plate": (200, 202, 206),
           "tail": (170, 28, 34), "amber": (222, 150, 40), "chrome": (190, 194, 200), "trim": (40, 40, 44), "badge": (40, 70, 140)}
LIFT = 0.012


def body_triangles(P):
    """Triangles of the station grid and its two end caps, (n, 3, 3), with outward normals."""
    S = P.shape[0]
    a, b, c, d = P[:-1, :-1], P[:-1, 1:], P[1:, 1:], P[1:, :-1]
    tri = np.concatenate((np.stack((a, b, c), axis=2).reshape(-1, 3, 3), np.stack((a, c, d), axis=2).reshape(-1, 3, 3)))
    for i in (0, S - 1):
        ctr = P[i].mean(0)
        tri = np.concatenate((tri, np.stack([np.stack((ctr, P[i, k], P[i, (k + 1) % 12])) for k in range(12)])))
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    ctr = P.reshape(-1, 3).mean(0)
    flip = ((tri.mean(1) - ctr) * n).sum(1) < 0
    n[flip] *= -1
    return tri, n


def cast(tri, n, origin, dirs):
    """Nearest hit of each ray on the triangles (Moller-Trumbore): (points, normals) with nan rows for misses."""
    e1, e2 = tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]
    pts = np.full((len(dirs), 3), np.nan)
    nor = np.zeros((len(dirs), 3))
    for i, d in enumerate(dirs):
        h = np.cross(d, e2)
        a = (e1 * h).sum(1)
        ok = abs(a) > 1e-9
        f = np.where(ok, 1 / np.where(ok, a, 1), 0)
        s = origin - tri[:, 0]
        u = f * (s * h).sum(1)
        q = np.cross(s, e1)
        v = f * (q * d).sum(1)
        t = f * (q * e2).sum(1)
        hit = ok & (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6) & (t > 0)
        if hit.any():
            j = np.where(hit)[0][np.argmin(t[hit])]
            pts[i] = origin + t[j] * d
            nor[i] = n[j]
    return pts, nor


def rays(cam, w, h, px, tgt):
    pos, fwd, right, up = carfit.look_at(cam[0], cam[1], cam[2], math.exp(cam[3]))
    f = w * math.exp(cam[4])
    xc = (px[:, 0] - w / 2 - cam[5] * w) / f
    yc = -(px[:, 1] - h / 2 - cam[6] * h) / f
    d = fwd[None] + xc[:, None] * right[None] + yc[:, None] * up[None]
    return tgt + pos, d / np.linalg.norm(d, axis=1, keepdims=True)


def densify(poly, step):
    out = []
    for a, b in zip(poly, poly[1:] + poly[:1]):
        a, b = np.array(a, float), np.array(b, float)
        k = max(1, int(np.linalg.norm(b - a) / step))
        out.extend(a + (b - a) * t / k for t in range(k))
    return np.array(out)


def decals_for(car, x, photos, W=800):
    st, (L, Wd, belt, roof, lay) = car.stations(x)
    tri, nrm = body_triangles(st["P"])
    tgt = np.array((0.0, roof * .45, 0.0))
    out = []
    for name, ph in photos.items():
        img = carfit.cv2.imread(os.path.join(ph.get("ref", "ref"), name + ".jpg"))
        H = int(round(W * img.shape[0] / img.shape[1]))
        for item in ph["polys"]:
            kind, poly = item[0], item[1]
            mirror_it = item[2] if len(item) > 2 else True
            ring2 = densify(poly, 10)
            gx, gy = np.meshgrid(np.arange(min(p[0] for p in poly), max(p[0] for p in poly), 12), np.arange(min(p[1] for p in poly), max(p[1] for p in poly), 12))
            grid = np.stack((gx.ravel(), gy.ravel()), 1)
            inside = np.array([carfit.cv2.pointPolygonTest(np.array(poly, np.float32), (float(u), float(v)), True) > 6 for u, v in grid])
            px = np.vstack((ring2, grid[inside]))
            org, d = rays(np.array(ph["cam"]), W, H, px, tgt)
            pts, nor = cast(tri, nrm, org, d)
            ok = ~np.isnan(pts).any(1)
            if ok.sum() < len(px) * .7:
                print("  polygon", kind, "misses the body at", (~ok).sum(), "of", len(px), "points; skipped")
                continue
            from scipy.spatial import Delaunay
            idx = np.where(ok)[0]
            lifted = pts + nor * LIFT
            dl = Delaunay(px[idx])
            polyf = np.array(poly, np.float32)
            for simp in dl.simplices:
                ids = idx[simp]
                c2 = px[ids].mean(0)
                if carfit.cv2.pointPolygonTest(polyf, (float(c2[0]), float(c2[1])), False) < 0:
                    continue
                v = lifted[ids]
                if np.ptp(v, axis=0).max() > 0.45:
                    continue
                for mirror in ((False, True) if mirror_it else (False,)):
                    vv = v * np.array((1, 1, -1)) if mirror else v
                    vv = vv[::-1] if mirror else vv
                    out.append((COLOURS[kind], np.round(vv, 3).tolist()))
    return out


def main():
    name = sys.argv[1]
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
    ann = json.load(open(os.path.join(root, "tools", "cardecals", name + ".json")))
    car = carfit.Car(name)
    fitfile = os.path.join(root, "src", "carfit_data.py")
    ns = {}
    if os.path.exists(fitfile):
        exec(open(fitfile).read(), ns)
    fit = ns.get("FIT", {}).get(name)
    x = car.x0.copy()
    if fit:
        j = 0
        for i, k in enumerate(car.names):
            x[i] = fit[k]
        j = len(car.names)
        for k, ks in car.knots.items():
            for m in range(len(ks)):
                x[j + m] = fit[k][m][1]
            j += len(ks)
    ds = decals_for(car, x, ann["photos"])
    fit = car.fit_dict(x)
    fit["decals"] = ds
    data = ns.get("FIT", {})
    data[name] = fit
    with open(fitfile, "w") as fh:
        fh.write('"""Photo-fitted car overrides written by tools/carfit.py and tools/cardecal.py; carbody.spec() merges them last."""\nFIT = ' +
                 json.dumps(data, sort_keys=True).replace("null", "None") + "\n")
    print(name, len(ds), "decal triangles")


if __name__ == "__main__":
    main()
