"""The three 2014 palaces between the Eye Bridge and Goce Delčev Bridge, modelled from photographs on their OSM outline.

    python tools/centar_ministries.py [aek] [prosecutor] [mfa]
"""
import math
import random
import sys

import numpy as np

from centar_buildings import SLATE, ring
from centar_facade import Building, Wall
from centar_river import statue

STONE, STONE_D, WHITE = (226, 217, 198), (204, 193, 172), (232, 228, 218)
BRONZE_GLASS, BRONZE, DARK, STEEL = (64, 52, 36), (92, 62, 42), (30, 36, 42), (62, 68, 74)
FRAME = (52, 38, 28)


def walls(m, q):
    """One wall per edge of the outline, u runs in ring order."""
    area = sum(a[0]*b[1]-b[0]*a[1] for a, b in zip(q, q[1:]+q[:1]))
    for a, b in zip(q, q[1:]+q[:1]):
        e = np.subtract(b, a)
        yield Wall(m, a, b, np.add(a, b)/2+np.array([e[1], -e[0]])*(1 if area > 0 else -1))


def pilaster(w, u, v0, v1, r, col, d=.0, flutes=True):
    """Fluted flat pilaster with base and scrolled capital."""
    w.bar(u-r*1.25, u+r*1.25, v0, v0+r*.9, d, d+.34, col)
    w.bar(u-r, u+r, v0+r*.9, v1-r*1.5, d, d+.2, col)
    for k in range(4) if flutes else ():
        x = u-r+r*2*(k+.5)/4
        w.bar(x-r*.12, x+r*.12, v0+r*1.4, v1-r*2, d+.2, d+.26, tuple(int(c*.93) for c in col))
    w.bar(u-r*1.1, u+r*1.1, v1-r*1.5, v1-r*.4, d, d+.32, col)
    for s in (-1, 1):
        w.prism([(u+s*r*1.1+r*.32*math.cos(i*math.tau/8), v1-r*.75+r*.32*math.sin(i*math.tau/8)) for i in range(8)], d, d+.4, col)
    w.bar(u-r*1.35, u+r*1.35, v1-r*.4, v1, d, d+.42, col)


def dentils(w, v, col, d0, d1, step=.7):
    n = max(1, int(w.L/step))
    for k in range(n):
        u = (k+.5)*w.L/n
        w.bar(u-step*.22, u+step*.22, v, v+.28, d0, d1, col)


def flag(m, x, y, z, h):
    """Pole with the national flag."""
    m.pipe((x, y, z), (x, y+h, z), .09, .05, (214, 214, 210), n=8, mat=1)
    m.flag(x, y+h-.1, z, 1.6)


def aek():
    """Agency for Electronic Communications: seven bays on the river, arched ground floor, statues on the balustrade."""
    q = ring(229930501)
    m = Building(q)
    rng = random.Random(3)
    river = max(range(len(q)), key=lambda i: math.dist(q[i], q[(i+1) % len(q)]))
    for i, w in enumerate(walls(m, q)):
        n = 7 if i == river else max(1, round(w.L/4.5))
        s = w.L/n
        us = [(k+.5)*s for k in range(n)]
        big = min(2.3, s*.52)
        front = i == river
        ground = [(u, .7, big, 4.7, True) for u in us]
        door = None
        if front:                                            # the entrance under a wide lunette
            door = ground[3] = (us[3], .1, 3.2, 5.4, True)
        w.wall(0, 6.3, ground, WHITE, depth=.4)
        w.rustic(.7, 6.2, ground, WHITE, d=.05, course=.5)
        for h in ground:
            w.window(h, .4, cols=4 if h is door else 2, rows=(.8,), frame=FRAME, glass=BRONZE_GLASS)
            w.archivolt(h, WHITE, .3, .14)
        if front:
            for sgn in (-1, 1):
                x, _, z = w.at(us[3]+sgn*2.5, 0, .9)
                m.block(x, 0, z, 1.1, .8, 1.1, WHITE, yaw=math.atan2(*w.n[::-1]))
                statue(m, x, .8, z, math.atan2(*w.n[::-1]), BRONZE, rng, h=2.5)
                m.solid(x, z, .6, 0, 3.4)
        w.cornice(6.3, [(.25, .2), (.25, .5), (.2, .6)], WHITE)
        w.balustrade(7., .75, WHITE, d=.35, pitch=s)
        tall = [(u, 7.9, big*.85, 3.9, False) for u in us]
        mezz = [(u, 12.4, big*.95, 1.45, True) if front and k in (2, 3, 4) else (u, 12.5, big*.8, .95, False) for k, u in enumerate(us)]
        up = [(u, 15.3, big*.85, 4.1, False) for u in us]
        attic = [(u, 21.5, big*.8, 1.9, False) for u in us]
        w.wall(7., 24., tall+mezz+up+attic, WHITE)
        w.rustic(14.9, 20., up, WHITE, d=.035, course=.45)
        for hs, rows in (tall, (.33, .66)), (mezz, ()), (up, (.33, .66)), (attic, (.5,)):
            for h in hs:
                w.window(h, .3, rows=rows, frame=FRAME, glass=BRONZE_GLASS)
                (w.archivolt(h, WHITE, .2, .1, key=False) if h[4] else w.surround(h, WHITE, .16, .09))
        for k in range(n+1):
            pilaster(w, min(max(k*s, .5), w.L-.5), 7.75, 14.1, .42, WHITE)
        w.cornice(14.1, [(.35, .3), (.25, .55), (.15, .65)], WHITE)
        w.cornice(20., [(.4, .2), (.3, .5), (.25, .75)], WHITE)
        for k in range(n+1):
            u = min(max(k*s, .4), w.L-.4)
            w.bar(u-.38, u+.38, 20.95, 23.9, 0, .16, WHITE)
        dentils(w, 24.35, STONE_D, .2, .55)
        top = w.cornice(24., [(.35, .2), (.3, .35), (.3, .9), (.3, 1.35), (.2, 1.5)], WHITE, u0=-1., u1=w.L+1.)
        w.balustrade(top, 1., WHITE, d=.2, pitch=s)
        for k in range(n+1) if front or w.L > 15 else ():
            x, _, z = w.at(min(max(k*s, .3), w.L-.3), 0, .2)
            statue(m, x, top+1.1, z, math.atan2(*w.n[::-1]), STONE, rng, h=2.7)
    m.prism([(a-m.cx, b-m.cz) for a, b in q], top-.1, top, SLATE, bottom=False)
    m.write("osm_229930501_AEK", "Агенција за електронски комуникации")


def prosecutor():
    """The round palace of the Public Prosecutor and the Financial Police: sixteen Ionic columns before dark glass, a wide
    cornice, a glass attic with a ribbed dome, and the stone portal that faces the Art Bridge."""
    q = ring(229930498)
    m = Building(q)
    c = np.array([683.3, 114.3])
    R = 18.8
    x, z = c
    gate = math.atan2(137.2-c[1], 670.6-c[0])
    m.turned(x, z, [(R+.35, 0), (R+.35, .3), (R+.1, .3), (R+.1, .6), (R-.2, .6), (R-.2, .9), (R-4, .9)], STONE_D, n=64, smooth=False, cap_bot=False, cap_top=False)
    g = Wall(m, gate-math.pi, gate+math.pi, centre=c, r=R-3.)
    n = 96
    for k in range(n):                                       # dark curtain wall behind the columns
        u0, u1 = k*g.L/n, (k+1)*g.L/n
        for r in range(4):
            v0, v1 = .9+r*2.75, .9+(r+1)*2.75
            g.quad(u0, u1, v0, v1, 0, DARK, mat=2, light=m.pane() if (k*7+r*3) % 5 < 2 else 0)
        g.bar(u0-.04, u0+.04, .9, 12., 0, .09, (20, 22, 24), ends=False)
    for v in (.95, 3.65, 6.4, 9.15):
        g.bar(0, g.L, v-.06, v+.06, 0, .1, (20, 22, 24), ends=False)
    o = Wall(m, gate-math.pi, gate+math.pi, centre=c, r=R-1.1)
    for k in range(16):
        u = (k+.5)*o.L/16
        if abs(u-o.L/2) < 7.5:
            continue
        px, _, pz = o.at(u, 0)
        yaw = math.atan2(*o.normal(u)[::-1])
        m.block(px, .9, pz, 2.3, .35, 2.3, STONE, yaw=yaw)
        m.turned(px, pz, [(1.12, 1.25), (1.12, 1.45), (1., 1.6), (.96, 1.9), (.82, 10.9), (.95, 11.05)], STONE, n=20, cap_bot=False)
        for f in range(20):                                  # flutes
            a = f*math.tau/20
            m.pipe((px+.95*math.cos(a), 1.9, pz+.95*math.sin(a)), (px+.82*math.cos(a), 10.8, pz+.82*math.sin(a)), .045, .04, STONE_D, n=4, cap0=False, cap1=False)
        t = np.array([-math.sin(yaw), math.cos(yaw)])
        for s in (-1, 1):                                    # Ionic scrolls
            p = np.array([px, pz])+t*s*.98
            nn = np.array([math.cos(yaw), math.sin(yaw)])
            m.pipe((p[0]-nn[0]*.9, 11.05, p[1]-nn[1]*.9), (p[0]+nn[0]*.98, 11.05, p[1]+nn[1]*.98), .42, .42, STONE, n=14)
        m.block(px, 11.3, pz, 2.1, .6, 2.2, STONE, yaw=yaw)
    m.turned(x, z, [(R-3.05, 11.9), (R+.1, 11.9), (R+.1, 12.7), (R+.25, 12.75), (R+.25, 13.4), (R+.4, 13.5), (R+.4, 13.75), (R-.1, 13.8)], STONE, n=96, smooth=False, cap_bot=False, cap_top=False)
    e = Wall(m, 0, math.tau, centre=c, r=R-.1)
    slots = [((k+.5)*e.L/16, 14.1, 5.6, 1.3, False) for k in range(16)]
    e.wall(13.75, 15.7, slots, STONE, depth=.5)
    for h in slots:
        e.window(h, .5, cols=5, rows=(), frame=(24, 26, 28), glass=DARK)
    for k in range(16):
        for s in (-.35, 0, .35):
            e.bar(k*e.L/16+s-.11 if k or s > 0 else .02, k*e.L/16+s+.11 if k or s > 0 else .2, 14., 15.6, 0, .14, STONE)
    m.turned(x, z, [(R-.1, 15.7), (R+.25, 15.75), (R+.25, 16.5), (R+.5, 16.6), (R+.5, 16.9), (R+1.7, 17.2), (R+1.9, 17.6), (R+1.9, 17.8), (R-3, 18.1)], STONE, n=96, smooth=False, cap_bot=False, cap_top=False)
    dentils(Wall(m, 0, math.tau, centre=c, r=R+.25), 16.55, STONE_D, 0, .55, 1.1)
    a = Wall(m, 0, math.tau, centre=c, r=R-3.2)
    for k in range(48):
        u0, u1 = k*a.L/48, (k+1)*a.L/48
        a.quad(u0, u1, 18., 20.9, 0, (48, 60, 72), mat=2, light=m.pane())
        a.bar(u0-.06 if k else 0, u0+.06, 18., 20.9, 0, .12, STEEL if k % 6 else STONE_D, ends=False)
    a.bar(0, a.L, 19.4, 19.5, 0, .1, STEEL, ends=False)
    m.turned(x, z, [(R-3.2, 20.9), (R-2.3, 20.9), (R-2.3, 21.15), (R-4., 21.3)], STEEL, n=64, smooth=False, mat=1, cap_bot=False, cap_top=False)
    rail = Wall(m, 0, math.tau, centre=c, r=R-2.35)
    for v in (21.4, 21.75, 22.1):
        rail.bar(0, rail.L, v, v+.08, -.04, .04, STEEL, ends=False, mat=1)
    for k in range(32):
        rail.bar((k+.02)*rail.L/32, (k+.02)*rail.L/32+.08, 21.1, 22.15, -.04, .04, STEEL, mat=1)
    r, H = R-4., 4.3
    dome = [(r*math.cos(t*math.pi/24), 21.3+H*math.sin(t*math.pi/24)) for t in range(12)]
    m.turned(x, z, [*dome, (0., 21.3+H)], (76, 88, 98), n=64, mat=1, cap_bot=False, cap_top=False)
    for k in range(32):
        t = k*math.tau/32
        for (r0, y0), (r1, y1) in zip(dome, dome[1:]):
            m.pipe((x+r0*math.cos(t), y0+.04, z+r0*math.sin(t)), (x+r1*math.cos(t), y1+.04, z+r1*math.sin(t)), .08, .08, STEEL, n=4, mat=1, cap0=False, cap1=False)
    flag(m, x, 21.3+H-.1, z, 8.5)

    # ---- the portal
    f = np.array([math.cos(gate), math.sin(gate)])
    s = np.array([-f[1], f[0]])
    D, hw = 18.6, 7.6
    F = Wall(m, c+f*D-s*hw, c+f*D+s*hw, c+f*(D+9))
    steps = [(6.8, 7.4, 0., .5), (5.9, 6.7, .5, 1.), (5., 6.1, 1., 1.5)]
    hole = (hw, .3, steps[0][0], steps[0][1], False)
    F.wall(0, 11.6, [hole], STONE, depth=.5)
    for (w0, h0, _, d0), (w1, h1, *_rest) in zip(steps, steps[1:]):
        F.wall(.3, .3+h0, [(hw, .3, w1, h1, False)], STONE, u0=hw-w0/2, u1=hw+w0/2, depth=.5, d=-d0)
    F.window((hw, .3, 5., 6.1, False), 1.5, cols=6, rows=(.45,), frame=(24, 26, 28), glass=DARK)
    F.bar(hw-2.6, hw+2.6, 3.1, 3.5, -1.4, .9, (30, 32, 34), mat=1)
    F.bar(0, F.L, 0, .3, -.6, .25, STONE_D)
    F.cornice(9.3, [(.18, .18)], STONE)
    F.cornice(11.1, [(.25, .25), (.3, .5), (.2, .6)], STONE, u0=-.4, u1=F.L+.4, back=-.4)
    rng = random.Random(8)
    for k in range(26):                                      # relief of figures
        u, h = .7+k*(F.L-1.4)/25, rng.uniform(1.05, 1.35)
        F.bar(u-.14, u+.14, 9.6, 9.6+h*.72, 0, .13, STONE_D)
        F.prism([(u+.12*math.cos(i*math.tau/8), 9.6+h*.85+.13*math.sin(i*math.tau/8)) for i in range(8)], 0, .15, STONE_D)
        if k % 2:
            F.prism([(u, 9.6+h*.6), (u+.42, 9.6+h*rng.uniform(.4, .9)), (u+.42, 9.52+h*.65), (u, 9.6+h*.45)], 0, .1, STONE_D)
    for sg in (-1, 1):
        p = c+s*hw*sg
        S = Wall(m, p+f*(R-5.5), p+f*D, p+s*sg*9)
        S.quad(0, S.L, 0, 11.6, 0, STONE)
        S.cornice(11.1, [(.25, .25), (.3, .5), (.2, .6)], STONE)
        S.cornice(9.3, [(.18, .18)], STONE)
        k = p+f*(D-.5)-s*sg*.5
        m.solid(*k, .6, 0, 11)
    P = [c+f*(R-5.5)-s*hw, c+f*(R-5.5)+s*hw, c+f*D+s*hw, c+f*D-s*hw]
    m.face([(p[0], 11.85, p[1]) for p in P], STONE_D, (0, 1, 0))
    m.write("osm_229930498_Public_Prosecutor", "Јавно обвинителство и Финансиска полиција")


def mfa():
    """Ministry of Foreign Affairs: a five-part river front with giant pilasters, figures between them, the long cornice
    with statues, a rotunda behind it and the temple porch at the east end."""
    q = ring(197382023)
    m = Building(q)
    rng = random.Random(12)
    L0 = [math.dist(q[i], q[(i+1) % len(q)]) for i in range(len(q))]
    river = max(range(len(q)), key=lambda i: L0[i] > 60 and q[i][1]+q[(i+1) % len(q)][1])
    for i, w in enumerate(walls(m, q)):
        yaw = math.atan2(*w.n[::-1])
        front = i == river
        if front:                                            # three bays, banner bay, three bays, banner bay, three bays
            unit = w.L/12.9
            cuts = np.r_[0, np.cumsum([1.05, 1.05, 1.05, 1.5, 1.2, 1.2, 1.2, 1.5, 1.05, 1.05, 1.05])]*unit
            cuts *= w.L/cuts[-1]
            blank = (3, 7)
        else:
            n = max(1, round(w.L/5.4))
            cuts, blank = np.linspace(0, w.L, n+1), ()
        mids, sizes = (cuts[1:]+cuts[:-1])/2, np.diff(cuts)
        n = len(mids)
        W = [2.9 if k in blank else min(3., s*.56) for k, s in enumerate(sizes)]
        ground = [(u, .5, min(3.1, W[k]*1.03), 5.6, True) for k, u in enumerate(mids) if k not in blank]
        w.wall(0, 7., ground, STONE, depth=.5)
        w.rustic(.6, 6.7, ground, STONE, course=.55)
        for h in ground:
            w.window(h, .5, cols=4, rows=(.45, .8), frame=FRAME, glass=BRONZE_GLASS)
            w.archivolt(h, STONE, .35, .14)
        w.cornice(7., [(.25, .25), (.35, .6), (.2, .7)], STONE)
        first = [(u, 8.7, W[k], 4.4, False) for k, u in enumerate(mids) if k not in blank]
        second = [(u, 14., W[k], 4., False) for k, u in enumerate(mids) if k not in blank]
        attic = [(u, 20.4, W[k], 3.3, False) for k, u in enumerate(mids)]
        w.wall(7.8, 24.4, first+second+attic, STONE)
        for h in first+second+attic:
            w.window(h, .35, cols=3, rows=(.33, .72), frame=(120, 72, 50), glass=BRONZE_GLASS)
            w.surround(h, STONE, .18, .1)
            if h[1] == 8.7:
                w.bar(h[0]-h[2]/2, h[0]+h[2]/2, 13.25, 13.75, 0, .08, STONE_D)
        for k in range(n+1):
            for s in ((-.62, .62) if 0 < k < n and front and (k in (3, 4, 7, 8)) else (0,)):
                u = min(max(cuts[k]+s, .62), w.L-.62)
                pilaster(w, u, 7.8, 18.6, .55, STONE)
                pilaster(w, u, 20., 24.2, .42, STONE, flutes=False)
            if front and k not in (3, 4, 7, 8):              # figures at the feet of the pilasters
                x, _, z = w.at(min(max(cuts[k], .5), w.L-.5), 0, .62)
                m.block(x, 7.8, z, .6, .35, .6, STONE, yaw=yaw)
                statue(m, x, 8.15, z, yaw, STONE, rng, h=2.1)
        w.cornice(18.6, [(.35, .3), (.5, .22), (.3, .6), (.2, .75)], STONE)
        for u in mids:
            for j in range(-3, 4):                           # leaf frieze
                w.prism([(u+j*.38-.17, 19.1), (u+j*.38, 18.98), (u+j*.38+.17, 19.1), (u+j*.38, 19.36)], .22, .3, STONE_D)
        dentils(w, 25., STONE_D, .3, .75)
        top = w.cornice(24.4, [(.35, .25), (.3, .35), (.35, .9), (.35, 1.6), (.25, 1.8)], STONE, u0=-1.2, u1=w.L+1.2)
        if front:
            a, b = cuts[4]-1.2, cuts[7]+1.2
            w.bar(cuts[3], cuts[8], 24.4, top+.25, 0, 2.2, STONE)
            w.bar(a, b, 7., 7.4, 0, 2.4, STONE)              # the long balcony on corbels
            w.balustrade(7.4, 1., STONE, d=2.15, u0=a, u1=b, pitch=2.6)
            for u in np.linspace(a+.6, b-.6, 7):
                w.prism([(u-.2, 5.9), (u+.2, 5.9), (u+.2, 7.), (u-.2, 7.)], 0, 1.7, STONE)
            for u in np.linspace(a+.3, b-.3, 6):
                x, _, z = w.at(u, 0, 2.15)
                statue(m, x, 8.5, z, yaw, STONE, rng, h=2.1)
            w.bar(cuts[4]+.8, cuts[7]-.8, 18.65, 19.35, 0, .5, STONE)
            w.text("MMIX", mids[5], 18.72, .5, .5, .58, STONE_D)
            for k in blank:                                  # stone panels in the closed bays
                w.bar(mids[k]-1.6, mids[k]+1.6, 9., 17.8, 0, .1, STONE_D)
        w.balustrade(top, .8, STONE, d=.4, pitch=5.4)
        for k in range(0, n+1) if front else ():
            x, _, z = w.at(min(max(cuts[k], .4), w.L-.4), 0, .4)
            statue(m, x, top+.9, z, yaw, STONE, rng, h=2.6)
    m.prism([(a-m.cx, b-m.cz) for a, b in q], top-.1, top, SLATE, bottom=False)

    c = np.mean([q[river], q[(river+1) % len(q)], q[(river+2) % len(q)], q[river-1]], 0)
    x, z = c
    m.turned(x, z, [(8.6, top), (8.6, top+1.), (7.9, top+1.)], STONE, n=48, smooth=False, cap_bot=False, cap_top=False)
    d = Wall(m, 0, math.tau, centre=c, r=7.6)
    hs = [((k+.5)*d.L/16, top+1.4, 2., 2.6, False) for k in range(16)]
    d.wall(top+1., top+4.4, hs, STONE)
    for k, h in enumerate(hs):
        d.window(h, .3, frame=FRAME)
        pilaster(d, max(k*d.L/16, .4), top+1., top+4.4, .3, STONE, flutes=False)
    m.turned(x, z, [(7.6, top+4.4), (7.9, top+4.5), (7.9, top+5.), (8.8, top+5.4), (8.8, top+5.7), (6.6, top+5.9)], STONE, n=48, smooth=False, cap_bot=False, cap_top=False)
    prof = [(6.6*math.cos(t*math.pi/20), top+5.9+3.2*math.sin(t*math.pi/20)) for t in range(10)]
    m.turned(x, z, [*prof, (0., top+9.1)], (62, 70, 80), n=40, mat=1, cap_bot=False, cap_top=False)
    for k in range(20):
        t = k*math.tau/20
        for (r0, y0), (r1, y1) in zip(prof, prof[1:]):
            m.pipe((x+r0*math.cos(t), y0+.03, z+r0*math.sin(t)), (x+r1*math.cos(t), y1+.03, z+r1*math.sin(t)), .07, .07, STEEL, n=4, mat=1, cap0=False, cap1=False)
    flag(m, x, top+9., z, 7.)

    # ---- the temple porch
    a, b = np.array(q[(river+1) % len(q)]), np.array(q[(river+3) % len(q)])
    if a[1] < b[1]:
        a, b = b, a
    w = Wall(m, a, b, (a+b)/2+np.array([9., 3.]))
    D, H, y0 = 4.4, 10.6, .5
    for k in range(3):
        w.bar(0, w.L, k*.17, (k+1)*.17, -.2, D+1.6-.35*k, STONE_D)
    for k in range(6):
        u = 1.1+k*(w.L-2.2)/5
        w.column(u, y0, H, .62, STONE, d=D)
        px, _, pz = w.at(u, 0, D)
        m.solid(px, pz, .75, -1, 11)
        pilaster(w, min(max(u, .7), w.L-.7), y0, y0+H, .55, STONE)
    e = y0+H
    for v0, v1, dd in (0, .5, .7), (.5, 1.3, .6), (1.3, 1.6, 1.), (1.6, 1.9, 1.3):
        w.bar(-.1-dd+.6, w.L+.1+dd-.6, e+v0, e+v1, 0, D+dd, STONE)
    pts = [(-.6, e+1.9), (w.L+.6, e+1.9), (w.L/2, e+4.9)]
    w.prism(pts, 0, D+.6, STONE)
    for s in (-.7, w.L+.7):
        w.prism([(s, e+1.9), (w.L/2, e+4.95), (w.L/2, e+5.5), (s, e+2.35)], 0, D+1.3, STONE)
    for k in range(9):
        u = w.L*(.18+.08*k)
        h = 1.9*(1-abs(k-4)/5.2)
        w.bar(u-.2, u+.2, e+2.05, e+2.05+h, D+.6, D+.78, STONE_D)
    m.write("osm_197382023_MFA", "Министерство за надворешни работи")


BUILD = {"aek": aek, "prosecutor": prosecutor, "mfa": mfa}

if __name__ == "__main__":
    for name in sys.argv[1:] or BUILD:
        BUILD[name]()
