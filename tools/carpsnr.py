"""Fit a lofted car's body and the cameras to photos with PSNR of high-passed images at 100 px width.

Both the photo and the render are reduced to the car (background flattened to the car's mean), downscaled to 100 px wide, high-passed
(image minus its blur) and z-scored; PSNR of the two over the union of the car regions is the score.  Only the body shape moves; the face
polygons and window pillars already in src/carfit_data.py are kept.
    python tools/carpsnr.py "Fiat Stilo" stilo_f stilo_r --ref ref --json cams.json [--out src/carfit_data.py] [--viz prefix]
"""
import argparse, json, math, os, sys
import cv2, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import carfit, carbody, carssim, vehicles as V  # noqa: E402

W100 = 100
SIGMA = 3.0


def hp_image(gray, mask):
    h = max(2, int(round(W100 * gray.shape[0] / gray.shape[1])))
    g = cv2.resize(gray.astype(np.float32), (W100, h), interpolation=cv2.INTER_AREA)
    m = cv2.resize(mask.astype(np.float32), (W100, h), interpolation=cv2.INTER_AREA)
    mean = (g * m).sum() / max(m.sum(), 1e-6)
    g = g * m + mean * (1 - m)                                   # the car on a flat ground
    return g - cv2.GaussianBlur(g, (0, 0), SIGMA), m


def psnr_score(photo_gray, photo_mask, model_gray, model_mask):
    a, ma = hp_image(photo_gray, photo_mask)
    b, mb = hp_image(model_gray, model_mask)
    u = (ma > .3) | (mb > .3)
    if u.sum() < 50:
        return 0.0
    s = a[u].std() + 1e-6
    a, b = a / s, b / s
    mse = ((a - b)[u] ** 2).mean()
    return float(10 * math.log10(16.0 / max(mse, 1e-9)))          # peak = 4 sigma


class Tgt:
    def __init__(self, ref, name, cam):
        self.t = carssim.Target(ref, name, cam)
        ph = self.t.ph
        self.pg = cv2.cvtColor(cv2.imread(os.path.join(ref, name + ".jpg")), cv2.COLOR_BGR2GRAY)
        self.pg = cv2.resize(self.pg, (ph.w, ph.h), interpolation=cv2.INTER_AREA).astype(np.float32)
        self.cam = np.array(cam)

    def psnr(self, car, x, kind, cam=None):
        ph = self.t.ph
        im, m = carssim.render_gray(car, x, self.cam if cam is None else cam, ph.w, ph.h, kind)
        iou = (m & ph.mask).sum() / max((m | ph.mask).sum(), 1)
        return psnr_score(self.pg, ph.mask, im, m) - 12.0 * (1 - iou)      # the overlap term stops the car shrinking to match a flat background


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("car"); ap.add_argument("photos", nargs="+"); ap.add_argument("--ref", default="ref"); ap.add_argument("--json")
    ap.add_argument("--iters", type=int, default=10); ap.add_argument("--out"); ap.add_argument("--viz"); ap.add_argument("--cycles", type=int, default=2)
    a = ap.parse_args()
    car = carfit.Car(a.car); kind = V.IDS.index(a.car)
    cams = json.load(open(a.json))
    tg = [Tgt(a.ref, p, cams[p]) for p in a.photos]
    keep = {}
    if os.path.exists(a.out or ""):
        ns = {}; exec(open(a.out).read(), ns)
        keep = {k: v for k, v in ns.get("FIT", {}).get(a.car, {}).items() if k in ("fpoly", "rpoly", "pil")}
    orig = car.fit_dict
    car.fit_dict = lambda x_: dict(orig(x_), **keep)
    for t in tg:                                                # cut-outs seeded by the camera-matched model: glass and wheels are inside
        for _ in range(2):
            carfit.refine_mask(t.t.ph, car.render(car.x0, t.cam, t.t.ph.w, t.t.ph.h), a.ref, t.t.ph.name)
    x = car.x0.copy()
    start = [t.psnr(car, x, kind) for t in tg]
    print("start PSNR", [round(v, 2) for v in start])
    CL, CH = carfit.CAM_LO, carfit.CAM_HI
    for cyc in range(a.cycles):
        def fshape(y):
            return -np.mean([t.psnr(car, y, kind) for t in tg]) + .06 * (((y - car.x0) / car.sc) ** 2).mean()
        x, v = carfit.pattern_search(fshape, x, car.lo, car.hi, car.sc * .5, a.iters)
        for t in tg:
            lo, hi = CL.copy(), CH.copy(); lo[0], hi[0] = t.cam[0] - .15, t.cam[0] + .15
            lo[1:], hi[1:] = np.maximum(CL[1:], t.cam[1:] - [.1, .05, .12, .12, .05, .05]), np.minimum(CH[1:], t.cam[1:] + [.1, .05, .12, .12, .05, .05])
            t.cam, _ = carfit.pattern_search(lambda c: -t.psnr(car, x, kind, c), t.cam, lo, hi, carfit.CAM_STEP, 8)
        print("cycle", cyc, [round(t.psnr(car, x, kind), 2) for t in tg], flush=True)
    end = [t.psnr(car, x, kind) for t in tg]
    print("end PSNR", [round(v, 2) for v in end])
    json.dump({p: t.cam.tolist() for p, t in zip(a.photos, tg)}, open((a.viz or "carpsnr") + "_cams.json", "w"))
    fit = car.fit_dict(x)
    if a.out:
        ns = {}
        if os.path.exists(a.out):
            exec(open(a.out).read(), ns)
        data = ns.get("FIT", {}); data[a.car] = fit
        open(a.out, "w").write('"""Photo-fitted car overrides written by tools/carssim.py / carpsnr.py; carbody.spec() merges them last."""\nFIT = ' + json.dumps(data, sort_keys=True).replace("null", "None") + "\n")
    if a.viz:
        rows = []
        for t, nm in zip(tg, a.photos):
            ph = t.t.ph
            im, m = carssim.render_gray(car, x, t.cam, ph.w, ph.h, kind)
            A, ma = hp_image(t.pg, ph.mask); B, mb = hp_image(im, m)
            u = (ma > .3) | (mb > .3); s = A[u].std()
            err = ((A - B) / s) ** 2
            tile = lambda z: cv2.cvtColor(cv2.resize(np.clip(128 + 60 * z, 0, 255).astype(np.uint8), None, fx=5, fy=5, interpolation=cv2.INTER_NEAREST), cv2.COLOR_GRAY2BGR)
            e = cv2.applyColorMap(np.clip(err / 8 * 255, 0, 255).astype(np.uint8), cv2.COLORMAP_INFERNO)
            e[~u] = (40, 40, 40)
            rows.append(np.hstack((tile(A / s), tile(B / s), cv2.resize(e, None, fx=5, fy=5, interpolation=cv2.INTER_NEAREST))))
        cv2.imwrite(a.viz + "_hp.png", np.vstack(rows))


if __name__ == "__main__":
    main()
