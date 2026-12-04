"""Porta Macedonia (OSM way 239422349, wikidata Q3078453): triumphal arch with an open passage.

Reworked with single-sided properly wound vault/spandrel geometry, engaged classical pilasters,
molded archivolt & keystone, coffered vault ribs, stepped cornice, and sculpted relief friezes.
"""
import math

import numpy as np

WIKIDATA = "Q3078453"
H = 21.0                 # total height (real arch ~21 m)
PW = 5.4                 # passage width
SPRING, RISE = 6.8, 4.2  # springing height of the vault, rise of its elliptical crown
ORDER = 15.0             # top of the main order (cornice)
STONE = (234, 230, 220)
CREAM = (242, 238, 228)
RELIEF = (208, 200, 184)
DARK = (154, 146, 134)


def is_arch(tags):
    return tags.get("wikidata") == WIKIDATA


def arch_frame(ring, passages):
    """ring: [(x,y)] outer ring (game metres); passages: point lists of building_passage ways.
    The frame is aligned with the footprint edge closest to the passage direction."""
    r = np.asarray(ring, float)
    c = r.mean(0)
    ang = None
    for pts in passages:
        p = np.asarray(pts, float)
        if len(p) > 1 and np.hypot(*(p.mean(0) - c)) < 20:
            d = p[-1] - p[0]
            ang = math.atan2(d[1], d[0])
            break
    segs = [(math.hypot(*(r[(i + 1) % len(r)] - r[i])), math.atan2(*(r[(i + 1) % len(r)] - r[i])[::-1])) for i in range(len(r) - 1)]
    a = max(segs)[1] if ang is None else max(segs, key=lambda q: abs(math.cos(q[1] - ang)) + 0.01 * q[0])[1]
    A = np.array([math.cos(a), math.sin(a)])
    N = np.array([-A[1], A[0]])
    u, v = (r - c) @ N, (r - c) @ A
    cn, ca = (u.max() + u.min()) / 2, (v.max() + v.min()) / 2
    return {"c": c + N * cn + A * ca, "A": A, "N": N, "W": float(u.max() - u.min()), "D": float(v.max() - v.min()), "yaw": float(math.atan2(N[1], N[0]))}


def _pt(f, n, a):
    return f["c"] + f["N"] * n + f["A"] * a


def arch_piers(f):
    """The two solid piers as footprint rings (the opening between them stays free for collision)."""
    W, D = f["W"], f["D"]
    out = []
    for s in (-1, 1):
        n0, n1 = sorted((s * PW / 2, s * W / 2))
        out.append([tuple(_pt(f, n, a)) for n, a in ((n0, -D / 2), (n1, -D / 2), (n1, D / 2), (n0, D / 2))])
    return out


def arch_mesh(f, box, shade):
    W, D = f["W"], f["D"]
    P, U, C = [], [], []

    def quad(p, col, out_local):
        """Single-sided quad wound like build_world.box (cross product points inward), shaded by outward normal."""
        w = [(*_pt(f, n, a), y) for n, a, y in p]
        w = [(q[0], q[2], q[1]) for q in w]
        v1, v2 = np.subtract(w[1], w[0]), np.subtract(w[2], w[0])
        nn = np.cross(v1, v2)
        ln = np.linalg.norm(nn)
        if ln < 1e-9:
            return
        ow = _pt(f, out_local[0], out_local[1]) - f["c"]
        ov = np.array((ow[0], out_local[2], ow[1]), float)
        tris = ((0, 1, 2), (0, 2, 3)) if np.dot(nn, ov) < 0 else ((0, 2, 1), (0, 3, 2))
        n_out = (-nn / ln) if np.dot(nn, ov) < 0 else (nn / ln)
        sh = shade(n_out)
        col_s = (*[min(255, int(c * sh)) for c in col], 255)
        for tri in tris:
            for i in tri:
                P.append(w[i])
                U.append((0.0, 0.0))
                C.append(col_s)

    def bx(n0, n1, a0, a1, y0, y1, col):
        cn, ca = (n0 + n1) / 2, (a0 + a1) / 2
        c = _pt(f, cn, ca)
        p, u, c_ = box(c[0], c[1], n1 - n0, a1 - a0, y1 - y0, y0, col, f["yaw"])
        P.extend(p.tolist())
        U.extend(u.tolist())
        C.extend(c_.tolist())

    hw = PW / 2
    for s in (-1, 1):
        n0, n1 = sorted((s * hw, s * W / 2))
        bx(n0, n1, -D / 2, D / 2, -0.4, ORDER, STONE)
        # Stepped classical plinth base
        bx(n0 - (0.22 if s < 0 else 0.08), n1 + (0.22 if s > 0 else 0.08), -D / 2 - 0.22, D / 2 + 0.22, -0.4, 0.85, RELIEF)
        bx(n0 - (0.14 if s < 0 else 0.04), n1 + (0.14 if s > 0 else 0.04), -D / 2 - 0.14, D / 2 + 0.14, 0.85, 1.5, STONE)
        # Engaged classical pilasters framing each pier on both front & back faces
        for sa in (-1, 1):
            a_f = sa * (D / 2)
            a0_, a1_ = sorted((a_f, a_f + sa * 0.32))
            for pn_p in (n0 + 0.55, n1 - 0.55):
                bx(pn_p - 0.36, pn_p + 0.36, a0_, a1_, 1.5, 13.8, CREAM)
                bx(pn_p - 0.48, pn_p + 0.48, min(a0_, a_f + sa * 0.42), max(a1_, a_f + sa * 0.42), 13.8, 14.5, RELIEF)
            # Sculpted relief panel & circular medallion between the pilasters
            pn = (n0 + n1) / 2
            pwid = max(0.8, (n1 - n0) - 2.3)
            r0_, r1_ = sorted((a_f, a_f + sa * 0.14))
            bx(pn - pwid / 2, pn + pwid / 2, r0_, r1_, 2.4, 9.2, RELIEF)
            bx(pn - pwid / 2 + 0.35, pn + pwid / 2 - 0.35, min(r0_, a_f + sa * 0.20), max(r1_, a_f + sa * 0.20), 4.0, 8.2, DARK)
            # Upper niche / medallion relief
            bx(pn - pwid * 0.36, pn + pwid * 0.36, r0_, r1_, 10.2, 12.6, DARK)
        # Outer end relief panels
        sn = s * (W / 2 + 0.14)
        bx(min(sn, s * W / 2), max(sn, s * W / 2), -D / 2 + 1.4, D / 2 - 1.4, 2.2, 12.0, RELIEF)
        bx(min(sn + s * 0.07, s * W / 2), max(sn + s * 0.07, s * W / 2), -D / 2 + 2.2, D / 2 - 2.2, 4.8, 10.2, DARK)
        # Impost molding at arch springing inside the passage
        bx(s * hw - (0.14 if s > 0 else 0.0), s * hw + (0.14 if s < 0 else 0.0), -D / 2 - 0.08, D / 2 + 0.08, SPRING - 0.35, SPRING + 0.15, CREAM)

    # Elliptical barrel vault (single-sided inward-facing intrados + outward spandrels)
    k = 12
    pts = [(hw * math.cos(math.pi * (1 - i / k)), SPRING + RISE * math.sin(math.pi * (1 - i / k))) for i in range(k + 1)]
    for i in range(k):
        (n0, y0), (n1, y1) = pts[i], pts[i + 1]
        mn, my = (n0 + n1) / 2, (y0 + y1) / 2 - SPRING
        quad([(n0, -D / 2, y0), (n1, -D / 2, y1), (n1, D / 2, y1), (n0, D / 2, y0)], (216, 210, 196), (-mn, 0.0, -my))
        for sa in (-1, 1):
            quad([(n0, sa * D / 2, y0), (n1, sa * D / 2, y1), (n1, sa * D / 2, ORDER), (n0, sa * D / 2, ORDER)], STONE, (0.0, float(sa), 0.0))
    # Coffered transverse ribs under the vault + prominent keystone at the crown
    for a_rib in (-D * 0.32, 0.0, D * 0.32):
        bx(-0.45, 0.45, a_rib - 0.25, a_rib + 0.25, SPRING + RISE - 0.18, SPRING + RISE + 0.05, RELIEF)
    bx(-hw, hw, -D / 2, D / 2, SPRING + RISE, ORDER, STONE)
    for sa in (-1, 1):
        k0, k1 = sorted((sa * D / 2, sa * (D / 2 + 0.35)))
        bx(-0.65, 0.65, k0, k1, SPRING + RISE - 0.35, SPRING + RISE + 0.95, CREAM)

    # Stepped classical entablature & projecting cornice
    bx(-W / 2 - 0.35, W / 2 + 0.35, -D / 2 - 0.35, D / 2 + 0.35, ORDER - 0.35, ORDER + 0.15, RELIEF)
    bx(-W / 2 - 0.65, W / 2 + 0.65, -D / 2 - 0.65, D / 2 + 0.65, ORDER + 0.15, ORDER + 0.95, CREAM)

    # Attic storey with sculpted frieze panels & inscription tablet
    bx(-W / 2 + 0.15, W / 2 - 0.15, -D / 2 + 0.15, D / 2 - 0.15, ORDER + 0.95, H - 1.15, STONE)
    for sa in (-1, 1):
        a_out = sa * (D / 2 - 0.15 + 0.12)
        bx(-W / 2 + 1.2, W / 2 - 1.2, min(a_out, sa * (D / 2 - 0.15)), max(a_out, sa * (D / 2 - 0.15)), ORDER + 1.65, H - 1.85, RELIEF)
        for j in (-1, 0, 1):
            bx(j * (W - 3.2) / 3 - 1.05, j * (W - 3.2) / 3 + 1.05,
               min(a_out, a_out + sa * 0.08), max(a_out, a_out + sa * 0.08), ORDER + 2.0, H - 2.25, DARK)

    # Crown cornice & roof terrace parapet
    bx(-W / 2 - 0.30, W / 2 + 0.30, -D / 2 - 0.30, D / 2 + 0.30, H - 1.15, H - 0.85, CREAM)
    t = 0.35
    bx(-W / 2 - 0.2, W / 2 + 0.2, -D / 2 - 0.2, -D / 2 - 0.2 + t, H - 0.85, H, STONE)
    bx(-W / 2 - 0.2, W / 2 + 0.2, D / 2 + 0.2 - t, D / 2 + 0.2, H - 0.85, H, STONE)
    bx(-W / 2 - 0.2, -W / 2 - 0.2 + t, -D / 2 - 0.2, D / 2 + 0.2, H - 0.85, H, STONE)
    bx(W / 2 + 0.2 - t, W / 2 + 0.2, -D / 2 - 0.2, D / 2 + 0.2, H - 0.85, H, STONE)
    return np.array(P, np.float32), np.array(U, np.float32), np.array(C, np.uint8)
