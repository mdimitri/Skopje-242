"""Guide a lofted car's shape by SSIM against photos: render the game's own mesh at each photo's camera, compare luminance structure on the
car's pixels (SSIM) plus silhouette and feature-line terms, and pattern-search the body parameters.

    python tools/carssim.py "Fiat Stilo" stilo_f:cam.json ... --ref <photo dir> --out src/carfit_data.py
"""
import argparse, json, math, os, sys
import cv2, numpy as np
from skimage.metrics import structural_similarity
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import carfit, carbody, gl3d, vehicles as V  # noqa: E402


class Target:
    def __init__(self, ref, name, cam):
        self.ph = carfit.Photo(ref, name, 0)
        self.cam = np.array(cam)
        g = cv2.cvtColor(self.ph.img, cv2.COLOR_BGR2GRAY).astype(np.float32)
        self.gray = cv2.GaussianBlur(g, (0, 0), 1.0)


def render_gray(car, x, cam, w, h, kind):
    a = gl3d.car_arrays(kind, 2)
    p = np.asarray(a[0], float).reshape(-1, 3)
    col = np.asarray(a[-1])[:, :3].astype(float).reshape(-1, 3, 3).mean(1) @ np.array((.114, .587, .299))
    _, _, _, roof, _ = car.polys(x)
    tgt = np.array((0.0, roof * .45, 0.0))
    q = carfit.project(p - tgt, cam, w, h).reshape(-1, 3, 2)
    pos, fwd, _, _ = carfit.look_at(cam[0], cam[1], cam[2], math.exp(cam[3]))
    z = ((p - tgt - pos) @ fwd).reshape(-1, 3).mean(1)
    im = np.zeros((h, w), np.float32)
    m = np.zeros((h, w), np.uint8)
    for i in np.argsort(-z):
        t = np.round(q[i] * 4).astype(np.int32)
        cv2.fillConvexPoly(im, t, float(col[i]), cv2.LINE_8, 2)
        cv2.fillConvexPoly(m, t, 1, cv2.LINE_8, 2)
    return cv2.GaussianBlur(im, (0, 0), 1.0), m.astype(bool)


def score(car, x, tg, kind):
    im, m = render_gray(car, x, tg.cam, tg.ph.w, tg.ph.h, kind)
    both = m & tg.ph.mask
    if both.sum() < 200:
        return 2.0
    ys, xs = np.nonzero(both)
    sl = (slice(ys.min(), ys.max() + 1), slice(xs.min(), xs.max() + 1))
    g = lambda z: np.hypot(cv2.Sobel(cv2.GaussianBlur(z, (0, 0), 1.5), cv2.CV_32F, 1, 0), cv2.Sobel(cv2.GaussianBlur(z, (0, 0), 1.5), cv2.CV_32F, 0, 1))
    a, b = g(tg.gray)[sl], g(im)[sl]
    mm = both[sl]
    a, b = (z / (np.percentile(z[mm], 95) + 1e-6) for z in (a, b))
    a, b = (cv2.resize(z, None, fx=.5, fy=.5) for z in (a, b))
    _, S = structural_similarity(a, b, win_size=7, full=True, data_range=1.5)
    mk = cv2.resize(mm.astype(np.uint8), (S.shape[1], S.shape[0])) > 0
    ss = S[mk].mean()
    return (1 - ss), carfit.silhouette_loss(tg.ph, m), carfit.curve_loss(car, tg.ph, tg.cam, x)


def total(car, x, tgs, kind, x0, sc, lam=.1):
    s = [score(car, x, t, kind) for t in tgs]
    if any(not isinstance(v, tuple) for v in s):
        return 9.0
    ssim = np.mean([v[0] for v in s]); sil = np.mean([v[1] for v in s]); cur = np.mean([v[2] for v in s])
    return 6.0 * ssim + .35 * sil + .5 * cur + lam * (((x - x0) / sc) ** 2).mean()


FACE0 = dict(lamp_in=.37, lamp_out=.80, lamp_lo=.60, lamp_hi=.77, grille_w=.38, grille_lo=.60, grille_hi=.75, plate_lo=.44, plate_hi=.57,
             intake_w=.52, intake_lo=.29, intake_hi=.40, fog_in=.58, fog_out=.80, fog_lo=.30, fog_hi=.42,
             tail_in=.52, tail_out=.80, tail_lo=.74, tail_hi=1.00, rplate_lo=.62, rplate_hi=.74, pil0=49., pil1=84.)


def shrink(pts, k=.72):
    c = np.mean(pts, axis=0)
    return [[round(float(c[0] + (p[0] - c[0]) * k), 3), round(float(c[1] + (p[1] - c[1]) * k), 3)] for p in pts]


def face_dict(q):
    lamp = [[q["lamp_in"], q["lamp_lo"]], [q["lamp_out"], q["lamp_lo"] + .06], [q["lamp_out"] + .03, q["lamp_hi"]], [q["lamp_in"] + .09, q["lamp_hi"] - .005]]
    tail = [[q["tail_in"], q["tail_lo"]], [q["tail_out"], q["tail_lo"] + .02], [q["tail_out"] + .02, q["tail_hi"]], [q["tail_in"] + .08, q["tail_hi"] - .02]]
    g = q["grille_w"]
    f = [["lamp", lamp], ["lampx", shrink(lamp)],
         ["grille", [[-g, q["grille_lo"]], [g, q["grille_lo"]], [g + .02, q["grille_hi"]], [-g - .02, q["grille_hi"]]], 1],
         ["plate", [[-.26, q["plate_lo"]], [.26, q["plate_lo"]], [.26, q["plate_hi"]], [-.26, q["plate_hi"]]], 1],
         ["dark", [[-q["intake_w"], q["intake_lo"]], [q["intake_w"], q["intake_lo"]], [q["intake_w"] - .06, q["intake_hi"]], [-q["intake_w"] + .06, q["intake_hi"]]], 1],
         ["dark", [[q["fog_in"], q["fog_lo"]], [q["fog_out"], q["fog_lo"] + .01], [q["fog_out"], q["fog_hi"]], [q["fog_in"], q["fog_hi"]]]]]
    r = [["tail", tail], ["tailx", shrink(tail, .6)],
         ["plate", [[-.26, q["rplate_lo"]], [.26, q["rplate_lo"]], [.26, q["rplate_hi"]], [-.26, q["rplate_hi"]]], 1]]
    return dict(fpoly=f, rpoly=r, pil=[round(q["pil0"], 1), round(q["pil1"], 1)])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("car"); ap.add_argument("photos", nargs="+"); ap.add_argument("--ref", default="ref")
    ap.add_argument("--iters", type=int, default=8); ap.add_argument("--out"); ap.add_argument("--json"); ap.add_argument("--viz")
    a = ap.parse_args()
    car = carfit.Car(a.car); kind = V.IDS.index(a.car)
    cams = json.load(open(a.json))
    tgs = [Target(a.ref, p, cams[p]) for p in a.photos]
    keys = list(FACE0)
    pil = carbody.WINDOW_PILLARS.get(a.car)
    q0 = dict(FACE0)
    if pil:
        q0["pil0"], q0["pil1"] = float(pil[0]), float(pil[-1])
    n = len(car.x0)
    x0 = np.concatenate((car.x0, [q0[k] for k in keys]))
    wid = np.array([4.0 if k.startswith("pil") else .08 for k in keys])
    lo = np.concatenate((car.lo, x0[n:] - 1.5 * wid)); hi = np.concatenate((car.hi, x0[n:] + 1.5 * wid))
    sc = np.concatenate((car.sc, wid))
    EX = [None]
    orig = car.fit_dict
    car.fit_dict = lambda x_: dict(orig(x_), **EX[0])

    def f(x):
        EX[0] = face_dict(dict(zip(keys, x[n:])))
        return total(car, x[:n], tgs, kind, x0[:n], sc[:n]) + .1 * (((x[n:] - x0[n:]) / sc[n:]) ** 2).mean()

    def report(x):
        EX[0] = face_dict(dict(zip(keys, x[n:])))
        return [round(float(v), 3) for t in tgs for v in score(car, x[:n], t, kind)]
    print("start", report(x0))
    np.random.seed(2)
    x, v = carfit.pattern_search(f, x0.copy(), lo, hi, sc * .6, a.iters)
    print("end", report(x), "total", round(v, 4))
    fit = car.fit_dict(x[:n])
    if a.out:
        ns = {}
        if os.path.exists(a.out):
            exec(open(a.out).read(), ns)
        data = ns.get("FIT", {}); data[a.car] = fit
        open(a.out, "w").write('"""Photo-fitted car overrides written by tools/carssim.py; carbody.spec() merges them last."""\nFIT = ' + json.dumps(data, sort_keys=True).replace("null", "None") + "\n")
    if a.viz:
        for t, nm in zip(tgs, a.photos):
            im, m = render_gray(car, x[:n], t.cam, t.ph.w, t.ph.h, kind)
            cv2.imwrite(f"{a.viz}_{nm}.png", np.clip(im, 0, 255).astype(np.uint8))


if __name__ == "__main__":
    main()
