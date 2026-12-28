"""The inside of the City Trade Centre: halls on three floors round two atriums, shops with their goods, escalators, six ways out.

    python tools/centar_gtc_inside.py [hall] [goods]        after centar_gtc.py mall, which leaves the doorways open

Plan coordinates are those of src/mall.py: a along the building, n across it. `hall` in the manifest of the first asset is what
src/gtchall.py needs for people, shops, escalators, the camera and the pigeons. The goods are an asset per floor, so that whatever
is loose stands clear of the floors and walls and breaks as one piece.
"""
import math
import random

import numpy as np
import shapely as sh

import centar_river as river
from centar_buildings import ring
from centar_facade import ROOT  # noqa: F401
import mall as plan

FLOORS, CEILS = (.3, 4.8, 9.3), (4.45, 8.95, 13.6)
WHITE, CREAM, STONE, TILE, TILE_D = (236, 233, 226), (226, 220, 206), (188, 184, 176), (206, 199, 186), (178, 170, 156)
STEEL, DARK, RUBBER, GLOW, WOOD, WOOD_D = (150, 154, 158), (62, 64, 68), (34, 34, 38), (255, 252, 240), (168, 126, 84), (116, 82, 54)
GREEN, SOIL, YELLOW = (70, 118, 58), (92, 70, 52), (226, 176, 34)
HALF, VOID = 8., 3.6                                        # half widths of the great hall and of its atriums
ATRIA = ((-88., -30.), (-10., 55.)), ((-77.4, -30.), (-10., 44.4))   # on the middle and the top floor
WELLS = sh.box(-88.4, -2.3, -80.2, 2.3), sh.box(47.2, -2.3, 55.4, 2.3)      # of the upper escalators, in the top floor
RISE = 7.8                                                  # run of an escalator
#               foot (a, n of the pair, floor) and the way it climbs along a
MOVING = ((-37.8, 0, 1), (-88., 1, 1), (-2.2, 0, -1), (55., 1, -1))
LANE = 1.05                                                 # of the up and the down side from the middle

KINDS = {                                                   # names, wall, floor, board, who sells
    "clothes": (("Бутик", "Детска мода", "Машка мода", "Дамска мода"), (232, 226, 218), WOOD, (54, 58, 66), 75),
    "shoes": (("Обувки", "Чевли и чанти"), (226, 214, 198), WOOD_D, (150, 44, 40), 2),
    "books": (("Книжарница",), (214, 200, 176), WOOD, (38, 84, 62), 49),
    "pharmacy": (("Аптека",), (240, 244, 242), (186, 198, 194), (30, 128, 78), 46),
    "phones": (("Мобилни телефони", "Електроника"), (222, 228, 234), (150, 156, 162), (28, 84, 150), 59),
    "jewels": (("Златара", "Часовници"), (70, 44, 48), (120, 96, 80), (66, 30, 38), 68),
    "flowers": (("Цвеќара",), (222, 232, 212), (170, 160, 140), (196, 74, 118), 51),
    "barber": (("Фризерски салон", "Козметички салон"), (238, 230, 232), (90, 92, 98), (122, 62, 122), 66),
    "toys": (("Играчки",), (246, 232, 170), (120, 170, 196), (224, 120, 34), 53),
    "cafe": (("Кафе", "Слаткарница"), (206, 180, 146), WOOD_D, (96, 58, 36), 63),
    "bakery": (("Пекара",), (238, 222, 190), (196, 176, 146), (206, 138, 42), 47),
    "sport": (("Спортска опрема",), (226, 230, 232), (110, 124, 128), (36, 96, 170), 54),
    "optics": (("Оптика",), (240, 242, 244), (200, 204, 208), (40, 130, 150), 22),
    "exchange": (("Менувачница",), (226, 224, 206), (150, 146, 136), (30, 92, 60), 22),
    "market": (("Маркет",), (240, 240, 236), (210, 208, 200), (188, 40, 38), 24),
    "gifts": (("Сувенири", "Везови и чипка"), (228, 206, 176), WOOD, (170, 60, 46), 52),
}
WORDS = ("Корзо Божур Лале Јасмин Перуника Галеб Ластовица Сонце Месечина Ѕвезда Бисер Коралот Кестен Липа Јавор Бреза Роса Зора Искра Виножито "
         "Пеперутка Калинка Ружа Невен Нарцис Маслинка Вишна Јагода Смоква Дуња Калина Бор Штрк Славеј Ѕуница Весна Есен Снегулка Чекор Мозаик "
         "Плоштад Кеј Мост Чаршија Атриум Скали Круг Агол Прозорец Фенер").split()


class Room(river.Part):
    """Everything in plan metres; `lit` faces shine in their own colour when it is dark."""

    def __init__(self, base):
        super().__init__(*plan.C)
        self.base, self.light = base, 1

    def pane(self, pts, col, out, light=1, **kw):
        """pts: (a, y, n); out likewise."""
        P = [plan.to_world(a, n) for a, _, n in pts]
        o = plan.CA*out[0]-plan.SA*out[2], out[1], plan.SA*out[0]+plan.CA*out[2]
        self.face([(x, y+self.base, z) for (x, z), (_, y, _) in zip(P, pts)], tuple(int(c) for c in col), o, light=light, **kw)

    def plate(self, area, y, col, up=1):
        for p in sh.get_parts(area).tolist():
            if p.geom_type == "Polygon" and p.area > .01:
                for t in sh.constrained_delaunay_triangles(p).geoms:
                    self.pane([(a, y, n) for a, n in t.exterior.coords[:3]], col, (0, up, 0))

    def writes(self, name, title, **extra):
        self.write(name, [plan.to_world(a, n) for a, n in ((-126, -41), (129, -41), (129, 57), (-126, 57))], title, inside=True, **extra)


class Front:
    """A rectangle of the plan seen from its open side: u along it, d inwards."""

    def __init__(self, m, a, n, along, inward, y):
        self.m, self.o, self.t, self.i, self.y = m, np.array((a, n), float), np.array(along, float), np.array(inward, float), y

    def at(self, u, v, d):
        a, n = self.o+self.t*u+self.i*d
        return a, self.y+v, n

    def out(self, u, v, d):
        a, n = self.t*u+self.i*d
        return a, v, n

    def box(self, u0, u1, v0, v1, d0, d1, col, skip="", **kw):
        """Faces: l r (u), b t (v), f k (d); those in `skip` cannot be seen."""
        dim = tuple(c*.8 for c in col)
        for s, P, o, c in (("l", ((u0, v0, d0), (u0, v0, d1), (u0, v1, d1), (u0, v1, d0)), (-1, 0, 0), dim),
                           ("r", ((u1, v0, d0), (u1, v0, d1), (u1, v1, d1), (u1, v1, d0)), (1, 0, 0), dim),
                           ("b", ((u0, v0, d0), (u1, v0, d0), (u1, v0, d1), (u0, v0, d1)), (0, -1, 0), dim),
                           ("t", ((u0, v1, d0), (u1, v1, d0), (u1, v1, d1), (u0, v1, d1)), (0, 1, 0), col),
                           ("f", ((u0, v0, d0), (u1, v0, d0), (u1, v1, d0), (u0, v1, d0)), (0, 0, -1), col),
                           ("k", ((u0, v0, d1), (u1, v0, d1), (u1, v1, d1), (u0, v1, d1)), (0, 0, 1), dim)):
            if s not in skip:
                self.m.pane([self.at(*p) for p in P], c, self.out(*o), **kw)

    def sheet(self, u0, u1, v0, v1, d, col, back=False, **kw):
        self.m.pane([self.at(*p) for p in ((u0, v0, d), (u1, v0, d), (u1, v1, d), (u0, v1, d))], col, self.out(0, 0, 1 if back else -1), **kw)

    def words(self, s, u, v, h, d, col, most=9.):
        """Flat letters that face the hall."""
        from PIL import Image, ImageDraw, ImageFont
        f = ImageFont.truetype(str(ROOT/"assets/fonts/DejaVuSans-Bold.ttf"), 24)
        x0, y0, x1, y1 = f.getbbox(s)
        im = Image.new("L", (x1-x0, y1-y0))
        ImageDraw.Draw(im).text((-x0, -y0), s, fill=255, font=f)
        a = np.asarray(im) > 110
        t, i = self.t, self.i
        if t[0]*i[1]-t[1]*i[0] > 0:                         # u runs to the left for somebody in the hall
            a = a[:, ::-1]
        a = a if t[0]*i[1]-t[1]*i[0] > 0 else a
        k = min(h/a.shape[0], most/a.shape[1])
        v += (h-k*a.shape[0])/2
        runs = {}
        for y in range(a.shape[0]+1):
            e = np.flatnonzero(np.diff(np.r_[0, a[y], 0])) if y < a.shape[0] else []
            now = {(int(p), int(q)): runs.get((int(p), int(q)), y) for p, q in zip(e[::2], e[1::2])}
            for (p, q), r in runs.items():
                if (p, q) not in now:
                    self.sheet(u+(p-a.shape[1]/2)*k, u+(q-a.shape[1]/2)*k, v+(a.shape[0]-y)*k, v+(a.shape[0]-r)*k, d, col)
            runs = now


# ------------------------------------------------------------------------------------------------------------------------ plan
def shell():
    """The building's shop walls in plan metres."""
    import centar_gtc
    return sh.Polygon([plan.to_local(*p) for p in centar_gtc.mall_plan()[2].exterior.coords])


def halls():
    """Open floor of the three storeys and the doorways [(name, outline, a, n of the sill, way out)]."""
    inside = shell()
    x0, y0, x1, y1 = inside.bounds
    ways = {"west": sh.box(x0-1, -3.2, -90, 3.2), "east": sh.box(60, -3.2, x1+1, 3.2), "north": sh.box(-24, -45, -16, 0),
            "south": sh.box(-24, 0, -16, y1+2), "quay": sh.box(58, y0-1, 64, 0), "park": sh.box(-114, 0, -108, 50)}
    great = sh.box(-98, -HALF, 68, HALF)
    low = sh.union_all([great, *ways.values()]) & inside
    low = max(sh.get_parts(low).tolist(), key=lambda p: p.area)
    voids = [[sh.box(a, -VOID, b, VOID) for a, b in floor] for floor in ATRIA]
    doors = []
    for name, way in ways.items():
        cut = way & inside.exterior.buffer(.01) & low.buffer(.1)
        a, n = np.array(max(sh.get_parts(cut).tolist(), key=lambda p: p.area).centroid.coords[0])
        o = {"west": (-1, 0), "east": (1, 0), "north": (0, -1), "quay": (0, -1), "south": (0, 1), "park": (0, 1)}[name]
        half = 2.6 if o[0] else (2.2 if name != "north" and name != "south" else 3.2)
        a, n = (a, 0.) if o[0] else ((way.bounds[0]+way.bounds[2])/2, n)
        t = np.array((o[1], o[0]))*half
        q = np.array((a, n))
        doors.append((name, sh.MultiPoint([q+t+np.array(o)*.9, q-t+np.array(o)*.9, q+t-np.array(o)*.9, q-t-np.array(o)*.9]).convex_hull, (a, n), o))
    return inside, [low, low-sh.union_all(voids[0]), great-sh.union_all([*voids[1], *WELLS])], voids, doors


def rows(level):
    """[(a, n of the front's left end, along, inward, length, depth)] of the shops of one floor."""
    E, W, N, S = (1, 0), (-1, 0), (0, -1), (0, 1)
    out = [((-98, -HALF), E, N, 35.2, 12.), ((-62.8, -HALF), E, N, 18.4, 4.8), ((18.3, -HALF), E, N, 39.7 if level < 2 else 49.7, 12.),
           ((0., -HALF), E, N, 18.3, 4.8)]
    if level == 2:
        return out+[((-44.4, -HALF), E, N, 44.4, 12.), ((-98, HALF), E, S, 166., 12.)]
    k = level                                               # upstairs there are no ramps before the doors
    return out+[
        ((-44.4, -HALF), E, N, 20.4, 12.), ((-16, -HALF), E, N, 16., 12.), ((-98, HALF), E, S, 74., 12.), ((-16, HALF), E, S, 84., 12.),
        ((-126+(1-k)*4, 3.2), E, S, 12-(1-k)*4, 10.6), ((-108, 3.2), E, S, 10., 10.6), ((-126+(1-k)*4, -3.2), E, N, 28-(1-k)*4, 5.6),
        ((68.6, -3.2), E, N, 54.4+k*5, 12.), ((68.2, 3.2), E, S, 54.8+k*5, 6.8),
        ((-24, -20.3), N, W, 9.+k*11, 9.6), ((-16, -20.3), N, E, 9.+k*11, 9.6),
        ((-24, 20.3), S, W, 27.5+k*8, 11.6), ((-16, 20.3), S, E, 27.5+k*8, 11.6),
        ((58, -20.3), N, W, 20.4, 9.6), ((58, -42.2), N, W, 24.+k*6, 3.2), ((64, -HALF), N, E, 58.+k*6, 3.4),
        ((-114, 14.2), S, W, 28., 9.6), ((-108, 14.2), S, E, 28., 9.6)]


def shops():
    """[(floor, a, n, along, inward, width, depth, kind, name)]"""
    rng = random.Random(1973)
    big = ["clothes", "shoes", "books", "phones", "cafe", "toys", "sport", "market", "gifts", "clothes", "pharmacy", "bakery"]
    small = ["jewels", "optics", "exchange", "barber", "flowers", "bakery", "gifts", "phones", "pharmacy", "shoes"]
    out, bags, used = [], {0: [], 1: []}, set()
    for level in range(3):
        for (a, n), along, inward, length, depth in rows(level):
            k = max(1, round(length/(9.2 if depth > 6 else 6.2)))
            for i in range(k):
                w = length/k
                pool = bags[depth > 6]
                if not pool:
                    pool += big if depth > 6 else small
                    rng.shuffle(pool)
                kind = pool.pop()
                word = rng.choice([x for x in WORDS if (kind, x) not in used] or WORDS)
                used.add((kind, word))
                p = np.array((a, n), float)+np.array(along)*w*i
                out.append((level, *p, along, inward, w, depth, kind, f"{rng.choice(KINDS[kind][0])} {word}"))
    return out


# ------------------------------------------------------------------------------------------------------------------------ hall
def outline_walls(area, skip):
    """Edges of an open floor that nothing else closes: [(a0, n0, a1, n1, inward)]"""
    for p in sh.get_parts(area).tolist():
        for r in (p.exterior, *p.interiors):
            for piece in sh.get_parts(sh.LineString(r.coords).segmentize(400)-skip).tolist():
                c = list(piece.coords)
                for a, b in zip(c, c[1:]):
                    e = np.subtract(b, a)
                    L = np.hypot(*e)
                    if L < .06:
                        continue
                    n = np.array((-e[1], e[0]))/L
                    if not area.contains(sh.Point(np.add(a, b)/2+n*.04)):
                        n = -n
                    yield a, b, n, L


def hall():
    base = float(np.mean(river.W.th_v(*np.array(ring(28212881)).T)))
    ground = lambda a, n: float(river.W.th_v(*[np.array([v]) for v in plan.to_world(a, n)], quay=0.)[0])-base+.05
    m = Room(base)
    rng = random.Random(28212881)
    inside, floors, voids, doors = halls()
    fronts = [[] for _ in range(3)]
    for s in shops():
        level, a, n, along, inward, w, depth, kind, name = s
        fronts[level].append(sh.LineString([(a, n), (a+along[0]*w, n+along[1]*w)]).buffer(.12, cap_style="flat"))
        store(m, s)
    gates = sh.union_all([g for _, g, _, _ in doors])
    slopes = []
    for name, g, (a, n), o in doors:                        # the ground floor slopes to the street at the doors
        h = ground(a+o[0]*.6, n+o[1]*.6)
        L = max(4., abs(FLOORS[0]-h)*8.5)
        half = 3.2 if o[0] else (4. if name in ("north", "south") else 3.)
        t = np.array((o[1], o[0]))
        P = lambda k, s: tuple(np.array((a, n))+np.array(o)*(.45-k)+t*s*half)
        slopes.append(sh.Polygon([P(-.6, -1.3), P(-.6, 1.3), P(L+.45, 1.3), P(L+.45, -1.3)]))
        parts = 6
        for k in range(parts):
            q = [P((L+.45)*(k+e)/parts, s)+(h+(FLOORS[0]-h)*max(0., (k+e)/parts*(L+.45)-.45)/L,) for e, s in ((0, -1), (0, 1), (1, 1), (1, -1))]
            m.pane([(x, y, z) for x, z, y in q], TILE_D if k % 2 else STONE, (0, 1, 0))
    for level, area in enumerate(floors):
        y, top = FLOORS[level], CEILS[level]
        walk = area-sh.union_all(slopes) if level == 0 else area
        x0, y0, x1, y1 = area.bounds
        for i in range(int((x1-x0)//3)+1):                  # tiles, with darker ones down the middle and at the crossings
            for j in range(int((y1-y0)//3)+1):
                t = sh.box(x0+i*3, y0+j*3, x0+i*3+3, y0+j*3+3) & walk
                if t.area > .02:
                    m.plate(t, y, TILE if (i+j) % 2 else (196, 188, 174))
        cover = sh.union_all([area, *WELLS]) if level == 2 else floors[level+1] & area
        lift = min(top, FLOORS[level+1]-.35) if level < 2 else top
        m.plate(cover, lift, WHITE, -1)
        for c in np.arange(x0+2, x1-1, 4.4):                # lamps in the ceilings
            for n in np.arange(y0+2, y1-1, 3.1):
                for a in (c, ):
                    if cover.buffer(-1.).contains(sh.Point(a, n)):
                        Front(m, a, n, (1, 0), (0, 1), lift).box(-.75, .75, -.07, 0, -.22, .22, GLOW, "t")
        shut = sh.union_all([*fronts[level], *([v.boundary.buffer(.05) for v in (*voids[level-1], *(WELLS if level == 2 else ()))] if level else []), *([gates] if level < 2 else [])])
        for a, b, n, L in outline_walls(area, shut):
            f = Front(m, *a, np.subtract(b, a)/L, -n, 0.)
            f.sheet(0, L, y-1.6 if level == 0 else y, lift, 0, CREAM)
            f.box(0, L, max(y, .3) if level else -.8, y+.14, -.03, 0, DARK, "bk")
            for k in range(int(L//5)):                      # posters without a maker
                u = (k+.5)*L/int(L//5)
                if level == 0 and area.boundary.distance(sh.Point(a)) < 9 and gates.distance(sh.Point(a)) < 14:
                    break
                c = [tuple(rng.randrange(60, 235) for _ in range(3)) for _ in range(3)]
                f.box(u-.75, u+.75, y+1., y+3., -.05, 0, WHITE, "k")
                f.sheet(u-.66, u+.66, y+1.1, y+2.9, -.06, c[0])
                f.sheet(u-.4, u+.4, y+1.5, y+2.5, -.07, c[1])
                f.sheet(u-.2, u+.2, y+1.8, y+2.2, -.08, c[2])
        if level < 2:                                       # over the doors and beside them
            for name, g, (a, n), o in doors:
                t = np.array((abs(o[1]), abs(o[0])))
                half = (g.bounds[2]-g.bounds[0])/2 if o[1] else (g.bounds[3]-g.bounds[1])/2
                beam = 2.75 if level else max(2.75, ground(a, n)-y+2.3)
                f = Front(m, *(np.array((a, n))-np.array(o)*.12), t, o, y)
                f.box(-half, half, beam+.2, lift-y, -.1, .1, CREAM, "t")
                f.box(-half, half, beam, beam+.2, -.14, .14, STEEL)
                if beam < 3.2:
                    f.box(-1.1, 1.1, beam+.35, beam+.8, -.16, -.1, (28, 120, 66), "k")
                    f.words("ИЗЛЕЗ", 0, beam+.42, .3, -.17, WHITE)
                for s in -1, 1:                             # the glass wings stand open against the jambs
                    f.box(s*half-.06, s*half+.06, -.9 if level == 0 else 0, beam+.2, -.14, .14, STEEL)
    # ---- the atriums: white parapets with planters, posts; the landings of the escalators stay open
    moving, landings = [], []
    for foot, level, way in MOVING:
        y0, y1 = FLOORS[level], FLOORS[level+1]
        landings.append((level, sh.box(*sorted((foot-way*1.2, foot+way*.6))[:1], -2.35, sorted((foot-way*1.2, foot+way*.6))[1], 2.35)))
        e = foot+way*RISE
        landings.append((level+1, sh.box(min(e-way*.6, e+way*1.2), -2.35, max(e-way*.6, e+way*1.2), 2.35)))
        for s, up in (-1, 1), (1, -1):
            p, q = (foot, y0), (e, y1)
            a, b = (p, q) if up > 0 else (q, p)
            x, z = plan.to_world(a[0], s*LANE)
            x1, z1 = plan.to_world(b[0], s*LANE)
            moving.append([round(float(v), 3) for v in (x, z, a[1]+base, x1, z1, b[1]+base, .72)])
    for level in 1, 2:
        y = FLOORS[level]
        free = sh.union_all([g for lv, g in landings if lv == level])
        for v in (*voids[level-1], *(WELLS if level == 2 else ())):
            for a, b, n, L in outline_walls(v, free):
                f = Front(m, *a, np.subtract(b, a)/L, -n, y)
                f.box(0, L, -.38, .86, 0, .12, WHITE, "")
                f.box(0, L, .98, 1.04, .02, .1, STEEL)
                for k in range(int(L//2)+1):
                    u = min(L-.05, .05+k*2.)
                    f.box(u-.03, u+.03, .86, .98, .03, .09, STEEL, "tb")
                for k in range(int(L//8) if v not in WELLS else 0):   # flower boxes hang into the atrium, as outside
                    u = (k+.5)*L/int(L//8)
                    f.box(u-1.3, u+1.3, .35, .8, -.34, 0, CREAM, "k")
                    for j in range(7):
                        c, r = tuple(int(g*rng.uniform(.75, 1.25)) for g in GREEN), rng.uniform(.14, .24)
                        q = plan.to_world(*np.array(f.at(u-1.1+j*.37, 0, -.17))[[0, 2]])
                        m.ball((q[0], y+base+.84, q[1]), (0, 1, 0), r, r*1.1, r, c, st=4, sl=6, light=1)
        for v in voids[1]:                                  # square columns between the floors
            if level == 1:
                a0, _, a1, _ = v.bounds
                for a in np.linspace(a0+.3, a1-.3, max(2, round((a1-a0)/11)+1)):
                    for s in -1, 1:
                        for lv in range(3):
                            Front(m, a, s*(VOID+.62), (1, 0), (0, 1), FLOORS[lv]).box(-.24, .24, 0, CEILS[lv]-FLOORS[lv], -.24, .24, STONE, "tb")
    for v in voids[1]:                                      # the skylights' curbs and white trusses
        for a, b, n, L in outline_walls(v, sh.Point(0, 900)):
            Front(m, *a, np.subtract(b, a)/L, -n, CEILS[2]).box(0, L, 0, 1.2, 0, .15, WHITE, "tk")
        a0, _, a1, _ = v.bounds
        for a in np.arange(a0+1.5, a1-1, 3.):
            f = Front(m, a, 0, (0, 1), (1, 0), CEILS[2])
            f.box(-VOID, VOID, .75, .95, -.05, .05, WHITE)
            for s in -1, 1:
                m.pane([f.at(s*VOID, .95, -.04), f.at(0, 2.05, -.04), f.at(0, 2.2, -.04), f.at(s*VOID, 1.1, -.04)], WHITE, f.out(0, 0, -1))
                m.pane([f.at(s*VOID, .95, .04), f.at(0, 2.05, .04), f.at(0, 2.2, .04), f.at(s*VOID, 1.1, .04)], WHITE, f.out(0, 0, 1))
                m.pane([f.at(s*VOID, .95, -.04), f.at(s*VOID, .95, .04), f.at(0, 2.05, .04), f.at(0, 2.05, -.04)], CREAM, f.out(-s, -1, 0))
            f.box(-.04, .04, .95, 2.05, -.04, .04, WHITE, "tb")
    line = lambda pts, y: [[*(round(float(v), 2) for v in plan.to_world(a, n)), round(y+base, 2)] for a, n in pts]
    lanes = [line(((-96, -5.8), (66, -5.8), (66, 5.8), (-96, 5.8)), y) for y in FLOORS]        # closed walks of the visitors
    for y in FLOORS[:2]:
        lanes += [line(((-20, -28), (-18.2, 30), (-21.8, 30)), y), line(((60, -60), (62, -60), (62, 5), (60, 5)), y),
                  line(((-100, -1.6), (-121, -1.6), (-121, 1.6), (-100, 1.6)), y), line(((70, 1.6), (121, 1.6), (121, -1.6), (70, -1.6)), y),
                  line(((-111.9, 1), (-110, 1), (-110, 40), (-111.9, 40)), y)]
    for k in 0, 2:                                          # and those who ride up and down again
        foot, _, way = MOVING[k]
        e = foot+way*RISE
        lanes.append(line(((foot-way*3, -LANE), (foot, -LANE)), FLOORS[0])+line(((e, -LANE), (e+way*2.5, -LANE), (e+way*2.5, LANE), (e, LANE)), FLOORS[1])
                     + line(((foot, LANE), (foot-way*3, LANE)), FLOORS[0]))
    for k in 1, 3:
        foot, _, way = MOVING[k]
        e = foot+way*RISE
        lanes.append(line(((foot-way*3, -LANE), (foot, -LANE)), FLOORS[1])+line(((e, -LANE), (e+way*2.5, -LANE), (e+way*2.5, LANE), (e, LANE)), FLOORS[2])
                     + line(((foot, LANE), (foot-way*3, LANE)), FLOORS[1]))
    perch = [[*(round(float(v), 2) for v in plan.to_world(a, n)), round(y+base, 2)] for y, a, n in
             [(FLOORS[0], a, n) for a in (-80, -66, -52, 10, 24, 38, 60) for n in (-1.5, 1.5)]
             + [(FLOORS[lv]+1.05, a, s*(VOID+.06)) for lv in (1, 2) for a in (-74, -55, -41, 3, 20, 33, 44) for s in (-1, 1)]
             + [(CEILS[2]+.96, a+1.5, n) for v in ATRIA[1] for a in np.arange(v[0], v[1]-3, 9.) for n in (-1.8, 1.2)]]
    solid = [list(map(lambda p: [round(float(v), 2) for v in plan.to_world(*p)], sh.Polygon(p).exterior.coords[:-1])) for p in ()]
    sold = [{"x": x, "z": z, "y": round(FLOORS[s[0]]+base, 2), "h": round(h, 2), "kind": s[7], "name": s[8], "seller": KINDS[s[7]][4], "at": at, "seats": seats}
            for s, (x, z, h, at, seats) in ((s, stand(s, base)) for s in shops())]
    area = lambda p: [[[round(float(v), 2) for v in plan.to_world(*c)] for c in r.coords[:-1]] for r in (p.exterior, *p.interiors)]
    rooms = [sh.union_all([floors[lv], *(sh.Polygon([np.array((s[1], s[2]))+np.array(s[3])*u*s[5]+np.array(s[4])*(d*s[6]-(1-d)*.3) for u, d in ((0, 0), (1, 0), (1, 1), (0, 1))])
                                         for s in shops() if s[0] == lv)]) for lv in range(3)]
    m.writes("osm_square_gtc_inside", "Градски трговски центар: внатре",
             dig=[[[[round(float(v), 2) for v in plan.to_world(*c)] for c in inside.buffer(-1.6, join_style="mitre").exterior.coords[:-1]], round(base+FLOORS[0]-.3, 2)]],
             hall={"floors": [round(v+base, 2) for v in FLOORS], "ceilings": [round(v+base, 2) for v in (*CEILS[:2], CEILS[2])], "rooms": [area(max(sh.get_parts(r.buffer(.05).buffer(-.05)).tolist(), key=lambda p: p.area)) for r in rooms],
                   "voids": [[area(v)[0] for v in vs] for vs in (voids[0], (*voids[1], *WELLS))], "moving": moving, "lanes": lanes, "shops": sold, "perches": perch,
                   "doors": [[*(round(float(v), 2) for v in plan.to_world(a, n)), *(round(float(v), 3) for v in np.subtract(plan.to_world(a+o[0], n+o[1]), plan.to_world(a, n)))]
                             for _, _, (a, n), o in doors]})


def lifts():
    """The still parts of the escalators; their steps are drawn by src/gtchall.py. The rails stop people by thin posts."""
    base = float(np.mean(river.W.th_v(*np.array(ring(28212881)).T)))
    m = Room(base)
    for foot, level, way in MOVING:
        y0, y1 = FLOORS[level], FLOORS[level+1]
        for s in -2.02, 0., 2.02:
            f = Front(m, foot, s-.07, (way, 0), (0, 1), y0)
            for u in np.arange(-.9, RISE+.95, .3):
                a, y, n = f.at(u, min(1, max(0, (u-.5)/(RISE-1.5)))*(y1-y0), .07)
                m.solid(*plan.to_world(a, n), .08, y+base-.3, y+base+.95)
            slope = (y1-y0)/RISE
            P = sh.Polygon([(-.9, 0), (.6, 0), (RISE-.9, y1-y0-.45), (RISE+.9, y1-y0-.35), (RISE+.9, y1-y0+.95), (RISE-1, y1-y0+.95), (.5, .95), (-.9, .95)])
            for d, back in (0, -1), (.14, 1):
                for t in sh.constrained_delaunay_triangles(P).geoms:
                    m.pane([f.at(u, v, d) for u, v in t.exterior.coords[:3]], (204, 212, 216), f.out(0, 0, back))
            c = list(P.exterior.coords)
            mid = P.centroid
            for (u0, v0), (u1, v1) in zip(c, c[1:]):
                o = np.array((v1-v0, u0-u1))
                if P.contains(sh.Point((u0+u1)/2+o[0]*.01/np.hypot(*o), (v0+v1)/2+o[1]*.01/np.hypot(*o))):
                    o = -o
                rail = o[1] > 0
                m.pane([f.at(u0, v0, -.05 if rail else 0), f.at(u1, v1, -.05 if rail else 0), f.at(u1, v1, .19 if rail else .14), f.at(u0, v0, .19 if rail else .14)],
                       RUBBER if rail else STEEL, f.out(o[0], o[1], 0))
        for s in -1, 1:                                     # the soffit and the comb plates
            f = Front(m, foot, s*LANE-.95, (way, 0), (0, 1), y0)
            for u0, v0, u1, v1 in (.6, 0, RISE-.9, y1-y0-.45), (RISE-.9, y1-y0-.45, RISE, y1-y0-.4):
                m.pane([f.at(u0, v0, 0), f.at(u1, v1, 0), f.at(u1, v1, 1.9), f.at(u0, v0, 1.9)], (214, 214, 210), f.out(v1-v0, u0-u1, 0))
            f.box(-.9, 0, 0, .015, 0, 1.9, STEEL, "b")
            f.box(RISE, RISE+.9, y1-y0, y1-y0+.015, 0, 1.9, STEEL, "b")
            for u0, u1 in (-.12, 0), (RISE, RISE+.12):
                f.box(u0, u1, (0 if u0 < 1 else y1-y0)+.015, (0 if u0 < 1 else y1-y0)+.02, 0, 1.9, YELLOW, "b")
    m.writes("osm_square_gtc_lifts", "Градски трговски центар: подвижни скали", noShape=True)


def desk(s):
    """(u, d of the counter's middle, its half length) in a shop."""
    w, depth, kind = s[5:8]
    if depth < 6:
        return w/2, depth-(1.15 if depth < 4 else 1.7), min(1.1, w/2-1.2)
    if kind in ("cafe", "bakery", "exchange", "jewels"):
        return w/2, depth-2.1, min(1.9, w/2-.9)
    return w-1.7, depth-1.7, 1.05


def stand(s, base):
    """Where the seller stands, his heading, the customer's place and the seats of a café."""
    level, a, n, along, inward, w, depth, kind, name = s
    f = Front(None, a, n, along, inward, 0)
    u, d, _ = desk(s)
    P = lambda u, d: [round(float(v), 2) for v in plan.to_world(*np.array(f.at(u, 0, d))[[0, 2]])]
    x, z = P(u, d+(.6 if depth < 4 else .85))
    at = P(u, d-.95)
    seats = [[*P(tu+dx, td), round(math.atan2(*np.subtract(P(tu, td), P(tu+dx, td))[::-1]), 2)] for tu, td in tables(s) for dx in (-.72, .72)]
    return x, z, math.atan2(at[1]-z, at[0]-x), at, seats


def tables(s):
    w, depth, kind = s[5:8]
    return [(u, d) for d in np.arange(2.6, depth-3.6, 2.5) for u in np.arange(1.5, w-1, 2.4) if abs(u-w/2) > 1.4] if kind == "cafe" else []


# ------------------------------------------------------------------------------------------------------------------------ shops
def store(m, s):
    """The room of a shop: party walls, floor, ceiling, open front between two windows, the board with its name."""
    level, a, n, along, inward, w, depth, kind, name = s
    _, wall, floor, board, _ = KINDS[kind]
    y = FLOORS[level]
    H = min(CEILS[level], FLOORS[level+1]-.35 if level < 2 else 99)-y
    f = Front(m, a, n, along, inward, y)
    seat = lambda u0, u1, d0, d1, v, col, up: m.pane([f.at(u, v, d) for u, d in ((u0, d0), (u1, d0), (u1, d1), (u0, d1))], col, (0, up, 0))
    seat(0, w, 0, depth, 0, floor, 1)
    seat(0, w, 0, depth, H, WHITE, -1)
    f.sheet(0, w, 0, H, depth, wall)
    for u, o in (.07, 1), (w-.07, -1):
        m.pane([f.at(u, 0, 0), f.at(u, 0, depth), f.at(u, H, depth), f.at(u, H, 0)], tuple(c*.92 for c in wall), f.out(o, 0, 0))
    for u in 0, w:
        f.box(max(0, u-.16), min(w, u+.16), 0, H, -.06, .12, STONE, "tb")
    f.box(0, w, H-1.05, H, -.1, .1, board, "t")
    f.box(0, w, H-1.1, H-1.05, -.14, .14, STEEL, "t")
    bright = sum(board) > 480
    f.words(name, w/2, H-.8, .5, -.135, (40, 40, 44) if bright else (252, 246, 228), w-.8)
    for d in np.arange(1.6, depth-.6, 2.7):
        f.box(w*.22, w*.78, H-.06, H, d-.16, d+.16, GLOW, "t")
    gap = min(3.2, w*.42)                                   # the way in
    for u0, u1 in (.16, (w-gap)/2), ((w+gap)/2, w-.16):
        if kind in ("cafe", "market", "bakery") and u0 > w/2:
            continue
        f.box(u0, u1, 0, .42, -.05, .75, tuple(c*.7 for c in floor), "b")
        for u in (u0+.03, u1-.03):
            f.box(u-.03, u+.03, .42, H-1.1, -.03, .03, STEEL, "tb")
        for u in np.arange(u0+.2, u1, .5):                  # clear glass: nothing to see, something to bump into
            x, z = plan.to_world(*np.array(f.at(u, 0, 0))[[0, 2]])
            m.solid(x, z, .14, y+m.base+.3, y+m.base+H-1.1)


def goods():
    base = float(np.mean(river.W.th_v(*np.array(ring(28212881)).T)))
    every = shops()
    for level in range(3):
        m = Room(base)
        for i, s in enumerate(every):
            if s[0] == level:
                furnish(m, s, random.Random(i*7+1))
        y = FLOORS[level]
        rng = random.Random(level)
        for a in (-68, -46, 12, 30) if level == 0 else ():      # benches and tubs in the atriums
            f = Front(m, a, 0, (1, 0), (0, 1), y)
            for s in -1, 1:
                f.box(-1.1, 1.1, .4, .48, s*.55-.22, s*.55+.22, WOOD)
                for u in -.9, .9:
                    f.box(u-.05, u+.05, 0, .4, s*.55-.18, s*.55+.18, DARK, "tb")
            tub(m, a+3.4, 0, y, rng, 2.4)
        for a, n in ((-96, 0), (-24, 0), (-16, 0), (65, 0), (-20, 17), (61, -35), (-111, 20)) if level < 2 else ((-94, 0), (-20, 0), (62, 0)):
            tub(m, a, n+(1.8 if n == 0 else 0), y, rng, 1.7)
        m.writes(f"osm_square_gtc_goods_{level}", "Градски трговски центар: дуќани")


def tub(m, a, n, y, rng, h):
    x, z = plan.to_world(a, n)
    y += m.base
    m.turned(x, z, [(.3, y), (.42, y+.5), (.45, y+.55), (.38, y+.55)], WHITE, n=10, cap_top=False, light=1)
    m.turned(x, z, [(.39, y+.5), (.01, y+.52)], SOIL, n=10, light=1)
    m.pipe((x, y+.5, z), (x, y+h*.7, z), .05, .03, WOOD_D, n=5, light=1)
    for k in range(22):
        r, t, e = rng.uniform(.14, .26), k*2.4, .42*math.sin(math.pi*(k+1)/24)
        tone = rng.uniform(.75, 1.25)
        m.ball((x+e*math.cos(t), y+h*(.48+.5*k/22), z+e*math.sin(t)), (0, 1, 0), r, r*.8, r, tuple(int(c*tone) for c in GREEN), st=4, sl=6, light=1)


def furnish(m, s, rng):
    level, a, n, along, inward, w, depth, kind, name = s
    f = Front(m, a, n, along, inward, FLOORS[level])
    any_ = lambda lo=60, hi=240: tuple(rng.randrange(lo, hi) for _ in range(3))
    u, d, half = desk(s)
    col = tuple(int(c*.9) for c in KINDS[kind][3])

    def shelves(u0, u1, d0, d1, fill, col=WOOD, levels=(.35, .95, 1.55, 2.1), top=2.5):
        """A rack against a wall, full of goods."""
        f.box(u0, u1, 0, .12, d0, d1, col, "b")
        f.box(u0, u1, top-.05, top, d0, d1, col)
        for e0, e1 in (u0, u0+.05), (u1-.05, u1):
            f.box(e0, e1, 0, top, d0, d1, col, "tb")
        for v in levels:
            f.box(u0, u1, v-.04, v, d0, d1, col, "lr")
            fill(u0+.08, u1-.08, v, d0+.04, d1-.06)

    def boxes(size=.3, tall=(.18, .42), pal=None):
        def fill(u0, u1, v, d0, d1):
            e = u0
            while e < u1-.1:
                b = min(u1, e+rng.uniform(.7, 1.5)*size)
                f.box(e, b-.03, v, v+rng.uniform(*tall), d0, d1, rng.choice(pal) if pal else any_(), "bk")
                e = b
        return fill

    def spot(u, d, v):
        x, z = plan.to_world(*np.array(f.at(u, 0, d))[[0, 2]])
        return x, FLOORS[level]+m.base+v, z

    def pot(u, d, v, rows, col, n=8):
        x, y, z = spot(u, d, v)
        m.turned(x, z, [(r, y+h) for r, h in rows], col, n=n, light=1)

    def show(u, d, v):
        """One thing on show in the window, about a foot high."""
        c = any_()
        if kind == "shoes":
            c = rng.choice(((36, 32, 32), (130, 78, 44), (228, 226, 222), (176, 40, 44), (60, 78, 120)))
            for e in -.09, .09:
                f.box(u+e-.05, u+e+.05, v, v+.03, d-.15, d+.15, (40, 36, 34), "b")
                f.box(u+e-.045, u+e+.045, v+.03, v+.08, d-.14, d+.14, c, "b")
                f.box(u+e-.045, u+e+.045, v+.08, v+.15, d+.02, d+.14, c, "b")
        elif kind == "books":
            for e in -.15, 0., .15:
                f.box(u+e-.06, u+e+.06, v, v+rng.uniform(.2, .28), d+abs(e)*.4-.02, d+abs(e)*.4+.02, any_(), "b")
        elif kind == "phones":
            f.box(u-.1, u+.1, v, v+.02, d-.06, d+.06, STEEL, "b")
            f.box(u-.07, u+.07, v+.02, v+.27, d-.012, d+.012, RUBBER, "b")
            f.sheet(u-.06, u+.06, v+.04, v+.25, d-.014, rng.choice(((90, 170, 230), (120, 210, 160), (240, 170, 90))))
        elif kind == "pharmacy":
            for e, r in (-.12, .04), (0., .055), (.13, .035):
                q = rng.uniform(.14, .22)
                pot(u+e, d, v, [(r, 0), (r, q), (r*.5, q+.02), (r*.5, q+.05)], rng.choice(((240, 242, 240), (126, 70, 34), (90, 150, 210), (120, 190, 150))))
        elif kind == "jewels":
            pot(u, d, v, [(.1, 0), (.13, .12), (.05, .2), (.045, .3)], (60, 40, 50))
            pot(u, d, v, [(.135, .1), (.12, .14)], (236, 196, 70), 10)
        elif kind == "optics":
            f.box(u-.16, u+.16, v, v+.05, d-.1, d+.1, WHITE, "b")
            for e in -.075, .075:
                f.box(u+e-.055, u+e+.055, v+.08, v+.16, d-.02, d-.005, (40, 40, 46))
            f.box(u-.03, u+.03, v+.12, v+.14, d-.02, d-.005, (40, 40, 46))
        elif kind == "gifts":
            pot(u, d, v, [(.06, 0), (.12, .1), (.1, .2), (.04, .28), (.06, .34)], rng.choice(((178, 92, 52), (60, 90, 140), (196, 160, 70), (150, 40, 40))))
        elif kind == "sport":
            x, y, z = spot(u, d, v)
            m.ball((x, y+.12, z), (0, 1, 0), .12, .12, .12, rng.choice(((236, 120, 40), (240, 240, 236), (220, 226, 60))), st=6, sl=9, light=1)
        elif kind == "toys" and rng.random() < .5:           # a teddy bear
            x, y, z = spot(u, d, v)
            c = rng.choice(((170, 116, 64), (214, 170, 120), (236, 196, 206)))
            for dy, r in (.11, .11), (.27, .08):
                m.ball((x, y+dy, z), (0, 1, 0), r, r, r, c, st=5, sl=7, light=1)
            for e in -.06, .06:
                q = spot(u+e, d, v+.35)
                m.ball(q, (0, 1, 0), .03, .03, .03, c, st=3, sl=5, light=1)
                m.ball(spot(u+e*1.5, d-.09, v+.03), (0, 1, 0), .04, .04, .04, c, st=3, sl=5, light=1)
        else:
            f.box(u-.13, u+.13, v, v+.2, d-.1, d+.1, c, "b")
            f.box(u-.02, u+.02, v, v+.205, d-.105, d+.105, WHITE, "b")

    def mannequin(u, d, y=.42):
        c = any_(30, 230)
        f.box(u-.16, u+.16, y, y+.04, d-.16, d+.16, STEEL, "b")
        skin, trousers = (222, 206, 190), any_(30, 110)
        if rng.random() < .45:                               # a dress
            for e in -.06, .06:
                m.pipe(spot(u+e, d, y+.03), spot(u+e, d, y+.6), .035, .05, skin, n=6, light=1)
            pot(u, d, y, [(.25, .5), (.2, .7), (.12, .98), (.16, 1.2), (.15, 1.36), (.05, 1.44)], c, 9)
        else:
            for e in -.075, .075:
                m.pipe(spot(u+e, d, y+.03), spot(u+e, d, y+.88), .055, .08, trousers, n=6, light=1)
            pot(u, d, y, [(.165, .78), (.14, 1.), (.18, 1.26), (.16, 1.38), (.05, 1.45)], c, 9)
        for e in -1, 1:
            m.pipe(spot(u+e*.17, d, y+1.36), spot(u+e*.25, d-.04, y+1.06), .05, .042, c, n=6, light=1)
            m.pipe(spot(u+e*.25, d-.04, y+1.06), spot(u+e*.2, d-.13, y+.82), .036, .03, skin, n=6, light=1)
        pot(u, d, y, [(.042, 1.42), (.04, 1.54)], skin, 6)
        m.ball(spot(u, d-.01, y+1.62), (0, 1, 0), .085, .115, .095, skin, st=6, sl=8, light=1)

    def rail(u0, u1, d):
        """Clothes on a stand."""
        for e in u0, u1:
            f.box(e-.02, e+.02, 0, 1.5, d-.02, d+.02, STEEL, "tb")
            f.box(e-.03, e+.03, 0, .04, d-.28, d+.28, STEEL, "b")
        f.box(u0, u1, 1.48, 1.52, d-.02, d+.02, STEEL)
        for e in np.arange(u0+.1, u1-.05, .16):
            f.box(e, e+.07, rng.uniform(.45, .8), 1.44, d-.2, d+.2, any_(30, 235), "b")

    def aisle(size, tall, rack=WOOD, pal=None):
        """Shelves along the left wall."""
        d0, d1 = 1.3, depth-1.2
        for v in 0., .5, 1., 1.5, 2.:
            f.box(.1, .48, v, v+.04, d0, d1, rack, "lb")
            e = d0+.05
            while v < 2. and e < d1-.2:
                b = min(d1-.05, e+rng.uniform(.7, 1.5)*size)
                f.box(.12, rng.uniform(.38, .45), v+.04, v+.04+rng.uniform(*tall), e, b-.04, rng.choice(pal) if pal else any_(), "lbk")
                e = b
        for e in np.linspace(d0, d1, max(2, round((d1-d0)/2)+1)):
            f.box(.1, .5, 0, 2.05, e-.025, e+.025, rack, "lb")

    f.box(.12, w-.12, 0, .1, depth-.03, depth, DARK, "bk")    # skirting
    if depth > 6 and kind in ("books", "market", "pharmacy", "toys", "shoes", "gifts"):
        aisle(*{"books": (.45, (.24, .34)), "market": (.4, (.2, .36)), "pharmacy": (.36, (.12, .26), WHITE, [(238, 240, 240), (120, 190, 150), (90, 150, 210)]),
                "toys": (.6, (.2, .4), WHITE), "shoes": (.4, (.12, .2), WHITE, [(40, 34, 32), (120, 74, 44), (226, 224, 220), (150, 40, 44), (60, 74, 110)]),
                "gifts": (.5, (.12, .36))}[kind])
    # the counter with its till and the shelves behind the seller
    f.box(u-half, u+half, 0, .9, d-.3, d+.3, col, "b")
    f.box(u-half-.05, u+half+.05, .9, .96, d-.36, d+.36, (226, 222, 214), "")
    f.box(u+half-.5, u+half-.1, .96, 1.24, d-.16, d+.16, DARK, "b")
    f.sheet(u+half-.46, u+half-.14, 1.02, 1.2, d+.165, (120, 190, 230), back=True)
    pal = None
    if kind in ("clothes", "gifts"):
        for e in np.arange(1.5, depth-3.4, 1.7):
            rail(.8, min(2.6, w/2-.5), e+.4)
            if e < d-2.6:
                rail(w-min(2.6, w/2-.5), w-.8, e+.4)
        shelves(.5, max(1.8, u-half-1.2), depth-.45, depth-.02, boxes(.5, (.1, .3)))
        f.box(.12, .16, .3, 2.1, 1.2, 2., (150, 176, 188), "l")
    elif kind == "shoes":
        shelves(.4, max(2., u-half-1.2), depth-.42, depth-.02, boxes(.34, (.1, .2), [(40, 34, 32), (120, 74, 44), (226, 224, 220), (150, 40, 44), (60, 74, 110)]))
        for e in np.arange(1.4, depth-3.4, 2.4):
            f.box(w/2-2.3, w/2-.7, .38, .46, e+.3, e+.75, (150, 60, 56))
            for q in -2.2, -.8:
                f.box(w/2+q-.05, w/2+q+.05, 0, .38, e+.35, e+.7, DARK, "tb")
            boxes(.4, (.12, .3), [(230, 228, 222), (190, 120, 70), (60, 60, 70)])(.3, 1.1, 0, e+.3, e+.8)
    elif kind in ("books", "toys", "market", "pharmacy", "optics", "sport"):
        size, tall = {"books": (.16, (.2, .32)), "toys": (.4, (.2, .45)), "market": (.24, (.18, .36)), "pharmacy": (.2, (.1, .24)),
                      "optics": (.3, (.05, .1)), "sport": (.4, (.2, .4))}[kind]
        rack = WOOD if kind == "books" else WHITE
        if kind == "pharmacy":
            pal = [(238, 240, 240), (120, 190, 150), (90, 150, 210), (236, 190, 90)]
        shelves(.4, max(1.6, u-half-1.1), depth-.42, depth-.02, boxes(size, tall, pal), rack)
        for e in np.arange(1.7, depth-4., 2.2):
            if kind in ("books", "market", "toys") and w > 6:
                L = min(2.4, w-4.4)
                g = f.box
                g(1.2, 1.2+L, 0, .14, e, e+.8, rack, "b")
                g(1.2, 1.2+L, .14, 1.5, e+.36, e+.44, rack, "b")
                for v in .14, .62, 1.08:
                    g(1.2, 1.2+L, v-.03, v, e, e+.8, rack, "lr")
                    boxes(size, tall, pal)(1.26, 1.14+L, v, e+.03, e+.35)
                    boxes(size, tall, pal)(1.26, 1.14+L, v, e+.46, e+.77)
        for _ in range(5 if kind in ("sport", "toys") else 0):
            q = plan.to_world(*np.array(f.at(rng.uniform(.5, w/2-1.3), 0, rng.uniform(1.2, max(1.7, depth-3.6))))[[0, 2]])
            r = rng.uniform(.12, .2)
            m.ball((q[0], FLOORS[level]+m.base+r, q[1]), (0, 1, 0), r, r, r, any_(), st=6, sl=9, light=1)
        if kind == "pharmacy":
            for c in ((-.35, .35, -.12, .12), (-.12, .12, -.35, .35)):
                f.box(w/2+c[0], w/2+c[1], 2.35+c[2], 2.35+c[3], depth-.1, depth-.03, (30, 170, 90), "k")
    elif kind == "phones":
        for e in np.arange(1.8, depth-3.4, 2.1):
            f.box(1., 3.4, .84, .9, e, e+.8, (240, 240, 240))
            for q in 1.1, 3.3:
                f.box(q-.05, q+.05, 0, .84, e+.05, e+.75, STEEL, "tb")
            for q in np.arange(1.2, 3.25, .4):
                f.box(q-.05, q+.05, .9, .93, e+.3, e+.5, RUBBER, "b")
        for e in np.arange(.5, max(1.6, u-half-2.), 1.5):     # sets on the wall
            f.box(e, e+1.3, 1.2, 2., depth-.1, depth-.02, RUBBER, "k")
            c = any_(60, 220)
            f.sheet(e+.05, e+1.25, 1.25, 1.95, depth-.11, c)
            f.sheet(e+.2, e+.9, 1.35, 1.6, depth-.115, any_(120, 250))
    elif kind == "jewels":
        for q in .7, w-.7:
            f.box(q-.35, q+.35, 0, .8, 1.1, max(1.8, depth-2.6), (96, 62, 54), "b")
            f.box(q-.33, q+.33, .8, .84, 1.12, max(1.8, depth-2.6)-.02, (70, 24, 40), "b")
            for e in np.arange(1.2, max(1.8, depth-2.6)-.1, .22):
                f.box(q-.2, q+.2, .84, .88, e, e+.08, rng.choice(((236, 196, 70), (220, 222, 226))), "b")
        shelves(w/2-1.4, w/2+1.4, depth-.3, depth-.02, boxes(.18, (.05, .14), [(236, 196, 70), (222, 224, 228), (150, 40, 60)]), (96, 62, 54), (1.2, 1.6, 2.), 2.3)
    elif kind == "flowers":
        for e in np.arange(1.1, max(1.6, depth-2.6), .62):
            for q in np.arange(.5, w-.3, .62):
                if abs(q-w/2) > (.85 if depth > 6 else 1.5):
                    x, z = plan.to_world(*np.array(f.at(q, 0, e))[[0, 2]])
                    y = FLOORS[level]+m.base
                    m.turned(x, z, [(.13, y), (.18, y+.36)], (110, 126, 130), n=7, cap_top=False, light=1)
                    c = rng.choice(((214, 40, 60), (246, 200, 60), (240, 236, 236), (226, 110, 160), (150, 80, 180)))
                    m.ball((x, y+.46, z), (0, 1, 0), .2, .14, .2, GREEN, st=4, sl=6, light=1)
                    for _ in range(4):
                        m.ball((x+rng.uniform(-.14, .14), y+rng.uniform(.52, .68), z+rng.uniform(-.14, .14)), (0, 1, 0), .07, .06, .07, c, st=3, sl=5, light=1)
    elif kind == "barber":
        for e in np.arange(1.5, max(1.6, depth-2.6), 1.7):
            f.box(.12, .16, 1., 2.1, e-.45, e+.45, (158, 186, 198), "l")
            f.box(.12, .42, .78, .84, e-.5, e+.5, WHITE)
            f.box(1., 1.5, .42, .54, e-.26, e+.26, (150, 34, 40))
            f.box(1.44, 1.54, .54, 1.15, e-.24, e+.24, (150, 34, 40), "b")
            f.box(1.18, 1.32, 0, .42, e-.07, e+.07, STEEL, "tb")
            f.box(1., 1.5, 0, .04, e-.25, e+.25, STEEL, "b")
        shelves(w/2-.7, w/2+.7, depth-.3, depth-.02, boxes(.16, (.12, .26)), WHITE)
    elif kind in ("cafe", "bakery"):
        shelves(w/2-1.7, w/2+1.7, depth-.4, depth-.02, boxes(.2 if kind == "cafe" else .32, (.14, .3), [(120, 74, 40), (226, 224, 214), (60, 90, 70)] if kind == "cafe"
                                                             else [(206, 150, 84), (184, 118, 58), (222, 176, 110)]), WOOD_D, (1.05, 1.5, 1.95), 2.35)
        f.box(u-half+.1, u+half-.7, .96, 1.32, d-.26, d-.2, (214, 226, 230), "b")
        for e in np.arange(u-half+.15, u+half-.8, .24):
            f.box(e, e+.18, .96, 1.1, d-.16, d+.1, rng.choice(((206, 150, 84), (240, 226, 196), (120, 66, 40), (214, 90, 90))), "b")
        if kind == "cafe":
            f.box(u-half+.05, u-half+.7, .96, 1.42, d-.1, d+.28, STEEL, "b")
        for tu, td in tables(s):
            x, z = plan.to_world(*np.array(f.at(tu, 0, td))[[0, 2]])
            y = FLOORS[level]+m.base
            m.turned(x, z, [(.22, y), (.22, y+.03), (.035, y+.05), (.035, y+.7)], DARK, n=8, cap_top=False, light=1)
            m.turned(x, z, [(.38, y+.7), (.38, y+.74)], WOOD, n=12, light=1)
            m.turned(x, z, [(.05, y+.74), (.06, y+.82)], WHITE, n=7, light=1)
            for e in -.72, .72:
                f.box(tu+e-.2, tu+e+.2, .4, .45, td-.2, td+.2, WOOD)
                f.box(tu+e+math.copysign(.18, e)-.02, tu+e+math.copysign(.18, e)+.02, .45, .9, td-.2, td+.2, WOOD, "b")
                f.box(tu+e-.17, tu+e+.17, 0, .4, td-.17, td+.17, DARK, "tb")
    elif kind == "exchange":
        f.box(w/2-1.1, w/2+1.1, 1.5, 2.5, depth-.1, depth-.03, RUBBER, "k")
        for k in range(6):
            for q, c in (-.8, (250, 190, 60)), (-.1, (90, 230, 120)), (.55, (90, 230, 120)):
                f.sheet(w/2+q-.2, w/2+q+.2, 2.33-k*.15, 2.42-k*.15, depth-.105, c)
    # the windows
    gap = min(3.2, w*.42)
    for u0, u1 in (.16, (w-gap)/2), ((w+gap)/2, w-.16):
        if kind in ("cafe", "market", "bakery") and u0 > w/2 or u1-u0 < .8:
            continue
        spots = np.arange(u0+.45, u1-.2, .75)
        for q in spots:
            if kind == "clothes" or kind == "sport" and rng.random() < .6:
                mannequin(q, .38)
            elif kind == "flowers":
                f.box(q-.2, q+.2, .42, .62, .2, .56, SOIL, "b")
                x, z = plan.to_world(*np.array(f.at(q, 0, .38))[[0, 2]])
                m.ball((x, FLOORS[level]+m.base+.78, z), (0, 1, 0), .24, .2, .24, rng.choice(((214, 40, 60), (246, 200, 60), (226, 110, 160))), st=5, sl=7, light=1)
            else:
                h = rng.uniform(.15, .55)
                f.box(q-.22, q+.22, .42, .42+h, .16, .6, WHITE, "b")
                show(q, .38, .42+h)


BUILD = {"hall": hall, "lifts": lifts, "goods": goods}

if __name__ == "__main__":
    river.BUILD = BUILD
    river.main()
