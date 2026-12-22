from common import *
NAME = 'maca'
MATS = dict(Skin='e59a68', Lips=('cf3f66', .3), Hair='ecc558', HairRoots='2a1c18', Brows='3a241a', EyeWhite=('f4efe6', .25), Iris=('6f7d4a', .2), Pupil=('0c0a0a', .15), EyeShadow='a99bb0', Lashes='140f12',
            Dress=('c23372', .32), Shoe=('d23a80', .25), Gold=('d9a93a', .3, 1.), Gem=('e8e4e0', .2), Nails=('e08a9a', .3), MicMetal=('6a6c70', .4, .8), MicBody=('17171a', .4))
S = 1.60
sk = Skel((0, .455, 0), (0, .505, 0), (0, .705, 0), (.047, .425, 0), (.052, .300, .004), (.054, .140, -.010), (.076, .640, -.004), .135, .115, 48)
HL = .086

def head():
    hs, hc = .165, (0, .850, .016); P = lambda f: place(f, hc, hs)
    def H(p): return p.moved(hc, hs)
    base = U(.18, ell((0, .30, -.10), (.62, .66, .70)), ell((0, -.24, .10), (.66, .56, .56)), ell((0, -.74, .28), (.28, .22, .24)), ell((.40, -.18, .38), (.24, .24, .22)), cap((0, .45, .48), (.34, .42, .38), .12, .10))
    base = D(.10, base, ell((.27, .26, .74), (.18, .15, .16)))
    base = U(.06, base, cap((0, .28, .56), (0, .08, .70), .07, .09), ell((0, .05, .76), (.125, .10, .13)), ell((.10, .02, .68), (.07, .06, .08)))
    out = [solid(P(base), (0, .65, -.14), (.14, 1.02, .20), 110, 480, 'Skin', 'head', uv='head', boost=1.35)]
    z = lambda x, y: zsurf(base, x, y)
    # big glossy closed lips (the game opens them when she speaks)
    for q in ([(0, -.335, .046), (.07, -.312, .052), (.17, -.335, .044), (.30, -.392, .012)], [(0, -.420, .060), (.10, -.415, .058), (.20, -.402, .042), (.30, -.393, .012)]):
        out.append(H(tube(sym_path(on_face(base, q, .025)), 6, 'Lips', 'head', flat=.85, up=(0, 1, 0), boost=1.3)))
    for s in (1, -1):
        e = (s * .275, .26, .545)
        out.append(H(eye(e, .185, (4, s * 6), ir=.45, pr=.22))); out.append(H(lid(e, .185, 20, s * -8, 'EyeShadow', yaw=s * 8, lash='Lashes', th=1.14))); out.append(H(lid(e, .185, 34, s * 4, upper=False, yaw=s * 8)))
        q = lid(e, .185, 14, s * -8, 'Lashes', yaw=s * 8, th=1.42); q.F, q.mat = q.F[:6], q.mat[:6]; q.F += [f[::-1] for f in q.F]; q.mat += q.mat; out.append(H(q))
        out.append(H(tube([(s * a, b, z(abs(a), b) + .01, r) for a, b, r in ((.10, .64, .026), (.24, .66, .032), (.40, .60, .024), (.52, .48, .004))], 4, 'Brows', 'head')))
        out.append(H(hoop((s * .72, -.52, .10), .115, .165, .030, 'Gold', 'head', 10, 4, (0, 50 * s, 0))))
    hair = U(.12, ell((0, .52, -.12), (.92, .64, .82)), ell((0, -.40, -.52), (.86, 1.25, .40)), ell((.86, -.30, -.12), (.34, 1.15, .42)), ell((.30, .86, .16), (.36, .30, .40)))
    hair = D(.08, hair, ell((0, -.10, .80), (.66, 1.00, .86)), box((0, -1.10, .60), (1.4, 1.3, .50), .1))
    hair = D(.05, hair, ell((0, 1.24, .25), (.07, .24, .5)))
    hair = disp(hair, lambda q: .030 * np.sin(20 * np.arctan2(q[:, 0], q[:, 2] + .25) + 3 * q[:, 1]) + .02 * np.sin(6 * q[:, 1] + 3 * q[:, 0]))
    q = solid(P(hair), (0, .48, -.18), (.20, 1.08, .18), 120, 560, 'Hair', 'head', uv='head')
    w = rigid(len(q.V), 'head') * 0; f = sm(.70, .55, q.V[:, 1]) * .75; w[:, 2] = 1 - f; w[:, 1] = f; q.W = w; q.bone = None
    out.append(q)
    recolor(q, 'Hair', 'HairRoots', lambda c: ((c - np.array(hc)) / hs @ (0, .6, .8) > .80) and abs(c[0]) < .055 and c[1] > .955)
    for x, y, z_, dx, dy, dz in ((.86, -.9, -.1, .16, -.52, .05), (.6, -1.35, -.45, .12, -.5, -.05), (.2, -1.45, -.6, .03, -.5, -.03), (.95, -.35, -.05, .16, -.55, .05), (.78, .42, .12, .20, -.62, .10)):
        for s in (1, -1):
            a = np.array((s * x, y, z_)); d = np.array((s * dx, dy, dz)); t = H(tube([(*(a - d * .5), .13), (*(a + d * .3 + (s * .04, 0, 0)), .11), (*(a + d), 0.)], 4, 'Hair', 'head', flat=.5))
            if y < 0: f = sm(.70, .55, t.V[:, 1]) * .75; t.W = rigid(len(t.V), 'head') * 0; t.W[:, 2] = 1 - f; t.W[:, 1] = f
            out.append(t)
    return out

def make():
    T = [(.412, .094, .062, .082, 0, 2.2, 0, 'Dress'), (.445, .099, .064, .088, 0, 2.2, 0, 'Dress'), (.478, .082, .058, .064, 0, 2.1, 0, 'Dress'), (.510, .061, .050, .046, 0, 2.1, 0, 'Dress'), (.545, .066, .055, .046, 0, 2.1, 0, 'Dress'),
         (.575, .072, .060, .048, 0, 2.2, 0, 'Dress'), (.604, .073, .056, .047, 0, 2.2, 0, 'Skin'), (.630, .068, .044, .045, 0, 2.2, 0, 'Skin'), (.652, .056, .034, .040, 0, 2.1, 0, 'Skin'), (.670, .034, .030, .034, 0, 2., 0, 'Skin'), (.690, .029, .029, .030, .001, 2., 0, 'Skin'), (.745, .030, .030, .030, .004, 2., 0, 'Skin')]
    LG = [(.385, .049, 0, .047, .056, 'Skin'), (.350, .051, .003, .045, .053, 'Skin'), (.320, .052, .005, .037, .043, 'Skin'), (.300, .052, .006, .034, .038, 'Skin'), (.278, .053, .001, .034, .038, 'Skin'), (.245, .054, -.006, .037, .042, 'Skin'),
          (.205, .054, -.008, .030, .034, 'Skin'), (.160, .054, -.010, .019, .021, 'Skin'), (.125, .054, -.008, .019, .022, 'Skin')]
    a, w = sk.lu, sk.lu + sk.lf
    AR = [(.018, .032, .026, 'Skin'), (.050, .030, .028, 'Skin'), (a - .028, .023, .023, 'Skin'), (a, .023, .022, 'Skin'), (a + .028, .025, .024, 'Skin'), (a + .062, .021, .020, 'Skin'), (w - .012, .0145, .0145, 'Skin')]
    p = B.body(sk, T, LG, AR, 5, bumps=[((.038, .582, .052), (.044, .040, .06), .038, (.15, -.1, 1)), ((.045, .440, -.075), (.055, .05, .06), .014, (.1, 0, -1))])
    parts = [p, *head()]
    parts.append(rings([(.482, .0755, .0555, .0585, 0, 2.1), (.440, .106, .071, .096, 0, 2.2), (.410, .110, .073, .097, 0, 2.2), (.378, .112, .076, .094, 0, 2.3)], sk, 'Dress'))
    for s in (1, -1):
        parts.append(ribbon([(s * .046, .600, .066), (s * .050, .630, .050), (s * .050, .656, .022), (s * .048, .660, -.010), (s * .048, .630, -.045), (s * .046, .598, -.050)], (-s * .008, 0, 0), .003, 'Dress', 'torso'))
        hand(sk, s, HL, weld=p, wr=.16)
        foot = U(.012, cap((0, .130, .0), (0, .108, -.008), .019, .020), cap((0, .105, .0), (0, .060, .058), .017, .019), ell((0, .050, .080), (.024, .012, .020)))
        parts.append(at_foot(solid(foot, (-.03, .03, -.04), (.03, .15, .11), 56, 90, 'Skin', 'foot1', sym=False), sk, s))
        up = U(.008, off(foot, .004), ell((0, .100, -.010), (.023, .026, .024)))
        up = I(.003, up, lambda q: np.minimum(np.maximum(q[:, 1] - .122, q[:, 2] - .016), np.maximum(np.maximum(q[:, 2] - .080, .046 - q[:, 2]), q[:, 1] - .09)) if 1 else 0)
        up = U(.004, up, box((0, .020, .064), (.027, .020, .034), .008), cap((0, .070, .010), (0, .036, .050), .013, .018))
        parts.append(at_foot(solid(up, (0, -.002, -.04), (.032, .13, .11), 70, 170, 'Shoe', 'foot1'), sk, s))
        parts.append(at_foot(tube([(0, .095, -.018, .013), (0, .050, -.024, .007), (0, 0, -.026, .006)], 5, 'Shoe', 'foot1', up=(1, 0, 0)), sk, s))
        parts.append(at_foot(band((0, .152, .0), .024, .0035, 'Gem', 'foot1'), sk, s))
    parts.append(arm_band(sk, 1, w - .012, .021, .006, 'Gold', 'fore1')); parts.append(arm_band(sk, 1, w - .026, .021, .005, 'Gold', 'fore1')); parts.append(arm_band(sk, 1, .085, .030, .005, 'Gold', 'arm1'))
    mic = [lathe([(-.060, .009), (-.055, .011), (.035, .0145), (.045, .021)], 8, 'MicBody', None), lathe([(.045, .022), (.052, .024), (.072, .025), (.086, .018), (.092, .006)], 9, 'MicMetal', None, mats=['MicBody', 'MicMetal', 'MicMetal', 'MicMetal'])]
    for q in mic: q.V = q.V @ rot(90, 0, 0).T; in_hand(q, sk, 1, HL, .002)
    return parts, {'microphone': mic}

POSE = {'pelvis': rot(0, 0, 6), 'torso': rot(4, 0, -13), 'head': rot(-6, 14, 8), 'thigh1': rot(-10, 0, 9), 'thigh-1': rot(-4, 0, -14), 'calf1': rot(16, 0, -6), 'calf-1': rot(10, 0, 3), 'foot1': rot(-6, 0, -6), 'foot-1': rot(-6, 0, 6)}
_z = np.array((-.86, .30, .40)); _z /= np.linalg.norm(_z); _y = np.array((-.1, -1., .3)); _y -= _z * (_y @ _z); _y /= np.linalg.norm(_y)
MH = np.stack((np.cross(_y, _z), _y, _z), 1)          # microphone (hand z) towards the mouth, knuckles up
ik(sk, POSE, 1, (.150, .690, .175), (1, -.8, -.3), MH)
ik(sk, POSE, -1, (-.135, .475, .020), (-1, .1, -.6), rot(-20, 0, 20))
VIEW = dict(yaw=-8, h=1.16, cy=.52)
