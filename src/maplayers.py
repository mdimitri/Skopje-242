"""Full city map and minimap. Group dense layers on screen, retain exact world positions for navigation."""
from collections import Counter, defaultdict
from itertools import chain

import sys
from frame_native import install
import pyray as rl

import fieldgear
import font
import poi_vendors
import slang
import vehicles
from actors import WEAPONS
from geo import project

# Stable category IDs are saved.
GROUPS = {
    "quests": ("Мисии и споредни задачи", (255, 112, 193), {}),
    "games": ("Активности", (255, 159, 79), {
        "rap": "Рап дуел", "ajvar": "Сезона на ајвар (8–20 ч.)", "mow": "Косење (7–19 ч.)", "wash": "Рачно миење и Спринт 242"}),
    "arms": ("Оружје", (255, 100, 91), {k: v[0] for k, v in WEAPONS.items()}),
    "gear": ("Опрема", (65, 225, 203), fieldgear.NAMES),
    "loot": ("Предмети", (255, 217, 81), {
        "burek": "Бурек", "cash": "Пари", "can": "Канта гориво"}),
    "city": ("Град и знаменитости", (187, 162, 255), {
        "hood": "Маало", "landmark": "Ориентир", "sight": "Знаменитост", "culture": "Култура",
        "worship": "Верски објект", "hotel": "Сместување"}),
    "services": ("Јавни служби", (131, 203, 255), {
        "hospital": "Болница", "health": "Здравство", "police": "Полиција", "army": "Касарна",
        "school": "Образование", "public": "Јавна установа"}),
    "shops": ("Продавници и пазари", (167, 229, 98), {
        "shop": "Продавница", "market": "Пазар", "money": "Банка или банкомат"}),
    "leisure": ("Храна и забава", (255, 179, 144), {
        "food": "Храна", "cafe": "Кафуле", "night": "Ноќен живот", "kiosk": "Киоск",
        "play": "Игралиште", "sport": "Спорт"}),
    "travel": ("Превоз и возила", (95, 231, 255), {
        "transport": "Превоз", "station": "Железничка станица", "bus": "Автобуска постојка",
        "train": "Воз", "heli": "Хеликоптер", "fuel": "Бензинска пумпа", "auto": "Автоперална"}),
}
INK = (14, 22, 34, 255)
MUTED = (174, 193, 214, 255)
GOLD = (255, 216, 104, 255)


def static_points(hud, sim):
    for kind, x, y, name, *_ in hud.sites:
        if kind in ("hospital", "army"):
            yield kind, x, y, name
    for name, x, y in hud.markers:
        yield "hood", x, y, name
    for name, lat, lon, _ in slang.LANDMARKS:
        yield "landmark", *project(lat, lon), name
    for name, x, y, _ in getattr(sim.w, "stations", ()):
        yield "station", x, y, name
    for stop in sim.transit.stops:
        yield "bus", stop[0], stop[1], stop[6]
    for x, y, kind, _, _, _, name, *_ in getattr(sim.w, "fuelsites", ()):
        yield "auto" if kind else "fuel", x, y, name
    for x, y, _ in sim.kiosks:
        yield "kiosk", x, y, ""


def live_points(hud, sim, chunks=None, pickups=None):
    missions = sim.missions
    if missions.enabled:
        for key, quest in missions.catalog.items():
            if missions.offer(key) or (missions.active and missions.active["id"] == key):
                yield key, *quest["start"][:2], quest["hood"]
    for kind, x, y, name, *_ in hud.sites:
        if kind in ("wash", "rap") or (kind == "ajvar" and sim.ajvar and sim.ajvar.open):
            yield kind, x, y, name
    lawns = getattr(sim.w, "lawns", {})
    sites = lawns.copy().values() if chunks is None else (lawns.get(key) for key in chunks)
    for site in sites:
        if site:
            x, y, w, h, _ = site
            yield "mow", x + w / 2, y + h / 2, ""
    if sim.kit:
        for x, y, kind in sim.kit.sites:
            yield kind, x, y, ""
    for x, y, kind, available, *_ in (sim.pickups if pickups is None else pickups):
        if available:
            yield "can" if kind == "fuel" else kind, x, y, ""
    for b in sim.bodies:
        if b.kind in vehicles.FLY and b.alive:
            yield "heli", b.x, b.y, ""
    for train in getattr(getattr(sim, "trains", None), "trains", ()):
        x, y, *_ = train.line.at(train.s)
        yield "train", x, y, ""


# Transparent 24 px sprites in assets/map_icons.png, one row per line.
ICON_KEYS = """
quests games ajvar mow wash arms pistol uzi shotgun kalash bat zolja knuckles chain machete revolver
smg cutters gear torch wrench camera recorder spray sponge rod magnet binoculars umbrella loot burek cash
can city hood landmark sight culture worship hotel services hospital health police army school public shops
shop market money leisure food cafe night kiosk play sport travel transport station bus train heli
fuel auto 01 02 03 04 05 06 07 08 09 10 11 12 13 14
15 16 17 18 19 20 21 22 23 24 25 26 27 28 29 30
31 32 33 34 35 36 37 38 39 40 41 42 43 44 45 46
47 48 49 50 v_pekara v_burek v_kebab v_pizza v_mehana v_kafeana v_kafe v_slatkarnica v_market v_kiosk v_apteka v_tech
v_clothes v_barber v_cvekjarnica v_menuvacnica v_bencin v_gradezen v_knigi v_nakit v_pazar v_auto v_gym v_minimarket v_kafana v_hospital v_dentist v_beauty
v_optics v_shoes v_butcher v_liquor v_tobacco v_betting v_exchange v_bank v_atm v_laundry v_toys v_vet v_university v_kindergarten v_burger v_sandwich
v_fast_food v_restaurant v_mall v_department_store v_drugstore v_dealership v_car_parts v_tyres v_pet_shop v_furniture v_travel_agency v_sports_shop v_photo v_ticket v_post_office v_library
v_townhall v_stadium v_sports_centre v_museum v_gallery v_cinema v_theatre v_arts_centre v_viewpoint v_monument v_worship_site v_shop_unknown v_bicycle v_hardware v_copyshop v_gift
v_garden_centre v_carpet v_lighting v_motorcycle v_health_food v_seafood v_tattoo v_coffee_shop v_houseware v_bedding v_chocolate v_telecom v_paint v_flooring v_printer_ink v_massage
v_locksmith v_site v_destan
""".split()
ICONS = {key: (i % 16 * 24, i // 16 * 24, 24, 24) for i, key in enumerate(ICON_KEYS)}


def microphone(x, y, size):
    u = size / 24
    rl.draw_circle_v((x, y), 12*u, (21, 17, 36, 255))
    rl.draw_circle_v((x, y), 10*u, (255, 88, 170, 255))
    rl.draw_line_ex((x-5*u, y+5*u), (x+2*u, y-2*u), 3*u, rl.BLACK)
    rl.draw_circle_v((x+3*u, y-3*u), 4*u, rl.BLACK)


def badge(texture, key, x, y, tint=rl.WHITE):
    if key == "rap":
        return microphone(x, y, 24)
    rl.draw_texture_rec(texture, ICONS[key], (x-12, y-12), tint)


def eye(x, y, hidden, hot):
    color = GOLD if hot else MUTED
    for side in (-1, 1):
        arc = [(x-9, y), (x-4, y+side*5), (x+4, y+side*5), (x+9, y)]
        for a, b in zip(arc, arc[1:]):
            rl.draw_line_ex(a, b, 1.6, color)
    if hidden:
        rl.draw_line_ex((x-8, y-8), (x+8, y+8), 2.5, (255, 125, 116, 255))
    else:
        rl.draw_circle(x, y, 2.7, color)


class Layers:
    def __init__(self, cfg):
        self.cfg = cfg
        self.texture = None
        self.open = set(cfg["map_layers"].split()) & GROUPS.keys()
        self.hidden = set(cfg.get("map_hidden", "").split()) & GROUPS.keys()
        self.scroll = 0
        self.cell = self.focus = None
        self.index = 0
        self.cache_key = None

    def prepare(self, hud, sim):
        self.groups = {g: (title, color, kinds.copy())
                       for g, (title, color, kinds) in GROUPS.items()}
        owners = {k: g for g, (_, _, kinds) in GROUPS.items() for k in kinds}
        points = list(static_points(hud, sim))
        self.vendor_icons = {}
        vendors = defaultdict(dict)
        for x, y, kind, name in hud.pois:
            group = owners[kind]
            vendor = poi_vendors.vendor_for(kind, name, poi_vendors._sub(x, y))
            if vendor in poi_vendors.V and vendor != "shop_unknown" and kind not in ("fuel", "night", "worship"):
                title = poi_vendors.V[vendor][0]
                kind = group + "/" + title
                vendors[group][kind] = title
                self.vendor_icons[kind] = "v_" + vendor
            points.append((kind, x, y, name))
        for group, labels in vendors.items():
            self.groups[group][2].update(sorted(labels.items()))
        self.static = [p for p in points if abs(p[1]) <= sim.w.hx and abs(p[2]) <= sim.w.hy]
        self.counts = Counter(p[0] for p in self.static)
        self.pickup_order = None
        self.by_chunk = defaultdict(list)
        for point in self.static:
            _, x, y, _ = point
            self.by_chunk[x // sim.w.chunk, y // sim.w.chunk].append(point)
        titles = {key: sim.missions.brief(key)[0] for key in sim.missions.catalog}
        self.groups["quests"] = (*GROUPS["quests"][:2], titles)
        self.keys = {kind: (group, title) for group, (_, _, kinds) in self.groups.items()
                     for kind, title in kinds.items()}

    def rows(self, counts):
        for group, (_, _, kinds) in self.groups.items():
            yield group, None, sum(counts[k] for k in kinds)
            if group in self.open and group not in self.hidden:
                for kind in kinds:
                    if counts[kind]:
                        yield group, kind, counts[kind]

    def panel(self, counts, rect, mouse):
        mx = rect[0]
        w = min(320, rl.get_screen_width()//3)-24
        x, y, h = mx-w-12, 40, rl.get_screen_height()-80
        rows = list(self.rows(counts))
        page = max(1, (h-126)//26)
        limit = max(0, len(rows)-page)
        inside = x <= mouse.x < x+w and y <= mouse.y < y+h
        if inside:
            self.scroll -= int(rl.get_mouse_wheel_move()*3)
        self.scroll = max(0, min(limit, self.scroll))
        rl.draw_rectangle(x, y, w, h, INK)
        font.draw_text("ЛЕГЕНДА", x+12, y+10, 18, GOLD, True)
        font.draw_text("Клик за детали", x+w-128, y+12, 14, MUTED)
        changed = False
        visibility = mouse.x >= x+w-36
        index = int((mouse.y-y-35)//26)
        if inside and 0 <= index < min(page, len(rows)) and rl.is_mouse_button_pressed(rl.MOUSE_BUTTON_LEFT):
            group, kind, _ = rows[self.scroll+index]
            if kind:
                self.focus = None if self.focus == kind else kind
            else:
                self.focus = None
                if visibility or group in self.hidden:
                    self.hidden.symmetric_difference_update([group])
                    self.cfg["map_hidden"] = " ".join(sorted(self.hidden))
                else:
                    self.open.symmetric_difference_update([group])
                    self.cfg["map_layers"] = " ".join(sorted(self.open))
                self.cfg.save()
                rows = list(self.rows(counts))
                limit = max(0, len(rows)-page)
                self.scroll = min(limit, self.scroll)
            changed = True
        for i, (group, kind, count) in enumerate(rows[self.scroll:self.scroll+page]):
            cy = y+48+i*26
            title, rgb, _ = self.groups[group]
            hot = inside and cy-13 <= mouse.y < cy+13
            if hot or (kind and kind == self.focus):
                rl.draw_rectangle(x+4, cy-12, w-10, 25, (50, 68, 87, 255))
            hidden = group in self.hidden
            if kind:
                _, title = self.keys[kind]
            else:
                eye(x+w-20, cy, hidden, hot and visibility)
                if not hidden:
                    font.draw_text("–" if group in self.open else "+", x+7, cy-9, 16, MUTED, True)
            cx = x+(40 if kind else 29)
            badge(self.texture, self.vendor_icons.get(kind, kind) if kind else group, cx, cy,
                  (255, 255, 255, 115) if hidden else rl.WHITE)
            count_x = x+w-(13 if kind else 39)-font.measure_text(str(count), 13)
            width = count_x-cx-22
            size = 13 if not kind and font.measure_text(title, 14, True) > width else 14
            label = font.fit(title, size, width, not kind)
            color = MUTED if hidden else (rl.WHITE if kind else (*rgb, 255))
            font.draw_text(label, cx+16, cy-8, size, color, not kind)
            font.draw_text(str(count), count_x, cy-7, 13, MUTED)
            if hot and not kind and (visibility or hidden):
                action = "Прикажи" if hidden else "Скриј"
                font.draw_text(f"{action} на двете мапи  ·  {title}", mx, rect[1]+rect[3]+6, 16, GOLD)
            elif hot and label != title:
                font.draw_text(font.fit(title, 16, rect[2]), mx, rect[1]+rect[3]+6, 16, rl.WHITE)
        if limit:
            track = page*26
            rl.draw_rectangle(x+w-4, y+35+track*self.scroll//len(rows), 3, track*page//len(rows), GOLD)
        rl.draw_triangle((x+14, y+h-88), (x+8, y+h-75), (x+20, y+h-75), (230, 40, 40, 255))
        font.draw_text("Ти", x+25, y+h-89, 14, MUTED)
        rl.draw_circle(x+63, y+h-81, 5, (40, 160, 255, 255))
        font.draw_text("Патоказ", x+74, y+h-89, 14, MUTED)
        if "quests" not in self.hidden:
            rl.draw_circle_lines(x+154, y+h-81, 6, (255, 91, 211, 255))
            font.draw_text("Цел / зона", x+165, y+h-89, 14, MUTED)
        hint = "Откажи го издвојувањето" if self.focus else "Тркалце за листање"
        font.draw_text(hint, x+12, y+h-59, 14, GOLD if self.focus else MUTED)
        if self.focus and inside and y+h-64 <= mouse.y < y+h-40 and rl.is_mouse_button_pressed(rl.MOUSE_BUTTON_LEFT):
            self.focus = None
        help_line = "Око за криење на двете мапи" if not self.open - self.hidden else "Око за криење  ·  Тип за избор"
        font.draw_text(help_line, x+12, y+h-39, 14, MUTED)
        return changed

    def visible(self, kind):
        return self.keys[kind][0] not in self.hidden and (not self.focus or self.focus == kind)

    def icon(self, kind):
        if kind == "rap":
            return kind
        group = self.keys[kind][0]
        return self.vendor_icons.get(kind, kind) if group in self.open else group

    def minimap(self, hud, sim, to, rect, shape, center, scale):
        """Query only visible city chunks. Live points and layer choices change during play."""
        _, _, w, h = rect
        cx, cy = center
        dx, dy = w / (2 * scale), h / (2 * scale)
        chunk = sim.w.chunk
        chunks = [(i, j) for i in range(int((cx-dx)//chunk), int((cx+dx)//chunk)+1)
                  for j in range(int((cy-dy)//chunk), int((cy+dy)//chunk)+1)]
        local = chain.from_iterable(self.by_chunk.get(key, ()) for key in chunks)
        # Positions are fixed. Availability changes in place, while dropped cash
        # and restore operations can change the list between any two frames.
        order = tuple(sim.pickups)
        if order != self.pickup_order:
            self.pickup_order = order
            self.pickup_cells = defaultdict(list)
            for i, p in enumerate(order):
                self.pickup_cells[p[0]//chunk,p[1]//chunk].append(i)
        indices = sorted(i for k in chunks for i in self.pickup_cells.get(k,()))
        live = (p for p in live_points(hud, sim, chunks, (order[i] for i in indices))
                if abs(p[1]-cx) <= dx and abs(p[2]-cy) <= dy)
        size = min(20, max(12, min(w, h)//8))
        cells = self.clusters(chain(live, local), to, rect, size, shape)
        for (x, y), stack in cells.items():
            if stack[0][0] == "rap":
                microphone(x, y, size)
                continue
            src = ICONS[self.icon(stack[0][0])]
            rl.draw_texture_pro(self.texture, src, (x-size//2, y-size//2, size, size), (0, 0), 0, rl.WHITE)

    def clusters(self, points, to, rect, mini_size=0, shape=None):
        """Keep exact anchor positions. Expanded types and rare points get first pick."""
        mx, my, w, h = rect
        pad = (mini_size+1)//2 + 2
        radius = min(w, h)/2 - 2
        layers = defaultdict(list)
        for point in points:
            kind = point[0]
            if self.visible(kind):
                layers[kind].append(point)
        cells = {}
        anchors = defaultdict(list)
        # On the minimap keep live points first within each selection tier.
        for kind in sorted(layers, key=lambda k: (self.keys[k][0] not in self.open, 0 if mini_size else len(layers[k]))):
            detail = self.keys[kind][0] in self.open
            gap = 28 if detail else 52
            if mini_size:
                gap = mini_size + 2 if detail else mini_size * 1.6
            for point in layers[kind]:
                px, py = to(*point[1:3])
                if not (mx <= px <= mx+w and my <= py <= my+h):
                    continue
                if mini_size:
                    x, y = round(px), round(py)
                    ex, ey = min(x-mx, mx+w-x)-pad, min(y-my, my+h-y)-pad
                    if min(ex, ey) < 0:
                        continue
                    if shape == "circle" and (w/2-ex)**2 + (h/2-ey)**2 > radius**2:
                        continue
                    if shape == "chamfer" and ex+ey < 14:
                        continue
                    if shape == "rounded_sq" and ex+ey < .05*w:
                        continue
                else:
                    x = max(mx+12, min(mx+w-12, round(px)))
                    y = max(my+12, min(my+h-12, round(py)))
                i, j = x//52, y//52
                nearest, distance = None, gap*gap
                for a in range(i-1, i+2):
                    for b in range(j-1, j+2):
                        for ax, ay in anchors.get((a, b), ()):
                            d = (ax-x)**2 + (ay-y)**2
                            if d < distance:
                                nearest, distance = (ax, ay), d
                if nearest is None:
                    nearest = (x, y)
                    anchors[i, j].append(nearest)
                    cells[nearest] = []
                cells[nearest].append(point)
        return cells

    def draw(self, hud, sim, to, rect):
        mx, my, w, h = rect
        mouse = rl.get_mouse_position()
        live = [p for p in live_points(hud, sim)
                if abs(p[1]) <= sim.w.hx and abs(p[2]) <= sim.w.hy]
        counts = self.counts + Counter(p[0] for p in live)
        if not counts[self.focus]:
            self.focus = None
        if self.panel(counts, rect, mouse):
            hud.sel = hud._menu_rect = None
        # A moving train should only trigger regrouping when its screen pixel changes.
        positions = [(k, *map(round, to(x, y))) if k in ("train", "heli") else (k, x, y)
                     for k, x, y, _ in live]
        key = rect, self.focus, frozenset(self.open), frozenset(self.hidden), positions
        if key != self.cache_key:
            self.cells = self.clusters(self.static + live, to, rect)
            self.cache_key = key
        cells = self.cells
        hit = None
        nearest = 13**2
        for px, py in cells:
            d = (mouse.x-px)**2 + (mouse.y-py)**2
            if d < nearest:
                hit, nearest = (px, py), d
        if hit != self.cell:
            self.cell, self.index = hit, 0
        if hit:
            self.index = (self.index-int(rl.get_mouse_wheel_move())) % len(cells[hit])
        selected = None
        for (px, py), stack in cells.items():
            hot = (px, py) == hit
            kind, x, y, name = stack[self.index if hot else 0]
            _, title = self.keys[kind]
            badge(self.texture, self.icon(kind), px, py)
            if hot:
                selected = x, y
                tx, ty = to(x, y)
                if self.index:
                    rl.draw_line(px, py, int(tx), int(ty), INK)
                    rl.draw_circle(int(tx), int(ty), 3, INK)
                desc = title + ("  ·  "+name if name and name != title else "")
                if len(stack) > 1:
                    desc = f"{self.index+1}/{len(stack)}   ·   {desc}"
                font.draw_text(font.fit(desc, 17, w, True), mx, my+h+6, 17, GOLD, True)
        return selected


install(sys.modules[__name__], Layers)
