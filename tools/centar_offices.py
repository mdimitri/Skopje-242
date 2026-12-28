"""Two office blocks by the square, modelled from photographs, without their signs: the glass and grey stone one with the
round corner on the quay, and the tall slab beside Porta Macedonia (of which only one distant photograph was found).

    python tools/centar_offices.py [--world data/cache/world]
"""
import math

import numpy as np
import shapely as sh
import shapely.affinity

import centar_river as river
from centar_buildings import ring
from centar_civic import curtain, tiles
from centar_facade import Building, Wall
from centar_gtc import plate
from centar_ristic import Curve

STONE, STONE_D, JOINT, PALE = (150, 154, 158), (122, 127, 132), (96, 101, 107), (206, 210, 212)
BLUE, DEEP, DRUM, FRAME, DARK = (66, 88, 98), (34, 46, 54), (112, 136, 148), (62, 70, 78), (48, 52, 58)
FLOOR, STEP, EAVE, TOP = 3.9, 3.25, 26.65, 30.4             # ground floor, storey, underside of the stone attic, roof


def attic(w, u0, u1, low=EAVE, top=TOP, ends=(False, False), mitre=(False, False)):
    """Stone storey that leans out over the glass, with small square windows; it follows a curve, `mitre` closes a square corner."""
    out, back, v0 = 1.25, .45, low+.45
    D = lambda v: out+(back-out)*(v-v0)/(top-v0)
    P = lambda u, v, d=0.: w.at(u, v, D(v)+d)
    w.bar(u0, u1, low, v0, -.6, out, STONE_D)
    c = np.linspace(u0, u1, max(1, round((u1-u0)/1.5))+1)
    for k, (a, b) in enumerate(zip(c, c[1:])):
        o = w.normal((a+b)/2)
        o = (o[0], .24, o[1])
        w.m.face([P(a, v0), P(b, v0), P(b, top), P(a, top)], STONE if k % 3 else tuple(int(x*.96) for x in STONE), o)
        for v in (v0+(top-v0)*x for x in (.3, .72)):
            w.m.face([P(a, v, .015), P(b, v, .015), P(b, v+.03, .015), P(a, v+.03, .015)], JOINT, o)
        w.m.face([P(a, v0, .015), P(a+.03, v0, .015), P(a+.03, top, .015), P(a, top, .015)], JOINT, o)
        w.m.face([P(a, top), P(b, top), w.at(b, top, -.6), w.at(a, top, -.6)], PALE, (0, 1, 0))
        if k % 2:                                           # window in the slope
            x, y, light = (a+b)/2, v0+(top-v0)*.34, w.m.pane()
            for g, d, col, kw in (.86, .03, FRAME, {}), (.74, .045, DEEP, dict(mat=2, light=light)):
                h = 1.3*g/.86
                w.m.face([P(x-g, y-(h-1.3)/2, d), P(x+g, y-(h-1.3)/2, d), P(x+g, y+(h+1.3)/2, d), P(x-g, y+(h+1.3)/2, d)], col, o, **kw)
            w.m.face([P(x-.03, y, .06), P(x+.03, y, .06), P(x+.03, y+1.3, .06), P(x-.03, y+1.3, .06)], FRAME, o)
    for u, end, q, turn in (u0, ends[0], -1, mitre[0]), (u1, ends[1], 1, mitre[1]):
        if turn:                                            # half of the hip over a square corner
            o = w.normal(u)
            w.m.face([P(u, v0), P(u+q*out, v0), P(u+q*back, top), P(u, top)], STONE, (o[0], .24, o[1]))
            w.m.face([w.at(u, low), P(u, v0), P(u+q*out, v0)], STONE_D, (0, -1, 0))
            w.m.face([w.at(u, low, out), w.at(u+q*out, low, out), P(u+q*out, v0), P(u, v0)], STONE_D, (o[0], 0, o[1]))
            w.m.face([w.at(u, low, 0), w.at(u, low, out), w.at(u+q*out, low, out)], STONE_D, (0, -1, 0))
            w.m.face([w.at(u, top, 0), P(u, top), P(u+q*back, top)], PALE, (0, 1, 0))
        elif end:
            e = np.subtract(w.at(u, 0), w.at(u-q*.1, 0))
            w.m.face([P(u, v0), P(u, top), w.at(u, top, -.6), w.at(u, v0, -.6)], STONE, e)


def bay(m, w, u0, u1, v0, v1, d=.55):
    """Box of dark glass in front of the blue one."""
    curtain(m, w, u0, u1, v0, v1, d, cols=round((u1-u0)/1.1), rows=round((v1-v0)/STEP*2), glass=DEEP, frame=FRAME)
    for v, up in (v0, -1), (v1, 1):
        for a, b in zip(w.cuts(u0, u1), w.cuts(u0, u1)[1:]):
            m.face([w.at(a, v, 0), w.at(b, v, 0), w.at(b, v, d), w.at(a, v, d)], DARK, (0, up, 0))
    for u, q in (u0, -1), (u1, 1):
        m.face([w.at(u, v0, 0), w.at(u, v1, 0), w.at(u, v1, d), w.at(u, v0, d)], DARK, np.subtract(w.at(u, 0), w.at(u-q*.1, 0)))


def front(m, w, u0, u1, bays=(), d=0., low=EAVE, ground=True):
    """Glazed ground floor, two ribbon storeys between stone bands, five of blue glass."""
    if ground:
        w.quad(u0, u1, -1., .25, d+.1, STONE_D)
        curtain(m, w, u0, u1, .25, FLOOR, d, cols=max(1, round((u1-u0)/1.7)), rows=1, glass=DEEP, frame=DARK)
        w.bar(u0, u1, 2.75, 2.85, d, d+.1, DARK, ends=False)
    for v, h, k in (FLOOR, .75, .5), (FLOOR+STEP, .55, .3):
        w.bar(u0, u1, v, v+h, d-.2, d+k, STONE)
        w.bar(u0, u1, v+h*.5-.02, v+h*.5+.02, d+k, d+k+.01, JOINT, ends=False)
    n = max(1, round((u1-u0)/1.1))
    curtain(m, w, u0, u1, FLOOR+.75, FLOOR+STEP, d, cols=n, rows=1, glass=BLUE, frame=FRAME)
    curtain(m, w, u0, u1, FLOOR+STEP+.55, FLOOR+2*STEP, d, cols=max(1, n//3), rows=1, glass=BLUE, frame=PALE)
    curtain(m, w, u0, u1, FLOOR+2*STEP, low, d, cols=n, rows=10, glass=BLUE, frame=FRAME)
    for a, b in bays:
        bay(m, w, a, b, FLOOR+2*STEP+.1, low-1.5)


def stone(m, w, u0, u1, v1, seed, step=1.95):
    """Pier of grey stone with a row of square windows on every floor."""
    n = max(1, round((u1-u0)/(step*2)))
    holes = [(u0+(u1-u0)*(i+.5)/n, 1.1 if f == 0 else FLOOR+(f-1)*STEP+1., 1.5, 1.6, False) for i in range(n) for f in range(8) if FLOOR+(f-1)*STEP+2.7 < v1]
    w.wall(-1., v1, holes, JOINT, u0=u0, u1=u1, depth=.25, reveal=STONE_D)
    tiles(w, u0, u1, 0., v1, STONE, holes=holes, seed=seed, d=.02, tw=1.4, th=.8)
    for h in holes:
        w.window(h, depth=.25, cols=2, rows=(), frame=FRAME, glass=DEEP)


def office():
    q = [np.array(p) for p in ring(182149674)]
    m = Building(ring(182149674))
    line = [q[14], *(q[14]+(q[15]-q[14])*t for t in np.linspace(.05, .95, 14)), q[15], *q[16:], *q[:11],
            *(q[10]+(q[11]-q[10])*t for t in np.linspace(.05, .95, 14)), q[11]]
    w = Curve(m, line, (330., 80.))
    U = lambda p: float(w.s[np.argmin(np.hypot(*(w.q-p).T))])
    r0, r1 = U(q[3]), U(q[10])                              # the part of the round corner that stands on columns
    front(m, w, 0, r0, bays=[(2.2, 9.6), (11.6, 19.6)])
    front(m, w, r0, r1, d=-1.5)
    front(m, w, r1, w.L-5.5, bays=[(r1+3.5, w.L-9)])
    stone(m, w, w.L-5.5, w.L, EAVE, 3)
    for u, s in (r0, 1), (r1, -1):
        m.face([w.at(u, -1, .1), w.at(u, EAVE, .1), w.at(u, EAVE, -1.5), w.at(u, -1, -1.5)], STONE_D, np.subtract(w.at(u+s*.1, 0), w.at(u, 0)))
    w.bar(r0, r1, EAVE-.12, EAVE+.1, -1.6, .2, STONE_D)
    k = max(3, round((r1-r0)/2.7))
    for i in range(k):
        x, _, z = w.at(r0+(r1-r0)*(i+.5)/k, 0, -.35)
        m.turned(x, z, [(.42, -1.), (.42, EAVE)], DARK, n=14, cap_bot=False, cap_top=False)
    attic(w, 0, w.L)
    # the block at the other end stands a little higher: stone corner, blue glass with one dark bay, a glazed slot in its end wall
    up, mid = 1.2, np.mean([q[11], q[12], q[13], q[14]], 0)
    river_ = Wall(m, q[14], q[13], out=(430., 110.))
    front(m, river_, 0, river_.L-6.2, bays=[(1.6, river_.L-7.8)], low=EAVE+up)
    stone(m, river_, river_.L-6.2, river_.L, EAVE+up, 1, step=2.4)
    end = Wall(m, q[13], q[12], out=(450., 170.))
    s0, s1 = end.L*.36, end.L*.62
    stone(m, end, 0, s0, EAVE+up, 2)
    stone(m, end, s1, end.L, EAVE+up, 4)
    curtain(m, end, s0, s1, -.5, EAVE+up-1.5, -.9, cols=5, rows=16, glass=BLUE, frame=FRAME)
    end.bar(s0, s1, EAVE+up-1.5, EAVE+up, -.9, 0, STONE)
    for u, s in (s0, 1), (s1, -1):
        m.face([end.at(u, -1, 0), end.at(u, EAVE+up, 0), end.at(u, EAVE+up, -.9), end.at(u, -1, -.9)], STONE_D, (end.t[0]*s, 0, end.t[1]*s))
    back = Wall(m, q[12], q[11], out=(395., 190.))
    stone(m, back, 0, 5.5, EAVE+up, 5)
    front(m, back, 5.5, back.L-5.5, bays=[(8., back.L-8.)], low=EAVE+up)
    stone(m, back, back.L-5.5, back.L, EAVE+up, 6)
    for x, mitre in (river_, (False, True)), (end, (True, True)), (back, (True, False)):
        attic(x, 0, x.L, EAVE+up, TOP+up, ends=(True, True), mitre=mitre)
    cut = sh.Polygon([q[14], q[13], q[12], q[11]])
    whole = sh.Polygon(w.q.tolist()+[q[12], q[13]]).buffer(0)
    plate(m, whole-cut.buffer(.01), TOP-.3, TOP-.05, STONE_D)
    plate(m, cut.buffer(.3, join_style="mitre"), TOP+up-.3, TOP+up-.05, STONE_D)
    x = Wall(m, q[14], q[11], out=(380., 130.))
    x.quad(0, x.L, EAVE, TOP+up-.05, .05, STONE)
    # glass drum over the round corner under a silver rim, a framed box beside it, a low glazed link between them
    c, r = np.array([388.3, 134.2]), 6.6
    d = Wall(m, 0, math.tau, centre=c, r=r)
    curtain(m, d, 0, d.L, TOP-.1, 36.3, 0, cols=32, rows=4, glass=DRUM, frame=PALE)
    d.bar(0, d.L, TOP-.1, TOP+.2, 0, .15, PALE, ends=False)
    d.bar(0, d.L, 36.3, 37., -.3, .4, PALE, ends=False)
    plate(m, sh.Point(c).buffer(r-.1), 36.6, 36.85, STONE_D)
    t = (q[14]-q[15])/np.hypot(*(q[14]-q[15]))
    n = np.array([t[1], -t[0]]) if np.array([t[1], -t[0]])@np.array([1, -1]) > 0 else np.array([-t[1], t[0]])
    a = q[15]+t*4.5-n*1.4
    b = Wall(m, a, a+t*7.4, out=a+n*50)
    b.bar(0, b.L, TOP+.5, TOP+4.7, -7.5, 0, PALE)
    b.bar(.55, b.L-.55, TOP+1.15, TOP+4.05, 0, .02, FRAME)
    curtain(m, b, .6, b.L-.6, TOP+1.2, TOP+4., .03, cols=6, rows=3, glass=DEEP, frame=FRAME)
    b.bar(.8, b.L-.8, TOP-.1, TOP+.5, -7., -.8, DARK)
    curtain(m, b, -5.5, 0, TOP-.1, TOP+3.2, -1.6, cols=5, rows=2, glass=DRUM, frame=PALE)
    b.bar(-5.5, 0, TOP+3.2, TOP+3.45, -7., -1.4, PALE)
    # terrace railing and the machines on the roof
    for v in .55, 1.05:
        for i in range(12):
            m.pipe(w.at(.3+i*.45, TOP+v, -.2), w.at(.75+i*.45, TOP+v, -.2), .025, .025, PALE, n=5, mat=1, cap0=False, cap1=False)
    for i in range(5):
        m.pipe(w.at(.3+i*1.35, TOP-.05, -.2), w.at(.3+i*1.35, TOP+1.05, -.2), .03, .03, PALE, n=5, mat=1)
    yaw = math.atan2(*river_.t[::-1])
    for u, v, sx, sy, sz in (3, -5, 3.2, 1.9, 2.2), (7.4, -5.4, 2.6, 1.5, 2.), (12, -6, 4.2, 2.3, 2.6), (4, -12, 5.2, 2.6, 3.2), (12.5, -13, 3, 1.7, 2.4):
        p = river_.at(u, 0, v)
        m.block(p[0], TOP+up, p[2], sx, sy, sz, PALE, yaw=yaw)
        m.block(p[0], TOP+up+sy, p[2], sx*.7, .12, sz*.7, DARK, yaw=yaw)
    for u, h in (15.5, 4.5), (16.6, 3.2):
        p = river_.at(u, 0, -4)
        m.pipe((p[0], TOP+up-.1, p[2]), (p[0], TOP+up+h, p[2]), .06, .04, PALE, n=6, mat=1)
    m.write("osm_182149674_Makedonski_Telekom", "Деловна зграда на кејот", noSkirt=True)


def slab_block():
    """Ten storeys. The side to Porta Makedonija is a dark glass curtain, then pale bands with ribbon windows, then blank
    cladding; the other long side has ribbons only, the ends are blank."""
    WHITE, GREY, LOW, S, TOP_ = (206, 200, 188), (150, 150, 150), 4.4, 3.2, 36.4
    q = [np.array(p) for p in ring(1366550563)]
    m = Building(ring(1366550563))
    mid = np.mean(q, 0)
    for k, (a, b) in enumerate(((q[2], q[3]), (q[1], q[0]))):
        w = Wall(m, a, b, out=a+b-mid)
        w.quad(0, w.L, -1., .5, .06, STONE_D)
        curtain(m, w, 0, w.L, .5, 3.6, 0, cols=18, rows=2, glass=DEEP, frame=DARK)
        w.bar(-.3, w.L+.3, 3.6, LOW, 0, .9, WHITE)
        n = 26
        for f in range(10) if k == 0 else ():
            v, g, e = LOW+f*S, w.L*.42, w.L*.8              # end of the curtain, end of the ribbons
            tiles(w, g+.5, e, v, v+1.5, WHITE, d=.3, seed=f, tw=1.3, th=.75)
            w.bar(g+.5, e, v, v+1.5, -.1, .28, JOINT)
            tiles(w, g+3.4, g+4.7, v+1.5, v+S, WHITE, d=.3, seed=f+50, tw=.65, th=.85)
            w.bar(g+3.4, g+4.7, v+1.5, v+S, -.1, .28, JOINT)
            for u0, u1, c in ((.3, g, 14), (g+.5, g+3.4, 3), (g+4.7, e, 8)):
                for j in range(c):
                    x0, x1 = u0+(u1-u0)*j/c, u0+(u1-u0)*(j+1)/c
                    light = m.pane() if j % 2 == 0 else m.light
                    if c == 14:
                        w.quad(x0, x1, v, v+1.5, .02, (54, 58, 64), mat=2)
                    w.quad(x0, x1, v+1.5, v+S, 0, BLUE, mat=2, light=light)
                    w.bar(x0-.03, x0+.03, v if c == 14 else v+1.5, v+S, 0, .07, DARK, ends=False)
                    if c != 3 and (j*7+f*5) % 11 == 0:      # sashes tilted open
                        for up in 1, -1:
                            m.face([w.at(x0+.05, v+S-.08, .1), w.at(x1-.05, v+S-.08, .1), w.at(x1-.05, v+1.62, .62), w.at(x0+.05, v+1.62, .62)],
                                   (128, 146, 160), tuple(up*x for x in (w.n[0], .3, w.n[1])))
                for y in (v, v+1.5) if c == 14 else ():
                    w.bar(u0, u1, y-.03, y+.03, 0, .08, DARK, ends=False)
        if k == 0:
            w.bar(-.3, .3, LOW, TOP_, 0, .42, WHITE)
            w.bar(w.L*.42, w.L*.42+.5, LOW, TOP_, 0, .5, WHITE)
            w.bar(w.L*.8, w.L+.3, LOW, TOP_, 0, .4, JOINT)
            tiles(w, w.L*.8, w.L+.3, LOW, TOP_, (222, 216, 200), d=.42, seed=99, tw=.7, th=3.2)
        for f in range(10) if k else ():
            v = LOW+f*S
            tiles(w, 0, w.L, v, v+1.5, WHITE, d=.3, seed=f+k*20, tw=1.3, th=.75)
            w.bar(0, w.L, v, v+1.5, -.1, .28, JOINT)
            w.bar(-.02, w.L+.02, v+1.5, v+1.58, -.1, .4, PALE)
            for c in range(n):
                x0, x1 = w.L*c/n, w.L*(c+1)/n
                light = m.pane() if c % 2 == 0 else m.light
                w.quad(x0, x1, v+1.5, v+S, 0, DEEP if (c*5+f*3+k) % 7 else BLUE, mat=2, light=light)
                w.bar(x0-.04, x0+.04, v+1.5, v+S, 0, .1, DARK, ends=False)
                if (f*7+c*5+k) % 43 == 0:                   # air conditioner under the window
                    p = w.at((x0+x1)/2, 0, .5)
                    m.block(p[0], v+.5, p[2], .85, .6, .35, PALE, yaw=math.atan2(w.t[1], w.t[0]))
        w.bar(-.3, w.L+.3, TOP_, TOP_+.9, -.5, .4, WHITE)
    for k, (a, b) in enumerate(((q[2], q[1]), (q[3], q[0]))):
        w = Wall(m, a, b, out=a+b-mid)
        c = w.L/2                                           # one strip of stair windows
        holes = [(c, LOW+f*S+1.2, 1.5, 1.5, False) for f in range(10)] if k == 0 else []
        w.wall(-1., TOP_, holes, JOINT, u0=-.3, u1=w.L+.3, depth=.35, d=.3)
        tiles(w, -.3, w.L+.3, .5, TOP_, GREY, d=.32, holes=holes, seed=70+k, tw=1.2, th=2.4)
        for h in holes:
            w.window(h, depth=.3, d=.3, cols=2, rows=(), frame=PALE, glass=DEEP)
        for u, s in (-.3, -1), (w.L+.3, 1):
            m.face([w.at(u, -1, -.6), w.at(u, TOP_, -.6), w.at(u, TOP_, .32), w.at(u, -1, .32)], GREY, (w.t[0]*s, 0, w.t[1]*s))
        w.bar(-.3, w.L+.3, TOP_, TOP_+.9, -.5, .4, WHITE)
    roof = sh.Polygon(q)
    plate(m, roof, TOP_-.1, TOP_+.15, STONE_D)
    hut = sh.affinity.scale(roof, .62, .62)
    plate(m, hut, TOP_+3.2, TOP_+3.5, WHITE)
    h = list(sh.geometry.polygon.orient(hut).exterior.coords)
    for a, b in zip(h, h[1:]):
        x = Wall(m, a, b, out=np.add(a, b)-mid)
        x.quad(0, x.L, TOP_+.1, TOP_+3.2, 0, GREY)
        for u in np.arange(1.2, x.L-1, 1.9):
            for j in range(7):
                x.bar(u-.6, u+.6, TOP_+1.2+j*.2, TOP_+1.28+j*.2, 0, .06, STONE_D, ends=False)
    x, z = mid
    m.pipe((x, TOP_+3.4, z), (x, TOP_+9.5, z), .09, .04, PALE, n=6, mat=1)
    m.write("osm_1366550563_EVN_Macedonia", "Деловна зграда кај Порта Македонија", noSkirt=True)


if __name__ == "__main__":
    river.BUILD = {"office": office, "slab": slab_block}
    river.main()
