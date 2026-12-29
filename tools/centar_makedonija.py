"""Makedonija Street from the square to the old railway station, modelled from photographs of the years round 2014: grey slabs with
red and dark meander bands, lamps with two swan-neck arms, round benches about the plane trees, slatted bins, poster cases, bronze
passers-by, and the terraces of the cafes with chairs on which src/terraces.py seats the guests.

    python tools/centar_makedonija.py [--world data/cache/world] [paving] [street]

The northern part of the paving belongs to centar_ground.STREETS["makedonija"], which that tool leaves open. The photographs carry
no coordinates: single pieces stand where the trees, doors and paths of the game leave them room.
"""
import json
import math
import random

import numpy as np
import shapely as sh

import centar_ground as ground
import centar_kej as kej
import centar_river as river
import paving
import treegen
from centar_ground import DARK, polygons, triangles
from centar_river import IRON, Part, free
from square_kit import MeshBuilder, write_ultra_asset

LINE = np.array([(276, 170), (272, 179), (248, 252), (235, 292), (232, 302), (229, 311), (217, 354), (204, 392), (177, 466), (167, 495),
                 (152, 539), (121, 623), (108, 663)], float)
AT = np.r_[0, np.cumsum(np.hypot(*np.diff(LINE, axis=0).T))]
END = 389.                                                  # Dame Gruev Street: cars from here to the station
SLAB, RED, INLAY, COVER = (188, 186, 181), (166, 116, 104), (110, 106, 104), (92, 91, 89)
BRONZE, BRONZE_L, SLAT, STEEL, GLOBE = (112, 86, 52), (150, 118, 70), (92, 54, 27), (168, 172, 174), (255, 214, 150)
CANVAS = ((240, 238, 230), (240, 238, 230), (168, 30, 34), (26, 92, 60), (226, 204, 160), (44, 66, 92))


def frame(s):
    """(point, along, to the east side) at s metres from the square."""
    p, q = ([np.interp(s+d, AT, LINE[:, k]) for k in (0, 1)] for d in (-4, 4))
    t = np.subtract(q, p)
    t /= np.hypot(*t)
    return np.array([np.interp(s, AT, LINE[:, k]) for k in (0, 1)]), t, np.array([t[1], -t[0]])


def bend(g):
    """A shape in (s, v) laid along the street."""
    def at(q):
        return np.array([p+n*v for (p, _, n), v in ((frame(s), v) for s, v in q)])
    return sh.make_valid(sh.transform(sh.segmentize(g, 2.), at))


def houses(W):
    box = sh.LineString(LINE).buffer(60)
    return sh.union_all([sh.make_valid(sh.Polygon(b["ring"])) for b in W.buildings if box.intersects(sh.box(*b["bb"]))])


# ---------------------------------------------------------------------------------------------- slabs
def sidewalks():
    """The raised walks beside the asphalt of the last part, from the road mesh of the world."""
    W, line = river.W, sh.LineString([frame(s)[0] for s in np.arange(END+6, AT[-1]-2, 4.)])
    near, out = line.buffer(9), []
    for key, chunk in W.chunks.items():
        if 3 in chunk["m"] and near.intersects(sh.box(*np.multiply(key, W.chunk), *np.multiply(np.add(key, 1), W.chunk))):
            pos, _, col = (np.asarray(a) for a in W.mesh_arrays(*chunk["m"][3]))
            t = pos[:len(pos)//3*3].reshape(-1, 3, 3).astype(float)
            t = t[(col[:len(t)*3:3, :3] == (178, 172, 158)).all(1)]
            up = t[:, :, 1]-W.th_v(t[:, :, 0].ravel(), t[:, :, 2].ravel()).reshape(-1, 3)
            out += [p for p in sh.polygons(t[(abs(up-.205) < .025).all(1)][:, :, ::2]) if p.intersects(near)]
    return sh.union_all(out, grid_size=.002).buffer(.02).buffer(-.02) & near


def area(W, built, walks):
    line = sh.LineString(LINE)
    plaza = next(sh.make_valid(sh.Polygon(a["outer"])) for a in W.areas if a.get("id") == 22063733)
    north = ground.STREETS["makedonija"] & plaza
    south = bend(sh.box(146, -13, END-4, 13)) | bend(sh.box(146, 0, 236, 40)) | bend(sh.box(END, -12, AT[-1]-3, 12))
    drive = sh.union_all([sh.LineString(r["pts"]).buffer(r["w"]/2+(2.6 if r["id"] == 16544312 else 3.4), cap_style="flat") for r in W.roads
                          if r["drive"] and not r["tunnel"] and line.distance(sh.LineString(r["pts"])) < 60])
    green = sh.union_all([sh.make_valid(sh.Polygon(a["outer"])) for a in W.areas if a["kind"] in ("park", "grass", "parking") and south.intersects(sh.box(*a["bb"]))])
    pits = sh.union_all([sh.Point(t[0], t[1]).buffer(.7, quad_segs=3) for t, k in zip(W.trees, W.tree_keep) if k and t[3] != 255 and line.distance(sh.Point(t[0], t[1])) < 45])
    old = sh.union_all([sh.Polygon(p[0], p[1:]) for f in (ground.ROOT / "assets/buildings").glob("osm_square_ground_*/manifest.json") if "makedonija" not in f.parent.name
                        for a in json.loads(f.read_text(encoding="utf-8")) for p in a.get("pave", ())])
    g = ((north | south-green) - drive - walks.buffer(.05) - built.buffer(-.35) - pits - old).buffer(-.3).buffer(.3)
    return sh.union_all([p for p in polygons(g) if p.area > 6], grid_size=.002)


def pattern(whole):
    """[(outline, colour)]: two meanders of red stone along the street, frames of red and dark stone between them, covers of the shafts."""
    red, dark, iron = [], [], []
    key = sh.LineString([(0, 3.1), (5, 3.1), (5, 5.6), (9.6, 5.6), (9.6, 3.1), (14, 3.1)])
    for i, s in enumerate(np.arange(8., END, 14.)):
        for side, shift in ((1, 0), (-1, 7)):
            red.append(sh.transform(key, lambda q: np.column_stack((q[:, 0]+s+shift, q[:, 1]*side))).buffer(.24, cap_style="flat", join_style="mitre"))
        for c, w, h in ((s+3.2, 2.1, 1.35), (s+10.2, 1.2, 1.35)):
            box = lambda d: sh.box(c-w+d, -h+d, c+w-d, h-d)
            red.append(box(0)-box(.3))
            dark.append(box(.3)-box(.6))
        for d in (6.1, 7.1):
            red.append(sh.box(s+d, -3.1, s+d+.3, 3.1))
        dark += [sh.box(s+6.4, v, s+7.1, v+.62) for v in np.arange(-2.9, 2.6, .8)]
        iron.append(sh.box(s+12.6, 1.6, s+13.2, 2.2) if i % 2 else sh.Point(s+12.8, -1.8).buffer(.33, quad_segs=4))
        iron.append(sh.box(s+3., 4.2, s+3.9, 4.5))
    out, left = [], whole
    for shapes, colour in ((iron, COVER), (red, RED), (dark, INLAY)):
        g = sh.union_all([bend(q) for q in shapes], grid_size=.002) & left
        left = left - g
        out.append((g, colour))
    return [*out, (left, SLAB)]


def paved():
    W, S, made = river.W, river.W.chunk, []
    walks = sidewalks()
    whole = area(W, houses(W), walks)
    flat = [(*q, paving.LIFT/100) for q in pattern(whole)]+[(walks, SLAB, .222)]
    x0, z0, x1, z1 = (whole | walks).bounds
    for kx in range(math.floor(x0/S), math.floor(x1/S)+1):
        for kz in range(math.floor(z0/S), math.floor(z1/S)+1):
            box = sh.box(kx*S, kz*S, kx*S+S, kz*S+S)
            cx, cz = kx*S+S/2, kz*S+S/2
            m, pave = MeshBuilder(), [[[[round(a, 2) for a in q] for q in r.coords] for r in (p.exterior, *p.interiors)] for p in polygons(sh.set_precision(whole & box, .01))]
            open_ = [[[[round(a, 2) for a in q] for q in p.exterior.coords]] for p in polygons((walks & box).buffer(-.05), .3)]
            if not pave and not open_:
                continue
            for part, colour, lift in flat:
                for p in polygons(part & box, .003):
                    t = triangles(p, 2.5)
                    v = np.column_stack((t[:, :, 0].ravel()-cx, np.full(t.shape[0]*3, lift), t[:, :, 1].ravel()-cz))
                    m.add_mesh(v, np.arange(len(v)).reshape(-1, 3), colour, light=108)
            m.max_light = 179
            name = f"osm_square_ground_makedonija_{kx}_{kz}"
            write_ultra_asset(m, name, cx, cz, list(box.exterior.coords)[:-1], address="Улица Македонија", status="centar_ground",
                              elevation_mode="conform", extra={"pave": pave, **({"open": open_} if open_ else {})})
            made.append(name)
    print(f"{len(made)} parts, {whole.area:.0f} + {walks.area:.0f} m2 of sidewalks")


# ---------------------------------------------------------------------------------------------- furniture
def lamp(m, x, z, yaw):
    """Black cast post with a high and a low swan neck, each with a bell shade and a glass globe; yaw points to the high one."""
    y = river.W.ground_y(x, z)
    m.light += 1
    m.turned(x, z, [(.3, y-.1), (.3, y+.1), (.23, y+.18), (.2, y+.5), (.15, y+.62), (.15, y+1.25), (.11, y+1.38), (.075, y+1.5), (.06, y+6.7), (.03, y+6.85)],
             IRON, n=10, mat=1, cap_bot=False)
    for h in (.55, 1.32, 4.4, 5.4):
        m.turned(x, z, [(.09, y+h), (.17 if h < 2 else .1, y+h+.04), (.09, y+h+.08)], IRON, n=10, mat=1, cap_bot=False, cap_top=False)
    c, s = math.cos(yaw), math.sin(yaw)
    for side, h in ((1, 5.9), (-1, 4.7)):
        r = .58
        p = [(x, y+h-.5, z)] + [(x+side*c*(r-r*math.cos(a)), y+h+r*math.sin(a), z+side*s*(r-r*math.cos(a))) for a in np.linspace(0, math.pi*.95, 8)]
        for a, b in zip(p, p[1:]):
            m.pipe(a, b, .035, .032, IRON, n=6, mat=1, cap0=False, cap1=False)
        qx, qy, qz = p[-1]
        m.turned(qx, qz, [(.36, qy-.34), (.3, qy-.27), (.15, qy-.2), (.13, qy-.06), (.05, qy+.02)], IRON, n=12, mat=1, cap_bot=False)
        m.turned(qx, qz, [(.02, qy-.6), (.14, qy-.54), (.18, qy-.42), (.16, qy-.32)], GLOBE, n=10, mat=2, light=m.light, cap_bot=False, cap_top=False)
    m.shine(qx, qy-.45, qz)                                 # of the low arm alone: two lights on every post drown the street
    m.solid(x, z, .22, y-.3, y+6.6)


def round_bench(m, x, z):
    """Slatted ring with a back about a tree."""
    y = river.W.ground_y(x, z)
    for r in (.98, 1.1, 1.22, 1.34):
        m.turned(x, z, [(r+.05, y+.42), (r+.05, y+.46), (r-.05, y+.46), (r-.05, y+.42), (r+.05, y+.42)], SLAT, n=20, cap_bot=False, cap_top=False)
    for h, r in ((.56, .86), (.68, .83), (.8, .8)):
        m.turned(x, z, [(r+.02, y+h), (r+.01, y+h+.09), (r-.02, y+h+.09), (r-.02, y+h), (r+.02, y+h)], SLAT, n=20, cap_bot=False, cap_top=False)
    for k in range(8):
        a = math.tau*k/8
        c, s = math.cos(a), math.sin(a)
        at = lambda r, h: (x+c*r, y+h, z+s*r)
        for p, q in ((at(1.42, .0), at(1.3, .3)), (at(1.3, .3), at(.95, .4)), (at(.95, .4), at(.8, 0)), (at(.93, .4), at(.78, .9))):
            m.pipe(p, q, .028, .028, IRON, n=5, mat=1)
    m.solid(x, z, 1.35, y-.2, y+.46)
    m.solid(x, z, .85, y-.2, y+.9)


def bin_(m, x, z, yaw, n=1):
    """Slatted bins in a steel frame, one or a row of three for sorted waste."""
    y = river.W.ground_y(x, z)
    c, s = math.cos(yaw), math.sin(yaw)
    for k in range(n):
        px, pz = x+c*.5*(k-(n-1)/2), z+s*.5*(k-(n-1)/2)
        for i in range(8):
            h = y+.12+.09*i
            m.turned(px, pz, [(.21, h), (.23, h+.035), (.21, h+.07)], SLAT, n=10, cap_bot=False, cap_top=False)
        m.turned(px, pz, [(.19, y+.08), (.19, y+.86)], (48, 46, 44), n=10, cap_bot=False)
        m.turned(px, pz, [(.24, y+.84), (.24, y+.88), (.15, y+.9)], STEEL, n=12, mat=1, cap_bot=False, cap_top=False)
        for v in (-1, 1):
            m.pipe((px-s*.23*v, y, pz+c*.23*v), (px-s*.23*v, y+.86, pz+c*.23*v), .018, .018, STEEL, n=5, mat=1)
        m.solid(px, pz, .27, y-.2, y+.9)


def poster(m, x, z, yaw, rng):
    """Lit double-sided case with a picture poster: the sun over the arches of the Stone Bridge, or plain bands."""
    y = river.W.ground_y(x, z)
    c, s = math.cos(yaw), math.sin(yaw)
    m.light += 1
    m.block(x, y, z, 1.3, .3, .24, (70, 74, 78), yaw=yaw, mat=1)
    m.block(x, y+.3, z, 1.36, 1.95, .16, (58, 60, 63), yaw=yaw, mat=1)
    m.block(x, y+2.25, z, 1.4, .08, .22, (70, 74, 78), yaw=yaw, mat=1)
    sky, low, disc = rng.choice((((236, 190, 116), (62, 74, 108), (214, 74, 52)), ((120, 176, 196), (206, 196, 172), (246, 214, 110)), ((198, 46, 92), (52, 34, 66), (244, 204, 128))))
    for f in (1, -1):
        o = lambda u, h, d: (x+c*u*f-s*f*(.085+d), y+h, z+s*u*f+c*f*(.085+d))
        out = (-s*f, 0, c*f)
        kw = dict(light=m.light)
        m.face([o(-.58, 1.05, 0), o(.58, 1.05, 0), o(.58, 2.15, 0), o(-.58, 2.15, 0)], sky, out, **kw)
        m.face([o(-.58, .42, 0), o(.58, .42, 0), o(.58, 1.05, 0), o(-.58, 1.05, 0)], low, out, **kw)
        ring = [(.12+.24*math.cos(a), 1.62+.24*math.sin(a)) for a in np.linspace(0, math.tau, 15)]
        for a, b in zip(ring, ring[1:]):
            m.face([o(.12, 1.62, .004), o(*a, .004), o(*b, .004)], disc, out, **kw)
        for k in range(4):
            u = -.44+.29*k
            arch = [(u+.11*math.cos(a), .72+.2*math.sin(a)) for a in np.linspace(0, math.pi, 7)]
            for a, b in zip(arch, arch[1:]):
                m.face([o(u, .72, .004), o(*a, .004), o(*b, .004)], sky, out, **kw)
    for u in (-.45, 0, .45):
        m.solid(x+c*u, z+s*u, .22, y-.2, y+2.3)


def tree(m, x, z):
    """A plane tree of the game in an iron ring: the radius is chosen so that treegen.pick draws that species."""
    r = next(r for r in (3.4+.001*k for k in range(2000)) if treegen.pick(x, z, r, 1)[0] == "plane")
    m.trees.append([x, z, round(r, 3), 1])


def girl(m, x, z, yaw, rng, act, h=1.78):
    """Slender bronze woman: calling somebody on the phone, or out shopping with a bag."""
    y = river.W.ground_y(x, z)
    k, c, s = h/1.8, math.cos(yaw), math.sin(yaw)
    T = lambda f, u, v=0.: (x+(c*f-s*v)*k, y+.06+u*k, z+(s*f+c*v)*k)
    kw = dict(mat=1)
    m.turned(x, z, [(.42, y-.05), (.42, y+.04), (.34, y+.06)], BRONZE, n=12, mat=1, cap_bot=False)
    for v, f in ((-.075, .06), (.075, -.07)):
        m.pipe(T(f, .1, v), T(f*.5+.02, .5, v), .035*k, .055*k, BRONZE_L, n=8, **kw)
        m.pipe(T(f*.5+.02, .5, v), T(0, .92, v*.9), .055*k, .08*k, BRONZE_L, n=8, **kw)
        m.ball(T(f+.07, .06, v), (c, -.4, s), .11*k, .035*k, .04*k, BRONZE, st=4, sl=7, **kw)
        m.pipe(T(f-.03, .09, v), T(f-.04, 0, v), .02*k, .01*k, BRONZE, n=5, **kw)
    y0 = y+.06
    m.turned(x, z, [(.17*k, y0+.6*k), (.175*k, y0+.85*k), (.115*k, y0+1.08*k), (.15*k, y0+1.27*k), (.16*k, y0+1.37*k), (.06*k, y0+1.46*k)], BRONZE, n=14,
             scale_x=.75, yaw=yaw, cap_bot=False, cap_top=False, **kw)
    m.pipe(T(0, 1.42), T(.015, 1.56), .045*k, .042*k, BRONZE_L, n=7, **kw)
    m.ball(T(.03, 1.67), (0, 1, 0), .125*k, .095*k, .08*k, BRONZE_L, st=7, sl=10, **kw)
    m.ball(T(-.02, 1.7), (.3*c, 1, .3*s), .12*k, .1*k, .095*k, BRONZE, st=6, sl=9, **kw)
    for v in (-1, 1):
        up = act == "phone" and v < 0
        elbow = T(.08, 1.3, -.36) if up else T(-.02, 1.1, v*.25)
        hand = T(.05, 1.66, -.12) if up else T(.1, .88, v*.24) if act == "phone" or v > 0 else T(.3, 1.22, v*.2)
        m.pipe(T(0, 1.37, v*.16), elbow, .042*k, .035*k, BRONZE_L, n=7, **kw)
        m.pipe(elbow, hand, .034*k, .025*k, BRONZE_L, n=7, **kw)
        m.ball(hand, (0, 1, 0), .045*k, .03*k, .03*k, BRONZE_L, st=4, sl=6, **kw)
        if v > 0:
            b = T(.1, .5, .25)
            m.block(b[0], b[1], b[2], .3*k, .28*k, .1*k, BRONZE, yaw=yaw, **kw)
            m.pipe(hand, T(.1, .78, .25), .012, .012, BRONZE, n=4, **kw)
    m.solid(x, z, .3, y-.2, y+1.8)


def bull(m, x, z, yaw):
    """The bronze bull with lowered head."""
    y = river.W.ground_y(x, z)
    c, s = math.cos(yaw), math.sin(yaw)
    T = lambda f, u, v=0.: (x+c*f-s*v, y+u, z+s*f+c*v)
    D = lambda f, u: (c*f, u, s*f)
    kw = dict(mat=1)
    m.ball(T(-.1, 1.08), D(1, .06), 1.02, .47, .4, BRONZE, st=12, sl=16, **kw)
    m.ball(T(.62, 1.2), D(.7, .4), .58, .5, .4, BRONZE, st=10, sl=14, **kw)
    m.ball(T(-.92, 1.06), D(1, 0), .46, .46, .36, BRONZE, st=9, sl=14, **kw)
    m.pipe(T(.95, 1.14), T(1.38, .84), .32, .2, BRONZE, n=12, **kw)
    m.ball(T(1.46, .76), D(.6, -.7), .34, .19, .17, BRONZE_L, st=8, sl=12, **kw)
    m.ball(T(1.6, .55), D(.4, -.8), .13, .13, .12, BRONZE, st=6, sl=9, **kw)
    for v in (-1, 1):
        m.pipe(T(1.38, .92, v*.13), T(1.42, .98, v*.36), .06, .045, BRONZE_L, n=8, **kw)
        m.pipe(T(1.42, .98, v*.36), T(1.56, 1.16, v*.42), .045, .01, BRONZE_L, n=8, **kw)
        m.ball(T(1.3, .9, v*.25), D(0, .2), .05, .05, .13, BRONZE, st=4, sl=6, **kw)
        for f, k in ((.62, .1), (-.95, -.1)):
            m.pipe(T(f, 1., v*.22), T(f+k, .5, v*.24), .2, .1, BRONZE, n=9, **kw)
            m.pipe(T(f+k, .5, v*.24), T(f+k*.4, .1, v*.24), .09, .07, BRONZE_L, n=8, **kw)
            m.turned(*(lambda p: (p[0], p[2]))(T(f+k*.4+.03, 0, v*.24)), [(.11, y), (.08, y+.13)], BRONZE, n=8, cap_bot=False, **kw)
    m.pipe(T(-1.32, 1.24), T(-1.62, 1.5), .05, .035, BRONZE, n=7, **kw)
    m.pipe(T(-1.62, 1.5), T(-1.5, 1.9), .035, .025, BRONZE, n=7, **kw)
    m.ball(T(-1.42, 2.), D(.5, .8), .16, .06, .06, BRONZE_L, st=5, sl=7, **kw)
    for f in (-1., -.4, .2, .8, 1.35):
        m.solid(*(lambda p: (p[0], p[2]))(T(f, 0)), .42, y-.2, y+1.45 if f < 1 else y+1.05)


def wave(m, x, z, yaw):
    """The tall curved steel sheet before the old station, on a cobbled mound."""
    y = river.W.ground_y(x, z)
    c, s = math.cos(yaw), math.sin(yaw)
    m.turned(x, z, [(1.7, y-.15), (1.6, y+.12), (.8, y+.3)], (150, 146, 138), n=20, cap_bot=False)
    P = [(.5, .25, .55), (.42, .9, .36), (.05, 1.7, .42), (-.35, 2.6, .5), (-.5, 3.5, .52), (-.25, 4.4, .5), (.35, 5.2, .4), (1.05, 5.9, .06)]
    at = lambda f, u, v: (x+c*f-s*v, y+u, z+s*f+c*v)
    for (f0, h0, w0), (f1, h1, w1) in zip(P, P[1:]):
        for d in (.0, .14):
            for a in (0, 1):
                k = 1 if a else -1
                quad = [at(f0+d, h0, 0), at(f0+d+.22*k*0, h0, k*w0), at(f1+d, h1, k*w1), at(f1+d, h1, 0)]
                m.face(quad, STEEL, (c*(1 if d else -1), 0, s*(1 if d else -1)), mat=1)
        for k in (-1, 1):
            m.face([at(f0, h0, k*w0), at(f0+.14, h0, k*w0), at(f1+.14, h1, k*w1), at(f1, h1, k*w1)], (142, 146, 148), (-s*k, 0, c*k), mat=1)
    m.solid(x, z, .8, y-.2, y+3)


# ---------------------------------------------------------------------------------------------- terraces
class Cafe(kej.Terrace):
    """A terrace along the houses: u along the street, v towards the east side; remembers where its guests sit."""

    def __init__(self, m, rng):
        super().__init__(m, rng)
        self.canvas, self.tables = rng.choice(CANVAS), []

    def chair(self, u, v, turn):
        super().chair(u, v, turn)
        d = -kej.T*math.cos(turn)-kej.N*math.sin(turn)
        x, z = kej.at(u, v)
        self.tables[-1].append([round(float(q), 2) for q in (x, z, self.y(u, v), math.atan2(d[1], d[0]))])

    def table(self, u, v, seats=4):
        self.tables.append([])
        if super().table(u, v, seats):
            return True
        self.tables.pop()
        return False

    def menu(self, u, v):
        """Chalkboard with a list, no name on it."""
        x, z = kej.at(u, v)
        if not free(x, z, .35, .9):
            return
        self.box(u, v, 0, .62, .1, 1.05, (96, 62, 31))
        for o in (-.055, .055):
            self.box(u, v+o, .1, .52, .012, .86, (44, 48, 46))
            for k in range(6):
                self.box(u-.05*(k % 2), v+o*1.25, .82-.12*k, .36-.1*(k % 3), .01, .022, (222, 220, 208))
        self.solid(u, v, .3, 1.05)


def place(m, x, z, r):
    """Mark a spot as taken for all that comes later."""
    W = river.W
    y = float(W.th(x, z))
    W.pgrid.setdefault((int(x // W.cg), int(z // W.cg)), []).append((x, z, r, y-1, y+2))


def street():
    W = river.W
    built = houses(W)
    rng = random.Random(1912)
    parts = {}
    line = sh.LineString(LINE)
    from collections import Counter
    count = Counter()

    def part(s):
        k = min(3, int(s // 135))
        if k not in parts:
            parts[k] = m = Part(*frame(135*k+67)[0])
            m.trees, m.terraces = [], []
        return parts[k]

    def spot(s, v):
        p, t, n = frame(s)
        return (*(p+n*v), math.atan2(t[1], t[0]), n)

    def wall(s, side):
        p, _, n = frame(s)
        hit = sh.LineString([p, p+n*side*40]) & built
        return sh.Point(p).distance(hit) if not hit.is_empty else 40.

    ground_ = sh.union_all([sh.Polygon(q[0], q[1:]) for f in (ground.ROOT / "assets/buildings").glob("osm_square_ground_makedonija_*/manifest.json")
                            for a in json.loads(f.read_text(encoding="utf-8")) for q in a["pave"]])
    # the crates and bins of the built-in street go
    near, inner = W.points_near, ground_.buffer(-.2)
    W.points_near = lambda x, z, r: [p for p in near(x, z, r) if p[2] >= .5 or p[2] == .31 or not inner.contains(sh.Point(p[0], p[1]))]

    def row(s, side):
        """Distance from the middle of the row of lamps, trees and benches."""
        d = wall(s, side)
        return None if d < 7.2 else 5.2 if d > 9 else d-3.1

    # lamps first, then trees with their benches, the bronzes, the rest
    for i, s in enumerate(np.arange(14., AT[-1]-8, 24.)):
        for side in (1, -1):
            if s > END-6 and side < 0:
                continue
            v = 4.9 if s > END-6 else row(s, side)
            if s > END-6:
                v = 5.4
            if v is None:
                continue
            for d in (0, 1, -1, 2, -2, 3, -3, 4):
                x, z, yaw, n = spot(s+d+(0 if side > 0 else 3), side*v)
                if free(x, z, .3, 1.3) and built.distance(sh.Point(x, z)) > .8:
                    lamp(part(s), x, z, math.atan2(*(-side*n)[::-1]))
                    place(m, x, z, .31) if (m := part(s)) else None
                    count["lamps"] += 1
                    break
    old = [(t[0], t[1]) for t, k in zip(W.trees, W.tree_keep) if k and t[3] != 255 and line.distance(sh.Point(t[0], t[1])) < 7.5]
    trees = [(x, z, line.project(sh.Point(x, z))) for x, z in old]
    for s in np.arange(152., END-8, 9.5):
        for side in (1, -1):
            v = row(s, side)
            if v is None or any(abs(s-t) < 6 and math.dist(spot(s, side*v)[:2], (x, z)) < 6.5 for x, z, t in trees):
                continue
            x, z, *_ = spot(s, side*v)
            x, z = round(float(x), 2), round(float(z), 2)
            if free(x, z, .7, 2.) and built.distance(sh.Point(x, z)) > 2.6 and ground_.contains(sh.Point(x, z)):
                tree(part(s), x, z)
                place(None, x, z, .5)
                trees.append((x, z, s))
                count["trees"] += 1
    ringed = []
    for x, z, s in sorted(trees, key=lambda q: q[2]):
        if not 14 < s < END-6 or any(math.dist((x, z), q) < 17 for q in ringed) or not ground_.contains(sh.Point(x, z).buffer(.72).exterior):
            continue
        if all(math.dist((x, z), p[:2]) < .1 or math.dist((x, z), p[:2]) > 1.7+p[2] for p in W.points_near(x, z, 3)) and all(
                sh.LineString([e[:2], e[2:]]).distance(sh.Point(x, z)) > 1.75 for e in W.edges_near(x, z, 2.5)) and built.distance(sh.Point(x, z)) > 2.2:
            round_bench(part(s), x, z)
            place(None, x, z, 1.4)
            ringed.append((x, z))
            count["round benches"] += 1

    def put(s, side, r, draw, name, vs=None):
        for d in (0, .7, -.7, 1.5, -1.5, 2.4, -2.4, 3.3, -3.3):
            v = vs if vs is not None else row(s, side)
            if v is None:
                return False
            x, z, yaw, n = spot(s+d, side*v)
            if free(x, z, r, r+.9) and ground_.contains(sh.Point(x, z).buffer(r)):
                draw(part(s), x, z, yaw)
                place(None, x, z, r)
                count[name] += 1
                return True
        return False
    put(66, 1, 1.3, lambda m, x, z, a: bull(m, x, z, a+math.pi+.3), "bronzes", 3.6)
    put(98, -1, .5, lambda m, x, z, a: girl(m, x, z, a-1.2, rng, "phone"), "bronzes", 4.4)
    put(171, 1, .5, lambda m, x, z, a: girl(m, x, z, a+.4, rng, "shop"), "bronzes", 4.)
    put(172.6, 1, .5, lambda m, x, z, a: girl(m, x, z, a+math.pi-.3, rng, "shop", 1.7), "bronzes", 4.)
    for i, s in enumerate(np.arange(20., END-8, 7.3)):
        side = 1 if i % 2 else -1
        kind = i % 6
        if kind in (0, 3):
            put(s, side, .9, lambda m, x, z, a: river.bench(m, x, z, a if side > 0 else a+math.pi), "benches")
        elif kind == 1:
            put(s, side, .45, lambda m, x, z, a: bin_(m, x, z, a), "bins")
        elif kind == 4:
            put(s, side, .8, lambda m, x, z, a: bin_(m, x, z, a, 3), "bins")
        elif kind == 2:
            put(s, side, .7, lambda m, x, z, a: poster(m, x, z, a+math.pi/2, rng), "poster cases")
        else:
            put(s, side, .8, lambda m, x, z, a: river.planter(m, x, z, a, rng), "tubs")

    def post(m, x, z, yaw):
        y = W.ground_y(x, z)
        m.turned(x, z, [(.07, y-.1), (.06, y+.8), (.075, y+.84), (.04, y+.92)], IRON, n=8, mat=1, cap_bot=False)
        m.solid(x, z, .1, y-.2, y+.92)
    for s in (127.4, 150.5, 382.):                          # bollards keep the cars out at both ends of the walk
        for v in np.arange(-7.5, 7.6, 1.8):
            x, z, yaw, _ = spot(s, v)
            if ground_.contains(sh.Point(x, z)) and free(x, z, .1, .6):
                post(part(s), x, z, yaw)
                count["bollards"] += 1
    done = []
    for s, r in [(s, r) for r in (3.6, 2.7, 1.7) for s in np.arange(AT[-1]-12, AT[-1]-40, -2.)]:     # the steel wave: near the station, clear of the billboard
        for v in (6.5, 7.5, -7, -8.5, 9.):
            x, z, yaw, _ = spot(s, v)
            if not done and free(x, z, r, 2.2) and built.distance(sh.Point(x, z)) > 2:
                wave(part(s), x, z, yaw+math.pi/2)             # its curve is seen by those who walk the street
                place(None, x, z, 1.7)
                done.append((round(x), round(z)))
    print("steel wave", done)

    # terraces along the houses, with free doors and a lane between them
    for side in (1, -1):
        s = 20. if side > 0 else 26.
        while s < END-14:
            w = rng.choice((9.9, 9.9, 13.2, 6.6))
            d = [wall(s+q, side) for q in np.arange(0, w+.1, w/6)]
            d0 = min(d)
            m = part(s+w/2)
            if s < 127 < s+w or 127 < s < 150 or d0 > 12 or max(d)-d0 > 1.2 or d0 < 3.6:
                s += 2.
                continue
            p, kej.T, kej.N = frame(s+w/2)
            kej.A, kej.YAW = p, math.atan2(kej.T[1], kej.T[0])
            t, made = Cafe(m, rng), 0
            wide = d0 > 6.5
            for v in ((d0-1.75,) if d0 < 9.7 else (d0-1.75, d0-4.5)):
                for u in np.arange(-w/2+1.65, w/2-1., 3.3):
                    if t.table(u, side*(v if wide else d0-1.35), rng.choice((3, 4, 4)) if wide else 2):
                        made += 1
                        place(None, *kej.at(u, side*v), .8)
                        t.parasol(u+1.65, side*v, 1.6 if wide else 1.15)
            if made:
                front = side*(d0-3.45 if d0 < 9.7 else d0-6.2)
                if wide:
                    for u in np.arange(-w/2+1., w/2-.5, 2.9):
                        t.tub(u, front, 1.5)
                t.menu(-w/2-.3, front if wide else side*(d0-1.1))
                lane = side*(d0-2.9 if wide else d0-2.6)
                m.terraces.append({"walk": [round(float(q), 2) for u in (-w/2+.6, w/2-.6) for q in kej.at(u, lane)], "tables": t.tables})
                count["tables"] += made
                count["terraces"] += 1
                s += w+rng.choice((3., 4.2, 5.4))
            else:
                s += 3.
    for k, m in sorted(parts.items()):
        ring = [tuple(np.round(q, 2)) for q in bend(sh.box(135*k-4 if k else 0, -20, min(AT[-1], 135*k+139), 20)).envelope.exterior.coords][:-1]
        clear = [[[round(a, 1) for a in q] for q in p.exterior.coords] for p in polygons((ground_ & bend(sh.box(135*k, -9.6, min(AT[-1], 135*k+135), 9.6))).buffer(-.15).simplify(.2), 4)]
        extra = {"hide": [{"ring": r, "above": .1} for r in clear]}
        if k == 2:                                          # two loose beams on the church yard
            extra["hide"].append({"ring": [[189.4, 445.], [189.4, 449.], [193., 450.], [197., 442.], [192., 439.6]], "above": .03})
            extra["hide"].append({"ring": [[187.7, 445.2], [189.4, 447.4], [189.4, 445.], [188.2, 444.5]], "above": .03})
        if m.trees:
            extra["trees"] = m.trees
        if m.terraces:
            extra["terraces"] = m.terraces
        m.write(f"osm_square_makedonija_{k}", ring, "Улица Македонија", **extra)
    print(dict(count), sum(len(q) for m in parts.values() for t in m.terraces for q in t["tables"]), "chairs")


if __name__ == "__main__":
    river.BUILD = {"paving": paved, "street": street}
    river.main()
