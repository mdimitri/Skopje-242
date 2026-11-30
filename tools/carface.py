"""Turn traced photo polygons of a car's front / rear face into (z, y) metre outlines on the face plane (what carbody's fpoly / rpoly take).

    python tools/carface.py "Fiat Stilo" tools/carfaces/fiat_stilo.json      ->  prints the fpoly / rpoly lists
Annotation: {"photo": "<ref dir>/stilo_f.jpg", "cam": [...], "end": 1, "polys": [[kind, [[x, y] ...(800 px wide)], central?], ...]}  (one per photo)
"""
import json, math, os, sys
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import carfit, carbody, vehicles as V  # noqa: E402


def face_points(name, ann):
    k = V.IDS.index(name)
    L, W, _, belt, roof = carbody.render_dims(name, V.DIMS[k])
    s = carbody.spec(name, L)
    img = cv2.imread(ann["photo"]); H = int(round(800 * img.shape[0] / img.shape[1]))
    cam = np.array(ann["cam"]); end = ann["end"]
    tgt = np.array((0, roof * .45, 0))
    pos, fwd, right, up = carfit.look_at(cam[0], cam[1], cam[2], math.exp(cam[3]))
    f = 800 * math.exp(cam[4])
    nose = belt - s["dn"] if end > 0 else belt + s["dd"] - s["dt"]
    rake = s["nrF"] if end > 0 else s["nrR"]; sill = s["gc"]
    out = []
    for kind, px, *central in ann["polys"]:
        pts = []
        for u, v in px:
            d = fwd + ((u - 400 - cam[5] * 800) / f) * right - ((v - H / 2 - cam[6] * H) / f) * up
            o = tgt + pos
            t = 3.0
            for _ in range(40):                                  # intersect with the leaning face plane x = end*(L/2 - rake*clip(..))
                p = o + t * d
                xf = end * (L / 2 - rake * np.clip((p[1] - sill - .2) / max(.1, nose - sill - .2), 0, 1))
                t += (xf - p[0]) / d[0]
            p = o + t * d
            pts.append((round(float(p[2]), 3), round(float(p[1]), 3)))
        out.append([kind, pts] + central)
    return out


if __name__ == "__main__":
    name = sys.argv[1]
    for ann in json.load(open(sys.argv[2])):
        print(("fpoly" if ann["end"] > 0 else "rpoly"), json.dumps(face_points(name, ann)))
