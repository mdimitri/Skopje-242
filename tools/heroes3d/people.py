"""One parametric person: `cast.py` describes each hero and street role with a few numbers and names, this file sculpts them.
Sculpt units: 1 = the person's height, y up, front +z, his / her left +x. Head shapes are in units of the head size."""
from common import *
from body import BONES

BASE = dict(EyeWhite=('f4efe6', .25), Pupil=('0c0a0a', .15), Sole='d8d2c6', Belt='2a2220', Gold=('d9a93a', .3, 1.), Metal=('a8abb0', .3, .8), Black=('1a1a1d', .4),
            White='ecebe6', Lens=('17171c', .1), Lashes='140f12', Pearl=('eee9dd', .2), Tights='5a4238', Red='c62a30')

def shade(h, k): return ''.join('%02x' % max(0, min(255, int(int(h[i:i + 2], 16) * k))) for i in (0, 2, 4))
def mix(a, b, t): return ''.join('%02x' % int(int(a[i:i + 2], 16) * (1 - t) + int(b[i:i + 2], 16) * t) for i in (0, 2, 4))

def cube(c, h, mat, bone=None, a=None):
    V = np.array([(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]) * h
    if a: V = V @ rot(*a).T
    return Part(V + c, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], mat, bone, smooth=False)

def both(q):
    """a thin sheet that shows from either side"""
    n = len(q.V); q.V = np.concatenate((q.V, q.V)); q.F += [tuple(i + n for i in f[::-1]) for f in q.F]; q.mat += q.mat
    if q.W is not None: q.W = np.concatenate((q.W, q.W))
    return q

def disc(c, r, h, mat, bone, n=8, a=(90, 0, 0)):          # button, badge, lens
    return lathe([(-h, r), (h, r * .85)], n, mat, bone, caps=(False, True)).moved(c, 1., a)

# ------------------------------------------------------------------------------------------------------------------ head
class Head:
    def __init__(s, c, sk):
        s.c = dict(w=.62, top=.64, jaw=.54, jawy=-.24, chin=.26, chiny=-.74, chinz=.34, cheek=.20, double=0, nose=(.20, .20, .22), nosey=-.06, lips=(.30, -.42, .04, .036),
                   eye=(.26, .22, .150), iris='4a3424', ir=.48, lid=(24, 30), tilt=0, brow=(0, .046, .40), ear=.33, hair='short', beard=(), face=()); s.c.update(c)
        s.hs = c['hs']; s.hc = (0, sk.J['head'][1] + .74 * s.hs, sk.J['head'][2] + .02 + .06 * s.hs); s.neck = sk.J['head'][1]; s.out = []
    def P(s, f): return place(f, s.hc, s.hs)
    def add(s, p):
        if p.bone is None and p.W is None: p.bone = 'head'
        s.out.append(p.moved(s.hc, s.hs)); return p
    def blob(s, f, lo, hi, n, tris, mat, sym=True, **k):
        a, b = np.array(lo) * s.hs + s.hc, np.array(hi) * s.hs + s.hc
        p = solid(s.P(f), a, b, n, tris, mat, 'head', sym=sym, **k); s.out.append(p); return p
    def z(s, x, y): return zsurf(s.base, min(x, s.c['jaw'] * .82), y)
    def skull(s, d, extra=0.): c = s.c; return U(.05, off(ell((0, .32, -.10), (c['w'], c['top'], .72)), d), ell((0, .50, -.06), (c['w'] * .98 + d * .5, c['top'] * .75 + d + extra, .70 + d * .5)))

    def build(s):
        c = s.c; w, jw, jy = c['w'], c['jaw'], c['jawy']
        fs = [ell((0, .32, -.10), (w, c['top'], .72)), ell((0, jy, .10), (jw, .60, .58)), ell((0, c['chiny'], c['chinz']), (c['chin'], .20, .22)), ell((.34, -.18, .40), (c['cheek'],) * 3), cap((0, .45, .52), (.34, .43, .40), .13, .10)]
        if c['double']: fs.append(ell((0, -.80, .06), (jw * c['double'], .32, .50)))
        ex, ey, er = c['eye']; b = D(.10, U(.18, *fs), ell((ex, ey, .76), (.17, .15, .16)))
        s.base = b
        s.blob(b, (0, -1.10, -.95), (1.0, 1.12, 1.05), 104, c.get('tris', 440), 'Skin', uv='head', boost=1.4)
        # nose
        nw, nh, nl = c['nose']; ny = c['nosey']; f = U(.09, ell((0, ny, .70 + nl), (nw, nh, nl)), ell((nw * .82, ny - .03, .74 + nl * .25), (nw * .55, nh * .55, .13)), cap((0, .27, .60), (0, ny + nh * .3, .66 + nl * .7), .085, nw * .62))
        s.blob(f, (0, ny - nh - .1, .40), (nw * 1.6 + .05, .46, .80 + 2 * nl), 48, 120, 'Nose', uv='head', boost=1.3)
        s.lips(); s.eyes()
        s.out += ears(s.hc, s.hs, (w + .10, -.02, -.08), c['ear'], (0, -30, 8), 84) if c['hair'] not in ('scarf', 'hood') else []
        for k in c['beard']: getattr(s, 'beard_' + k)()
        h = c['hair']; getattr(s, 'hair_' + h)() if h else None
        for k in c['face']:
            k = k if isinstance(k, tuple) else (k,); getattr(s, 'on_' + k[0])(*k[1:])
        return s.out

    def lips(s):
        """(half width, y, corner lift, thickness): two tubes that touch"""
        mw, my, up, t = s.c['lips']; a, b = t * .92, t * 1.12; g = .31 * (a + b)
        for sg, r in ((1, a), (-1, b)):
            pts = on_face(s.base, [(0, my + sg * g - (.12 * a if sg > 0 else 0), r), (mw * .42, my + sg * g + up * .16, r * .95), (mw * .75, my + sg * g * .6 + up * .55, r * .7), (mw, my + up, r * .3)], .03)
            s.add(tube(sym_path(pts), 5, 'Lips', 'head', flat=.8, up=(0, 1, 0), boost=1.3))

    def eyes(s):
        c = s.c; ex, ey, r = c['eye']; ez = c.get('ez', .59); up, lo = c['lid']; an, th, by = c['brow']; fem = 'Lash' if c.get('lash') else None
        for g in (1, -1):
            e = (g * ex, ey, ez); s.add(eye(e, r, (2, g * 4), ir=c['ir'], pr=.23, seg=9))
            s.add(lid(e, r, up, g * -c['tilt'], 'EyeShadow' if fem else 'Skin', yaw=g * 6, th=1.13, lash='Lashes' if fem else None)); s.add(lid(e, r, lo, g * 3, upper=False, yaw=g * 6, th=1.11))
            if fem:
                q = lid(e, r, up - 5, g * -c['tilt'], 'Lashes', yaw=g * 8, th=1.30 + .1 * c['lash']); q.F, q.mat = q.F[:6], q.mat[:6]; both(q); s.add(q)
            # an > 0: angry (inner end low), an < 0: worried
            s.add(tube([(g * a, y, s.z(a, y) + .02, t * th / .05) for a, y, t in ((.08, by - an * .10, .040), (.23, by + .06, .052), (.39, by + .05 + an * .05, .042), (.51, by - .03 + an * .08, .010))], 5, 'Brows', 'head'))

    # ---- hair
    def cap_(s, d, front=.17, low=.10, tris=240, mat='Hair', wave=.018, extra=0., tilt=(.74, -.67)):
        """hair lying on the skull: `front` = height of the hairline, `low` = how far down sides and neck"""
        n = np.array((0, *tilt), np.float32)
        f = I(.03, s.skull(d, extra), lambda q: np.maximum(-(q @ n - front), -(q[:, 1] + low - (low + .10) * (q[:, 2] > -.22))))
        if wave: f = disp(f, lambda q: wave * np.sin(17 * np.arctan2(q[:, 0], q[:, 2] + .1) + 5 * q[:, 1]))
        k = s.c['w'] + d + .12; return s.blob(f, (0, -.75, -1.05), (k, 1.35 + extra, .80), 72, tris, mat, uv='head')
    def locks(s, L, r=.09, mat='Hair'):
        for x, y, z, dx, dy, dz in L:
            a, d = np.array((x, y, z)), np.array((dx, dy, dz)); s.add(tube([(*(a - d * .4), r), (*(a + d * .5 + (0, .03, .02)), r * .82), (*(a + d * 1.1), 0.)], 4, mat, 'head', flat=.55))
    FR = [(-.40, .76, .42, -.12, -.20, .12), (-.20, .84, .48, -.07, -.22, .18), (.02, .86, .50, .06, -.22, .18), (.22, .84, .47, .10, -.20, .16), (.42, .75, .40, .12, -.22, .10)]
    def hair_short(s): s.cap_(.05, .20, .16); s.locks([(x, y, z, dx * .7, dy * .6, dz) for x, y, z, dx, dy, dz in s.FR[1:4]], .08)
    def hair_grey(s): s.cap_(.04, .36, .24, 200)
    def hair_crew(s): s.cap_(.035, .24, .14, 200, wave=.01)
    def hair_messy(s): s.cap_(.09, .20, .22); s.locks(s.FR + [(-.60, .55, .10, -.24, -.16, .06), (.60, .55, .10, .24, -.18, .06), (-.62, .30, -.2, -.20, -.22, -.04), (.62, .30, -.2, .20, -.22, -.04), (-.2, 1.0, 0, -.22, .12, .06), (.26, 1.0, -.05, .24, .10, .02), (0, .8, -.7, .05, -.1, -.24)])
    def hair_fringe(s):
        s.cap_(.10, .16, .20); s.locks([(x, y + .02, z, .20, -.20, .10) for x, y, z in ((-.44, .74, .40), (-.26, .82, .50), (-.06, .86, .54), (.14, .84, .52), (.34, .76, .46))] + [(-.62, .5, .1, -.14, -.22, .06), (.62, .5, .1, .16, -.22, .06), (0, 1.04, -.2, .16, .10, -.1)], .11)
    def hair_quiff(s):
        s.cap_(.035, .22, .16, 130, 'HairSides', 0)
        f = U(.10, ell((0, .82, -.02), (.50, .32, .62)), ell((.04, 1.02, .34), (.40, .30, .34), (-20, 0, 12)))
        s.blob(disp(f, lambda q: .035 * np.sin(15 * q[:, 0] + 5 * q[:, 2])), (-.7, .5, -.8), (.7, 1.5, .85), 60, 190, 'Hair', sym=False); s.locks([(-.2, 1.16, .4, -.16, .10, .16), (.1, 1.24, .42, .10, .12, .14), (.34, 1.1, .34, .20, .06, .08), (0, 1.1, -.1, .12, .12, -.12)], .11)
    def hair_bald(s):
        f = I(.03, off(ell((0, .32, -.10), (s.c['w'], s.c['top'], .72)), .11), lambda q: np.maximum(np.maximum(q[:, 1] - .34, -(q[:, 1] + .30)), q[:, 2] - .16))
        s.blob(disp(f, lambda q: .02 * np.sin(20 * q[:, 1] + 6 * q[:, 2])), (0, -.4, -1.), (.95, .5, .3), 60, 200, 'Hair'); s.locks([(.62, .25, -.25, .18, -.14, -.08), (-.62, .25, -.25, -.18, -.14, -.08), (.4, .05, -.7, .10, -.2, -.1), (-.4, .05, -.7, -.10, -.2, -.1)], .08)
    def curtain(s, length, width, tris=420, face=.62, wave=.03):
        L = length; f = U(.12, s.skull(.12), ell((0, .1 - L * .5, -.50), (width * .92, .55 + L * .5, .36)), ell((width * .92, .25 - L * .5, -.14), (.24, .40 + L * .5, .34)))
        f = D(.08, f, ell((0, -.06, .80), (face, .92, .84)), box((0, -1.2, .62), (1.4, 1.2, .46), .1)); f = disp(f, lambda q: wave * np.sin(17 * np.arctan2(q[:, 0], q[:, 2] + .25) + 3 * q[:, 1]))
        p = s.blob(f, (0, -.9 - L, -1.1), (width + .30, 1.35, .75), 92, tris, 'Hair', uv='head'); s.hang(p); return p
    def hang(s, p):
        """long hair: the part below the chin follows the shoulders"""
        p.bone = None; k = sm(s.neck + .02, s.neck - .10, p.V[:, 1]) * .75; W = np.zeros((len(p.V), len(BONES))); W[:, 2] = 1 - k; W[:, 1] = k; p.W = W
    def ends(s, L, width):
        for x, y, z, dx, dy in ((.92, -.2, -.1, .14, -.5), (.7, -.7, -.35, .10, -.5), (.25, -.8, -.6, .03, -.5)):
            for g in (1, -1): p = s.add(tube([(g * x * width, y - L * .5 + .25, z, .13), (g * (x * width + dx * .6), y - L * .5, z, .10), (g * (x * width + dx), y - L * .5 + dy, z, 0.)], 4, 'Hair', 'head', flat=.5)); s.hang(p)
    def hair_long(s): L = s.c.get('hl', 1.3); s.curtain(L, .80); s.ends(L, .80)
    def hair_bob(s): s.curtain(.45, .78, 360, wave=.02)
    def bun(s, y=1.02, z=-.42, r=.40): s.blob(disp(ell((0, y, z), (r, r * .92, r)), lambda q: .035 * np.sin(6 * np.arctan2(q[:, 0], q[:, 1] - y) + 9 * (q[:, 2] - z))), (-r - .1, y - r - .1, z - r - .1), (r + .1, y + r + .1, z + r + .1), 44, 140, 'Hair', sym=False)
    def hair_bun(s): s.cap_(.09, .18, .24, 260); s.bun(); s.locks([(.62, .12, .14, .05, -.28, .04), (-.62, .12, .14, -.05, -.28, .04), (.2, 1.34, -.40, .16, .12, .06), (-.24, 1.3, -.5, -.18, .10, -.04)], .06)
    def hair_bunlong(s): s.curtain(1.3, .74, 380, .60); s.ends(1.3, .74); s.bun(1.22, -.18, .44); s.locks([(.3, 1.5, -.1, .2, .12, 0), (-.3, 1.5, -.1, -.2, .1, 0), (.5, .75, .42, .14, -.5, .06), (-.5, .75, .42, -.14, -.5, .06)], .07)
    def hair_pony(s):
        s.cap_(.07, .18, .20, 240); s.add(hoop((0, .88, -.60), .16, .16, .05, 'HairBand', 'head', 8, 3, (50, 0, 0)))
        f = U(.15, ell((0, .82, -.88), (.34, .38, .30)), ell((.05, .15, -1.05), (.40, .70, .32)), ell((.10, -.50, -.95), (.26, .60, .24))); p = s.blob(disp(f, lambda q: .05 * np.sin(9 * q[:, 1] + 6 * q[:, 0])), (-.6, -1.3, -1.5), (.65, 1.3, -.4), 64, 200, 'Hair', sym=False); s.hang(p)
        s.locks([(.4, .7, .42, .12, -.42, .06), (-.42, .6, .40, -.10, -.36, .05)], .05)

    # ---- hats
    def brimmed(s, y, r0, r1, dz, mat, flat=.05, a=(0, 0, 0), n=14): s.add(lathe([(0, r0), (-flat, r1), (-flat - .03, r1), (-.03, r0 * .98)], n, mat, 'head', caps=(False, False)).moved((0, y, dz), 1., a))
    def dome(s, d, y, mat, tris=170, zb=0., extra=0.): f = I(.02, s.skull(d, extra), lambda q: -(q[:, 1] - y - zb * q[:, 2])); k = s.c['w'] + d + .15; return s.blob(f, (0, y - .5, -1.1), (k, 1.5 + extra, 1.), 60, tris, mat, uv='head')
    def peak(s, y, mat, back=False, w=.54, l=.50, drop=.20):
        g = -1 if back else 1; z0 = -.62 if back else .50; rows = [[(w * math.sin(t) * (1 if j else 1.02), y - drop * j * (.4 + .6 * math.cos(t)) + .02 * j, z0 + g * (.10 + l * j) * math.cos(t)) for t in np.radians(np.linspace(-85, 85, 9))] for j in (0, .5, 1)]
        q = sheet(rows, mat, thick=0, bone='head', flip=back); both(q); s.add(q)
    def hair_cap(s): s.hair_under(); s.dome(.12, .46, 'Hat'); s.peak(.47, 'Brim', l=.58)
    def hair_backcap(s): s.cap_(.09, .16, .20, 200); s.locks(s.FR, .11); s.dome(.13, .62, 'Hat', zb=.55); s.peak(.30, 'Brim', True)
    def hair_under(s): s.cap_(.04, .22, .16, 130, wave=.01)
    def hair_helmet(s): s.hair_under(); s.dome(.17, .44, 'Hat', 200); s.brimmed(.46, .80, .92, -.06, 'Brim'); s.add(tube([(0, .52, .78, .06), (0, 1.0, .52, .07), (0, 1.17, -.06, .07), (0, 1.0, -.70, .07), (0, .52, -.96, .06)], 4, 'Brim', 'head', up=(1, 0, 0)))
    def hair_army(s): s.hair_under(); s.dome(.18, .36, 'Hat', 210); s.brimmed(.38, .82, .86, -.08, 'Brim'); s.straps()
    def straps(s): s.add(tube([(g * x, y, z, .025) for g, x, y, z in ((1, .72, .3, .1), (1, .60, -.4, .22), (1, .3, -.86, .36), (-1, .3, -.86, .36), (-1, .60, -.4, .22), (-1, .72, .3, .1))], 4, 'Black', 'head'))
    def hair_bike(s): s.hair_under(); s.dome(.18, .50, 'Hat', 210, .10); [s.add(tube([(x, .62, .72, .04), (x * 1.1, 1.05, .44, .05), (x * 1.1, 1.18, -.1, .05), (x, .95, -.72, .04)], 4, 'Brim', 'head', up=(1, 0, 0))) for x in (-.26, 0, .26)]; s.straps()
    def hair_moto(s): s.hair_under(); s.dome(.20, .20, 'Hat', 240, .60); s.peak(.64, 'Brim', l=.22); s.straps()
    def hair_brim(s): s.hair_under(); s.dome(.09, .52, 'Hat', 150); s.brimmed(.56, .74, 1.24, -.08, 'Hat', .07, n=16); s.add(lathe([(0, .745), (.13, .735)], 14, 'Brim', 'head', caps=(False, False)).moved((0, .55, -.08)))
    def hair_beanie(s): s.hair_under(); s.locks(s.FR[1:4], .07); s.dome(.13, .62, 'Hat', 190, .18, .10); s.add(hoop((0, .60, -.10), .70, .76, .075, 'Brim', 'head', 14, 4, (80, 0, 0)))
    def hair_band(s): s.hair_short(); s.add(lathe([(-.07, .72), (.07, .69)], 14, 'Hat', 'head', caps=(False, False)).moved((0, .56, -.08), 1., (-8, 0, 0)))
    def hair_flat(s):
        s.hair_grey(); f = U(.06, ell((0, .82, .02), (.80, .22, .86), (8, 0, 0)), ell((0, .72, -.10), (.70, .20, .74))); s.blob(I(.02, f, lambda q: -(q[:, 1] - .58)), (0, .5, -1.05), (.95, 1.15, 1.1), 56, 170, 'Hat', uv='head'); s.peak(.66, 'Brim', l=.42, w=.56); s.add(disc((0, 1.03, 0), .06, .02, 'Brim', 'head', 6, (0, 0, 0)))
    def hair_police(s):
        s.hair_short(); s.add(lathe([(.0, .70), (.18, .71), (.34, .92), (.42, .88), (.44, .5), (.45, .02)], 16, None, 'head', mats=['Black', 'Hat', 'Hat', 'Hat', 'Hat'], caps=(False, False)).moved((0, .58, -.06), 1., (-7, 0, 0))); s.peak(.60, 'Black', l=.36, w=.52, drop=.16); s.add(disc((0, .84, .75), .11, .03, 'Gold', 'head', 8, (80, 0, 0)))
    def hair_beret(s):
        s.hair_short(); f = U(.08, ell((.14, .86, -.08), (.80, .26, .82), (0, 0, -16)), ell((0, .70, -.08), (.70, .16, .74))); s.blob(I(.02, f, lambda q: -(q[:, 1] - .58 - .1 * q[:, 2])), (-1., .4, -1.1), (1.1, 1.3, 1.), 60, 190, 'Hat', sym=False); s.add(disc((-.30, .84, .68), .09, .02, 'Red', 'head', 6, (75, -20, 0)))
    def hair_baker(s):
        s.cap_(.05, .24, .22, 170); s.add(lathe([(-.10, .69), (.16, .72), (.42, .60), (.62, .36), (.66, .02)], 14, 'Hat', 'head', caps=(False, False)).moved((0, .64, -.08), 1., (-12, 0, 0)))
    def hair_tall(s): s.cap_(.08, .20, .40, 220); s.add(lathe([(-.05, .70), (.70, .76), (.74, .70), (.75, .02)], 14, 'Hat', 'head', caps=(False, False)).moved((0, .60, -.08), 1., (-6, 0, 0)))
    def hair_scarf(s):
        """kerchief tied under the chin, with some hair at the front"""
        s.locks([(-.34, .74, .46, -.16, -.16, .08), (-.12, .82, .52, -.14, -.16, .10), (.14, .82, .52, .14, -.16, .10), (.36, .74, .44, .14, -.2, .06)], .10)
        f = D(.05, U(.08, s.skull(.12), ell((0, -.10, -.12), (s.c['jaw'] + .16, .74, .62)), ell((0, -.45, -.62), (.40, .50, .20))), ell((0, -.06, .80), (.56, .86, .74)))
        f = disp(f, lambda q: .014 * np.sin(12 * q[:, 1] + 9 * q[:, 2])); s.blob(I(.02, f, lambda q: -(q[:, 1] + .92)), (0, -1.0, -1.1), (.95, 1.25, .80), 76, 300, 'Kerchief', uv='head')
        s.add(tube([(-.46, -.62, .30, .10), (-.2, -.90, .46, .12), (0, -.98, .52, .13), (.2, -.90, .46, .12), (.46, -.62, .30, .10)], 5, 'Kerchief', 'head')); [s.hang(s.add(tube([(0, -.98, .54, .09), (g * .16, -1.22, .60, .15), (g * .26, -1.50, .56, .02)], 4, 'Kerchief', 'head', flat=.4))) for g in (1, -1)]
        rng = np.random.default_rng(3)
        for a, y in ((20, .85), (-25, .92), (70, .55), (-70, .6), (110, .75), (-115, .3), (150, .4), (180, .8), (75, .0), (-80, .05)):
            t = math.radians(a); q = np.array((math.sin(t), 0, math.cos(t))); r = np.linspace(1.6, .2, 400); i = np.argmax(f(np.stack((q[0] * r, np.full(400, y), q[2] * r - .1), 1).astype(np.float32)) < 0); s.add(disc((q[0] * r[i], y, q[2] * r[i] - .1), .085, .02, 'Flower', 'head', 5, (90, a, 0)))
    def hair_hood(s):
        s.locks([(x * .9, y - .14, z + .20, dx, dy, dz) for x, y, z, dx, dy, dz in s.FR], .10); s.cap_(.05, .16, .10, 120)
        f = D(.05, U(.08, s.skull(.15), ell((0, -.16, -.16), (s.c['jaw'] + .22, .80, .66)), ell((0, .1, -.78), (.36, .50, .26))), ell((0, -.04, .86), (.60, .92, .78))); s.blob(I(.02, f, lambda q: -(q[:, 1] + .95)), (0, -1.0, -1.15), (1.05, 1.3, .85), 76, 300, 'Hood', uv='head')
    def hair_veil(s):
        s.hair_long(); rows = [[(r * math.sin(t), y, -.16 + r * .9 * math.cos(t)) for t in np.radians(np.linspace(100, 260, 9))] for y, r in ((1.0, .40), (.7, .82), (-.4, 1.0), (-1.8, 1.15), (-3.0, 1.35))]
        q = sheet(rows, 'Veil', thick=0, bone=None); both(q); s.hang(s.add(q)); [s.add(disc((.6 * math.sin(t), .98 + .08 * math.cos(3 * t), .42 * math.cos(t)), .10, .05, 'Pearl', 'head', 6, (10, 0, 0))) for t in np.radians((-70, -35, 0, 35, 70))]

    # ---- facial hair
    def beard_stache(s, w=.44, t=.10, droop=.12):
        y = s.c['lips'][1] + .13; z = lambda x, y_: s.z(x, y_) + .06
        for g in (1, -1): s.add(tube([(0, y + .02, z(0, y) + .02, t), (g * w * .45, y, z(w * .45, y) + .02, t * 1.05), (g * w * .85, y - droop * .6, z(w * .85, y - droop * .6), t * .75), (g * w * 1.15, y - droop, z(w * .95, y - droop) - .10, 0.)], 5, 'Beard', 'head', flat=.7, up=(0, 1, 0)))
    def beard_big(s):
        """walrus moustache"""
        y = s.c['lips'][1] + .14; z = s.z(.2, y); k = s.c['jaw'] / .6
        f = U(.07, ell((.20 * k, y, z + .05), (.25 * k, .13, .13), (0, 10, -14)), ell((.46 * k, y - .12, s.z(.46 * k, y - .1) + .02), (.15, .20, .13), (0, 0, 16)))
        s.blob(disp(f, lambda q: .022 * np.sin(26 * q[:, 0] + 8 * q[:, 1])), (0, y - .5, z - .5), (.85, y + .3, z + .35), 60, 190, 'Beard'); s.locks([(g * .52 * k, y - .22, s.z(.5, y - .2) + .03, g * .10, -.16, 0) for g in (1, -1)], .08, 'Beard')
    def beard_stubble(s):
        mw, my, up, t = s.c['lips']; p = s.out[0]; c0 = np.array(s.hc)
        recolor(p, 'Skin', 'Stubble', lambda v: (lambda q: q[1] < my + .16 - .15 * max(0, .3 - abs(q[0])) and q[2] > -.02 and q[1] > -1.0)((v - c0) / s.hs))
    def beard_full(s, long=0.):
        my = s.c['lips'][1]; f = U(.10, off(ell((0, s.c['jawy'], .10), (s.c['jaw'], .60, .58)), .07), ell((0, -.80 - long * .5, .34), (.36, .26 + long * .5, .26)))
        f = D(.04, I(.03, f, lambda q: np.maximum(q[:, 1] - my - .10 - .5 * np.maximum(0, np.abs(q[:, 0]) - .3), -(q[:, 2] - .02))), ell((0, my, .8), (s.c['lips'][0] * .95, .09, .5)))
        p = s.blob(disp(f, lambda q: .025 * np.sin(18 * q[:, 0] + 4 * q[:, 1])), (0, -1.15 - long, -.1), (.85, .2, 1.0), 64, 200, 'Beard'); s.beard_stache(.30, .07, .08); s.hang(p) if long else None
    def beard_priest(s): s.beard_full(.9)
    def beard_goatee(s): s.beard_stache(.26, .06, .10); s.locks([(x, -.66, s.z(x, -.66) + .02, x * .2, -.22, .03) for x in (-.12, 0, .12)], .10, 'Beard')

    # ---- things on the face and head
    def on_glasses(s, mat='Frame', r=.20, lens=None):
        ex, ey, _ = s.c['eye']; y0 = ey - .03 ; zf = max(s.c.get('ez', .59) + s.c['eye'][2] * 1.18, s.z(ex, y0) + .04) + .04
        for g in (1, -1):
            ring_ = [(g * (ex + .02 + r * 1.12 * math.cos(t)), y0 + r * .86 * math.sin(t), zf - .10 * max(0, ex + r * math.cos(t) - .2), .024) for t in np.linspace(0, math.tau, 11)[:-1]]
            s.add(tube(ring_, 4, mat, 'head', closed=True)); s.add(tube([(g * (ex + r * 1.1), y0 + .05, zf - .05, .026), (g * (s.c['w'] + .06), y0 + .05, .30, .022), (g * (s.c['w'] + .08), y0, -.05, .016)], 4, mat, 'head'))
            if lens:
                q = Part([(g * (ex + .02), y0, zf + .02)] + [p[:3] for p in ring_], [(0, 1 + k, 1 + (k + 1) % 10) for k in range(10)], lens, 'head'); both(q); s.add(q)
        s.add(tube([(-(ex - r * 1.02), y0 + .05, zf, .022), (0, y0 + .08, zf + .02, .024), (ex - r * 1.02, y0 + .05, zf, .022)], 4, mat, 'head'))
    def on_shades(s, mat='Frame', r=.25): s.on_glasses(mat, r, 'Lens')
    def on_topshades(s):
        for g in (1, -1): s.add(tube([(g * (.30 + .24 * math.cos(t)), .84 + .15 * math.sin(t), .62 - .12 * math.sin(t), .035) for t in np.linspace(0, math.tau, 10)[:-1]], 4, 'Frame', 'head', closed=True)); s.add(disc((g * .30, .84, .62), .22, .015, 'Lens', 'head', 9, (55, 0, 0)))
    def on_hoops(s, r=.13): [s.add(hoop((g * (s.c['w'] + .12), -.42 - r, -.02), r, r * 1.2, .028, 'Gold', 'head', 9, 3, (0, 60 * g, 0))) for g in (1, -1)]
    def on_studs(s, mat='Pearl'): [s.add(disc((g * (s.c['w'] + .14), -.34, .02), .05, .04, mat, 'head', 6, (0, 0, 90))) for g in (1, -1)]
    def on_headphones(s):
        w = s.c['w'] + .20
        for g in (1, -1): s.add(lathe([(-.10, .22), (0, .25), (.10, .20)], 9, 'Black', 'head').moved((g * w, .02, -.06), 1., (0, 0, 90)))
        s.add(tube([(w * math.cos(t) * 1.06, .02 + 1.14 * math.sin(t), -.10, .05) for t in np.linspace(.15, math.pi - .15, 9)], 4, 'Metal', 'head'))
    def on_mask(s):
        """scarf pulled over nose tip and mouth"""
        c = s.c; f = I(.02, off(U(.18, ell((0, c['jawy'], .10), (c['jaw'], .60, .58)), ell((0, c['chiny'], c['chinz']), (c['chin'] + .1, .24, .30)), ell((0, -.36, .5), (.34, .24, .34))), .09), lambda q: q[:, 1] + .14 - .12 * np.abs(q[:, 0]))
        p = s.blob(f, (0, -1.15, -.75), (.95, .1, 1.1), 72, 340, 'Mask'); recolor(p, 'Mask', 'MaskStripe', lambda v: int(((v[0] - s.hc[0]) / s.hs + 9) / .19) % 2 == 0)
    def on_earbuds(s): s.on_studs('White')
    def on_ringlight(s):
        s.add(hoop((0, 1.52, .05), .40, .40, .085, 'White', 'head', 14, 5, (0, 0, 0))); s.add(hoop((0, 1.52, .02), .47, .47, .05, 'Black', 'head', 14, 4, (0, 0, 0))); s.add(cube((0, 1.03, .02), (.10, .05, .06), 'Black'))

# ------------------------------------------------------------------------------------------------------------------ body
class Person:
    """c: dict from cast.py"""
    def __init__(s, key, c):
        s.key = key; s.c = c; s.parts = []; s.props = {}
        g = lambda k, d: c.get(k, d)
        s.P, s.N = g('leg', .345), g('neck', .735); s.sh, s.wa, s.hi = g('sh', .115), g('wa', .102), g('hi', .105); s.be, s.ch, s.bu = g('be', .082), g('ch', .080), g('bust', 0)
        s.ar, s.th, s.nk = g('ar', .044), g('th', .060), g('nk', .047); s.an = .070 if g('shoes', 'shoe') != 'heel' else .115
        s.HL = g('hand', .106); s.S = 1.68 * g('scale', 1.) ; D_ = s.N - s.P; fx = g('stance', s.hi * .74)
        hipy = s.P - .035; s.sk = Skel((0, s.P, 0), (0, s.P + .19 * D_, 0), (0, s.N, g('hunch', .004)), (s.hi * .56, hipy, 0), (s.hi * .62, s.an + .5 * (hipy - s.an), .004), (fx, s.an, -.003), (s.sh * 1.0, s.P + .775 * D_, -.004), .385 * D_ * g('arm', 1.), .345 * D_ * g('arm', 1.), 50)
        s.fx, s.hipy, s.D = fx, hipy, D_; s.out = max(s.hi, s.hi * .62 + s.th * 1.10)      # half width that covers the thighs too
        m = dict(BASE); skin = g('skin', 'dba07c'); m.update(Skin=skin, Nose=(mix(skin, 'd2503c', g('rosy', .22)), .55), Lips=mix(skin, 'b0463e', .5), Hair='3a2b27', Iris=c['head'].get('iris', '4a3424'), Stubble=mix(skin, '4a4038', .24), EyeShadow=mix(skin, '8f7f9a', .5))
        m.update(c['mats']); hair = m['Hair'] if isinstance(m['Hair'], str) else m['Hair'][0]
        for k, v in dict(Brows=shade(hair, .8), Beard=hair, HairSides=mix(hair, skin, .45), HairBand='2a2a30', Brim=shade(m['Hat'], .72) if isinstance(m.get('Hat'), str) else '222222', Hood=m.get('Top'), Legs='3a4058', Shoe='2a2522', Trim=m.get('Top'), Under='e6e2d8', Frame='2a1c18', Glove='1c1c20', Sock='e8e6e0', Laces='ece8e0', MaskStripe='e8e4dc', Flower='d8785c', Strap='2c2a30', Pack='35333a').items(): m.setdefault(k, v)
        s.mats = {k: v for k, v in m.items() if v}
        s.POSE = {}; s.hold = {}; s.body()
        s.parts += Head(c['head'], s.sk).build()
        for k in sorted(c.get('wear', ()), key=lambda k: k == 'camo'):
            k = k if isinstance(k, tuple) else (k,); n = len(s.parts); getattr(s, 'wear_' + k[0])(*k[1:])
            if k[0] in ('pram', 'tray'): s.props[k[0]] = s.parts[n:]; del s.parts[n:]
        s.pose()

    def y(s, u): return s.P + u * s.D
    def body(s):
        c = s.c; top, legs = c.get('top', 'long'), c.get('legs', 'trousers'); sh, wa, hi, be, ch, nk = s.sh, s.wa, s.hi, s.be, s.ch, s.nk; hz = c.get('hipz', be * .55 + .040); bk = c.get('back', .080); lm = 'Skin' if legs in ('bare', 'heels') else 'Legs'
        crop, open_ = top in ('crop',), top in ('tank', 'crop')
        mid = 'Skin' if crop else 'Top'; up = 'Skin' if open_ else 'Top'; nkz = s.sk.J['head'][2]
        U_ = [-.105, 0, .105, .158, .160, .302, .512, .628, .744, .865, .944, .953, 1.01, 1.19]; st = 0 if crop or c.get('tuck') else .005
        R = [(hi * .97, hz, bk * 1.02, lm), (hi, hz + .002, bk * 1.05, lm), (hi * .5 + wa * .5, (hz + be) / 2, bk * .92, c.get('belt', 'Belt')), (wa, be * .97, bk * .90, mid), (wa + st, be * .98 + st, bk * .90 + st, mid), (wa, be, bk * .90, mid), (sh * .93 * .8 + wa * .2, ch * .7 + be * .3, bk, mid if not crop else 'Top'),
             (sh * .99, ch + s.bu * .3, bk * 1.05, 'Top'), (sh * .97, ch * .94, bk * 1.05, up), (sh * .79, ch * .70, bk * .92, up), (nk + .012, nk + .004, nk + .014, up), (nk, nk * .96, nk, 'Skin'), (nk * .97, nk * .95, nk * .96, 'Skin'), (nk * .97, nk * .98, nk * .92, 'Skin')]
        T = [(s.y(u), rx, zf, zb, nkz * max(0, u) * .9 if u > .8 else 0, 2.3 if u < .8 else 2.05, -.006 if .85 < u < .96 else 0, m) for u, (rx, zf, zb, m) in zip(U_, R)]
        s.T = T
        # legs
        h, a = s.hipy, s.an; V = [.815, .687, .579, .485, .386, .249, .137, .05, -.03]; F = dict(trousers=[1.08, 1.02, .96, .94, .96, .93, .97, .90, .86], slim=[1.0, .93, .82, .77, .80, .78, .70, .62, .60], flare=[1., .86, .74, .70, .74, .86, 1.02, 1.16, 1.24], loose=[1.12, 1.10, 1.06, 1.04, 1.08, 1.06, 1.14, 1.00, .84], skin=[1., .90, .74, .70, .72, .78, .60, .40, .38])
        kind = {'trousers': 'trousers', 'jeans': 'trousers', 'slim': 'slim', 'flare': 'flare', 'loose': 'loose', 'shorts': 'skin', 'bare': 'skin', 'heels': 'skin', 'tights': 'skin', 'boots': 'loose'}[legs]
        low = 'Tights' if legs == 'tights' else 'Skin' if kind == 'skin' else 'Legs'; LG = []
        for i, (v, f) in enumerate(zip(V, F[kind])):
            r = s.th * f; t = 1 - v; cx = s.hi * .56 * (1 - t) + s.fx * t; cx = max(cx, r * .98 + .002) if i < 3 else cx; mat = low
            if legs == 'shorts' and i < 4: r = s.th * (1.12, 1.12, 1.14, 1.16)[i]; mat = 'Legs'; cx = max(cx, r + .002)
            LG.append((a + v * (h - a), cx, .004 if i in (2, 3) else 0, r, r * 1.13, mat))
            if legs == 'shorts' and i == 3: r = s.th * .72; LG.append((a + (v + .02) * (h - a), cx, .004, r, r * 1.12, 'Skin'))
        last = LG[-1]; q = s.th * .55; end = 'Sock' if kind == 'skin' and legs == 'shorts' else last[5]
        if kind != 'skin': LG.append((last[0] + .004, last[1], 0, q, q * 1.1, last[5]))
        elif end == 'Sock': LG[-2] = (*LG[-2][:5], 'Sock'); LG[-1] = (*LG[-1][:5], 'Sock')
        # arms
        A, w, r = s.sk.lu, s.sk.lu + s.sk.lf, s.ar; k = A / .150; sl = c.get('sleeve', 'bare' if open_ else {'long': 'long', 'tee': 'short'}.get(top, 'long'))
        sm_ = 'Skin' if sl == 'bare' else c.get('sleevemat', 'Top'); mus = c.get('muscle', 1.)
        skin = lambda t0: [(t, r * f * (mus if t < A else 1), r * f * .96 * (mus if t < A else 1), 'Skin') for t, f in ((A - .026, .88), (A, .82), (A + .03, .95), (A + .066 * k, .86), (w - .015, .58)) if t > t0]
        if sl == 'long': AR = [(.020, 1.10, .90), (.060 * k, 1.12, 1.04), (A - .03, 1.02, 1.02), (A, 1.05, 1.04), (A + .032, 1.02, 1.02), (A + .062 * k, 1.08, 1.08), (w - .030, 1.04, 1.04), (w - .016, .84, .84), (w + .002, .86, .86), (w - .004, .56, .56)]; AR = [(t, r * x, r * y_, sm_ if i < 9 else 'Skin') for i, (t, x, y_) in enumerate(AR)]
        elif sl == 'short': AR = [(.020, r * 1.14 * mus, r * .94 * mus, sm_), (.055 * k, r * 1.14 * mus, r * 1.08 * mus, sm_), (.092 * k, r * 1.20 * mus, r * 1.14 * mus, sm_), (.090 * k, r * .94 * mus, r * .92 * mus, 'Skin')] + skin(.100 * k)
        elif sl == 'rolled': AR = [(.020, r * 1.12, r * .92, sm_), (.060 * k, r * 1.14, r * 1.05, sm_), (A - .03, r * 1.04, r * 1.02, sm_), (A, r * 1.06, r * 1.04, sm_), (A + .020, r * 1.16, r * 1.14, sm_), (A + .044, r * 1.14, r * 1.12, sm_), (A + .042, r * .92, r * .90, 'Skin'), (A + .070 * k, r * .84, r * .82, 'Skin'), (w - .015, r * .58, r * .56, 'Skin')]
        else: AR = [(.018, r * 1.02 * mus, r * .84 * mus, 'Skin'), (.052 * k, r * 1.0 * mus, r * .92 * mus, 'Skin')] + skin(.06)
        bumps = []
        if s.bu: bumps.append(((sh * .47, s.y(.60), ch * .75), (sh * .46, .040, .06), s.bu, (.12, -.1, 1)))
        if c.get('butt'): bumps.append(((hi * .46, s.P - .008, -bk), (.056, .052, .06), c['butt'], (.1, 0, -1)))
        if c.get('pecs'): bumps.append(((sh * .42, s.y(.64), ch), (.055, .040, .07), c['pecs'], (.1, -.1, 1)))
        p = s.p = B.body(s.sk, T, LG, AR, 6, bumps=bumps); s.parts.append(p); s.legrows, s.sl = LG, sl
        glove = c.get('gloves')
        for g in (1, -1):
            if sl == 'long' or glove:
                q = hand(s.sk, g, s.HL, 150); s.parts.append(q)
                if glove: q.mat = ['Glove'] * len(q.F)
            else: hand(s.sk, g, s.HL, 150, weld=p, wr=min(.225, .58 * r / s.HL * .82))
        getattr(s, 'shoes_' + c.get('shoes', 'shoe'))()

    # ---- shoes
    def _shoe(s, L, cap=None, laces=None):
        k = s.c.get('foot', 1.)
        for g in (1, -1):
            s.parts.append(shoe([(y, w * k, a * k, b * k, m) for y, w, a, b, m in L], s.sk, g, s.c.get('toe', 11), cap=cap))
            if laces:
                for j in range(2): s.parts.append(at_foot(ribbon([(-.022, .076, .044), (.022, .076, .044)], (0, -.005, .006), .002, laces, 'foot1', out=(0, 1, .3)).moved((0, -.008 * j, .019 * j)), s.sk, g, s.c.get('toe', 11)))
    def shoes_sneaker(s): s._shoe([(0, .042, -.060, .130, 'Sole'), (.022, .046, -.065, .136, 'Sole'), (.023, .042, -.060, .131, 'Shoe'), (.044, .040, -.056, .119, 'ShoeTrim' if 'ShoeTrim' in s.mats else 'Shoe'), (.062, .035, -.050, .080, 'Shoe'), (.080, .036, -.048, .042, 'Shoe'), (.094, .035, -.045, .034, 'Shoe')], ((2,), 'Sole'), 'Laces')
    def shoes_shoe(s): s._shoe([(0, .042, -.056, .124, 'Black'), (.016, .044, -.058, .128, 'Black'), (.017, .041, -.054, .124, 'Shoe'), (.044, .039, -.052, .112, 'Shoe'), (.062, .034, -.047, .070, 'Shoe'), (.082, .033, -.044, .038, 'Shoe')])
    def shoes_boot(s): s._shoe([(0, .046, -.060, .130, 'Black'), (.022, .048, -.063, .135, 'Black'), (.023, .045, -.059, .130, 'Shoe'), (.052, .044, -.056, .118, 'Shoe'), (.074, .039, -.052, .072, 'Shoe'), (.100, .040, -.050, .046, 'Shoe'), (.128, .042, -.050, .046, 'Shoe'), (.126, .030, -.036, .034, 'Shoe')], None, 'Laces')
    def shoes_slipper(s): s._shoe([(0, .040, -.050, .116, 'Black'), (.014, .042, -.052, .120, 'Shoe'), (.036, .038, -.048, .106, 'Shoe'), (.050, .032, -.042, .056, 'Shoe'), (.042, .024, -.034, .044, 'Shoe')])
    def shoes_heel(s):
        for g in (1, -1):
            foot = U(.012, cap((0, .130, .0), (0, .108, -.008), .019, .020), cap((0, .105, .0), (0, .060, .058), .017, .019), ell((0, .050, .080), (.024, .012, .020))); s.parts.append(at_foot(solid(foot, (-.03, .03, -.04), (.03, .15, .11), 50, 80, 'Skin', 'foot1', sym=False), s.sk, g))
            u = I(.003, off(foot, .005), lambda q: np.maximum(q[:, 1] - .110 + .9 * np.maximum(0, q[:, 2]), -1)); u = U(.004, u, box((0, .024, .066), (.026, .016, .034), .008), cap((0, .072, .006), (0, .036, .050), .013, .018)); s.parts.append(at_foot(solid(u, (0, -.002, -.04), (.032, .13, .115), 60, 140, 'Shoe', 'foot1'), s.sk, g))
            s.parts.append(at_foot(tube([(0, .095, -.018, .013), (0, .050, -.024, .007), (0, 0, -.026, .006)], 5, 'Shoe', 'foot1', up=(1, 0, 0)), s.sk, g))
    def shoes_skate(s):
        s.shoes_boot()
        for g in (1, -1):
            for z in (-.035, .005, .045, .085): s.parts.append(at_foot(lathe([(-.008, .018), (.008, .018)], 7, 'Black', 'foot1').moved((0, -.012, z), 1., (0, 0, 90)), s.sk, g))

    # ---- clothes
    def drape(s, q, top, bot, knee=.45):
        """weights of cloth hanging from the hips: pelvis, then thighs, then a little calf"""
        y = q.V[:, 1]; n = len(y); R = lambda b: rigid(n, b); t = s.sk.weights(np.stack((0 * y, y, 0 * y), 1))[:, 1:2]; lr = sm(-.10, .10, q.V[:, 0])[:, None]; f = .92 * sm(top, top - .15, y)[:, None]; c = knee * sm(s.sk.J['calf1'][1] + .05, s.sk.J['calf1'][1] - .06, y)[:, None]
        q.W = clean((R('pelvis') * (1 - t) + R('torso') * t) * (1 - f) + f * (lr * ((1 - c) * R('thigh1') + c * R('calf1')) + (1 - lr) * ((1 - c) * R('thigh-1') + c * R('calf-1')))); q.bone = None; return q
    def wrap(s, L, a0, a1, mat, n=15, thick=.004, fold=0.):
        """panel around the hips between two angles (0 = front); L: (y, half width, half depth)"""
        flat = max(0, s.be - s.c.get('back', .08)) * .9         # a belly sticks out only at the front
        rows = [[(rx * math.sin(t) * (1 + fold * math.cos(7 * t) * (j / len(L))), y, (rz if math.cos(t) > 0 else rz - flat) * math.cos(t) * (1 + fold * math.cos(7 * t) * (j / len(L)))) for t in np.radians(np.linspace(a0, a1, n))] for j, (y, rx, rz) in enumerate(L)]
        q = sheet(rows, mat, thick=thick); s.parts.append(s.drape(q, s.P + .03, 0)); return q
    def wear_skirt(s, length=.6, flare=1.25, mat='Skirt', fold=.02):
        """length: 0 hip .. 1 ankle"""
        y0, y1 = s.y(.15), s.hipy - length * (s.hipy - s.an); hi, d = s.out + .008, max(s.be, .085) + .014; L = [(y0, s.wa + .006, s.be + .006)] + [(y0 + (y1 - y0) * t, hi * (1 + (flare - 1) * t), d * (1 + (flare - 1) * t)) for t in (.22, .45, .72, 1.)]
        q = s.wrap(L, 0, 360, mat, 19, thick=.005, fold=fold); return q
    def wear_coat(s, length=.5, mat='Top', gap=14, flare=1.15, open_=True):
        """the part of a coat below the waist, open at the front"""
        y0, y1 = s.y(.30), s.hipy - length * (s.hipy - s.an); e = .020; hi, d = max(s.out, s.wa) + e * .8, max(s.be, s.c.get('back', .08)) + e; L = [(y0, s.wa + e * .8, s.be + e * .8)] + [(y0 + (y1 - y0) * t, hi * (1 + (flare - 1) * t), d * (1 + (flare - 1) * t)) for t in (.3, .6, 1.)]
        s.wrap(L, gap, 360 - gap, mat, 17, thick=.007)
    def wear_hem(s, drop=.05, mat='Top', e=.010, trim=None):
        """lower edge of a jacket or shirt worn over the trousers"""
        y0 = s.y(.20); y1 = s.P - drop; L = [(y0, s.wa + e, s.be + e), ((y0 + y1) / 2, max(s.wa, s.hi) + e, max(s.be, .08) + e), (y1, max(s.wa * .98, s.out) + e * .8, max(s.be * .96, .084) + e * 1.2)]
        s.wrap(L, 0, 360, mat, 17, thick=.006)
    def wear_open(s, mat='Jacket', x=.045, e=.016, collar_=None, vest=False, under='Under', low=3):
        """open jacket / vest over a shirt: shell on the torso, its front edges at x"""
        recolor(s.p, 'Top', under, lambda c: c[2] > .02 and abs(c[0]) < x + .012 and c[1] > s.y(.10)) if mat == 'Top' else None
        def front(v, j, i, g): return np.array((g * x * (1.1 if j < 7 else 1 if j < 9 else .85), v[1], v[2] + .004)) if i == 6 else v
        s.parts.append(shell(s.p, (low, 10), (0, 6), lambda j, i: e if j < 9 else e * .6, mat, .008, shape=front))
        if collar_: s.wear_lapel(collar_)
    def wear_bodypanel(s, mat, x, lo=.1, hi=1.): recolor(s.p, 'Top', mat, lambda c: c[2] > .02 and abs(c[0]) < x and s.y(lo) < c[1] < s.y(hi))
    def wear_lapel(s, mat='Top'):
        for g in (1, -1):
            pts = [(g * .050, s.y(.955), .030), (g * .044, s.y(.86), s.ch * .80), (g * .040, s.y(.70), s.ch + .026), (g * .028, s.y(.52), s.ch * .7 + s.be * .3 + .026)]
            q = sheet([[(x + g * w, y, z + .004) for w in (0, .034 * k)] for (x, y, z), k in zip(pts, (.5, 1.15, 1., .1))], mat, thick=0, bone='torso', flip=g < 0); both(q); s.parts.append(q)
    def wear_collar(s, mat='Top', gap=22, h=.024, fl=.026): s.parts.append(collar(s.sk, s.nk + .008, h, fl, mat, s.y(.948), gap, dz=s.sk.J['head'][2] * .9, sx=1.02, dip=.018))
    def wear_stand(s, mat='Top', h=.034): s.parts.append(collar(s.sk, s.nk + .010, h, .010, mat, s.y(.93), 16, dz=s.sk.J['head'][2] * .9, sx=1.02, dip=.012))
    def wear_hoodback(s, mat='Top'):
        r = s.nk + .030; s.parts.append(tube([(r * 1.12 * math.sin(t), s.y(.945) - .030 * max(0, math.cos(t)), -.012 + r * math.cos(t) * (1. if math.cos(t) > 0 else 1.25), .024 + .012 * max(0, -math.cos(t))) for t in np.linspace(0, math.tau, 13)[:-1]], 6, mat, 'torso', closed=True, up=(0, 1, 0)))
    def front(s, x, u):
        """front surface of the torso at sculpt height u"""
        y = s.y(u); T = s.T; j = max(i for i in range(len(T) - 1) if T[i][0] <= y); a, b = T[j], T[j + 1]; t = (y - a[0]) / max(1e-6, b[0] - a[0]); rx, zf, cz = (a[k] * (1 - t) + b[k] * t for k in (1, 2, 4)); bu = s.bu * math.exp(-((abs(x) - s.sh * .47) / (s.sh * .46)) ** 2 - ((y - s.y(.6)) / .04) ** 2)
        return np.array((x, y, cz + zf * max(0, 1 - (abs(x) / rx) ** 2.3) ** (1 / 2.3) + bu))
    def on(s, q, x, u, d=.004): q.V = q.V + s.front(x, u) + (0, 0, d); q.bone = 'torso' if u > .2 else 'pelvis'; s.parts.append(q)
    def wear_buttons(s, n=4, mat='White', lo=.3, hi=.86, e=.004): [s.on(disc((0, 0, 0), .0055, .002, mat, None, 6), 0, u, e) for u in np.linspace(lo, hi, n)]
    def wear_zip(s, mat='Metal', e=.002, x=.004): s.parts.append(ribbon([tuple(s.front(0, u) + (0, 0, e + .003)) for u in np.linspace(.2, .93, 7)], (x, 0, 0), 0, mat, 'torso', out=(0, 0, 1)))
    def wear_tie(s, mat='Tie'):
        P_ = [tuple(s.front(0, u) + (0, 0, .008)) for u in (.93, .87, .62, .36, .28)]; w = [(k, 0, 0) for k in (.010, .008, .014, .019, .002)]; s.parts.append(ribbon(P_, np.array(w), .003, mat, 'torso', out=(0, 0, 1)))
    def wear_pockets(s, mat='Top', u=.66, x=.055, dark=.004): [s.on(cube((0, 0, 0), (.021, .022, .004), mat), g * x, u, dark) for g in (1, -1)]
    def wear_badge(s, mat='Gold', x=.055, u=.74): s.on(disc((0, 0, 0), .014, .003, mat, None, 6), x, u, .004)
    def wear_patch(s, mat='White', w=.045, h=.02, u=.66, x=0., cross=None):
        s.on(cube((0, 0, 0), (w, h, .003), mat), x, u, .003)
        if cross: s.on(cube((0, 0, 0), (.014, .005, .003), cross), x, u, .006); s.on(cube((0, 0, 0), (.005, .014, .003), cross), x, u, .006)
    def wear_backpatch(s, mat='White', w=.05, h=.022, u=.66): q = cube((0, s.y(u), -s.c.get('back', .08) * 1.06 - .002), (w, h, .003), mat, 'torso'); s.parts.append(q)
    def wear_epaulettes(s, mat='Trim'): s.parts += [cube((g * s.sh * .74, s.y(.86) + .012, -.004), (.030, .004, .016), mat, 'torso', (0, 0, -24 * g)) for g in (1, -1)]
    def wear_belt(s, mat='Belt', buckle='Gold', pouches=0):
        L = [(s.y(.150), s.wa * .5 + s.hi * .5 + .008, s.be + .008), (s.y(.075), s.wa * .4 + s.hi * .6 + .008, s.be * .8 + .024)]; q = s.wrap(L, 0, 360, mat, 17, thick=.004); q.W = rigid(len(q.V), 'pelvis'); z = s.be * .9 + .018
        s.parts.append(cube((0, s.y(.112), z), (.013, .011, .003), buckle, 'pelvis'))
        s.parts += [cube((g * (s.hi + .012), s.y(.05), .020), (.014, .028, .022), 'Black', 'pelvis') for g in (1, -1)[:pouches]]
    def wear_bands(s, us=(.32, .56), mat='Reflect', e=.022, vert=True):
        """reflective stripes around a work vest"""
        for u in us:
            j = max(i for i in range(len(s.T)) if s.T[i][0] <= s.y(u)); t = s.T[j]; L = [(s.y(u) + .012, t[1] + e, t[2] + e), (s.y(u) - .012, t[1] + e, t[2] + e)]; q = s.wrap(L, 0, 360, mat, 17, thick=0); q.W = rigid(len(q.V), 'torso')
        if vert: s.parts += [ribbon([tuple(s.front(g * .058, u) + (0, 0, e)) for u in (.32, .5, .66, .80, .88)], (.009, 0, 0), 0, mat, 'torso', out=(0, 0, 1)) for g in (1, -1)]
    def strap(s, mat, x0, x1, w=.011, lo=.5, back=.45, e=.006):
        for g in (1, -1):
            top = s.y(.90) + .010; P_ = [tuple(s.front(g * x0, lo) + (0, 0, e)), tuple(s.front(g * x0, .75) + (0, 0, e)), (g * x1, top - .008, s.ch * .55), (g * x1, top + .004, -.005), (g * x1, top - .014, -.055), (g * x1, s.y(.72), -s.c.get('back', .08) - .010), (g * x1, s.y(back), -s.c.get('back', .08) - .008)]
            s.parts.append(ribbon(P_, (-g * w, 0, 0), .003, mat, 'torso'))
    def wear_tankstraps(s, e=.003): s.strap('Top', .046, .050, .009, .66, .66, e)
    def wear_overalls(s, mat='Legs'):
        recolor(s.p, 'Top', mat, lambda c: c[1] < s.y(.32)); recolor(s.p, 'Belt', mat, lambda c: True)
        rows = [[tuple(s.front(x, u) + (0, 0, .008)) for x in np.linspace(-w, w, 7)] for u, w in ((.74, .052), (.60, .060), (.45, .074), (.28, .088), (.12, .092))]; s.parts.append(sheet(rows, mat, thick=.004, bone='torso', flip=False)); s.on(cube((0, 0, 0), (.034, .026, .003), mat), 0, .55, .011); s.strap(mat, .046, .052, .011, .70, .30, .010); [s.on(disc((0, 0, 0), .008, .003, 'Gold', None, 6), g * .046, .71, .014) for g in (1, -1)]
    def wear_apron(s, mat='Apron', length=.72, bib=True):
        if bib: s.parts.append(sheet([[tuple(s.front(x, u) + (0, 0, .010)) for x in np.linspace(-w, w, 7)] for u, w in ((.78, .046), (.62, .062), (.45, .080), (.24, .092))], mat, thick=.004, bone='torso')); s.strap(mat, .042, .046, .006, .76, .70, .010)
        y1 = s.hipy - length * (s.hipy - s.an); hi = max(s.out, s.wa) + .012; d = s.be + .014; s.wrap([(s.y(.26), s.wa + .012, s.be + .012), (s.P, hi, d), ((s.P + y1) / 2, hi * 1.05, d * 1.06), (y1, hi * 1.10, d * 1.14)], -105, 105, mat, 13)
    def wear_backpack(s, mat='Pack', big=1.):
        b = -s.c.get('back', .08) - .040 * big; k = big; f = U(.02, box((0, s.y(.52), b), (.082 * k, .105 * k, .046 * k), .035), box((0, s.y(.52) + .085 * k, b), (.076 * k, .030, .050 * k), .025)); s.parts.append(solid(f, (0, s.y(.52) - .13 * k, b - .07 * k), (.10 * k, s.y(.52) + .14 * k, b + .06 * k), 50, 110, mat, 'torso'))
        s.parts.append(solid(box((0, s.y(.42), b - .050 * k), (.056 * k, .045 * k, .020), .016), (0, s.y(.42) - .06 * k, b - .08 * k), (.07 * k, s.y(.42) + .06 * k, b), 40, 40, mat, 'torso')); s.strap('Strap', .060, .062, .011, .36, .30, .018)
    def wear_duffel(s, mat='Pack'): q = lathe([(-.14, .045), (-.13, .070), (.13, .078), (.16, .040)], 9, mat, 'torso').moved((-.02, s.y(.42), -s.c.get('back', .08) - .070), 1., (0, 0, -8)); s.parts.append(q); s.strap('Strap', .056, .060, .011, .4, .5, .010)
    def wear_box(s, mat='Pack', trim='Trim'): z = -s.c.get('back', .08) - .105; s.parts += [cube((0, s.y(.62), z), (.115, .115, .092), mat, 'torso'), cube((0, s.y(.62), z - .093), (.060, .034, .002), trim, 'torso'), cube((0, s.y(.62) + .100, z), (.117, .010, .094), trim, 'torso')]; s.strap('Strap', .060, .062, .011, .36, .30, .018)
    def wear_sidebag(s, mat='Pack', g=1, y=.0, w=.050, h=.055, strap=True):
        x = g * (s.hi + .035); s.parts.append(solid(box((0, 0, 0), (.026, h, w), .018), (-.04, -h - .01, -w - .01), (.04, h + .01, w + .01), 40, 60, mat, 'pelvis', sym=False).moved((x, s.y(y) - .02, .005)))
        if strap: P_ = [(x, s.y(y) + h - .02, .03), tuple(s.front(g * .06, .35) + (0, 0, .014)), tuple(s.front(0, .62) + (0, 0, .016)), tuple(s.front(-g * .055, .84) + (0, 0, .012)), (-g * .060, s.y(.90) + .012, -.01), (-g * .02, s.y(.7), -s.c.get('back', .08) - .016), (g * .06, s.y(.35), -s.c.get('back', .08) - .010), (x, s.y(y) + h - .02, -.03)]; s.parts.append(ribbon(P_, (0, .009, 0), .003, 'Strap', 'torso'))
    def necklace(s, mat, r, drop, n=11, pend=None, sides=3):
        P_ = []
        for t in np.linspace(-math.pi * .5, math.pi * .5, n):
            x = (s.nk + .016) * math.sin(t); u = .95 - drop * math.cos(t); P_.append((*(s.front(x, min(.94, u)) + (0, 0, .006)), r))
        P_ = [(-(s.nk + .012), s.y(.96), -.01, r)] + P_ + [(s.nk + .012, s.y(.96), -.01, r)]; s.parts.append(tube(P_, sides, mat, 'torso'))
        if pend: u = .95 - drop - .03; s.on(cube((0, 0, 0), (.004, .017, .003), pend), 0, u, .009); s.on(cube((0, .005, 0), (.011, .004, .003), pend), 0, u, .009)
    def wear_chain(s, drop=.2, r=.0055): s.necklace('Gold', r, drop, sides=4)
    def wear_cross(s, drop=.22, mat='Gold'): s.necklace(mat, .003, drop, pend=mat)
    def wear_pearls(s): s.necklace('Pearl', .0085, .13, 13, sides=4)
    def wear_stethoscope(s):
        s.necklace('Black', .005, .34, 13, sides=4); s.on(disc((0, 0, 0), .014, .004, 'Metal', None, 8), .012, .58, .010)
    def wear_scarf(s, a='Mask', b='MaskStripe', tails=True):
        r = s.nk + .022; q = tube([(r * 1.1 * math.sin(t), s.y(.955), .004 + r * math.cos(t), .023) for t in np.linspace(0, math.tau, 13)[:-1]], 5, a, 'torso', closed=True, up=(0, 1, 0)); q.mat = [b if (k // 5) % 4 < 2 else a for k in range(len(q.F))]; s.parts.append(q)
        if tails:
            for g in (1, -1):
                q = ribbon([tuple(s.front(g * .062, u) + (0, 0, .014)) for u in np.linspace(.90, .14, 9)], (.021, 0, 0), .004, a, 'torso', out=(0, 0, 1)); q.mat = [b if j % 8 % 2 else a for j in range(len(q.F))]; s.parts.append(q)
    def wear_watch(s, g=1, mat='Gold'): s.parts.append(arm_band(s.sk, g, s.sk.lu + s.sk.lf - .016, s.ar * .66, .008, mat, 'fore1'))
    def wear_bangles(s, g=1): [s.parts.append(arm_band(s.sk, g, s.sk.lu + s.sk.lf - .012 - .013 * k, s.ar * .68, .004, 'Gold', 'fore1')) for k in range(2)]
    def wear_puffer(s, mat='Top'):
        for u in (.16, .34, .52, .70):
            j = max(i for i in range(len(s.T)) if s.T[i][0] <= s.y(u)); t = s.T[j]; s.wrap([(s.y(u) + .036, t[1] + .006, t[2] + .006), (s.y(u) + .014, t[1] + .024, t[2] + .024), (s.y(u) - .014, t[1] + .024, t[2] + .024), (s.y(u) - .036, t[1] + .006, t[2] + .006)], 16, 344, mat, 15, thick=0); q = s.parts[-1]; q.W = rigid(len(q.V), 'torso' if u > .2 else 'pelvis')
        for g in (1, -1):
            for t in np.linspace(.05, s.sk.lu + s.sk.lf - .03, 5): q = lathe([(-.020, s.ar * 1.0), (0, s.ar * 1.32), (.020, s.ar * 1.0)], 9, mat, None, caps=(False, False)); q.V = q.V @ s.sk.armR.T + s.sk.J['arm1'] + s.sk.dir * t; q = q if g == 1 else q.mirror(); q.W = s.sk.weights(q.V, 'arm'); s.parts.append(q)
    def wear_stripes(s, mat='White'):
        """sports stripe down the trouser leg"""
        for g in (1, -1): q = ribbon([(g * (cx + rx + .003), y, cz) for y, cx, cz, rx, rz, _ in s.legrows[:8]], (0, 0, -g * .007), 0, mat, None, out=(g, 0, 0)); q.W = s.sk.weights(q.V); s.parts.append(q)
    def wear_kneepads(s, mat='Black'):
        for g in (1, -1): j = s.sk.J['calf1']; s.parts.append(lathe([(-.026, .02), (-.012, .034), (.012, .034), (.026, .02)], 8, mat, 'calf1' if g == 1 else 'calf-1').moved((g * j[0], j[1] + .004, j[2] + s.th * .72), 1., (0, 0, 0)))
    def wear_camo(s, mats=('Camo1', 'Camo2')):
        rng = np.random.default_rng(5); cloth = ('Top',) if s.c.get('camotop') else ('Top', 'Legs')
        for p in s.parts:
            for k in range(len(p.F)):
                if p.mat[k] in cloth: r = rng.random(); p.mat[k] = mats[0] if r < .24 else mats[1] if r < .42 else p.mat[k]
    def wear_camera(s): s.necklace('Black', .004, .42); s.on(cube((0, 0, 0), (.034, .022, .014), 'Black'), 0, .42, .016); s.on(lathe([(-.014, .013), (.014, .015)], 8, 'Metal', None).moved((0, 0, 0), 1., (90, 0, 0)), 0, .42, .038)
    def wear_rifle(s): q = [cube((0, 0, 0), (.007, .17, .010), 'Black', 'torso'), cube((0, -.12, 0), (.008, .055, .018), 'Wood', 'torso'), cube((0, -.01, .024), (.006, .014, .030), 'Black', 'torso')]; [s.parts.append(p.moved((.02, s.y(.55), -s.c.get('back', .08) - .026), 1., (0, 0, 28))) for p in q]
    def wear_armor(s, mat='Armor'): s.wear_open(mat, .002, .020); [s.on(cube((0, 0, 0), (.018, .024, .009), mat), x, .40, .028) for x in (-.05, 0, .05)]
    def wear_radio(s): s.on(cube((0, 0, 0), (.009, .018, .006), 'Black'), -.062, .82, .010); s.on(cube((0, .03, 0), (.002, .014, .002), 'Black'), -.062, .82, .010)
    def wear_basket(s): s.parts += [lathe([(-.05, .055), (.05, .070)], 9, 'Basket', 'pelvis', caps=(True, False)).moved((s.hi + .055, s.y(.0), .03))]
    def wear_pram(s):
        """pushed along: hangs on the pelvis so that it follows the walk"""
        k = 1 / s.S; b = lambda c, h, m, a=None: s.parts.append(cube(np.array(c) * k, np.array(h) * k, m, 'pelvis', a)); s.parts.append(solid(U(.03, box((0, .52 * k, .66 * k), (.17 * k, .12 * k, .32 * k), .03), I(.0, ell((0, .62 * k, .80 * k), (.18 * k, .24 * k, .22 * k)), half((0, 0, -1), -.70 * k))), (0, .34 * k, .30 * k), (.21 * k, .9 * k, 1.05 * k), 50, 150, 'Pram', 'pelvis')); b((0, .655, .56), (.13, .012, .16), 'White')
        for g in (1, -1):
            s.parts.append(tube([(g * .19 * k, .87 * k, .36 * k, .010 * k), (g * .19 * k, .60 * k, .50 * k, .010 * k), (g * .16 * k, .14 * k, .92 * k, .010 * k)], 4, 'Black', 'pelvis', up=(1, 0, 0))); s.parts.append(tube([(g * .17 * k, .42 * k, .86 * k, .010 * k), (g * .16 * k, .14 * k, .42 * k, .010 * k)], 4, 'Black', 'pelvis', up=(1, 0, 0)))
            for z in (.42, .92): s.parts.append(lathe([(-.018 * k, .12 * k), (-.018 * k, .135 * k), (.018 * k, .135 * k), (.018 * k, .12 * k)], 12, 'Black', 'pelvis').moved((g * .19 * k, .135 * k, z * k), 1., (0, 0, 90)))
        s.parts.append(tube([(-.21 * k, .87 * k, .36 * k, .014 * k), (.21 * k, .87 * k, .36 * k, .014 * k)], 5, 'Black', 'pelvis', up=(0, 1, 0)))
    def wear_tray(s, mat='White', goods='Red'):
        """vendor's tray hung in front of the belly"""
        z = s.be + .085; s.parts += [cube((0, s.y(.30), z), (.110, .008, .070), mat, 'torso'), cube((.045, s.y(.30) + .020, z), (.030, .014, .035), goods, 'torso'), cube((-.040, s.y(.30) + .016, z + .01), (.038, .010, .030), 'Gold', 'torso')]; s.strap('Strap', .070, .056, .008, .32, .60, .016)

    # ---- pose and what the hands hold
    HANDS = dict(fwd=(-90, 0, 0), up=(-128, 0, 0), high=(-165, 0, 0), low=(-55, 0, 0), hang=(0, 0, 0), tip=(-70, 0, 0))
    def pose(s):
        c = s.c; P_ = s.POSE; P_.update({k: rot(*v) for k, v in c.get('pose', {}).items()}); P_.setdefault('thigh1', rot(-2, 0, 3)); P_.setdefault('thigh-1', rot(1, 0, -3)); H = c.get('hold', {})
        for g, k in ((1, 'L'), (-1, 'R')):
            if k not in H: P_.setdefault('arm1' if g == 1 else 'arm-1', rot(4, 0, g * (9 + 60 * max(0, s.wa + s.ar * .7 - s.sh * .95)))); P_.setdefault('fore1' if g == 1 else 'fore-1', rot(-14, 0, -g * 4)); continue
            at, how, prop, *a = H[k]; hr = s.HANDS[how] if isinstance(how, str) else how; x, y, z = at; R = rot(hr[0], g * hr[1], g * hr[2]); ik(s.sk, P_, g, (g * x, y, z), (g, -.6, -.4), R)
            if not prop: continue
            Q = getattr(s, 'prop_' + prop)(*a); Q = [Q] if isinstance(Q, Part) else Q; out = .004
            for q in Q: in_hand(q, s.sk, g, s.HL, out, None if how == 'hang' else R @ np.eye(3))
            s.props.setdefault(prop + k, Q)
    # props stand upright around the closed fist (hang: y down from a hand at the side, handle along z)
    def wear_kit(s, key):
        from street_props import kit
        s.parts.extend(kit(s, key, cube))

    def prop_street(s, key):
        from street_props import pieces
        return pieces(s, key, cube, lathe, tube)

    def prop_phone(s): return [cube((0, .035, 0), (.024, .050, .005), 'Phone')]
    def prop_selfie(s): return [tube([(0, -.06, 0, .008), (0, .06, 0, .008), (0, .26, .06, .005)], 6, 'Black', None, up=(1, 0, 0)), cube((0, .30, .07), (.052, .028, .005), 'Phone')]
    def prop_cup(s, mat='White', lid_='Black'): return [lathe([(-.05, .019), (.05, .027)], 9, mat, None), lathe([(.05, .029), (.066, .026)], 9, lid_, None)]
    def prop_glass(s, mat='Drink'): return [lathe([(-.045, .021), (.050, .027)], 9, mat, None)]
    def prop_bottle(s, mat='Bottle', h=.10): return [lathe([(-.05, .024), (h * .5, .024), (h * .8, .009), (h * 1.25, .009)], 8, mat, None), lathe([(h * 1.25, .011), (h * 1.4, .011)], 6, 'Gold', None)]
    def prop_shaker(s): return [lathe([(-.06, .025), (.055, .030)], 10, 'Shaker', None), lathe([(.055, .032), (.085, .030), (.10, .014)], 10, 'Black', None)]
    def prop_pin(s): return [lathe([(-.055, .011), (-.03, .011), (-.028, .026), (.20, .026), (.202, .011), (.24, .011)], 9, 'Wood', None)]
    def prop_cane(s, h=None): h = h or .42; return [tube([(0, -h, 0, .008), (0, .02, 0, .009), (0, .035, -.03, .010), (0, .02, -.055, .008)], 6, 'Wood', None, up=(1, 0, 0))]
    def prop_bag(s, mat='Bag', cross=None):
        q = [solid(U(.02, box((0, -.14, 0), (.026, .070, .058), .024), ell((0, -.18, 0), (.034, .045, .066))), (-.05, -.24, -.08), (.05, -.05, .08), 44, 110, mat, None, sym=False), tube([(0, -.08, .040, .005), (0, .0, .010, .006), (0, 0, -.010, .006), (0, -.08, -.040, .005)], 4, mat, None, up=(1, 0, 0))]
        if cross: q += [cube((g * .034, -.16, 0), (.002, .008, .026), cross) for g in (1, -1)] + [cube((g * .034, -.16, 0), (.0025, .026, .008), cross) for g in (1, -1)]
        return q
    def prop_handbag(s): return s.prop_bag('Bag') + [cube((g * .030, -.12, 0), (.003, .010, .012), 'Gold') for g in (1, -1)]
    def prop_paper(s): return [lathe([(-.10, .020), (.12, .023)], 7, 'White', None).moved((0, 0, 0), 1., (0, 0, 0))]
    def prop_book(s, mat='Book', w=.045, h=.060): return [cube((0, .03, .012), (w, h, .010), 'White'), cube((0, .03, .024), (w + .003, h + .003, .003), mat), cube((0, .03, 0), (w + .003, h + .003, .003), mat)]
    def prop_clip(s, mat='White'): return [cube((0, .03, .030), (.055, .070, .003), 'Wood'), cube((0, .028, .034), (.048, .060, .002), mat), cube((0, .095, .034), (.016, .007, .005), 'Metal')]
    def prop_keys(s): return [hoop((0, -.02, 0), .012, .012, .003, 'Gold', None, 8), cube((0, -.06, 0), (.013, .024, .006), 'Black'), cube((0, -.10, 0), (.004, .018, .002), 'Metal')]
    def prop_jug(s): return [lathe([(-.13, .035), (-.10, .055), (-.05, .062), (.02, .030), (.06, .024), (.075, .034)], 10, 'Copper', None).moved((0, -.01, .066)), tube([(0, .05, .040, .006), (0, .02, .0, .008), (0, -.04, .004, .007)], 5, 'Copper', None, up=(1, 0, 0)), tube([(0, -.07, .12, .012), (0, -.01, .145, .008), (0, .03, .160, .006)], 5, 'Copper', None, up=(1, 0, 0))]
    def prop_cherries(s): R_ = [(0, -.075, .01), (.022, -.085, -.005), (-.022, -.082, 0), (.008, -.105, .012), (-.012, -.110, -.010)]; return [lathe([(-.016, .004), (-.008, .0145), (.008, .0145), (.016, .004)], 6, 'Red', None).moved(c) for c in R_] + [tube([(0, 0, 0, .002), (*c, .002)], 3, 'Leaf', None, up=(1, 0, .3)) for c in R_]
    def prop_flowers(s, a='Petal', b='Petal2'):
        rng = np.random.default_rng(7); Q = [lathe([(-.07, .010), (.02, .010), (.07, .035)], 6, 'Leaf', None)]
        for k in range(11): t = k * 2.4; r = .010 + .0042 * k; Q.append(lathe([(-.008, .006), (.004, .019), (.010, .004)], 6, (a, b, 'Gold')[k % 3], None).moved((r * math.cos(t), .095 + .03 * rng.random() - r * .4, r * math.sin(t)), 1., (15 * math.sin(t), 0, -15 * math.cos(t))))
        return Q
    def prop_flare(s): return [lathe([(-.06, .011), (.06, .012), (.075, .014)], 7, 'Red', None), lathe([(.075, .012), (.10, .022), (.13, .010), (.16, .001)], 7, 'Flame', None)]
    def prop_stamp(s): return [lathe([(-.055, .020), (-.045, .020), (-.040, .008), (.02, .008), (.035, .014), (.05, .006)], 8, 'Stamp', None)]
    def prop_handset(s): return [tube([(0, -.050, .012, .017), (0, -.038, 0, .011), (0, .038, 0, .011), (0, .052, .012, .017)], 6, 'Black', None, up=(1, 0, 0))]
    def prop_case(s, mat='Case', w=.030, h=.060, l=.080): return [cube((0, -h - .030, 0), (w, h, l), mat), tube([(0, -.030, .026, .005), (0, 0, .018, .006), (0, 0, -.018, .006), (0, -.030, -.026, .005)], 4, 'Black', None, up=(1, 0, 0)), cube((0, -h - .030, l * .55), (w + .002, h, .004), 'Strap'), cube((0, -h - .030, -l * .55), (w + .002, h, .004), 'Strap')]
    def prop_aed(s): return s.prop_case('White', .030, .050, .062) + [cube((g * .031, -.08, 0), (.002, .008, .024), 'Red') for g in (1, -1)] + [cube((g * .031, -.08, 0), (.0025, .024, .008), 'Red') for g in (1, -1)]
    def prop_flagpole(s): q = sheet([[(x, .52 + .20 * j + .008 * math.sin(30 * x), .004 + .012 * math.sin(24 * x)) for x in np.linspace(.005, .30, 6)] for j in (0, .5, 1)], 'Flag', thick=0); both(q); return [tube([(0, -.30, 0, .006), (0, .74, 0, .006)], 5, 'Wood', None, up=(1, 0, 0)), q]
    def prop_baton(s): return [lathe([(-.05, .010), (.20, .012), (.21, .008)], 6, 'Black', None)]
    def prop_cone(s): return [lathe([(-.045, .046), (-.036, .046)], 4, 'Cone', None, a0=.785), lathe([(-.036, .032), (.012, .018), (.030, .013), (.070, .005)], 8, None, None, mats=['Cone', 'White', 'Cone'])]
    def prop_censer(s): return [lathe([(-.15, .012), (-.13, .028), (-.10, .030), (-.085, .012), (-.07, .004)], 8, 'Gold', None)] + [tube([(.010 * math.cos(t), -.09, .010 * math.sin(t), .002), (0, 0, 0, .002)], 3, 'Gold', None, up=(1, .2, 0)) for t in (0, 2.1, 4.2)]
    def prop_bucket(s): return [lathe([(-.17, .040), (-.07, .055)], 10, 'Bucket', None), tube([(0, -.07, .054, .003), (0, 0, .012, .004), (0, 0, -.012, .004), (0, -.07, -.054, .003)], 4, 'Metal', None, up=(1, 0, 0))]
    def prop_rod(s): return [tube([(0, -.09, 0, .008), (0, .06, 0, .007), (0, .62, .10, .002)], 5, 'Wood', None, up=(1, 0, 0)), lathe([(-.010, .015), (.010, .015)], 7, 'Metal', None).moved((0, .02, .018), 1., (0, 0, 90))]
    def prop_beans(s): return [lathe([(-.03, .030), (.02, .034), (.03, .020)], 7, 'Bag', None)]

class Module:                                           # what build.make / export expect
    pass

def file_name(key):
    """Roster name -> file and node name; a street role may differ from a hero only by its capital letter"""
    return key if key.islower() else 'npc-' + key.lower().replace(' ', '-')

def module(key):
    from cast_people import CAST
    c = CAST[key]; m = Module(); p = Person(key, c); m.sk, m.S, m.MATS, m.POSE = p.sk, p.S, p.mats, p.POSE; m.VIEW = dict(yaw=-14, h=1.24, cy=.54); m.HL = p.HL
    m.make = lambda: (p.parts, p.props); return m
