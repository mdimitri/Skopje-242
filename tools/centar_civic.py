"""Civic buildings of Centar beyond the square, modelled from photographs on their OpenStreetMap outline.

    python tools/centar_civic.py [holocaust] ...
"""
import math
import random
import sys

import numpy as np

from centar_buildings import ring
from centar_facade import Building, Wall

SKY_GLASS, STEEL = (58, 104, 140), (92, 98, 104)


def tiles(w, u0, u1, v0, v1, col, d=.012, holes=(), tw=1.1, th=.62, seed=1, joint=.78):
    """Stone cladding: staggered plates of slightly different tone with dark joints; holes stay free."""
    rng = random.Random(seed)
    w.wall(v0, v1, list(holes), tuple(int(c*joint) for c in col), u0=u0, u1=u1, depth=.3, d=d-.012, reveal=tuple(int(c*.8) for c in col))
    rows = max(1, round((v1-v0)/th))
    th = (v1-v0)/rows
    n = max(1, round((u1-u0)/tw))
    tw = (u1-u0)/n
    for r in range(rows):
        a, b = v0+r*th+.012, v0+(r+1)*th-.012
        gaps = sorted((h[0]-h[2]/2, h[0]+h[2]/2) for h in holes if a < h[1]+h[3] and b > h[1])
        for k in range(-(r % 2), n):
            p = max(u0, u0+(k+.5*(r % 2))*tw)
            q = min(u1, u0+(k+1+.5*(r % 2))*tw)-.02
            g = rng.uniform(.965, 1.03)
            c = tuple(min(255, int(x*g)) for x in col)
            for g0, g1 in [*gaps, (q, q)]:
                if min(g0, q)-p > .03:
                    w.quad(p, min(g0, q), a, b, d, c)
                p = max(p, g1)
                if p >= q:
                    break


def block(w, u0, u1, v0, v1, d, col, back=-1., seed=1, cap=None):
    """A clad pier or bay that stands d in front of the wall."""
    tiles(w, u0, u1, v0, v1, col, d=d, seed=seed)
    w.bar(u0, u1, v0, v1, back, d-.03, tuple(int(c*.94) for c in col))
    if cap:
        w.bar(u0-.06, u1+.06, v1, v1+.18, back, d+.06, cap)


def curtain(m, w, u0, u1, v0, v1, d=0., cols=3, rows=6, glass=SKY_GLASS, frame=STEEL, lit=True):
    """Glass curtain wall with a frame grid."""
    for c in range(cols):
        light = m.pane() if lit else 0
        a, b = u0+(u1-u0)*c/cols, u0+(u1-u0)*(c+1)/cols
        w.quad(a, b, v0, v1, d, glass, mat=2, light=light)
    for c in range(cols+1):
        u = u0+(u1-u0)*c/cols
        w.bar(u-.035, u+.035, v0, v1, d, d+.07, frame, ends=False)
    for r in range(rows+1):
        v = v0+(v1-v0)*r/rows
        w.bar(u0, u1, v-.03, v+.03, d, d+.07, frame, ends=False)


def pyramid(m, w, u0, u1, d0, d1, v, h, col, **kw):
    P = [w.at(u0, v, d0), w.at(u1, v, d0), w.at(u1, v, d1), w.at(u0, v, d1)]
    t = w.at((u0+u1)/2, v+h, (d0+d1)/2)
    c = np.mean(P, 0)
    for p, q in zip(P, P[1:]+P[:1]):
        m.face([p, q, t], col, (np.add(p, q)/2-c+(0, .2, 0)), **kw)


def holocaust():
    """Holocaust Memorial Center: pale stone piers and blue glass, a curved glazed bay over the entrance on the street,
    a long side with stepped piers, heavy cornices and glass cylinders over the forecourt with its flags."""
    q = ring(172186249)
    m = Building(q)
    mid = np.mean(q, 0)
    PALE, BAND, GREY = (214, 212, 204), (66, 78, 86), (170, 170, 166)
    F = Wall(m, q[0], q[5], np.add(q[0], q[5])-mid)
    S = Wall(m, q[5], q[4], np.add(q[5], q[4])-mid)
    B = Wall(m, q[4], q[1], np.add(q[4], q[1])-mid)
    N = Wall(m, q[1], q[0], np.add(q[1], q[0])-mid)
    foot, top = -1.9, 12.6
    m.prism([(a-m.cx, b-m.cz) for a, b in q], top-.7, top-.55, (128, 128, 124), bottom=False)
    for w in F, S, B, N:
        for u0, u1 in ((0, 5.65), (9.15, w.L)) if w is F else ((0, 27.3), (32.7, w.L)) if w is S else ((0, w.L),):
            w.bar(u0, u1, foot, .55, 0, .1, GREY)            # plinth, open at the doors
        w.quad(0, w.L, top-.7, top, -.3, GREY)
        w.bar(0, w.L, top, top+.12, -.35, .1, GREY)

    # ---- the street front, seen from left (u = 0) to right
    door = (7.4, -.7, 3.4, 3.9, False)
    slots = [(6.4+k*1.7, 4.3, 1.1, 1.5, False) for k in range(3)]
    tiles(F, 0, F.L, foot, top, PALE, holes=[door, *slots], seed=2)
    F.window(door, cols=3, rows=(.74,), frame=STEEL)
    for h in slots:
        F.window(h, cols=1, rows=(), frame=STEEL)
    block(F, 0, 1.7, foot, 14.6, .7, PALE, seed=3)
    pyramid(m, F, 0, 1.7, -1., .7, 14.6, .8, GREY)
    c = np.array(F.at(7.6, 0, -2.6))[[0, 2]]                 # curved bay: part of a cylinder
    a = math.atan2(F.n[1], F.n[0])
    r = 4.25
    half = math.acos(2.6/r)
    G = Wall(m, a-half, a+half, centre=c, r=r)
    curtain(m, G, 0, G.L, 6.1, 12.1, cols=8, rows=8)
    pts = [G.at(u, 0) for u in np.linspace(0, G.L, 13)]
    for v, up, col in (6.05, -1, GREY), (12.15, 1, GREY):
        for p, s in zip(pts, pts[1:]):
            m.face([(c[0], v, c[1]), (p[0], v, p[2]), (s[0], v, s[2])], col, (0, up, 0))
    G.bar(0, G.L, 5.9, 6.12, -.1, .12, GREY)
    G.bar(0, G.L, 12.08, 12.4, -.1, .12, GREY)
    F.bar(1.9, 11.6, 3.55, 3.68, 0, 2.3, STEEL)              # canopy with its raking rods
    F.bar(1.9, 11.6, 3.68, 3.72, .1, 2.2, SKY_GLASS)
    for u in 3., 5.4, 7.8, 10.2:
        m.pipe(F.at(u, 3.7, 2.1), F.at(u+.9, 6., .05), .04, .04, STEEL, n=6)
        F.bar(u-.05, u+.05, 3.45, 3.6, 0, 2.2, STEEL)
    curtain(m, F, 12.1, 12.8, .7, 12.2, .05, 1, 12)
    block(F, 12.85, 15.2, foot, 15.6, 1., PALE, seed=4)      # the tower pier with its dark band
    F.bar(12.95, 13.85, .6, 14.2, 1., 1.04, BAND)
    for k in range(16):
        F.bar(12.95, 13.85, 1.2+k*.82, 1.23+k*.82, 1.04, 1.05, STEEL, ends=False)
    pyramid(m, F, 12.85, 15.2, -1.35, 1., 15.6, 1., GREY)
    curtain(m, F, 15.2, F.L-.02, 3.4, 12.5, .25, 3, 12)
    F.bar(15.2, F.L, 12.5, 12.75, -.2, .32, GREY)
    lobby = (16.8, .6, 1.8, 2.5, False)
    curtain(m, F, lobby[0]-.9, lobby[0]+.9, .6, 3.1, .03, 1, 1)
    F.text("МЕМОРИЈАЛЕН ЦЕНТАР НА ХОЛОКАУСТОТ", 10.6, 2.5, .095, .02, .05, BAND)

    # ---- the long side
    signs = 19.
    glass = (30., -.1, 5.2, 3.2, False)
    tiles(S, 0, S.L, foot, top, PALE, holes=[glass], seed=5)
    curtain(m, S, .02, 1., 3.4, 12.5, .25, 1, 12)
    S.bar(0, 1., 12.5, 12.75, -.2, .32, GREY)
    S.bar(1.2, 3.1, foot, 3.4, 0, .06, BAND)
    curtain(m, S, 1.2, 3.1, 3.4, 12.6, .05, 2, 11, glass=(36, 70, 84))
    pyramid(m, S, 1.1, 3.2, -2.1, .1, 12.7, 1.5, (70, 120, 150), mat=2)
    for u0, u1, seed in (3.5, 9.4, 6), (15.6, 22.6, 7):      # two blocks with heavy cornices
        block(S, u0, u1, foot, 10.2, .85, PALE, seed=seed)
        for k, (h, d) in enumerate(((.3, 1.), (.35, 1.2), (.25, 1.05))):
            v = 10.2+sum((.3, .35, .25)[:k])
            S.bar(u0-.1, u1+.1, v, v+h, -.5, d, GREY if k % 2 else PALE)
        block(S, u0+.25, u1-.25, 11.1, 13.1, .75, PALE, seed=seed+9, cap=GREY)
        S.bar(u0-.05, u1+.05, foot, .9, 0, 1., GREY)
    curtain(m, S, 9.6, 10.3, 6.6, 11.4, .1, 1, 6)
    block(S, 10.4, 11.9, foot, 12.9, .8, BAND, seed=8, cap=STEEL)
    for k in range(4):                                       # stepped piers
        block(S, 11.95+k*.92, 12.85+k*.92, foot, 12.6-.15*k, .9-.18*k, PALE, seed=20+k)
        x = 12.4+k*.92
        S.bar(x-.1, x+.1, 4., 4.45, .9-.18*k, 1.12-.18*k, STEEL)
        S.bar(x-.16, x+.16, 4.45, 4.62, .9-.18*k, 1.2-.18*k, (225, 226, 226), mat=2, light=m.pane())
    S.bar(signs-2.6, signs+2.6, 2.3, 4.6, .86, .93, (232, 234, 236))
    S.text("МЕМОРИЈАЛЕН ЦЕНТАР НА ХОЛОКАУСТОТ НА", signs, 3.98, .17, .93, .95, BAND)
    S.text("ЕВРЕИТЕ ОД МАКЕДОНИЈА", signs, 3.66, .17, .93, .95, BAND)
    S.text("HOLOCAUST MEMORIAL CENTER", signs, 3.1, .13, .93, .95, BAND)
    S.text("FOR THE JEWS OF MACEDONIA", signs, 2.86, .13, .93, .95, BAND)
    for u in signs-2.15, signs+2.15:                         # menorah and star
        for k in range(1, 4):
            arc = [(u-.12*k*math.cos(math.pi*i/8), 3.5-.12*k*math.sin(math.pi*i/8)) for i in range(9)]
            for p, s in zip(arc, arc[1:]):
                m.pipe(S.at(*p, .95), S.at(*s, .95), .016, .016, BAND, n=4)
        S.bar(u-.018, u+.018, 2.75, 3.52, .93, .96, BAND)
        for t in 0, 1:
            tri = [(u+.13*math.sin(math.tau*(i/3+t/2)), 3.82+.13*math.cos(math.tau*(i/3+t/2))) for i in range(3)]
            for p, s in zip(tri, tri[1:]+tri[:1]):
                m.pipe(S.at(*p, .95), S.at(*s, .95), .014, .014, BAND, n=4)
    c = np.array(S.at(25., 0, -.6))[[0, 2]]                  # glass cylinder
    a = math.atan2(S.n[1], S.n[0])
    C = Wall(m, a-1.35, a+1.35, centre=c, r=2.1)
    curtain(m, C, 0, C.L, 4.1, 12.9, cols=7, rows=10)
    C.bar(0, C.L, 12.9, 13.2, -.2, .1, GREY)
    C.bar(0, C.L, 3.9, 4.12, -.2, .1, GREY)
    P = [C.at(u, 13.2) for u in np.linspace(0, C.L, 13)]
    for y, up in (13.2, 1), (3.9, -1):
        for p, s in zip(P, P[1:]):
            m.face([(c[0], y, c[1]), (p[0], y, p[2]), (s[0], y, s[2])], GREY, (0, up, 0))
    S.window(glass, cols=5, rows=(.76,), frame=STEEL)
    curtain(m, S, 27.3, 32.9, 4.2, 11.8, .06, 5, 9)
    S.bar(26.6, 33.4, 3.5, 3.64, 0, 3.2, STEEL)
    S.bar(26.6, 33.4, 3.64, 3.68, .1, 3.1, SKY_GLASS)
    for u in 27., 33.:
        m.pipe(S.at(u, 3.6, 2.9), S.at(u, 6.2, .05), .04, .04, STEEL, n=6)
    block(S, 33.3, 35.1, foot, 14.2, .9, PALE, seed=30, cap=GREY)
    for k in range(3):
        S.bar(35.5+k*1.25, 36.5+k*1.25, .6, 13.3, 0, .35, BAND)
        curtain(m, S, 36.5+k*1.25, 36.75+k*1.25, .8, 12.8, .1, 1, 10)
    block(S, 39.4, S.L, foot, 14.2, .7, PALE, seed=31, cap=GREY)
    for u in 28.5, 31., 37.:                                 # funnels on the roof
        x, _, z = S.at(u, 0, -3.)
        m.turned(x, z, [(.28, top-.6), (.28, 13.9), (.75, 14.9), (.7, 14.95)], STEEL, n=12)

    # ---- the back and the lane: plain cladding, piers and window strips
    for w, seed in (B, 40), (N, 50):
        n = max(2, round(w.L/6.8))
        s = w.L/n
        holes = [((k+.5)*s+x, v, 1.2, 2., False) for k in range(n) for x in (-1.1, 1.1) for v in (1.3, 5.2, 9.)]
        tiles(w, 0, w.L, foot, top, PALE, holes=holes, seed=seed)
        for h in holes:
            w.window(h, cols=1, rows=(.7,), frame=STEEL)
        for k in range(n+1):
            u = min(max(k*s, .55), w.L-.55)
            block(w, u-.55, u+.55, foot, 13.2, .4, PALE if k % 2 else BAND, seed=seed+k, cap=GREY)
    for k in range(3):                                       # flags on the forecourt
        x, _, z = S.at(27.+k*1.6, 0, 9.)
        m.turned(x, z, [(.16, -1.6), (.16, .5), (.07, .6), (.045, 8.6)], (206, 208, 210), n=8)
        m.solid(x, z, .15, -1.6, 8.6)
        m.flag(x, 8.5, z, 1.5)
    m.write("osm_172186249_Holocaust_Memorial", "Меморијален центар на холокаустот")


if __name__ == "__main__":
    names = [a for a in sys.argv[1:] if a in globals()] or ["holocaust"]
    for name in names:
        globals()[name]()
