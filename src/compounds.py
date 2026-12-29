"""Guarded compounds: police stations (from the map's police POIs) and army barracks, Касарни (OSM landuse=military).

Everything is placed when the game starts, on top of the built world (no world rebuild): fences go into the wall
collision grid, guards are ordinary Ped objects in mode "guard", the parked vehicles are ordinary bodies.

Police station: a fenced yard round the station building with one gate, МВР / ПОЛИЦИЈА signs, patrol cars and a Марица.
Barracks: two fence lines with barbed wire (it hurts), gates with booths, КАСАРНА + name + АРМ signs, green army vehicles
and arch bunkers, each holding a БТР-80; only one of them per barracks can be taken (which one is random).

Walk in and a guard warns you; stay and they come to cuff you (Уапсен: weapons gone, half the cash, you are put out on
the street). Punch a guard and he cuffs you on the spot. Soldiers open fire at anyone who comes in by car or running."""
import json
import math
import os
import random

import numpy as np

import vehicles

WARN_S = {"police": 4.0, "army": 3.5, "public": 2.5}  # seconds of warning before the guards come for you
CALM_S = 6.0                                     # out of the compound this long: the guards go back to their posts
NEAR = 300.0                                     # guards and vehicles appear within this distance of the compound
FAR = 430.0
BUST_S = 5.6                                     # hands up, cuffs on, then escorted away
BARB_DMG = 6.0
RAM_V, PASS_S = 9.0, 60.0           # m/s into a fence that knocks a section down; seconds a gate pass lasts
SOLDIER_DMG = 9.0                                # one soldier's Калаш round on you (or your car)
POLICE_TXT = {"warn": ["Стој! Полиција! Ова е забранет простор, излези веднаш!", "Еј, ти! Тука нема влез! Назад!"],
              "arrest": ["Доста беше! Рацете горе!", "Сега те приведувам!"],
              "cuff": ["Уапсен си!", "Рацете на грб!"]}
ARMY_TXT = {"warn": ["Стој! Воен објект! Врати се или пукам!", "Стој! Забранета зона, назад!"],
            "arrest": ["Легни на земја! Рацете горе!", "Тревога! Натрапник!"],
            "cuff": ["Уапсен си!", "Не мрдај!"]}
PUBLIC_TXT = {"warn": ["Стој! Побарај дозвола пред да влезеш!", "Ова е јавен објект, врати се до влезот!"],
              "arrest": ["Излези или ќе јадеш ќотек!", "Неовластен влез! Сега ќе видиш!"],
              "cuff": ["Надвор, бе!", "Бегај оттука!"]}


def _seg_d2(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    t = 0.0 if l2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
    qx, qy = ax + dx * t - px, ay + dy * t - py
    return qx * qx + qy * qy


def _inside(x, y, ring):
    inside = False
    xj, yj = ring[-1]
    for xi, yi in ring:
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            inside = not inside
        xj, yj = xi, yi
    return inside


def _area(ring):
    return 0.5 * sum(ring[i - 1][0] * ring[i][1] - ring[i][0] * ring[i - 1][1] for i in range(len(ring)))


def _offset(ring, d):
    """The ring moved d metres inwards (mitred corners, clamped)."""
    n = len(ring)
    sgn = 1.0 if _area(ring) > 0 else -1.0
    out = []
    for i in range(n):
        (ax, ay), (bx, by), (cx, cy) = ring[i - 1], ring[i], ring[(i + 1) % n]
        e1 = (bx - ax, by - ay)
        e2 = (cx - bx, cy - by)
        l1, l2 = math.hypot(*e1) or 1.0, math.hypot(*e2) or 1.0
        n1 = (-e1[1] / l1 * sgn, e1[0] / l1 * sgn)                 # inward normals
        n2 = (-e2[1] / l2 * sgn, e2[0] / l2 * sgn)
        mx, my = n1[0] + n2[0], n1[1] + n2[1]
        ml = math.hypot(mx, my) or 1.0
        cos_h = max(0.35, (mx * n1[0] + my * n1[1]) / ml)
        k = d / cos_h
        out.append((bx + mx / ml * k, by + my / ml * k))
    return out


def _hull(pts):
    """Convex hull (counter-clockwise) of a point list."""
    pts = sorted(set((round(x, 3), round(y, 3)) for x, y in pts))
    if len(pts) < 3:
        return pts

    def half(seq):
        h = []
        for q in seq:
            while len(h) >= 2 and (h[-1][0] - h[-2][0]) * (q[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (q[0] - h[-2][0]) <= 0:
                h.pop()
            h.append(q)
        return h[:-1]
    return half(pts) + half(pts[::-1])


def _cross(p1, p2, p3, p4):
    """Intersection point of segments p1-p2 and p3-p4, or None (and the parameter along p1-p2)."""
    d = (p2[0] - p1[0]) * (p4[1] - p3[1]) - (p2[1] - p1[1]) * (p4[0] - p3[0])
    if abs(d) < 1e-9:
        return None
    t = ((p3[0] - p1[0]) * (p4[1] - p3[1]) - (p3[1] - p1[1]) * (p4[0] - p3[0])) / d
    u = ((p3[0] - p1[0]) * (p2[1] - p1[1]) - (p3[1] - p1[1]) * (p2[0] - p1[0])) / d
    if 0 <= t <= 1 and 0 <= u <= 1:
        return t
    return None


def _grid_points_in_ring(ring, x0, y0, nx, ny, step):
    """Grid points inside a polygon, using one scanline pass per row."""
    for j in range(ny + 1):
        y = y0 + j * step
        crossings = []
        xj, yj = ring[-1]
        for xi, yi in ring:
            if (yi > y) != (yj > y):
                crossings.append((xj - xi) * (y - yi) / (yj - yi) + xi)
            xj, yj = xi, yi
        crossings.sort()
        i = 0
        for left, right in zip(crossings[::2], crossings[1::2]):
            while i <= nx and x0 + i * step < left:
                i += 1
            while i <= nx and x0 + i * step < right:
                yield x0 + i * step, y
                i += 1


class Compound:
    def __init__(self, kind, name, ring, service=None):
        self.kind, self.name, self.ring, self.service = kind, name, ring, service
        xs, ys = [p[0] for p in ring], [p[1] for p in ring]
        self.bb = (min(xs), min(ys), max(xs), max(ys))
        self.fence = []            # (ax, ay, bx, by, height, barbed)
        self.gates = []            # (x, y, along angle, width, outward nx, ny)
        self.booths = []           # (x, y, heading)
        self.bunkers = []          # (x, y, heading): open at both ends along the heading
        self.spots = []            # [x, y, heading, kind, locked]
        self.posts = []            # guard posts (x, y, heading)
        self.route = []            # patrol loop
        self.signs = []            # (x, y, z, facing, width, height)
        self.flat = []             # emblems painted on the ground (x, y, size, heading)
        self.out_pt = None         # where a busted player is put back on the street
        self.state, self.warn_t, self.calm_t = "calm", 0.0, 0.0
        self.guards = []
        self.live = {}             # spot index -> Body
        self.taken = set()         # spot indices whose vehicle somebody drove away
        self.active = False
        self.building = None       # the main building's ring (police station)
        self.pass_t = 0.0          # > 0: the guards let you in (permission asked at the gate)
        self.ver = 0               # bumped when a fence section is knocked down (the art rebuilds)

    def near(self, x, y, r):
        x0, y0, x1, y1 = self.bb
        return x0 - r <= x <= x1 + r and y0 - r <= y <= y1 + r

    def dist(self, x, y):
        x0, y0, x1, y1 = self.bb
        return math.hypot(max(x0 - x, 0.0, x - x1), max(y0 - y, 0.0, y - y1))

    def inside(self, x, y):
        return self.near(x, y, 0.0) and _inside(x, y, self.ring)


def _goce_yard(world, compound):
    # The city cache classifies the student residence as a fenced school.
    # Only the installed block Б replaces that gate and its guard route.
    if compound.kind != "public" or compound.service != "school" or not compound.inside(-3112., -184.):
        return False
    sources = getattr(getattr(world, "_ultra", None), "sources", {})
    return any(sources[b].stem == "osm_176705487_Goce"
               for b, *_ in getattr(world, "ultra_roofs", {}).values() if b in sources)


BAKED = "compounds.json"            # the layout, written next to the built world so every player has the same one
LAYOUT_V = 4                        # bump when placement changes: an older saved layout is placed again
_FIELDS = ("fence", "gates", "booths", "bunkers", "spots", "posts", "route", "signs", "flat", "out_pt", "building", "service")


def save(lst, path):
    out = [dict({"kind": c.kind, "name": c.name, "ring": c.ring}, **{f: getattr(c, f) for f in _FIELDS}) for c in lst]
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"version": LAYOUT_V, "compounds": out}, f, ensure_ascii=False)
    os.replace(tmp, path)


def load(path):
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        if d.get("version") != LAYOUT_V:
            raise ValueError("an older layout")
        out = []
        for q in d["compounds"]:
            c = Compound(q["kind"], q["name"], [tuple(p) for p in q["ring"]])
            for f_ in _FIELDS:
                v = q.get(f_)
                if isinstance(v, list):
                    v = [list(e) if f_ == "spots" else (tuple(e) if isinstance(e, list) else e) for e in v]
                    if f_ in ("out_pt",):
                        v = tuple(v)
                setattr(c, f_, v)
            out.append(c)
        return out
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"[compounds] baked layout unreadable ({e}), placing again")
        return None


class Compounds:
    def __init__(self, sim, pois, osm_dir=None, seed=None):
        self.sim, self.w = sim, sim.w
        self.rng = random.Random(242 if seed is None else seed)    # fixed: the same layout (and the same free БТР) on every PC
        self.list = []
        self._models = {}          # render cache (compound index -> [(bounds, model)])
        self.tex = {}
        self.barb_cd = 0.0
        self.bust = None
        self.places = []
        self.bust_screen = 0.0
        self.bust_info = None
        self.release_grace = 0.0
        self._bust_crime_counts = {}
        self.btr_tip = None
        self._chk = 0.0
        baked = os.path.join(getattr(self.w, "path", "") or "", BAKED)
        self.list = load(baked) if os.path.exists(baked) else None
        if self.list is None:                                  # an older world: place them now and keep the result with the world
            self.list = []
            self._place(pois, osm_dir)
            try:
                save(self.list, baked)
            except OSError as e:
                print(f"[compounds] could not save {baked}: {e}")
        else:
            print(f"[compounds] baked layout from {baked}")
            # Drop any previously baked public-service compound placed over an underpass cutting (e.g. Stokovna Kukja Most).
            self.list = [
                c for c in self.list
                if c.kind != "public" or (
                    not self._in_underpass(sum(p[0] for p in c.ring) / len(c.ring),
                                           sum(p[1] for p in c.ring) / len(c.ring), 2.0)
                    and not any(self._in_underpass(g[0], g[1], 2.5) for g in c.gates)
                )
            ]
        self.list = [c for c in self.list if not _goce_yard(self.w, c)]
        self.drop_cutters()
        w = self.w
        for c in self.list:                                    # fences and bunker walls are walls for cars, people and bullets
            for ax, ay, bx, by, *_r in c.fence + self._solid(c):
                self._add_wall(ax, ay, bx, by)
            for sx, sy, _h, _k, _l in c.spots:
                self._clear(sx, sy, 4.5)
            for bx_, by_, _h in c.bunkers:
                self._clear(bx_, by_, 9.0)
        self._barb = {}
        for ci, c in enumerate(self.list):
            for f in c.fence:
                if f[5]:
                    ax, ay, bx, by = f[:4]
                    for gx in range(int(min(ax, bx) // 16), int(max(ax, bx) // 16) + 1):
                        for gy in range(int(min(ay, by) // 16), int(max(ay, by) // 16) + 1):
                            self._barb.setdefault((gx, gy), []).append(f)
        print(f"[compounds] {sum(1 for c in self.list if c.kind == 'police')} police stations, "
              f"{sum(1 for c in self.list if c.kind == 'army')} barracks, "
              f"{sum(1 for c in self.list if c.kind == 'public')} public-service yards, {sum(len(c.bunkers) for c in self.list)} bunkers")

    @classmethod
    def bake_layout(cls, world, pois, osm_dir=None, seed=None, progress=None):
        """Generate the saved layout without constructing runtime collision and simulation state."""
        obj = cls.__new__(cls)
        obj.w = world
        obj.rng = random.Random(242 if seed is None else seed)
        obj.list = []
        obj._place(pois, osm_dir, progress)
        return obj.list

    def _place(self, pois, osm_dir, progress=None):
        """Where the stations and barracks, their fences, gates, bunkers and vehicles go (baked into the world, see bake())."""
        pol = [p for p in (pois or ()) if len(p) >= 4 and p[2] == "police"]
        for i, (x, y, _c, nm) in enumerate(pol):
            try:
                c = self._police(float(x), float(y), nm)
            except Exception as e:  # noqa: BLE001 - a strange footprint never stops the game
                print(f"[compounds] police '{nm}' skipped: {e}")
                c = None
            if c is not None:
                self.list.append(c)
            if progress:
                progress(0.1 * (i + 1) / max(1, len(pol)), "police compounds")
        military = self._military(osm_dir)
        for i, (nm, ring) in enumerate(military):
            try:
                c = self._army(nm, ring)
            except Exception as e:  # noqa: BLE001
                print(f"[compounds] barracks '{nm}' skipped: {e}")
                c = None
            if c is not None:
                self.list.append(c)
            if progress:
                progress(0.1 + 0.1 * (i + 1) / max(1, len(military)), "military compounds")
        self._public(pois, osm_dir, progress)
        if progress:
            progress(1.0, "public compounds")

    def _public(self, pois, osm_dir, progress=None):
        """Fence mapped schools, kindergartens, hospitals and clinics around their nearby building footprint."""
        try:
            with open(os.path.join(osm_dir, "map_poi_kinds.json"), encoding="utf-8") as f:
                kinds = json.load(f)
        except (OSError, ValueError, TypeError):
            kinds = {}
        names = {"hospital": "БОЛНИЦА", "clinic": "КЛИНИКА", "school": "УЧИЛИШТЕ", "kindergarten": "ГРАДИНКА"}
        pois = pois or ()
        for pi, poi in enumerate(pois):
            if progress:
                progress(0.2 + 0.8 * (pi + 1) / max(1, len(pois)), "public compounds")
            if len(poi) < 4 or poi[2] not in ("school", "health"):
                continue
            x, y, _category, name = poi[:4]
            x, y = float(x), float(y)
            subtype = str(kinds.get(f"{x:.1f},{y:.1f}", "")).casefold()
            low = str(name or "").casefold()
            if poi[2] == "school":
                service = "kindergarten" if "kindergarten" in subtype or "градин" in low else "school"
            else:
                if subtype == "pharmacy" or any(q in low for q in ("аптека", "зегин", "pharm")):
                    continue
                service = "hospital" if subtype == "hospital" or "болниц" in low or "hospital" in low else "clinic"
            if any(c.kind == "public" and c.near(x, y, 24.0) for c in self.list):
                continue
            if self._in_underpass(x, y, 2.0):
                continue
            hull_ring = None
            bld = self._bld_near(x, y, 45.0)
            best = min(((min(_seg_d2(x, y, *ring[i - 1], *ring[i]) for i in range(len(ring))), ring, bb)
                        for ring, _h, bb in bld), key=lambda q: q[0], default=None)
            if best is not None and best[0] <= 25.0 ** 2:
                bx0, by0, bx1, by1 = best[2]
                cx, cy = (bx0 + bx1) / 2, (by0 + by1) / 2
                hw, hh = min(36.0, max(9.0, (bx1 - bx0) / 2 + 5.0)), min(36.0, max(8.0, (by1 - by0) / 2 + 5.0))
                building = best[1]
                hull = _hull(building)
                if len(hull) >= 3 and bx1 - bx0 <= 72.0 and by1 - by0 <= 72.0:
                    hull_ring = _offset(hull, -4.0)                     # the fence follows the building outline, 4 m out
            else:
                cx, cy, hw, hh, building = x, y, 10.0, 8.0, None
            if self._in_underpass(cx, cy, 2.0):
                continue
            ring = hull_ring or [(cx - hw, cy - hh), (cx + hw, cy - hh), (cx + hw, cy + hh), (cx - hw, cy + hh)]
            ring = self._off_roads(ring)
            if abs(_area(ring)) < 60.0 or sum(1 for px, py in ring if self._in_underpass(px, py, 2.0)) >= 2:
                continue
            c = Compound("public", f"{names[service]} – {name or names[service]}", ring, service)
            c.building = building
            sgn = 1.0 if _area(ring) > 0 else -1.0
            candidates = []
            for i, (a, b) in enumerate(zip(ring, ring[1:] + ring[:1])):
                dx, dy = b[0] - a[0], b[1] - a[1]
                length = math.hypot(dx, dy) or 1.0
                if length < 6.0 and len(ring) > 4:
                    continue                                            # too short for a gate
                nx, ny = dy / length * sgn, -dx / length * sgn
                gx, gy = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
                if self._in_underpass(gx, gy, 2.5):
                    continue
                q = self.w.nearest_walk_point(gx + nx * 2.0, gy + ny * 2.0, 60.0)
                if q:
                    px, py, _dx, _dy = self.w.edge_point(self.w.edges[q[0]], q[1])
                    distance = math.hypot(px - gx, py - gy)
                else:
                    q = self.w.nearest_drive_point(gx + nx * 2.0, gy + ny * 2.0, 60.0)
                    distance = math.hypot(q[0] - gx, q[1] - gy) if q else 1000.0
                candidates.append((distance, gx, gy, math.atan2(dy, dx), nx, ny))
            if not candidates:
                continue
            _dist, gx, gy, along, onx, ony = min(candidates)
            gw = min(5.5, max(4.0, (hw + hh) * 0.18))
            c.gates.append((gx, gy, along, gw, onx, ony))
            c.posts = [(gx - onx * 2.0 - math.cos(along) * 1.4, gy - ony * 2.0 - math.sin(along) * 1.4, math.atan2(ony, onx)),
                       (gx - onx * 2.0 + math.cos(along) * 1.4, gy - ony * 2.0 + math.sin(along) * 1.4, math.atan2(ony, onx))]
            c.route = _offset(ring, 1.5)
            c.signs.append((gx + onx * 0.3, gy + ony * 0.3, self.w.ground_y(gx, gy) + 3.2, math.atan2(ony, onx), 5.2, 1.3))
            if building:
                wall = self._wall_facing(building, gx, gy)
                if wall:
                    wx, wy, wh = wall
                    c.signs.append((wx + math.cos(wh) * 0.15, wy + math.sin(wh) * 0.15, self.w.ground_y(wx, wy) + 3.2, wh, 4.8, 1.2))
            c.out_pt = self._street(gx + onx * 12.0, gy + ony * 12.0, c)
            self._fence_ring(c, ring, 2.2, False, [(gx, gy, gw)])
            self.list.append(c)

    def _upass_boxes(self):
        boxes = getattr(self, "_upass_bb", None)
        if boxes is None:
            boxes = []
            for u in getattr(self.w, "underpass", None) or ():
                upts = u.get("camera_pts") or u.get("pts") or ()
                if len(upts) >= 2:
                    xs = [p[0] for p in upts]
                    ys = [p[1] for p in upts]
                    boxes.append((min(xs), min(ys), max(xs), max(ys), float(u.get("hw", 6.0)), upts))
            self._upass_bb = boxes
        return boxes

    def _in_underpass(self, x, y, pad=2.0):
        """True if (x, y) lies inside or directly over a covered/cut road underpass."""
        for x0, y0, x1, y1, hw, upts in self._upass_boxes():
            r = hw + pad
            if x < x0 - r or x > x1 + r or y < y0 - r or y > y1 + r:
                continue
            r2 = r * r
            for ua, ub in zip(upts, upts[1:]):
                if _seg_d2(x, y, ua[0], ua[1], ub[0], ub[1]) < r2:
                    return True
        return False

    # ------------------------------------------------------------------ placing
    def _add_wall(self, ax, ay, bx, by):
        w = self.w
        cg = w.cg
        for cx in range(int(min(ax, bx) // cg), int(max(ax, bx) // cg) + 1):
            for cy in range(int(min(ay, by) // cg), int(max(ay, by) // cg) + 1):
                w.cgrid.setdefault((cx, cy), []).append((ax, ay, bx, by))

    _parked = None                                           # positions of world.parked (it does not change while this runs)

    def _clear(self, x, y, r):
        """Trees and props where a vehicle or bunker stands go (hidden, no collision)."""
        w = self.w
        cg = w.cg
        hit = False
        for e in list(w.points_near(x, y, r)):
            if (e[0] - x) ** 2 + (e[1] - y) ** 2 > r * r:
                continue
            cell = w.pgrid.get((int(e[0] // cg), int(e[1] // cg)))
            if cell and e in cell:
                cell.remove(e)
                g0 = w.ground_y(e[0], e[1])
                w.broken_extra.append((e[0], e[1], max(4.5, e[2] + 0.6), g0 - 2.0, e[4] + 8.0))
                hit = True
        if hit:
            w.broken_ver += 1
        if self._parked is None:
            self._parked = np.array([q[:2] for q in getattr(w, "parked", ()) or ()], np.float64).reshape(-1, 2)
        self.sim.gone.update(np.flatnonzero((self._parked[:, 0] - x) ** 2 + (self._parked[:, 1] - y) ** 2 < (r + 4) ** 2).tolist())

    def _solid(self, c):
        """Bunker side walls and booths as wall segments."""
        out = []
        for x, y, h in c.bunkers:
            ux, uy, vx, vy = math.cos(h), math.sin(h), -math.sin(h), math.cos(h)
            for s in (-1, 1):
                ox, oy = x + vx * s * 3.0, y + vy * s * 3.0
                out.append((ox - ux * 7.0, oy - uy * 7.0, ox + ux * 7.0, oy + uy * 7.0))
        for x, y, h in c.booths:
            ux, uy, vx, vy = math.cos(h), math.sin(h), -math.sin(h), math.cos(h)
            pts = [(x + ux * a + vx * b, y + uy * a + vy * b) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            out += [(pts[i][0], pts[i][1], pts[(i + 1) % 4][0], pts[(i + 1) % 4][1]) for i in range(4)]
        return out

    def _road(self, x, y):
        return self.w.surface(x, y) == 3

    def _bld_near(self, x, y, r):
        """Buildings whose box is within r of (x, y): [(ring, h, bb)]."""
        out = []
        for b in getattr(self.w, "buildings", ()):
            x0, y0, x1, y1 = b["bb"]
            if x0 - r <= x <= x1 + r and y0 - r <= y <= y1 + r:
                out.append((b["ring"], b["h"], b["bb"]))
        return out

    def _police(self, x, y, name):
        w = self.w
        if abs(x) > w.hx - 60 or abs(y) > w.hy - 60:
            return None
        if any(c.near(x, y, 25.0) for c in self.list):
            return None
        cand = self._bld_near(x, y, 45.0)
        best = None
        for ring, h, bb in cand:
            if _inside(x, y, ring):
                best = (0.0, ring, h)
                break
            d = min(_seg_d2(x, y, *ring[i - 1], *ring[i]) for i in range(len(ring)))
            if best is None or d < best[0]:
                best = (d, ring, h)
        if best is None:
            ring = [(x - 7, y - 6), (x + 7, y - 6), (x + 7, y + 6), (x - 7, y + 6)]
            h = 8.0
        else:
            ring, h = best[1], best[2]
        # main axis: the longest wall
        k = max(range(len(ring)), key=lambda i: math.hypot(ring[i][0] - ring[i - 1][0], ring[i][1] - ring[i - 1][1]))
        ang = math.atan2(ring[k][1] - ring[k - 1][1], ring[k][0] - ring[k - 1][0])
        ux, uy, vx, vy = math.cos(ang), math.sin(ang), -math.sin(ang), math.cos(ang)
        cx_, cy_ = sum(p[0] for p in ring) / len(ring), sum(p[1] for p in ring) / len(ring)
        us = [(p[0] - cx_) * ux + (p[1] - cy_) * uy for p in ring]
        vs = [(p[0] - cx_) * vx + (p[1] - cy_) * vy for p in ring]
        if max(us) - min(us) > 90 or max(vs) - min(vs) > 90:          # a huge block: not a station building, use a small yard
            us, vs = [-8, 8], [-6, 6]
        m = [14.0, 14.0, 14.0, 14.0]                                   # margins: -u, +u, -v, +v

        def P(u, v):
            return cx_ + ux * u + vx * v, cy_ + uy * u + vy * v

        def side(i):
            u0, u1, v0, v1 = min(us) - m[0], max(us) + m[1], min(vs) - m[2], max(vs) + m[3]
            return [(P(u0, v0), P(u0, v1)), (P(u1, v0), P(u1, v1)), (P(u0, v0), P(u1, v0)), (P(u0, v1), P(u1, v1))][i]

        def blocked(i):
            (ax, ay), (bx, by) = side(i)
            n = max(2, int(math.hypot(bx - ax, by - ay) / 2.0))
            return any(self._road(ax + (bx - ax) * j / n, ay + (by - ay) * j / n) for j in range(n + 1))
        for i in range(4):
            while m[i] > 0.5 and blocked(i):
                m[i] -= 1.0
        u0, u1, v0, v1 = min(us) - m[0], max(us) + m[1], min(vs) - m[2], max(vs) + m[3]
        rect = [P(u0, v0), P(u1, v0), P(u1, v1), P(u0, v1)]
        c = Compound("police", name or "Полициска станица", rect)
        c.building = ring
        if any(o.near(sum(p[0] for p in rect) / 4, sum(p[1] for p in rect) / 4, 5.0) and o is not c for o in self.list):
            return None
        # the gate: on the side closest to a road
        sides = [((u0, v0), (u0, v1), (-1, 0)), ((u1, v0), (u1, v1), (1, 0)), ((u0, v0), (u1, v0), (0, -1)), ((u0, v1), (u1, v1), (0, 1))]

        def road_dist(s):
            (a, b), (c_, d), (nu, nv) = s
            mu, mv = (a + c_) / 2, (b + d) / 2
            for r in range(0, 60, 2):
                if self._road(*P(mu + nu * r, mv + nv * r)):
                    return r
            return 99
        per = 2 * ((u1 - u0) + (v1 - v0))
        ranked = sorted(sides, key=road_dist)
        n_g = 1 if per < 170 else (2 if per < 320 else 3)              # a big station: an entry on more than one street
        chosen = [ranked[0]] + [q for q in ranked[1:] if road_dist(q) < 99][:n_g - 1]
        gw = 6.5
        for (a, b), (c2, d), (nu, nv) in chosen:
            mu, mv = (a + c2) / 2, (b + d) / 2
            gx, gy = P(mu, mv)
            onx, ony = ux * nu + vx * nv, uy * nu + vy * nv           # outward
            along = math.atan2(ony, onx) + math.pi / 2
            c.gates.append((gx, gy, along, gw, onx, ony))
            bx_, by_ = gx - onx * 2.5 + math.cos(along) * (gw / 2 + 1.6), gy - ony * 2.5 + math.sin(along) * (gw / 2 + 1.6)
            c.booths.append((bx_, by_, along))
            c.posts += [(gx - onx * 1.2 - math.cos(along) * (gw / 2 + 0.8), gy - ony * 1.2 - math.sin(along) * (gw / 2 + 0.8), math.atan2(ony, onx)),
                        (gx - onx * 4.5 + math.cos(along) * (gw / 2 - 0.5), gy - ony * 4.5 + math.sin(along) * (gw / 2 - 0.5), math.atan2(ony, onx))]
        self._fence_ring(c, rect, 2.4, False, [(g[0], g[1], g[3]) for g in c.gates])
        gx, gy, along, gw, onx, ony = c.gates[0]                       # the main gate (signs, parking) as before
        ins = _offset(rect, 2.0)
        c.route = ins
        # signs: a board over the gate (both faces) and one on the station wall facing the gate
        for gx_, gy_, _al, _gw, onx_, ony_ in c.gates:
            c.signs.append((gx_ + onx_ * 0.3, gy_ + ony_ * 0.3, w.ground_y(gx_, gy_) + 3.3, math.atan2(ony_, onx_), 5.6, 1.4))
        wall = self._wall_facing(ring, gx, gy)
        if wall is not None:
            wx, wy, wn = wall
            z = w.ground_y(wx, wy) + max(3.0, min(h - 1.8, 6.0))
            c.signs.append((wx + math.cos(wn) * 0.15, wy + math.sin(wn) * 0.15, z, wn, 4.2, 1.05))
        c.flat.append((gx - onx * 7.0, gy - ony * 7.0, 3.2, math.atan2(ony, onx)))   # МВР emblem painted on the yard
        # vehicles: patrol cars and at least one Марица
        kinds = [vehicles.MARITSA, 47, 47, 47, 47]
        c.spots = self._park(c, rect, ring, kinds, (gx, gy))
        c.out_pt = self._street(gx + onx * 18.0, gy + ony * 18.0, c)
        return c

    def _wall_facing(self, ring, gx, gy):
        """Middle of the building wall that faces the point (gx, gy) and its outward heading."""
        best = None
        sgn = 1.0 if _area(ring) > 0 else -1.0
        for i in range(len(ring)):
            (ax, ay), (bx, by) = ring[i - 1], ring[i]
            L = math.hypot(bx - ax, by - ay)
            if L < 4.0:
                continue
            mx, my = (ax + bx) / 2, (ay + by) / 2
            nx, ny = (by - ay) / L * sgn, -(bx - ax) / L * sgn         # outward
            if (gx - mx) * nx + (gy - my) * ny <= 0:
                continue
            d = math.hypot(gx - mx, gy - my)
            if best is None or d < best[0]:
                best = (d, mx, my, math.atan2(ny, nx))
        return best[1:] if best else None

    def _street(self, x, y, c):
        """A pavement / road point outside the compound near (x, y)."""
        w = self.w
        p = w.nearest_walk_point(x, y, 120)
        if p:
            px, py, _dx, _dy = w.edge_point(w.edges[p[0]], p[1])
            if not c.inside(px, py):
                return (px, py)
        p = w.nearest_drive_point(x, y)
        if p and not c.inside(p[0], p[1]):
            return (p[0], p[1])
        return (x, y)

    def _road_segs(self, ring, pad):
        """Drive-road centre segments near a ring: (ax, ay, bx, by, half width)."""
        x0, y0 = min(p[0] for p in ring) - pad, min(p[1] for p in ring) - pad
        x1, y1 = max(p[0] for p in ring) + pad, max(p[1] for p in ring) + pad
        out = []
        for i in self._road_edges(x0, y0, x1, y1):
            e = self.w.edges[i]
            pts, hw = e["pts"], e.get("w", 6.0) / 2
            for (ax, ay), (bx, by) in zip(pts, pts[1:]):
                if max(ax, bx) > x0 and min(ax, bx) < x1 and max(ay, by) > y0 and min(ay, by) < y1:
                    out.append((ax, ay, bx, by, hw))
        return out

    def _road_edges(self, x0, y0, x1, y1):
        """Indices of drive edges whose bounding boxes touch a query box."""
        cell = 128.0
        grid = getattr(self, "_road_edge_grid", None)
        if grid is None:
            grid = {}
            boxes = {}
            for i, e in enumerate(self.w.edges):
                if not e["drive"]:
                    continue
                pts = e["pts"]
                ex0, ex1 = min(p[0] for p in pts), max(p[0] for p in pts)
                ey0, ey1 = min(p[1] for p in pts), max(p[1] for p in pts)
                boxes[i] = (ex0, ey0, ex1, ey1)
                for cx in range(int(ex0 // cell), int(ex1 // cell) + 1):
                    for cy in range(int(ey0 // cell), int(ey1 // cell) + 1):
                        grid.setdefault((cx, cy), []).append(i)
            self._road_edge_grid = grid
            self._road_edge_boxes = boxes
        candidates = set()
        for cx in range(int(x0 // cell), int(x1 // cell) + 1):
            for cy in range(int(y0 // cell), int(y1 // cell) + 1):
                candidates.update(grid.get((cx, cy), ()))
        boxes = self._road_edge_boxes
        return sorted(i for i in candidates if boxes[i][2] > x0 and boxes[i][0] < x1
                      and boxes[i][3] > y0 and boxes[i][1] < y1)

    def _off_roads(self, ring):
        """Move the ring's corners inwards wherever a road runs along the fence line (one that crosses it gets a gate instead)."""
        segs = self._road_segs(ring, 40.0)
        if not segs:
            return ring
        cell, grid = 8.0, {}
        for seg in segs:
            ax, ay, bx, by, hw = seg
            reach = hw + 2.0
            for cx in range(int((min(ax, bx) - reach) // cell), int((max(ax, bx) + reach) // cell) + 1):
                for cy in range(int((min(ay, by) - reach) // cell), int((max(ay, by) + reach) // cell) + 1):
                    grid.setdefault((cx, cy), []).append(seg)
        ring = list(ring)
        n = len(ring)
        for _it in range(10):
            push = [0.0] * n
            for i in range(n):
                (ax, ay), (bx, by) = ring[i], ring[(i + 1) % n]
                L = math.hypot(bx - ax, by - ay)
                if L < 0.5:
                    continue
                ux, uy = (bx - ax) / L, (by - ay) / L
                for j in range(int(L / 2.0) + 1):
                    t = min(1.0, j * 2.0 / L)
                    x, y = ax + (bx - ax) * t, ay + (by - ay) * t
                    for sx, sy, ex, ey, hw in grid.get((int(x // cell), int(y // cell)), ()):
                        d2 = _seg_d2(x, y, sx, sy, ex, ey)
                        if d2 > (hw + 2.0) ** 2:
                            continue
                        sl = math.hypot(ex - sx, ey - sy) or 1.0
                        if abs(ux * (ex - sx) / sl + uy * (ey - sy) / sl) < 0.55:
                            continue                                # crossing it, not running along: that is a gate
                        need = hw + 2.0 - math.sqrt(d2) + 0.5
                        w0, w1 = 1.0 - t, t
                        push[i] = max(push[i], need * min(1.0, w0 * 2))
                        push[(i + 1) % n] = max(push[(i + 1) % n], need * min(1.0, w1 * 2))
            if max(push) < 0.05:
                break
            one = _offset(ring, 1.0)                                   # inward step of each corner per metre
            ring = [(ring[i][0] + (one[i][0] - ring[i][0]) * push[i], ring[i][1] + (one[i][1] - ring[i][1]) * push[i]) for i in range(n)]
        return ring

    def _fence_ring(self, c, ring, h, barbed, gaps):
        """Fence segments along a ring, with openings (x, y, width) where the gates, drivable roads, or underpass cuttings cross."""
        n = len(ring)
        segs = self._road_segs(ring, 14.0)
        upass = getattr(self.w, "underpass", None) or ()
        first = len(c.fence)
        for i in range(n):
            (ax, ay), (bx, by) = ring[i], ring[(i + 1) % n]
            L = math.hypot(bx - ax, by - ay)
            if L < 0.2:
                continue
            cuts = []
            for gx, gy, gw in gaps:
                t = ((gx - ax) * (bx - ax) + (gy - ay) * (by - ay)) / (L * L)
                if -0.05 <= t <= 1.05 and _seg_d2(gx, gy, ax, ay, bx, by) < 4.0:
                    cuts.append((t - gw / 2 / L, t + gw / 2 / L))
            # Never fence across a drivable road carriageway or an underpass cutting (e.g. Goce Delcev underpass)
            n_samp = max(2, int(math.ceil(L / 1.5)))
            in_cut = False
            cut_start = 0.0
            for k in range(n_samp + 1):
                t = k / n_samp
                px, py = ax + (bx - ax) * t, ay + (by - ay) * t
                blocked = False
                for sx, sy, ex, ey, hw in segs:
                    if _seg_d2(px, py, sx, sy, ex, ey) < (hw + 2.0) ** 2:                    # carriageway plus its 2 m pavement
                        blocked = True
                        break
                if not blocked and upass and self._in_underpass(px, py, 1.5):
                    blocked = True
                if blocked and not in_cut:
                    in_cut = True
                    cut_start = max(0.0, t - 0.75 / L)
                elif not blocked and in_cut:
                    in_cut = False
                    cuts.append((cut_start, min(1.0, t + 0.75 / L)))
            if in_cut:
                cuts.append((cut_start, 1.0))
            t0 = 0.0
            for g0, g1 in sorted(cuts) + [(1.0, 1.0)]:
                if g0 > t0 + 0.2 / L:
                    c.fence.append((ax + (bx - ax) * t0, ay + (by - ay) * t0, ax + (bx - ax) * min(1.0, g0), ay + (by - ay) * min(1.0, g0), h, barbed))
                t0 = max(t0, g1)
        c.fence[first:] = self._clip_buildings(c.fence[first:])

    def _bld_grid(self):
        grid = getattr(self, "_bgrid", None)
        if grid is None:
            grid = self._bgrid = {}
            for b in getattr(self.w, "buildings", ()):
                x0, y0, x1, y1 = b["bb"]
                for cx in range(int(x0 // 64), int(x1 // 64) + 1):
                    for cy in range(int(y0 // 64), int(y1 // 64) + 1):
                        grid.setdefault((cx, cy), []).append(b)
        return grid

    def _clip_buildings(self, segs):
        """Fence pieces lose the parts inside any building; the cut ends sit exactly on the walls so the fence joins them."""
        grid = self._bld_grid()
        out = []
        for seg in segs:
            ax, ay, bx, by = seg[:4]
            if math.hypot(bx - ax, by - ay) < 0.05:
                continue
            blds = {}
            for cx in range(int(min(ax, bx) // 64), int(max(ax, bx) // 64) + 1):
                for cy in range(int(min(ay, by) // 64), int(max(ay, by) // 64) + 1):
                    for b in grid.get((cx, cy), ()):
                        x0, y0, x1, y1 = b["bb"]
                        if max(ax, bx) >= x0 and min(ax, bx) <= x1 and max(ay, by) >= y0 and min(ay, by) <= y1:
                            blds[id(b)] = b["ring"]
            ts = [0.0, 1.0]
            for r in blds.values():
                for k in range(len(r)):
                    t = _cross((ax, ay), (bx, by), r[k - 1], r[k])
                    if t is not None:
                        ts.append(t)
            ts.sort()
            L = math.hypot(bx - ax, by - ay)
            for t0, t1 in zip(ts, ts[1:]):
                if (t1 - t0) * L < 0.15:
                    continue
                tm = (t0 + t1) / 2
                mx, my = ax + (bx - ax) * tm, ay + (by - ay) * tm
                if any(_inside(mx, my, r) for r in blds.values()):
                    continue
                out.append((ax + (bx - ax) * t0, ay + (by - ay) * t0, ax + (bx - ax) * t1, ay + (by - ay) * t1) + tuple(seg[4:]))
        return out

    def _park(self, c, ring, bld, kinds, gate, avoid=(), ang=None):
        """Greedy parking: each vehicle on a free spot inside `ring`, clear of the building, the fence, the gate lane and the others."""
        w = self.w
        x0, y0, x1, y1 = (min(p[0] for p in ring), min(p[1] for p in ring), max(p[0] for p in ring), max(p[1] for p in ring))
        if ang is None:
            ang = math.atan2(ring[1][1] - ring[0][1], ring[1][0] - ring[0][0])
        out = []
        gx_, gy_ = gate
        blds = self._bld_near(gx_, gy_, 105.0)                 # candidates are all within 90 m of the gate
        near_fence = [(ring[k - 1][0], ring[k - 1][1], ring[k][0], ring[k][1]) for k in range(len(ring))
                      if max(ring[k - 1][0], ring[k][0]) >= gx_ - 181 and min(ring[k - 1][0], ring[k][0]) <= gx_ + 181
                      and max(ring[k - 1][1], ring[k][1]) >= gy_ - 181 and min(ring[k - 1][1], ring[k][1]) <= gy_ + 181]
        if not near_fence:
            near_fence = [(ring[k - 1][0], ring[k - 1][1], ring[k][0], ring[k][1]) for k in range(len(ring))]

        def wall_near(x, y, radius):
            if not hasattr(w, "cgrid"):
                return False
            lim = (W / 2 + 0.5) ** 2
            cg = w.cg
            for cx in range(int((x - radius) // cg), int((x + radius) // cg) + 1):
                for cy in range(int((y - radius) // cg), int((y + radius) // cg) + 1):
                    for wall in w.cgrid.get((cx, cy), ()):
                        if _seg_d2(x, y, *wall) < lim:
                            return True
            return False

        cand = []
        st = 1.5
        for i in range(max(0, int((gx_ - 90 - x0) / st)), min(int((x1 - x0) / st), int((gx_ + 90 - x0) / st) + 1) + 1):
            for j in range(max(0, int((gy_ - 90 - y0) / st)), min(int((y1 - y0) / st), int((gy_ + 90 - y0) / st) + 1) + 1):
                x, y = x0 + i * st, y0 + j * st
                if (x - gx_) ** 2 + (y - gy_) ** 2 > 90.0 ** 2:      # a big military area: only the ground near the gate is ever used
                    continue
                if not _inside(x, y, ring):
                    continue
                edge = min(_seg_d2(x, y, *f) for f in near_fence)
                cand.append((math.sqrt(edge) + 0.25 * math.hypot(x - gx_, y - gy_), x, y))   # along the fence, near the gate
        cand.sort()
        for kind in kinds:
            L, W = vehicles.DIMS[kind][0], vehicles.DIMS[kind][1]
            for _e, x, y in cand:
                ok = None
                for h in (ang, ang + math.pi / 2):
                    ux, uy, vx, vy = math.cos(h), math.sin(h), -math.sin(h), math.cos(h)
                    pts = [(x + ux * a * (L / 2 + 0.6) + vx * b * (W / 2 + 0.6), y + uy * a * (L / 2 + 0.6) + vy * b * (W / 2 + 0.6))
                           for a in (-1, 0, 1) for b in (-1, 0, 1)]
                    if not all(_inside(px, py, ring) for px, py in pts):
                        continue
                    if any(_inside(px, py, r) for px, py in pts for r, _h, _b in blds):
                        continue
                    if wall_near(x, y, max(L, W) / 2 + 0.4):
                        continue
                    if (x - gx_) ** 2 + (y - gy_) ** 2 < 9.0 ** 2:
                        continue
                    if any((x - q[0]) ** 2 + (y - q[1]) ** 2 < ((L + vehicles.DIMS[q[3]][0]) / 2 + 0.8) ** 2 for q in out):
                        continue
                    if any((x - ax) ** 2 + (y - ay) ** 2 < ar * ar for ax, ay, ar in avoid):
                        continue
                    if any(_seg_d2(x, y, f[0], f[1], f[2], f[3]) < (W / 2 + 1.0) ** 2 for f in c.fence):
                        continue
                    ok = h
                    break
                if ok is not None:
                    out.append([x, y, ok, kind, False])
                    break
        return out

    def _military(self, osm_dir):
        """[(name, ring)] of the landuse=military areas in the map's areas.json."""
        import geo
        d = osm_dir or os.environ.get("SK242_OSM_DIR") or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "osm")
        fn = os.path.join(d, "areas.json")
        try:
            with open(fn, encoding="utf-8") as f:
                els = json.load(f).get("elements", [])
        except (OSError, ValueError) as e:
            print(f"[compounds] no military areas ({e})")
            return []
        out = []
        for e in els:
            t = e.get("tags", {})
            if t.get("landuse") != "military" and t.get("military") not in ("barracks", "base"):
                continue
            g = e.get("geometry") or []
            if not g and e.get("members"):
                g = max((m.get("geometry") or [] for m in e["members"] if m.get("role") == "outer"), key=len, default=[])
            ring = [geo.project(q["lat"], q["lon"]) for q in g if q]
            if len(ring) > 3 and ring[0] == ring[-1]:
                ring = ring[:-1]
            simp = []
            for p in ring:
                if not simp or math.hypot(p[0] - simp[-1][0], p[1] - simp[-1][1]) > 3.0:
                    simp.append(p)
            if len(simp) >= 3 and abs(_area(simp)) > 4000:
                nm = (t.get("name:mk") or t.get("name") or "").replace("АРСМ", "АРМ")
                out.append((nm, simp))
        return out

    def _army(self, name, ring):
        w = self.w
        xs, ys = [p[0] for p in ring], [p[1] for p in ring]
        if max(xs) < -w.hx + 30 or min(xs) > w.hx - 30 or max(ys) < -w.hy + 30 or min(ys) > w.hy - 30:
            return None
        ring = self._off_roads(ring)                               # the fence never stands on a carriageway running along it
        c = Compound("army", name, ring)
        inner = _offset(ring, 3.5)
        # gates where drive roads cross the perimeter
        hits = []
        n = len(ring)
        cell, ring_grid = 128.0, {}
        for i in range(n):
            ax, ay = ring[i]
            bx, by = ring[(i + 1) % n]
            for cx in range(int(min(ax, bx) // cell), int(max(ax, bx) // cell) + 1):
                for cy in range(int(min(ay, by) // cell), int(max(ay, by) // cell) + 1):
                    ring_grid.setdefault((cx, cy), []).append(i)
        bx0, by0, bx1, by1 = c.bb
        for ei in self._road_edges(bx0 - 5.0, by0 - 5.0, bx1 + 5.0, by1 + 5.0):
            e = w.edges[ei]
            pts = e["pts"]
            if not any(c.near(px, py, 5.0) for px, py in (pts[0], pts[-1], pts[len(pts) // 2])) and \
                    not any(c.near(px, py, 5.0) for px, py in pts):
                continue
            for k in range(len(pts) - 1):
                (ax, ay), (bx, by) = pts[k], pts[k + 1]
                candidates = set()
                for cx in range(int(min(ax, bx) // cell), int(max(ax, bx) // cell) + 1):
                    for cy in range(int(min(ay, by) // cell), int(max(ay, by) // cell) + 1):
                        candidates.update(ring_grid.get((cx, cy), ()))
                for i in sorted(candidates):
                    (rx, ry), (sx, sy) = ring[i], ring[(i + 1) % n]
                    if max(ax, bx) < min(rx, sx) or min(ax, bx) > max(rx, sx) or max(ay, by) < min(ry, sy) or min(ay, by) > max(ry, sy):
                        continue
                    t = _cross((ax, ay), (bx, by), (rx, ry), (sx, sy))
                    if t is not None:
                        x = ax + (bx - ax) * t
                        y = ay + (by - ay) * t
                        hits.append((-vehicles_rank(e["cls"]), x, y, max(6.0, e.get("w", 6.0) + 3.0), i))
        hits.sort()
        gates = []
        for _r, x, y, gw, i in hits:
            if all(math.hypot(x - g[0], y - g[1]) > 40 for g in gates):
                gates.append((x, y, gw, i))
            if len(gates) >= 16:                                   # every street into it gets a checkpoint (traffic never drives through a fence)
                break
        if not gates:                                              # no road in: a gate where the nearest road is
            cx_, cy_ = sum(xs) / len(xs), sum(ys) / len(ys)
            p = w.nearest_drive_point(cx_, cy_, 900)
            tx, ty = (p[0], p[1]) if p else (cx_, cy_)
            i = min(range(n), key=lambda i: _seg_d2(tx, ty, *ring[i], *ring[(i + 1) % n]))
            (ax, ay), (bx, by) = ring[i], ring[(i + 1) % n]
            L2 = (bx - ax) ** 2 + (by - ay) ** 2 or 1.0
            t = max(0.15, min(0.85, ((tx - ax) * (bx - ax) + (ty - ay) * (by - ay)) / L2))
            gates.append((ax + (bx - ax) * t, ay + (by - ay) * t, 7.0, i))
        per = sum(math.hypot(ring[(i + 1) % n][0] - ring[i][0], ring[(i + 1) % n][1] - ring[i][1]) for i in range(n))
        want = max(2, min(8, int(per / 275) + 1))                   # Martin: twice as many checkpoints                    # big barracks: extra checkpoints where a street runs close
        if len(gates) < want:
            cand = []
            for i in range(n):
                (ax, ay), (bx, by) = ring[i], ring[(i + 1) % n]
                L = math.hypot(bx - ax, by - ay)
                for k in range(1, int(L / 20)):
                    t = k * 20 / L
                    if 0.15 < t < 0.85:
                        x, y = ax + (bx - ax) * t, ay + (by - ay) * t
                        q = w.nearest_drive_point(x, y, 80)
                        if q:
                            cand.append((math.hypot(q[0] - x, q[1] - y), x, y, i))
            for d_, x, y, i in sorted(cand):
                if len(gates) >= want:
                    break
                if all(math.hypot(x - g[0], y - g[1]) > 90 for g in gates):
                    gates.append((x, y, 7.0, i))
        sgn = 1.0 if _area(ring) > 0 else -1.0
        gap_o, gap_i = [], []
        for gi, (x, y, gw, i) in enumerate(gates):
            (ax, ay), (bx, by) = ring[i], ring[(i + 1) % n]
            L = math.hypot(bx - ax, by - ay) or 1.0
            onx, ony = (by - ay) / L * sgn, -(bx - ax) / L * sgn      # outward
            along = math.atan2(by - ay, bx - ax)
            c.gates.append((x, y, along, gw, onx, ony))
            gap_o.append((x, y, gw))
            gap_i.append((x - onx * 3.5, y - ony * 3.5, gw))
            out = math.atan2(ony, onx)
            bx_, by_ = x - onx * 1.75 + math.cos(along) * (gw / 2 + 1.4), y - ony * 1.75 + math.sin(along) * (gw / 2 + 1.4)
            c.booths.append((bx_, by_, along))
            c.posts += [(x - onx * 1.75 - math.cos(along) * (gw / 2 + 0.6), y - ony * 1.75 - math.sin(along) * (gw / 2 + 0.6), out),
                        (x - onx * 6.0 + math.cos(along) * (gw / 2 - 0.4), y - ony * 6.0 + math.sin(along) * (gw / 2 - 0.4), out)]
            z = w.ground_y(x, y)
            c.signs.append((x + onx * 0.4, y + ony * 0.4, z + 3.6, out, 6.4, 1.6))
            if gi == 0:
                c.flat.append((x - onx * 12.0, y - ony * 12.0, 4.0, out))
                c.out_pt = self._street(x + onx * 20.0, y + ony * 20.0, c)
        self._fence_ring(c, ring, 2.7, True, gap_o)
        self._fence_ring(c, inner, 2.7, True, gap_i)
        c.route = _offset(ring, 6.5)
        # bunkers: a row of arch shelters facing the main gate, then the motor pool
        area = abs(_area(ring))
        nb = 2 if area < 45000 else (3 if area < 250000 else 4)
        g0 = c.gates[0]
        deep = _offset(ring, 14.0)
        if abs(_area(deep)) < 1000 or (_area(deep) > 0) != (_area(ring) > 0):
            deep = _offset(ring, 9.0)
        blds = self._bld_near((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, max(max(xs) - min(xs), max(ys) - min(ys)) / 2 + 10)
        x0, y0 = min(xs), min(ys)
        nx, ny = int((max(xs) - x0) / 6.0), int((max(ys) - y0) / 6.0)
        cands = [(math.hypot(x - g0[0], y - g0[1]), x, y)
                 for x, y in _grid_points_in_ring(deep, x0, y0, nx, ny, 6.0)]
        cands.sort()
        rng = self.rng

        def clear_box(x, y, h, L, W):
            ux, uy, vx, vy = math.cos(h), math.sin(h), -math.sin(h), math.cos(h)
            pts = [(x + ux * a * L / 2 + vx * b * W / 2, y + uy * a * L / 2 + vy * b * W / 2) for a in (-1, -0.5, 0, 0.5, 1) for b in (-1, 0, 1)]
            if not all(_inside(px, py, deep) for px, py in pts):
                return False
            if sum(self._road(px, py) for px, py in pts) > 3:
                return False
            if any(_inside(px, py, r) for px, py in pts for r, _h, _b in blds):
                return False
            if any(_seg_d2(x, y, *e_[:4]) < (max(L, W) / 2 + 1.0) ** 2 for e_ in w.edges_near(x, y, max(L, W) / 2 + 2.0)):
                return False
            return all(math.hypot(x - bx, y - by) > 12.0 for bx, by, _h in c.bunkers)
        for _d, x, y in cands:
            if len(c.bunkers) >= nb or _d < 25.0:
                if len(c.bunkers) >= nb:
                    break
                continue
            h = math.atan2(g0[1] - y, g0[0] - x)                    # open end towards the main gate
            if not clear_box(x, y, h, 16.0, 8.0):
                continue
            c.bunkers.append((x, y, h))
            vx, vy = -math.sin(h), math.cos(h)
            for k in (1, -1, 2, -2):                                 # neighbours side by side
                if len(c.bunkers) >= nb:
                    break
                nx_, ny_ = x + vx * 9.0 * k, y + vy * 9.0 * k
                if clear_box(nx_, ny_, h, 16.0, 8.0):
                    c.bunkers.append((nx_, ny_, h))
        lucky = rng.randrange(len(c.bunkers)) if c.bunkers else -1
        for i, (x, y, h) in enumerate(c.bunkers):
            c.spots.append([x, y, h, vehicles.BTR, i != lucky])
            c.posts.append((x + math.cos(h) * 9.5 + math.sin(h) * 3.5, y + math.sin(h) * 9.5 - math.cos(h) * 3.5, h))
        kinds = vehicles.ARMY_CARS * (5 if area > 150000 else 4 if area > 45000 else 2)      # Martin: a much fuller motor pool
        av = [(x, y, 10.0) for x, y, _h in c.bunkers]
        c.spots += self._park(c, deep, None, kinds, (g0[0], g0[1]), av, math.atan2(g0[5], g0[4]) + math.pi / 2)
        # a wall sign on the biggest building near the main gate
        best = None
        for r_, h_, bb_ in blds:
            cx_, cy_ = (bb_[0] + bb_[2]) / 2, (bb_[1] + bb_[3]) / 2
            if _inside(cx_, cy_, ring):
                score = (bb_[2] - bb_[0]) * (bb_[3] - bb_[1]) / (1.0 + math.hypot(cx_ - g0[0], cy_ - g0[1]) / 60.0)
                if best is None or score > best[0]:
                    best = (score, r_, h_)
        if best is not None:
            wall = self._wall_facing(best[1], g0[0], g0[1])
            if wall is not None:
                wx, wy, wn = wall
                c.signs.append((wx + math.cos(wn) * 0.15, wy + math.sin(wn) * 0.15, w.ground_y(wx, wy) + max(3.0, min(best[2] - 1.8, 6.0)), wn, 4.8, 1.2))
        return c

    # ------------------------------------------------------------------ per frame
    def update(self, dt):
        sim = self.sim
        self.ignore = bool(getattr(sim, "cfg_ignore_law", False))
        if sim.client:
            return
        fx, fy = sim.focus()[:2]
        self.release_grace = max(0.0, self.release_grace - dt)
        self.barb_cd = max(0.0, self.barb_cd - dt)
        if self.bust is not None:
            self._tick_bust(dt)
        self._chk -= dt
        check = self._chk <= 0
        if check:
            self._chk = 0.5
            active = []
            for c in self.list:
                d = c.dist(fx, fy)
                if not c.active and d < NEAR:
                    self._spawn(c, fx, fy)
                elif c.active and d > FAR:
                    self._despawn(c)
                elif c.active:
                    self._respawn_cars(c, fx, fy)
                if c.active:
                    active.append(c)
            self._active = active
        else:
            active = getattr(self, "_active", None)
            if active is None:
                active = self._active = [c for c in self.list if c.active]
        for c in active:
            if c.pass_t > 0.0:
                c.pass_t = max(0.0, c.pass_t - dt)
            self._guards(c, dt, fx, fy)
            self._keep_out(c)
        self._barbs(dt)
        self._rams()
        car = sim.car
        if sim.mode == "car" and car is not None and car.kind == vehicles.BTR and sim.riding is None and self.btr_tip is not car:
            self.btr_tip = car
            sim.ev("btr_board")

    def _spawn(self, c, fx, fy):
        c.active = True
        c.state, c.warn_t, c.calm_t = "calm", 0.0, 0.0
        self._respawn_cars(c, fx, fy)
        import actors
        rng, sim = self.rng, self.sim
        arch = vehicles.SOLDIER if c.kind == "army" else vehicles.BOUNCER if c.kind == "public" else vehicles.COP
        roles = [("post", p) for p in c.posts]
        npat = 0 if c.kind == "public" else 2 if c.kind == "police" else min(6, 2 + len(c.route) // 8)
        for k in range(npat):
            roles.append(("patrol", k * len(c.route) // max(1, npat)))
        for role, arg in roles:
            p = actors.Ped()
            p.arch = arch
            p.shirt, p.skin = rng.randrange(3), rng.randrange(4)
            p.hp = 260.0 if c.kind == "army" else 140.0 if c.kind == "public" else 220.0
            if role == "post":
                p.x, p.y, p.h = arg
                p.post = arg
                p.rk = None
            else:
                p.x, p.y = c.route[arg]
                p.h = 0.0
                p.post = None
                p.rk = arg
            p.home = (p.x, p.y, p.h)
            p.mode, p.t, p.v = "guard", 0.0, 0.0
            p.cmp, p.gcd, p.ghp, p.said = c, 0.0, p.hp, 0.0
            p.gz = self.w.level(p.x, p.y, -1e9)
            sim.peds.list.append(p)
            c.guards.append(p)

    def _despawn(self, c):
        c.active = False
        peds = self.sim.peds.list
        for p in c.guards:
            if p in peds and p.mode == "guard":
                peds.remove(p)
        c.guards = []
        c.live = {}
        c.taken = set()

    def _respawn_cars(self, c, fx, fy):
        sim = self.sim
        import actors
        for i, (x, y, h, kind, locked) in enumerate(c.spots):
            b = c.live.get(i)
            if b is not None:
                if b in sim.bodies and b.alive and math.hypot(b.x - x, b.y - y) < 4.0:
                    continue
                if b in sim.bodies or (b is sim.car):
                    c.taken.add(i)                                  # driven off / wrecked: not replaced while we are here
                    continue
                if i in c.taken:
                    continue
            if i in c.taken or math.hypot(x - fx, y - fy) > NEAR or math.hypot(x - fx, y - fy) < 8.0:
                continue
            # Multiplayer reserves negative parking IDs for compound spaces outside world.parked.
            slot = -1 - ((round(x * 10) & 0xffffffff) << 32 | (round(y * 10) & 0xffffffff))
            if slot in sim.gone:
                continue
            nb = (actors.Apc if kind == vehicles.BTR else actors.Body)(x, y, h, kind, 0)
            if hasattr(sim, "mp_send"):
                nb.parked_idx = slot
            nb.locked = bool(locked)
            nb.fuel = 1.0 if kind == vehicles.BTR else self.rng.uniform(0.5, 1.0)
            nb.az = self.w.ground_y(x, y)
            sim.bodies.append(nb)
            c.live[i] = nb

    # ------------------------------------------------------------------ guards
    def _player(self):
        sim = self.sim
        if sim.mode == "car" and sim.car is not None:
            return sim.car.x, sim.car.y, True
        wk = sim.walker
        if wk is None:
            return None
        return wk.x, wk.y, False

    def _shout(self, c, p, key):
        lines = (ARMY_TXT if c.kind == "army" else PUBLIC_TXT if c.kind == "public" else POLICE_TXT)[key]
        txt = self.rng.choice(lines)
        self.sim.ev("shout", text=txt, x=p.x, y=p.y, who=vehicles.PED_NAMES[p.arch])
        return txt

    def _guards(self, c, dt, fx, fy):
        import actors
        sim, w = self.sim, self.w
        live = [p for p in c.guards if p in sim.peds.list and p.mode == "guard"]
        c.guards = live
        pl = self._player()
        wk = sim.walker
        if any(p.hp < p.ghp - 0.01 for p in live):
            c.pass_t = 0.0                                             # hit a guard: the pass is gone
        alive = pl is not None and (sim.mode == "car" or (wk is not None and wk.health > 0)) and not self.ignore and c.pass_t <= 0   # debug toggle / a pass
        if self.ignore or c.pass_t > 0:
            c.state = "calm"
            for p in live:
                p.ghp = p.hp
        inside = alive and self.bust is None and c.inside(pl[0], pl[1])
        # a guard who got hit: the gloves are off (and if you punched him from up close, he cuffs you there and then)
        for p in live:
            if p.hp < p.ghp - 0.01:
                p.ghp = p.hp
                if c.state != "arrest":
                    c.state = "arrest"
                    self._shout(c, p, "arrest")
                if c.kind != "public" and alive and sim.mode == "foot" and wk is not None and math.hypot(wk.x - p.x, wk.y - p.y) < 2.4 and self.bust is None:
                    self._start_bust(c, p)
                    return
        if inside and self.release_grace <= 0.0 and self.bust_screen <= 0.0:
            c.calm_t = 0.0
            if c.state == "calm":
                c.state, c.warn_t = "warn", WARN_S[c.kind]
                g = min(live, key=lambda q: (q.x - pl[0]) ** 2 + (q.y - pl[1]) ** 2, default=None)
                if g is not None:
                    sim.ev("compound_warn", kind=c.kind, text=self._shout(c, g, "warn"), x=g.x, y=g.y)
            elif c.state == "warn":
                c.warn_t -= dt
                if c.warn_t <= 0:
                    c.state = "arrest"
                    g = min(live, key=lambda q: (q.x - pl[0]) ** 2 + (q.y - pl[1]) ** 2, default=None)
                    if g is not None:
                        self._shout(c, g, "arrest")
                    sim.ev("compound_alarm", kind=c.kind)
        elif c.state != "calm":
            c.calm_t += dt
            if c.calm_t > CALM_S or not alive:
                c.state = "calm"
        near = sorted(live, key=lambda q: (q.x - fx) ** 2 + (q.y - fy) ** 2)
        chasers = set(id(q) for q in near[: (2 if c.state == "warn" else 6)]) if c.state != "calm" else set()
        shooting = 0
        for p in live:
            if getattr(p, "down_t", 0.0) > 0.0:                                # knocked down by a bullet: lies there
                p.v = 0.0
                continue
            p.gcd = max(0.0, p.gcd - dt)
            p.said = max(0.0, p.said - dt)
            tx, ty, sp = None, None, 0.0
            if self.bust is not None and self.bust.get("g") is p:
                continue
            if id(p) in chasers and pl is not None and alive:
                d = math.hypot(pl[0] - p.x, pl[1] - p.y)
                face = math.atan2(pl[1] - p.y, pl[0] - p.x)
                if c.state == "warn":
                    tx, ty, sp = pl[0], pl[1], 1.6 if d > 3.0 else 0.0
                else:
                    in_car = sim.mode == "car"
                    running = (not in_car) and wk is not None and wk.speed > 7.0
                    if c.kind == "public":
                        if not in_car and d < 1.45 and wk is not None:
                            p.h = face
                            if p.gcd <= 0.0:
                                kick = self.rng.random() < 0.35
                                p.gcd, p.atk_t, p.atk_kind = 0.85, 0.38, (5 if kick else 4)
                                wk.health -= 9.0 if kick else 7.5
                                wk.hurt_t = 0.35
                                sim.ev("punch", x=p.x, y=p.y, hit=True)
                                sim.ev("hit", x=wk.x, y=wk.y, kick=kick)
                                if wk.health <= 0.0:
                                    wk.cause = "fight"
                                    sim.ev("walker_dead", cause="fight")
                            tx, ty, sp = None, None, 0.0
                        elif in_car:
                            lim = c.inside(pl[0], pl[1]) or d < 8.0
                            tx, ty, sp = (pl[0], pl[1], 4.8) if (lim and d > 2.8) else (None, None, 0.0)
                        else:
                            lim = c.inside(pl[0], pl[1]) or d < 14.0
                            tx, ty, sp = (pl[0], pl[1], 5.2) if lim else (None, None, 0.0)
                    elif c.kind == "army" and ((in_car and sim.car.speed >= 1.5) or running) and 2.0 < d < 55.0 and shooting < 3:
                        shooting += 1
                        sp, tx, ty = 0.0, None, None
                        p.h = face
                        if p.gcd <= 0 and actors.on_camera(sim, p.x, p.y):
                            p.gcd = self.rng.uniform(0.9, 1.6)
                            self._fire(p, face, d)
                    else:
                        lim = c.inside(pl[0], pl[1]) or d < 6.0
                        tx, ty, sp = (pl[0], pl[1], 5.2) if lim else (None, None, 0.0)
                        if not in_car and wk is not None and d < 1.15 and self.bust is None:
                            self._start_bust(c, p)
                            return
                        if in_car and sim.car.kind != vehicles.BTR and sim.car.speed < 1.5 and d < 4.2 and self.bust is None:   # nobody pulls you out of a БТР
                            import actors
                            if actors.reach(sim.car, p.x, p.y) < 2.6:
                                self._start_bust(c, p)
                                return
                if tx is None:
                    p.h = face
            else:
                if p.post is not None:
                    tx, ty = p.post[0], p.post[1]
                    sp = 1.4 if math.hypot(tx - p.x, ty - p.y) > 0.4 else 0.0
                    if sp == 0.0:
                        p.h += ((p.post[2] - p.h + math.pi) % (2 * math.pi) - math.pi) * min(1.0, dt * 3)
                elif c.route:
                    q = c.route[p.rk % len(c.route)]
                    if math.hypot(q[0] - p.x, q[1] - p.y) < 1.0:
                        p.rk = (p.rk + 1) % len(c.route)
                        q = c.route[p.rk]
                    tx, ty, sp = q[0], q[1], 1.3
            if tx is not None and sp > 0:
                dx, dy = tx - p.x, ty - p.y
                dd = math.hypot(dx, dy)
                if dd > 1e-3:
                    st = min(dd, sp * dt)
                    nx, ny = p.x + dx / dd * st, p.y + dy / dd * st
                    if c.kind != "army" or c.inside(nx, ny) or not c.inside(p.x, p.y):
                        p.x, p.y = nx, ny
                    p.h = math.atan2(dy, dx)
                    p.anim += st
                    p.v = sp
                else:
                    p.v = 0.0
            else:
                p.v = 0.0
            p.vx = p.vy = 0.0
            p.gz = w.level(p.x, p.y, p.gz if p.gz is not None else -1e9)

    def _fire(self, p, ang, d):
        """A soldier's Калаш burst at the player (the bullets hit you, your car, or whatever is in the way)."""
        sim = self.sim
        spread = 0.07 + min(0.06, d / 800.0)
        a = ang + self.rng.uniform(-spread, spread)
        gz = (p.gz - self.w.ground_y(p.x, p.y)) if p.gz is not None else 0.0     # projectile z is above the ground
        sim.shots.fire(p.x + math.cos(a) * 0.7, p.y + math.sin(a) * 0.7, a, "bullet", SOLDIER_DMG, 60.0, gz + 1.15, src=p, speed=24.0)       # pistol rounds: slow, dodgeable
        sim.ev("gunfire", x=p.x, y=p.y, kind="pistol", by="cop")

    # ------------------------------------------------------------------ arrest
    def _start_bust(self, c, g):
        from crosswalks import crosses_wall
        sim = self.sim
        target = sim.car if sim.mode == "car" else sim.walker
        if target is None or getattr(g, "down_t", 0.0) > 0 or getattr(target, "indoor", None) is not None:
            return
        if sim.mode == "car" and (not target.alive or target.speed >= 2.0 or target.kind == vehicles.BTR):
            return
        if target.az is not None and g.gz is not None and abs(target.az - g.gz) > 1.8:
            return
        if crosses_wall(sim.w, g.x, g.y, target.x, target.y):
            return
        sim.jack = None
        lines = ARMY_TXT if c.kind == "army" else PUBLIC_TXT if c.kind == "public" else POLICE_TXT
        if sim.mode == "car" and sim.car is not None:
            car = sim.car
            car.vx = car.vy = car.w = 0.0
            if car.kind not in vehicles.BIKES and car.kind not in vehicles.FLY:
                self.bust = {
                    "t": 0.0, "g": g, "c": c, "car": car,
                    "pull": 0.0, "pulled": False, "drag_t": 0.0,
                    "gx0": g.x, "gy0": g.y,
                }
                sim.ev("shout", text="Излези од колата! " + self.rng.choice(lines["cuff"]),
                       x=g.x, y=g.y, who=vehicles.PED_NAMES[g.arch])
                return
            sim.exit_car()
            if sim.mode != "foot":
                return
        wk = sim.walker
        if wk is None:
            return
        wk.vx = wk.vy = 0.0
        self.bust = {"t": 0.0, "g": g, "c": c}
        sim.ev("shout", text=self.rng.choice(lines["cuff"]), x=g.x, y=g.y, who=vehicles.PED_NAMES[g.arch])
        sim.ev("cuffs", x=wk.x, y=wk.y)

    def _tick_bust(self, dt):
        import actors
        sim = self.sim
        b = self.bust
        g = b["g"]
        car = b.get("car")
        if car is not None and not b.get("pulled"):
            if sim.mode != "car" or sim.car is not car or not car.alive:
                car.door = 0.0
                self.bust = None
                return
            car.vx = car.vy = car.w = 0.0
            b["pull"] += dt
            pt = b["pull"]
            dx_, dy_ = actors.door_point(car, 0.65)
            lx, ly = math.sin(car.h), -math.cos(car.h)
            if pt < 0.35:
                k = min(1.0, pt / 0.35)
                g.x = b["gx0"] + (dx_ - b["gx0"]) * k
                g.y = b["gy0"] + (dy_ - b["gy0"]) * k
                g.anim += dt * 3.0
                g.v = 1.0
                g.h = math.atan2(dy_ - b["gy0"], dx_ - b["gx0"]) if (dx_ - b["gx0"]) ** 2 + (dy_ - b["gy0"]) ** 2 > 0.01 else math.atan2(-ly, -lx)
            else:
                g.x, g.y, g.v = dx_, dy_, 0.0
                g.h = math.atan2(-ly, -lx)
                if car.door == 0.0:
                    sim.ev("door", body=car)
                car.door = min(1.0, (pt - 0.35) / 0.30)
                if pt >= 0.55:
                    g.atk_t, g.atk_kind = 0.14, 4
            g.gz = self.w.level(g.x, g.y, g.gz if g.gz is not None else -1e9)
            if pt >= 0.72:
                sim.exit_car(force=True)
                wk = sim.walker
                if wk is None or sim.mode != "foot":
                    car.door = 0.0
                    self.bust = None
                    return
                sx, sy = actors.door_point(car, -0.15)
                ex, ey = actors.door_point(car, 1.15)
                wk.x, wk.y = sx, sy
                wk.vx = wk.vy = 0.0
                wk.az = self.w.level(sx, sy, car.az if car.az is not None else -1e9)
                b["pulled"] = True
                b["drag_t"] = 0.0
                b["sx"], b["sy"] = sx, sy
                b["ex"], b["ey"] = ex, ey
                b["gx1"], b["gy1"] = g.x, g.y
            return
        wk = sim.walker
        if wk is None or sim.mode != "foot":
            if car is not None:
                car.door = 0.0
            self.bust = None
            return
        if car is not None and b.get("pulled") and b.get("drag_t", 1.0) < 0.55:
            car.vx = car.vy = car.w = 0.0
            b["drag_t"] += dt
            k = min(1.0, b["drag_t"] / 0.50)
            wk.x = b["sx"] + (b["ex"] - b["sx"]) * k
            wk.y = b["sy"] + (b["ey"] - b["sy"]) * k
            wk.vx = wk.vy = 0.0
            wk.anim += dt * 2.5
            wk.az = self.w.level(wk.x, wk.y, wk.az if wk.az is not None else -1e9)
            gx2, gy2 = actors.door_point(car, 1.65)
            g.x = b["gx1"] + (gx2 - b["gx1"]) * k
            g.y = b["gy1"] + (gy2 - b["gy1"]) * k
            g.h = math.atan2(wk.y - g.y, wk.x - g.x)
            wk.h = math.atan2(g.y - wk.y, g.x - wk.x)
            g.atk_t, g.atk_kind = 0.14, 4
            g.v = 0.8
            g.gz = self.w.level(g.x, g.y, g.gz if g.gz is not None else -1e9)
            if b["drag_t"] >= 0.55:
                sim.ev("cuffs", x=wk.x, y=wk.y)
            return
        if car is not None and car.door > 0.0:
            car.door = max(0.0, car.door - dt / 0.35)
            if car.door <= 0.0:
                sim.ev("door_shut", body=car)
        b["t"] += dt
        g = b["g"]
        if b["t"] >= 2.0:
            if "target" not in b:
                gates = getattr(b["c"], "gates", ())
                b["target"] = (min(gates, key=lambda gate: math.hypot(gate[0] - wk.x, gate[1] - wk.y))[:2]
                               if gates else (wk.x + 5 * math.cos(wk.h), wk.y + 5 * math.sin(wk.h)))
            tx, ty = b["target"]
            dx, dy = tx - wk.x, ty - wk.y
            distance = math.hypot(dx, dy)
            if distance > .5:
                wk.h = math.atan2(dy, dx)
                step = min(distance - .5, 1.4 * dt)
                wk.x += dx / distance * step
                wk.y += dy / distance * step
                wk.anim += step
                if wk.az is not None:
                    wk.push_out(self.w)
                b["walking"] = True
            else:
                b["walking"] = False
        bx, by = wk.x - math.cos(wk.h) * 0.75, wk.y - math.sin(wk.h) * 0.75     # the guard steps in behind you
        dx, dy = bx - g.x, by - g.y
        dd = math.hypot(dx, dy)
        if dd > 0.05:
            st = min(dd, 3.0 * dt)
            g.x += dx / dd * st
            g.y += dy / dd * st
            g.anim += st
            g.v = 1.0
        else:
            g.v = 0.0
        g.h = wk.h
        if b["t"] >= BUST_S:
            self._busted(b["c"])

    def _busted(self, c):
        sim = self.sim
        wk = sim.walker
        import characters
        import hero_profiles
        import wanted

        crimes = getattr(sim.wanted, "crimes", {}) if sim.wanted is not None else {}
        charges = []
        for kind, label in wanted.BUST_LABELS.items():
            count = crimes.get(kind, 0) - self._bust_crime_counts.get(kind, 0)
            if count > 0:
                charges.append((label, count))
        self._bust_crime_counts = dict(crimes)
        regular_bail = sim.money - sim.money // 2
        hero_id = characters.LIKOVI[getattr(sim, "lik", 0) % len(characters.LIKOVI)][0]
        guarantor = None
        if hero_profiles.stat(hero_id, "harizma") >= 80:
            friends = [name for hid, name, *_ in characters.LIKOVI if hid != hero_id]
            if friends:
                guarantor = self.rng.choice(friends)
        bail = regular_bail // 2 if guarantor else regular_bail
        sim.money -= bail
        lost = bail
        guns = sum(1 for k, v in wk.guns.items() if v > 0)
        wk.guns = {}
        wk.weapon = "fist"
        x, y = c.out_pt or (c.ring[0][0], c.ring[0][1])
        if c.inside(x, y):
            cx_ = (c.bb[0] + c.bb[2]) * 0.5
            cy_ = (c.bb[1] + c.bb[3]) * 0.5
            dx_, dy_ = x - cx_, y - cy_
            dl_ = math.hypot(dx_, dy_) or 1.0
            x, y = x + (dx_ / dl_) * 5.0, y + (dy_ / dl_) * 5.0
        wk.x, wk.y = x, y
        wk.az, wk.vz, wk.vx, wk.vy = None, 0.0, 0.0, 0.0
        wk.inv_t = 3.0
        wk.health = max(wk.health, 25.0)
        sim.safe = (x, y, wk.h)
        sim.safe_z = None
        self.bust = None
        self.bust_screen = 1.0
        self.release_grace = 15.0
        self.bust_info = {"charges": charges, "bail": bail, "guarantor": guarantor}
        c.state, c.calm_t = "calm", 0.0
        for p in c.guards:
            p.x, p.y, p.h = p.home
            p.ghp = p.hp
        if sim.wanted is not None:
            sim.wanted.clear("busted")
        sim.stats["busted"] = sim.stats.get("busted", 0) + 1
        sim.ev("busted", lost=lost, guns=guns, kind=c.kind)

    def busted_pose(self):
        """0 = not arrested, 1 = hands up, 2 = cuffed (for the renderer)."""
        if self.bust is None:
            return 0
        return 1 if self.bust["t"] < 0.9 else 2

    # ------------------------------------------------------------------ barbed wire
    def _keep_out(self, c):
        """Passers-by never walk through the fence: one who would step in turns round on the spot."""
        x0, y0, x1, y1 = c.bb
        lst = self.sim.peds.list
        for p in list(lst):
            if p.mode not in ("walk", "flee") or not (x0 - 2 < p.x < x1 + 2 and y0 - 2 < p.y < y1 + 2):
                continue
            ins = c.inside(p.x, p.y)
            was = getattr(p, "_cin", None)
            if ins and was is None and p.mode == "walk":               # spawned on a footpath inside: not a passer-by, gone
                lst.remove(p)
                continue
            if ins and was is False:
                p.x, p.y = p._cxy
                p.d = -p.d
                p.h += math.pi
                continue
            p._cin = ins
            p._cxy = (p.x, p.y)

    def _rams(self):
        """A car that hits a fence hard enough flattens a section of it (the gap stays)."""
        for k, d in list(self.sim.events):
            if k != "crash" or d.get("kind") != "wall":
                continue
            b = d.get("body")
            if d.get("impact", 0) <= (3.0 if getattr(b, "kind", -1) == vehicles.BTR else RAM_V):
                continue
            x, y = d["x"], d["y"]
            for c in self.list:
                if not c.near(x, y, 6.0):
                    continue
                for f in list(c.fence):
                    if _seg_d2(x, y, *f[:4]) < 2.5 ** 2:
                        self._break(c, f, x, y)

    def drop_cutters(self):
        """Wire cutters (Макази) lying in the street by every police station and barracks (with each fresh set of weapons)."""
        for c in self.list:
            if c.kind == "public":
                continue
            gx, gy, al, gw, onx, ony = c.gates[0]
            self.sim.pickups.append([gx + onx * 12.0 + math.cos(al) * (gw / 2 + 6.0), gy + ony * 12.0 + math.sin(al) * (gw / 2 + 6.0),
                                     "cutters", True, 0.0])

    def cut(self, x, y, h):
        """Макази: the player snips a 1.6 m hole in the fence section right in front of them, quietly (no alarm; the guards
        still react once they see you inside).  -> True when there was fence to cut."""
        px, py = x + math.cos(h) * 0.9, y + math.sin(h) * 0.9
        for c in self.list:
            for f in c.fence:
                ax, ay, bx, by = f[:4]
                L2 = (bx - ax) ** 2 + (by - ay) ** 2 or 1.0
                t = max(0.0, min(1.0, ((px - ax) * (bx - ax) + (py - ay) * (by - ay)) / L2))
                if math.hypot(ax + (bx - ax) * t - px, ay + (by - ay) * t - py) < 0.9:
                    self._break(c, f, px, py, 0.8, "fence_cut")
                    return True
        return False

    def apply_gap(self, x, y, ux, uy, half):
        # Intersect the original gap with any pieces left by earlier cuts.
        for c in self.list:
            for f in list(c.fence):
                ax, ay, bx, by = f[:4]
                if max(abs((px-x)*uy - (py-y)*ux) for px, py in ((ax, ay), (bx, by))) > 0.01:
                    continue
                ends = [(px-x)*ux + (py-y)*uy for px, py in ((ax, ay), (bx, by))]
                if min(ends) < half and max(ends) > -half:
                    self._break(c, f, x, y, half, "fence_cut" if half == 0.8 else "fence_down", remote=True)

    def _break(self, c, f, x, y, half=2.6, event="fence_down", remote=False):
        ax, ay, bx, by, h, barbed = f
        L = math.hypot(bx - ax, by - ay) or 1.0
        t = ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / (L * L)
        g = half / L                                                   # a 5 m gap round a ram, 1.6 m for the cutters
        if not remote and hasattr(self.sim, "mp_send"):
            gap = [ax + t*(bx-ax), ay + t*(by-ay), (bx-ax)/L, (by-ay)/L, half]
            self.sim.mp_gaps.append(gap)
            self.sim.mp_send(dict(t="gap", gap=gap))
        c.fence.remove(f)
        self._del_wall(ax, ay, bx, by)
        for t0, t1 in ((0.0, t - g), (t + g, 1.0)):
            if (t1 - t0) * L > 0.8:
                q = (ax + (bx - ax) * t0, ay + (by - ay) * t0, ax + (bx - ax) * t1, ay + (by - ay) * t1, h, barbed)
                c.fence.append(q)
                self._add_wall(*q[:4])
        self._barb = {}
        for c2 in self.list:
            for q in c2.fence:
                if q[5]:
                    for gx in range(int(min(q[0], q[2]) // 16), int(max(q[0], q[2]) // 16) + 1):
                        for gy in range(int(min(q[1], q[3]) // 16), int(max(q[1], q[3]) // 16) + 1):
                            self._barb.setdefault((gx, gy), []).append(q)
        c.ver += 1
        self.sim.ev(event, x=x, y=y, army=c.kind == "army")

    def _del_wall(self, ax, ay, bx, by):
        w = self.w
        cg = w.cg
        for cx in range(int(min(ax, bx) // cg), int(max(ax, bx) // cg) + 1):
            for cy in range(int(min(ay, by) // cg), int(max(ay, by) // cg) + 1):
                cell = w.cgrid.get((cx, cy))
                if cell and (ax, ay, bx, by) in cell:
                    cell.remove((ax, ay, bx, by))

    # ------------------------------------------------------------------ gate places (1-4 tooltip menus)
    def gate_pois(self):
        """[([x, y, cat, name], (title, menu))] for every gate: a walk-up place just outside it."""
        out = []
        for c in self.list:
            for i, (gx, gy, al, gw, onx, ony) in enumerate(c.gates):
                x, y = gx + onx * 4.0 + math.cos(al) * (gw / 2 + 2.0), gy + ony * 4.0 + math.sin(al) * (gw / 2 + 2.0)
                grant = (lambda c_=c: setattr(c_, "pass_t", PASS_S))
                if c.kind == "police":
                    nm = "Дежурна служба"
                    menu = [("За станицата", 0, 0, 0, f"{c.name}: дежурна служба од 0 до 24 часот, итни случаи 192. Влез само со дозвола"),
                            ("Побарај дозвола за влез", 0, 0, 0, "Дежурниот те пушта внатре. Имаш една минута", grant),
                            ("Плати казна", 200, 0, 0, "Казната е платена. Чисто досие... засега"),
                            ("Пријави кражба", 0, 0, 0, "Записникот е составен. Ќе ве известиме")]
                elif c.kind == "army":
                    nm = "Контролен пункт"
                    menu = [("За касарната", 0, 0, 0, f"{c.name}, Армија на Република Македонија. Воен објект, влез забранет"),
                            ("Побарај дозвола за влез", 100, 0, 0, "Дежурниот офицер те пушта. Една минута, ништо не допирај", grant),
                            ("Воена конзерва", 60, 25, 0, "Паштета од 1987. Изненадувачки добра"),
                            ("Прашај за регрутација", 0, 0, 0, "Дојди во понеделник во седум со лична карта")]
                else:
                    nm = "Јавен влез"
                    menu = [(f"За {c.name.lower()}", 0, 0, 0, f"{c.name}. Влез само со дозвола од обезбедувањето"),
                            ("Побарај дозвола за влез", 0, 0, 0, "Обезбедувањето те пушта. Имаш една минута", grant),
                            ("Плати за влез", 100, 0, 0, "Платена е еднократна дозвола за влез", grant)]
                out.append(([x, y, "police" if c.kind == "police" else "public", f"{nm} {i + 1}" if len(c.gates) > 1 else nm], (c.name, menu)))
        self.places = [p for p, _m in out]                           # the gate pins (hud.draw_gate_markers)
        return out

    def _barbs(self, dt):
        sim = self.sim
        if not self._barb or self.barb_cd > 0:
            return
        if sim.mode == "foot" and sim.walker is not None and sim.walker.health > 0:
            wk = sim.walker
            r2 = 0.62 ** 2
            for f in self._barb.get((int(wk.x // 16), int(wk.y // 16)), ()):
                if _seg_d2(wk.x, wk.y, *f[:4]) < r2:
                    self.barb_cd = 0.8
                    wk.health -= BARB_DMG
                    wk.hurt_t = 0.4
                    if wk.health <= 0:
                        wk.cause = "barbed"
                        sim.ev("walker_dead", cause="barbed")
                    sim.ev("barbed", x=wk.x, y=wk.y)
                    return
        elif sim.mode == "car" and sim.car is not None:
            b = sim.car
            import actors
            off, R = vehicles.CIRC[b.kind]
            for f in self._barb.get((int(b.x // 16), int(b.y // 16)), ()):
                for cx, cy, _o in actors.static_pts(b):
                    if _seg_d2(cx, cy, *f[:4]) < (R + 0.3) ** 2:
                        self.barb_cd = 0.8
                        b.health -= 3.0
                        b.dirty = True
                        sim.ev("barbed", x=cx, y=cy, car=True)
                        return

    # ------------------------------------------------------------------ drawing data
    def emblem_points(self):
        return [(c, f) for c in self.list for f in c.flat]


def vehicles_rank(cls):
    return {"motorway": 6, "trunk": 5, "primary": 4, "secondary": 3, "tertiary": 2, "unclassified": 1, "residential": 1, "service": 0}.get(cls, 0)

