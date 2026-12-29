"""The bronze horseman of the main square, sculpted from photographs: about 100,000 faces.

    mesh() -> [(vertices, triangles, normals, colours)] with x forward, y up, z to the rider's right, in metres above the plate

Every body part is a distance field: bones and muscles are capsules and ellipsoids that melt into each other, folds, strands and
straps are laid over them. Marching cubes turn a field into a surface, a simplifier spends the faces where the shape bends.
"""
import numpy as np

UNIT = 1.13                                                 # metres per 100 pixels of the side photograph
BRONZE, DARK, PATINA, WORN = (112, 86, 60), (52, 42, 34), (92, 108, 94), (146, 112, 74)


def P(x, y, s=0.):
    """A point of the side photograph (taken 30 degrees from below) that lies s to the rider's right."""
    return np.array([(x-485)/100, ((1085-y)/100-.5*s)/.87+.29, s])


def unit(v):
    v = np.asarray(v, float)
    return v/np.linalg.norm(v)


def spline(pts, n=10):
    """Catmull-Rom through points of any width"""
    p = np.asarray(pts, float)
    p = np.vstack([2*p[0]-p[1], p, 2*p[-1]-p[-2]])
    t = np.linspace(0, 1, n, endpoint=False)[:, None]
    out = [.5*(2*b+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(3*b-a-3*c+d)*t**3) for a, b, c, d in zip(p, p[1:], p[2:], p[3:])]
    return np.vstack([*out, p[-2:-1]])


class Field:
    def __init__(self, lo, hi, step):
        self.lo, self.step = np.asarray(lo, float), step
        n = np.ceil((np.asarray(hi)-self.lo)/step).astype(int)+1
        self.ax = [self.lo[i]+np.arange(n[i])*step for i in range(3)]
        self.d = np.full(n, .5, np.float32)

    def box(self, lo, hi, pad):
        s = tuple(slice(*np.clip([int((l-pad-a[0])/self.step), int((h+pad-a[0])/self.step)+2], 0, len(a))) for l, h, a in zip(lo, hi, self.ax))
        return s, np.stack(np.meshgrid(*(a[k] for a, k in zip(self.ax, s)), indexing="ij"), -1).astype(np.float32)

    def add(self, s, d, k=.1):
        """melt a shape in"""
        a = self.d[s]
        h = np.maximum(k-np.abs(a-d), 0)/k
        self.d[s] = np.minimum(a, d)-h*h*k/4

    def cut(self, s, d, k=.05):
        a = self.d[s]
        h = np.maximum(k-np.abs(a+d), 0)/k
        self.d[s] = np.maximum(a, -d)+h*h*k/4

    def ball(self, c, r, k=.1, ax=None, side=None, cut=False):
        """ellipsoid with radii r along ax, up, side"""
        c, r = np.asarray(c, float), np.broadcast_to(np.asarray(r, float), 3)
        s, X = self.box(c-r.max(), c+r.max(), k+.06)
        q = X-c
        if ax is not None:
            e0 = unit(ax)
            e2 = unit(np.cross(e0, np.cross((0, 0, 1.) if side is None else side, e0)))
            q = np.stack([q@e0, q@np.cross(e2, e0), q@e2], -1)
        a, b = np.linalg.norm(q/r, axis=-1), np.linalg.norm(q/(r*r), axis=-1)
        (self.cut if cut else self.add)(s, a*(a-1)/np.maximum(b, 1e-6), k)

    def tube(self, pts, r, k=.1, wide=1., wave=None, cut=False, n=10):
        """round bar along a curve; r per point; wide: how much broader across z; wave(t, angle): relief"""
        pts = np.asarray(pts, float)
        r = np.broadcast_to(np.asarray(r, float), len(pts))
        q = np.column_stack([pts, r])
        if len(pts) > 2:
            q = spline(q, n)
        m = float(q[:, 3].max())*max(wide, 1)
        s, X = self.box(q[:, :3].min(0)-m, q[:, :3].max(0)+m, k+.1)
        if 0 in X.shape:
            return
        best, T, A = np.full(X.shape[:3], 9e9, np.float32), None, None
        T, A = np.zeros_like(best), np.zeros_like(best)
        for i, (a, b) in enumerate(zip(q, q[1:])):
            u = b[:3]-a[:3]
            t = np.clip(((X-a[:3])@u)/max(u@u, 1e-9), 0, 1)
            v = X-a[:3]-t[..., None]*u
            v[..., 2] /= wide
            d = np.sqrt((v*v).sum(-1))-(a[3]+t*(b[3]-a[3]))
            w = d < best
            best[w] = d[w]
            if wave:
                T[w] = ((i+t)/(len(q)-1))[w]
                A[w] = np.arctan2(v@np.cross((0, 0, 1.), unit(u)), v[..., 2])[w]
        if wave:
            best = best-wave(T, A)
        (self.cut if cut else self.add)(s, best.astype(np.float32), k)

    def slab(self, c, half, ax, up, k=.03, edge=.015):
        """rounded box: half sizes along ax, up and their cross"""
        c, e0 = np.asarray(c, float), unit(ax)
        e2 = unit(np.cross(e0, up))
        e1 = np.cross(e2, e0)
        m = np.linalg.norm(half)
        s, X = self.box(c-m, c+m, k+.05)
        q = np.abs(np.stack([(X-c)@e for e in (e0, e1, e2)], -1))-(np.asarray(half)-edge)
        self.add(s, np.linalg.norm(np.maximum(q, 0), axis=-1)+np.minimum(q.max(-1), 0)-edge, k)

    def at(self, p):
        from scipy.ndimage import map_coordinates
        return map_coordinates(self.d, ((np.asarray(p)-self.lo)/self.step).T, order=1, mode="nearest")

    def mesh(self, faces):
        import fast_simplification
        from skimage.measure import marching_cubes
        v, f, _, _ = marching_cubes(self.d, 0.)
        v = v*self.step+self.lo
        v, f = fast_simplification.simplify(v.astype(np.float32), f.astype(np.int32), target_count=min(faces, len(f)-1), agg=4)
        h = self.step
        n = np.stack([self.at(v+e)-self.at(v-e) for e in np.eye(3)*h], -1)
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        flat = np.cross(v[f[:, 1]]-v[f[:, 0]], v[f[:, 2]]-v[f[:, 0]])
        turn = (flat*n[f].mean(1)).sum(1) < 0
        f[turn] = f[turn][:, ::-1]
        hollow = self.at(v+n*.09)-.09                       # under zero where the surface folds in
        return v, f, n, hollow


def horse():
    m = Field((-4.7, -.1, -1.5), (4.9, 10.6, 1.5), .026)
    ax = unit(P(650, 520)-P(300, 745))

    def groove(pts, r, k=.2):
        """shallow furrow in the skin along points seen from the side"""
        q = []
        for x, y, z in pts:
            w = np.linspace(1.45, .1, 136)
            d = m.at(np.column_stack([np.full(136, x), np.full(136, y), w*z]))
            q.append((x, y, (w[int(np.argmax(d < 0))]+.012)*z))
        m.tube(q, r, k, cut=True)
    # trunk
    m.ball(P(312, 748), (1.28, 1.18, .86), .2, ax)
    m.ball(P(455, 672), (1.5, 1.12, .92), .5, ax)
    m.ball(P(560, 600), (1.25, 1.2, .9), .5, ax)
    m.ball(P(640, 520), (.95, 1.05, .82), .45, ax)
    m.tube([P(400, 760), P(520, 690), P(640, 610)], [.55, .6, .5], .4)
    # neck
    m.tube([P(590, 500), P(545, 420), P(528, 330), P(505, 278)], [1., .76, .52, .33], .4, wide=.64)
    m.tube([P(500, 500), P(478, 400), P(486, 310), P(502, 262)], [.34, .26, .2, .15], .2, wide=.8)
    for z in (-1, 1):
        m.tube([P(520, 290, .3*z), P(570, 400, .42*z), P(650, 470, .45*z)], [.12, .2, .22], .22)                     # long muscle from jaw to breast
        m.tube([P(500, 330, .3*z), P(520, 430, .5*z), P(585, 500, .66*z)], [.16, .26, .3], .25)
        m.tube([P(545, 520, .72*z), P(610, 480, .72*z)], [.32, .3], .25)                                             # shoulder blade
        m.tube([P(560, 560, .74*z), P(655, 560, .7*z), P(700, 545, .6*z)], [.3, .36, .32], .25)                      # upper arm
        m.ball(P(668, 505, .42*z), (.42, .5, .4), .16, ax)                                                           # breast
        m.tube([P(330, 660, .55*z), P(270, 700, .74*z), P(250, 780, .74*z), P(290, 850, .7*z)], [.3, .36, .34, .3], .2)       # croup
        m.tube([P(370, 690, .7*z), P(345, 770, .82*z), P(350, 850, .74*z)], [.3, .36, .3], .16)
        m.tube([P(405, 710, .6*z), P(400, 790, .74*z), P(385, 850, .68*z)], [.26, .32, .28], .16)                    # thigh and stifle
        for i in range(4):                                  # folds of the taut hindquarter
            groove([P(222+34*i, 712+7*i)*(1, 1, 0)+(0, 0, z), P(232+32*i, 780+4*i)*(1, 1, 0)+(0, 0, z), P(275+24*i, 842-2*i)*(1, 1, 0)+(0, 0, z)], [.02, .06, .015], .16)
        for i in range(6):                                  # ribs under the skin
            c = P(445+27*i, 700-19*i)+(0, 0, z)
            groove([c+(-.1, .3, 0), c, c+(.16, -.4, 0)], [.01, .03, .01], .22)
        groove([P(x, y)+(0, 0, z) for x, y in ((585, 540), (560, 610), (545, 655))], [.02, .06, .02])
        groove([P(x, y)+(0, 0, z) for x, y in ((622, 450), (655, 520), (640, 575))], [.02, .06, .02])
        groove([P(x, y)+(0, 0, z) for x, y in ((545, 300), (585, 390), (650, 440))], [.015, .05, .02])
    m.tube([P(700, 440), P(716, 510), P(700, 575)], [.02, .06, .02], .2, cut=True)
    # forelegs: the right one higher and further out
    for z, pts in ((1, [(690, 540), (762, 508), (822, 482), (862, 528), (893, 588), (906, 618), (902, 650)]),
                   (-1, [(655, 620), (725, 602), (786, 588), (800, 640), (799, 692), (790, 718), (778, 752)])):
        S = [.55, .5, .46, .44, .42, .42, .42]
        q = [P(x, y, s*z) for (x, y), s in zip(pts, S)]
        m.tube(q[:3], [.5, .36, .27], .2)
        m.tube([q[0]+(.1, .12, .1*z), q[1]+(-.05, .1, .12*z), q[2]+(-.1, .02, .06*z)], [.26, .24, .1], .1)          # muscles of the forearm
        m.tube([q[0]+(0, -.2, .02*z), q[1]+(-.05, -.16, .05*z), q[2]+(-.16, -.08, 0)], [.26, .2, .1], .1)
        m.ball(q[2], (.3, .27, .25), .12, q[2]-q[1])
        m.ball(q[2]+unit(q[2]-q[3])*.05+unit(q[2]-q[1])*.13, (.2, .17, .2), .1)
        m.tube(q[2:6], [.23, .17, .15, .2], .12)
        back = unit(np.cross(unit(q[4]-q[3]), (0, 0, 1.)))
        back = back if back[0] < 0 else -back
        m.tube([q[3]+back*.12, q[4]+back*.12, q[5]+back*.1], [.06, .055, .08], .05)                                  # tendon
        for w in (-1, 1):
            m.tube([q[3]+(0, 0, .12*w), q[4]+(0, 0, .12*w)], [.045, .04], .06)
        m.ball(q[5], (.2, .2, .19), .1)
        m.ball(q[5]+back*.14, (.1, .12, .11), .08)
        hoof(m, q[5], q[6], back)
    # hind legs, knees bent, hoofs flat on the plate
    for z, pts in ((1, [(385, 800), (350, 868), (308, 908), (345, 975), (392, 1030)]), (-1, [(350, 800), (312, 890), (268, 942), (300, 1000), (345, 1040)])):
        q = [P(x, y, s*z) for (x, y), s in zip(pts, (.62, .6, .55, .52, .5))]
        q[-1][1] = .5
        m.tube(q[:3], [.62, .42, .27], .2)
        m.tube([P(300, 830, .66*z), q[1]+(-.2, 0, .08*z), q[2]+(-.1, .1, 0)], [.34, .24, .11], .14)
        m.tube([q[0]+(.2, 0, .12*z), q[1]+(.16, .05, .14*z), q[2]+(.12, .16, .06*z)], [.3, .22, .1], .1)
        m.ball(q[2], (.3, .27, .22), .12, (.5, .8, 0))
        m.ball(q[2]+(-.2, .02, 0), (.17, .16, .13), .1)                                                             # point of the hock
        m.tube([q[1]+(-.32, .12, 0), q[2]+(-.2, .06, 0)], [.09, .09], .07)
        m.tube(q[2:], [.24, .175, .2], .12)
        for w in (-1, 1):
            m.tube([q[2]+(.1, -.1, .12*w), q[3]+(0, 0, .13*w), q[4]+(-.05, .1, .1*w)], [.05, .045, .05], .06)
        m.tube([q[3]+(-.12, -.06, 0), q[4]+(-.14, .06, 0)], [.06, .09], .05)
        hoof(m, q[4], q[4]+(.36, -.3, 0), np.array((-.8, -.3, 0)), .11)
    # tail: heavy twisted strands down to the plate
    t = [P(232, 706), P(178, 722), P(128, 768), P(104, 862), P(98, 960), P(100, 1040), P(128, 1096)]
    m.tube(t, [.3, .3, .4, .44, .44, .4, .22], .12, wide=.95, n=14, wave=lambda t, a: np.minimum(t*8, 1)*(.075*np.sin(5*a+26*t+1.6*np.sin(9*t))+.035*np.sin(11*a-17*t)))
    for j in range(9):
        a, r = j*.7, .36
        q = [c+(r*np.cos(a+1.1*i)*(.5 if i < 2 else 1), .1*np.sin(j), r*np.sin(a+1.1*i)*(.5 if i < 2 else 1)) for i, c in enumerate(t[1:])]
        m.tube(q, [.05, .12, .14, .14, .12, .04], .05, n=14, wave=lambda t, a: .022*np.sin(4*a+20*t))
    # mane: upright comb of locks along the crest
    crest = spline([P(480, 520), P(452, 440), P(454, 340), P(470, 272), P(502, 240)], 8)
    rng = np.random.default_rng(4)
    for i, c in enumerate(crest):
        d = unit(np.cross(crest[min(i+1, len(crest)-1)]-crest[max(i-1, 0)], (0, 0, 1.)))
        d = d if d[0] < 0 or i > 30 else -d
        L = (.5+.09*rng.random())*min(1, .3+(len(crest)-1-i)*.07)
        c = c+d*(.62-np.linspace(0, .9, 91)[int(np.argmax(m.at(c+d*(.62-np.linspace(0, .9, 91))[:, None]) < 0))])     # root on the skin
        for z in (-1, 0, 1):
            w = np.array((0, -.03, .09*z))
            m.tube([c-d*.25+w, c+d*L*.55+w*1.2+(0, .02*rng.random(), 0), c+d*(L-.05*abs(z))+w*.9+(0, -.08, 0)], [.1, .075, .04], .02, n=5)
    # saddle cloth and straps follow the skin of the horse
    skin = m.d.copy()
    X = np.stack(np.meshgrid(*m.ax, indexing="ij"), -1).astype(np.float32)
    up = unit(np.cross((0, 0, 1.), ax))
    c = P(425, 640)
    u, v = (X-c)@ax.astype(np.float32), (X-c)@up.astype(np.float32)
    z = X[..., 2]
    fold = .055*np.sin(8*u-3*v+.8*np.sin(3*v))*np.clip(-v, 0, 1)
    low = -.82-.6*u-.05*np.sin(8*u-3*v)                     # the hem hangs level, in waves
    region = np.maximum(np.maximum(-.55-.4*np.maximum(v, 0)-u, u-.8), low-v)
    cloth = np.maximum(skin-.085-fold, region)
    hem = np.maximum(skin-.105-fold, np.abs(region+.03)-.025)
    m.d = np.minimum(m.d, np.minimum(cloth, hem)).astype(np.float32)
    w = (X-P(545, 610))@ax.astype(np.float32)
    girth = np.maximum(skin-.035, np.abs(w)-.09)
    k = (X-P(630, 462))@unit((.35, .94, 0)).astype(np.float32)
    breast = np.maximum(np.maximum(skin-.035, np.abs(k+.12*np.abs(z))-.05), -(X[..., 0]-P(520, 0)[0]))
    m.d = np.minimum(m.d, np.minimum(girth, breast)).astype(np.float32)
    return m


def hoof(m, a, b, back, r=.12):
    d = unit(b-a)
    m.tube([a, b], [.17, .19], .08)
    for j in range(9):                                      # hair over the crown of the hoof
        t = j*2*np.pi/9
        e = unit(np.cross(d, (0, 0, 1.)))
        o = e*np.cos(t)+np.array((0, 0, 1.))*np.sin(t)
        m.tube([a+d*.1+o*.15, a+d*.24+o*.215], [.05, .03], .03)
    e = -back
    s, X = m.box(np.minimum(a, b)-.5, np.maximum(a, b)+.7, .05)
    q = X-b
    t = q@d
    w = q-t[..., None]*d-(e*.09*1.)*np.clip(t+.1, 0, .5)[..., None]*2
    cone = np.sqrt((w*w).sum(-1))-(.215+.3*(t+.1))
    m.add(s, np.maximum(cone, np.abs(t-.08)-.2), .03)


HEAD = 2.2
A = unit((1.3, -.95, -1.2))                                 # the horse looks to its left, over the shoulder of the rider
POLL = P(512, 262)


def frame(origin, x, up, k=1.):
    x = unit(x)
    z = unit(np.cross(x, up))
    return np.array(origin, float), np.stack([x, np.cross(z, x), z])*k


def horse_head():
    m = Field((-.75, -1.05, -.75), (2.45, 1.15, .75), .0125)
    m.ball((.32, .0, 0), (.52, .37, .27), .1)
    m.tube([(.45, .04, 0), (1.1, .06, 0), (1.8, .06, 0)], [.31, .245, .19], .15, wide=.8)
    m.tube([(.35, .27, 0), (.9, .235, 0), (1.62, .15, 0)], [.13, .1, .09], .12, wide=1.3)
    m.ball((1.95, .05, 0), (.27, .2, .19), .12)
    m.ball((2.1, -.03, 0), (.14, .13, .17), .08)
    m.tube([(.75, -.42, 0), (1.3, -.38, 0), (1.92, -.31, 0)], [.26, .15, .1], .12, wide=.75)
    m.ball((1.99, -.33, 0), (.15, .095, .12), .05)
    for z in (-1, 1):
        m.ball((.6, -.32, .15*z), (.47, .43, .13), .07)     # broad cheek
        m.tube([(.82, .0, .235*z), (1.12, -.02, .2*z), (1.45, -.03, .16*z)], [.05, .045, .03], .07)                  # cheek bone
        m.tube([(.46, .27, .23*z), (.64, .33, .27*z), (.82, .26, .25*z)], [.05, .06, .04], .06)                      # brow
        m.ball((.47, .16, .29*z), (.13, .1, .05), .08, cut=True)
        m.ball((.68, .2, .3*z), (.14, .1, .07), .05, cut=True)
        m.ball((.67, .19, .235*z), (.1, .095, .09), .012)
        m.tube([(.53, .17, .27*z), (.66, .285, .305*z), (.81, .2, .275*z)], [.02, .03, .02], .02)                    # lids
        m.tube([(.53, .165, .27*z), (.67, .1, .3*z), (.81, .18, .275*z)], [.015, .022, .015], .02)
        m.tube([(.55, .05, .27*z), (.68, .03, .28*z), (.8, .07, .26*z)], [.012, .018, .012], .04)
        m.tube([(1.78, .2, .13*z), (1.97, .22, .17*z), (2.09, .11, .17*z), (2.02, .02, .18*z)], [.03, .05, .045, .03], .04)     # flared nostril
        m.ball((1.97, .11, .2*z), (.1, .06, .07), .03, (1, .35, 0), cut=True)
        m.tube([(1.55, -.1, .16*z), (1.75, -.12, .17*z), (2.05, -.13, .15*z)], [.03, .045, .04], .05)                # lips
        m.tube([(1.55, -.25, .13*z), (1.8, -.27, .12*z), (2.03, -.26, .1*z)], [.03, .035, .03], .04)
        for q in ([(.85, -.2, .27*z), (1.1, -.12, .22*z), (1.35, .02, .19*z), (1.6, .05, .18*z)], [(1.1, -.12, .22*z), (1.3, -.16, .2*z), (1.5, -.14, .18*z)],
                  [(.9, .1, .25*z), (1.2, .1, .215*z), (1.45, .1, .19*z)]):
            m.tube(q, [.012, .017, .015, .01][:len(q)], .03)                                                         # veins
        m.tube([(.2, -.62, .2*z), (.55, -.78, .2*z), (.95, -.62, .18*z)], [.02, .05, .03], .08)
        e = np.array((-.2, .5, .06*z))                      # ears turned forward
        m.tube([(.1, .28, .16*z), (.02, .5, .2*z), (-.1, .78, .22*z), (-.16, .92, .2*z)], [.1, .125, .08, .015], .06)
        m.tube([(.12, .42, .21*z), (.06, .56, .25*z), (-.05, .76, .25*z)], [.04, .075, .03], .02, cut=True)
    m.tube([(1.5, -.185, 0), (1.8, -.2, 0), (2.4, -.215, 0)], [.03, .065, .1], .03, wide=2.2, cut=True)              # open mouth
    for z in np.linspace(-.1, .1, 6):
        m.slab((2.1-.9*z*z*4, -.155, z), (.02, .045, .018), (1, 0, 0), (0, 1, 0), .012, .008)
        m.slab((2.04-.9*z*z*4, -.262, z*.8), (.02, .035, .015), (1, 0, 0), (0, 1, 0), .012, .008)
    m.tube([(1.5, -.25, 0), (1.8, -.25, 0), (1.95, -.23, 0)], [.04, .05, .035], .02, wide=1.6)                       # tongue
    for z in (-.07, 0, .07):                                # forelock: a fan standing up between the ears
        for j, a in enumerate(np.linspace(-.5, 1.15, 9)):
            d = np.array((np.sin(a), np.cos(a), z*1.6))
            o, L = np.array((.1, .3, z)), .4-.05*(j % 2)-abs(z)
            m.tube([o, o+d*L*.6, o+d*L+(.03, -.02, 0)], [.05, .05, .024], .012, n=5)

    def skin(x, y, z, lift=0.):
        """the point of the cheek at x, y on side z"""
        w = np.linspace(.6, .02, 120)
        d = m.at(np.column_stack([np.full(120, x), np.full(120, y), w*z]))
        i = int(np.argmax(d < 0))
        return np.array((x, y, (w[i]+lift)*z))
    D1, D2 = (.2, .1), (1.42, -.24)
    over = lambda x, y, lift: np.array((x, y+lift, 0))
    todo = []
    for z in (-1, 1):
        for t in np.linspace(.09, .91, 15):
            todo.append(("ball", skin(D1[0]+(D2[0]-D1[0])*t, D1[1]+(D2[1]-D1[1])*t-.05*np.sin(np.pi*t), z, .022), .04))
        for c in (D1, D2):
            q = skin(*c, z, .015)
            todo += [("disc", q, .085), ("ball", q+(0, 0, .02*z), .035)]
        todo.append(("strap", [skin(D1[0]+(D2[0]-D1[0])*t, D1[1]+(D2[1]-D1[1])*t-.05*np.sin(np.pi*t), z, .004) for t in np.linspace(0, 1, 9)], .02))
        todo.append(("strap", [skin(*c, z, .008) for c in (D1, (.22, -.15), (.3, -.4), (.5, -.62), (.72, -.72))], .022))
        todo.append(("strap", [skin(*c, z, .008) for c in (D2, (1.5, -.05), (1.56, .1))]+[over(1.58, .235, .0)], .024))
        todo.append(("strap", [skin(*c, z, .008) for c in (D1, (.22, .22))]+[np.array((.2, .39, .1*z)), np.array((.2, .41, 0))], .024))
        q = skin(*D2, z, .03)                               # curled cheek pieces of the bit
        todo.append(("strap", [q, q+(.16, .03, .03*z), q+(.27, .16, .07*z), q+(.22, .3, .1*z), q+(.12, .3, .11*z)], .02))
        todo.append(("strap", [q, q+(.1, -.12, .03*z), q+(.24, -.16, .06*z), q+(.33, -.08, .08*z)], .018))
        todo.append(("ball", q+(.12, .3, .11*z), .035))
        todo += [("ball", q+(.05*j, -.1-.05*j, .03*z), .03) for j in range(4)]
    for kind, q, r in todo:
        if kind == "ball":
            m.ball(q, r, .008)
        elif kind == "disc":
            m.ball(q, (r, r, .03), .01)
        else:
            m.tube(q, r, .012, n=6)
    return m, frame(POLL, A, (0, 1, 0), HEAD/2.2)


def rider():
    m = Field((-2.7, 3.2, -2.2), (1.9, 9.8, 1.75), .021)
    hip, chest, neck = P(385, 590), P(352, 432), P(333, 355)
    up = unit(chest-hip)
    fwd = np.cross(up, (0, 0, 1.))
    at = lambda h, f=0., s=0.: hip+up*h+fwd*f+np.array((0, 0, s))
    H = float(np.linalg.norm(chest-hip))
    # cuirass shaped like a body
    m.ball(at(H*.98), (.53, .64, .62), .1, fwd)
    m.ball(at(H*.5, .02), (.47, .76, .52), .3, fwd)
    m.ball(at(.05), (.47, .42, .52), .2, fwd)
    for z in (-1, 1):
        m.ball(at(H*1.06, .37, .22*z), (.17, .24, .25), .07, fwd)                                                     # breast plates
        for j in range(3):
            m.ball(at(H*(.74-.19*j), .43-.02*j, .115*z), (.09, .15, .105), .05, fwd)
        m.tube([at(H*.8, .34, .33*z), at(H*.5, .34, .35*z), at(H*.25, .32, .28*z)], [.08, .1, .07], .08)
        m.tube([at(H*1.1, -.28, .22*z), at(H*.8, -.33, .27*z), at(H*.45, -.28, .2*z)], [.17, .18, .12], .12)         # back
        m.tube([at(H*1.3, 0, .16*z), at(H*1.27, 0, .45*z)], [.2, .19], .12)                                          # shoulders
        m.tube([at(H*1.42, .05, .2*z), at(H*1.3, .32, .27*z), at(H*1.13, .42, .28*z)], [.06, .07, .06], .02)         # shoulder straps
    m.ball(at(H*1.1, .53), (.05, .09, .09), .02, fwd)
    m.tube([at(H*.98, -.36), at(H*.6, -.36), at(H*.25, -.3)], [.03, .04, .03], .1, cut=True)
    # belt with a knot, two rows of leather strips
    ringp = lambda h, a, r: at(h, r*.93*np.cos(a), r*1.08*np.sin(a))
    m.tube([ringp(.36, a, .53) for a in np.linspace(0, 2*np.pi, 17)], .055, .02, n=3)
    m.tube([ringp(.27, a, .55) for a in np.linspace(0, 2*np.pi, 17)], .03, .015, n=3)
    m.ball(ringp(.36, 0, .58), (.06, .09, .1), .02, fwd)
    m.ball(at(-.02), (.62, .42, .72), .1, fwd)                                                                        # tunic
    for row, (n, top, long, spread) in enumerate(((22, .26, .86, .42), (22, .32, .46, .28))):
        for j in range(n):
            a = 2*np.pi*(j+.5*row)/n
            o, f = ringp(top, a, .52+.05*row), abs(np.cos(a/2-np.pi/2))
            side = abs(np.sin(a))
            e = ringp(top-long*(1-.42*side*(1-row)), a, .57+.06*row+spread*(1+.5*side))
            if np.cos(a) > .5:                              # in front they lie on the thighs
                e = e+fwd*.24+up*.2
            d = unit(e-o)
            L = np.linalg.norm(e-o)/2
            m.slab((o+e)/2, (L, .032, .088), d, o-at(top), .006, .012)
            m.ball(o+(e-o)*.88+unit(np.cross(np.cross(d, o-at(top)), d))*.035, .05, .008)
    # legs
    for z in (-1, 1):
        hipj, knee, ank = at(-.02, .1, .36*z), P(592, 566, 1.12*z) if z > 0 else P(565, 640, -1.12), P(523, 712, 1.2*z) if z > 0 else P(487, 790, -1.12)
        if z < 0:
            knee, ank = P(592, 566, 1.12)*(1, 1, -1), P(523, 712, 1.2)*(1, 1, -1)
        mid = (hipj+knee)/2
        m.tube([hipj, mid+(0, .05, .06*z), knee], [.46, .38, .235], .12)
        m.tube([hipj+(.1, .2, .1*z), mid+(.05, .22, .1*z), knee+(-.12, .14, .02*z)], [.2, .23, .1], .1)
        m.tube([hipj+(.2, -.1, .2*z), mid+(.1, -.02, .27*z), knee+(-.16, -.02, .13*z)], [.18, .2, .09], .09)
        m.ball(knee+(.05, .02, 0), (.2, .22, .19), .07)
        m.ball(knee+(.15, .03, .02*z), (.09, .12, .11), .05)
        shin = unit(ank-knee)
        rear = unit(np.cross(shin, (0, 0, 1.)))
        rear = rear if rear[0] < 0 else -rear
        m.tube([knee, (knee*.6+ank*.4), ank], [.2, .195, .115], .08)
        m.tube([knee+rear*.1+shin*.12, knee+rear*.17+shin*.42, knee+rear*.09+shin*.85], [.12, .19, .07], .08)        # calf
        m.tube([knee-rear*.12+shin*.1, knee-rear*.12+shin*.6, ank-rear*.06], [.07, .05, .04], .07)                   # shin
        foot = unit((.78, -.62, .12*z))
        toe = ank+foot*.72+(0, -.1, 0)
        heel = ank-foot*.12+(0, -.1, 0)
        flat = unit(np.cross(np.cross(foot, (0, 1, 0)), foot))
        m.tube([ank, ank+foot*.3+flat*-.06, toe], [.14, .125, .08], .08, wide=1.2)
        m.ball(heel, (.13, .13, .11), .07)
        for w in (-1, 1):
            m.ball(ank+(0, 0, .1*w), .055, .05)
        lat = np.cross(foot, flat)
        for j in range(5):
            a = toe+lat*(-.11+.055*j)*z+foot*(.04-.012*j*j*.6)
            m.tube([a-foot*.08, a+foot*.05-flat*.03], [.045-.004*j, .035-.003*j], .015)
        s0 = (heel+toe)/2-flat*.12+foot*.03
        m.slab(s0, (.5, .035, .145), foot, flat, .015, .03)                                                          # sole
        for t in (.12, .3, .48):
            c = ank+foot*t-flat*.03
            m.tube([c-lat*.17-flat*.08, c+flat*(.14-.1*t), c+lat*.17-flat*.08], .03, .012, n=6)
        for t in (.0, .1, .2):
            c = ank-shin*t
            m.tube([c+(.13+.12*t)*(rear*np.cos(a)+np.cross(shin, rear)*np.sin(a)) for a in np.linspace(0, 2*np.pi, 9)], .028, .012, n=4)
        m.tube([ank-rear*.1+foot*.05, ank-shin*.25-rear*.14], .03, .012)
    # sword arm, stretched forward and up
    sh, el, wr = at(H*1.2, .06, .62), P(488, 312, .82), P(566, 268, .95)
    m.ball(sh+(.05, .02, .02), (.3, .27, .27), .12, el-sh)
    m.tube([sh, (sh+el)/2, el], [.22, .185, .15], .1)
    m.tube([sh+(.1, .12, 0), (sh+el)/2+(0, .1, .03), el+(-.05, .04, 0)], [.09, .13, .06], .07)
    m.tube([sh+(.1, -.1, 0), (sh+el)/2+(0, -.1, -.02), el+(-.05, -.05, 0)], [.09, .12, .06], .07)
    m.tube([el, el*.6+wr*.4, wr], [.16, .155, .085], .08)
    m.tube([el+(-.02, .09, .04), el*.6+wr*.4+(0, .07, .04), wr], [.06, .09, .04], .06)
    grip = P(590, 252, .97)
    blade = unit(P(640, 55, 1.05)-P(590, 252, .97))
    fist(m, wr, grip, blade, 1)
    # left arm holds the reins out to the side
    sl, ell, wl = at(H*1.2, .0, -.62), at(H*.72, .1, -1.12), at(H*.93, .72, -1.4)
    m.ball(sl+(0, .02, -.02), (.28, .28, .27), .12, ell-sl)
    m.tube([sl, (sl+ell)/2, ell], [.22, .185, .15], .1)
    m.tube([sl+(.1, 0, 0), (sl+ell)/2+(.1, .02, 0), ell+(.05, .05, 0)], [.09, .13, .06], .07)
    m.tube([ell, ell*.6+wl*.4, wl], [.16, .155, .085], .08)
    hand = wl+unit(wl-ell)*.17
    fist(m, wl, hand, unit((.15, .9, .35)), -1)
    # leather strips over both shoulders
    for o, e in ((sh, el), (sl, ell)):
        d = unit(e-o)
        a0 = unit(np.cross(d, (0, .3, 1.)))
        b0 = np.cross(d, a0)
        for row, (r, l0, l1) in enumerate(((.31, .02, .42), (.35, -.12, .22))):
            for j in range(13):
                n = a0*np.cos(j*2*np.pi/13+row*.24)+b0*np.sin(j*2*np.pi/13+row*.24)
                m.slab(o+d*(l0+l1)/2+n*(r-.03), ((l1-l0)/2, .024, .07), d+n*.1, n, .01, .018)
    # cloak: rolled over the shoulders, tied in front, falling in folds behind the back onto the horse
    m.tube([at(H*1.36, .1, .5), at(H*1.42, .3, .2), at(H*1.36, .38, 0), at(H*1.42, .3, -.2), at(H*1.36, .1, -.5)], [.1, .13, .11, .13, .1], .05,
           wave=lambda t, a: .02*np.sin(4*a+9*t))
    m.ball(at(H*1.33, .42), (.1, .1, .12), .03, fwd)
    m.tube([at(H*1.34, .02, .55), at(H*1.38, -.32, .28), at(H*1.36, -.4, 0), at(H*1.38, -.32, -.28), at(H*1.34, .02, -.55)], [.12, .15, .16, .15, .12], .06,
           wave=lambda t, a: .025*np.sin(5*a+14*t))
    back = [at(H*1.3, -.42), P(272, 440), P(258, 520), P(262, 600), P(268, 668)]
    m.tube(back, [.14, .17, .19, .21, .16], .05, wide=2.9, n=8)
    for j in range(8):
        z = -.5+j/7
        w = .1*np.sin(j*2.4)
        q = [b+(-.12-.04*np.cos(j*1.9+i), 0, z*(.75+.13*i)+.05*np.sin(i*1.7+j)) for i, b in enumerate(back)]
        m.tube(q, [.05, .085+.02*(j % 2), .09, .1, .05], .05, n=8)
    # scabbard on the left hip
    m.tube([at(.3, .1, -.62), at(-.3, -.25, -.95), at(-.95, -.6, -1.15)], [.075, .07, .05], .02)
    m.ball(at(-.98, -.62, -1.16), .07, .02)
    return m, grip, blade, hand


def fist(m, wrist, g, blade, z):
    """hand closed round a bar along blade"""
    d = unit(g-wrist)
    out = unit(np.cross(blade, d))
    d = np.cross(out, blade)
    m.tube([wrist, g-d*.06], [.09, .12], .06)
    m.ball(g-d*.05-out*.02, (.15, .12, .1), .05, blade, side=out)
    for j in range(4):
        c = g+blade*(.105-.07*j)
        q = [c-out*.1*z-d*.02, c-out*.095*z+d*.1, c+d*.135, c+out*.1*z+d*.07, c+out*.1*z-d*.02]
        m.tube(q, [.036, .042, .04, .037, .03], .012, n=5)
        m.ball(q[1], .048, .02)
    m.tube([g+out*.09*z-d*.1-blade*.02, g+out*.13*z+blade*.08, g+out*.1*z+d*.08+blade*.13], [.045, .042, .033], .015, n=5)


def rider_head():
    m = Field((-.62, -.85, -.55), (.68, .68, .55), .0085)
    m.tube([(-.13, -.95, 0), (-.06, -.45, 0)], [.2, .185], .08)
    for z in (-1, 1):
        m.tube([(-.12, -.22, .2*z), (.0, -.5, .13*z), (.08, -.75, .03*z)], [.04, .055, .05], .06)
    m.ball((-.06, .1, 0), (.36, .33, .27), .05)
    m.ball((.09, -.1, 0), (.255, .34, .225), .1)
    m.ball((.24, .13, 0), (.12, .14, .2), .08)              # brow
    m.ball((.265, -.37, 0), (.075, .07, .09), .06)
    m.ball((.3, -.345, 0), (.03, .03, .035), .03)
    for z in (-1, 1):
        m.tube([(-.02, -.2, .19*z), (.03, -.31, .17*z), (.24, -.4, .05*z)], [.06, .06, .06], .07)
        m.ball((.225, -.1, .135*z), (.08, .055, .06), .06)
        m.ball((.36, .005, .1*z), (.075, .05, .062), .05, cut=True)
        m.tube([(.352, .055, .035*z), (.35, .085, .1*z), (.27, .07, .18*z)], [.028, .032, .022], .035)               # brows drawn together
        m.ball((.285, -.005, .1*z), (.058, .05, .058), .008)
        m.ball((.345, -.005, .102*z), (.012, .02, .02), .004, cut=True)
        m.tube([(.31, -.0, .046*z), (.343, .037, .1*z), (.29, .005, .158*z)], [.011, .016, .012], .008)              # lids
        m.tube([(.312, -.008, .046*z), (.337, -.043, .1*z), (.288, -.005, .156*z)], [.009, .012, .009], .01)
        m.ball((.385, -.125, .042*z), (.032, .024, .021), .014)                                                      # nostrils
        m.ball((.392, -.146, .024*z), (.014, .008, .009), .006, cut=True)
        m.tube([(.345, -.135, .075*z), (.31, -.2, .105*z)], [.008, .008], .03, cut=True)
        m.tube([(.375, -.213, .0), (.368, -.206, .03*z), (.325, -.228, .078*z)], [.022, .021, .009], .012)
        m.tube([(.37, -.262, .0), (.355, -.259, .035*z), (.318, -.238, .072*z)], [.028, .025, .008], .012)
        m.tube([(-.05, .03, .25*z), (-.09, .08, .285*z), (-.06, .0, .3*z), (-.03, -.09, .26*z)], [.03, .028, .024, .02], .02)     # ears
    m.tube([(.345, .06, 0), (.385, -.02, 0), (.428, -.108, 0)], [.03, .031, .036], .03)
    m.ball((.425, -.12, 0), (.032, .028, .034), .015)
    m.tube([(.4, -.238, -.055), (.42, -.236, 0), (.4, -.238, .055)], .006, .012, cut=True)
    m.ball((.37, -.305, 0), (.03, .014, .05), .025, cut=True)
    # hair: waved locks parted over the forehead, longer in the neck
    rng = np.random.default_rng(11)
    c, r = np.array((-.07, .1, 0)), np.array((.39, .355, .3))
    for ring_, (tilt, n, L) in enumerate(((.25, 7, .5), (.62, 13, .55), (1.0, 18, .55), (1.38, 20, .5), (1.75, 19, .42), (2.1, 14, .36))):
        for j in range(n):
            a = 2*np.pi*(j+.5*(ring_ % 2)+rng.uniform(-.2, .2))/n
            ends, w = [], rng.uniform(-.35, .35)
            for i in range(4):
                t, b = tilt+L*i/3, a+w*np.sin(i*1.5)*.8+.12*np.sin(i*2+j)
                n_ = np.array((np.sin(t)*np.cos(b), np.cos(t), np.sin(t)*np.sin(b)))
                ends.append(c+r*n_*(1.+.05*np.sin(i*2.1+j)+(.05 if i == 1 else 0)))
            tip = ends[-1]
            if tip[0] > .2 and tip[1] < .16 or tip[0] > .06 and tip[1] < -.12:
                continue                                    # the face stays free
            m.tube(ends, [.05, .062, .05, .014], .012, n=5, wave=lambda t, a: .009*np.sin(4*a+6*t))
    for z in (-1, 1):                                       # the two locks that rise from the forehead
        m.tube([(.1, .4, .04*z), (.27, .42, .06*z), (.33, .32, .13*z), (.27, .2, .2*z)], [.05, .065, .05, .016], .012, wave=lambda t, a: .009*np.sin(4*a+6*t))
        m.tube([(.05, .4, .1*z), (.2, .38, .17*z), (.22, .24, .24*z), (.13, .1, .27*z)], [.05, .065, .05, .016], .012, wave=lambda t, a: .009*np.sin(4*a+6*t))
    return m, frame(P(336, 304), (1, -.02, .04), (0, 1, 0), 1.02)


def bar(pts, r, n=8):
    """thin cord as a plain ring mesh"""
    q = spline(pts, 8) if len(pts) > 2 else np.asarray(pts, float)
    v, no, f = [], [], []
    for i, c in enumerate(q):
        d = unit(q[min(i+1, len(q)-1)]-q[max(i-1, 0)])
        a = unit(np.cross(d, (.1, .2, 1.)))
        b = np.cross(d, a)
        for j in range(n):
            o = a*np.cos(2*np.pi*j/n)+b*np.sin(2*np.pi*j/n)
            v.append(c+o*r)
            no.append(o)
        if i:
            f += [t for j in range(n) for t in ((n*(i-1)+j, n*(i-1)+(j+1) % n, n*i+j), (n*i+j, n*(i-1)+(j+1) % n, n*i+(j+1) % n))]
    return np.array(v), np.array(f), np.array(no)


def sword(g, d):
    """leaf-shaped blade with a middle ridge, guard, grip and pommel"""
    side = unit(np.cross(d, (0, 0, 1.)))
    z = np.cross(side, d)
    v, f = [], []
    rows = [(.26, .085, .035), (.6, .075, .032), (1.1, .085, .03), (1.6, .1, .028), (1.95, .085, .022), (2.2, .0, .0)]
    for t, w, h in rows:
        c = g+d*t
        v += [c+side*w, c+z*h, c-side*w, c-z*h]
    for i in range(len(rows)-1):
        for j in range(4):
            a, b = 4*i+j, 4*i+(j+1) % 4
            f += [(a, b, a+4), (b, b+4, a+4)]
    out = [(np.array(v), np.array(f), None)]
    m = Field((-.3, -.4, -.3), (.35, .4, .3), .012)
    m.slab((.24, 0, 0), (.035, .2, .06), (1, 0, 0), (0, 1, 0), .01, .02)
    m.tube([(-.2, 0, 0), (.22, 0, 0)], .042, .01)
    m.ball((-.23, 0, 0), (.06, .075, .075), .02)
    a, b, n, _ = m.mesh(1400)
    M = np.stack([d, side, z])
    return out+[(a@M+g, b, n@M)]


def paint(v, n, hollow, seed=0):
    """Bronze that has weathered: dark in the folds, green runs where rain stands, rubbed bright on the edges."""
    f = np.sin(v[:, 0]*3.1+2*np.sin(v[:, 1]*1.7))*np.sin(v[:, 1]*2.3+v[:, 2]*2.9)*.5+.5
    g = np.sin(v[:, 0]*13+v[:, 2]*9)*np.sin(v[:, 1]*5+v[:, 0]*4)*.5+.5
    c = np.array(BRONZE, float)*(.9+.2*f[:, None])
    green = np.clip(n[:, 1]*.5+.15, 0, 1)*f*.55+.12*g
    c += (np.array(PATINA, float)-c)*np.clip(green, 0, .6)[:, None]
    c += (np.array(DARK, float)-c)*np.clip(-hollow*14, 0, .8)[:, None]
    c += (np.array(WORN, float)-c)*np.clip(hollow*9-.05, 0, .6)[:, None]
    return np.clip(c, 0, 255)


def part(k):
    m = (horse, horse_head, rider, rider_head)[k]()
    m, *more = m if isinstance(m, tuple) else (m,)
    return (*m.mesh((33000, 20000, 31000, 14000)[k]), more)


def mesh():
    from concurrent.futures import ProcessPoolExecutor
    out = []

    def put(v, f, n, hollow, place=None):
        if place:
            o, M = place
            v, n = v@M+o, n@M
            n = n/np.linalg.norm(n, axis=1, keepdims=True)
        out.append((v*UNIT, f, n, paint(v, n, hollow)))
    with ProcessPoolExecutor(4) as e:                       # horse, its head, rider, his head
        body, head, man, face = e.map(part, range(4))
    place, (grip, blade, hand) = head[4][0], man[4]
    for q, at in (body, None), (head, place), (man, None), (face, face[4][0]):
        put(*q[:4], at)
    for v, f, n in sword(grip, blade):
        flat = np.zeros(len(v))
        if n is None:                                       # every facet of the blade keeps its edge
            v = v[f].reshape(-1, 3)
            f = np.arange(len(v)).reshape(-1, 3)
            n = np.cross(v[f[:, 1]]-v[f[:, 0]], v[f[:, 2]]-v[f[:, 0]])
            mid = v[f].mean(1)-(grip+((v[f].mean(1)-grip)@blade)[:, None]*blade)
            turn = (n*mid).sum(1) < 0
            f[turn], n[turn] = f[turn][:, ::-1], -n[turn]
            n = np.repeat(n/np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9), 3, 0)
            flat = np.zeros(len(v))+.03
        put(v, f, n, flat)
    bit = [place[0]+np.array((1.5, -.27, .24*z))@place[1] for z in (1, -1)]
    for pts in ([hand, (hand+bit[1])/2+(0, -.12, -.1), bit[1]], [hand, P(470, 470, -.35), P(560, 430, .5), bit[0]],
                [hand, hand+(-.1, -.5, -.12), hand+(-.5, -.75, 0), hand+(-.85, -.45, .2)]):
        v, f, n = bar(pts, .024)
        put(v, f, n, np.zeros(len(v)))
    return out


if __name__ == "__main__":
    import time
    t = time.time()
    M = mesh()
    print([len(f) for _, f, _, _ in M], sum(len(f) for _, f, _, _ in M), round(time.time()-t, 1), "s")
    np.savez("/tmp/statue.npz", v=np.concatenate([v[f].reshape(-1, 3) for v, f, _, _ in M]), n=np.concatenate([n[f].reshape(-1, 3) for v, f, n, _ in M]),
             c=np.concatenate([c[f].reshape(-1, 3) for v, f, _, c in M]))
