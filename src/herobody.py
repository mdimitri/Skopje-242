"""Welded, skinned character bodies: a few continuous lofts (torso with neck, each leg, each arm with its hand) whose
rings carry two bone weights, so knees, elbows, hips and shoulders bend as one surface instead of overlapping rigid
blobs. The rest-pose data is built once per (design, detail); characterart.mesh poses it by linear blend skinning."""
import math

import numpy as np

SIDES = (6, 8, 12)
WEAR = [.045]      # fabric mottling amplitude of the body being built
BONES = ('pelvis', 'torso', 'head', 'thigh-1', 'calf-1', 'foot-1', 'arm-1', 'fore-1', 'hand-1',
         'thigh1', 'calf1', 'foot1', 'arm1', 'fore1', 'hand1')
BONE_ID = {name: i for i, name in enumerate(BONES)}


def _unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-6)


class Ring:
    """One cross-section: bone-local height y, radii, z centre; blended with bone `other` by weight w.
    lo: the lowest detail level that keeps this ring."""
    __slots__ = ('bone', 'y', 'rx', 'rz', 'cz', 'other', 'w', 'lo')

    def __init__(self, bone, y, rx, rz, cz=0., other=None, w=0., lo=0):
        self.bone, self.y, self.rx, self.rz, self.cz, self.other, self.w, self.lo = bone, y, rx, rz, cz, other, w, lo


def loft(rings, sections, detail, rest):
    """rings: bottom-up Rings; sections: (first ring, last ring, colour, tile) by ring number of the full list.
    -> rest-world position, normal, uv, colour, bone a, bone b, weight of b, per triangle corner."""
    keep = [i for i, r in enumerate(rings) if r.lo <= detail]
    S = SIDES[detail]
    theta = np.linspace(0, math.tau, S + 1)
    P = np.empty((len(keep), S + 1, 3), np.float32)
    A, B, W = [], [], []
    for row, i in enumerate(keep):
        r = rings[i]
        local = np.stack((r.rx * np.cos(theta), np.full_like(theta, r.y), r.cz + r.rz * np.sin(theta)), axis=-1)
        turn, shift = rest[r.bone]
        P[row] = local @ turn.T + shift
        A.append(BONE_ID[r.bone]); B.append(BONE_ID[r.other or r.bone]); W.append(r.w if r.other else 0.)
    ctr = P.mean(axis=1, keepdims=True)
    N = _unit(np.cross(np.gradient(P, axis=1), np.gradient(P, axis=0)))
    N = np.where(((N * (P - ctr)).sum(-1, keepdims=True)) < 0, -N, N)
    N[:, 0] = N[:, -1] = _unit(N[:, 0] + N[:, -1])
    pos, nrm, uvs, cols, ba, bb, ww = [], [], [], [], [], [], []
    row_of = {i: k for k, i in enumerate(keep)}
    for first, last, color, tile in sections:
        ids = [row_of[i] for i in keep if first <= i <= last]
        if len(ids) < 2:
            continue
        tile = tile if detail > 1 else int(tile > 0)
        n_r = len(ids) - 1
        k0 = len(cols) % 3
        for s in range(n_r):
            r0, r1 = ids[s], ids[s + 1]
            for k in range(S):
                for tri in (((r0, k), (r1, k), (r0, k + 1)), ((r0, k + 1), (r1, k), (r1, k + 1))):
                    q = np.array([P[r, c] for r, c in tri])
                    if np.linalg.norm(np.cross(q[1] - q[0], q[2] - q[0])) < 1e-9:
                        continue
                    for r, c in tri:
                        v = (s if r == r0 else s + 1) / n_r
                        pos.append(P[r, c]); nrm.append(N[r, c])
                        uvs.append(((tile % 4 + .045 + c / S * .91) / 4, (tile // 4 + .045 + (1 - v) * .91) / 2))
                        cols.append(np.asarray(color, np.float32) * (1 + (WEAR[0] * math.sin(16 * P[r, c, 1] + 2.3 * c + 5 * k0) + WEAR[0] * .6 * math.sin(41 * P[r, c, 0] + 29 * P[r, c, 1]) if detail else 0)))
                        ba.append(A[r]); bb.append(B[r]); ww.append(W[r])
    pos = np.array(pos, np.float32).reshape(-1, 3)
    nrm = np.array(nrm, np.float32).reshape(-1, 3)
    if detail < 2 and len(pos):         # the low tiers keep flat faces like the rest of the street models
        t = pos.reshape(-1, 3, 3)
        fn = _unit(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]))
        fn = np.where((fn * nrm.reshape(-1, 3, 3).mean(axis=1)).sum(-1, keepdims=True) < 0, -fn, fn)
        nrm = np.repeat(fn, 3, axis=0)
    return (pos, nrm, np.array(uvs, np.float32).reshape(-1, 2), np.array(cols, np.float32).reshape(-1, 3),
            np.array(ba, np.int8), np.array(bb, np.int8), np.array(ww, np.float32))


def body(c, detail, rest):
    """c: the design's measurements and colours (see characterart.sculpt). rest: bone name -> (3x3, shift)."""
    R = Ring
    WEAR[0] = c['wear']
    hips, waist, shoulder = c['hips'], c['waist'], c['shoulder']
    skin, top, leg = c['skin'], c['top'], c['leg']
    tt = c['top_tile']
    zt = (.136, .147, .163 if c['broad_chest'] else .133, .111)
    chunks = []

    # Torso: crotch to the top of the neck. Pelvis blends into the torso at the waist, the neck into the head.
    rings = [
        R('pelvis', -.105, hips * .5, .07, 0., None, 0., 0),
        R('pelvis', -.05, hips * .98, .12, 0., None, 0., 1),
        R('pelvis', .02, hips * .96, .127, 0., 'torso', .5, 0),
        R('torso', .10, waist, zt[0], 0., None, 0., 1),
        R('torso', .185, waist * .95, zt[1], 0., None, 0., 0),
        R('torso', .24, waist * .95 + (shoulder - waist * .95) * .3, zt[1] + (zt[2] - zt[1]) * .3, 0., None, 0., 1),
        R('torso', .36, shoulder, zt[2], 0., None, 0., 0),
        R('torso', .43, shoulder * .98, zt[2] * .93, 0., None, 0., 0),
        R('torso', .50, shoulder * .84, zt[3] * 1.1, .003, None, 0., 1),
        R('torso', .545, shoulder * .6, zt[3] * .9, .005, None, 0., 0),
        R('torso', .575, .085, .08, .011, None, 0., 0),
        R('torso', .61, .072, .07, .011, 'head', .5, 0),
        R('head', .03, .066, .064, -.024, None, 0., 0),
        R('head', .10, .05, .05, -.024, None, 0., 1),
        R('head', .12, .004, .004, -.024, None, 0., 1),
    ]
    if c['midriff']:
        secs = [(0, 2, leg, 4), (2, 5, skin, 7), (5, 10, c['top'], tt), (10, 14, skin, 7)]
    else:
        secs = [(0, 2, leg, 4), (2, 10, top, tt), (10, 14, skin, 7)]
    chunks.append(loft(rings, secs, detail, rest))

    # Legs: ankle to hip, the shoe is a separate part. The thigh narrows toward the knee, the calf swells.
    w = .104 if not c['skirt'] else .09
    pants = skin if c['bare_leg'] else leg
    fabric = 7 if c['bare_leg'] else 4
    calf_c, calf_t = (skin, 7) if c['shorts'] else (pants, fabric)
    for s in (-1, 1):
        t, k, f = f'thigh{s}', f'calf{s}', f'foot{s}'
        rings = [
            R(k, -.413, .055, .06, 0., f, .5, 0),
            R(k, -.30, .062, .068, 0., None, 0., 1),
            R(k, -.11, .078, .08, 0., None, 0., 0),
            R(k, 0., .066, .072, 0., t, .5, 0),
            R(t, -.30, w * .8, .088, 0., None, 0., 1),
            R(t, -.15, w * .96, .104, 0., None, 0., 0),
            R(t, .0, w * .96, .104, 0., 'pelvis', .3, 1),
            R(t, .065, w * .7, .08, 0., 'pelvis', .7, 0),
        ]
        chunks.append(loft(rings, [(0, 3, calf_c, calf_t), (3, 7, pants, fabric)], detail, rest))

    # Arms: fingertip to the deltoid in one skin.
    wd, sleeve = c['wide'], c['sleeve']
    sl_t = 7 if sleeve == skin else 1
    for s in (-1, 1):
        a, fo, h = f'arm{s}', f'fore{s}', f'hand{s}'
        rings = [
            R(h, -.125, .008, .008, .017, None, 0., 1),
            R(h, -.095, .04, .042, .018, None, 0., 1),
            R(h, -.045, .054, .056, .017, None, 0., 0),
            R(h, 0., .046, .05, .01, fo, .5, 0),
            R(fo, -.17, .052 * wd, .058 * wd, 0., None, 0., 1),
            R(fo, -.07, .06 * wd, .066 * wd, 0., None, 0., 0),
            R(fo, 0., .061 * wd, .067 * wd, 0., a, .5, 0),
            R(a, -.22, .07 * wd, .076 * wd, 0., None, 0., 1),
            R(a, -.12, .077 * wd, .084 * wd, 0., None, 0., 0),
            R(a, -.02, .078 * wd, .084 * wd, 0., 'torso', .15, 1),
            R(a, .05, .075 * wd, .08 * wd, 0., 'torso', .55, 0),
            R(a, .10, .05 * wd, .056 * wd, 0., 'torso', .9, 0),
        ]
        if sleeve == skin:
            secs = [(0, 11, skin, 7)]
        elif c['bare_fore']:
            secs = [(0, 6, skin, 7), (6, 8, skin, 7), (8, 11, sleeve, sl_t)] if c['short_sleeve'] else [(0, 6, skin, 7), (6, 11, sleeve, sl_t)]
        else:
            secs = [(0, 3, c['hand'], 7), (3, 11, sleeve, 1)]
        chunks.append(loft(rings, secs, detail, rest))
    return tuple(np.concatenate(x) for x in zip(*chunks))


def pose(parts, posed, rest):
    """Linear blend skinning of body() output: posed / rest map bone name -> (3x3, shift). -> positions, normals."""
    pos, nrm, _, _, ba, bb, wb = parts
    M = np.empty((len(BONES), 3, 3), np.float32)
    T = np.empty((len(BONES), 3), np.float32)
    for i, name in enumerate(BONES):
        M[i] = posed[name][0] @ rest[name][0].T
        T[i] = posed[name][1] - M[i] @ rest[name][1]
    w = wb[:, None]
    p = (np.einsum('nij,nj->ni', M[ba], pos) + T[ba]) * (1 - w) + (np.einsum('nij,nj->ni', M[bb], pos) + T[bb]) * w
    n = np.einsum('nij,nj->ni', M[ba], nrm) * (1 - w) + np.einsum('nij,nj->ni', M[bb], nrm) * w
    return p, _unit(n)
