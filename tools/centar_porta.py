"""Porta Macedonia, the triumphal arch on Pella Square, modelled from photographs. The passage lies along the street, as in
tools/arch.py, whose plain arch this one hides; its two piers become the walls that stop people.

    python tools/centar_porta.py
"""
import math
import random

import numpy as np

import centar_monuments as monuments
import centar_river as river
from centar_core import disc
from centar_facade import Wall
from centar_museum import dentils

C, YAW = np.array([366.717, 315.004]), math.atan2(-.4298, .9029)          # the middle; u runs across the passage, v along it
LIGHT, STONE, SHADE, FRAME = (234, 231, 222), (220, 216, 206), (198, 192, 178), (212, 198, 168)
RING, BRONZE, LAMP, DOOR, DARK = (206, 186, 146), (150, 112, 56), (255, 226, 170), (74, 58, 44), (120, 112, 98)
FLOOR = .95                                                 # height of the pavement round it
X, Z = 9.8, 5.                                              # half the body, across and along the passage
R, SPRING = 3.7, 6.05                                       # the vault
BASE, CAP, ORDER, ATTIC, CROWN = 1.7, 10.1, 11.9, 13.2, 18.3


def at(u, v):
    c, s = math.cos(YAW), math.sin(YAW)
    return C[0]+c*u-s*v, C[1]+s*u+c*v


PIERS = [[at(u, v) for u, v in ((s*(R+.02), -Z), (s*X, -Z), (s*X, Z), (s*(R+.02), Z))] for s in (-1, 1)]


def pillar(m, u, v, y0, y1, r, capital):
    """Fluted column with a leafy capital; heights from the floor."""
    x, z = at(u, v)
    y0, y1 = y0+FLOOR, y1+FLOOR
    m.turned(x, z, [(r*1.3, y0), (r*1.34, y0+.12), (r*1.1, y0+.2), (r*1.18, y0+.3), (r, y0+.4)], LIGHT, n=20, cap_bot=False, cap_top=False)
    m.fluted_column(x-m.cx, y0+.4, z-m.cz, r, r*.88, y1-y0-.4-capital, flutes=20, col=LIGHT)
    b, h = y1-capital, capital
    m.turned(x, z, [(r*.98, b), (r*.98, b+.1), (r*.86, b+.12), (r*1.0, b+h*.55), (r*1.36, b+h*.84)], LIGHT, n=20, cap_bot=False, cap_top=False)
    m.block(x, b+h*.86, z, r*2.9, h*.14, r*2.9, LIGHT, yaw=YAW)
    for row, (lift, out, n) in enumerate(((.12, 1.02, 8), (.4, 1.12, 8), (.7, 1.5, 4))):
        for k in range(n):                                  # two rows of acanthus and the volutes at the corners
            a = YAW+math.tau*(k+(.5 if row else 0))/n
            c, s = math.cos(a), math.sin(a)
            m.ball((x+c*r*out, b+h*(lift+.12), z+s*r*out), (c*.35, 1, s*.35), h*.17, r*.2, r*.26, LIGHT if row != 1 else STONE, st=5, sl=7)


def person(w, u, v, h, rng, d=.1):
    """One draped figure of a relief, its feet at v; it leans, turns its head and reaches out."""
    lean, ball = rng.uniform(-.12, .12)*h, w.m.ball
    P = lambda x, y, e=0.: w.at(u+x+lean*y/h, v+y, d+e)
    ax = np.subtract(P(0, h), P(0, 0))
    ball(P(0, .24*h), ax, .27*h, .15*h, .1, LIGHT, st=4, sl=6)
    ball(P(0, .58*h, .03), ax, .2*h, .14*h, .11, LIGHT, st=4, sl=6)
    ball(P(rng.uniform(-.04, .04)*h, .87*h, .06), (0, 1, 0), .095*h, .08*h, .08, LIGHT, st=4, sl=6)
    for s in -1, 1:
        elbow, hand = (s*.21*h, rng.uniform(.44, .62)*h), (s*rng.uniform(.05, .34)*h, rng.uniform(.4, .86)*h)
        w.m.pipe(P(s*.11*h, .7*h, .06), P(*elbow, .08), .05*h, .04*h, LIGHT, n=5)
        w.m.pipe(P(*elbow, .08), P(*hand, .1), .04*h, .03*h, LIGHT, n=5)
        w.m.pipe(P(s*.06*h, .42*h, .08), P(s*.09*h, .02*h, .06), .03*h, .035*h, LIGHT, n=4)


def scene(w, u, v, a, b, rng, kind="people"):
    """Relief a wide and b high round (u, v): a people's gathering, or the fortress over the Stone Bridge; carved frame."""
    for e, d, col in (.3, .1, STONE), (.22, .2, FRAME):
        for p, q, lo, hi in ((-a/2-e, a/2+e, b/2, b/2+e), (-a/2-e, a/2+e, -b/2-e, -b/2), (-a/2-e, -a/2, -b/2, b/2), (a/2, a/2+e, -b/2, b/2)):
            w.bar(u+p, u+q, v+lo, v+hi, 0, d, col)
    w.quad(u-a/2, u+a/2, v-b/2, v+b/2, .03, SHADE)
    if kind == "fortress":
        for k in range(7):                                  # hill, walls and towers
            c = u+(k/6-.5)*a*.8
            h = b*(.42+.2*math.sin(k*1.1))
            w.bar(c-a*.07, c+a*.07, v-b*.12, v-b*.12+h*(1. if k % 2 else .7), .03, .16+.05*(k % 2), LIGHT)
            for j in range(3):
                w.bar(c+(j-1)*a*.045-.07, c+(j-1)*a*.045+.07, v-b*.12+h*(1. if k % 2 else .7), v-b*.12+h*(1. if k % 2 else .7)+.12, .03, .16, LIGHT)
        w.bar(u-a*.48, u+a*.48, v-b*.2, v-b*.1, .03, .22, LIGHT)
        for k in range(9):                                  # the piers of the bridge
            c = u+(k/8-.5)*a*.9
            w.bar(c-.07, c+.07, v-b*.42, v-b*.2, .03, .2, LIGHT)
        w.bar(u-a*.5, u+a*.5, v-b*.5, v-b*.42, .03, .12, LIGHT)
        return
    h = b*.86
    n = max(2, round(a/(h*.42)))
    for k in range(n-1):                                    # the back row looks over the shoulders of the front one
        c = u+((k+1)/n-.5)*a*.92
        person(w, c, v-b*.36, h*.92, rng, .02)
    for k in range(n):
        person(w, u+((k+.5)/n-.5)*a*.94, v-b*.48, h*rng.uniform(.72, .92), rng, .07)


def medal(w, u, v, r, rng, rose=False):
    disc(w, u, v, r, 0, .1, SHADE, 28)
    for k in range(28):                                     # the beaded frame
        a = math.tau*k/28
        w.m.ball(w.at(u+r*math.cos(a), v+r*math.sin(a), .1), (0, 1, 0), .1, .1, .1, LIGHT, st=3, sl=5)
    disc(w, u, v, r*.84, .1, .13, STONE, 24)
    if rose:
        for n, e in (8, .55), (8, .28):
            for k in range(n):
                a = math.tau*(k+(e < .5)*.5)/n
                w.m.ball(w.at(u+r*e*math.cos(a), v+r*e*math.sin(a), .16), (0, 1, 0), r*.17, r*.17, r*.12, LIGHT, st=5, sl=8)
        return
    for k in range(3):
        person(w, u+(k-1)*r*.44, v-r*.66, r*(1.3 if k == 1 else 1.1), rng, .14)


def face(m, sign, rng):
    """One of the two wide fronts."""
    (a, b), far = (at(-X, sign*Z), at(X, sign*Z)), at(0, sign*30)
    w, f = Wall(m, a, b, far), FLOOR
    hole = (X, f-1.2, 2*R, SPRING+R+1.2, True)
    w.wall(f-1.2, f+ORDER, [hole], STONE, depth=.05)
    for y in np.arange(BASE+.6, ORDER-.3, .62):             # courses of the facing, clear of the arch
        half = R+.75 if y < SPRING else math.sqrt(max(0, (R+.75)**2-(y-SPRING)**2))
        for p, q in ((0, X-half), (X+half, 2*X)) if half else ((0, 2*X),):
            w.bar(p, q, f+y, f+y+.05, 0, .025, SHADE, ends=False)
    ring = [w.arch(X, f+SPRING, 2*r, 24) for r in (R, R+.42, R+.62)]
    for lo, hi, d in ((ring[0], ring[1], .16), (ring[1], ring[2], .26)):
        for k in range(24):
            w.prism([lo[k], lo[k+1], hi[k+1], hi[k]], 0, d, RING)
    for s in -1, 1:
        u = sorted((X+s*R, X+s*(R+.62)))
        w.bar(*u, f+BASE, f+SPRING, 0, .16, RING)
        w.bar(u[0]-.05, u[1]+.05, f+SPRING-.3, f+SPRING, 0, .3, RING)
        c = X+s*7.3                                         # medallion and two reliefs between the columns
        medal(w, c, f+8.55, 1.2, rng)
        scene(w, c, f+5.65, 2.3, 2.0, rng)
        scene(w, c, f+3.05, 2.3, 1.9, rng)
    w.prism([(X-.42, f+SPRING+R-.1), (X+.42, f+SPRING+R-.1), (X+.6, f+ORDER), (X-.6, f+ORDER)], 0, .5, RING)
    # ---- the attic: two rows of reliefs round the name of the country
    t = Wall(m, a, b, far)
    t.quad(0, 2*X, f+ATTIC, f+CROWN, 0, STONE)
    for s in -1, 1:
        scene(t, X+s*5.4, f+16.8, 6.1, 1.8, rng, "fortress" if s == sign else "people")
        scene(t, X+s*6.5, f+14.3, 4.0, 1.65, rng)
    medal(t, X, f+16.8, 1.1, rng, rose=True)
    t.bar(X-3.7, X+3.7, f+13.35, f+15.25, 0, .16, LIGHT)
    t.bar(X-3.5, X+3.5, f+13.5, f+15.1, .16, .18, SHADE)
    for k in range(16):                                     # rays of the sun behind the letters
        a = math.tau*(k+.5)/16
        c, s = math.cos(a), math.sin(a)
        e = min(3.3/max(abs(c), .01), .72/max(abs(s), .01))
        p = lambda r, o: (X+c*r-s*o, f+14.3+s*r+c*o)
        t.prism([p(.5, -.1), p(e, 0), p(.5, .1)], .18, .24, STONE)
    t.text("МАКЕДОНИЈА", X, f+13.92, .78, .18, .38, DARK)


def main():
    m = monuments.Set(*C)
    rng, f = random.Random(242), FLOOR
    for sign in -1, 1:
        face(m, sign, rng)
    for s in -1, 1:                                         # the two narrow ends and the sides of the passage
        w = Wall(m, at(s*X, -Z), at(s*X, Z), at(s*30, 0))
        w.quad(0, 2*Z, f-1.2, f+ORDER, 0, STONE)
        w.quad(0, 2*Z, f+ATTIC, f+CROWN, 0, STONE)
        for y in np.arange(BASE+.6, ORDER-.3, .62):
            w.bar(0, 2*Z, f+y, f+y+.05, 0, .025, SHADE, ends=False)
        medal(w, Z, f+8.9, 1.35, rng)
        scene(w, Z, f+5.7, 5.2, 2.1, rng)
        scene(w, Z, f+3.0, 5.2, 1.9, rng)
        scene(w, Z, f+15.7, 6.4, 3.0, rng)
        i = Wall(m, at(s*R, -Z), at(s*R, Z), at(0, 0))
        i.quad(0, 2*Z, f-1.2, f+SPRING, 0, STONE)
        i.bar(0, 2*Z, f-1.2, f+.5, 0, .12, LIGHT)
        i.bar(0, 2*Z, f+SPRING-.3, f+SPRING, 0, .16, RING)
        i.bar(Z-.8, Z+.8, f, f+2.7, .1, .14, DOOR)          # the way up to the terrace
        for c in Z-.95, Z+.95:
            i.bar(c-.15, c+.15, f, f+2.7, 0, .24, LIGHT)
        i.bar(Z-1.2, Z+1.2, f+2.7, f+3.05, 0, .3, LIGHT)
        for c in Z-3.1, Z+3.1:
            scene(i, c, f+3.1, 1.9, 3.2, rng)
        for v in -4.2, 4.2:                                 # lamps on brackets in the passage
            x, y, z = i.at(Z+v, f+4.9, .3)
            m.light += 1
            m.ball((x, y, z), (0, 1, 0), .24, .15, .15, LAMP, mat=2, light=m.light, st=6, sl=9)
            m.pipe(i.at(Z+v, f+4.6, 0), i.at(Z+v, f+4.62, .3), .04, .04, BRONZE, n=6, mat=1)
    # ---- the vault with its coffers
    n, bays = 18, 8

    def Q(k, v, r):
        x, z = at(-r*math.cos(math.pi*k/n), v)
        return x, f+SPRING+r*math.sin(math.pi*k/n), z

    for k in range(n):
        c = np.array(Q(k+.5, 0, R))
        inward = np.array([C[0], f+SPRING, C[1]])-c
        m.face([Q(k, -Z, R), Q(k+1, -Z, R), Q(k+1, Z, R), Q(k, Z, R)], SHADE, inward)
    for k in range(0, n+1, 2):                              # ribs along ...
        a, b = max(k-.14, 0), min(k+.14, n)
        m.face([Q(a, -Z, R-.14), Q(b, -Z, R-.14), Q(b, Z, R-.14), Q(a, Z, R-.14)], LIGHT, np.array([C[0], f+SPRING, C[1]])-Q((a+b)/2, 0, R))
        for e, o in (a, -1), (b, 1):
            m.face([Q(e, -Z, R), Q(e, Z, R), Q(e, Z, R-.14), Q(e, -Z, R-.14)], LIGHT, np.subtract(Q(e+o*.1, 0, R), Q(e, 0, R)))
    for j in range(bays+1):                                 # ... and across
        v = -Z+.12+j*(2*Z-.24)/bays
        for k in range(n):
            c = np.array([C[0], f+SPRING, C[1]])-Q(k+.5, v, R)
            m.face([Q(k, v-.12, R-.13), Q(k+1, v-.12, R-.13), Q(k+1, v+.12, R-.13), Q(k, v+.12, R-.13)], LIGHT, c)
            for o in -1, 1:
                q = v+o*.12
                m.face([Q(k, q, R), Q(k+1, q, R), Q(k+1, q, R-.13), Q(k, q, R-.13)], LIGHT, np.subtract(Q(k, q+o, R), Q(k, q, R)))
    # ---- plinths, columns, entablature
    box = lambda u0, u1, v0, v1, y0, y1, col: m.block(*(lambda q: (q[0], f+y0, q[1]))(at((u0+u1)/2, (v0+v1)/2)), u1-u0, y1-y0, v1-v0, col, yaw=YAW)
    for s in -1, 1:
        for d in -1, 1:
            for u, v in ((s*(X-.05), d*(Z-.05)), (s*4.95, d*(Z+.2))):
                box(u-.88, u+.88, v-.88, v+.88, -1.2, .3, SHADE)
                box(u-.8, u+.8, v-.8, v+.8, .3, BASE-.2, LIGHT)
                box(u-.9, u+.9, v-.9, v+.9, BASE-.2, BASE, LIGHT)
                pillar(m, u, v, BASE, ORDER, .6, ORDER-CAP)
            u, v = s*7.4, d*(Z+.12)
            box(u-1.7, u+1.7, v-.3, v+.3, -1.2, BASE-.1, LIGHT)
            w = Wall(m, at(u-1.5, d*(Z+.42)), at(u+1.5, d*(Z+.42)), at(u, d*30))
            scene(w, 1.5, f+.8, 2.3, .8, rng)
            pillar(m, s*(X-.05), d*(Z-.05), ATTIC, CROWN, .56, 1.1)
            for q in (u-1.1, u+1.1):                        # floodlights in the pavement
                x, z = at(q, d*(Z+1.5))
                m.light += 1
                m.turned(x, z, [(.17, f-.05), (.17, f+.03), (.02, f+.05)], LAMP, n=10, mat=2, light=m.light, cap_bot=False)
            box(s*10.1-.55, s*10.1+.55, d*5.35-.55, d*5.35+.55, ATTIC, ATTIC+.75, BRONZE)
            x, z = at(s*10.1, d*5.35)
            river.statue(m, x, f+ATTIC+.75, z, YAW+d*math.pi/2, BRONZE, rng, h=2.7)
        box(s*X-.35, s*X+.35, -Z+.8, Z-.8, -1.2, BASE-.1, LIGHT)
    for y0, y1, e, col in ((ORDER, ORDER+.35, .55, LIGHT), (ORDER+.35, ORDER+.75, .45, STONE), (ORDER+.75, ORDER+.95, .95, LIGHT),
                           (ORDER+.95, ATTIC, 1.35, LIGHT)):
        box(-X-e, X+e, -Z-e, Z+e, y0, y1, col)
    for y0, y1, e, col in ((CROWN, CROWN+.4, .75, LIGHT), (CROWN+.4, CROWN+.8, 1., STONE), (CROWN+.8, CROWN+1.15, 1.3, LIGHT),
                           (CROWN+1.15, CROWN+1.75, 1.45, STONE), (CROWN+1.75, CROWN+2.1, 1.85, LIGHT), (CROWN+2.1, CROWN+2.7, 2.1, LIGHT)):
        box(-X-e, X+e, -Z-e, Z+e, y0, y1, col)
    for d in -1, 1:
        for y, e in (ORDER+.55, .45), (CROWN+1.45, 1.45):
            for a, b, o in ((at(-X-e, d*(Z+e)), at(X+e, d*(Z+e)), at(0, d*30)), (at(d*(X+e), -Z-e), at(d*(X+e), Z+e), at(d*40, 0))):
                w = Wall(m, a, b, o)
                dentils(w, f+y, .2, .1, w.L-.1, .22, .5)
    rail = [at(u, v) for u, v in ((-8.5, -3.8), (8.5, -3.8), (8.5, 3.8), (-8.5, 3.8))]
    y = f+CROWN+2.7                                         # the viewing terrace
    for a, b in zip(rail, rail[1:]+rail[:1]):
        for h in .55, 1.1:
            m.pipe((a[0], y+h, a[1]), (b[0], y+h, b[1]), .035, .035, DARK, n=6, mat=1)
        k = max(1, round(math.dist(a, b)/1.4))
        for j in range(k):
            x, z = np.array(a)+(np.array(b)-a)*j/k
            m.pipe((x, y, z), (x, y+1.1, z), .03, .03, DARK, n=6, mat=1)
    house = [at(u, v) for u, v in ((-14, -8.), (14, -8.), (14, 8.), (-14, 8.))]
    old = [at(u, v) for u, v in ((-11.8, -6.4), (11.8, -6.4), (11.8, 6.4), (-11.8, 6.4))]
    m.hide += [{"ring": house, "above": 1.25}, {"ring": old, "above": -1.5}]
    river.Part.write(m, "osm_239422349_Porta_Macedonia", house, "Порта Македонија", hide=m.hide, dropPosts=m.drop, piers=PIERS)


if __name__ == "__main__":
    main()
