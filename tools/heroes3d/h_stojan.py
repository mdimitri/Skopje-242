from common import *
from body import *
import body as B
NAME = 'stojan'
MATS = dict(Skin='e0a070', Nose=('e0906a', .55), Hair='35241b', Brows='2c1d16', EyeWhite=('f4efe6', .25), Iris=('5a3a22', .2), Pupil=('0c0a0a', .15), Lips='c96a55', Teeth=('f3ead6', .3), Mouth='4a1512',
            Shirt='d8cdb8', Jacket='b3283a', Vest='2f4164', Jeans='2f5a86', Belt=('2c2420', .5), Metal=('c9a24a', .3, 1.), Pocket='efe8da', Shoe='4a2f22', Sole='e6dcc6', Sock='e3d3a8',
            Pack='5c4a2c', PackPad='262d40', Strap='3a2f20', Hat=('d2263a', .45), HatTrim=('f0b733', .4), Paper='e9dcb8', Snack=('dd8a26', .5))
S = 1.62           # metres for one sculpt unit
sk = Skel((0, .36, 0), (0, .42, 0), (0, .672, -.004), (.056, .325, 0), (.062, .19, .004), (.066, .078, -.004), (.104, .578, -.006), .155, .132, 48)
HL = .112

def head():
    hs, hc = .180, (0, .832, .014)
    P = lambda f: place(f, hc, hs)
    base = U(.18, ell((0, .32, -.10), (.63, .64, .74)), ell((0, -.22, .10), (.54, .68, .56)), ell((0, -.78, .30), (.25, .20, .22)),
             ell((.33, -.22, .42), (.21, .20, .20)), cap((0, .47, .50), (.36, .44, .40), .13, .10))
    base = D(.10, base, ell((.25, .24, .74), (.17, .17, .16)))
    base = U(.07, base, cap((0, .30, .56), (0, .02, .86), .11, .17))
    base = U(.06, base, chain([(.40, -.12, .46, .05), (.47, -.34, .36, .05)]))
    z = lambda x, y: zsurf(base, x, y)
    out = [solid(P(base), (0, .62, -.19), (.19, 1.04, .22), 120, 500, 'Skin', 'head', uv='head', boost=1.35)]
    nose = U(.10, ell((0, -.17, 1.06), (.345, .315, .41)), ell((.23, -.20, .78), (.16, .14, .18)), cap((0, .22, .58), (0, -.02, .82), .10, .19))
    out.append(solid(P(nose), (0, .73, .08), (.10, .91, .32), 56, 170, 'Nose', 'head', uv='head', boost=1.3))
    def H(p): return p.moved(hc, hs)
    up = sym_path(on_face(base, [(0, -.50, .040), (.13, -.485, .042), (.27, -.43, .036), (.40, -.33, .014)], .02)); lo = sym_path(on_face(base, [(0, -.64, .055), (.13, -.615, .052), (.27, -.52, .040), (.39, -.35, .014)], .03))
    out += [H(tube(q, 5, 'Lips', 'head', flat=.8, up=(0, 1, 0))) for q in (up, lo)]
    out.append(H(sheet([[(x, y, z - .015) for x, y, z, _ in q[1:-1]] for q in (lo, up)], 'Teeth', thick=0, bone='head', flip=True)))
    out += ears(hc, hs, (.69, -.06, -.08), .38, (0, -30, 8))
    ex = (.255, .245, .58)
    for s in (1, -1):
        out.append(H(eye((s * ex[0], ex[1], ex[2]), .190, (4, s * 6), ir=.42, pr=.21)))
        out.append(H(lid((s * ex[0], ex[1], ex[2]), .190, 38, s * -6, yaw=s * 6)))
        out.append(H(lid((s * ex[0], ex[1], ex[2]), .190, 40, s * 4, upper=False, yaw=s * 6)))
        out.append(H(tube([(s * .07, .50, .70, .035), (s * .20, .59, .665, .062), (s * .36, .55, .56, .05), (s * .47, .43, .42, .008)], 5, 'Brows', 'head', up=(0, 0, 1))))
    # hair: a cap plus loose locks
    cap_ = I(.03, U(.05, off(ell((0, .34, -.12), (.63, .64, .74)), .085), ell((0, .55, .1), (.62, .52, .62))), lambda P_: np.maximum(-(P_ @ np.array((0, .80, -.60), np.float32) - .22), -(P_[:, 1] + .26 - .30 * (P_[:, 2] > -.30))))
    cap_ = disp(cap_, lambda q: .022 * np.sin(17 * np.arctan2(q[:, 0], q[:, 2] + .1) + 5 * q[:, 1]))
    out.append(solid(P(cap_), (0, .76, -.20), (.15, 1.07, .15), 76, 230, 'Hair', 'head', uv='head'))
    rng = np.random.default_rng(4)
    for k, (x, y, z_, dx, dy, dz) in enumerate([(-.42, .78, .40, -.14, -.22, .12), (-.22, .86, .46, -.08, -.22, .20), (0, .88, .48, .06, -.22, .20), (.2, .87, .46, .12, -.20, .18), (.42, .78, .38, .12, -.24, .10),
                                 (-.60, .55, .15, -.26, -.16, .06), (.60, .55, .15, .26, -.18, .06), (-.62, .45, -.15, -.24, -.22, -.06), (.62, .45, -.15, .24, -.24, -.06),
                                 (-.30, .98, .05, -.26, .12, .10), (.32, .98, .0, .26, .10, .05), (0, .85, -.70, .05, -.1, -.26), (-.35, .6, -.68, -.12, -.18, -.2), (.35, .6, -.68, .12, -.18, -.2)]):
        a = np.array((x, y, z_)); d = np.array((dx, dy, dz)); b = a + d * .55 + np.array((0, .05, .03)); c = a + d * 1.05
        out.append(H(tube([(*(a - d * .35), .10), (*b, .085), (*c, 0.)], 4, 'Hair', 'head', flat=.55)))
    # party hat (tilted, on its elastic) and earring
    hat = lathe([(0, .30), (.36, .195), (.72, .09), (1.02, .015)], 9, 'Hat', 'head', caps=(True, True)); hat.moved((.16, .88, -.02), 1., (-4, 0, -13))
    out.append(H(hat)); out.append(H(lathe([(-.05, .035), (0, .062), (.05, .035)], 6, 'HatTrim', 'head').moved((.40, 1.90, -.10))))
    out.append(H(lathe([(-.03, .31), (.03, .31)], 9, 'HatTrim', 'head', caps=(False, False)).moved((.16, .89, -.02), 1., (-4, 0, -13))))
    out.append(H(tube([(.70 + .07 * math.cos(t), -.43 + .10 * math.sin(t), .02, .022) for t in np.linspace(0, math.tau, 8)[:-1]], 4, 'Metal', 'head', closed=True)))
    return out

def make():
    T = [(.300, .092, .066, .070, 0, 2.3, 0, 'Jeans'), (.340, .098, .072, .074, 0, 2.3, 0, 'Jeans'), (.380, .096, .072, .068, 0, 2.3, 0, 'Belt'), (.402, .097, .073, .068, 0, 2.3, 0, 'Shirt'),
         (.440, .097, .074, .068, 0, 2.3, 0, 'Shirt'), (.500, .108, .074, .072, 0, 2.4, 0, 'Shirt'), (.540, .114, .072, .074, 0, 2.4, 0, 'Shirt'), (.580, .108, .066, .070, -.002, 2.3, 0, 'Shirt'),
         (.614, .080, .052, .058, -.004, 2.2, -.004, 'Shirt'), (.636, .056, .046, .048, -.002, 2., -.006, 'Skin'), (.655, .046, .042, .044, .002, 2., 0, 'Skin'), (.715, .045, .044, .044, .010, 2., 0, 'Skin')]
    LG = [(.268, .058, .000, .056, .064, 'Jeans'), (.235, .061, .001, .054, .062, 'Jeans'), (.210, .062, .003, .051, .059, 'Jeans'), (.190, .062, .005, .052, .060, 'Jeans'), (.168, .063, .003, .053, .060, 'Jeans'),
          (.138, .064, .000, .058, .063, 'Jeans'), (.112, .065, -.002, .052, .058, 'Jeans'), (.094, .066, -.002, .060, .064, 'Jeans'), (.070, .066, -.002, .056, .060, 'Jeans'), (.074, .066, -.002, .036, .040, 'Sock'), (.040, .066, -.002, .034, .038, 'Sock')]
    a = sk.lu; w = sk.lu + sk.lf
    AR = [(.022, .048, .038, 'Jacket'), (.062, .049, .045, 'Jacket'), (a - .034, .044, .044, 'Jacket'), (a, .046, .045, 'Jacket'), (a + .034, .044, .044, 'Jacket'), (a + .066, .049, .049, 'Jacket'), (w - .032, .048, .048, 'Jacket'),
          (w - .018, .037, .037, 'Jacket'), (w + .004, .038, .038, 'Jacket'), (w - .002, .024, .024, 'Skin')]
    p = B.body(sk, T, LG, AR, 5)
    recolor(p, 'Shirt', 'Vest', lambda c: c[2] < .03 or abs(c[0]) > .075); recolor(p, 'Shirt', 'Jacket', lambda c: abs(c[0]) > .042)
    parts = [p, *head()]
    def edge(x): return lambda v, j, i, sd: np.array((sd * x, v[1] - (.022 if j == 2 else 0), v[2] + .003)) if i == (6 if x > .05 else 7) else v - (0, .022 if j == 2 else 0, 0)
    parts.append(shell(p, (2, 9), (0, 6), lambda j, i: (.020 if j < 4 else .016 if j < 8 else .012) + (.006 if i > 4 else 0), 'Vest', .012, shape=edge(.066)))
    parts.append(shell(p, (3, 9), (5, 7), lambda j, i: .004, 'Jacket', .004, shape=edge(.040)))
    # collars: standing, folded outwards
    parts += [collar(sk, .056, .034, .040, 'Vest', .630, 40), collar(sk, .049, .024, .012, 'Jacket', .634, 28)]
    for s in (1, -1):
        parts.append(hand(sk, s, HL))
        parts.append(shoe([(0, .040, -.056, .128, 'Sole'), (.018, .044, -.060, .134, 'Sole'), (.019, .040, -.055, .129, 'Shoe'), (.040, .038, -.052, .118, 'Shoe'), (.058, .033, -.046, .078, 'Shoe'), (.076, .034, -.044, .038, 'Shoe'), (.088, .034, -.042, .032, 'Shoe')], sk, s, cap=((2, 3), 'Sole')))
        for k in range(2): parts.append(at_foot(ribbon([(-.022 + .003 * k, .071 - .001 * k + .006, .036 + .0 * k), (.022 - .003 * k, .077 - .001 * k, .036)], (0, -.0045, .0055), .002, 'Sole', 'foot1', out=(0, 1, .3)).moved((0, -.0045 * k * 1.6, .017 * k)), sk, s))
        pts = [(s * .070, .640, -.075), (s * .074, .652, -.010), (s * .080, .606, .062), (s * .088, .548, .099), (s * .098, .490, .090), (s * .118, .450, .020)]
        parts.append(ribbon(pts, (-s * .014, 0, 0), .006, 'Strap', 'torso'))
    parts.append(lathe([(-.009, .0125), (.009, .0125)], 4, 'Metal', 'pelvis', a0=math.pi / 4).moved((0, .391, .0745), 1., (90, 0, 0)))
    # turned-out left pocket
    parts.append(tube([(.080, .345, .045, .020), (.125, .345, .055, .021), (.172, .362, .055, .010)], 5, 'Pocket', 'pelvis', flat=.5))
    # necklace pendant cord
    # backpack
    pk = U(.02, box((0, .515, -.170), (.112, .135, .070), .045), box((0, .628, -.165), (.106, .036, .078), .030)); pads = U(.012, box((0, .465, -.250), (.074, .060, .026), .020), box((.120, .465, -.170), (.026, .062, .046), .018))
    parts.append(solid(pk, (0, .36, -.27), (.13, .69, -.07), 60, 100, 'Pack', 'torso')); parts.append(solid(pads, (0, .36, -.29), (.16, .56, -.1), 60, 80, 'Pack', 'torso'))
    parts.append(solid(box((0, .52, -.090), (.098, .120, .022), .016), (0, .38, -.12), (.11, .66, -.06), 50, 44, 'PackPad', 'torso'))
    parts.append(tube([(-.03, .660, -.15, .007), (-.02, .690, -.15, .007), (.02, .690, -.15, .007), (.03, .660, -.15, .007)], 4, 'Strap', 'torso'))
    # prop: paper cone of snacks in the right hand
    bag = lathe([(-.050, .026), (.0, .034), (.045, .043)], 4, 'Paper', None, a0=math.pi / 4, caps=(True, False)); bag.F += [f[::-1] for f in bag.F[4:8]]; bag.mat += bag.mat[4:8]
    rng = np.random.default_rng(2); fs = [ell((x, .048 + .010 * rng.random() + .016 * (abs(x) + abs(z) < .02), z), (.014, .012, .014)) for x in (-.022, 0, .022) for z in (-.022, 0, .022)]
    sn = solid(U(.004, *fs), (-.045, .025, -.045), (.045, .09, .045), 50, 110, 'Snack', None, sym=False)
    for q in (bag, sn): q.V = q.V @ rot(90, 0, 0).T; in_hand(q, sk, -1, HL, .024)
    return parts, {'snack': [bag, sn]}

POSE = {'torso': rot(0, 0, 0), 'head': rot(3, -20, 5), 'arm-1': rot(-20, 0, -26), 'fore-1': rot(-88, 0, 0), 'hand-1': rot(5, 0, 0), 'arm1': rot(4, 0, 28), 'fore1': rot(-38, 0, -30), 'thigh1': rot(-2, 0, 5), 'thigh-1': rot(-2, 0, -5)}
ik(sk, POSE, 1, (.200, .425, .030), (1, -.2, -.5), rot(-10, 0, -35))
VIEW = dict(yaw=24, h=1.30, cy=.60)
