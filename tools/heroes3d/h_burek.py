from common import *
NAME = 'burek'
MATS = dict(Skin='dc9468', Nose=('dc7f64', .55), Hair='2e211a', Brows='2a1b15', EyeWhite=('f4efe6', .25), Iris=('4a3020', .2), Pupil=('0c0a0a', .15), Lips='c8705e',
            Tee='2f2e33', Trousers='38383d', Apron='e6dfd0', Button=('c9a04a', .35, 1.), Hat='efece4', HatBand='e2ddd2', Shoe='c0ae90', ShoeSole='6f5a42', Tray=('9a9a96', .35, .9), Burek=('c9731f', .4), Filling='e8cf96')
S = 1.60
sk = Skel((0, .300, 0), (0, .370, 0), (0, .640, .004), (.060, .275, 0), (.074, .160, .004), (.080, .068, -.004), (.108, .550, -.006), .160, .135, 48)
HL = .112
TRAY = np.array((0, .405, .300))

def head():
    hs, hc = .158, (0, .782, .020); P = lambda f: place(f, hc, hs)
    def H(p): return p.moved(hc, hs)
    base = U(.18, ell((0, .32, -.10), (.60, .62, .70)), ell((0, -.26, .10), (.56, .66, .60)), ell((0, -.70, .52), (.38, .26, .34)), ell((.34, -.10, .42), (.22, .22, .22)), cap((.30, -.62, .10), (.12, -.74, .50), .20, .22), cap((0, .46, .52), (.36, .44, .40), .13, .10))
    base = D(.10, base, ell((.25, .24, .76), (.17, .14, .16))); base = D(.04, base, ell((0, -.74, .88), (.02, .10, .05)))
    out = [solid(P(base), (0, .60, -.13), (.12, .98, .18), 110, 500, 'Skin', 'head', uv='head', boost=1.4)]
    nose = U(.09, ell((0, -.04, 1.00), (.255, .22, .27)), ell((.21, -.09, .82), (.14, .12, .16)), cap((0, .28, .60), (0, .08, .84), .10, .16))
    out.append(solid(P(nose), (0, .72, .08), (.07, .86, .24), 56, 150, 'Nose', 'head', uv='head', boost=1.3))
    # one-sided smirk
    for y, r in ((-.372, .036), (-.426, .046)):
        half_ = on_face(base, [(0, y, r), (.15, y + .012, r * .95), (.35, -.29 if y > -.4 else -.315, r * .35)], .025); full = sym_path(half_)
        full = [(x, yy + (.055 * max(0, x) / .33 - .02 * max(0, -x) / .33), z, q) for x, yy, z, q in full]; out.append(H(tube(full, 5, 'Lips', 'head', flat=.8, up=(0, 1, 0), boost=1.3)))
    out += ears(hc, hs, (.70, -.02, -.10), .44, (0, -30, 8))
    z = lambda x, y: zsurf(base, x, y)
    for s in (1, -1):
        e = (s * .25, .235, .575); out.append(H(eye(e, .165, (0, s * 4), ir=.5, pr=.24))); out.append(H(lid(e, .165, 19, s * -6, yaw=s * 6, th=1.13))); out.append(H(lid(e, .165, 26, s * 3, upper=False, yaw=s * 6, th=1.12)))
        out.append(H(tube([(s * a, b, z(a, b) + .02, r) for a, b, r in ((.08, .485, .045), (.22, .555, .062), (.38, .54, .052), (.45, .47, .012))], 5, 'Brows', 'head')))
    hair = I(.02, off(ell((0, .32, -.10), (.60, .62, .70)), .055), lambda q: np.maximum(-(q @ np.array((0, .74, -.67), np.float32) - .17), -(q[:, 1] + .22 - .25 * (q[:, 2] > -.25))))
    out.append(solid(P(hair), (0, .72, -.13), (.115, .95, .13), 60, 130, 'Hair', 'head', uv='head'))
    for x, y, zz, dx, dy, dz in ((-.34, .74, .46, -.06, -.20, .10), (-.14, .80, .54, -.05, -.18, .12), (.08, .80, .54, .06, -.18, .12), (.30, .75, .48, .10, -.20, .10), (.60, .30, -.30, .20, -.16, -.10), (-.60, .30, -.30, -.20, -.16, -.10), (.3, -.05, -.72, .06, -.24, -.10), (-.3, -.05, -.72, -.06, -.24, -.10)):
        a = np.array((x, y, zz)); d = np.array((dx, dy, dz)); out.append(H(tube([(*(a - d * .4), .09), (*(a + d * .5), .075), (*(a + d * 1.1), 0.)], 4, 'Hair', 'head', flat=.55)))
    # baker's hat, pushed back
    R = (-14, 0, 0)
    out.append(H(lathe([(-.10, .66), (.13, .69)], 14, 'HatBand', 'head', caps=(False, False)).moved((0, .74, -.06), 1., R)))
    puff = U(.12, ell((0, .30, -.04), (.80, .30, .84)), ell((.28, .46, .16), (.40, .24, .42)), ell((.24, .44, -.36), (.42, .26, .40)), ell((0, .52, -.05), (.40, .20, .42)))
    puff = I(.03, puff, half((0, -1, 0), -.10)); puff = disp(puff, lambda q: .024 * np.sin(9 * np.arctan2(q[:, 0], q[:, 2] + .04)))
    q = solid(place(puff, (0, .74, -.06), 1., R), (0, .5, -1.1), (1., 1.6, 1.), 60, 200, 'Hat', 'head', uv='head'); out.append(H(q))
    return out

def make():
    T = [(.262, .098, .076, .086, 0, 2.3, 0, 'Trousers'), (.305, .103, .080, .086, 0, 2.3, 0, 'Trousers'), (.345, .100, .080, .078, 0, 2.3, 0, 'Tee'), (.400, .102, .082, .076, 0, 2.3, 0, 'Tee'), (.468, .112, .080, .078, 0, 2.4, 0, 'Tee'), (.510, .118, .078, .080, 0, 2.4, 0, 'Tee'), (.550, .114, .072, .076, -.002, 2.3, 0, 'Tee'),
         (.588, .084, .056, .064, -.004, 2.2, -.004, 'Tee'), (.612, .060, .050, .054, -.002, 2., -.010, 'Tee'), (.613, .053, .045, .049, 0, 2., -.010, 'Skin'), (.640, .048, .046, .046, .004, 2., 0, 'Skin'), (.700, .048, .048, .046, .012, 2., 0, 'Skin')]
    LG = [(.230, .064, .000, .063, .072, 'Trousers'), (.202, .068, .002, .060, .070, 'Trousers'), (.180, .072, .004, .057, .066, 'Trousers'), (.160, .074, .005, .057, .066, 'Trousers'), (.138, .076, .002, .059, .067, 'Trousers'), (.112, .079, -.002, .057, .064, 'Trousers'),
          (.092, .080, -.003, .055, .062, 'Trousers'), (.091, .080, -.003, .062, .069, 'Trousers'), (.064, .080, -.003, .061, .068, 'Trousers'), (.068, .080, -.003, .036, .040, 'Trousers')]
    a, w = sk.lu, sk.lu + sk.lf
    AR = [(.022, .052, .042, 'Tee'), (.058, .053, .049, 'Tee'), (.078, .052, .049, 'Tee'), (.079, .057, .054, 'Tee'), (.100, .057, .054, 'Tee'), (.098, .043, .042, 'Skin'), (a - .024, .040, .039, 'Skin'), (a, .040, .039, 'Skin'), (a + .028, .049, .046, 'Skin'), (a + .064, .046, .043, 'Skin'), (w - .016, .029, .026, 'Skin')]
    p = B.body(sk, T, LG, AR, 4)
    parts = [p, *head()]
    # apron: bib on the chest grid + skirt panel wrapped round the front
    def bib(v, j, i, s): return np.array((s * .074 if i == 6 else v[0], v[1], v[2] + .002))
    parts.append(shell(p, (2, 6), (6, 8), lambda j, i: .009, 'Apron', .004, shape=bib))
    rows = []
    for y, rx, rz in ((.372, .112, .092), (.330, .121, .100), (.275, .128, .110), (.220, .134, .118), (.165, .142, .126)):
        rows.append([(rx * math.sin(t), y - .010 * math.cos(t) * (y < .2), rz * math.cos(t) * (1 + .03 * math.cos(6 * t) * (y < .3))) for t in np.radians(np.linspace(-112, 112, 13))])
    q = sheet(rows, 'Apron', thick=.004); W = sk.weights(q.V); f = .92 * sm(.36, .23, q.V[:, 1])[:, None]; pel = rigid(len(q.V), 'pelvis')
    lr = sm(-.10, .10, q.V[:, 0])[:, None]; W = pel * (1 - f) + f * (rigid(len(q.V), 'thigh1') * lr + rigid(len(q.V), 'thigh-1') * (1 - lr)); q.W = clean(W); parts.append(q)
    for s in (1, -1):
        parts.append(ribbon([(s * .066, .545, .080), (s * .066, .580, .066), (s * .062, .612, .036), (s * .058, .624, .0), (s * .052, .616, -.040), (s * .046, .570, -.076)], (-s * .013, 0, 0), .004, 'Apron', 'torso'))
        parts.append(lathe([(-.003, .011), (.004, .009)], 7, 'Button', 'torso').moved((s * .066, .540, .087), 1., (80, 0, 0)))
        hand(sk, s, HL, weld=p, wr=.205)
        parts.append(shoe([(0, .046, -.060, .132, 'ShoeSole'), (.020, .049, -.064, .138, 'ShoeSole'), (.021, .046, -.060, .134, 'Shoe'), (.052, .045, -.056, .124, 'Shoe'), (.072, .038, -.050, .078, 'Shoe'), (.090, .036, -.046, .040, 'Shoe')], sk, s, 14))
    # burek in its tray, carried in front of the chest
    R = .185
    tray = lathe([(0, R * .88), (.034, R), (.034, R * 1.05), (.040, R * 1.05), (.040, R * .985), (.008, R * .87)], 20, 'Tray', None)
    def pastry(P_):
        r = np.sqrt(P_[:, 0] ** 2 + P_[:, 2] ** 2); th = np.arctan2(P_[:, 2], P_[:, 0]); d = np.full(len(P_), 9., np.float32)
        for k, rr in enumerate((.142, .092, .044)): d = np.minimum(d, np.sqrt((r - rr) ** 2 + ((P_[:, 1] - .028) * 1.0) ** 2) - .0265 - .0016 * np.sin(th * (13 - 4 * k)))
        return d
    d_, q_ = np.array((.35, 0, .94), np.float32), np.array((.94, 0, -.35), np.float32); n1, n2 = q_ * .94 - d_ * .34, -q_ * .94 - d_ * .34
    cutw = lambda P_: np.maximum(P_ @ n1, P_ @ n2)
    bu = solid(D(0, pastry, cutw), (-.18, 0, -.18), (.18, .06, .18), 92, 420, 'Burek', None, sym=False)
    N = B.normals(bu.V, bu.F)
    for k, f in enumerate(bu.F):
        v = bu.V[list(f)]; n = np.cross(v[1] - v[0], v[2] - v[0]); n /= np.linalg.norm(n) + 1e-12
        if max(abs(n @ n1), abs(n @ n2)) > .9 and abs(n[1]) < .35 and min(abs(v.mean(0) @ n1), abs(v.mean(0) @ n2)) < .006: bu.mat[k] = 'Filling'
    for q in (tray, bu): q.moved(TRAY, 1., (6, 0, 0)); q.bone = 'torso'
    return parts, {'burek_tray': [tray, bu]}

POSE = {'head': rot(-6, 24, -3), 'thigh1': rot(0, 0, 4), 'thigh-1': rot(0, 0, -4)}
for _s in (1, -1): ik(sk, POSE, _s, (_s * .222, .435, .215), (_s, -.7, -.5), rot(0, _s * -20, 0) @ rot(-80, 0, 0) @ rot(0, _s * -60, 0))
VIEW = dict(yaw=-14, h=1.20, cy=.53, pitch=10)
