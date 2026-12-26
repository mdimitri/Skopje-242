"""On-foot equipment. Mission ownership stays with the current quest."""
import math

import pyray as rl

import actors
import font
import fieldgear
import weaponart
from gearart import ICONS
from gearbook import KITS
from missions import items
from texts import TXT

KEY = rl.KEY_TAB
GROUPS = (
    ("Со раце", ("fist", "knuckles")),
    ("Кратко оружје", ("pistol", "revolver")),
    ("Автоматско", ("uzi", "smg", "kalash")),
    ("Тешко оружје", ("shotgun", "zolja")),
    ("Блиска борба", ("bat", "chain", "machete")),
    ("Алат", ("cutters", "wrench", "spray", "sponge", "torch", "umbrella")),
    ("На терен", ("camera", "binoculars", "recorder", "rod", "magnet", "gps")),
    ("Мисија", ("quest",)),
)
CATEGORY_LINES = (
    "Ај па ти, одма за рака!",
    "Ќе го собира у ташниче?",
    "Аман бе, заглави ѕвончето!",
    "Чиј е сеа балконов?",
    "А да се тргнеме од врата?",
    "Зетот рече знаел.",
    "До кај си со „еве ме“?",
    "Тебе те чекаме, директоре.",
)
LINES = {
    "fist": "Да ти нацртам?",
    "knuckles": "Бурми за цела фамилија.",
    "pistol": "Абе свадба е, легни си.",
    "revolver": "Кај го паркира коњот, шерифе?",
    "uzi": "Олабај бе, дактилографке!",
    "smg": "И ова на рати го зема?",
    "kalash": "Кој му го дал на кумот, бе?",
    "shotgun": "Ловџија, ова е Градски парк!",
    "zolja": "Е, сеа се глеа Водно.",
    "bat": "Топчето уште го чекаме.",
    "chain": "Точакот беше тука, жими сѐ.",
    "machete": "Кај нас уште не коселе.",
    "cutters": "Од тука си идевме ние!",
    "camera": "Не ме сликај со овој!",
    "binoculars": "Комшиката и без ова глеа.",
    "umbrella": "Чиј беше пред да биде твој?",
    "gps": "Кај што беше стара „Нама“, бе!",
    "quest": "Ај успат коа си веќе таму.",
    "torch": "Па плативме за светло у влез!",
    "magnet": "Пушти го кај шо ми падна клучот!",
    "rod": "Оволкава, да не мрднам!",
    "spray": "Саше, разбра Сања, доста!",
    "sponge": "Леле, такси била!",
    "wrench": "Кај е бе тринаесетката?",
    "recorder": "Пушти му шо викаше вчера.",
}
GUIDE_ART = ("garage", "craft", "river", "camera", "food", "games", "pets", "quest")
RADIUS = .397
NAMES = {
    **fieldgear.NAMES,
    "fist": TXT("main.0037"), "gps": "GPS", "quest": "Задача",
    "cash_roll": "Пари", "mug": "Шолја", "film": "Филм", "album": "Албум",
    "weight": "Тег", "keychain": "Приврзок", "bottles": "Шишиња", "crate": "Гајба",
    "sapling": "Садница", "receipt": "Сметка", "car_part": "Автодел", "radio": "Радио",
    "bag": "Торба", "grill": "Скара", "charcoal": "Ќумур", "labels": "Етикети",
    "leash": "Поводник", "wallet": "Паричник", "key": "Клуч", "certificate": "Потврда",
    "card": "Картичка", "mold": "Калап", "tape": "Лента", "cord": "Кабел",
    "wedge": "Клин", "remote": "Далечински", "duffel": "Патна торба", "napkin": "Салфетка",
    "slip": "Ливче", "bulbs": "Сијалици",
    **{key: spec[0] for key, spec in actors.WEAPONS.items()},
}
HELP = {
    **fieldgear.HELP,
    "fist": "Тргни го оружјето. Со Ctrl удри одблизу.",
    "knuckles": "Со Ctrl удри противник одблизу.",
    "bat": "Со Ctrl замавни кон луѓе, коли или предмети.",
    "chain": "Со Ctrl зафати повеќе цели во широк лак.",
    "machete": "Со Ctrl замавни кон блиска цел.",
    "cutters": "Застани пред жичена ограда и притисни Ctrl за да направиш отвор.",
    "pistol": "Со Ctrl пукај во целта пред тебе.",
    "revolver": "Силен поединечен истрел со Ctrl.",
    "uzi": "Држи Ctrl за брз рафал одблизу.",
    "smg": "Држи Ctrl за рафал на кратко растојание.",
    "kalash": "Држи Ctrl за рафал на поголемо растојание.",
    "shotgun": "Со Ctrl испукај сачми кон блиски цели.",
    "zolja": "Со Ctrl истрелај ракета. Оддалечи се од целта.",
    "gps": "Означи точка на картата со M, па вклучи го водењето.",
}
GOLD = rl.Color(255, 202, 89, 255)
MINT = rl.Color(110, 233, 206, 255)
INK = rl.Color(12, 21, 32, 247)
STEP = math.tau / len(GROUPS)


def sector(dx, dy, radius):
    if math.hypot(dx, dy) < radius * .55:
        return None
    return round(math.atan2(dx, -dy) / STEP) % len(GROUPS)


def equip(sim, key):
    wk = sim.walker
    kit = getattr(sim, "kit", None)
    if kit and key in fieldgear.NAMES and key not in kit.owned:
        return
    if key not in fieldgear.NAMES and key != "fist" and wk.guns.get(key, 0) <= 0:
        return
    if kit:
        kit.select(key if key in kit.owned else None)
    wk.umbrella = key == "umbrella"
    if key in fieldgear.NAMES:
        key = "fist"
    if wk.weapon != key:
        wk.sw_hit = None
        wk.atk_t = 0.
        wk.weapon = sim.weapon = key


def preview(key):
    """Render the gameplay geometry once at a slight angle, before the UI pass."""
    import gl3d
    import numpy as np

    if key in weaponart.BOXES or key in fieldgear.NAMES:
        import fieldart
        pos, rgba = fieldart.mesh(key) if key in fieldgear.NAMES else weaponart.mesh(key)
        rgba[:, :3] = np.minimum(255, rgba[:, :3] * 1.26 + 28)
        model = gl3d.make_model(pos, np.zeros((len(pos), 2), np.float32), rgba)
        lo, hi = pos.min(0), pos.max(0)
    else:
        boxes = ICONS[key] if key in ICONS else items._SPECS[key][3]
        model = gl3d._boxes_model(boxes)
        bounds = [(x+s*w/2, y+(s+1)*h/2, z+s*d/2) for x,y,z,w,h,d,_ in boxes for s in (-1, 1)]
        lo, hi = np.min(bounds, 0), np.max(bounds, 0)
    centre = (lo + hi) / 2
    w, h, d = hi - lo
    size = max((w+.32*d)/2, h+.32*d) * 1.18
    rt = rl.load_render_texture(320, 160)
    rl.set_texture_filter(rt.texture, rl.TEXTURE_FILTER_BILINEAR)
    rl.begin_texture_mode(rt)
    rl.clear_background(rl.BLANK)
    rl.begin_mode_3d(rl.Camera3D(rl.Vector3(1.2, 1, 5), rl.Vector3(0,0,0), rl.Vector3(0,1,0),
                                float(size), rl.CAMERA_ORTHOGRAPHIC))
    rl.draw_model(model, rl.Vector3(*map(float, -centre)), 1., rl.WHITE)
    rl.end_mode_3d()
    rl.end_texture_mode()
    gl3d.free_model(model)
    return rt


class Wheel:
    def __init__(self, sim, binoculars=False):
        wk = sim.walker
        self.group = 0
        self.guide = False
        self.pages = [0] * len(KITS)
        self.slots = []
        self.mission = sim.missions.carried_item()
        self.pickup = None
        self.prompt = sim.missions.prompt(sim) if sim.missions.enabled and sim.missions.active else ""
        kit = getattr(sim, "kit", None)
        self.nearest = {}
        if kit:
            for x, y, key in kit.sites:
                point = (math.hypot(wk.x-x, wk.y-y), x, y)
                if key not in self.nearest or point < self.nearest[key]:
                    self.nearest[key] = point
        self.available = {"fist"} | (kit.owned if kit else {"camera", "umbrella", "binoculars"})
        self.available.update(k for k, count in wk.guns.items() if count > 0)
        if sim.missions.enabled and sim.missions.active:
            self.available.add("quest")
            run = sim.missions.active
            task = sim.missions.step()
            if task and task["kind"] == "get":
                self.pickup = items.item_for_task(run["id"], run["index"], task)
        if sim.mission_gps.can_use(sim):
            self.available.add("gps")
        selected = kit.key if kit and kit.key else wk.weapon
        if binoculars:
            selected = "binoculars"
        elif not kit and selected == "fist" and getattr(wk, "umbrella", False):
            selected = "umbrella"
        for i, (_, keys) in enumerate(GROUPS):
            if selected in keys:
                self.group = i
                self.slots.append(keys.index(selected))
            else:
                self.slots.append(next((j for j,k in enumerate(keys) if k in self.available), 0))
        self.pointer = None

    def key(self, i):
        return GROUPS[i][1][self.slots[i]]

    def prepare(self, icons):
        for i in range(len(GROUPS)):
            art = GUIDE_ART[i] if self.guide else self.art(self.key(i))
            if art not in icons:
                icons[art] = preview(art)

    def art(self, key):
        if key == "quest":
            return self.pickup or self.mission or key
        return key

    def update(self, sw, sh):
        pressed = rl.is_key_pressed
        if not rl.is_window_focused() or pressed(rl.KEY_ESCAPE) or rl.is_mouse_button_pressed(1):
            return "cancel"
        if pressed(rl.KEY_Q):
            self.guide = not self.guide
        mouse = rl.get_mouse_position()
        clicked = rl.is_mouse_button_pressed(0)
        point = mouse.x, mouse.y
        if clicked or (self.pointer is not None and point != self.pointer):
            i = sector(mouse.x-sw/2, mouse.y-sh/2, min(sw, sh)*RADIUS)
            if i is not None:
                self.group = i
        self.pointer = point
        self.group = (self.group + pressed(rl.KEY_RIGHT) - pressed(rl.KEY_LEFT)) % len(GROUPS)
        scroll = rl.get_mouse_wheel_move()
        delta = int(scroll < 0 or pressed(rl.KEY_DOWN)) - int(scroll > 0 or pressed(rl.KEY_UP))
        i = self.group
        if self.guide:
            if pressed(KEY):
                self.guide = False
            self.pages[i] = (self.pages[i] + delta + clicked + pressed(rl.KEY_ENTER)) % len(KITS[i][2])
            return
        self.slots[i] = (self.slots[i] + delta) % len(GROUPS[i][1])
        if clicked or pressed(KEY) or pressed(rl.KEY_ENTER):
            if self.key(i) in self.available:
                return self.key(i)
            if self.key(i) in self.nearest:
                return "locate"

    def draw(self, sim, sw, sh, icons):
        x, y = sw/2, sh/2
        r = min(sw, sh)*RADIUS
        centre = rl.Vector2(x, y)
        rl.draw_rectangle(0, 0, sw, sh, rl.Color(4, 10, 20, 151))

        def label(s, cx, cy, scale, color, width, bold=True):
            size = max(9, round(scale*r))
            while size > 9 and font.measure_text(s, size, bold) > width*r:
                size -= 1
            s = font.fit(s, size, width*r, bold)
            font.draw_text(s, int(cx-font.measure_text(s, size, bold)/2), int(cy-size/2), size, color, bold)

        def icon(key, cx, cy, w, tint):
            art = key if self.guide else self.art(key)
            rl.draw_texture_pro(icons[art].texture, rl.Rectangle(0,0,320,-160),
                                rl.Rectangle(cx-w/2, cy-w/4, w, w/2), rl.Vector2(0,0), 0, tint)

        rl.draw_circle_v(centre, r*.54, INK)
        for i, (name, keys) in enumerate(GROUPS):
            a = i*STEP
            start = math.degrees(a-STEP/2)-89
            active = i == self.group
            if self.guide:
                name, _, keys = KITS[i]
            key = GUIDE_ART[i] if self.guide else self.key(i)
            live = self.guide or key in self.available
            tint = rl.WHITE if live else rl.Color(140, 153, 170, 190)
            rl.draw_ring(centre, r*.56, r, start, start+43, 36, rl.Color(43, 68, 84, 252) if active else INK)
            rl.draw_ring(centre, r*.98, r, start, start+43, 36, GOLD if active else MINT if live else tint)
            cx, cy = x+math.sin(a)*r*.77, y-math.cos(a)*r*.77
            icon(key, cx, cy-.035*r, .36*r, tint)
            label(name, cx, cy+.09*r, .051, GOLD if active else tint, .46)
            for j in range(len(keys)):
                rl.draw_circle_v(rl.Vector2(cx+(j-(len(keys)-1)/2)*r*.039, cy+.15*r),
                                 .01*r, GOLD if j == (self.pages if self.guide else self.slots)[i] else rl.GRAY)

        i = self.group
        key = self.key(i)
        live = key in self.available
        if self.guide:
            _, tagline, pages = KITS[i]
            number, title, description = pages[self.pages[i]]
            status = "Идеја " + number
            action = "Водич низ планираните активности  •  Предметите се прикажани за преглед."
            controls = "← →  Категорија     ↑ ↓ / клик  Следно     Q  Опрема     Esc  Назад"
        else:
            title = NAMES[self.art(key)]
            tagline, description = CATEGORY_LINES[i], LINES[key]
            status = "Подготвено"
            if not live:
                status = {"gps": "Нема дестинација", "quest": "Нема активна мисија"}.get(key, "Не е во ранецот")
            elif key in actors.WEAPONS:
                ammo = "" if key in actors.MELEE else f"× {sim.walker.guns[key]}   •   "
                status = f"{ammo}{actors.WEAPONS[key][5]:g} м"
            elif key == "quest":
                status = "За земање" if self.pickup else "Предмет од мисија" if self.mission else "Тековна мисија"
            action = HELP.get(key, self.prompt or "Отвори ги упатствата за тековната задача.")
            if key in fieldgear.NAMES and not live:
                if key in self.nearest:
                    status = f"На {self.nearest[key][0]:.0f} м"
                    action = "Кликни за да го означиш најблискиот примерок на картата."
                else:
                    action = "Нема во близина." if getattr(sim, "kit", None) else "Достапно во самостојна игра."
            elif key == "camera" and not getattr(sim, "kit", None):
                action = "Позирај за селфи."
            controls = "← →  Категорија     ↑ ↓ / тркалце  Предмет     Клик / Tab  Избери     Q  Водич     Esc  Назад"

        label(tagline, x, y-1.11*r, .072, GOLD, sw/r*.96)
        label(title, x, y-.36*r, .079, GOLD, .74)
        icon(GUIDE_ART[i] if self.guide else key, x, y-.18*r, .49*r, rl.WHITE)
        label(status, x, y-.015*r, .057, MINT if live or self.guide else GOLD, .96)
        size = max(10, round(.059*r))
        while True:
            lines = font.wrap(description, size, r*.8)
            if len(lines)*size*1.14 <= .36*r or size <= 9:
                break
            size -= 1
        for j, line in enumerate(lines):
            label(line, x, y+.072*r+j*size*1.14, size/r, rl.WHITE, .82, False)
        label(action, x, y+1.07*r, .065, rl.WHITE, sw/r*.96)
        label(controls, x, y+1.175*r, .056, MINT, sw/r*.96)
