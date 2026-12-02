"""Runtime tree meshes: species, seeded variation and four levels of detail, generated on demand (nothing is baked in the world).

tree_mesh(species, lvl, seed) -> (solid, cards): two (pos, uv, col) triangle arrays, origin at the trunk foot, y up, metres.
`solid` = trunk, limbs, crown lumps (vertex colours); `cards` = alpha-tested leaf sprites (atlas()) tinted by vertex colour.
Dev sheets / the draft this came from: drafts/tree_lod/.
"""
import math, random, sys
import numpy as np
from PIL import Image, ImageDraw

def unit(v): v = np.array(v, float); return v/(np.linalg.norm(v)+1e-9)

def anchor_cards(m, base, d, size, col, rnd, kind, n=2, shade=1.0):
    """Sprites rooted at a branch tip: the twig at the card's bottom edge starts exactly on the branch, the cluster grows along d."""
    d = unit(d); ref = np.array([0, 1., 0]) if abs(d[1]) < .9 else np.array([1., 0, 0]); r1 = unit(np.cross(d, ref)); r2 = unit(np.cross(d, r1))
    a0 = rnd.uniform(0, 3.14)
    for i in range(n):
        a = a0+math.pi*i/n; right = (r1*math.cos(a)+r2*math.sin(a))*size*.55*rnd.uniform(.85, 1.15)
        dd = unit(d+rnd.uniform(-.25, .25)*r1+rnd.uniform(-.25, .25)*r2)
        card(m, base, right, dd*size*.5*rnd.uniform(.9, 1.15), (kind, rnd.randint(0, 3)), tuple(int(c*shade) for c in jit(col, rnd, .1)))

def crown_tree(m, top, cr, ch, nl, spr, lvl, rnd, bark, col, kind, droop=0.0, low=False):
    """Imperfect crown: limbs of uneven length and angle, a heavy side, gaps and bare limbs; sprites sit on tips AND along the limbs,
    so leaves reach down into the middle of the crown instead of only capping it."""
    ns = 4; depth = 1 if lvl == 3 else 2; top = np.array(top, float)
    bias = unit([rnd.uniform(-1, 1), 0, rnd.uniform(-1, 1)]); bias_k = rnd.uniform(.05, .2)          # one side grows heavier
    def cl(p, f, d, size, shade, n=2):
        q = p+d*0                                           # (kept for readability)
        anchor_cards(m, q, d, size*rnd.uniform(.6, 1.3), col, rnd, kind, n, shade*rnd.uniform(.8, 1.0))
    def limb(p, d, ln, r, dp, bare):
        ln *= rnd.uniform(.75, 1.25); e = p+d*ln; cyl(m, p, e, r, r*.6, ns, bark)
        fo = np.linalg.norm((e-top)*[1, 1.4, 1])/(cr*1.1+1e-9)
        if not bare:
            for f in ((.25, .5, .75) if dp >= 1 else (.4, .7)):    # sprites along the limb, pointing outward-up at random angles, so the mid crown is leafy too
                if rnd.random() < .92:
                    side = unit(d+np.array([rnd.uniform(-.8, .8), rnd.uniform(-.3, .5), rnd.uniform(-.8, .8)]))
                    cl(p+(e-p)*f, f, side, cr*rnd.uniform(.26, .44), .62+.3*min(1, fo), 2 if lvl == 3 else 3)
        if dp == 0:
            if not bare and rnd.random() > .04:             # a few tips are left bare / broken
                cl(e, 1, d+np.array([0, droop, 0]), cr*.56, .75+.3*min(1, fo), 3 if lvl == 3 else 4)
            return
        for k in range(2 if dp <= 1 else 3):
            a = rnd.uniform(0, 6.28); t = rnd.uniform(.35, 1.1)
            nd = unit(d*math.cos(t)+np.array([math.cos(a), 0, math.sin(a)])*math.sin(t)+np.array([0, rnd.uniform(-.1, .3), 0])+bias*bias_k)
            limb(e, nd, ln*rnd.uniform(.55, .85), r*.62, dp-1, bare or rnd.random() < .04)
    for i in range(nl):
        a = 6.28*i/nl+rnd.uniform(-.5, .5); el = rnd.uniform(.35, 1.2) if not low else rnd.uniform(.1, .5)
        d = unit([math.cos(a)*math.cos(el)*spr*1.2, math.sin(el)+.15, math.sin(a)*math.cos(el)*spr*1.2]+bias*bias_k)
        limb(top, d, cr*rnd.uniform(.4, .72)*(1.0 if not low else 1.15), .13, depth, rnd.random() < .03)
    for i in range(rnd.randint(4, 6)):                      # leafy shoots straight off the upper trunk
        cl(top+np.array([rnd.uniform(-.4, .4), rnd.uniform(-.6, .9), rnd.uniform(-.4, .4)]), 0, unit([rnd.uniform(-1, 1), rnd.uniform(.2, .9), rnd.uniform(-1, 1)]), cr*.5, .6, 3)

LEAFKIND = {"willow": "narrow"}
LEAF_RETAIN = {"palmate": .50, "palmcomp": .55, "ovate": .55, "round": .60, "lobed": .50,
               "pinnate": .90, "serrate": .80, "narrow": .90, "needles": .90}
def _leaf_pts(kind, ln, wd, r):
    """Outline of one leaf, base at (0,0) pointing +x, as polygon points."""
    n = 28; up, dn = [], []
    for i in range(n+1):
        x = i/n
        if kind == "ovate":   w = math.sin(math.pi*x**.75)**.9*(1.0 if x > .1 else .6+x*4)         # heart-ish base, pointed tip
        elif kind == "lobed": w = math.sin(math.pi*x)**.7*(.62+.38*math.cos(x*5.2*math.pi+.6))
        elif kind == "serrate": w = math.sin(math.pi*x**.8)*(.85+.15*(1 if (i % 2) else -1))      # saw-tooth edge
        elif kind == "narrow": w = math.sin(math.pi*x**.9)*.3
        elif kind == "round": w = math.sin(math.pi*x**.9)**.55*(1.0 if x > .12 else .5+x*4)       # near-circular, heart base (Judas tree, mulberry)
        else: w = math.sin(math.pi*x)
        up.append((x*ln, w*wd)); dn.append((x*ln, -w*wd))
    return up+dn[::-1]

def leaf_tex(kind, variant, n=192):
    """Procedural alpha foliage sprite, drawn at 2x and filtered down: (lightness 0..255, alpha 0..255). Tinted at draw time."""
    r = random.Random(hash((kind, variant)) & 0xffff); S = n*2
    L = Image.new("L", (S, S), 0); A = Image.new("L", (S, S), 0); dl, da = ImageDraw.Draw(L), ImageDraw.Draw(A)
    def rot(pts, ox, oy, a): ca, sa = math.cos(a), math.sin(a); return [(ox+ca*x-sa*y, oy+sa*x+ca*y) for x, y in pts]
    def twig(x0, y0, ang, ln, lvl):                        # recursive twig; leaves sit on the tips and along it
        x1, y1 = x0+math.cos(ang)*ln, y0+math.sin(ang)*ln
        dl.line([(x0, y0), (x1, y1)], fill=60, width=max(3, int(8-lvl*2.6))); da.line([(x0, y0), (x1, y1)], fill=255, width=max(3, int(8-lvl*2.6)))
        return x1, y1
    sz = {"palmate": (.2, .2), "palmcomp": (.22, .2), "round": (.14, .13), "ovate": (.17, .15), "lobed": (.2, .13), "serrate": (.11, .09), "narrow": (.26, .05), "pinnate": (.07, .05), "needles": (.2, .012)}[kind]
    base_dens = r.randint(26, 42) if kind not in ("pinnate", "needles", "palmate", "palmcomp") else r.randint(7, 12)
    dens = max(3, round(base_dens * LEAF_RETAIN[kind]))
    curve = r.uniform(-.35, .35); ang = -math.pi/2+r.uniform(-.2, .2); x, y = S*.5, S*.97; pts = [(x, y)]
    seg = S*.82/4
    for _ in range(4):                                     # main twig, slightly bowed
        ang += curve*.3; x, y = twig(x, y, ang, seg, 0); pts.append((x, y))
    leaves = []
    for i in range(dens):
        t = r.random(); k = min(3, int(t*4)); bx, by = pts[k]; ex, ey = pts[k+1]; f = t*4-k
        px, py = bx+(ex-bx)*f, by+(ey-by)*f; side = r.choice((-1, 1)) if kind != "needles" else r.choice((-1, 1))
        la = math.atan2(ey-by, ex-bx)+side*r.uniform(.5, 1.3); ln_ = S*sz[0]*r.uniform(.75, 1.3)*(1.15-.5*t*.0)
        leaves.append((t, px, py, la, ln_))
    if kind not in ("pinnate", "needles"):
        for _ in range(r.randint(1, 2)):                    # side twigs for body
            k = r.randint(1, 3); bx, by = pts[k]; a2 = ang+r.choice((-1, 1))*r.uniform(.6, 1.1); ex, ey = twig(bx, by, a2, seg*r.uniform(.8, 1.4), 1)
            for _ in range(dens//3): leaves.append((r.random(), ex+r.uniform(-.06, .06)*S, ey+r.uniform(-.06, .06)*S, a2+r.uniform(-1, 1), S*sz[0]*r.uniform(.7, 1.2)))
    leaves.append((1, pts[-1][0], pts[-1][1], ang, S*sz[0]*1.2))                # terminal leaf
    crowding = base_dens * sz[0] * sz[1] * 3.0
    if kind in ("palmate", "palmcomp"):
        crowding *= 2.5
    elif kind == "pinnate":
        crowding *= 0.2
    elif kind == "needles":
        crowding *= 0.35
    cut = 0.1 + 0.4 * min(1.0, crowding)
    for t, px, py, la, ln_ in sorted(leaves, key=lambda q: q[0]):
        if r.random() < cut:
            continue
        shade = int(r.uniform(.45, 1.0)*255*(.7+.3*t))                           # lower / inner leaves darker, tips brighter
        if kind == "pinnate":                               # compound leaf: rachis with paired leaflets
            ex, ey = px+math.cos(la)*ln_*1.7, py+math.sin(la)*ln_*1.7; dl.line([(px, py), (ex, ey)], fill=70, width=3); da.line([(px, py), (ex, ey)], fill=255, width=3)
            for q in range(7):
                f = (q+1)/8
                for sd in (-1, 1):
                    c = (px+(ex-px)*f, py+(ey-py)*f); poly = rot([(0, 0), (S*.03, S*.012), (S*.06, 0), (S*.03, -S*.012)], c[0], c[1], la+sd*1.1)
                    dl.polygon(poly, fill=int(shade*r.uniform(.8, 1.0))); da.polygon(poly, fill=255)
            continue
        if kind == "needles":                               # a spray of needles fanning out of the twig
            for q in range(10):
                a3 = la+r.uniform(-.8, .8); l3 = ln_*r.uniform(.5, 1.0); ex, ey = px+math.cos(a3)*l3, py+math.sin(a3)*l3
                dl.line([(px, py), (ex, ey)], fill=int(shade*r.uniform(.7, 1)), width=3); da.line([(px, py), (ex, ey)], fill=255, width=3)
            continue
        if kind in ("palmate", "palmcomp"):                  # plane / maple: 5 pointed lobes from one base; chestnut: 7 long leaflets
            nl = 5 if kind == "palmate" else 7
            for q in range(nl):
                a4 = la+(q-(nl-1)/2)*(.62 if kind == "palmate" else .42); l4 = ln_*(1.0-.22*abs(q-(nl-1)/2)/((nl-1)/2)*(1 if kind == "palmate" else .5))
                poly = rot(_leaf_pts("serrate" if kind == "palmate" else "ovate", l4, l4*(.26 if kind == "palmate" else .3), r), px, py, a4)
                dl.polygon(poly, fill=int(shade*r.uniform(.85, 1.0))); da.polygon(poly, fill=255); dl.line(rot([(0, 0), (l4*.9, 0)], px, py, a4), fill=min(255, shade+55), width=2)
            continue
        poly = rot(_leaf_pts(kind, ln_, ln_*sz[1]/sz[0]*r.uniform(.85, 1.15), r), px, py, la)
        dl.polygon(poly, fill=shade); da.polygon(poly, fill=255)
        mid = rot([(0, 0), (ln_*.92, 0)], px, py, la)                             # midrib and side veins, lighter than the blade
        dl.line(mid, fill=min(255, shade+60), width=2)
        for q in range(1, 5):
            vx = ln_*q*.2
            for for_ in (-1, 1):
                dl.line(rot([(vx, 0), (vx+ln_*.14, for_*ln_*sz[1]/sz[0]*.55)], px, py, la), fill=min(255, shade+35), width=1)
    Li, Ai = L.resize((n, n), Image.LANCZOS), A.resize((n, n), Image.LANCZOS)
    return np.array(Li, np.uint8), np.array(Ai, np.uint8)
_TEX = {}
def tex(key):
    if key not in _TEX: _TEX[key] = leaf_tex(*key)
    return _TEX[key]

def card(m, c, right, up, t, col):
    """One alpha-tested leaf-cluster quad = 2 triangles"""
    c, right, up = np.array(c, float), np.array(right, float), np.array(up, float)
    q = [c-right, c+right, c+right+up*2, c-right+up*2]
    m.card.append((q, t, col)); m.ncard += 2

def cards_at(m, c, size, n, col, rnd, kind, flat=False):
    for i in range(n):
        a = math.pi*i/n+rnd.uniform(-.3, .3); tilt = rnd.uniform(-.5, .5)
        right = np.array([math.cos(a), 0, math.sin(a)])*size*.5; up = np.array([math.sin(a)*tilt*.5, 1, -math.cos(a)*tilt*.5]); up = up/np.linalg.norm(up)*size*.5
        if flat: up = np.array([0, 0, 0.]) + np.array([-math.sin(a), 0, math.cos(a)])*size*.5
        card(m, np.array(c)-up*(0 if flat else 1)*1.0, right*rnd.uniform(.8, 1.2), up*rnd.uniform(.8, 1.2), (kind, rnd.randint(0, 3)), jit(col, rnd, .12))

class M:
    def __init__(s): s.t = []; s.card = []; s.ncard = 0          # (p0,p1,p2,rgb) lit later
    def tri(s, a, b, c, col): s.t.append((np.array(a, float), np.array(b, float), np.array(c, float), col))
    def n(s): return len(s.t)+s.ncard

def cyl(m, p0, p1, r0, r1, n, col):
    p0, p1 = np.array(p0, float), np.array(p1, float); d = p1 - p0; d /= np.linalg.norm(d) + 1e-9
    u = np.cross(d, (1, 0, 0) if abs(d[0]) < .9 else (0, 0, 1)); u /= np.linalg.norm(u); v = np.cross(d, u)
    for i in range(n):
        a0, a1 = 2*math.pi*i/n, 2*math.pi*(i+1)/n
        q = [p0+(u*math.cos(a)+v*math.sin(a))*r0 for a in (a0, a1)] + [p1+(u*math.cos(a)+v*math.sin(a))*r1 for a in (a1, a0)]
        m.tri(q[0], q[1], q[2], col); m.tri(q[0], q[2], q[3], col)

def ico(sub):
    t = (1+5**.5)/2
    V = [(-1,t,0),(1,t,0),(-1,-t,0),(1,-t,0),(0,-1,t),(0,1,t),(0,-1,-t),(0,1,-t),(t,0,-1),(t,0,1),(-t,0,-1),(-t,0,1)]
    F = [(0,11,5),(0,5,1),(0,1,7),(0,7,10),(0,10,11),(1,5,9),(5,11,4),(11,10,2),(10,7,6),(7,1,8),(3,9,4),(3,4,2),(3,2,6),(3,6,8),(3,8,9),(4,9,5),(2,4,11),(6,2,10),(8,6,7),(9,8,1)]
    V = [np.array(v, float)/np.linalg.norm(v) for v in V]
    for _ in range(sub):
        nf = []
        for a, b, c in F:
            ids = []
            for x, y in ((a, b), (b, c), (c, a)):
                w = (V[x]+V[y]); V.append(w/np.linalg.norm(w)); ids.append(len(V)-1)
            nf += [(a, ids[0], ids[2]), (b, ids[1], ids[0]), (c, ids[2], ids[1]), (ids[0], ids[1], ids[2])]
        F = nf
    return V, F

SEA = {"on": False}
def blob(m, c, rx, ry, rz, sub, col, rnd, noise=0.0, flat=0.0):
    if SEA["on"]:                                            # fall: each lump drifts toward its own autumn colour, late fall drops lumps
        if rnd.random() < SEA["drop"]: return
        col = jit(mix(col, rnd.choice(SEA["cols"]), SEA["t"]*rnd.uniform(.6, 1.0)), rnd, .06)
    V, F = ico(sub)
    P = []
    for v in V:
        k = 1 + rnd.uniform(-noise, noise)
        y = v[1]*ry*k
        P.append(np.array(c) + np.array([v[0]*rx*k, y, v[2]*rz*k]))
    for a, b, d in F:
        cy = (V[a][1]+V[b][1]+V[d][1])/3
        sh = 0.72 + 0.4*(cy*.5+.5)                      # darker underside, lighter top
        cc = tuple(min(255, int(x*sh*rnd.uniform(.94, 1.06))) for x in col)
        m.tri(P[a], P[b], P[d], cc)

def tiers(m, x, z, y0, y1, rad, n_t, sides, col, rnd, droop=0.0, ripple=0.0, spikes=0):
    """stacked conifer skirts; each = ring at lower edge -> apex of the tier"""
    for t in range(n_t):
        f = t/(n_t-1 if n_t > 1 else 1)
        yb = y0 + (y1-y0)*f*0.82; yt = yb + (y1-y0)*(1.0/n_t)*1.9 + 0.3 if t < n_t-1 else y1
        r = rad*(1-f*0.82)
        top = (x, yt, z)
        for i in range(sides):
            a0, a1 = 2*math.pi*i/sides, 2*math.pi*(i+1)/sides
            r0 = r*(1+rnd.uniform(-ripple, ripple)); r1 = r*(1+rnd.uniform(-ripple, ripple))
            p0 = (x+math.cos(a0)*r0, yb-droop*r0, z+math.sin(a0)*r0); p1 = (x+math.cos(a1)*r1, yb-droop*r1, z+math.sin(a1)*r1)
            sh = 0.8+0.3*math.cos(a0+.8)
            lo = tuple(min(255, int(c*sh*.75)) for c in col); hi = tuple(min(255, int(c*sh*1.12)) for c in col)
            mid = ((p0[0]+p1[0]+2*x)/4, yb+(yt-yb)*.35-droop*r*.3, (p0[2]+p1[2]+2*z)/4)
            if spikes:
                m.tri(p0, p1, mid, lo); m.tri(p0, mid, top, hi); m.tri(mid, p1, top, hi)
            else:
                m.tri(p0, p1, top, hi)
            m.tri(p1, p0, (x, yb-.2, z), lo)

BARK = (92, 70, 50)
def jit(c, rnd, a=.12): return tuple(max(0, min(255, int(v*rnd.uniform(1-a, 1+a)))) for v in c)
def mix(a, b, t): return tuple(int(x+(y-x)*t) for x, y in zip(a, b))
GREENS = [(84,140,62),(70,128,58),(96,150,64),(110,140,52),(62,114,54),(124,150,70)]
AUTUMN = [(196,120,40),(210,170,50),(170,70,40)]
# species: kind, bark, leaf palette, base height, trunk fraction, crown radius / height factors
SPECIES = {   # Skopje / Balkan street, park, riverside and hill trees
 "spruce":   dict(kind="conifer", bark=BARK, pal=[(46,92,56),(40,84,60),(56,100,60)], h=(8,14), rad=(2.2,3.2), tiers=(8,11), droop=(.1,.3)),
 "blackpine":dict(kind="conifer", bark=(76,58,46), pal=[(38,78,50),(46,88,52)], h=(9,16), rad=(2.4,3.4), tiers=(6,9), droop=(0,.1)),
 "cedar":    dict(kind="conifer", bark=(90,70,56), pal=[(52,98,80),(60,106,88)], h=(9,15), rad=(3.2,4.4), tiers=(5,7), droop=(.3,.5)),
 "cypress":  dict(kind="column", bark=(100,80,60), pal=[(40,86,52),(48,96,56)], h=(8,14), rad=(.8,1.3), tf=.08),
 "poplar":   dict(kind="column", bark=BARK, pal=[(70,130,58),(84,140,62)], h=(11,18), rad=(1.1,1.7), tf=.2),
 "plane":    dict(kind="broad", bark=(150,142,122), pal=[(98,142,60),(108,150,64)], h=(12,20), rad=(4.5,6.2), ry=.62, tf=.32, lumps=(7,10), spread=(1.0,1.3), fall=[(200,150,50),(176,120,40),(150,100,40)], leaf="palmate"),
 "linden":   dict(kind="broad", bark=(90,76,62), pal=[(80,134,58),(90,142,62)], h=(10,16), rad=(3.2,4.6), ry=.85, tf=.3, lumps=(6,8), spread=(.8,1.1), fall=[(210,180,60),(190,150,50)], leaf="ovate"),
 "chestnut": dict(kind="broad", bark=(84,66,52), pal=[(52,104,48),(60,112,50)], h=(10,15), rad=(3.6,5), ry=.8, tf=.3, lumps=(6,8), spread=(.9,1.1), fall=[(190,110,40),(160,80,36)], leaf="palmcomp"),
 "locust":   dict(kind="broad", bark=(70,58,50), pal=[(116,150,70),(126,158,76)], h=(10,16), rad=(3,4.2), ry=.7, tf=.4, lumps=(5,7), spread=(.9,1.2), fall=[(220,200,70),(200,170,50)], leaf="pinnate"),
 "ailanthus":dict(kind="broad", bark=(110,100,88), pal=[(96,138,62),(106,146,66)], h=(8,14), rad=(3,4.4), ry=.7, tf=.36, lumps=(5,7), spread=(1.0,1.3), fall=[(200,170,60)], leaf="pinnate"),
 "oak":      dict(kind="broad", bark=(84,66,50), pal=[(72,118,52),(86,126,50),(96,120,48)], h=(8,13), rad=(4,5.6), ry=.62, tf=.26, lumps=(6,9), spread=(1.0,1.3), fall=[(170,110,40),(150,90,40)], leaf="lobed"),
 "walnut":   dict(kind="broad", bark=(96,88,78), pal=[(84,128,56),(92,136,58)], h=(9,14), rad=(4,5.5), ry=.75, tf=.3, lumps=(6,8), spread=(1.0,1.2), fall=[(200,170,60),(170,130,50)], leaf="pinnate"),
 "maple":    dict(kind="broad", bark=(92,80,68), pal=[(90,140,56),(100,148,60)], h=(8,13), rad=(3,4.2), ry=.8, tf=.34, lumps=(5,7), spread=(.8,1.1), fall=[(196,60,36),(210,110,40),(220,170,50)], leaf="palmate"),
 "judas":    dict(kind="broad", bark=(72,56,48), pal=[(86,130,70),(94,138,74)], h=(5,8), rad=(2.4,3.4), ry=.8, tf=.3, lumps=(4,6), spread=(.9,1.2), fall=[(220,190,70),(200,150,60)], leaf="round"),
 "mulberry": dict(kind="broad", bark=(98,84,70), pal=[(100,144,60),(110,152,64)], h=(6,10), rad=(3,4.2), ry=.85, tf=.3, lumps=(5,7), spread=(.8,1.1), fall=[(220,200,70)], leaf="round"),
 "birch":    dict(kind="broad", bark=(228,228,220), pal=[(96,150,64),(110,160,70)], h=(8,12), rad=(2.4,3.3), ry=.9, tf=.38, lumps=(4,6), spread=(.7,1.0), fall=[(220,190,60)], leaf="serrate"),
 "willow":   dict(kind="weep", bark=(86,72,54), pal=[(120,150,70),(132,158,76)], h=(9,13), rad=(3.2,4.2), tf=.42, fall=[(200,180,70)]),
 "oldpine":  dict(kind="broad", bark=(110,76,52), pal=[(58,104,56),(66,112,58)], h=(9,14), rad=(3.5,4.8), ry=.28, tf=.68, lumps=(5,7), spread=(1.0,1.4), leaf="needles"),
 "dead":     dict(kind="dead", bark=(80,66,54), h=(5,9), rad=(1.6,2.6), tf=.5),
 "bush":     dict(kind="bush", bark=BARK, pal=[(68,112,48),(82,126,54),(58,98,42),(108,132,58),(72,118,68)], h=(.6,1.0), rad=(.5,.9)),
}

def branches(m, base, d, ln, r, depth, rnd, col, leaf, sides, leaf_sub, leaf_r, spread=0.7, kids=3):
    end = np.array(base)+np.array(d)*ln
    cyl(m, base, end, r, r*.62, sides, col)
    if depth == 0:
        if leaf_sub >= 0: blob(m, end, leaf_r, leaf_r*.8, leaf_r, leaf_sub, jit(leaf, rnd, .06), rnd, .22)
        return
    for k in range(kids):
        a = rnd.uniform(0, 6.28); t = spread*rnd.uniform(.7, 1.3)
        nd = np.array(d)*math.cos(t)+np.array([math.cos(a), 0, math.sin(a)])*math.sin(t)
        nd[1] += .25; nd /= np.linalg.norm(nd)
        branches(m, end, nd, ln*.85, r*.62, depth-1, rnd, col, leaf, sides, leaf_sub, leaf_r, spread, kids)

def params(species, seed):
    """Everything that varies between two trees of one species, drawn from the seed (same for every LOD)."""
    sp = SPECIES[species]; r = random.Random(seed*7919+13); u = lambda ab: r.uniform(*ab)
    p = dict(sp); p["H"] = u(sp["h"]); p["R"] = u(sp["rad"]); p["lean"] = (r.uniform(-.1, .1)*p["H"], r.uniform(-.1, .1)*p["H"])
    p["col"] = jit(r.choice(sp.get("fall", AUTUMN)) if sp["kind"] in ("broad", "weep") and r.random() < .1 else (r.choice(sp["pal"]) if "pal" in sp else BARK), r, .08)
    p["bark"] = jit(sp["bark"], r, .12); p["asym"] = (r.uniform(-.25, .25)*p["R"], r.uniform(-.25, .25)*p["R"])
    p["aspect"] = r.uniform(.85, 1.2); p["nl"] = r.randint(*sp["lumps"]) if "lumps" in sp else 0
    p["spr"] = u(sp["spread"]) if "spread" in sp else 1.0; p["ntier"] = r.randint(*sp["tiers"]) if "tiers" in sp else 0
    p["dr"] = u(sp["droop"]) if "droop" in sp else 0; p["seed"] = r.randint(0, 99999)
    return p

FALL = {0: None, 1: dict(t=.45, drop=0.0), 2: dict(t=.95, drop=0.0), 3: dict(t=1.0, drop=.3)}   # summer, early, full, late fall
FALLCOLS = [(196,120,40),(210,170,50),(170,70,40),(184,140,44),(150,60,36)]
def tree(species, lvl, seed=7, season=0, cards=True):
    p = params(species, seed)
    ever = p["kind"] in ("conifer", "column") and species not in ("poplar",)
    f = FALL[season] if not ever else None
    SEA.update(on=bool(f))
    if f:
        r0 = random.Random(seed*31+5); fc = p.get('fall') or FALLCOLS; base = r0.choice(fc)
        SEA.update(f, cols=[base, mix(base, r0.choice(fc), .5), r0.choice(fc)])
    rnd = random.Random(p["seed"]); m = M(); k = p["kind"]
    H, R, col, bark = p["H"], p["R"], p["col"], p["bark"]; lx, lz = p["lean"]; ax, az = p["asym"]
    ns = (4, 6, 8, 8)[lvl-1]
    if k == "conifer":
        th = H*.18; cyl(m, (0,0,0), (lx*.3, th+1, lz*.3), .22, .1, ns, bark)
        n = (2, max(3, p["ntier"]//2), p["ntier"], p["ntier"]+2)[lvl-1]
        tiers(m, lx, lz, th-.4, H, R, n, (7, 8, 10, 12)[lvl-1], col, rnd, p["dr"]*(lvl>2), .1*(lvl>2)+.06*(lvl>3), lvl == 4)
    elif k == "column":
        th = H*p["tf"]; w = R; top = H-th
        cyl(m, (0,0,0), (lx*.4, th+1, lz*.4), .15, .08, ns, bark)
        if lvl == 1: blob(m, (lx, th+top/2, lz), w*.8, top/2, w*.8, 0, col, rnd)
        elif lvl == 2: blob(m, (lx, th+top/2, lz), w, top/2, w, 1, col, rnd, .1)
        else:
            n = 4 if lvl == 3 else 8
            for i in range(n):
                f = i/(n-1); ww = w*(1-abs(f-.4)*.6)
                blob(m, (lx*(.6+.4*f)+rnd.uniform(-.2, .2), th+top*(.08+.84*f), lz+rnd.uniform(-.2, .2)), ww, top/n*1.15, ww, 1, col, rnd, .2)
            if lvl == 4:
                for i in range(8):
                    a = i*2.4; y = th+top*(.1+.8*(i/7)); e = (lx+math.cos(a)*w*.9, y+.5, lz+math.sin(a)*w*.9)
                    cyl(m, (lx, y, lz), e, .05, .03, 5, bark); blob(m, e, w*.4, w*.45, w*.4, 0, col, rnd, .2)
    elif k == "weep":
        th = H*p["tf"]; cyl(m, (0,0,0), (lx, th, lz), .3, .16, ns, bark)
        if lvl == 1: blob(m, (lx, th+R*.45, lz), R, R*.9, R, 0, col, rnd)
        elif cards and lvl >= 3:
            top = np.array((lx, th, lz)); cyl(m, (0,0,0), top, .3, .16, ns, bark)
            for i in range(8 if lvl == 3 else 10):            # limbs arch up and out, then curtains of narrow-leaf sprites hang from them
                a = 6.28*i/(8 if lvl == 3 else 10)+rnd.uniform(-.2, .2); d = unit([math.cos(a)*.9, 1.0, math.sin(a)*.9]); e = top+d*R*.8; e2 = e+unit([math.cos(a), .15, math.sin(a)])*R*.55
                cyl(m, top, e, .14, .09, ns, bark); cyl(m, e, e2, .09, .05, ns, bark)
                for q in range(2 if lvl == 3 else 3):
                    f = (q+1)/(2 if lvl == 3 else 3); pt = e+(e2-e)*f; anchor_cards(m, pt, (math.cos(a)*.15, -1, math.sin(a)*.15), R*1.1, col, rnd, "narrow", 2, .7+.3*f)
        elif lvl == 2:
            blob(m, (lx, th+R*.85, lz), R*.85, R*.5, R*.85, 1, col, rnd, .15)
        else:
            nb = (0, 4, 6, 9)[lvl-1]
            blob(m, (lx, th+R*.85, lz), R*.85, R*.5, R*.85, 1, col, rnd, .15)
            for i in range(nb*3):                            # hanging curtains
                a = 6.28*i/(nb*3)+rnd.uniform(-.2, .2); rr = R*rnd.uniform(.55, 1.0); cx, cz = lx+math.cos(a)*rr, lz+math.sin(a)*rr
                blob(m, (cx, th+R*.45, cz), R*.17, R*.6, R*.17, 0 if lvl < 4 else 1, mix(col, (60, 100, 50), rnd.random()*.4), rnd, .15)
            if lvl == 4:
                for i in range(6):
                    a = i*1.05; e = (lx+math.cos(a)*R*.6, th+R*.9, lz+math.sin(a)*R*.6); cyl(m, (lx, th, lz), e, .1, .05, 6, bark)
    elif k == "dead":
        th = H*p["tf"]; cyl(m, (0,0,0), (lx, th+H*.2, lz), .2, .06, ns, bark)
        nb = (3, 5, 7, 10)[lvl-1]
        for i in range(nb):
            a = rnd.uniform(0, 6.28); y = th*rnd.uniform(.5, 1.0)+H*.15; ln = R*rnd.uniform(.7, 1.2)
            e = (lx+math.cos(a)*ln, y+ln*.8, lz+math.sin(a)*ln); cyl(m, (lx*.8, y, lz*.8), e, .1, .02, 4 if lvl < 3 else 6, bark)
            if lvl == 4:
                e2 = (e[0]+math.cos(a+.6)*ln*.5, e[1]+ln*.35, e[2]+math.sin(a+.6)*ln*.5); cyl(m, e, e2, .05, .01, 5, bark)
    else:                                                    # broadleaf: lime, oak, birch, acacia, stone pine
        th = H*p["tf"]; cr = R; ch = cr*p["ry"]*p["aspect"]
        cx, cz = lx+ax*.3, lz+az*.3; cy = th+ch*.85
        if cards and lvl >= 3:
            top = (lx, th*.85+.3, lz); cyl(m, (0,0,0), top, .25, .13, ns, bark)
            crown_tree(m, top, cr, ch, p["nl"], p["spr"], lvl, rnd, bark, col, p.get('leaf', 'ovate'), low=(species == "oldpine"))
        elif lvl == 1:
            cyl(m, (0,0,0), (lx, th, lz), .17, .12, ns, bark); blob(m, (cx, cy, cz), cr*.88, ch*.88, cr*.88, 0, col, rnd)
        elif lvl == 2:
            cyl(m, (0,0,0), (lx, th+.8, lz), .22, .1, ns, bark); blob(m, (cx, cy, cz), cr*.9, ch*.9, cr*.9, 1, col, rnd, .12)
        elif lvl == 3:
            cyl(m, (0,0,0), (lx, th+.8, lz), .24, .1, ns, bark)
            n = p["nl"]
            for i in range(n):
                a = i*6.28/n+rnd.uniform(-.3, .3); d = cr*.5*p["spr"]
                blob(m, (cx+math.cos(a)*d, cy+rnd.uniform(-.2, .4)*ch, cz+math.sin(a)*d), cr*.62, ch*.7, cr*.62, 1, jit(col, rnd, .05), rnd, .2)
            blob(m, (cx, cy+ch*.35, cz), cr*.6, ch*.6, cr*.6, 1, col, rnd, .2)
        else:
            nk = 3 if p["nl"] < 6 else 4
            branches(m, (0,0,0), (lx/th*0 + lx*.05, 1, lz*.05), th*.75+.4, .26, 2, rnd, bark, col, 8, 1, cr*.36*(p["spr"]**.3), p["spr"]*.95, nk)
    return m



# ------------------------------------------------------------------ game interface
LEAF_KINDS = ["palmate", "palmcomp", "ovate", "round", "lobed", "pinnate", "serrate", "narrow", "needles"]
ATLAS_N = 128                                              # px per sprite (the draft's 192 px, filtered down): 4 variants per leaf kind
_ATLAS = {}


def atlas():
    """RGBA atlas of all leaf sprites (rows = leaf kind, 4 variants across): grey lightness in RGB, coverage in A; the tree's vertex
    colour tints it.  Built once (about a second)."""
    if "img" not in _ATLAS:
        n = ATLAS_N
        img = np.zeros((n*(len(LEAF_KINDS)+1), n*4, 4), np.uint8)
        img[n*len(LEAF_KINDS):, :] = 255                    # last row: opaque white, for trunks / limbs / crown lumps (their uv points here)
        for r, k in enumerate(LEAF_KINDS):
            for v in range(4):
                L, A = tex((k, v))
                L = np.asarray(Image.fromarray(L).resize((n, n), Image.LANCZOS)); A = np.asarray(Image.fromarray(A).resize((n, n), Image.LANCZOS))
                lt = np.clip(L.astype(np.float32)/255*.9+.25, 0, 1)*255
                img[r*n:(r+1)*n, v*n:(v+1)*n, :3] = lt.astype(np.uint8)[..., None]
                img[r*n:(r+1)*n, v*n:(v+1)*n, 3] = A
        _ATLAS["img"] = img
    return _ATLAS["img"]


def _uv(key):
    kind, v = key; r = LEAF_KINDS.index(kind); nr = len(LEAF_KINDS)+1
    u0, u1, v0, v1 = v/4, (v+1)/4, r/nr, (r+1)/nr
    return (u0, v1), (u1, v1), (u1, v0), (u0, v0)          # bottom-left, bottom-right, top-right, top-left of the sprite


_MESH = {}
BUSH_KIND = 255
BUSH_VARIANTS = 8


def tree_mesh(species, lvl, seed):
    """Cached (solid, cards) arrays for one tree; each is (pos float32 Nx3, uv float32 Nx2, col uint8 Nx4), triangle lists."""
    key = (species, lvl, seed)
    if key not in _MESH:
        if species == "bush":
            m = M()
            rnd = random.Random(seed * 7919 + 13)
            pal = SPECIES[species]["pal"]
            for i in range(2 if lvl <= 2 else 4):
                a = 2 * math.pi * i / (2 if lvl <= 2 else 4) + rnd.uniform(-.25, .25)
                cx, cz = math.cos(a) * rnd.uniform(0.0, .18), math.sin(a) * rnd.uniform(0.0, .18)
                width, h = rnd.uniform(.62, .92), rnd.uniform(.58, .92)
                col = jit(rnd.choice(pal), rnd, .12)
                cards_at(m, (cx, .12, cz), width, 3 if lvl <= 2 else 5, col, rnd, "round", flat=True)
                right = np.array([math.cos(a), 0.0, math.sin(a)]) * width * .42
                card(m, (cx, .06, cz), right, (0.0, h * .43, 0.0), ("round", seed % 4), col)
                a += math.pi / 2
                right = np.array([math.cos(a), 0.0, math.sin(a)]) * width * .42
                card(m, (cx, .06, cz), right, (0.0, h * .43, 0.0), ("round", (seed + i) % 4), jit(col, rnd, .08))
        else:
            m = tree(species, lvl, seed)
        if m.t:
            pos = np.array([[t[0], t[1], t[2]] for t in m.t], np.float32).reshape(-1, 3)
            col = np.array([[*t[3][:3], 255] for t in m.t for _ in range(3)], np.uint8)
            sol = (pos, np.full((len(pos), 2), (.5, 1 - .5/(len(LEAF_KINDS)+1)), np.float32), col)
        else:
            sol = (np.zeros((0, 3), np.float32), np.zeros((0, 2), np.float32), np.zeros((0, 4), np.uint8))
        P, U, C = [], [], []
        for q, tk, c in m.card:
            uv = _uv(tk)
            for a, b, d in ((0, 1, 2), (0, 2, 3)):
                P += [q[a], q[b], q[d]]; U += [uv[a], uv[b], uv[d]]; C += [(*c[:3], 255)]*3
        crd = (np.array(P, np.float32).reshape(-1, 3), np.array(U, np.float32).reshape(-1, 2), np.array(C, np.uint8).reshape(-1, 4))
        ys = np.concatenate([a[0][:, 1] for a in (sol, crd) if len(a[0])] or [np.zeros(1)])
        h = max(2.0, float(ys.max()))
        for arrs, flag in ((sol, 0), (crd, 128)):           # vertex alpha = wind: bit 7 marks sprites (they flutter), the rest is the sway weight
            if len(arrs[0]):
                arrs[2][:, 3] = (flag + np.clip(arrs[0][:, 1] / h, 0, 1) ** 1.6 * 127).astype(np.uint8)
        _MESH[key] = (sol, crd)
    return _MESH[key]


VARIANTS = 6                                               # distinct seeds per species and level; yaw / size / tint vary on top

URBAN = [("plane", 5), ("linden", 5), ("chestnut", 3), ("locust", 4), ("ailanthus", 3), ("maple", 3), ("mulberry", 2), ("judas", 2),
         ("birch", 2), ("walnut", 1), ("oak", 1), ("willow", 1), ("poplar", 2), ("cypress", 1), ("blackpine", 2), ("spruce", 1), ("cedar", 1), ("oldpine", 1)]
FOREST = [("blackpine", 6), ("spruce", 4), ("oak", 4), ("birch", 1), ("cedar", 1)]


def pick(x, y, r, kind):
    """(species, variant, yaw, scale, tint) of the tree at (x, y) from a hash of its position: the same tree every run."""
    h = (int(x * 73856093) ^ int(y * 19349663) ^ (int(r * 1000) * 83492791)) & 0x7fffffff
    rr = random.Random(h)
    if int(kind) == BUSH_KIND:
        return "bush", rr.randrange(BUSH_VARIANTS), rr.uniform(0, 6.2832), min(1.6, max(.75, r / .8)), rr.uniform(.9, 1.1)
    pool = FOREST if r >= 5.0 else URBAN
    sp = rr.choices([p[0] for p in pool], [p[1] for p in pool])[0]
    return sp, rr.randrange(VARIANTS), rr.uniform(0, 6.2832), rr.uniform(.85, 1.15) * min(1.6, max(.7, r / 2.8)), rr.uniform(.9, 1.1)


_EXT = {}
def extent(sp, v, lvl=4):
    """(height, crown radius) of a tree mesh in model space."""
    k = (sp, v, lvl)
    if k not in _EXT:
        sol, crd = tree_mesh(sp, lvl, v)
        pts = np.concatenate([a[0] for a in (sol, crd) if len(a[0])])
        _EXT[k] = (float(pts[:, 1].max()), float(np.abs(pts[:, [0, 2]]).max()))
    return _EXT[k]


def leaf_col(x, y, r, kind):
    """A leaf colour of the tree at (x, y) (for the leaves a crash shakes off it)."""
    sp = pick(x, y, r, kind)[0]
    pal = SPECIES[sp].get("pal") or GREENS
    return random.choice(pal)


def place(trees, lvl):
    """Mesh of all `trees` ((x, y, r, kind) rows, y = ground height from the caller as the 5th item) at detail `lvl`:
    (solid arrays, card arrays), concatenated in world coordinates."""
    S, C = [[], [], []], [[], [], []]
    for t in trees:
        x, z, r, kind = t[0], t[1], t[2], t[3]; gy = t[4] if len(t) > 4 else 0.0
        sp, v, yaw, sc, tint = pick(x, z, r, kind)
        if len(t) > 5 and t[5]:                              # stripped by a crash: the bare limbs of the detailed mesh, no leaves
            sol, crd = tree_mesh(sp, max(lvl, 3), v)[0], None
        else:
            sol, crd = tree_mesh(sp, lvl, v)
        ca, sa = math.cos(yaw), math.sin(yaw)
        for arrs, out in ((sol, S), (crd, C)):
            if arrs is None or not len(arrs[0]):
                continue
            p = arrs[0] * sc
            q = np.empty_like(p); q[:, 0] = p[:, 0]*ca - p[:, 2]*sa + x; q[:, 2] = p[:, 0]*sa + p[:, 2]*ca + z; q[:, 1] = p[:, 1] + gy
            c = arrs[2].copy()
            if tint != 1.0:
                c[:, :3] = np.clip(c[:, :3] * tint, 0, 255).astype(np.uint8)
            out[0].append(q); out[1].append(arrs[1]); out[2].append(c)
    def cat(o, w):
        return (np.concatenate(o[0]).astype(np.float32), np.concatenate(o[1]).astype(np.float32), np.concatenate(o[2]).astype(np.uint8)) if o[0] else None
    return cat(S, 3), cat(C, 3)


def _disk_cache_path(levels):
    """data/cache/treegen-<hash of this file + levels>.pkl: the meshes are deterministic, so a changed treegen.py is the only invalidation."""
    import hashlib, os
    h = hashlib.sha1(open(__file__, "rb").read() + repr(levels).encode()).hexdigest()[:12]
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "cache", f"treegen-{h}.pkl")


def warm(levels=(1, 2, 3, 4)):
    """Make every species / variant mesh of these levels now (loading screen) so the first chunks do not stall a frame.
    The result is kept on disk (about 14 MB): later starts read it back in milliseconds instead of rebuilding it (4-9 s)."""
    import os, pickle
    path = None
    try:
        path = _disk_cache_path(levels)
        with open(path, "rb") as f:
            mesh, img = pickle.load(f)
        _MESH.update(mesh); _ATLAS["img"] = img
        return
    except Exception:  # noqa: BLE001 - missing / unreadable cache: build it
        pass
    atlas()
    for sp in SPECIES:
        for v in range(BUSH_VARIANTS if sp == "bush" else VARIANTS):
            for lv in levels:
                tree_mesh(sp, lv, v)
    if path:
        try:
            tmp = f"{path}.{os.getpid()}.tmp"
            with open(tmp, "wb") as f:
                pickle.dump(({k: _MESH[k] for k in _MESH}, _ATLAS["img"]), f, 5)
            os.replace(tmp, path)
        except Exception:  # noqa: BLE001 - read-only folder: just no cache
            pass
