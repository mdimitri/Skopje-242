from common import *
NAME = 'nastavnica'
MATS = dict(Skin='d9946c', Nose=('d67c62', .55), Hair='3f2a1f', HairBand=('7a3a1a', .3), Brows='2c1c15', EyeWhite=('f4efe6', .25), Iris=('5a6a70', .2), Pupil=('0c0a0a', .15), Lips=('b8443e', .4), Cardigan='4a3d42', Blouse='ebe4d8', Skirt='564c42',
            Tights='5a3f33', Shoe=('231c1c', .25), Frame=('2a1a14', .25), Lens=('dfe8ea', .05), Gold=('d0a03a', .3, 1.), Pearl=('f0ebe0', .2), Book='23263a', Pages='ece2c8', BookTrim=('c09a3c', .35, 1.), Pen=('c81e22', .3), PenTip=('b9b9b9', .3, 1.))
S = 1.52
sk = Skel((0, .385, 0), (0, .455, 0), (0, .672, .022), (.052, .350, 0), (.056, .210, .004), (.060, .070, -.004), (.100, .598, -.010), .155, .128, 48)
HL = .098

def head():
    hs, hc = .152, (0, .806, .036); P = lambda f: place(f, hc, hs)
    def H(p): return p.moved(hc, hs)
    base = U(.18, ell((0, .30, -.10), (.60, .62, .70)), ell((0, -.26, .10), (.54, .60, .56)), ell((0, -.74, .42), (.26, .22, .24)), ell((.34, -.22, .40), (.21, .22, .20)), ell((.32, -.58, .30), (.20, .22, .22)), cap((0, .44, .52), (.36, .44, .40), .13, .10))
    base = D(.10, base, ell((.26, .20, .76), (.17, .15, .16))); base = D(.05, base, chain([(.14, -.36, .74, .03), (.30, -.62, .62, .03)]))
    out = [solid(P(base), (0, .64, -.10), (.12, 1.0, .18), 110, 500, 'Skin', 'head', uv='head', boost=1.4)]
    nose = U(.09, ell((0, -.10, 1.00), (.225, .215, .27)), ell((.19, -.12, .80), (.13, .11, .15)), cap((0, .28, .60), (0, .05, .84), .09, .15))
    out.append(solid(P(nose), (0, .74, .09), (.06, .88, .24), 56, 150, 'Nose', 'head', uv='head', boost=1.3))
    for y, r in ((-.43, .034), (-.49, .042)): out.append(H(tube(sym_path(on_face(base, [(0, y, r), (.13, y - .02, r * .95), (.27, -.56, r * .35)], .03)), 5, 'Lips', 'head', flat=.8, up=(0, 1, 0), boost=1.3)))
    out += ears(hc, hs, (.67, -.12, -.08), .38, (0, -30, 8))
    z = lambda x, y: zsurf(base, x, y)
    for s in (1, -1):
        e = (s * .26, .20, .565); out.append(H(eye(e, .165, (2, s * 2), ir=.46, pr=.22))); out.append(H(lid(e, .165, 20, s * 8, yaw=s * 6, th=1.13))); out.append(H(lid(e, .165, 30, s * 3, upper=False, yaw=s * 6, th=1.12)))
        out.append(H(tube([(s * a, b, z(a, b) + .02, r) for a, b, r in ((.07, .38, .034), (.22, .48, .048), (.38, .58, .042), (.52, .50, .006))], 5, 'Brows', 'head')))
        # glasses: frame, temple, chain
        out.append(H(tube([(s * (.29 + .215 * math.copysign(abs(math.cos(t)) ** .75, math.cos(t))), .13 + .165 * math.copysign(abs(math.sin(t)) ** .75, math.sin(t)), .86 - .10 * abs(.29 + .215 * math.cos(t)) * 1.6, .026) for t in np.linspace(0, math.tau, 11)[:-1]], 4, 'Frame', 'head', closed=True)))
        out.append(H(tube([(s * .50, .20, .77, .028), (s * .63, .20, .40, .022), (s * .66, .12, -.05, .018)], 4, 'Frame', 'head')))
        ch = H(tube([(s * .58, .16, .60, .016), (s * .66, -.30, .50, .016), (s * .66, -.72, .34, .016), (s * .56, -.96, .12, .016), (s * .42, -.86, -.20, .016), (s * .30, -.70, -.46, .016)], 3, 'Gold', 'head')); out.append(ch)
        out.append(H(lathe([(-.05, .012), (0, .045), (.05, .012)], 6, 'Pearl', 'head').moved((s * .72, -.46, .0))))
    out.append(H(tube([(-.09, .17, .84, .024), (0, .20, .86, .024), (.09, .17, .84, .024)], 4, 'Frame', 'head')))
    hair = I(.03, U(.08, off(ell((0, .30, -.10), (.60, .62, .70)), .10), ell((0, .62, .10), (.50, .34, .52))), lambda q: np.maximum(-(q @ np.array((0, .74, -.67), np.float32) - .17), -(q[:, 1] + .30 - .36 * (q[:, 2] > -.22))))
    hair = disp(hair, lambda q: .018 * np.sin(18 * np.arctan2(q[:, 0], q[:, 1] - .1)))
    out.append(solid(P(hair), (0, .74, -.13), (.13, 1.0, .16), 76, 280, 'Hair', 'head', uv='head'))
    bun = disp(ell((0, 1.05, -.52), (.46, .42, .42), (-35, 0, 0)), lambda q: .035 * np.sin(6 * np.arctan2(q[:, 0], q[:, 1] - 1.05) + 9 * (q[:, 2] + .5)))
    out.append(solid(P(bun), (-.09, .88, -.14), (.09, 1.06, .04), 56, 170, 'Hair', 'head', sym=False))
    out.append(H(hoop((0, .86, -.34), .40, .40, .045, 'HairBand', 'head', 11, 4, (55, 0, 0))))
    for x, y, zz, dx, dy, dz in ((.60, .10, .16, .05, -.26, .04), (-.60, .10, .16, -.05, -.26, .04), (.25, -.18, -.74, .06, -.20, -.08), (-.2, -.18, -.74, -.06, -.20, -.08), (.2, 1.36, -.45, .16, .10, .06), (-.3, 1.25, -.6, -.18, .10, -.05)):
        a = np.array((x, y, zz)); d = np.array((dx, dy, dz)); out.append(H(tube([(*(a - d * .4), .07), (*(a + d * .5), .05), (*(a + d * 1.1), 0.)], 4, 'Hair', 'head', flat=.5)))
    return out

def make():
    T = [(.335, .100, .076, .088, 0, 2.2, 0, 'Skirt'), (.385, .108, .080, .092, 0, 2.2, 0, 'Skirt'), (.430, .100, .078, .080, 0, 2.2, 0, 'Blouse'), (.470, .098, .080, .076, 0, 2.2, 0, 'Blouse'), (.510, .104, .082, .080, .002, 2.3, 0, 'Blouse'), (.550, .108, .076, .084, 0, 2.3, 0, 'Blouse'), (.590, .102, .066, .082, 0, 2.3, 0, 'Blouse'),
         (.626, .074, .050, .070, .002, 2.2, -.006, 'Blouse'), (.648, .050, .042, .052, .010, 2., -.012, 'Skin'), (.670, .042, .040, .042, .020, 2., 0, 'Skin'), (.735, .042, .042, .042, .030, 2., 0, 'Skin')]
    LG = [(.300, .054, 0, .050, .058, 'Tights'), (.255, .055, .002, .042, .050, 'Tights'), (.232, .056, .004, .036, .042, 'Tights'), (.210, .056, .005, .034, .039, 'Tights'), (.186, .057, .001, .034, .040, 'Tights'), (.140, .058, -.005, .032, .037, 'Tights'), (.090, .060, -.004, .022, .026, 'Tights'), (.045, .060, -.002, .023, .028, 'Tights')]
    a, w = sk.lu, sk.lu + sk.lf
    AR = [(.022, .054, .044, 'Cardigan'), (.060, .056, .051, 'Cardigan'), (a - .030, .050, .048, 'Cardigan'), (a, .050, .048, 'Cardigan'), (a + .024, .051, .050, 'Cardigan'), (a + .025, .056, .055, 'Cardigan'), (a + .050, .055, .054, 'Cardigan'), (a + .048, .036, .034, 'Skin'), (a + .078, .033, .031, 'Skin'), (w - .014, .022, .020, 'Skin')]
    p = B.body(sk, T, LG, AR, 4, bumps=[((.042, .525, .07), (.046, .036, .06), .020, (.1, -.2, 1))])
    recolor(p, 'Blouse', 'Cardigan', lambda c: c[2] < .03 or abs(c[0]) > .052)
    parts = [p, *head()]
    sk_ = rings([(.428, .104, .083, .086, 0, 2.2), (.385, .117, .089, .101, 0, 2.2), (.320, .124, .096, .108, 0, 2.3), (.250, .130, .104, .110, 0, 2.3), (.190, .134, .110, .110, 0, 2.4), (.135, .137, .114, .112, 0, 2.4)], sk, 'Skirt')
    y = sk_.V[:, 1]; lr = sm(-.11, .11, sk_.V[:, 0])[:, None]; f = .92 * sm(.40, .26, y)[:, None]; c = .45 * sm(.24, .13, y)[:, None]; n = len(y); R = lambda b: rigid(n, b)
    sk_.W = clean(R('pelvis') * (1 - f) + f * (lr * ((1 - c) * R('thigh1') + c * R('calf1')) + (1 - lr) * ((1 - c) * R('thigh-1') + c * R('calf-1')))); parts.append(sk_)
    def front(v, j, i, s):
        v = v + (0, -.022 if j == 0 else 0, 0)
        return np.array((s * (.058 if j < 5 else .050 if j < 7 else .044), v[1], v[2] + .004)) if i == 6 else v
    parts.append(shell(p, (0, 8), (0, 6), lambda j, i: .030 if j < 2 else .026 if j < 4 else .019 if j < 7 else .011, 'Cardigan', .008, shape=front))
    parts.append(collar(sk, .050, .022, .026, 'Blouse', .646, 20, dz=.012, sx=1.0, dip=.028))
    for k, y_ in enumerate((.612, .575, .535)): parts.append(lathe([(-.002, .0055), (.003, .004)], 6, 'Pearl', 'torso').moved((0, y_, (.064, .078, .086)[k]), 1., (85, 0, 0)))
    for s in (1, -1):
        hand(sk, s, HL, weld=p, wr=.18)
        parts.append(shoe([(.020, .031, -.040, .108, 'Shoe'), (.030, .033, -.042, .112, 'Shoe'), (.046, .030, -.040, .100, 'Shoe'), (.056, .027, -.036, .058, 'Shoe'), (.048, .021, -.028, .046, 'Shoe')], sk, s, 10, 2.2))
        parts.append(at_foot(box_part((0, .013, -.022), (.017, .014, .015), 'Shoe', 'foot1'), sk, s, 10)); parts.append(at_foot(box_part((0, .010, .068), (.020, .011, .026), 'Shoe', 'foot1'), sk, s, 10))
    book = [box_part((0, 0, .017), (.075, .105, .003), 'Book', None), box_part((0, 0, -.017), (.075, .105, .003), 'Book', None), box_part((-.073, 0, 0), (.004, .105, .019), 'Book', None), box_part((.001, 0, 0), (.069, .100, .015), 'Pages', None)]
    book += [box_part((.068, sy * .098, .0205), (.008, .008, .0012), 'BookTrim', None) for sy in (1, -1)]
    for q in book: q.V = q.V @ (rot(0, 0, 0) @ rot(-6, -4, -24)).T + (-.012, .455, .152); to_hand(q, -1)
    pen = [lathe([(-.045, .0055), (.045, .0065), (.050, .0075), (.080, .0065)], 6, 'Pen', None), lathe([(.080, .005), (.098, .0012)], 6, 'PenTip', None)]
    for q in pen: q.V = q.V @ rot(90, 0, 0).T; in_hand(q, sk, 1, HL, .002)
    return parts, {'gradebook': book, 'red_pen': pen}

def box_part(c, h, mat, bone):
    V = [(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
    return Part(np.array(V) * h + c, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], mat, bone)

def to_hand(q, s):
    """prop placed in the avatar pose -> rest space of the hand that holds it"""
    from build import fk, rest_rot
    b = 'hand1' if s == 1 else 'hand-1'; R, j = fk(sk, POSE)[b]; D_ = R @ rest_rot(sk, b).T; q.V = (q.V - j) @ D_ + sk.J[b]; q.bone = b

POSE = {'torso': rot(10, 0, 0), 'head': rot(-6, 26, -2), 'thigh1': rot(-4, 0, 4), 'thigh-1': rot(2, 0, -2), 'calf1': rot(4, 0, 0)}
_z = np.array((.25, .90, .35)); _z /= np.linalg.norm(_z); _y = np.array((-.7, .1, .7)); _y -= _z * (_y @ _z); _y /= np.linalg.norm(_y)
ik(sk, POSE, 1, (.185, .575, .190), (.8, -1, -.2), np.stack((np.cross(_y, _z), _y, _z), 1))
ik(sk, POSE, -1, (-.060, .425, .200), (-1, -.5, -.2), rot(0, 0, 0) @ rot(0, 100, 0) @ rot(0, 0, 0) @ rot(-78, 0, 0))
VIEW = dict(yaw=-10, h=1.18, cy=.53)
