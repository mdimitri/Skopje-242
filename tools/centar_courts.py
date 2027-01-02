"""The court quarter on Goce Delchev Boulevard, from photographs: the white temple of the Administrative Court, the Criminal Court
with its pediment, the red front with Themis, the tower of the Supreme Court, the court building with the garage. Backs are composed.

    python tools/centar_courts.py [name ...] [--world data/cache/world]
"""
import json
import math
import random

import numpy as np
import shapely as sh

import centar_river as river
from centar_buildings import ROOT, geo, ring
from centar_east import flutes
from centar_facade import Building, Wall
from centar_gtc import plate
from centar_ministries import dentils
from centar_stack import STEEL, Frame, cooler, edges, lid, panes, parapet, plant, seams, stack

GRAVEL, IVORY, IVORY_D, STONE, STONE_D, DARK = (128, 126, 122), (236, 234, 228), (208, 205, 198), (216, 204, 182), (186, 173, 150), (52, 54, 58)
RED, GOLD, TILE = (176, 52, 38), (196, 156, 74), (72, 84, 84)


def relation(way):
    """Outer outline of a multipolygon."""
    for e in json.loads((ROOT / "data/osm/buildings.json").read_text(encoding="utf-8"))["elements"]:
        if e["id"] == way and "members" in e:
            g = max((x["geometry"] for x in e["members"] if x["role"] == "outer"), key=len)
            return [geo.project(p["lat"], p["lon"]) for p in g][:-1]


def col_(m, w, u, v, h, r, col, d, flutes=18, leaf=False):
    """Giant fluted column; `leaf` gives it a capital of acanthus leaves with volutes."""
    x, _, z = w.at(u, 0, d)
    m.fluted_column(x-m.cx, v, z-m.cz, r, r*.86, h, flutes=flutes, col=col)
    if leaf:
        for ring_, (y, k, n) in enumerate(((v+h-r*2.6, 1.0, 8), (v+h-r*1.9, 1.12, 8))):
            for i in range(n):
                a = math.tau*(i+ring_*.5)/n
                c, s = math.cos(a), math.sin(a)
                P = lambda o, up, e: (x+c*o-s*e, y+up, z+s*o+c*e)
                m.face([P(r*.9, 0, -r*.3), P(r*.9, 0, r*.3), P(r*k*1.02, r*.55, r*.27), P(r*k*1.02, r*.55, -r*.27)], col, (c, 0, s))
                m.face([P(r*k*1.02, r*.55, -r*.27), P(r*k*1.02, r*.55, r*.27), P(r*k*1.32, r*.66, 0)], col, (c, .6, s))
        for i in range(4):
            a = math.atan2(*w.n[::-1])+math.pi/4+i*math.pi/2
            m.ball((x+math.cos(a)*r*1.35, v+h-r*.65, z+math.sin(a)*r*1.35), (-math.sin(a), 0, math.cos(a)), r*.2, r*.3, r*.3, col, st=5, sl=8)


def grid(w, h, col, bars=True):
    """White sash window with glazing bars in a hole."""
    w.window(h, .22, cols=2, rows=(.5,) if bars else (), frame=col)


def temple():
    q, rng = relation(6984035), random.Random(2)
    m = Building(q)
    site = sh.Polygon([q[0], q[1], q[3], q[4]])
    B, T, E = 1.5, 16.6, 19.6                               # stylobate, underside of the entablature, cornice
    plate(m, site, -1.2, B, IVORY_D)
    inner = site.buffer(-4.6, join_style="mitre")
    for s, (a, b, o) in enumerate(edges(inner)):
        w = Wall(m, a, b, out=o)
        n = round(w.L/5.3)
        p = w.L/n
        holes, doors = [], []
        for i in range(n):
            u = p*(i+.5)
            if i == n//2 and s in (0, 2, 3):
                doors.append((u, B, 2., 3.9, True))
                holes += [doors[-1]]
            else:
                holes += [(u+e, B+.75, 1.25, 2.3, True) for e in (-.85, .85)]
            holes += [(u+e, y, 1.15, h, False) for y, h in ((B+4.6, 1.5), (B+7.9, 1.55), (B+11.2, 2.8)) for e in (-.85, .85)]
        w.wall(B, T+.5, holes, IVORY, depth=.28)
        for h in holes:
            if h in doors:
                w.quad(h[0]-.95, h[0]+.95, B, B+2.9, -.2, (70, 52, 40))
                for e in (-.5, .5):
                    for y in (.3, 1.6):
                        w.bar(h[0]+e-.32, h[0]+e+.32, B+y, B+y+1., -.2, -.15, (88, 66, 50))
                w.window((h[0], B+2.9, 2., 1., True), .22, cols=2, rows=(), frame=DARK)
                for e in (-1.5, 1.5):
                    w.column(h[0]+e, B, 4.2, .2, IVORY, .35, n=12)
                w.bar(h[0]-2., h[0]+2., B+4.2, B+4.6, 0, .6, IVORY)
                w.prism([(h[0]-2.1, B+4.6), (h[0]+2.1, B+4.6), (h[0], B+5.5)], 0, .62, IVORY)
            else:
                grid(w, h, DARK if h[1] > B+4 else (120, 122, 120), h[3] > 1.6)
                if h[4]:
                    w.archivolt(h, IVORY, .16, .08, key=True)
        for i in range(n):
            u = p*(i+.5)
            for y, hh in (B+4.6, 1.5), (B+7.9, 1.55), (B+11.2, 2.8):
                w.surround((u, y, 2.95, hh, False), IVORY, .16, .1, hood="cornice" if y > B+10 else None)
            w.quad(u-1.48, u+1.48, B+10.05, B+10.75, .03, IVORY_D)
            if not (i == n//2 and s in (0, 2, 3)):
                w.balustrade(B+3.55, .85, IVORY, .28, u-1.9, u+1.9, 3.8)
        for u in (.5, w.L-.5):                              # quoins
            for k in range(round((T-B)/.62)):
                w.bar(u-.5, u+.5, B+k*.62+.03, B+k*.62+.58, 0, .08, IVORY, ends=True)
    lid(m, site, T, IVORY, -1)
    for s, (a, b, o) in enumerate(edges(site)):
        w = Wall(m, a, b, out=o)
        n = round((w.L-2.8)/5.2)
        for i in range(n):
            u = 1.4+(w.L-2.8)*i/n
            col_(m, w, u, B, T-B, 1.05, IVORY, -1.4, flutes=20)
            x, _, z = w.at(u, 0, -1.4)
            m.turned(x, z, [(1., T-2.1), (1.25, T-1.7), (1.55, T-1.15), (1.55, T-.75), (1.2, T-.6)], IVORY, n=20, cap_bot=False, cap_top=False)
            if i < n:                                        # tubs with clipped box between the columns
                u += (w.L-2.8)/n/2
                w.bar(u-1.3, u+1.3, B, B+.55, -1.5, -.8, IVORY)
                w.bar(u-1.15, u+1.15, B+.55, B+.95, -1.4, -.9, (48, 74, 44))
        v = w.cornice(T, [(.75, .0), (.12, .12), (.7, .06), (.1, .2)], IVORY, back=-3.)
        dentils(w, v, IVORY, .1, .42, .62)
        v = w.cornice(v+.28, [(.22, .7), (.4, 1.15), (.16, 1.35)], IVORY, back=-3.)
        for i in range(1, round(w.L/7.5)):
            u = w.L*i/round(w.L/7.5)
            x, _, z = w.at(u, 0, .6)
            m.turned(x, z, [(.3, v), (.3, v+.2), (.14, v+.3), (.14, v+.42)], IVORY, n=10, cap_bot=False)
            m.ball((x, v+.72, z), (0, 1, 0), .34, .34, .34, IVORY, st=7, sl=12)
    lid(m, site.buffer(.6, join_style="mitre"), E+.25, GRAVEL, 1)
    roof = site.buffer(-9, join_style="mitre")
    plate(m, roof, E, E+1.6, IVORY_D)
    plant(m, roof, E+1.6, rng, 14, IVORY_D)
    for (a, b, o), reach in zip(edges(site), (1, 0, 1, 1)):  # broad steps: the riser only, a block under each tread
        w = Wall(m, a, b, out=o)
        if reach:
            c = w.L/2
            for k in range(8):
                w.bar(c-4.5, c+4.5, -1.4, B-.18*(k+1), .34*k, .34*(k+1), STONE_D)
            for e in (-4.9, 4.9):
                w.bar(c+e-.35, c+e+.35, -1.4, B+.05, 0, 2.8, IVORY)
    w = Wall(m, q[1], q[3], out=(1107, 90))
    m.write("osm_6984035_Administrative_Court", "Управен суд")


def criminal():
    q, rng = ring(131547185), random.Random(4)
    m = Building(q)
    f = Frame(q[3], q[0])                                   # north front, v southwards into the building
    W_, D_ = math.dist(q[3], q[0]), math.dist(q[3], q[2])
    P, C, F = .9, 6.9, 3.35                                 # floor of the porch, its cornice, storey
    top = C+.8+5*F+1.2
    body = f.box(.4, 2.6, W_-.4, D_)
    for s, (a, b, o) in enumerate(edges(body)):
        w = Wall(m, a, b, out=o)
        front = w.n @ f.n < -.9
        L = w.L
        mid = (L/2-7.2, L/2+7.2) if front else (L/2, L/2)
        side = [(0., mid[0]), (mid[1], L)] if front else [(0., L)]
        holes, arches, tall, pil = [], [], [], []
        for u0, u1 in side:
            n = max(1, round((u1-u0)/3.35))
            for i in range(n):
                u = u0+(u1-u0)*(i+.5)/n
                holes += [(u, C+1.5+k*F, 1.35, 1.75, False) for k in range(4)]
                arches.append((u, C+1.5+4*F, 1.35, 2., True))
                tall.append((u, P+.6, 1.9, 4.7, True))
                pil.append(u0+(u1-u0)*i/n)
            pil.append(u1)
        giant = [(mid[0]+14.4*(i+.5)/3, C+1.3, 2.6, 4*F+2.2, True) for i in range(3)] if front else []
        doors = [(mid[0]+14.4*(i+.5)/3, P, 2.7, 4.9, True) for i in range(3)] if front else []
        w.wall(-1., top, holes+arches+tall+giant+doors, STONE, depth=.3, reveal=STONE_D)
        for h in holes:
            w.window(h, .24, cols=2, rows=(), frame=DARK)
            w.surround(h, STONE_D, .14, .07)
        for h in arches+tall:
            w.window(h, .24, cols=2, rows=(.33, .66) if h in tall else (), frame=DARK, glass=(66, 92, 104))
            w.archivolt(h, STONE_D, .18, .09)
        for h in giant+doors:
            w.window(h, .24, cols=3, rows=[k/10 for k in range(1, 10)] if h in giant else (.55,), frame=DARK, glass=(70, 104, 118))
            w.archivolt(h, IVORY_D, .24, .14)
        seams(w, 0, L, C+1, top-C-1, STONE_D, 1e9, 18, d=.006, wide=.025)
        for u in pil:                                        # fluted pilasters over five storeys
            u = min(max(u, .55), L-.55)
            w.bar(u-.45, u+.45, C+.8, C+1.3, 0, .32, IVORY_D)
            w.bar(u-.36, u+.36, C+1.3, top-1., 0, .16, IVORY_D)
            flutes(w, u-.33, u+.33, C+1.4, top-1.1, .16, .05, IVORY_D, d=.16)
            w.bar(u-.45, u+.45, top-1., top-.4, 0, .34, IVORY_D)
        if front:                                            # four engaged columns and the pediment
            for i in range(4):
                u = mid[0]+.1+14.2*i/3
                col_(m, w, u, C+.8, top-C-1.2, .62, IVORY_D, .55, flutes=16, leaf=True)
            a_, b_ = mid[0]-1.2, mid[1]+1.2
            v = top-.4
            w.bar(a_, b_, v, v+1.5, -.2, 1.25, STONE)
            dentils_(w, v+1.5, a_, b_, 1.25)
            w.bar(a_-.5, b_+.5, v+1.75, v+2.1, -.2, 1.9, IVORY_D)
            c, hh = (a_+b_)/2, 3.1
            w.prism([(a_-.2, v+2.1), (b_+.2, v+2.1), (c, v+2.1+hh)], -3., 1.1, STONE)
            for e in (a_-.6, b_+.6):
                w.prism([(e, v+2.1), (c, v+2.1+hh), (c, v+2.7+hh), (e, v+2.55)], -3., 1.9, IVORY_D)
            w.prism([(c+.75*math.cos(t), v+3.3+.75*math.sin(t)) for t in np.linspace(0, math.tau, 20, endpoint=False)], 1.1, 1.2, IVORY_D)
        v = w.cornice(top-.4, [(.5, .22), (.3, .3)], STONE)
        dentils(w, v, IVORY_D, .25, .5, .6)
        w.cornice(v+.25, [(.25, .9), (.3, 1.3), (.12, 1.45)], IVORY_D, back=-.4)
    E = top+1.47
    lid(m, body.buffer(1.3, join_style="mitre"), E, TILE, 1)
    attic = body.buffer(-1.4, join_style="mitre")
    for s, (a, b, o) in enumerate(edges(attic)):             # low roof storey with round black dormers
        w = Wall(m, a, b, out=o)
        w.quad(0, w.L, E, E+1.5, 0, TILE)
        for u in np.arange(3.4, w.L-2, 3.5):
            if w.n @ f.n < -.9 and abs(u-w.L/2) < 9.5:
                continue
            arc = [(u+.95*math.cos(t), E+.5+.95*math.sin(t)) for t in np.linspace(0, math.pi, 11)]
            w.prism([(u+.95, E), *arc, (u-.95, E)], -1.2, .45, DARK)
            w.prism([(u+.72*math.cos(t), E+.5+.72*math.sin(t)) for t in np.linspace(0, math.pi, 11)], .45, .48, (70, 92, 104), mat=2, light=m.pane())
    lid(m, attic, E+1.5, GRAVEL, 1)
    plant(m, attic, E+1.5, rng, 12, STONE_D)
    # porch: a terrace with columns in pairs round its ends, entablature and steps
    porch = f.box(-.6, -2.2, W_+.6, 3.2)
    plate(m, porch.difference(body), -1.2, P, STONE_D)
    plate(m, porch.buffer(.6, join_style="mitre").difference(body), C-1.1, C-.2, STONE)
    plate(m, porch.buffer(1.1, join_style="mitre").difference(body), C-.2, C+.2, IVORY_D)
    n = Wall(m, f(-.6, -2.2), f(W_+.6, -2.2), out=f(20, -40))
    for u in [.9, 3.1, *np.linspace(8.5, n.L-8.5, 6), n.L-3.1, n.L-.9]:
        col_(m, n, u, P, C-1.1-P, .5, IVORY_D, -.9, flutes=14, leaf=True)
    dentils(n, C-.45, IVORY_D, .55, .8, .6)
    for a, b, o in edges(porch):
        w = Wall(m, a, b, out=o)
        if abs(w.n @ f.t) > .9:
            for u in (1.2, 4.1):
                col_(m, w, u, P, C-1.1-P, .5, IVORY_D, -.9, flutes=14, leaf=True)
    c = n.L/2
    for k in range(5):
        n.bar(c-9, c+9, -1.2, P-.18*(k+1), .34*k, .34*(k+1), STONE)
    for e in (-9.5, 9.5):
        n.bar(c+e-.45, c+e+.45, -1.2, P+.1, 0, 1.9, IVORY_D)
        x, _, z = n.at(c+e, 0, 1.2)
        river.lamp(m, x, P+.1, z, f.yaw, h=3.6)
    n.text("ОСНОВЕН КРИВИЧЕН СУД СКОПЈЕ", c, C-.95, .5, .6, .68, GOLD, mat=1)
    for u in (c-4, c, c+4):
        x, _, z = n.at(u, 0, .9)
        m.pipe((x, C+.2, z), (x, C+5, z), .05, .035, (176, 180, 184), n=6, mat=1)
    m.flag(*[(x, C+4.9, z) for x, _, z in [n.at(c, 0, .9)]][0], 1.2)
    m.write("osm_131547185_Criminal_Court", "Основен кривичен суд")


def dentils_(w, v, a, b, d):
    for u in np.arange(a+.2, b-.2, .5):
        w.bar(u, u+.26, v, v+.25, d-.2, d+.25, IVORY_D)


def themis(m, w, u, v, h):
    """Gilt relief: the blindfolded goddess with the scales raised and the sword lowered."""
    k = h/5.
    P = lambda a, b, d=.18: w.at(u+a*k, v+b*k, d*k)
    t = (w.t[0], 0, w.t[1])
    def limb(a, b, r0, r1):
        m.pipe(P(*a), P(*b), r0*k, r1*k, GOLD, n=10, mat=1)
    for a in np.linspace(-.42, .42, 9):                      # folds of the robe
        limb((a*1.25, .1, .2+.1*math.cos(a*3)), (a*.55, 2.75, .26), .13, .09)
    m.ball(P(0, 2.95, .25), (0, 1, 0), .5*k, .42*k, .27*k, GOLD, st=8, sl=14, mat=1)
    m.ball(P(0, 3.45, .25), (0, 1, 0), .5*k, .46*k, .28*k, GOLD, st=8, sl=14, mat=1)
    for e in (-.18, .18):
        m.ball(P(e, 3.5, .45), (0, 1, 0), .15*k, .15*k, .12*k, GOLD, st=6, sl=10, mat=1)
    limb((0, 3.8, .25), (0, 4.1, .27), .11, .1)
    m.ball(P(0, 4.32, .3), (0, 1, 0), .29*k, .22*k, .23*k, GOLD, st=8, sl=12, mat=1)
    m.ball(P(0, 4.42, .22), (0, 1, 0), .27*k, .3*k, .26*k, (168, 130, 58), st=7, sl=12, mat=1)
    w.bar(u-.24*k, u+.24*k, v+4.32*k, v+4.41*k, .2*k, .55*k, (168, 130, 58), mat=1)
    limb((.38, 3.72), (.8, 4.25), .12, .09)
    limb((.8, 4.25), (1.12, 5.), .09, .07)
    limb((-.4, 3.7), (-.72, 3.05), .12, .1)
    limb((-.72, 3.05), (-.5, 2.35, .4), .09, .07)
    limb((-.5, 2.35, .42), (-.75, .25, .42), .05, .02)       # sword
    limb((-.72, 2.2, .42), (-.28, 2.3, .42), .04, .04)
    limb((.62, 4.95), (1.62, 5.05), .03, .03)                # scales
    for a, b in (.62, 4.95), (1.62, 5.05):
        for e in (-.2, .2):
            limb((a, b), (a+e, b-.95), .012, .012)
        m.ball(P(a, b-1.02), (0, 1, 0), .07*k, .25*k, .16*k, GOLD, st=5, sl=10, mat=1)
    for s in (-1, 1):                                       # scroll under her feet
        for i in range(8):
            limb((s*i*.16, -.3+.1*math.sin(i*1.1), .08), (s*(i+1)*.16, -.3+.1*math.sin((i+1)*1.1), .08), .05, .045)


def civil_two():
    q, rng = ring(175407559), random.Random(6)
    m = Building(q)
    site = sh.simplify(sh.Polygon(q), .4)
    G, T = 1., 14.2
    for s, (a, b, o) in enumerate(edges(site)):
        w = Wall(m, a, b, out=o)
        L = w.L
        if L < 2.5:
            w.quad(0, L, -1, T+1.6, 0, IVORY)
            continue
        joint = w.n[1] > .9 and L > 25                       # the side that leans on the Supreme Court
        n = max(1, round((L-1.5)/4.4))
        p = (L-1.5)/n
        skip = n//2 if L > 24 and w.n[1] < -.5 else None
        holes = [] if joint else [(.75+p*(i+.5), y, 1.9, h, False) for i in range(n) if i != skip for y, h in ((G+.7, 5.2), (G+7.1, 4.9))]
        w.wall(-1., T, holes, RED, depth=.3, reveal=IVORY)
        w.bar(0, L, -1., G, 0, .25, IVORY)
        for h in holes:
            w.window(h, .24, cols=2, rows=(.36, .68), frame=(206, 190, 186), glass=(96, 112, 122))
            w.surround(h, IVORY, .24, .1, hood="pediment" if h[1] < 4 else None)
        if joint:
            continue
        for i in range(n+1):
            if L > 10:
                col_(m, w, .75+p*i, G, T-G, .5, IVORY, .5, flutes=16, leaf=True)
        for e in (0, L-.7):
            for k in range(round((T-G)/.55)):
                w.bar(e, e+(.7 if k % 2 else .45), G+k*.55+.02, G+k*.55+.52, 0, .09, IVORY)
        if skip is not None:
            u = .75+p*(skip+.5)
            themis(m, w, u, G+4.6, 6.2)
            w.bar(u-1.15, u+1.15, -.2, 3.9, 0, .2, IVORY)
            w.bar(u-.95, u+.95, -.2, 3.6, .2, .24, (88, 60, 44))
            w.bar(u-.03, u+.03, -.2, 3.6, .24, .27, (60, 42, 32))
            for k in range(6):
                w.bar(u-3, u+3, -1.2, G-.17*(k+1)-.1, .25+.34*k, .25+.34*(k+1), IVORY_D)
        v = w.cornice(T, [(.6, 1.05), (.15, 1.2), (.55, 1.1)], IVORY, back=-.2)
        dentils(w, v, IVORY, 1.1, 1.35, .6)
        w.cornice(v+.25, [(.2, 1.5), (.3, 1.85), (.1, 1.95)], IVORY, back=-.3)
        w.balustrade(v+.85, 1., IVORY, .9, 0, L, 4.4)
    lid(m, site.buffer(1.5, join_style="mitre"), T+2.1, GRAVEL, 1)
    plant(m, site, T+2.1, rng, 12, IVORY_D)
    m.write("osm_175407559_Civil_Court_2", "Основен граѓански суд 2")


def supreme():
    q, rng = ring(1496318357), random.Random(7)
    m = Building(q)
    site = sh.Polygon(q)
    CLAY, CLAY_D, MUL = (138, 66, 54), (106, 50, 42), (196, 176, 150)
    def skin(w, u0, u1, v, F, k, c):
        """Brick-red plates with big gridded windows between deep piers."""
        L = u1-u0
        if L < 5:
            w.quad(u0, u1, v, v+F, 0, CLAY)
            return seams(w, u0, u1, v, F, CLAY_D, 1.4, 3)
        n = max(1, round(L/6.2))
        w.quad(u0, u1, v, v+F, -.55, CLAY_D)
        for i in range(n):
            a, b = u0+L*i/n+.7, u0+L*(i+1)/n-.7
            panes(w, a, b, v+.25, v+F-.1, -.5, (b-a)/4, MUL, glass=(70, 78, 80), rows=(.33, .66), open_=rng, group=2, bar=.09)
            w.bar(a, b, v-.12, v+.32, -.55, -.3, CLAY_D, ends=False)       # sill plate, its drip and the steel fins of the grid
            w.bar(a, b, v+.32, v+.38, -.55, -.24, MUL, ends=False, mat=1)
            for j in (1, 2, 3):
                x = a+(b-a)*j/4
                w.bar(x-.035, x+.035, v+.38, v+F-.1, -.5, -.28, MUL, mat=1)
            w.bar(a, b, v+F*.62, v+F*.62+.05, -.5, -.3, MUL, ends=False, mat=1)
            if rng.random() < .4:
                cooler(w, rng.uniform(a+.6, b-.6), v+.1)
        for i in range(n+1):
            u = u0+L*i/n
            a, b = max(u0, u-.7), min(u1, u+.7)
            w.bar(a, b, v, v+F, -.55, 0, CLAY)
            for y in np.arange(v, v+F, .31):
                w.quad(a, b, y, y+.022, .006, CLAY_D)
            if b-a > 1.2:                                   # a groove in the middle of the pier, a soldier course at each floor
                w.bar(u-.09, u+.09, v, v+F, .0, .012, (74, 36, 32))
                w.bar(a-.02, b+.02, v+F-.3, v+F-.06, 0, .05, CLAY)
                for x in np.arange(a+.07, b, .14):
                    w.quad(x-.01, x+.01, v+F-.3, v+F-.06, .056, CLAY_D)
    def base(w, u0, u1, v, F, k, c):
        L = u1-u0
        w.quad(u0, u1, v-1, v+.4, 0, CLAY_D)
        panes(w, u0, u1, v+.4, v+F-.7, -.02, 1.6, DARK, rows=(.7,))
        w.quad(u0, u1, v+F-.7, v+F, 0, CLAY)
        for u in np.linspace(u0+.4, u1-.4, max(2, round(L/6.2)+1)):
            w.bar(u-.35, u+.35, v-1, v+F, 0, .45, CLAY)
            for y in np.arange(v, v+F, .31):
                w.quad(u-.35, u+.35, y, y+.022, .456, CLAY_D)
        if L > 5:                                           # signless awnings and steel doors between the piers
            n = max(2, round(L/6.2)+1)-1
            for i in range(n):
                a, b = u0+.4+(L-.8)*i/n+.5, u0+.4+(L-.8)*(i+1)/n-.5
                w.bar(a, b, v+F-.95, v+F-.75, 0, 1.1, CLAY_D)
                for x in (a+b)/2-.9, (a+b)/2, (a+b)/2+.86:
                    w.bar(x-.03, x+.05, v-.4, v+2.5, 0, .07, MUL, mat=1)
    f = Frame(q[1], q[6])
    W_, D_ = math.dist(q[1], q[6]), math.dist(q[6], q[5])
    lift = f.box(W_*.44, 2, W_*.56, 16).intersection(site)
    vols = [(site, 0, 1, base, None), (site, 1, 9, skin, GRAVEL), (lift, 9, 10, skin, GRAVEL)]
    lv = stack(m, vols, rng, [4.4]+[3.55]*8+[3.2])
    for a, b, o in edges(site):
        w = Wall(m, a, b, out=o)
        w.bar(-.1, w.L+.1, lv[9], lv[9]+1.25, -.5, .25, CLAY)
        w.quad(0, w.L, lv[9], lv[9]+1.25, -.5, CLAY_D)
        for u in np.arange(.4, w.L-.2, .8):                 # ribs of the attic, steel coping
            w.bar(u-.09, u+.09, lv[9]+.08, lv[9]+1.1, .25, .36, CLAY_D)
        w.bar(-.1, w.L+.1, lv[9]+1.25, lv[9]+1.31, -.55, .42, MUL, mat=1)
    plant(m, site.difference(lift), lv[9], rng, 14, CLAY_D)
    w = Wall(m, q[1], q[2], out=f(-50, 5))
    w.bar(w.L/2-4, w.L/2+4, 3.4, 4., 0, 3.4, CLAY)
    for e in (-3.5, 3.5):
        w.bar(w.L/2+e-.3, w.L/2+e+.3, -1.2, 3.4, 2.7, 3.3, CLAY)
    for k in range(5):                                      # stairs of the entrance with their handrails, two flags
        w.bar(w.L/2-3.2, w.L/2+3.2, -1.4, .6-.15*k, 0 if k == 0 else 2.2+.34*(k-1), 2.2+.34*k, (168, 164, 156))
    for e in -3.1, 0, 3.1:
        A, B = w.at(w.L/2+e, 1.5, 2.2), w.at(w.L/2+e, .9, 3.5)
        m.pipe(A, B, .03, .03, STEEL, n=6, mat=1)
        for p, h in (A, .9), (B, .9):
            m.pipe((p[0], p[1]-h, p[2]), p, .025, .025, STEEL, n=5, mat=1)
    for e in -5.6, 5.6:
        x, _, z = w.at(w.L/2+e, 0, 2.6)
        m.pipe((x, -1, z), (x, 8., z), .06, .04, STEEL, n=8, mat=1)
        m.solid(x, z, .2, -1, 8)
        m.flag(x, 7.8, z, 1.2)
    w.text("ВРХОВЕН СУД", w.L/2, 3.48, .42, 3.4, 3.47, MUL)
    for k in range(4):
        w.bar(w.L/2-3.4, w.L/2+3.4, -1.2, .45-.16*k, .45+.34*k, .45+.34*(k+1), STONE_D)
    m.write("osm_1496318357_Supreme_Court", "Врховен суд")


def palace_wall(w, v0, F, n, rng, arches=True):
    """Cream stone storeys: arches below, pairs of framed square windows, string courses, a heavy cornice."""
    L = w.L
    bays = max(1, round(L/4.6))
    p, top = L/bays, v0+4.6+n*F
    low = [(p*(i+.5), v0+.1, 2.9, 3.7, True) for i in range(bays)] if arches and L > 6 else []
    up = [(p*(i+.5)+e, v0+4.6+k*F+1., 1.05, 1.65, False) for i in range(bays) for k in range(n) for e in ((-.85, .85) if p > 3.4 else (0,))]
    w.wall(-1.2, top, low+up, STONE, depth=.3, reveal=STONE_D)
    for h in low:
        w.window(h, .26, cols=3, rows=(.55,), frame=DARK, glass=(44, 52, 56))
        w.archivolt(h, IVORY_D, .24, .1)
    w.rustic(v0, v0+4.2, low, STONE, d=.06, course=.6)
    for h in up:
        w.window(h, .24, cols=2, rows=(.66,), frame=(88, 84, 78))
        w.surround(h, IVORY_D, .15, .08, hood="cornice" if h[1] < v0+4.6+F else None)
    for k in range(n+1):
        w.bar(0, L, v0+4.3+k*F-(.0 if k else -.05), v0+4.55+k*F, 0, .22, IVORY_D)
    dentils(w, top, IVORY_D, .1, .4, .6)
    return w.cornice(top+.28, [(.22, .6), (.3, 1.), (.12, 1.15)], IVORY_D, back=-.4)


def palace():
    """Court building with the public garage, and the office that closes its corner."""
    for way, name, address, n in (229923843, "osm_229923843_Courthouse", "Судска палата", 4), (1496318358, "osm_1496318358_Courthouse_Office", "Судска палата", 3):
        q, rng = ring(way), random.Random(way)
        m = Building(q)
        site = sh.simplify(sh.Polygon(q), .5)
        other = sh.Polygon(ring(1496318358 if way == 229923843 else 229923843)).buffer(.6)
        for a, b, o in edges(site):
            w = Wall(m, a, b, out=o)
            E = 4.6+.2+n*3.5
            if other.contains(sh.LineString([a, b]).centroid):
                w.quad(0, w.L, -1, E+.9, 0, STONE)
                continue
            palace_wall(w, .2, 3.5, n, rng)
            if w.L > 40 and w.n[1] < -.5 or (way == 1496318358 and w.L > 30):
                for u in (w.L*.3, w.L*.7):
                    w.bar(u-3, u+3, E+.9, E+2.1, -.6, .3, IVORY_D)
        E = 4.8+n*3.5+.9
        lid(m, site.buffer(1., join_style="mitre"), E, GRAVEL, 1)
        for a, b, o in edges(site):
            Wall(m, a, b, out=o).balustrade(E, .95, IVORY_D, -.4, pitch=4.6)
        roof = site.buffer(-5, join_style="mitre")
        plant(m, site, E, rng, 14, STONE_D)
        if way == 229923843:                                 # drive of the garage with its barrier, and the sign P
            w = Wall(m, q[2], q[3], out=(1290, 30))
            u = w.L*.25
            w.bar(u-3.6, u+3.6, 0, 3.4, .07, .12, (44, 46, 48))
            w.bar(u-4, u+4, 3.4, 3.9, 0, 1.2, IVORY_D)
            x, _, z = w.at(u, 0, 3.)
            m.block(*[v for v in (w.at(u-3.4, 0, 2.6)[0], -.5, w.at(u-3.4, 0, 2.6)[2])], .35, 1.6, .35, (214, 168, 40))
            m.pipe(w.at(u-3.4, .95, 2.6), w.at(u+2.6, .95, 2.6), .05, .04, (214, 60, 44), n=6, mat=1)
            w.bar(u+4.4, u+5.4, 2.6, 3.6, 0, .12, (34, 82, 160))
            w.text("P", u+4.9, 2.75, .7, .12, .15, IVORY)
        m.write(name, address)


def civil_one():
    q, rng = ring(175407566), random.Random(9)
    m = Building(q)
    site = sh.simplify(sh.Polygon(q), .3)
    for a, b, o in edges(site):
        w = Wall(m, a, b, out=o)
        if w.L < 2.2:
            w.quad(0, w.L, -1, 4.8+3*3.5+.9, 0, STONE)
            continue
        palace_wall(w, .2, 3.5, 3, rng, arches=w.L > 20)
        if w.L > 30 and w.n[1] < 0:                          # centre with columns and a pediment towards the boulevard
            c = w.L/2
            for e in (-6.9, -2.3, 2.3, 6.9):
                col_(m, w, c+e, .6, 15.2, .55, IVORY_D, 1.3, flutes=16, leaf=True)
                w.bar(c+e-.8, c+e+.8, -1.2, .6, .5, 2.1, STONE_D)
            w.bar(c-8, c+8, 15.8, 17.4, 0, 2., IVORY_D)
            w.prism([(c-8.4, 17.4), (c+8.4, 17.4), (c, 20.4)], -2, 2.2, STONE)
            for e in (-8.8, 8.8):
                w.prism([(c+e, 17.4), (c, 20.4), (c, 20.9), (c+e, 17.8)], -2, 2.6, IVORY_D)
            w.text("ОСНОВЕН ГРАЃАНСКИ СУД СКОПЈЕ", c, 16.2, .75, 2., 2.08, GOLD, mat=1)
            for k in range(3):
                w.bar(c-6, c+6, -1.2, .1-.16*k, 2.1+.34*k, 2.1+.34*(k+1), STONE_D)
            w.bar(c-6, c+6, -1.2, .25, 0, 2.1, STONE_D)
    E = 4.8+3*3.5+.9
    lid(m, site.buffer(1., join_style="mitre"), E, GRAVEL, 1)
    for a, b, o in edges(site):
        Wall(m, a, b, out=o).balustrade(E, .95, IVORY_D, -.4, pitch=4.6)
    plant(m, site, E, rng, 12, STONE_D)
    m.write("osm_175407566_Civil_Court_1", "Основен граѓански суд 1")


BUILD = {"temple": temple, "criminal": criminal, "civil_two": civil_two, "supreme": supreme, "palace": palace, "civil_one": civil_one}

if __name__ == "__main__":
    river.BUILD = BUILD
    river.main()
