"""Larger buildings between Centar and Aerodrom that stand on map data only: institutes, offices, schools, parking house, halls, church,
building sites, filling station. The map gives outline and use, the facades are composed after Skopje buildings of the same kind and time.

    python tools/centar_quarter.py [name ...] [--world data/cache/world]
"""
import json
import math
import random

import numpy as np
import shapely as sh

import centar_bazaar as bazaar
import centar_river as river
from centar_buildings import ROOT, ring
from centar_facade import Building, Wall
from centar_gtc import Signs, plate
from centar_sector import BRICK, BRICK_D, GRAVEL, bricks, sheet, steps
from centar_stack import STEEL, Frame, cooler, edges, lid, mast, panes, parapet, plant, rails, seams, stack

WHITE, PALE, GREY, DARK, CONC, CONC_D = (228, 226, 218), (206, 202, 190), (156, 156, 152), (74, 78, 84), (172, 166, 154), (138, 132, 122)
GLASS, BLUE, TIMBER, TIMBER_D, RUST = (74, 94, 108), (58, 90, 122), (126, 88, 50), (98, 66, 36), (150, 74, 50)


def rings(rel):
    """Outline and courtyards of a building mapped as a relation."""
    import geo
    e = next(e for e in json.loads((ROOT / "data/osm/buildings.json").read_text(encoding="utf-8"))["elements"] if e["id"] == rel)
    R = [[geo.project(p["lat"], p["lon"]) for p in g["geometry"]] for role in ("outer", "inner") for g in e["members"] if g.get("role") == role]
    R = [r[:-1] if r[0] == r[-1] else r for r in R]
    return R[0], R[1:]


def turn(w):
    return math.atan2(w.t[1], w.t[0])


def joined(ways):
    return sh.union_all([sh.Polygon(ring(w)) for w in ways]).buffer(.35) if ways else sh.Polygon()


def facade(wall, style, near=sh.Polygon(), base=(120, 116, 108), frame=DARK, second=GREY, glass=GLASS, bay=3.6, name=None, shop=False, cool=.12):
    """Skin for an office floor. style: ribbon, piers, grid, holes, curtain; the ground floor gets a plinth."""
    def skin(w, u0, u1, v, F, k, c):
        rng, L, lo = c["rng"], u1-u0, v-(1.2 if c["low"] and k == 0 else 0)
        p = w.at((u0+u1)/2, 0, .6)
        if near.contains(sh.Point(p[0], p[2])):
            return w.quad(u0, u1, lo, v+F, 0, CONC_D)
        if L < 1.5:
            return w.quad(u0, u1, lo, v+F, 0, wall)
        n = max(1, round(L/bay))
        st = "glazed" if k == 0 and shop and L > 5 else style
        if k == 0:
            w.bar(u0, u1, -1.2, .45, -.05, .07, base, ends=False)
            lo = .45
        if st == "holes":
            H = [(u0+L*(i+.5)/n+s, v+.95, 1.15, F-1.65, False) for i in range(n) for s in ((-.8, .8) if bay > 3 else (0,))]
            w.wall(lo, v+F, H, wall, u0, u1, depth=.22, reveal=second)
            for h in H:
                w.window(h, .2, cols=2, rows=(.68,), frame=frame)
                w.bar(h[0]-.66, h[0]+.66, h[1]-.08, h[1], 0, .12, second)
                if rng.random() < cool:
                    cooler(w, h[0], h[1]-.75)
            w.bar(u0, u1, v+F-.14, v+F+.06, 0, .08, second, ends=False)
            return
        if st == "glazed":
            panes(w, u0+.2, u1-.2, lo, v+F-.55, -.35, 1.5, frame, glass=glass, rows=(.72,), open_=rng)
            w.bar(u0, u1, v+F-.55, v+F, -.3, .12, second, ends=True)
            for i in range(n+1):
                u = min(max(u0+L*i/n, u0+.22), u1-.22)
                w.bar(u-.22, u+.22, -1.2, v+F-.55, -.35, .05, wall)
            return
        if st == "curtain":
            w.quad(u0, u1, v, v+.7, .0, second, mat=1)
            panes(w, u0, u1, v+.7, v+F, 0, 1.3, frame, glass=glass, rows=(.75,), open_=rng)
            for u in np.linspace(u0, u1, max(2, round(L/1.3))+1):
                w.bar(max(u0, u-.03), min(u1, u+.03), v, v+F, .0, .16, frame, ends=False)
            if k == 0:
                w.quad(u0, u1, -1.2, v, 0, second)
            return
        sill, head = v+1., v+F-.6
        w.quad(u0, u1, lo, sill, 0, second if st == "piers" else wall)
        w.quad(u0, u1, head, v+F, 0, wall)
        seams(w, u0, u1, head, .6, tuple(int(x*.86) for x in wall), 2.4, 1)
        for i in range(n):
            a, b = u0+L*i/n, u0+L*(i+1)/n
            s = .3 if st != "ribbon" else .0
            panes(w, a+s, b-s, sill, head, -.24, 1.2, frame, glass=glass, rows=(.7,), open_=rng)
            w.m.face([w.at(a, sill, 0), w.at(b, sill, 0), w.at(b, sill, -.24), w.at(a, sill, -.24)], second, (0, 1, 0))
            w.m.face([w.at(a, head, 0), w.at(b, head, 0), w.at(b, head, -.24), w.at(a, head, -.24)], second, (0, -1, 0))
            if rng.random() < cool*2:
                cooler(w, (a+b)/2, v+.16)
        w.bar(u0, u1, sill-.07, sill, 0, .09, second, ends=False)
        for i in range(n+1) if st != "ribbon" else ():
            u = min(max(u0+L*i/n, u0+.3), u1-.3)
            w.bar(u-.3, u+.3, lo, v+F, -.24, .26 if st == "piers" else .1, wall)
        if st == "grid":
            w.bar(u0, u1, v+F-.3, v+F+.05, 0, .14, wall, ends=True)
    return skin


def roof(m, p, y, rng, wall, n=None, h=.75, tip=STEEL):
    for g in sh.get_parts(p):
        if g.area < 6:
            continue
        parapet(m, g, y, h, wall)
        for a, b, o in edges(g):
            w = Wall(m, a, b, out=o)
            w.bar(-.03, w.L+.03, y+h, y+h+.05, -.3, .06, tip, mat=1)
            for u in np.arange(3, w.L-2, 9.):               # rain pipes
                w.bar(u-.05, u+.05, -.6, y, .28, .38, tip, ends=True, mat=1)
        plant(m, g.buffer(-1.), y, rng, n if n is not None else max(3, int(g.area/60)), wall)


def entrance(m, site, at, text=None, wide=5., col=WHITE, ink=(44, 54, 74), canopy=True, flag=True, near=sh.Polygon()):
    """Door with its canopy, steps, ramp and flag on the wall nearest to the point `at`."""
    a, b, o = min(edges(site), key=lambda e: sh.LineString(e[:2]).distance(sh.Point(at)))
    w = Wall(m, a, b, out=o)
    c = float(np.clip(np.subtract(at, a) @ w.t, wide/2+.4, max(wide/2+.5, w.L-wide/2-.4)))
    w.bar(c-wide/2, c+wide/2, .3, 3.25, 0, .34, DARK)
    panes(w, c-wide/2+.15, c+wide/2-.15, .36, 3.1, .36, .95, STEEL, glass=(84, 106, 116), rows=(.78,))
    w.bar(c-.95, c-.9, 1.2, 1.9, .42, .5, STEEL, mat=1)
    w.bar(c+.9, c+.95, 1.2, 1.9, .42, .5, STEEL, mat=1)
    w.bar(c-wide/2-.8, c+wide/2+.8, -1.2, .32, 0, 1.9, PALE)
    steps(w, c-wide/2-.8, c+wide/2+.8, 2, .16, .34, (176, 170, 158), d=1.9)
    for u in c-wide/2-.7, c+wide/2+.7:
        for d in .4, 1.8:
            w.bar(u-.03, u+.03, .3, 1.25, d-.03, d+.03, STEEL, mat=1)
        w.bar(u-.03, u+.03, 1.25, 1.31, .2, 1.9, STEEL, mat=1)
    if canopy:
        w.bar(c-wide/2-1., c+wide/2+1., 3.3, 3.85, 0, 2.5, col)
        w.bar(c-wide/2-.9, c+wide/2+.9, 3.2, 3.3, .1, 2.4, tuple(int(x*.8) for x in col))
        for u in c-wide/2-.7, c+wide/2+.7:
            w.bar(u-.11, u+.11, .3, 3.3, 2.1, 2.32, col)
        if text:
            w.text(text, c, 3.42, .3 if len(text)*.24 < wide+1.6 else (wide+1.6)/len(text)*1.25, 2.5, 2.54, ink, light=m.pane())
    if flag:
        p = w.at(c+wide/2+2.6, 0, 2.4)
        m.pipe((p[0], -1, p[2]), (p[0], 8.6, p[2]), .055, .04, (226, 226, 222), n=8, mat=1)
        m.solid(p[0], p[2], .2, -1, 8)
        m.flag(p[0], 8.4, p[2], turn(w))
    return w, c


class Open(Signs):
    """Roof that people walk under. The game has no house there, so the model stands by itself: built on y = 0, set on the ground at the end."""

    def __init__(self, q):
        super().__init__(*np.mean(q, 0))
        self.ring = [tuple(map(float, c)) for c in q]

    def write(self, name, title):
        y = float(np.mean([river.W.ground_y(*c) for c in self.ring]))
        self._pos = [[v+np.array((0, y, 0), np.float32) for v in b] for b in self._pos]
        self.solids = [[x, z, r, lo+y, hi+y] for x, z, r, lo, hi in self.solids]
        super().write(name, self.ring, title)


def canopy(way, name, h, col, posts=3.6, slab=.35, house=False):
    """Porch on thin columns that people walk through. house: the game has a closed house on this outline, which goes."""
    q = ring(way)
    m, p = (Building if house else Open)(q), sh.Polygon(q)
    plate(m, p, h, h+slab, col, edge=WHITE)
    lid(m, p, h-.01, PALE, -1)
    for a, b, o in edges(p):
        w = Wall(m, a, b, out=o)
        n = max(1, round(w.L/posts))
        w.bar(0, w.L, h+slab, h+slab+.12, -.2, .05, STEEL, mat=1)
        for i in range(n):
            x = w.at(.45+(w.L-.9)*i/n, 0, -.45)
            m.pipe((x[0], -.9, x[2]), (x[0], h, x[2]), .14, .14, CONC, n=10)
            m.solid(x[0], x[2], .2, -1, h)
    c = p.centroid
    for d in -2.4, 2.4:
        m.block(c.x+d, h-.08, c.y, .5, .07, .5, (236, 232, 214), light=m.pane())
    if house:
        m.base = float(np.mean([river.W.ground_y(*c) for c in q]))
        x, z = q[0]
        m.write(name, "Покриен влез", noSkirt=True, walls=[[x-.1, z-.1], [x+.1, z-.1], [x+.1, z+.1], [x-.1, z+.1]])
    else:
        m.write(name, "Покриен влез")


# ------------------------------------------------------------------------------------------ institutes
def history():
    (q, yards), rng = rings(6984036), random.Random(6)
    m = Building(q)
    site = sh.Polygon(q, yards)
    west = site.intersection(sh.box(1150, -70, 1208.8, -10))
    sk = facade(WHITE, "piers", second=CONC, frame=TIMBER_D, bay=3.2)
    lv = stack(m, [(west, 0, 2, sk, GRAVEL), (site.difference(west.buffer(.01)), 0, 1, facade(WHITE, "ribbon", second=CONC, frame=TIMBER_D), GRAVEL)], rng, [4., 3.7])
    roof(m, west, lv[2], rng, WHITE, 12)
    roof(m, site.difference(west.buffer(.01)), lv[1], rng, WHITE, 5)
    for g in sh.get_parts(west):
        for h in g.interiors:                               # garden in the atrium
            p = sh.Polygon(h)
            plate(m, p.buffer(-.8), -.6, .12, (86, 116, 62), edge=CONC)
            x, z = p.centroid.coords[0]
            m.turned(x, z, [(.18, 0), (.14, 2.2), (.1, 3.4)], (104, 84, 62), n=8)
            for _ in range(22):
                a, r = rng.uniform(0, math.tau), rng.uniform(0, 1.7)
                m.ball((x+r*math.cos(a), rng.uniform(3, 5.4), z+r*math.sin(a)), (0, 1, 0), .8, .6, .8, rng.choice(((74, 108, 54), (88, 124, 62))), st=5, sl=7)
    w, c = entrance(m, west, (1178.5, -26), None, 6.2, canopy=False, flag=False)
    w.text("ИНСТИТУТ ЗА НАЦИОНАЛНА ИСТОРИЈА", w.L/2, lv[2]+.12, .5, .05, .12, (70, 60, 50), light=m.pane())
    x = w.at(2., 0, 2.6)
    m.pipe((x[0], -1, x[2]), (x[0], 8.6, x[2]), .055, .04, (226, 226, 222), n=8, mat=1)
    m.flag(x[0], 8.4, x[2], turn(w))
    m.write("osm_6984036_History_Institute", "Институт за национална историја")
    canopy(1496318360, "osm_square_history_porch", 3.3, CONC)
    canopy(1496318375, "osm_square_academy_walk", 3.2, CONC)


def literature():
    q, rng = ring(35868192), random.Random(7)
    m = Building(q)
    site = sh.Polygon(q)
    lv = stack(m, [(site, 0, 3, facade(PALE, "grid", second=RUST, frame=WHITE, bay=3.4, cool=.2), GRAVEL)], rng, [3.9, 3.5, 3.5])
    roof(m, site, lv[3], rng, PALE, 10)
    w, c = entrance(m, site, (1309, -32), None, 5.6, canopy=False, flag=False)
    w.text("ИНСТИТУТ ЗА МАКЕДОНСКА ЛИТЕРАТУРА", w.L/2, lv[3]+.14, .46, .05, .12, (60, 60, 64), light=m.pane())
    m.write("osm_35868192_Literature_Institute", "Институт за македонска литература")
    canopy(1496318362, "osm_1496318362_Literature_Porch", 3.3, CONC, house=True)
    canopy(413079577, "osm_413079577_Sector", 3., CONC, house=True)


# ------------------------------------------------------------------------------------------ offices
def interior():
    q, rng = ring(35867986), random.Random(8)
    m = Building(q)
    site = sh.Polygon(q)
    dark = facade((66, 66, 70), "ribbon", second=(90, 88, 86), frame=(52, 54, 58), glass=(50, 64, 76))
    slab = site.intersection(sh.Polygon([(1355, 30), (1386.5, 30), (1387, 54.5), (1354, 55.5)]))
    lv = stack(m, [(site, 0, 2, dark, GRAVEL), (slab, 2, 6, facade(PALE, "grid", second=(112, 104, 96), frame=DARK, bay=3.1, cool=.2), GRAVEL)], rng, [4.1, 3.6]+[3.15]*4)
    roof(m, site.difference(slab.buffer(.02)), lv[2], rng, (66, 66, 70), 9)
    roof(m, slab, lv[6], rng, PALE, 9)
    w, c = entrance(m, site, (1364, 67), "УПРАВНИ РАБОТИ", 6, col=(66, 66, 70), ink=(236, 232, 220))
    for d in np.arange(-12, 13, 1.6):                        # queue rails and concrete bollards by the kerb
        p = w.at(c+d, 0, 5.2)
        if 0 < c+d < w.L:
            m.turned(p[0], p[2], [(.16, -.8), (.16, .7), (.1, .8)], CONC, n=10)
    mast(m, *np.insert(slab.centroid.coords[0], 1, lv[6]), 7.)
    m.write("osm_35867986_Interior_Ministry_Office", "МВР - Одделение за управни работи")


def police():
    q, rng = ring(175451794), random.Random(9)
    m = Building(q)
    site, near = sh.Polygon(q), joined([1537498903])
    lv = stack(m, [(site, 0, 3, facade(WHITE, "holes", near, base=(66, 84, 116), second=(150, 158, 172), frame=(238, 238, 234), cool=.2), GRAVEL)], rng, [3.8, 3.3, 3.3])
    roof(m, site, lv[3], rng, WHITE, 12)
    for a, b, o in edges(site):
        w = Wall(m, a, b, out=o)
        if w.L > 8:
            w.bar(0, w.L, lv[3]+.05, lv[3]+.5, .0, .07, (34, 68, 132), ends=False)
    w, c = entrance(m, site, (908, 805), "ПОЛИЦИЈА", 4.6, col=(34, 68, 132), ink=(244, 244, 240))
    x, z = np.mean([q[1], q[6]], axis=0)
    mast(m, float(x), lv[3], float(z), 9.)
    m.write("osm_175451794_Police_Station", "Полициска станица")


def clinic():
    (q, yards), rng = rings(6623259), random.Random(10)
    m = Building(q)
    site = sh.Polygon(q, yards)
    lv = stack(m, [(site, 0, 3, facade((222, 222, 214), "ribbon", second=(120, 160, 150), frame=WHITE, bay=3.4, cool=.25), GRAVEL)], rng, [3.9, 3.4, 3.4])
    roof(m, site, lv[3], rng, (222, 222, 214), 9)
    for g in site.interiors:
        plate(m, sh.Polygon(g).buffer(-.3), -.6, .06, (178, 172, 160))
    b = max(edges(site), key=lambda e: math.dist(e[0], e[1]))
    w, c = entrance(m, site, tuple(np.add(b[0], b[1])/2), "ПОЛИКЛИНИКА", 5.2, col=(222, 222, 214), ink=(30, 110, 96))
    w.bar(c-.35, c+.35, lv[2]+.9, lv[2]+2.9, .26, .36, (196, 40, 40), light=m.pane())
    w.bar(c-1, c+1, lv[2]+1.55, lv[2]+2.25, .26, .37, (196, 40, 40), light=m.pane())
    m.write("osm_6623259_Interior_Ministry_Polyclinic", "Поликлиника МВР")


def revenue():
    (q, yards), rng = rings(6623260), random.Random(11)
    m = Building(q)
    site = sh.Polygon(q, yards)
    lv = stack(m, [(site, 0, 6, facade((196, 184, 160), "piers", second=(104, 84, 68), frame=(70, 58, 50), glass=(82, 88, 88), bay=3.), GRAVEL)], rng, [4.3]+[3.3]*5)
    roof(m, site, lv[6], rng, (196, 184, 160), 10)
    for g in site.interiors:
        h = sh.Polygon(g)
        plate(m, h.buffer(.1), lv[1]-.3, lv[1], (110, 130, 140))
    w, c = entrance(m, site, (697, 893), "УПРАВА ЗА ЈАВНИ ПРИХОДИ", 7., col=(196, 184, 160))
    m.write("osm_6623260_Public_Revenue_Office", "Управа за јавни приходи")


def business():
    """Two blocks without a name on the map: glass house by the river and the commercial building between the slabs."""
    q, rng = ring(477918548), random.Random(12)
    m = Building(q)
    site = sh.Polygon(q)
    f = Frame(q[0], q[1])
    f.n = f.n if f.back(q[2])[1] > 0 else -f.n
    U, V = f.back(q[1])[0], f.back(q[2])[1]
    top, atrium = f.box(2.6, 2.6, U-2.6, V-2.6).intersection(site), f.box(U/2-6, V/2-5, U/2+6, V/2+5).intersection(site)
    lv = stack(m, [(site, 0, 1, facade((214, 210, 200), "ribbon", shop=True, second=TIMBER, glass=(66, 88, 100)), None),
                   (site.difference(atrium), 1, 4, facade((214, 210, 200), "grid", second=TIMBER, frame=DARK, bay=4.1), (190, 184, 170)),
                   (top.difference(atrium), 4, 5, facade(DARK, "curtain", second=(60, 64, 70), glass=(90, 112, 124)), GRAVEL)], rng, [4.6, 3.5, 3.5, 3.5, 3.6])
    for s in range(3):                                      # glass pyramids over the hall
        x, z = f(U/2-4+s*4, V/2)
        for i in range(4):
            a, b = [(x+2.*sx, lv[1]+.05, z+4.6*sz) for sx, sz in (((-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -1))[i], ((-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -1))[i+1])]
            m.face([a, b, (x, lv[1]+1.9, z)], (118, 146, 156), ((a[0]+b[0])/2-x, 1.2, (a[2]+b[2])/2-z), mat=2, light=m.pane())
    roof(m, top.difference(atrium), lv[5], rng, DARK, 10)
    rails(m, list(site.buffer(-.35, join_style="mitre").exterior.coords), lv[4]+.1, 1.05)
    parapet(m, site, lv[4], .15, (214, 210, 200))
    for k in range(14):                                     # roof garden in tubs
        u = rng.uniform(.9, U-1.5)
        x, z = f(u, rng.choice((1.2, V-1.2)))
        m.block(x, lv[4], z, 1.3, .5, .6, TIMBER, yaw=f.yaw)
        for s in -.35, 0, .35:
            m.ball((x+s*f.t[0], lv[4]+.75, z+s*f.t[1]), (0, 1, 0), .32, .36, .3, rng.choice(((70, 110, 54), (92, 128, 64))), st=4, sl=6)
    entrance(m, site, tuple(np.add(q[2], q[3])/2), None, 6., col=DARK, flag=False)
    m.write("osm_477918548_Riverside_Business_House", "Деловен дом")

    q, rng = ring(1115074049), random.Random(13)
    m = Building(q)
    site = sh.Polygon(q)
    f = Frame(q[0], q[1])
    f.n = f.n if f.back(q[5])[1] > 0 else -f.n
    U, V, v1, u1 = f.back(q[1])[0], f.back(q[5])[1], f.back(q[2])[1], f.back(q[3])[0]
    head = f.box(-.1, -.1, u1, V+.1).intersection(site)                  # higher part on the corner, shops in the long one
    lv = stack(m, [(site, 0, 1, facade((202, 200, 194), "ribbon", shop=True, second=(60, 66, 76), glass=(64, 84, 98)), (176, 172, 160)),
                   (f.box(u1, 2.4, U-2.4, v1-2.4).intersection(site), 1, 2, facade(DARK, "curtain", second=(70, 74, 82)), GRAVEL),
                   (head, 1, 4, facade((202, 200, 194), "ribbon", second=(96, 104, 116), frame=DARK), GRAVEL)], rng, [4.9, 3.6, 3.5, 3.5])
    roof(m, head, lv[4], rng, (202, 200, 194), 12)
    roof(m, f.box(u1+.3, 2.4, U-2.4, v1-2.4).intersection(site), lv[2], rng, DARK, 9, h=.4)
    low = site.difference(head.buffer(.05))
    for g in sh.get_parts(low):
        if g.area > 9:
            parapet(m, g, lv[1], .9, (202, 200, 194))
    for k in range(9):                                      # cafe terrace on the roof of the shops
        x, z = f(u1+3+k*(U-u1-6)/8, 1.2)
        m.turned(x, z, [(.22, lv[1]), (.03, lv[1]+.05), (.03, lv[1]+.7), (.35, lv[1]+.72), (.35, lv[1]+.76)], STEEL, n=10)
        if k % 2:
            m.turned(x, z, [(.03, lv[1]+.7), (.03, lv[1]+2.3), (1.25, lv[1]+2.1), (.03, lv[1]+2.6)], (206, 196, 172), n=8)
    w = Wall(m, f(u1/2-9, 0), f(u1/2+9, 0), out=f(u1/2, -40))
    for k in range(9):                                      # upright blades of anodised metal on the corner block
        w.bar(k*2.1+.2, k*2.1+.32, lv[1]+.3, lv[4]+1.2, .05, .75, (172, 96, 52), mat=1)
    entrance(m, site, tuple(np.add(q[4], q[5])/2), "ТРГОВСКИ ЦЕНТАР", 7., col=(96, 104, 116), ink=(244, 244, 240), flag=False)
    m.write("osm_1115074049_Commercial_Centre", "Трговски центар")


def complex_():
    """College with workshops round a yard on Mirche Acev."""
    q, rng = ring(163061302), random.Random(14)
    m = Building(q)
    site = sh.Polygon(q)
    f = Frame(q[1], q[4])
    f.n = f.n if f.back(q[20])[1] > 0 else -f.n
    long = f.box(-.5, -.5, 120, 14.8).intersection(site)
    a = f.back(q[6])[0]
    main = f.box(f.back(q[21])[0]-.3, 14.8, a+.2, 90).intersection(site)
    shop = site.difference(long).difference(main)
    shop = max(sh.get_parts(shop.buffer(-.05).buffer(.05, join_style="mitre")), key=lambda g: g.area)
    brick = facade((186, 180, 166), "piers", second=(160, 84, 60), frame=(72, 64, 58), bay=3.7, cool=.18)
    ribbon = facade((206, 202, 190), "grid", second=(160, 84, 60), frame=WHITE, bay=4., cool=.1)

    def hall(w, u0, u1, v, F, k, c):
        w.quad(u0, u1, -1.2, .5, .04, CONC_D)
        L = u1-u0
        if L < 2:
            return w.quad(u0, u1, .5, v+F, 0, (186, 180, 166))
        bricks(w, u0, u1, .5, 3.4)
        n = max(1, round(L/5.4))
        for i in range(n):
            s, t = u0+L*i/n+.3, u0+L*(i+1)/n-.3
            if i % 4 == 2 and L > 20:                       # workshop gate
                w.bar(s+.4, t-.4, -.4, 3.9, 0, .1, (62, 92, 116))
                for x in np.arange(s+.7, t-.5, .42):
                    w.bar(x, x+.1, -.3, 3.8, .1, .14, (48, 74, 96), ends=False)
            panes(w, s, t, 3.9 if i % 4 == 2 and L > 20 else 3.4, v+F-.9, -.12, 1., (72, 64, 58), glass=(104, 122, 128), rows=(.33, .66), open_=rng)
        w.quad(u0, u1, v+F-.9, v+F, 0, (186, 180, 166))
        for i in range(n+1):
            u = min(max(u0+L*i/n, u0+.25), u1-.25)
            w.bar(u-.25, u+.25, -1.2, v+F, -.12, .3, (186, 180, 166))
    lv = stack(m, [(long, 0, 3, brick, GRAVEL), (main, 0, 4, ribbon, GRAVEL)], rng, [4., 3.5, 3.5, 3.5])
    m2 = stack(m, [(shop, 0, 1, hall, GRAVEL)], rng, [7.4])
    roof(m, long, lv[3], rng, (186, 180, 166), 20)
    roof(m, main, lv[4], rng, (206, 202, 190), 26)
    parapet(m, shop, 7.4, .5, (186, 180, 166))
    g = Frame(q[9], q[10])                                  # saw-tooth rooflights over the workshops
    g.n = g.n if g.back(q[13])[1] > 0 else -g.n
    U, V = g.back(q[10])[0], g.back(q[8])[1]
    yaw = g.yaw
    for k in range(int((V-3)/5)):
        v = 2+k*5.
        A, B, C, D = (g(1.5, v), g(U-1.5, v), g(U-1.5, v+3.6), g(1.5, v+3.6))
        P = lambda p, y: (p[0], y, p[1])
        sheet(m, P(D, 7.45), P(C, 7.45), P(B, 9.5), P(A, 9.5), (g.n[0], 1.6, g.n[1]), (150, 158, 160), (122, 130, 134), .8)
        w = Wall(m, A, B, out=g(U/2, v-30))
        panes(w, 0, w.L, 7.5, 9.45, 0, 1.3, WHITE, glass=(112, 136, 146), rows=(.5,))
        for a_, d in (A, D), (B, C):
            s = np.subtract(a_, g(U/2, v))
            m.face([P(a_, 7.4), P(d, 7.45), P(a_, 9.5)], (150, 158, 160), (s[0], 0, s[1]))
    w, c = entrance(m, main, tuple(np.add(q[20], q[21])/2), "УЧИЛИШТЕН ЦЕНТАР", 7.4, col=(160, 84, 60), ink=(244, 240, 228))
    for k in range(5):                                      # bicycle hoops and benches before the entrance
        p = w.at(c-9-k*.8, 0, 3.)
        t = np.array(w.n)
        for s in -.35, .35:
            m.pipe((p[0]+t[0]*s, -.5, p[2]+t[1]*s), (p[0]+t[0]*s, .8, p[2]+t[1]*s), .025, .025, STEEL, n=6, mat=1)
        m.pipe((p[0]-t[0]*.35, .8, p[2]-t[1]*.35), (p[0]+t[0]*.35, .8, p[2]+t[1]*.35), .025, .025, STEEL, n=6, mat=1)
    for s in 9., 13.5:
        p = w.at(min(c+s, w.L-1), 0, 2.6)
        m.block(p[0], .0, p[2], 2.2, .1, .5, TIMBER, yaw=turn(w))
        m.block(p[0], .38, p[2], 2.2, .08, .5, TIMBER, yaw=turn(w))
        for e in -.8, .8:
            m.block(p[0]+w.t[0]*e, -.5, p[2]+w.t[1]*e, .18, .88, .44, CONC, yaw=turn(w))
    m.write("osm_163061302_College_Complex", "Училиштен центар")


def riverschool():
    q, rng = ring(35867880), random.Random(15)
    m = Building(q)
    site = sh.Polygon(q)
    hall = site.intersection(sh.box(910.5, -35, 930, -8.9))
    sk = facade((226, 204, 150), "holes", base=(128, 112, 96), second=(238, 234, 222), frame=(238, 238, 234), bay=3.5)
    lv = stack(m, [(hall, 0, 2, facade((238, 234, 222), "piers", second=(226, 204, 150), frame=(238, 238, 234), bay=3.2), GRAVEL), (site, 0, 3, sk, GRAVEL)], rng, [4.1, 3.6, 3.6])
    roof(m, site, lv[3], rng, (226, 204, 150), 12)
    w, c = entrance(m, site, (890, -5), "УЧИЛИШТЕ", 5.4, col=(238, 234, 222))
    for s, t, x in ((.06, .3, 0), (.7, .94, 1)):            # children's drawings on the wall between the windows
        for k in range(7):
            u = w.L*s+(w.L*(t-s))*k/7
            if abs(u-c) > 4:
                w.bar(u, u+.9, .55, .88, .07, .1, ((204, 66, 60), (236, 176, 60), (60, 130, 170), (86, 150, 84))[k % 4])
    m.write("osm_35867880_Riverside_School", "Училиште")


def kindergarten():
    q, rng = ring(445235677), random.Random(16)
    m = Building(q)
    site = sh.Polygon(q)
    play = ((204, 66, 60), (236, 176, 60), (60, 130, 170), (86, 150, 84), (214, 120, 50))

    def skin(w, u0, u1, v, F, k, c):
        L = u1-u0
        w.quad(u0, u1, -1.2, .7, 0, (196, 186, 168))
        if L < 3:
            return w.quad(u0, u1, .7, v+F, 0, (236, 226, 198))
        n = max(1, round(L/3.2))
        for i in range(n):
            a, b = u0+L*i/n, u0+L*(i+1)/n
            w.quad(a, b, 3.1, v+F, 0, (236, 226, 198))
            panes(w, a+.3, b-.3, .7, 3.1, -.16, 1.2, WHITE, rows=(.7,), open_=rng)
            for s in (a, a+.3), (b-.3, b):
                w.quad(*s, .7, 3.1, 0, (236, 226, 198))
            w.bar(a+.3, b-.3, .55, .7, 0, .1, play[(i+c["side"]) % 5])
            if rng.random() < .6:                           # paper flowers and a sun cut from painted board
                x, y, col = (a+b)/2, 3.5, play[(i+c["side"]+2) % 5]
                for j in range(6):
                    t = j*math.pi/3
                    w.bar(x+.2*math.cos(t)-.08, x+.2*math.cos(t)+.08, y+.2*math.sin(t)-.08, y+.2*math.sin(t)+.08, 0, .04, col)
                w.bar(x-.08, x+.08, y-.08, y+.08, 0, .05, (250, 220, 90))
    lv = stack(m, [(site, 0, 1, skin, GRAVEL)], rng, [4.1])
    roof(m, site, lv[1], rng, (236, 226, 198), 6)
    w, c = entrance(m, site, (610, 614), "ДЕТСКА ГРАДИНКА", 4.2, col=(236, 176, 60), flag=False)
    x = Frame(q[3], q[4])                                   # slide, sandpit, swing, fence of coloured pickets to the south
    o = np.array(q[3], float)
    n = x.n if sh.Point(x(6, 3)).distance(site) > .5 else -x.n
    at = lambda u, v: o+x.t*u+n*v
    p = at(3, 5.5)
    plate(m, sh.Point(p).buffer(1.9, quad_segs=3).difference(sh.Point(p).buffer(1.65, quad_segs=3)), -.5, .32, TIMBER)
    plate(m, sh.Point(p).buffer(1.66, quad_segs=3), -.5, .12, (214, 196, 146))
    a, b = at(8, 4), at(8, 7.4)
    for s in -.3, .3:
        e = a+x.t*s
        m.pipe((e[0], -.5, e[1]), (e[0], 2.3, e[1]), .035, .035, (204, 66, 60), n=6, mat=1)
    for k in range(7):
        e0, e1 = a-x.t*.3, a+x.t*.3
        m.pipe((e0[0], .2+k*.22, e0[1]), (e1[0], .2+k*.22, e1[1]), .02, .02, STEEL, n=5, mat=1)
    L = np.array([a-x.t*.3, a+x.t*.3, b+x.t*.3, b-x.t*.3])
    m.face([(L[0][0], 1.6, L[0][1]), (L[1][0], 1.6, L[1][1]), (L[2][0], .2, L[2][1]), (L[3][0], .2, L[3][1])], (236, 176, 60), (n[0], 2, n[1]), mat=1)
    m.face([(L[3][0], .18, L[3][1]), (L[2][0], .18, L[2][1]), (L[1][0], 1.58, L[1][1]), (L[0][0], 1.58, L[0][1])], (196, 140, 44), (-n[0], -2, -n[1]), mat=1)
    m.write("osm_445235677_Pinocchio_Kindergarten", "Детска градинка")


# ------------------------------------------------------------------------------------------ parking, halls
def car(m, x, z, y, yaw, col):
    c, s = math.cos(yaw), math.sin(yaw)
    P = lambda u, v: (x+c*u-s*v, z+s*u+c*v)
    m.block(x, y+.28, z, 4.1, .5, 1.7, col, yaw=yaw)
    px, pz = P(-.2, 0)
    m.block(px, y+.78, pz, 2.2, .5, 1.5, (46, 58, 68), yaw=yaw)
    m.block(px, y+1.28, pz, 1.9, .06, 1.44, col, yaw=yaw)
    for u in -1.25, 1.3:
        for v in -.84, .84:
            a, b = P(u, v-.09), P(u, v+.09)
            m.pipe((a[0], y+.31, a[1]), (b[0], y+.31, b[1]), .31, .31, (32, 32, 34), n=8)


def parking():
    q, rng = ring(477922777), random.Random(17)
    m = Building(q)
    site = sh.Polygon(q)
    F, n = 2.9, 5
    f = Frame(*max(edges(site), key=lambda e: math.dist(e[0], e[1]))[:2])
    f.n = f.n if site.contains(sh.Point(f(5, 2))) else -f.n
    U = max(f.back(p)[0] for p in q)
    for k in range(n):
        y = F*(k+1)
        plate(m, site, y-.3, y, CONC, edge=PALE)
        for a, b, o in edges(site):
            w = Wall(m, a, b, out=o)
            w.bar(0, w.L, y-.35, y+.95, -.18, .1, PALE if k % 2 else (190, 186, 174))
            seams(w, 0, w.L, y-.35, 1.3, CONC_D, 3.2, 1, d=.11)
            for u in np.arange(.5, w.L, .36):               # upright slats in front of the gap, in groups
                if int(u/3.2+k) % 3 == 0 and k < n-1:
                    w.bar(u, u+.07, y+.95, y+F-.35, .02, .12, (174, 92, 52), ends=False, mat=1)
    for a, b, o in edges(site):                             # street level: glass kiosk, mesh, gates
        w = Wall(m, a, b, out=o)
        L = w.L
        k = max(1, round(L/5.4))
        for i in range(k+1):
            u = min(max(L*i/k, .3), L-.3)
            w.bar(u-.3, u+.3, -1.2, F*n, -.9, -.18, CONC)
        for i in range(k):
            s, t = L*i/k+.35, L*(i+1)/k-.35
            if i % 4 == 1 and L > 20:
                w.bar(s, t, -1.2, .05, -.9, 0, CONC_D)
                panes(w, s, t, .05, F-.4, -.3, 1.3, DARK, rows=(.75,), open_=rng)
            elif i != 2:
                w.bar(s, t, -1.2, .8, -.35, -.2, CONC)
                for u in np.arange(s, t, .2):
                    w.quad(u, u+.03, .8, F-.4, -.28, (110, 114, 118), mat=1)
    for u in np.arange(6, U, 8.):                           # decks: columns, cars in two rows, lamps
        for v in np.arange(6, 40, 8.):
            x, z = f(u, v)
            if site.buffer(-1).contains(sh.Point(x, z)):
                m.block(x, -1, z, .55, F*n+.7, .55, CONC, yaw=f.yaw)
    cols = ((196, 196, 194), (40, 42, 46), (150, 30, 30), (36, 62, 104), (226, 226, 222), (110, 114, 120), (54, 84, 66))
    yaw = f.yaw+math.pi/2
    for k in range(n+1):
        for v in 3.2, 11.5, 20, 28.4:
            for u in np.arange(4, U, 2.75):
                x, z = f(u, v)
                if rng.random() < (.55 if k < n else .3) and site.buffer(-2.9).contains(sh.Point(x, z)) and all(abs(u-c) > 1.3 or abs(v-d) > 2.6 for c in np.arange(6, U, 8.) for d in np.arange(6, 40, 8.)):
                    car(m, x, z, F*k+(.02 if k else -.05), yaw, rng.choice(cols))
        for u in np.arange(5, U, 7):
            x, z = f(u, 7.4)
            if k < n and site.buffer(-1).contains(sh.Point(x, z)):
                m.block(x, F*(k+1)-.38, z, 1.3, .07, .14, (238, 236, 220), yaw=f.yaw, light=m.pane())
    plate(m, site.buffer(-.4), -.6, -.03, (96, 96, 98))
    a = f(U*.5, 9)
    c = sh.Point(a).buffer(3, cap_style="square")
    c = sh.affinity.rotate(c, math.degrees(f.yaw))
    for p, q2, o in edges(c):                               # stair and lift house on the roof
        w = Wall(m, p, q2, out=o)
        w.quad(0, w.L, F*n, F*n+3.2, 0, (190, 186, 174))
        panes(w, .8, w.L-.8, F*n+.2, F*n+2.5, .02, 1.1, DARK)
    plate(m, c.buffer(.3, join_style="mitre"), F*n+3.2, F*n+3.45, DARK)
    w = Wall(m, *max(edges(site), key=lambda e: math.dist(e[0], e[1]))[:2], out=f(U/2, -50))
    w.bar(w.L/2-5, w.L/2+5, F*3-.2, F*3+.9, .1, .28, (30, 84, 150))
    w.text("КАТНА ГАРАЖА", w.L/2, F*3+.05, .62, .28, .33, (246, 246, 242), light=m.pane())
    w.bar(w.L/2-6.8, w.L/2-5.3, F*3-.4, F*3+1.1, .1, .3, (30, 84, 150))
    w.text("P", w.L/2-6.05, F*3-.15, 1., .3, .35, (246, 246, 242), light=m.pane())
    p = w.at(w.L*2.5/max(1, round(w.L/5.4)), 0, 1.)        # barrier
    m.block(p[0], -.5, p[2], .35, 1.5, .35, (230, 170, 40), yaw=turn(w))
    m.write("osm_477922777_Multi_Storey_Car_Park", "Катна гаража")


def sports():
    q, rng = ring(174495076), random.Random(18)
    m = Building(q)
    site = sh.Polygon(q)
    a = max(range(4), key=lambda i: math.dist(q[i], q[(i+1) % 4]))
    f = Frame(q[a], q[(a+1) % 4])
    f.n = f.n if f.back(q[(a+2) % 4])[1] > 0 else -f.n
    U, V = f.back(q[(a+1) % 4])[0], f.back(q[(a+2) % 4])[1]
    at = lambda u, v, y: (*np.r_[f(u, v)[0], y, f(u, v)[1]],)
    E, R = 6.2, 4.4
    arc = [(V/2-(V/2+.5)*math.cos(t), E+R*math.sin(t)) for t in np.linspace(0, math.pi, 17)]
    for j, ((v0, y0), (v1, y1)) in enumerate(zip(arc, arc[1:])):      # barrel roof of ribbed sheet, light strips in it
        n = np.array([-(y1-y0), v1-v0])
        for i in range(12):
            s, t = -.5+(U+1)*i/12, -.5+(U+1)*(i+1)/12
            lit = i % 3 == 1 and 4 <= j < 12
            m.face([at(s, v0, y0), at(t, v0, y0), at(t, v1, y1), at(s, v1, y1)], (190, 206, 210) if lit else (176, 182, 184), (f.n[0]*n[0], n[1], f.n[1]*n[0]), mat=2 if lit else 1, light=m.pane() if lit else 0)
            if j % 2 == 0:
                for x in np.arange(s, t, .7):
                    p0, p1 = at(x, v0, y0+.07), at(x, arc[j+2][0], arc[j+2][1]+.07)
                    m.pipe(p0, p1, .05, .05, (150, 156, 160), n=4, mat=1)
    for a_, b, o in edges(site):
        w = Wall(m, a_, b, out=o)
        end = abs(w.t @ f.t) < .5
        w.bar(0, w.L, -1.2, .9, -.1, .08, CONC_D, ends=False)
        k = max(1, round(w.L/5))
        for i in range(k):
            s, t = w.L*i/k, w.L*(i+1)/k
            w.quad(s, t, .9, 3.1, 0, (206, 202, 192))
            panes(w, s+.25, t-.25, 3.1, E-.4, -.1, 1.1, (72, 100, 128), glass=(112, 134, 144), rows=(.5,), open_=rng)
            w.quad(s, t, E-.4, E+.1, 0, (206, 202, 192))
            w.bar(s+.5, t-.5, .9, 1.25, .0, .03, (44, 96, 150))
        for i in range(k+1):
            u = min(max(w.L*i/k, .28), w.L-.28)
            w.bar(u-.28, u+.28, -1.2, E+.1, -.1, .42, (224, 222, 214))
        w.bar(-.3, w.L+.3, E+.0, E+.28, -.3, .55, (72, 100, 128), mat=1)
        if end:
            P = [(u, y) for u, y in ((v*w.L/V, y) for v, y in arc)]
            pol = sh.Polygon(P).intersection(sh.box(0, E, w.L, 30))
            for t in sh.constrained_delaunay_triangles(pol).geoms:
                m.face([w.at(u, y, 0) for u, y in t.exterior.coords[:3]], (206, 202, 192), (w.n[0], 0, w.n[1]))
            for u in np.linspace(w.L*.2, w.L*.8, 5):
                h = R*math.sqrt(max(0, 1-((u-w.L/2)/(w.L/2))**2))-.7
                w.bar(u-.9, u+.9, E+.6, E+h, .0, .06, (72, 100, 128))
                panes(w, u-.8, u+.8, E+.7, E+h-.1, .07, .8, WHITE, glass=(112, 134, 144), rows=(.5,))
    w, c = entrance(m, site, tuple(np.add(q[a], f(0, V))/2), "СПОРТСКА САЛА", 6., col=(44, 96, 150), ink=(244, 244, 240))
    m.write("osm_174495076_Sports_Hall", "Спортска сала")


# ------------------------------------------------------------------------------------------ building sites
def site_frame(way, name, floors, done, seed, title="Градилиште"):
    """Concrete skeleton that is being built: lower floors with brick, upper ones bare, scaffold, props, hoist, hoarding."""
    q, rng = ring(way), random.Random(seed)
    m = Building(q)
    site = sh.Polygon(q)
    F = 3.1
    body = site.buffer(-1.3, join_style="mitre")
    f = Frame(*max(edges(body), key=lambda e: math.dist(e[0], e[1]))[:2])
    f.n = f.n if body.contains(sh.Point(f(5, 2))) else -f.n
    U, V = (max(f.back(p)[i] for p in body.exterior.coords) for i in (0, 1))
    us, vs = np.linspace(.35, U-.35, round(U/5.4)+1), np.linspace(.35, V-.35, max(2, round(V/5.2)+1))
    plate(m, body, -.8, .05, CONC_D)
    for k in range(floors):
        y = F*(k+1)
        plate(m, body, y-.24, y, CONC, edge=CONC_D)
        for u in us:
            for v in vs:
                x, z = f(u, v)
                if body.contains(sh.Point(x, z)):
                    m.block(x, y-F, z, .5, F-.24, .5, CONC, yaw=f.yaw)
        if k >= floors-2:                                   # steel props and boards under fresh slabs
            for _ in range(46):
                x, z = f(rng.uniform(.8, U-.8), rng.uniform(.8, V-.8))
                if body.contains(sh.Point(x, z)):
                    m.pipe((x, y-F, z), (x, y-.35, z), .04, .04, (176, 74, 46), n=5, mat=1)
            for v in np.arange(1, V-1, 1.7):
                x, z = f(U/2, v)
                if body.buffer(-.5).contains(sh.Point(x, z)):
                    m.block(x, y-.36, z, U-3, .11, .09, TIMBER, yaw=f.yaw)
    top = F*floors
    for u in us:                                            # starter bars
        for v in vs:
            x, z = f(u, v)
            if body.contains(sh.Point(x, z)):
                for a, b in (-.17, -.17), (.17, -.17), (.17, .17), (-.17, .17):
                    m.pipe((x+a, top, z+b), (x+a+rng.uniform(-.05, .05), top+1.3, z+b+rng.uniform(-.05, .05)), .018, .018, RUST, n=4, mat=1)
    for s, (a, b, o) in enumerate(edges(body)):
        w = Wall(m, a, b, out=o)
        n = max(1, round(w.L/5.4))
        for k in range(done):
            for i in range(n):
                s0, s1, v = w.L*i/n+.25, w.L*(i+1)/n-.25, F*k
                if rng.random() < .12:
                    continue
                h = F-.24 if k < done-1 else rng.uniform(.8, F-.5)
                H = [((s0+s1)/2, v+.95, 1.6, 1.45, False)] if h > 2.7 else []
                w.wall(v, v+h, H, BRICK, s0, s1, d=-.06, depth=.2, reveal=BRICK_D)
                for y in np.arange(v+.2, v+h, .2):
                    for p, r in ((s0, (s0+s1)/2-.8), ((s0+s1)/2+.8, s1)) if H and v+.95 < y < v+2.4 else ((s0, s1),):
                        w.quad(p, r, y, y+.02, -.05, (196, 180, 164))
        for k in range(floors):                             # edge protection
            if k >= done:
                for y in .5, 1.05:
                    w.bar(.1, w.L-.1, F*(k+1)+y if k == floors-1 else F*k+y, (F*(k+1) if k == floors-1 else F*k)+y+.1, -.12, -.08, TIMBER)
        if s in (0, 1):                                     # scaffold with planks and green net
            H = F*floors+1.2
            for u in np.arange(.2, w.L, 2.4):
                for d in .25, 1.05:
                    p = w.at(u, 0, d)
                    m.pipe((p[0], -.9, p[2]), (p[0], H, p[2]), .03, .03, (190, 176, 110), n=5, mat=1)
            for k in range(1, floors+1):
                y = F*k-.3
                w.bar(.1, w.L-.1, y, y+.05, .25, 1.05, TIMBER)
                for dy in .55, 1.05:
                    p, r = w.at(.2, y+dy, 1.05), w.at(w.L-.2, y+dy, 1.05)
                    m.pipe(tuple(p), tuple(r), .025, .025, (190, 176, 110), n=5, mat=1)
                for u in np.arange(.2, w.L-2.4, 4.8):
                    p, r = w.at(u, y, 1.07), w.at(u+2.4, y+F, 1.07)
                    m.pipe(tuple(p), tuple(r), .022, .022, (190, 176, 110), n=4, mat=1)
            for u in np.arange(.4, w.L-2.4, 2.4):
                for k in range(floors):
                    if rng.random() < .33:
                        y = F*k+.1
                        m.face([w.at(u, y, 1.12), w.at(u+2.3, y, 1.12), w.at(u+2.3, y+F-.15, 1.12), w.at(u, y+F-.15, 1.12)], (76, 130, 92), (w.n[0], 0, w.n[1]))
                        m.face([w.at(u+2.3, y, 1.11), w.at(u, y, 1.11), w.at(u, y+F-.15, 1.11), w.at(u+2.3, y+F-.15, 1.11)], (66, 112, 80), (-w.n[0], 0, -w.n[1]))
    for k in range(4):                                      # pallets of bricks, mixer, sand on the deck
        x, z = f(3+k*4, 3.2)
        if body.contains(sh.Point(x, z)):
            m.block(x, top, z, 1.1, .12, .9, TIMBER, yaw=f.yaw)
            m.block(x, top+.12, z, 1., .8, .85, BRICK, yaw=f.yaw)
    x, z = f(U-4, 3.5)
    m.turned(x, z, [(1.4, top), (1., top+.35), (.3, top+.75), (.02, top+.85)], (206, 186, 140), n=12)
    for a, b, o in edges(site):                             # hoarding of sheet metal with a gate
        w = Wall(m, a, b, out=o)
        for i in range(int(w.L/2)):
            u = i*2.
            if w.L > 30 and abs(u-w.L*.5) < 2.5:
                continue
            w.bar(u+.03, u+1.97, -.9, 2., -.1, -.05, (74, 112, 146) if (i//3) % 2 else (212, 214, 212), mat=1)
            w.bar(u-.04, u+.04, -.9, 2.15, -.2, -.1, STEEL, mat=1)
    m.write(name, title)


def sites():
    site_frame(1433534290, "osm_1433534290_Building_Site", 7, 4, 21)
    site_frame(1496080666, "osm_1496080666_Building_Site", 4, 1, 22)


# ------------------------------------------------------------------------------------------ small ones
def petrol():
    q, rng = ring(1549348400), random.Random(23)
    m = Building(q)
    site = sh.Polygon(q)
    lv = stack(m, [(site, 0, 1, facade((232, 232, 228), "ribbon", shop=True, second=(190, 48, 42)), GRAVEL)], rng, [4.])
    roof(m, site, lv[1], rng, (232, 232, 228), 4)
    for a, b, o in edges(site):
        w = Wall(m, a, b, out=o)
        w.bar(0, w.L, 4.15, 4.6, 0, .06, (190, 48, 42), ends=False)
    a, b, o = max(edges(site), key=lambda e: math.dist(e[0], e[1]))
    w = Wall(m, a, b, out=o)
    w.text("БЕНЗИНСКА ПУМПА", w.L/2, 4.18, .34, .06, .1, (244, 244, 240), light=m.pane())
    m.write("osm_1549348400_Filling_Station_Shop", "Бензинска пумпа", noSkirt=True)


def link():
    """Glass bridge between the television tower and the radio house."""
    q = ring(1355037881)
    m, rng = Open(q), random.Random(24)
    p = sh.Polygon(q)
    y0, y1 = 4.6, 8.2
    plate(m, p, y0-.5, y0, CONC, edge=(206, 202, 190))
    plate(m, p, y1, y1+.4, GREY, edge=(206, 202, 190))
    lid(m, p, y0-.51, PALE, -1)
    for a, b, o in edges(p):
        w = Wall(m, a, b, out=o)
        if w.L > 9:
            panes(w, 0, w.L, y0, y1, -.1, 1.4, DARK, glass=(78, 102, 116), rows=(.3,), open_=rng)
            for u in np.linspace(.4, w.L-.4, max(2, round(w.L/7)+1)):
                w.bar(u-.3, u+.3, -1.2, y0-.5, -1., -.3, CONC)
                x = w.at(u, 0, -.65)
                m.solid(x[0], x[2], .4, -1, y0)
        else:
            w.quad(0, w.L, y0, y1, 0, PALE)
    m.write("osm_square_broadcast_link_bridge", "Премин")


def booth():
    q = ring(1512281052)
    m, p = Building(q), sh.Polygon(q)
    for a, b, o in edges(p.buffer(-.15, join_style="mitre")):
        w = Wall(m, a, b, out=o)
        w.quad(0, w.L, -1, 1., 0, (190, 186, 176))
        panes(w, .1, w.L-.1, 1., 2.3, -.05, 1., WHITE, open_=random.Random(3))
        w.quad(0, w.L, 2.3, 2.7, 0, (190, 186, 176))
    plate(m, p.buffer(.35, join_style="mitre"), 2.7, 2.9, (40, 84, 150))
    m.write("osm_1512281052_Gate_Booth", "Портирница", noSkirt=True)


def pumps():
    q = ring(476219178)
    m, p = Open(q), sh.Polygon(q)
    h = 4.8
    plate(m, p, h, h+.9, (232, 232, 228))
    lid(m, p, h-.01, (236, 236, 232), -1)
    for a, b, o in edges(p):
        w = Wall(m, a, b, out=o)
        w.bar(0, w.L, h+.2, h+.55, 0, .05, (190, 48, 42), ends=False, light=m.pane())
    r = p.minimum_rotated_rectangle
    c = list(r.exterior.coords)
    f = Frame(*max(zip(c, c[1:]), key=lambda e: math.dist(*e)))
    f.n = f.n if r.contains(sh.Point(f(3, 1))) else -f.n
    U, V = f.back(f(0, 0))[0]+max(f.back(x)[0] for x in c), max(f.back(x)[1] for x in c)
    for u in np.linspace(5, U-5, max(2, round(U/8))):
        x, z = f(u, V/2)
        if not p.contains(sh.Point(x, z)):
            continue
        plate(m, sh.affinity.rotate(sh.box(x-2.6, z-.55, x+2.6, z+.55), math.degrees(f.yaw)), -.5, .16, (206, 204, 198), edge=(230, 180, 40))
        m.pipe((x, 0, z), (x, h, z), .18, .18, (226, 226, 222), n=12, mat=1)
        m.solid(x, z, .25, 0, h)
        for s in -1.5, 1.5:
            a, b = f(u+s, V/2)
            m.block(a, .16, b, .8, 1.5, .5, (232, 232, 228), yaw=f.yaw)
            m.block(a, 1.66, b, .9, .3, .55, (190, 48, 42), yaw=f.yaw)
            for e in -.27, .27:
                X, Z = f(u+s, V/2+e)
                m.block(X, 1.1, Z, .5, .35, .03, (40, 60, 66), yaw=f.yaw, light=m.pane())
                m.pipe((X, 1., Z), (X+.25*f.t[0], .5, Z+.25*f.t[1]), .025, .025, (30, 30, 32), n=5)
        for s in -2, 2:
            a, b = f(u+s, V/2+2.)
            m.block(a, h-.06, b, .7, .05, .7, (244, 242, 226), yaw=f.yaw, light=m.pane())
    m.write("osm_square_filling_station_canopy", "Бензинска пумпа")


# ------------------------------------------------------------------------------------------ church of the Mother of God
LIME, LIME_D, TRAVERTINE, TILES = (226, 214, 188), (190, 176, 148), (206, 188, 152), (168, 82, 56)


def church():
    """Three-aisled basilica of the nineteenth century: courses of stone and brick, blind arches, arcaded porch in the west, bell tower."""
    q, rng = ring(175391004), random.Random(25)
    m = Building(q)
    site = sh.Polygon(q)
    f = Frame(np.add(q[0], q[1])/2, np.add(q[4], q[6])/2)   # u from the west front to the apse
    if f.back(q[1])[1] < 0:
        f.n = -f.n
    at = lambda u, v, y: (f(u, v)[0], y, f(u, v)[1])
    U = f.back(q[5])[0]
    uw = f.back(q[3])[0]                                    # depth of the wide west part
    W, B = abs(f.back(q[1])[1]), abs(f.back(q[4])[1])

    def course(w, u0, u1, v0, v1, holes=(), d=0.):
        w.wall(v0, v1, holes, LIME, u0, u1, d=d, depth=.35, reveal=BRICK)
        y = v0+.5
        while y < v1-.12:                                   # pairs of brick courses between the stone
            segs = [(u0, u1)]
            for c, lo, wd, hh, arch in holes:
                if lo < y+.14 and y < lo+hh+(wd/2 if arch else 0):
                    r = wd/2 if y < lo+hh or not arch else math.sqrt(max(0, (wd/2)**2-(y-lo-hh)**2))
                    segs = [(a, b) for s in segs for a, b in ((s[0], min(s[1], c-r)), (max(s[0], c+r), s[1])) if b-a > .05]
            for a, b in segs:
                for dy in 0, .09:
                    w.quad(a, b, y+dy, y+dy+.055, d+.012, BRICK)
            y += .62

    def side(w, u0, u1, top, n, win=True):
        L = u1-u0
        w.bar(u0, u1, -1.2, .5, -.1, .16, TRAVERTINE, ends=False)
        H = [(u0+L*(i+.5)/n, 2.5 if top > 6.5 else 1.9, .95, top-5. if top > 6.5 else 1.6, True) for i in range(n)] if win else []
        course(w, u0, u1, .5, top, H)
        for h in H:
            w.window(h, .33, cols=2, rows=(.35, .7), frame=TIMBER_D)
            w.archivolt(h, BRICK, width=.28, d=.05, key=False)
        for i in range(n+1):
            u = min(max(u0+L*i/n, u0+.3), u1-.3)
            w.bar(u-.3, u+.3, .5, top-.9, 0, .16, TRAVERTINE)
        for i in range(n):                                  # blind arches under the eaves
            a, b = u0+L*i/n+.3, u0+L*(i+1)/n-.3
            k = max(2, round((b-a)/.9))
            for j in range(k):
                s, t = a+(b-a)*j/k, a+(b-a)*(j+1)/k
                w.prism([(s, top-.45), (t, top-.45), *[((s+t)/2+(t-s)*.42*math.cos(x), top-.9+.36*math.sin(x)) for x in np.linspace(0, math.pi, 7)]], 0, .15, LIME_D)
        w.bar(u0-.05, u1+.05, top-.45, top-.28, 0, .22, BRICK)
        for u in np.arange(u0, u1-.1, .24):                 # saw-tooth course
            w.bar(u, u+.12, top-.28, top-.14, 0, .28, BRICK_D)
        w.bar(u0-.1, u1+.1, top-.14, top, 0, .4, TRAVERTINE)
    E, A, C, R = 6.4, 8.6, 10.6, 13.                        # eaves of the aisles, their top, clerestory eaves, ridge
    nave = 4.4
    for s in -1, 1:
        out = f(20, 60*s)
        side(Wall(m, f(uw, B*s), f(U, B*s), out=out), 0, U-uw, E, 6)
        w = Wall(m, f(uw-3., nave*s), f(U, nave*s), out=out)
        L = w.L
        H = [(L*(i+.5)/8, A+.5, .7, .8, True) for i in range(8)]
        course(w, 0, L, A-.3, C, H)
        for h in H:
            w.window(h, .3, cols=1, rows=(.5,), frame=TIMBER_D)
            w.archivolt(h, BRICK, width=.2, d=.04, key=False)
        w.bar(-.1, L+.1, C-.16, C, 0, .35, TRAVERTINE)
        # tiled slopes: aisle and nave
        for (v0, y0), (v1, y1), (a0, a1) in (((B+.5)*s, E+.02), (nave*s, A), (uw, U+.3)), (((nave+.5)*s, C+.02), (0, R), (uw-3.4, U+.3)):
            n3 = (f.n[0]*s, .9, f.n[1]*s)
            m.face([at(a0, v0, y0), at(a1, v0, y0), at(a1, v1, y1), at(a0, v1, y1)], TILES, n3)
            for u in np.arange(a0+.1, a1, .34):
                m.pipe(at(u, v0, y0+.04), at(u, v1, y1+.04), .085, .07, rng.choice((TILES, (178, 92, 62), (156, 74, 50))), n=6)
            m.face([at(a0, v0, y0), at(a1, v0, y0), at(a1, v0-.5*s, y0), at(a0, v0-.5*s, y0)], TIMBER_D, (0, -1, 0))
    m.pipe(at(uw-3.4, 0, R+.05), at(U+.3, 0, R+.05), .16, .16, TILES, n=8)
    for u, o in (uw-3., -40), (U, 90):                      # gables
        w = Wall(m, f(u, -nave), f(u, nave), out=f(o, 0))
        P = sh.Polygon([(0, A-.3), (w.L, A-.3), (w.L, C), (w.L/2, R-.05), (0, C)])
        for t in sh.constrained_delaunay_triangles(P).geoms:
            m.face([w.at(a, y, 0) for a, y in t.exterior.coords[:3]], LIME, (w.n[0], 0, w.n[1]))
        for y in np.arange(A, C, .62):
            w.quad(0, w.L, y, y+.06, .012, BRICK)
        w.bar(w.L/2-.09, w.L/2+.09, A+.4, A+2.2, .0, .14, BRICK_D)
        w.bar(w.L/2-.55, w.L/2+.55, A+1.45, A+1.63, .0, .14, BRICK_D)
    w = Wall(m, f(U, -B), f(U, B), out=f(U+50, 0))
    side(w, 0, w.L, E, 3, win=False)
    for s in -1, 1:
        P = [at(U, B*s, E), at(U, nave*s, A), at(U, nave*s, E)]
        m.face(P, LIME, (f.t[0], 0, f.t[1]))
    # apse with its half cone
    c, r = np.array(f(U-.2, 0)), 3.3
    a0 = math.atan2(f.t[1], f.t[0])
    pts = [c+r*np.array([math.cos(a0+t), math.sin(a0+t)]) for t in np.linspace(-math.pi/2, math.pi/2, 8)]
    for i, (a, b) in enumerate(zip(pts, pts[1:])):
        w = Wall(m, a, b, out=(a+b)/2*2-c)
        H = [(w.L/2, 2.6, .7, 1.9, True)] if i in (1, 3, 5) else []
        w.quad(0, w.L, -1.2, .5, .08, TRAVERTINE)
        course(w, 0, w.L, .5, 6., H)
        for h in H:
            w.window(h, .33, cols=1, rows=(.5,), frame=TIMBER_D)
        w.bar(-.1, w.L+.1, 5.8, 6., 0, .3, TRAVERTINE)
        e = [c+(p-c)*1.12 for p in (a, b)]
        m.face([(e[0][0], 6., e[0][1]), (e[1][0], 6., e[1][1]), (c[0], 7.9, c[1])], TILES, ((a+b)[0]/2-c[0], 2., (a+b)[1]/2-c[1]))
    # the wide west part: narthex behind an arcade on three sides, lean-to roof round the nave, gallery windows
    P = 4.6
    for w, top, n in ((Wall(m, f(3., -W+2.6), f(3., W-2.6), out=f(-40, 0)), P, 5), (Wall(m, f(3., -W+2.6), f(uw, -W+2.6), out=f(5, -60)), P, 2), (Wall(m, f(3., W-2.6), f(uw, W-2.6), out=f(5, 60)), P, 2)):
        L = w.L
        H = [(L/2, .2, 2., 2.5, True)] if n == 5 else []
        H += [(L*(i+.5)/n, 1.6, 1., 1.3, True) for i in range(n) if not (n == 5 and i == 2)]
        w.quad(0, L, -1.2, .1, 0, TRAVERTINE)
        course(w, 0, L, .1, P+1.8, H)
        for h in H:
            if h[3] > 2:
                for s in -1, 1:
                    w.bar(h[0]+(-.98 if s < 0 else .02), h[0]+(-.02 if s < 0 else .98), .2, 3.5, -.3, -.2, TIMBER)
                    for y in .5, 1.5, 2.5:
                        w.bar(h[0]+s*.5-.34, h[0]+s*.5+.34, y, y+.75, -.2, -.15, TIMBER_D)
                w.archivolt(h, BRICK, width=.35, d=.08, key=False)
                w.bar(h[0]-.5, h[0]+.5, 4.15, 5.3, .0, .05, (206, 166, 70))    # icon niche: gold ground, robe, halo
                w.bar(h[0]-.26, h[0]+.26, 4.2, 4.75, .05, .09, (120, 34, 50))
                w.prism([(h[0]+.2*math.cos(t), 4.9+.2*math.sin(t)) for t in np.linspace(0, math.tau, 13)[:-1]], .05, .08, (236, 200, 96))
                w.prism([(h[0]+.11*math.cos(t), 4.9+.13*math.sin(t)) for t in np.linspace(0, math.tau, 11)[:-1]], .08, .1, (196, 150, 112))
            else:
                w.window(h, .33, cols=2, rows=(.5,), frame=TIMBER_D)
                w.archivolt(h, BRICK, width=.22, d=.05, key=False)
    porch = f.box(.2, -W+.2, uw, W-.2).difference(f.box(3., -W+2.6, uw+1, W-2.6))
    plate(m, porch, -1.2, .12, (182, 172, 152))
    lines = [(f(.45, -W+.45), f(.45, W-.45), 7, f(-40, 0)), (f(.45, -W+.45), f(uw-.1, -W+.45), 3, f(5, -60)), (f(.45, W-.45), f(uw-.1, W-.45), 3, f(5, 60))]
    for a, b, n, o in lines:
        w = Wall(m, a, b, out=o)
        L = w.L
        H = [(L*(i+.5)/n, .12, L/n-.55, 2.5, True) for i in range(n)]
        r = (L/n-.55)/2
        w.wall(2.62, P, [(c_, 2.5, wd, .12, True) for c_, _, wd, _, _ in H], LIME, 0, L, d=.2, depth=.5, reveal=LIME_D)
        for c_, _, wd, _, _ in H:
            w.archivolt((c_, 2.5, wd, .12, True), BRICK, width=.24, d=.05, key=False, base=.2)
        for i in range(n+1):
            p = w.at(min(max(L*i/n, .0), L), 0, 0)
            m.turned(p[0], p[2], [(.34, .1), (.34, .3), (.24, .36), (.21, 2.25), (.3, 2.45), (.34, 2.62)], TRAVERTINE, n=12)
            m.block(p[0], 2.6, p[2], .6, .12, .6, TRAVERTINE, yaw=turn(w))
            m.solid(p[0], p[2], .32, -1, 2.6)
        w.bar(-.3, L+.3, P-.15, P, -.3, .45, TRAVERTINE)
        m.face([w.at(0, P-.16, -2.6), w.at(L, P-.16, -2.6), w.at(L, P-.16, .2), w.at(0, P-.16, .2)], TIMBER, (0, -1, 0))
    roofs = [((-.5, -W-.3), (-.5, W+.3), (uw-3.2, nave), (uw-3.2, -nave), (-1, 0)), ((-.5, -W-.3), (uw+.2, -W-.3), (uw+.2, -nave), (uw-3.2, -nave), (0, -1)), ((-.5, W+.3), (uw+.2, W+.3), (uw+.2, nave), (uw-3.2, nave), (0, 1))]
    for a, b, c_, d, n in roofs:
        pa, pb, pc, pd = at(*a, P+.02), at(*b, P+.02), at(*c_, A+.1), at(*d, A+.1)
        nn = (f.t[0]*n[0]+f.n[0]*n[1], 1.4, f.t[1]*n[0]+f.n[1]*n[1])
        m.face([pa, pb, pc, pd], TILES, nn)
        A_, B_, C_, D_ = map(np.array, (pa, pb, pc, pd))
        k = int(np.linalg.norm(B_-A_)/.36)
        for i in range(k+1):
            t = i/k
            m.pipe(tuple(A_+(B_-A_)*t+(0, .05, 0)), tuple(D_+(C_-D_)*t+(0, .05, 0)), .085, .06, rng.choice((TILES, (178, 92, 62), (156, 74, 50))), n=5)
    # bell tower over the north west corner of the narthex
    tu, tv, h = 5.6, -W+4.4, 2.1
    T = f.box(tu-h, tv-h, tu+h, tv+h)
    for a, b, o in edges(T):
        w = Wall(m, a, b, out=o)
        L = w.L
        course(w, 0, L, P, 14., [(L/2, 9.6, .7, 1.2, True)])
        w.window((L/2, 9.6, .7, 1.2, True), .33, cols=1, rows=(), frame=TIMBER_D)
        w.bar(-.15, L+.15, 13.8, 14.05, -.2, .25, TRAVERTINE)
        big = [(L*.28, 14.9, 1.05, 1.7, True), (L*.72, 14.9, 1.05, 1.7, True)]
        course(w, 0, L, 14.05, 18.2, big)
        for g in big:
            w.archivolt(g, BRICK, width=.18, d=.05, key=False)
            w.bar(g[0]-.52, g[0]+.52, 14.9, 15.6, -.1, -.02, TRAVERTINE)
        w.bar(-.2, L+.2, 18., 18.25, -.2, .35, TRAVERTINE)
        tip = at(tu, tv, 21.4)
        m.face([w.at(-.45, 18.25, .45), w.at(L+.45, 18.25, .45), tip], TILES, (w.n[0], .8, w.n[1]))
        for t in np.linspace(0, 1, 15)[1:-1]:
            e = np.array(w.at(-.45+(L+.9)*t, 18.28, .45))
            m.pipe(tuple(e), tuple(e+(np.array(tip)-e)*(1-abs(2*t-1))*.93), .07, .05, TILES, n=5)
    plate(m, T, 14., 14.1, LIME_D)
    x, _, z = at(tu, tv, 0)
    m.turned(x, z, [(.62, 15.5), (.5, 15.7), (.36, 16.4), (.2, 16.7), (.05, 16.75)], (150, 112, 56), n=14, mat=1)
    for base in (x, 21.3, z), (*at(uw-3.3, 0, R)[:1], R, at(uw-3.3, 0, R)[2]), (c[0], 7.8, c[1]):
        m.pipe(base, (base[0], base[1]+1.5, base[2]), .05, .05, (206, 166, 70), n=6, mat=1)
        m.block(base[0], base[1]+.95, base[2], .75, .09, .09, (206, 166, 70), yaw=a0+math.pi/2, mat=1)
    m.write("osm_175391004_Mother_of_God_Church", "Црква Пресвета Богородица", walls=[list(map(float, f(u, v))) for u, v in ((3., -W+2.6), (uw, -W+2.6), (uw, -B), (U, -B), (U, B), (uw, B), (uw, W-2.6), (3., W-2.6))])


BUILD = dict(history=history, literature=literature, interior=interior, police=police, clinic=clinic, revenue=revenue, business=business, college=complex_,
             riverschool=riverschool, kindergarten=kindergarten, parking=parking, sports=sports, sites=sites, petrol=petrol, pumps=pumps, link=link, booth=booth, church=church)

if __name__ == "__main__":
    river.BUILD = BUILD
    river.main()
