"""Fit a lofted car body (src/carbody.py) to free Wikipedia photos of the real model.

    python tools/carfit.py "Fiat Stilo" stilo_f:az0 stilo_r:az1 ... [--out src/carfit_data.py]

Each photo is given as <name>:<starting azimuth in degrees (0 = seen from the front, 90 = from the left side, 180 = from the rear)>.
Photos live in <refdir>/<name>.jpg with a cut-out <refdir>/<name>_mask.png (white car on black).  The fit solves one pinhole camera per photo
and ONE shared body: profile knots (fc fr1 fr0 fd dn dc dd dt), shoulder line, plan width, roof width, size offsets, so that the model's silhouette and
its window / pillar edges land on the photo.  The result is a FIT entry that carbody.spec() merges last; nothing else in the game changes.
Needs opencv-python-headless (cloud only, not a game dependency).  Run: python tools/carfit.py --help
"""
import argparse
import json
import math
import os
import sys
from unittest.mock import MagicMock

import cv2
import numpy as np

for _m in ("pyray", "raylib", "_raylib_cffi"):
    sys.modules.setdefault(_m, MagicMock())
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
import carbody  # noqa: E402
import vehicles as V  # noqa: E402

WW = 320                                           # working width of every photo (pixels)


class Photo:
    def __init__(self, ref, name, az0):
        im = cv2.imread(os.path.join(ref, name + ".jpg"))
        m = cv2.imread(os.path.join(ref, name + "_mask.png"), 0)
        h, w = m.shape
        self.w, self.h = WW, int(round(WW * h / w))
        self.img = cv2.resize(im, (self.w, self.h), interpolation=cv2.INTER_AREA)
        self.name = name
        self.az0 = math.radians(az0)
        self.set_mask(cv2.resize(m, (self.w, self.h), interpolation=cv2.INTER_AREA) > 127)
        g = cv2.cvtColor(self.img, cv2.COLOR_BGR2GRAY)
        g = cv2.GaussianBlur(g, (0, 0), 1.2)
        gx, gy = cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1)
        self.grad = np.hypot(gx, gy) / 255.0
        med = float(np.median(g))
        ed = cv2.Canny(g, max(10, .66 * med * .5), max(30, 1.33 * med * .8))
        self.ed = ed
        self.set_mask(self.mask)

    def set_mask(self, mask):
        self.mask = mask
        near = cv2.dilate(self.mask.astype(np.uint8), np.ones((7, 7), np.uint8)).astype(bool)
        self.canny = (self.ed > 0) & near if hasattr(self, "ed") else None
        if self.canny is not None:
            self.dte = np.minimum(cv2.distanceTransform((~self.canny).astype(np.uint8), cv2.DIST_L2, 3), 14.0)
        ys, xs = np.nonzero(self.mask)
        self.box = (xs.min(), ys.min(), xs.max(), ys.max())
        edge = self.mask & ~cv2.erode(self.mask.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
        self.edge = edge
        self.dt_edge = cv2.distanceTransform((~edge).astype(np.uint8), cv2.DIST_L2, 3)
        # the lowest part of a cut-out is tyres, shadow and ground: trust it less
        rows = np.arange(self.h)[:, None] * np.ones((1, self.w))
        low = (rows - self.box[1]) / max(1, self.box[3] - self.box[1])
        self.weight = np.where(low > 0.8, 0.25, 1.0)
        self.eys, self.exs = np.nonzero(edge)
        self.ew = self.weight[self.eys, self.exs]


def look_at(az, el, roll, D):
    d = np.array((math.cos(el) * math.cos(az), math.sin(el), math.cos(el) * math.sin(az)))
    fwd = -d
    right = np.cross(fwd, (0, 1, 0))
    right /= np.linalg.norm(right)
    up = np.cross(right, fwd)
    c, s = math.cos(roll), math.sin(roll)
    return d * D, fwd, right * c + up * s, up * c - right * s


def project(pts, cam, w, h):
    az, el, roll, lD, lf, du, dv = cam
    pos, fwd, right, up = look_at(az, el, roll, math.exp(lD))
    v = pts - pos
    z = v @ fwd
    f = w * math.exp(lf)
    return np.stack((f * (v @ right) / z + w / 2 + du * w, h / 2 - f * (v @ up) / z + dv * h), axis=1)


class Car:
    """One car with the parameters the fit is allowed to move."""

    # key, start offset is taken from the current spec, (lo, hi) is the allowed change, scale is the prior's width (regulariser)
    SHAPE = (("fc", .05, .04), ("fr1", .05, .04), ("fr0", .05, .04), ("fd", .03, .03), ("dn", .08, .06), ("dc", .08, .06), ("dd", .10, .08),
             ("dt", .08, .06), ("tw", .12, .08), ("rnd", .4, .3), ("nrF", .10, .08), ("nrR", .08, .06), ("hood", .06, .04),
             ("dW", .08, .05), ("dB", .08, .05), ("dR", .10, .06))
    KNOT = (("bl", (.05, .30, .55, .80, .95), .08, .06), ("wd", (0.0, .10, .50, .90, 1.0), .12, .08), ("twk", (.30, .60, .90), .10, .07))

    def __init__(self, name):
        self.name = name
        self.kind = V.IDS.index(name)
        carbody.FIT.pop(name, None)
        carbody._CACHE.pop(name, None)
        self.base = dict(carbody.spec(name, V.DIMS[self.kind][0]))
        for k in ("dW", "dB", "dR", "hood"):
            self.base.setdefault(k, 0.0)
        self.names = [k for k, _, _ in self.SHAPE]
        self.lims = {k: (a, b) for k, a, b in self.SHAPE}
        self.knots = {k: ks for k, ks, _, _ in self.KNOT}
        self.klim = {k: (a, b) for k, _, a, b in self.KNOT}
        self.x0 = np.array([self.base.get(k, 0.0) for k in self.names] + [0.0] * sum(len(ks) for _, ks, _, _ in self.KNOT))
        self.lo = np.array([self.base.get(k, 0.0) - self.lims[k][0] for k in self.names] +
                           [-self.klim[k][0] for k, ks, _, _ in self.KNOT for _ in ks])
        self.hi = np.array([self.base.get(k, 0.0) + self.lims[k][0] for k in self.names] +
                           [self.klim[k][0] for k, ks, _, _ in self.KNOT for _ in ks])
        self.sc = np.array([self.lims[k][1] for k in self.names] + [self.klim[k][1] for k, ks, _, _ in self.KNOT for _ in ks])
        for i, k in enumerate(self.names):                       # plan rounding and tail leans stay in their natural range
            if k in ("rnd", "nrF", "nrR", "tw"):
                self.lo[i], self.hi[i] = max(0.0, self.lo[i]), min(1.0, self.hi[i])

    def fit_dict(self, x):
        d = {k: round(float(x[i]), 4) for i, k in enumerate(self.names)}
        j = len(self.names)
        for k, ks in self.knots.items():
            d[k] = [(f, round(float(v), 4)) for f, v in zip(ks, x[j:j + len(ks)])]
            j += len(ks)
        return d

    def stations(self, x):
        carbody.FIT[self.name] = self.fit_dict(x)
        carbody._CACHE.pop(self.name, None)
        L, W, _, belt, roof = carbody.render_dims(self.name, V.DIMS[self.kind])
        lay = carbody.layout(self.name, L)
        st = carbody.stations(self.name, L, W, belt, roof, lay["tr"])
        return st, (L, W, belt, roof, lay)

    def polys(self, x):
        """3-D quads of the body and the point clouds of the wheels (car frame: x forward, y up, z side)."""
        st, (L, W, belt, roof, lay) = self.stations(x)
        P = st["P"]
        quads = np.stack((P[:-1, :-1], P[:-1, 1:], P[1:, 1:], P[1:, :-1]), axis=2).reshape(-1, 4, 3)
        caps = np.stack((P[0], P[-1]))
        tr = lay["tr"] or .3
        wheels = []
        th = np.linspace(0, 2 * math.pi, 20, endpoint=False)
        track = carbody.wheel_track(W, .7 * tr * .5 * 2)
        for ax in (lay["ax_f"], lay["ax_r"]):
            for sd in (-1, 1):
                for dz in (-.12, .12):
                    wheels.append(np.stack((ax + tr * np.cos(th), tr + tr * np.sin(th), np.full_like(th, sd * track + dz)), axis=1))
        return quads, caps, wheels, roof, L

    def curves(self, x):
        """Feature polylines of the body in the car frame with the direction they face: [(points (n, 3), normal)]."""
        st, (L, W, belt, roof, lay) = self.stations(x)
        P, F, s = st["P"], st["F"], st["s"]
        fc, fr1, fr0, fd = s["fc"], s["fr1"], s["fr0"], s["fd"]
        idx = lambda f: int(np.argmin(abs(F - f)))
        out = []
        for sd, ks, sg in ((-1, range(0, 6), -1), (1, range(11, 5, -1), 1)):
            nrm = np.array((0, 0, sg))
            out.append((P[:, ks[2]], nrm))                                             # shoulder line
            for a, b in s["wins"]:
                ia, ib = idx(a), idx(b)
                if ib - ia < 2:
                    continue
                out.append((np.concatenate((P[ia:ib + 1, ks[2]], P[ia:ib + 1, ks[3]][::-1], P[ia:ia + 1, ks[2]])), nrm))
            tp = P[:, ks[4]]
            i0, i1, i2, i3 = idx(fc), idx(fr1), idx(fr0), idx(fd)
            out.append((tp[i0:i1 + 1], nrm))                                           # A pillar edge
        for i, nrm in ((idx(fc), (1, .6, 0)), (idx(fr1), (1, .6, 0)), (idx(fr0), (-1, .5, 0)), (idx(fd), (-1, .3, 0))):
            out.append((P[i, 4:8], np.array(nrm, float)))                             # windshield base / top, rear glass top / base
        tr = lay["tr"] or .3
        track = carbody.wheel_track(W, .7 * tr)
        th = np.linspace(0, math.pi, 17)
        for ax in (lay["ax_f"], lay["ax_r"]):
            for sg in (-1, 1):
                out.append((np.stack((ax + (tr + .045) * np.cos(th), tr + (tr + .045) * np.sin(th), np.full_like(th, sg * (W / 2 - .01))), axis=1), np.array((0, 0, sg))))
        return out

    def render(self, x, cam, w, h):
        quads, caps, wheels, roof, L = self.polys(x)
        tgt = np.array((0.0, roof * .45, 0.0))
        m = np.zeros((h, w), np.uint8)
        pq = project(quads.reshape(-1, 3) - tgt, cam, w, h).reshape(-1, 4, 2)
        for q in np.round(pq).astype(np.int32):
            cv2.fillConvexPoly(m, q, 1)
        for c in caps:
            cv2.fillPoly(m, [np.round(project(c - tgt, cam, w, h)).astype(np.int32)], 1)
        for wp in wheels:
            hull = cv2.convexHull(np.round(project(wp - tgt, cam, w, h)).astype(np.int32))
            cv2.fillPoly(m, [hull], 1)
        return m.astype(bool)


def refine_mask(photo, m, ref, name):
    """Re-cut the photo with grabCut seeded from the model silhouette: its core is certainly car (so glass counts), a band round it is
    undecided, the rest is background.  Keeps the previous cut-out where the model has no opinion."""
    big = cv2.resize(cv2.imread(os.path.join(ref, name + ".jpg")), (photo.w * 2, photo.h * 2))
    mm = cv2.resize(m.astype(np.uint8), (photo.w * 2, photo.h * 2), interpolation=cv2.INTER_NEAREST)
    k = lambda r: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))
    gc = np.full(mm.shape, cv2.GC_BGD, np.uint8)
    gc[cv2.dilate(mm, k(22)) > 0] = cv2.GC_PR_BGD
    gc[cv2.dilate(mm, k(8)) > 0] = cv2.GC_PR_FGD
    gc[cv2.erode(mm, k(14)) > 0] = cv2.GC_FGD
    bg, fg = np.zeros((1, 65)), np.zeros((1, 65))
    cv2.grabCut(big, gc, None, bg, fg, 5, cv2.GC_INIT_WITH_MASK)
    out = ((gc == 1) | (gc == 3)).astype(np.uint8)
    out = cv2.morphologyEx(out, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(out)
    if n > 1:
        out = (lab == 1 + np.argmax(st[1:, 4])).astype(np.uint8)
    cnt, _ = cv2.findContours(out, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    out = np.zeros_like(out)
    cv2.drawContours(out, cnt, -1, 1, -1)
    photo.set_mask(cv2.resize(out, (photo.w, photo.h), interpolation=cv2.INTER_NEAREST) > 0)


def silhouette_loss(photo, m):
    inter = (m & photo.mask).sum()
    union = (m | photo.mask).sum()
    if m.sum() < 50:
        return 3.0
    edge = m & ~cv2.erode(m.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
    dm = cv2.distanceTransform((~edge).astype(np.uint8), cv2.DIST_L2, 3)
    d1 = (dm[photo.eys, photo.exs] * photo.ew).sum() / photo.ew.sum()              # photo outline -> model
    ys, xs = np.nonzero(edge)
    wgt = photo.weight[ys, xs]
    d2 = (photo.dt_edge[ys, xs] * wgt).sum() / max(wgt.sum(), 1e-6)                # model outline -> photo
    return 2.0 * (1 - inter / union) + 0.5 * (d1 + d2) / (0.02 * photo.w)


def curve_loss(car, photo, cam, x):
    """Mean truncated distance (normalised, 0..1) from the visible model feature lines to the photo's edges."""
    _, _, _, roof, L = car.polys(x)
    tgt = np.array((0.0, roof * .45, 0.0))
    pos = look_at(cam[0], cam[1], cam[2], math.exp(cam[3]))[0]
    tot, n = 0.0, 0
    for pts, nrm in car.curves(x):
        mid = pts.mean(0) - tgt
        if (pos - mid) @ np.asarray(nrm, float) < .15 * np.linalg.norm(pos - mid):
            continue
        q = project(pts - tgt, cam, photo.w, photo.h)
        xs, ys = np.round(q[:, 0]).astype(int), np.round(q[:, 1]).astype(int)
        ok = (xs >= 0) & (xs < photo.w) & (ys >= 0) & (ys < photo.h)
        if ok.sum() < 2:
            tot += len(pts) * 1.0
            n += len(pts)
            continue
        d = photo.dte[ys[ok], xs[ok]] / 14.0
        tot += d.sum() + (~ok).sum()
        n += len(pts)
    return tot / max(n, 1)


CAMN = ("az", "el", "roll", "lD", "lf", "du", "dv")
CAM_LO = np.array([-9, math.radians(-2), math.radians(-4), math.log(2.5), math.log(.8), -.25, -.25])
CAM_HI = np.array([9, math.radians(22), math.radians(4), math.log(14), math.log(5), .25, .25])
CAM_STEP = np.array([.08, .03, .01, .08, .08, .02, .02])


def pattern_search(f, x, lo, hi, step, iters=14, shrink=.6):
    best = f(x)
    step = step.copy()
    for it in range(iters):
        moved = False
        for i in np.random.permutation(len(x)):
            for sgn in (1, -1):
                y = x.copy()
                y[i] = np.clip(y[i] + sgn * step[i], lo[i], hi[i])
                if y[i] == x[i]:
                    continue
                v = f(y)
                if v < best - 1e-7:
                    best, x, moved = v, y, True
                    break
        if not moved:
            step *= shrink
    return x, best


def fit_cameras(car, photos, x):
    cams = []
    for ph in photos:
        best = (9e9, None)
        cx, cy = (ph.box[0] + ph.box[2]) / 2 / ph.w - .5, (ph.box[1] + ph.box[3]) / 2 / ph.h - .5
        for az in np.concatenate((np.radians(np.arange(-40, 41, 10)) + ph.az0, np.radians(np.arange(-40, 41, 10)) - ph.az0)):
            for el in (.05, .15, .25):
                for lf in (math.log(1.0), math.log(1.8), math.log(3.2)):
                    for lD in (math.log(4), math.log(6), math.log(9), math.log(14)):
                        cam = np.array((az, el, 0, lD, lf, cx, cy))
                        v = silhouette_loss(ph, car.render(x, cam, ph.w, ph.h))
                        if v < best[0]:
                            best = (v, cam)
        ph.lo, ph.hi = CAM_LO.copy(), CAM_HI.copy()
        ph.lo[0], ph.hi[0] = best[1][0] - .6, best[1][0] + .6
        cam, v = pattern_search(lambda c: silhouette_loss(ph, car.render(x, c, ph.w, ph.h)), best[1], ph.lo, ph.hi, CAM_STEP * 2, 40)
        cams.append(cam)
    return cams


def total_loss(car, photos, cams, x, lam=.15, mu=1.0):
    v = sum(silhouette_loss(ph, car.render(x, c, ph.w, ph.h)) + mu * curve_loss(car, ph, c, x) for ph, c in zip(photos, cams)) / len(photos)
    prior = (((x - car.x0) / car.sc) ** 2).mean()
    return v + lam * prior


def overlay(car, photo, cam, x, path, scale=2):
    m = car.render(x, cam, photo.w * scale, photo.h * scale) if False else car.render(x, cam, photo.w, photo.h)
    im = cv2.resize(photo.img, (photo.w * scale, photo.h * scale))
    mm = cv2.resize(m.astype(np.uint8), (photo.w * scale, photo.h * scale), interpolation=cv2.INTER_NEAREST).astype(bool)
    pm = cv2.resize(photo.mask.astype(np.uint8), (photo.w * scale, photo.h * scale), interpolation=cv2.INTER_NEAREST).astype(bool)
    out = im.copy()
    out[mm & ~pm] = (out[mm & ~pm] * .5 + np.array((255, 80, 0)) * .5)       # model outside the photo: blue-ish (BGR)
    out[pm & ~mm] = (out[pm & ~mm] * .5 + np.array((0, 0, 255)) * .5)        # photo outside the model: red
    e = mm & ~cv2.erode(mm.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
    out[e] = (0, 255, 255)
    _, _, _, roof, _ = car.polys(x)
    tgt = np.array((0.0, roof * .45, 0.0))
    pos = look_at(cam[0], cam[1], cam[2], math.exp(cam[3]))[0]
    for pts, nrm in car.curves(x):
        mid = pts.mean(0) - tgt
        if (pos - mid) @ np.asarray(nrm, float) < .15 * np.linalg.norm(pos - mid):
            continue
        q = project(pts - tgt, cam, photo.w * scale, photo.h * scale)
        cv2.polylines(out, [np.round(q).astype(np.int32)], False, (255, 0, 255), 1, cv2.LINE_AA)
    cv2.imwrite(path, out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("car")
    ap.add_argument("photos", nargs="+", help="name:azimuth")
    ap.add_argument("--ref", default="ref")
    ap.add_argument("--out", default=None)
    ap.add_argument("--cycles", type=int, default=3)
    ap.add_argument("--viz", default=None)
    a = ap.parse_args()
    car = Car(a.car)
    photos = [Photo(a.ref, p.split(":")[0], float(p.split(":")[1])) for p in a.photos]
    x = car.x0.copy()
    np.random.seed(1)
    cams = fit_cameras(car, photos, x)
    for rnd in range(2):                              # cut-outs seeded by the model: glass and wheels are inside, ground is out
        for ph, c in zip(photos, cams):
            refine_mask(ph, car.render(x, c, ph.w, ph.h), a.ref, ph.name)
        cams = fit_cameras(car, photos, x)
    print("camera start loss", [round(silhouette_loss(p, car.render(x, c, p.w, p.h)), 3) for p, c in zip(photos, cams)])
    step = car.sc * .5
    for cyc in range(a.cycles):
        x, v = pattern_search(lambda y: total_loss(car, photos, cams, y), x, car.lo, car.hi, step, 10)
        for i, ph in enumerate(photos):
            cams[i], _ = pattern_search(lambda c: silhouette_loss(ph, car.render(x, c, ph.w, ph.h)) + curve_loss(car, ph, c, x), cams[i], ph.lo, ph.hi, CAM_STEP, 12)
        print("cycle", cyc, "loss", round(v, 4), flush=True)
    for i, (ph, c) in enumerate(zip(photos, cams)):
        print(a.photos[i], "silhouette loss", round(silhouette_loss(ph, car.render(x, c, ph.w, ph.h)), 3), "cam", np.round(c, 3).tolist())
        if a.viz:
            overlay(car, ph, c, x, f"{a.viz}_{i}.png")
    fit = car.fit_dict(x)
    print(json.dumps(fit))
    if a.viz:
        json.dump({"photos": [p.split(":")[0] for p in a.photos], "cams": [c.tolist() for c in cams]}, open(a.viz + "_cams.json", "w"))
    if a.out:
        data = {}
        if os.path.exists(a.out):
            ns = {}
            exec(open(a.out).read(), ns)
            data = ns.get("FIT", {})
        data[a.car] = fit
        with open(a.out, "w") as fh:
            fh.write('"""Photo-fitted car overrides written by tools/carfit.py; carbody.spec() merges them last."""\nFIT = ' + json.dumps(data, indent=1, sort_keys=True).replace("null", "None") + "\n")


if __name__ == "__main__":
    main()
