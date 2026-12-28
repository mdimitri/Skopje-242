"""The Parliament (Banovina Palace, 1938) beside Woman Warrior Park, modelled from photographs: a stone middle with a tall loggia and
a wide canopy, long wings with bands of windows between ochre piers, corner blocks, and the glass domes built on the roof for 2014.

    python tools/centar_parliament.py [--world data/cache/world]
"""
import math
import random

import numpy as np
import shapely as sh

import centar_core as core
from centar_core import disc, model, roof
from centar_facade import Wall
from centar_south import wall
from square_figures import add_equestrian_statue, add_lion, add_phalanx_warrior, add_standing_figure

PLASTER, SHADE, BAND = (216, 204, 172), (202, 188, 154), (228, 214, 182)
STONE, STONE_D, OCHRE = (214, 178, 112), (196, 158, 94), (198, 150, 88)
PLINTH, PLINTH_D, CANOPY = (150, 140, 126), (132, 122, 110), (224, 196, 148)
SASH, GLASS, SHUTTER, GRILLE = (236, 234, 226), (44, 56, 68), (140, 76, 50), (54, 50, 46)
STEEL, DOME, POLE, BRONZE, COBBLE = (206, 210, 212), (92, 124, 140), (214, 214, 212), (92, 72, 46), (128, 124, 118)
FOOT, SILLS, H = 2.0, (3.0, 7.1, 11.2), 2.05                 # top of the plinth, window sills of the three storeys, window height
WING, CORNER, MIDDLE = 15.1, 16., 17.6


def pane(w, h, rng, d=0., depth=.28, cols=2):
    w.window(h, depth, d, cols=cols, rows=(.7,), frame=SASH, glass=GLASS)
    if rng.random() < .65:                                  # a roller blind, more or less down
        c, lo, wd, hh, _ = h
        low = lo+hh*rng.choice((.1, .3, .45, .6))
        w.bar(c-wd/2+.09, c+wd/2-.09, low, lo+hh-.09, d-depth+.02, d-depth+.1, SHUTTER, ends=False)


def base(w, u0, u1, low, skip=()):
    """Rough stone plinth with the barred cellar windows, closed by a string course."""
    n = max(1, round((u1-u0)/4.05))
    cells = [((u0+(k+.5)*(u1-u0)/n), .35, 1.5, 1.2, False) for k in range(n)]
    cells = [h for h in cells if not any(a-.9 < h[0] < b+.9 for a, b in skip)]
    w.wall(low, FOOT, cells, PLINTH, u0, u1, depth=.3, d=.14)
    for k in range(5):
        y = -.1+k*.44
        for a, b in zip([u0, *(h[0]+.75 for h in cells)], [*(h[0]-.75 for h in cells), u1]):
            w.bar(a, b, y, y+.04, .14, .16, PLINTH_D, ends=False)
    for c, lo, wd, hh, _ in cells:
        w.quad(c-wd/2, c+wd/2, lo, lo+hh, -.14, GLASS, mat=2, light=0)
        for s in np.linspace(-.6, .6, 5):
            w.prism([(c+s-.1, lo), (c+s-.04, lo), (c+s+.1, lo+hh), (c+s+.04, lo+hh)], -.02, .02, GRILLE)
    w.bar(u0, u1, FOOT, FOOT+.16, 0, .2, BAND, ends=False)


def wing(w, u0, u1, low, rng, skip=()):
    """Three storeys of close windows with ochre piers between them."""
    n = max(1, round((u1-u0-.7)/2.02))
    pitch = (u1-u0-.7)/n
    cols = [u0+.35+(k+.5)*pitch for k in range(n)]
    base(w, u0, u1, low, skip)
    holes = [(c, y, 1.36, H, False) for y in SILLS for c in cols]
    w.wall(FOOT, WING, holes, PLASTER, u0, u1, depth=.28)
    for h in holes:
        pane(w, h, rng)
    for y in SILLS:
        for a, b in zip(cols, cols[1:]):
            w.bar(a+.68, b-.68, y, y+H, 0, .05, OCHRE)
        w.bar(cols[0]-.72, cols[-1]+.72, y-.14, y, 0, .16, BAND)
        w.bar(cols[0]-.72, cols[-1]+.72, y+H, y+H+.1, 0, .08, BAND)
        for c in cols:
            if rng.random() < .06:                           # an air conditioner on the sill
                w.bar(c-.42, c+.42, y-.75, y-.18, .02, .36, (226, 226, 222))
    w.cornice(WING, [(.14, .1), (.1, .2)], BAND, u0, u1, back=-.4, ends=False)


def corner(w, u0, u1, low, rng, inner, d=.45):
    """End block: a narrow window beside a stone strip, and one framed wide window over the other."""
    s = 1 if inner == "left" else -1                         # the side where the wing begins
    a = u0 if s > 0 else u1
    base(w, u0, u1, low)
    slot, c = a+s*1.55, (a+s*3.3+(u1 if s > 0 else u0)-s*1.1)/2
    half = abs(c-(a+s*3.3))
    narrow = [(slot, y, .95, H, False) for y in SILLS]
    field = (c, FOOT+.55, 2*half, CORNER-FOOT-1.75, False)
    w.wall(FOOT, CORNER, [*narrow, field], PLASTER, u0, u1, depth=.22, d=d)
    wide = [(c, y, min(2.7, 2*half-.5), H, False) for y in SILLS]
    w.wall(field[1], field[1]+field[3], wide, SHADE, c-half, c+half, depth=.28, d=d-.22)
    for h in narrow:
        pane(w, h, rng, d, cols=1)
    for h in wide:
        pane(w, h, rng, d-.22, cols=4)
        w.bar(h[0]-h[2]/2-.1, h[0]+h[2]/2+.1, h[1]-.14, h[1], d-.22, d-.08, BAND)
    for h in narrow:
        w.bar(h[0]-.55, h[0]+.55, h[1]-.14, h[1], d, d+.12, BAND)
    w.bar(*sorted((a+s*2.85, a+s*3.25)), FOOT+.2, CORNER-1.1, d, d+.3, OCHRE)
    w.bar(*sorted((a+s*2.85, u1 if s > 0 else u0)), CORNER-1.1, CORNER-.72, d, d+.12, OCHRE)
    for k in range(round((abs(u1-u0)-3.2)/.34)):              # the patterned band under the parapet
        x = a+s*(3.1+k*.34)
        w.bar(x-.09, x+.09, CORNER-1.04, CORNER-.78, d+.12, d+.17, BAND)
    end = u0 if s > 0 else u1                                # the little step back to the wing
    step = np.subtract(w.at(end-s, 0), w.at(end, 0))
    w.m.face([w.at(end, FOOT, 0), w.at(end, FOOT, d), w.at(end, CORNER, d), w.at(end, CORNER, 0)], PLASTER, step)
    w.cornice(CORNER, [(.14, d+.1), (.1, d+.2)], BAND, u0, u1, back=-.5)


def courses(w, u0, u1, v0, v1, d, holes, step=.5):
    """Joints of the stone facing."""
    for y in np.arange(v0+step, v1-.1, step):
        cut = sorted((h[0]-h[2]/2, h[0]+h[2]/2) for h in holes if h[1]-.02 < y < h[1]+h[3]+.02)
        for a, b in zip([u0, *(c[1] for c in cut)], [*(c[0] for c in cut), u1]):
            if b-a > .1:
                w.bar(a, b, y, y+.035, d, d+.012, STONE_D, ends=False)


def middle(w, c, low, rng):
    """The stone front: tall loggia on two piers, five small windows over the canopy, three doors under it."""
    D, half = 1.6, 7.65
    u0, u1 = c-half, c+half
    side = [(c+s*5.9, y, 1.15, 2.0, False) for s in (-1, 1) for y in (7.7, 11.9)]
    small = [(c+k*2.95, 5.55, 1.3, .95, False) for k in (-1, 0, 1)]
    doors = [(c+k*3.1, .45, 2.3, 3.2, False) for k in (-1, 0, 1)]
    hall = (c, 7.3, 8.3, 7.0, False)
    holes = [*side, *small, *doors, hall]
    w.wall(low, MIDDLE, holes, STONE, u0, u1, depth=.45, d=D, reveal=STONE_D)
    courses(w, u0, u1, 0, MIDDLE-1.3, D, holes)
    for h in [*side, *small]:
        pane(w, h, rng, D, .3, cols=1 if h in small else 2)
    for h in doors:
        w.window(h, .45, D, cols=2, rows=(.76,), frame=(86, 60, 40), glass=GLASS)
    # ---- the loggia: a niche two storeys high, its back wall with windows on both floors
    a, b = c-4.15, c+4.15
    back = [(c+k*2.8, y, 1.5, 2.3, False) for k in (-1, 0, 1) for y in (7.55, 11.2)]
    w.wall(7.3, 14.3, back, STONE_D, a, b, depth=.25, d=D-1.75)
    for h in back:
        pane(w, h, rng, D-1.75, .25)
    for u, q in (a, 1), (b, -1):
        t = np.subtract(w.at(u+q*.1, 0), w.at(u, 0))
        w.m.face([w.at(u, 7.3, D-.45), w.at(u, 14.3, D-.45), w.at(u, 14.3, D-1.75), w.at(u, 7.3, D-1.75)], STONE_D, t)
    for y, up in (7.3, 1), (14.3, -1):
        w.m.face([w.at(a, y, D-.45), w.at(b, y, D-.45), w.at(b, y, D-1.75), w.at(a, y, D-1.75)], STONE_D, (0, up, 0))
    for s in -1, 1:
        w.bar(c+s*1.4-.5, c+s*1.4+.5, 7.3, 14.3, D-1., D+.01, STONE)
    w.bar(a, b, 7.3, 7.42, D-.45, D+.1, CANOPY)
    disc(w, c, 15.6, .72, D, D+.12, BRONZE, 20)              # the coat of arms in its wreath
    for k in range(18):
        a = math.tau*k/18
        w.m.ball(w.at(c+.95*math.cos(a), 15.6+1.05*math.sin(a), D+.08), (0, 1, 0), .22, .2, .12, BRONZE, mat=1, st=4, sl=6)
    for s in -1, 1:                                          # sides of the projecting block
        u = c+s*half
        n = np.subtract(w.at(u+s, 0), w.at(u, 0))
        w.m.face([w.at(u, low, 0), w.at(u, low, D), w.at(u, MIDDLE, D), w.at(u, MIDDLE, 0)], STONE, n)
        w.m.face([w.at(u, WING-.5, -9.), w.at(u, WING-.5, 0), w.at(u, MIDDLE, 0), w.at(u, MIDDLE, -9.)], STONE, n)
    w.bar(u0, u1, MIDDLE-.75, MIDDLE-.3, D, D+.05, STONE_D)
    for k in range(45):
        x = u0+.17+k*(2*half-.34)/44
        w.bar(x-.1, x+.1, MIDDLE-.68, MIDDLE-.38, D+.05, D+.1, STONE)
    w.m.face([w.at(u0, WING-.5, -9.), w.at(u1, WING-.5, -9.), w.at(u1, MIDDLE, -9.), w.at(u0, MIDDLE, -9.)], STONE, np.subtract(w.at(c, 0, -1), w.at(c, 0)))
    w.cornice(MIDDLE, [(.16, D+.12), (.12, D+.24)], BAND, u0, u1, back=-9.)
    # ---- canopy on stone piers, the platform under it and the flower beds beside the drive
    w.bar(c-6.6, c+6.6, 4.15, 5.2, D, D+7.6, CANOPY)
    w.bar(c-6.4, c+6.4, 4.05, 4.15, D, D+7.4, (232, 224, 206))
    for k in range(41):                                      # vertical flutes of the fascia
        x = c-6.5+k*.325
        w.bar(x-.05, x+.05, 4.2, 5.15, D+7.6, D+7.64, STONE)
    for x in c-5.7, c-2., c+2., c+5.7:
        for d in D+6.8, D+2.6:
            w.bar(x-.42, x+.42, low, 4.1, d-.42, d+.42, STONE)
            w.bar(x-.5, x+.5, low, .75, d-.5, d+.5, STONE_D)
    for k in range(5):                                       # shallow steps round it, down to the drive
        g = .34*k
        w.bar(c-6.6-g, c+6.6+g, low, .45-.17*k, D, D+7.6+g, BAND if k % 2 else CANOPY)
    for s in -1, 1:
        w.m.light += 1
        x, y, z = w.at(c+s*3.8, 4.0, D+4.7)
        w.m.ball((x, y, z), (0, 1, 0), .1, .3, .3, (255, 236, 196), mat=2, light=w.m.light, st=4, sl=10)


def dome(m, x, z, y, r, high, drum, n):
    """Glass dome in a steel net over a ring of windows."""
    lit = m.pane()
    m.turned(x, z, [(r+.7, y-.3), (r+.7, y+.25), (r+.35, y+.3)], BAND, n=n, cap_top=False, cap_bot=False)
    m.turned(x, z, [(r, y+.2), (r, y+drum)], DOME, n=n, mat=2, light=lit, cap_top=False, cap_bot=False)
    m.turned(x, z, [(r+.05, y+drum-.15), (r+.45, y+drum), (r+.45, y+drum+.22), (r, y+drum+.3)], STEEL, n=n, cap_top=False, cap_bot=False)
    prof = [(r*math.cos(a), y+drum+.25+high*math.sin(a)) for a in np.linspace(0, math.pi/2*.94, 7)]
    m.turned(x, z, prof, DOME, n=n, mat=2, light=lit, cap_top=True, cap_bot=False)
    at = lambda q, k: (x+q[0]*math.cos(math.tau*k/n), q[1], z+q[0]*math.sin(math.tau*k/n))
    for k in range(n):
        m.pipe((x+(r+.04)*math.cos(math.tau*k/n), y+.2, z+(r+.04)*math.sin(math.tau*k/n)),
               (x+(r+.04)*math.cos(math.tau*k/n), y+drum, z+(r+.04)*math.sin(math.tau*k/n)), .09, .09, STEEL, n=5, mat=1)
        for p, q in zip(prof, prof[1:]):
            m.pipe(at(p, k), at(q, k), .06, .06, STEEL, n=4, mat=1, cap0=False, cap1=False)
    for q in prof[1:]:
        for k in range(n):
            m.pipe(at(q, k), at(q, k+1), .05, .05, STEEL, n=4, mat=1, cap0=False, cap1=False)


def parliament():
    m, low = model(28214683)
    q, rng = [np.array(p) for p in m.ring], random.Random(1938)
    front = wall(m, q[0], q[2])                              # towards 11 Oktomvri Street and the park
    L, C = front.L, front.L/2
    corner(front, 0, 8.6, low, rng, "right")
    wing(front, 8.6, C-7.65, low, rng)
    middle(front, C, low, rng)
    wing(front, C+7.65, L-8.6, low, rng)
    corner(front, L-8.6, L, low, rng, "left")
    for a, b in ((2, 3), (3, 4), (4, 5), (6, 0)):
        w = wall(m, q[a], q[b])
        c = w.L/2
        corner(w, 0, 7.6, low, rng, "right")
        corner(w, w.L-7.6, w.L, low, rng, "left")
        door = (c-1.9, c+1.9) if w.L > 50 else ()
        wing(w, 7.6, w.L-7.6, low, rng, [door] if door else ())
        if door:                                             # a side entrance under a small canopy
            w.bar(*door, low, FOOT+.35, .1, .22, BAND)
            w.bar(c-1.2, c+1.2, low, 2.2, .2, .26, (86, 60, 40))
            w.bar(c-2.6, c+2.6, 2.6, 2.95, 0, 2.6, CANOPY)
            for s in -1, 1:
                x, _, z = w.at(c+s*2.2, 0, 2.2)
                m.pipe((x, low, z), (x, 2.62, z), .11, .11, STEEL, n=10, mat=1)
    s = wall(m, q[5], q[6])
    base(s, 0, s.L, low)
    s.wall(FOOT, CORNER, [], PLASTER)
    s.cornice(CORNER, [(.14, .1), (.1, .2)], BAND, back=-.4)
    # ---- the roof: a box with a glass dome on both front corners, the great dome over the court, a glass parapet on the wings
    roof(m, m.ring, WING-.35, (120, 116, 110))
    B, top = 9.2, CORNER+2.5
    for c in B/2+.9, L-B/2-.9:
        P = [np.array(front.at(u, 0, d))[[0, 2]] for u, d in ((c-B/2, -.6), (c+B/2, -.6), (c+B/2, -.6-B), (c-B/2, -.6-B))]
        mid = np.mean(P, 0)
        for a, b in zip(P, P[1:]+P[:1]):
            w = Wall(m, a, b, (a+b)-mid)
            w.wall(WING-.4, top, [], PLASTER)
            w.cornice(top, [(.14, .1)], BAND, back=-.35)
        roof(m, P, top-.15, (132, 128, 120))
        dome(m, *mid, top-.15, 3.7, 2.9, .5, 16)
        m.pipe((*mid[:1], top+3.1, mid[1]), (mid[0], top+6., mid[1]), .05, .035, POLE, n=6, mat=1)
        m.flag(mid[0], top+5.95+m.y, mid[1], .95)
    dome(m, 367.5, 513., WING+.2, 11., 5.2, 1.6, 32)
    for a, b in (B+2.2, C-8.2), (C+8.2, L-B-2.2):
        front.quad(a, b, WING+.25, WING+1.15, -.5, (150, 176, 180), mat=2, light=0)
        front.bar(a, b, WING+1.15, WING+1.21, -.54, -.46, STEEL)
    for u, d, h in (24., -9., 1.3), (52., -12., 1.2):
        x, _, z = front.at(u, 0, d)
        m.block(x, WING-.4, z, 3.2, h, 2.2, STEEL, yaw=math.atan2(front.t[1], front.t[0]))
    x, _, z = front.at(C, 0, -1.)                            # the flag over the middle
    m.pipe((x, MIDDLE, z), (x, MIDDLE+7., z), .07, .045, POLE, n=8, mat=1)
    m.flag(x, MIDDLE+6.9+m.y, z, 1.5)
    # ---- in front: six flagpoles on the lawns, low walls with flowers beside the drive
    for u in C-27, C-20.5, C-14, C+14, C+20.5, C+27:
        x, _, z = front.at(u, 0, 7.4)
        y = core.ground(x, z)-m.base-m.y
        m.turned(x, z, [(.28, y-.3), (.28, y+.22), (.1, y+.26)], BAND, n=12, cap_bot=False)
        m.pipe((x, y, z), (x, y+11.6, z), .075, .045, POLE, n=9, mat=1)
        m.flag(x, y+11.5+m.y, z, 1.7)
    for s in -1, 1:
        for k in range(9):
            a, b = [math.pi*(j/9)*.5 for j in (k, k+1)]
            P = [(C+s*(8.6+3.1*math.sin(t)), 9.6-4.6*(1-math.cos(t))) for t in (a, b)]
            (x0, _, z0), (x1, _, z1) = [front.at(u, 0, d) for u, d in P]
            y = min(core.ground(x0, z0), core.ground(x1, z1))-m.base-m.y
            c = (x0+x1)/2, (z0+z1)/2
            yaw, n = math.atan2(z1-z0, x1-x0), math.dist((x0, z0), (x1, z1))
            m.block(c[0], y-.3, c[1], n+.06, 1.0, .32, PLINTH, yaw=yaw)
            m.block(c[0], y+.7, c[1], n+.12, .1, .42, PLINTH_D, yaw=yaw)
            for _ in range(5):
                x, z = c[0]+rng.uniform(-.5, .5)*n, c[1]+rng.uniform(-.1, .1)
                m.ball((x, y+.86, z), (0, 1, 0), .13, .16, .16, rng.choice(((240, 190, 30), (236, 170, 24), (76, 118, 54))), st=3, sl=6)
    for s in -1, 1:                                          # little thujas under the windows
        for k in range(7):
            x, _, z = front.at(C+s*(13.4+k*2.05), 0, 2.3)
            y, h = core.ground(x, z)-m.base-m.y, rng.uniform(1.3, 1.9)
            m.turned(x, z, [(.3, y), (.46, y+.3), (.4, y+h*.5), (.2, y+h*.8), (.02, y+h)], (58, 92, 52), n=8, cap_bot=False, cap_top=False)
    # ---- the horseman and the tall flag on the lawn towards the street
    (x, z), yaw = (421., 461.), .35
    y = core.ground(x, z)-m.base-m.y
    m.block(x, y-.3, z, 5.2, .5, 2.8, PLINTH, yaw=yaw)
    m.block(x, y+.2, z, 4.4, 2.6, 2., (212, 176, 140), yaw=yaw)
    m.block(x, y+2.8, z, 4.7, .22, 2.3, (212, 176, 140), yaw=yaw)
    m.block(x, y+.7, z, 3.6, 1.4, 2.08, BRONZE, yaw=yaw, mat=1)
    add_equestrian_statue(m, x-m.cx, y+3.02+m.y, z-m.cz, yaw, scale=1.1, rearing=False, col=(74, 72, 62), col2=(62, 60, 52))
    x, z = 424., 466.5
    y = core.ground(x, z)-m.base-m.y
    m.turned(x, z, [(.5, y-.3), (.5, y+.3), (.2, y+.35)], BAND, n=14, cap_bot=False)
    m.pipe((x, y, z), (x, y+20., z), .16, .08, POLE, n=10, mat=1)
    m.flag(x, y+19.8+m.y, z, 2.6)
    yard = sh.Polygon([np.array(front.at(u, 0, d))[[0, 2]] for u, d in ((C-7.4, 10.2), (C+7.4, 10.2), (C+11, 15.), (C-11, 15.))])
    streets = sh.union_all([sh.LineString(r["pts"]).buffer(r["w"]/2) for r in core.W.roads if yard.distance(sh.LineString(r["pts"])) < 9])
    core.floor(m, yard-streets, COBBLE)
    m.write("osm_28214683_Assembly_of_the_Republic_of_", "Собрание", noSkirt=True)


if __name__ == "__main__":
    core.BUILD = {"parliament": parliament}
    core.main()
