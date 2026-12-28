"""The north bank opposite the square, modelled from photographs: the Ministry of Transport behind the Philip fountain, the house that closes its row,
the Dom Ibni Pajko, the hotel by the Stone Bridge and the long hotel beside the museum.

    python tools/centar_north.py [ministry chamber link pajko bridge long] [--world data/cache/world]
"""
import math
import random
import sys

import numpy as np
import shapely as sh

import centar_core as core
from centar_core import dentils, model, roof
from centar_facade import ROOT
from centar_monuments import seated_mother
from centar_river import statue
from centar_south import line, wall

STONE, SHADE, SLATE = (236, 233, 224), (214, 210, 200), (62, 64, 68)
YELLOW, BRICK, TILE = (232, 206, 142), (168, 78, 54), (168, 78, 56)
PANEL, RIB, GILT = (220, 220, 216), (160, 164, 168), (206, 168, 84)
SANDY, BROWN, METAL = (198, 180, 152), (128, 112, 98), (150, 158, 160)
DARK, GLASS, SKY, WHITE, BRONZE = (52, 48, 46), (44, 56, 70), (76, 112, 146), (236, 236, 232), (92, 68, 42)
MAROON, OCHRE, GREY = (112, 26, 30), (216, 178, 116), (128, 126, 122)


def shape(m, tolerance=.45):
    """The outline without the small bends of its curved sides."""
    return [tuple(p) for p in list(sh.Polygon(m.ring).simplify(tolerance).exterior.coords)[:-1]]


def sides(m, q):
    return [wall(m, a, b) for a, b in zip(q, q[1:]+q[:1])]


def rows(w, floors, size, pitch, col, v0, v1, u0=0., u1=None, frame=WHITE, cols=2, blinds=0., cool=0., seed=1):
    """A plain wall with a grid of windows, some with a blind down and some with a cooling unit under them."""
    u1 = w.L if u1 is None else u1
    rng = random.Random(seed)
    n = int((u1-u0-.5)//pitch) if u1-u0 > size[0]+.6 else 0
    n = max(n, 1) if u1-u0 > size[0]+.6 else 0
    holes = [(u0+(u1-u0)*(k+.5)/n, v, *size, False) for v in floors for k in range(n)]
    w.wall(v0, v1, holes, col, u0=u0, u1=u1, depth=.22)
    for h in holes:
        w.window(h, .22, cols=cols, rows=(), frame=frame, glass=GLASS)
        w.bar(h[0]-h[2]/2-.08, h[0]+h[2]/2+.08, h[1]-.1, h[1], 0, .1, SHADE)
        if rng.random() < blinds:
            drop = h[3]*rng.choice((.35, .6, 1.))
            w.bar(h[0]-h[2]/2, h[0]+h[2]/2, h[1]+h[3]-drop, h[1]+h[3], -.16, -.08, (222, 222, 216))
        if rng.random() < cool:
            w.bar(h[0]-.4, h[0]+.4, h[1]-.85, h[1]-.25, .05, .35, (206, 206, 200))


def recess(m, q, low, top, depth, glass=GLASS, pier=(150, 148, 144)):
    """An open ground floor: glass set back behind the outline under the soffit; gives the outline of what stays solid."""
    core_ = sh.Polygon(q).buffer(-depth, join_style="mitre")
    c = [tuple(p) for p in list(core_.exterior.coords)[:-1]]
    for w in sides(m, c):
        n = max(1, round(w.L/2.2))
        for k in range(n):
            u0, u1 = w.L*k/n, w.L*(k+1)/n
            w.quad(u0+.08, u1-.08, low+.35, top-.5, 0, glass, mat=2, light=m.pane())
            w.bar(u0-.08, u0+.08, low, top, -.05, .12, DARK, ends=False)
        w.bar(0, w.L, low, low+.35, -.05, .08, pier)
        w.bar(0, w.L, top-.5, top, -.05, .08, pier)
    a = [(x-m.cx, z-m.cz) for x, z in q]
    m.prism(a, top+m.y-.02, top+m.y+.12, SHADE, top=False)
    return c


def pillars(m, q, low, top, r, inset, pitch, col, only=None):
    """Round columns under the edge of the upper floors."""
    for i, w in enumerate(sides(m, q)):
        if only is not None and i not in only:
            continue
        n = max(1, round((w.L-2*inset)/pitch))
        for k in range(n+1):
            x, _, z = w.at(inset+(w.L-2*inset)*k/n, 0, -inset)
            m.turned(x, z, [(r, low), (r, top)], col, n=14, cap_bot=False, cap_top=False)


# ---------------------------------------------------------------- Ministry of Transport

def ministry():
    m, low = model(176168730)
    q, rng = m.ring, random.Random(12)
    f = wall(m, q[0], q[1])
    n, G, F, S, C, T = 11, 4.4, 5.15, 10.3, 14.9, 18.4          # bays; arcade, first floor, second floor, cornice, roof
    s = f.L/n
    porch = {1, 4, 5, 6, 9}                                      # these bays stand forward between columns
    for k in range(n):
        c = s*(k+.5)
        g = (c, low+.02, s-1.2, G-.55-low, True)
        f.wall(low, G+.3, [g], STONE, u0=c-s/2, u1=c+s/2, depth=1.1)
        f.window(g, 1.1, cols=3, rows=(.6,), frame=DARK, glass=GLASS)
        f.archivolt(g, STONE, .26, .07)
        a = (c, F+.15, s-1.55, 4.1, True)
        f.wall(G+.3, S, [a], STONE, u0=c-s/2, u1=c+s/2, depth=.35)
        f.window(a, .35, cols=3, rows=(.35, .68), frame=DARK, glass=SKY)
        f.archivolt(a, SHADE, .26, .09)
        b = (c, S+.55, s-2.1, 3.3, False)
        f.wall(S, C, [b], STONE, u0=c-s/2, u1=c+s/2, depth=.3)
        f.window(b, .3, cols=2, rows=(.25, .5, .75), frame=DARK, glass=SKY)
        for x in -1, 1:                                          # flat strips beside the tall windows
            f.bar(c+x*(s/2-.62)-.2, c+x*(s/2-.62)+.2, S+.35, C-.25, 0, .1, STONE)
        d = .95 if k in porch else .2
        f.bar(c-s/2, c+s/2, F-.45, F-.1, 0, d+.12, STONE)
        line(f, c-s/2+.45, c+s/2-.45, F-.1, .95, d-.18, d, STONE, .3)
        for x in -1, 1:
            f.bar(c+x*(s/2-.22)-.22, c+x*(s/2-.22)+.22, F-.1, F+.88, 0, d+.02, STONE)
        if k in porch:
            f.bar(c-s/2-.3, c+s/2+.3, S-.62, S-.2, 0, 1.15, STONE)
            f.bar(c-s/2-.42, c+s/2+.42, S-.2, S+.04, 0, 1.3, STONE)
        # attic window in the black roof behind the balustrade
        line(f, c-1.05, c+1.05, C+.75, .8, -.12, .06, STONE, .3)
        f.bar(c-1.05, c+1.05, C+.75, C+2.35, -2.2, -.55, STONE)
        w = (c, C+.95, 1.5, 1.25, False)
        f.bar(c-.75, c+.75, C+.95, C+2.2, -.55, -.52, SKY, mat=2, light=m.pane())
        f.bar(c-.03, c+.03, C+.95, C+2.2, -.52, -.48, DARK)
        f.bar(c-.75, c+.75, C+1.55, C+1.61, -.52, -.48, DARK)
        f.prism([(c-1.3+2.6*i/10, C+2.35+.5*math.sin(math.pi*i/10)) for i in range(11)], -2.2, -.35, STONE)
    ends = sorted({k+e for k in porch for e in (0, 1)})
    for k in ends:
        u = s*k
        f.prism([(u-.2, F-.45), (u-.2, F-1.7), (u+.2, F-1.7), (u+.2, F-.45)], 0, .3, STONE)
        f.bar(u-.2, u+.2, F-1.1, F-.45, .3, .85, STONE)          # brackets
        f.column(u, F+.88, S-.62-F-.88, .21, STONE, d=.68, n=12)
        x, _, z = f.at(u, 0, .7)
        o = f.normal(u)
        yaw = math.atan2(o[1], o[0])
        if k in (1, 2, 9, 10):
            m.block(x, S+.04, z, .7, .55, .7, BRONZE, yaw=yaw)
            seated_mother(m, x, S+.5, z, yaw, k=.95)
        else:
            statue(m, x, S+.04, z, yaw, BRONZE, rng, h=2.15)
    f.cornice(S-.2, [(.2, .16), (.16, .3)], STONE)
    f.cornice(C-.2, [(.2, .15), (.2, .38), (.18, .55)], STONE)
    f.bar(0, f.L, C+.18, C+.75, -.3, .08, STONE)
    dentils(f, 0, f.L, C-.12, .16, .3, STONE, .45, .2)
    o, up = f.n, .35                                             # the black roof behind it
    m.face([f.at(0, C+.7, -.3), f.at(f.L, C+.7, -.3), f.at(f.L, T, -2.2), f.at(0, T, -2.2)], SLATE, (o[0], up, o[1]))
    for u in np.arange(.3, f.L, .6):
        m.pipe(f.at(u, C+.72, -.28), f.at(u, T, -2.18), .03, .03, (48, 50, 54), n=4)
    for i in range(1, 6):                                        # sides and back
        w = wall(m, q[i], q[(i+1) % 6])
        if i in (1, 5):
            a, z = (0, 2.2) if i == 1 else (w.L, w.L-2.2)
            w.wall(low, C+.7, [], SHADE)
            w.quad(min(z, w.L-a), max(z, w.L-a), C+.7, T, 0, SLATE)
            P = [w.at(a, C+.7, 0), w.at(z, C+.7, 0), w.at(z, T, 0)]
            m.face(P, SLATE, (w.n[0], 0, w.n[1]))
        else:
            rows(w, (1., 5., 8.4, 11.8), (1.5, 1.6), 3.4, SHADE, low, T, seed=i, blinds=.3, cool=.15)
    top = sh.Polygon(q)-sh.Polygon([f.at(-1, 0, 3)[::2], f.at(f.L+1, 0, 3)[::2], f.at(f.L+1, 0, -2.2)[::2], f.at(-1, 0, -2.2)[::2]])
    roof(m, [tuple(p) for p in sh.orient_polygons(top).exterior.coords[:-1]], T, SLATE)
    m.write("osm_176168730_Ministry_of_transport", "Министерство за транспорт и врски", noSkirt=True)


def chamber():
    """The lower house at the end of the row: concrete fins in front of the windows, a tall white screen on the roof."""
    m, low = model(176168736)
    q = m.ring
    H, G = 11.6, 3.3
    for i, w in enumerate(sides(m, q)):
        if i < len(q)-1 and w.L < 8 and i not in (0,):
            rows(w, (.9, 4.4, 7.7), (1.4, 1.5), 3., SANDY, low, H, seed=i)
            continue
        w.wall(low, G, [(w.L*(k+.5)/3, low+.02, w.L/3-.8, G-.5-low, False) for k in range(3)], (92, 88, 84), depth=.4)
        for k in range(3):
            w.window((w.L*(k+.5)/3, low+.02, w.L/3-.8, G-.5-low, False), .4, cols=2, rows=(.75,), frame=DARK, glass=GLASS)
        for v in G, G+2.75, G+5.5:
            n = max(1, round(w.L/2.4))
            hs = [(w.L*(k+.5)/n, v+.8, w.L/n-.5, 1.6, False) for k in range(n)]
            w.wall(v, v+2.75, hs, SANDY, depth=.3)
            for h in hs:
                w.window(h, .3, cols=2, rows=(), frame=DARK, glass=GLASS)
            for y in v+.7, v+1.55, v+2.45:
                w.bar(0, w.L, y, y+.13, .3, .5, YELLOW)
            for u in np.arange(.1, w.L, 1.2):
                w.bar(u-.07, u+.07, v+.4, v+2.75, 0, .5, YELLOW, ends=False)
            w.bar(0, w.L, v, v+.3, 0, .55, SANDY)
        w.bar(0, w.L, H-.05, H+.4, -.3, .2, SHADE)
    roof(m, q, H, GREY)
    w = wall(m, q[-1], q[0]) if np.hypot(*np.subtract(q[0], q[-1])) > 6 else wall(m, q[7], q[0])
    w.bar(.3, w.L-.3, H+.4, H+4.2, -.6, -.3, WHITE)
    m.write("osm_176168736_Centar", "Згради до Даут-пашин амам", noSkirt=True)


def link():
    """Ochre house between the ministry and the Dom Ibni Pajko: two floors of white balcony bands, plain rows above, a dark penthouse."""
    m, low = model(176168734)
    q = m.ring
    G, H = 4.2, 16.3
    front = wall(m, q[0], q[1])
    for i, w in enumerate(sides(m, q)):
        if i:
            w.wall(low, H, [], OCHRE)
            continue
        n = 7
        hs = [(w.L*(k+.5)/n, low+.02, w.L/n-.5, G-.7-low, False) for k in range(n)]
        w.wall(low, G, hs, (96, 92, 88), depth=.8)
        for h in hs:
            w.window(h, .8, cols=2, rows=(.75,), frame=DARK, glass=GLASS)
        for v in G, G+3.:
            n = 6
            hs = [(w.L*(k+.5)/n, v+.15, w.L/n-1., 2.3, False) for k in range(n)]
            w.wall(v, v+3., hs, OCHRE, depth=.25)
            for h in hs:
                w.window(h, .25, cols=3, rows=(), frame=WHITE, glass=GLASS)
            w.bar(.3, w.L-.3, v-.1, v+.1, 0, 1.25, SHADE)
            w.bar(.3, w.L-.3, v+.1, v+1.05, 1.13, 1.25, (226, 226, 220))
            for u in (.3, w.L/3, w.L*2/3, w.L-.42):
                w.bar(u, u+.12, v+.1, v+2.9, 0, 1.25, SHADE)
        rows(w, (G+6.9, G+9.8), (1.7, 1.45), 2.9, OCHRE, G+6., H, blinds=.4, cool=.25, seed=4, cols=3)
        w.cornice(H-.1, [(.14, .2), (.14, .35)], SHADE)
    roof(m, q, H, GREY)
    c = [tuple(p) for p in list(sh.Polygon(q).buffer(-2., join_style="mitre").exterior.coords)[:-1]]
    for w in sides(m, c):
        rows(w, (H+.5,), (2., 1.5), 2.6, (92, 76, 66), H, H+2.6, frame=DARK)
    b = [tuple(p) for p in list(sh.Polygon(q).buffer(-1.2, join_style="mitre").exterior.coords)[:-1]]
    m.prism([(x-m.cx, z-m.cz) for x, z in b], H+2.6+m.y, H+2.85+m.y, SLATE)
    m.write("osm_176168734_Centar", "Згради до Министерство за транспорт", noSkirt=True)


def pajko():
    m, low = model(176168739)
    q = shape(m, .3)
    G, S, n = 4.3, 3.05, 4
    H = G+S*n+.7                                                 # room for the name over the top windows
    c = recess(m, q, low, G, 2.4)
    pillars(m, q, low, G, .3, .6, 5.2, (132, 52, 44))
    W = sides(m, q)
    west = [w for w in W if w.n[0] < -.75 and w.n[1] > -.3]                     # the long bent front to the bridge
    y = [G+.95+S*k for k in range(n)]
    for i, w in enumerate(W):
        w.bar(0, w.L, G-.1, G+.12, -.05, .06, SHADE)
        if w in west:
            rows(w, y, (1.3, 1.6), 2.05, YELLOW, G, H, blinds=.55, cool=.12, seed=i)
            v0, v1 = H-S-.35, H-.1                              # brick-red frame with fins round the top floor
            w.bar(0, w.L, v0, v0+.3, 0, .42, BRICK)
            w.bar(0, w.L, v1-.25, v1, 0, .42, BRICK)
            k = max(1, int((w.L-.5)//2.05))
            for j in range(k+1):
                u = min(max(w.L*j/k, .12), w.L-.12)
                w.bar(u-.12, u+.12, v0, v1, 0, .4, BRICK)
        elif w.L > 6:
            rows(w, y, (1.15, 1.6), 2.6, YELLOW, G, H, blinds=.45, cool=.12, seed=i)
        else:
            w.wall(G, H, [], YELLOW)
    # the letters run over the whole bent front, two above every other window
    order = sorted(west, key=lambda w: min(w.at(0, 0)[2], w.at(w.L, 0)[2]))
    run = sum(w.L for w in order)
    text = "ДОМИБНИПАЈКО"
    for k, ch in enumerate(text):
        d = run*(k+.5)/len(text)
        for w in order:
            if d <= w.L:
                u = d if w.at(0, 0)[2] < w.at(w.L, 0)[2] else w.L-d
                w.text(ch, u, H-1.05, .58, 0, .08, BRICK)
                break
            d -= w.L
    p = sh.Polygon(q).buffer(.75, join_style="mitre")            # low hipped tile roof with wide eaves
    ring = [tuple(v) for v in list(sh.orient_polygons(p).exterior.coords)[:-1]]
    m.prism([(a-m.cx, b-m.cz) for a, b in ring], H+m.y, H+m.y+.18, (150, 92, 70))
    ridge = sh.Polygon(q).buffer(-3.6)
    ridge = max(sh.get_parts(ridge).tolist(), key=lambda g: g.area) if not ridge.is_empty else sh.Point(m.cx, m.cz).buffer(.5)
    d = 4.35
    for a, b in zip(ring, ring[1:]+ring[:1]):
        inner = [sh.shortest_line(ridge, sh.Point(v)).coords[0] for v in (a, b)]
        P = [(a[0], H+.18, a[1]), (b[0], H+.18, b[1]), (inner[1][0], H+1.9, inner[1][1]), (inner[0][0], H+1.9, inner[0][1])]
        o = np.subtract(((a[0]+b[0])/2, (a[1]+b[1])/2), (m.cx, m.cz))
        for t in ((0, 1, 2), (0, 2, 3)):
            m.face([P[k] for k in t], TILE, (o[0]/d, 3., o[1]/d))
    roof(m, [tuple(v) for v in list(sh.orient_polygons(ridge).exterior.coords)[:-1]], H+1.9, TILE)
    m.write("osm_176168739_Centar", "Дом Ибни Пајко", noSkirt=True, walls=[[round(v, 2) for v in p] for p in c])


def bridge():
    """Hotel by the Stone Bridge: white panels between grey ribs with gilt capitals, a slanted glass attic, a wine-red terrace roof."""
    m, low = model(32854672)
    q = shape(m, .3)
    G, S, n = 4.6, 3.05, 5
    H = G+S*n
    for i, w in enumerate(sides(m, q)):
        front = w.n[0] < -.35
        k = max(1, round(w.L/3.3)) if w.L > 2.6 else 0
        if k:
            wide = min(2.1, w.L/k-.9)
            hs = [(w.L*(j+.5)/k, G+.9+S*f, wide, 1.55, False) for j in range(k) for f in range(n)]
            ground = [(w.L*(j+.5)/k, low+.05, wide+.3, G-1.1-low, False) for j in range(k)]
        else:
            hs, ground = [], []
        w.wall(low, G, ground, (150, 112, 74) if front else SHADE, depth=.3)
        for h in ground:
            w.window(h, .3, cols=2, rows=(.75,), frame=DARK, glass=GLASS)
        w.wall(G, H, hs, PANEL, depth=.25)
        for h in hs:
            w.window(h, .25, cols=2, rows=(), frame=(70, 74, 80), glass=SKY)
        for f in range(1, n):
            w.bar(0, w.L, G+S*f, G+S*f+.05, 0, .03, SHADE, ends=False)
        for j in range(k+1) if front and k else ():
            u = min(max(w.L*j/k, .3), w.L-.3)
            w.bar(u-.28, u+.28, G, H-.55, 0, .16, RIB)
            w.bar(u-.36, u+.36, H-.55, H-.1, 0, .24, GILT)
        w.cornice(H-.1, [(.2, .3), (.14, .5)], GILT if front else SHADE)
        if front:
            dentils(w, 0, w.L, H-.3, .2, .3, GILT, .5, .24)
    top = [tuple(p) for p in list(sh.Polygon(q).buffer(-1.7, join_style="mitre").exterior.coords)[:-1]]
    T = H+3.
    if len(top) == len(q):                                       # the glass attic leans inwards from the cornice to its roof
        near = lambda p: min(top, key=lambda v: math.hypot(v[0]-p[0], v[1]-p[1]))
        for a, b in zip(q, q[1:]+q[:1]):
            A, B = near(a), near(b)
            w = wall(m, a, b)
            P = [(a[0], H+.24, a[1]), (b[0], H+.24, b[1]), (B[0], T, B[1]), (A[0], T, A[1])]
            m.face(P, SKY, (w.n[0], .5, w.n[1]), mat=2, light=m.pane())
            for j in range(max(1, round(w.L/1.5))+1):
                t = min(1., j/max(1, round(w.L/1.5)))
                e, f = (np.array(P[0])*(1-t)+np.array(P[1])*t), (np.array(P[3])*(1-t)+np.array(P[2])*t)
                m.pipe(e, f, .05, .05, (206, 208, 210), n=4)
    m.prism([(a-m.cx, b-m.cz) for a, b in top], T+m.y-.05, T+m.y+.15, (196, 198, 200))
    roof(m, q, H+.24, GREY)
    # the terrace: wine-red cloth on thin brass posts in front of the two street fronts
    strip = [w for w in sides(m, q) if w.n[0] < -.35 and w.L > 4]
    for w in strip:
        k = max(1, round(w.L/2.6))
        for j in range(k):
            u0, u1 = w.L*j/k, w.L*(j+1)/k
            P = [w.at(u0, 4.1, .05), w.at(u1, 4.1, .05), w.at(u1, 3.3, 3.4), w.at(u0, 3.3, 3.4)]
            for up in 1, -1:
                m.face(P, MAROON, (0, up, 0))
            w.quad(u0, u1, 2.75, 3.3, 3.4, MAROON)
        for j in range(k+1):
            x, _, z = w.at(min(max(w.L*j/k, .15), w.L-.15), 0, 3.3)
            m.turned(x, z, [(.06, low), (.06, 3.35)], GILT, n=8, cap_bot=False, cap_top=False)
    m.write("osm_32854672_Hotel_Stone_Bridge", "Хотел кај Камениот мост", noSkirt=True)


def long():
    """The long hotel: an open ground floor, a low sandstone head, a brown bend with four ribbon rows, a sloping metal roof over the top floor."""
    m, low = model(176168735)
    q = shape(m, .35)
    G, S = 4.4, 3.15
    H, T = G+4*S, G+5*S-.4
    c = recess(m, q, low, G, 2.2)
    pillars(m, q, low, G, .34, .7, 5.5, (176, 172, 164))
    y = [G+.95+S*k for k in range(4)]
    head = [w for w in sides(m, q) if w.at(w.L/2, 0)[0] < 542 and w.at(w.L/2, 0)[2] < 14]
    for i, w in enumerate(sides(m, q)):
        if any(abs(w.a-h.a).max() < .01 for h in head):
            rows(w, y[:3], (1.7, 1.5), 2.9, SANDY, G, G+3*S, frame=WHITE, cool=.4, seed=i)
            w.wall(G+3*S, H, [], SANDY)
            for u in np.arange(.3, w.L, 2.4):                    # stone frame of the roof garden
                w.bar(u-.15, u+.15, H, H+1.3, -.3, .05, BRICK)
            w.bar(0, w.L, H+1.05, H+1.3, -.3, .05, BRICK)
            continue
        rows(w, y, (1.7, 1.5), 2.05, BROWN, G, H, frame=DARK, blinds=.2, cool=.18, seed=i)
    top = sh.Polygon(q).buffer(-.7, join_style="mitre")
    t = [tuple(p) for p in list(top.exterior.coords)[:-1]]
    for w in sides(m, t):                                        # glass band of the top floor under the metal roof
        n = max(1, round(w.L/1.6))
        for k in range(n):
            w.quad(w.L*k/n+.05, w.L*(k+1)/n-.05, H, T, 0, GLASS, mat=2, light=m.pane())
            w.bar(w.L*k/n-.05, w.L*k/n+.05, H, T, 0, .06, DARK, ends=False)
    eave = sh.Polygon(q).buffer(.5, join_style="mitre")
    e = [tuple(p) for p in list(sh.orient_polygons(eave).exterior.coords)[:-1]]
    m.prism([(a-m.cx, b-m.cz) for a, b in e], T+m.y, T+m.y+.25, (112, 116, 118))
    for k in range(4):                                           # four shallow metal courses
        r = eave.buffer(-1.1*(k+1), join_style="mitre")
        for g in sh.get_parts(r).tolist():
            if g.area > 4:
                m.prism([(a-m.cx, b-m.cz) for a, b in list(sh.orient_polygons(g).exterior.coords)[:-1]], T+m.y+.25+.42*k, T+m.y+.25+.42*(k+1), METAL if k % 2 else (166, 172, 174), bottom=False)
    roof(m, q, H, GREY)
    # white porch in front of the entrance
    w = next(v for v in sides(m, q) if v.L > 7 and v.n[0] < -.6 and v.at(v.L/2, 0)[2] > 14)
    u = w.L*.45
    for a in u-3.1, u, u+3.1:
        for d in 1.2, 3.6:
            w.bar(a-.2, a+.2, low, 3.4, d-.2, d+.2, WHITE)
    w.bar(u-3.6, u+3.6, 3.4, 4., .2, 4., WHITE)
    w.bar(u-3.8, u+3.8, 4., 4.2, .1, 4.2, WHITE)
    m.write("osm_176168735_Centar", "Хотел на Кеј Димитар Влахов", noSkirt=True, walls=[[round(v, 2) for v in p] for p in c])


BUILD = {"ministry": ministry, "chamber": chamber, "link": link, "pajko": pajko, "bridge": bridge, "long": long}


def main():
    import os
    os.environ["SK242_ULTRA_BLD"] = "0"
    args, path = sys.argv[1:], str(ROOT/"data"/"cache"/"world")
    if "--world" in args:
        k = args.index("--world")
        path = args[k+1]
        del args[k:k+2]
    import world
    core.W = world.World(path)
    for name in args or BUILD:
        BUILD[name]()


if __name__ == "__main__":
    main()
