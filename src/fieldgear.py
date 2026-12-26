"""Solo portable equipment. Sites are deterministic, ownership travels with the player."""
import math
import random

from crosswalks import crosses_wall
import vehicles

NAMES = {
    "torch": "Батериска ламба", "wrench": "Клуч", "camera": "Фотоапарат",
    "recorder": "Снимач", "spray": "Спреј", "sponge": "Сунѓер",
    "rod": "Трска", "magnet": "Магнет со јаже", "binoculars": "Двоглед", "umbrella": "Чадор",
}
HELP = {
    "torch": "Со Ctrl вклучи ја ламбата. Сврти се за да го насочиш снопот.",
    "wrench": "Со Ctrl поправи гума, вдлабнатина или дефект на запрена кола.",
    "camera": "Со Ctrl сликај го кадарот пред тебе. За селфи стисни P.",
    "recorder": "Со Ctrl сними минувач. Тргни се настрана и стисни Ctrl за да го слушнеш.",
    "spray": "Со Ctrl обој запрена кола или означи уличен предмет.",
    "sponge": "Со Ctrl избриши го спрејот од кола или уличен предмет.",
    "rod": "Со Ctrl зафрли во вода. Кога ќе повлече, стисни пак.",
    "magnet": "Со Ctrl фрли го магнетот во вода или повлечи метална опрема од далеку.",
    "binoculars": "Со Ctrl приближи го погледот. Стисни пак за да го вратиш.",
    "umbrella": "Со Ctrl отвори го или затвори го чадорот.",
}
METAL = {"wrench", "magnet", "torch", "spray", "camera", "recorder", "binoculars"}


def sites(world, origin):
    rng = random.Random(242)
    walk = [e for e in world.edges if e.get("walk") and e["len"] > 12]
    rng.shuffle(walk)
    points = []
    for edge in walk:
        x,y,*_ = world.edge_point(edge, edge["len"]*.5)
        if (world.surface(x,y) not in (1,3) and not world.crossings.core(x,y)
                and not world.wet(x,y,world.ground_y(x,y))):
            points.append((x,y))
        if len(points) >= 3000:
            break
    points.sort(key=lambda p: math.dist(p, origin))
    placed = []
    keys = tuple(NAMES)
    for x,y in points:
        if any((x-a)**2+(y-b)**2 < 64 for a,b,_ in placed):
            continue
        if len(placed) == len(NAMES):
            break
        placed.append((x,y,keys[len(placed)]))
    rng.shuffle(points)
    for x,y in points:
        if len(placed) >= 12*len(NAMES):
            break
        if any((x-a)**2+(y-b)**2 < 65**2 for a,b,_ in placed):
            continue
        placed.append((x,y,keys[len(placed) % len(NAMES)]))
    return placed


def target(sim, key):
    """Select the closest visible target in front, using the vehicle body rather than its centre."""
    wk = sim.walker
    c,s = math.cos(wk.h), math.sin(wk.h)
    best = None
    limit = 12 if key == "magnet" else 4 if key == "recorder" else 2.3
    floor = sim.w.ground_y(wk.x, wk.y) if wk.az is None else wk.az

    def consider(x,y,obj):
        nonlocal best, limit
        dx,dy = x-wk.x,y-wk.y
        d = math.hypot(dx,dy)
        if d > limit or dx*c+dy*s < .45*d:
            return
        height = getattr(obj, "az", None)
        if height is None:
            height = sim.w.ground_y(x,y)
        if abs(height-floor) > 1.8 or crosses_wall(sim.w,wk.x,wk.y,x,y):
            return
        limit, best = d, obj

    if key == "recorder":
        for p in sim.peds.list:
            if p.mode in ("walk","queue"):
                consider(p.x,p.y,p)
    elif key == "magnet":
        for item in sim.kit.sites:
            if item[2] in METAL:
                consider(*item[:2],item)
    else:
        for b in sim.bodies:
            if not b.alive or b.speed > .5 or b.burn or b.kind in vehicles.FLY:
                continue
            ca,sa = math.cos(b.h), math.sin(b.h)
            dx,dy = wk.x-b.x,wk.y-b.y
            l,w = vehicles.DIMS[b.kind][:2]
            u = max(-l/2,min(l/2,dx*ca+dy*sa))
            v = max(-w/2,min(w/2,dy*ca-dx*sa))
            consider(b.x+u*ca-v*sa,b.y+u*sa+v*ca,b)
        if key in ("spray","sponge"):
            for p in sim.w.points_near(wk.x,wk.y,3):
                if p[3] < floor+1.3 and p[4] > floor+.3:
                    consider(p[0],p[1],tuple(p[:5]))
    return best


class Kit:
    def __init__(self, locations, owned=()):
        self.owned = set(owned).intersection(NAMES)
        self.locations = tuple(locations)
        self.sites = [p for p in self.locations if p[2] not in self.owned]
        self.marks = {}
        self.recording = None
        self.photo = False
        self.select(None)

    def select(self, key):
        self.key = key
        self.anim = 0.
        self.on = key == "umbrella"
        self.pressed = False
        self.cast = None
        self.reeling = None
        self.elapsed = 0.

    def collect(self, key):
        self.owned.add(key)
        self.sites = [p for p in self.sites if p[2] != key]
        return f"{NAMES[key]}   •   Tab за опрема"

    def update(self, sim, dt, attack):
        wk = sim.walker
        if sim.mode != "foot" or not wk or wk.health <= 0:
            self.select(None)
            return
        if wk.weapon != "fist" and self.key:
            self.select(None)
        pressed = attack and not self.pressed
        self.pressed = attack
        self.anim = max(0., self.anim-dt)
        if not self.anim:
            self.reeling = None
        if wk.indoor or wk.duck_t or wk.roll_t or wk.z > .35 or sim.jack or sim.riding or sim.train_ride:
            self.cast = None
            return
        for x,y,k in self.sites:
            if abs(wk.x-x) < 1.4 and abs(wk.y-y) < 1.4 and not crosses_wall(sim.w,wk.x,wk.y,x,y):
                if wk.az is None or abs(wk.az-sim.w.ground_y(x,y)) < 1.6:
                    return self.collect(k)
        if not self.key:
            return
        if self.cast:
            self.elapsed += dt
            if math.dist((wk.x,wk.y),self.origin) > 2.:
                self.cast = None
                return "Ти избега."
            if self.elapsed > self.bite+1.6:
                self.cast = None
                return "Пробај пак."
            if pressed and self.elapsed > .5:
                self.anim = .52
                self.reeling = self.cast
                self.cast = None
                if self.elapsed < self.bite:
                    return "Рано повлече."
                if self.key == "magnet" and self.find:
                    return self.collect(self.find)
                what = "риби" if self.key == "rod" else "монети"
                stat = "fish" if self.key == "rod" else "river_coins"
                sim.stats[stat] = sim.stats.get(stat,0)+1
                return f"{what.capitalize()}   × {sim.stats[stat]}"
            return
        if pressed and not self.anim:
            self.anim = .52
            return self.use(sim)

    def use(self, sim):
        wk, key = sim.walker, self.key
        if key in ("torch","binoculars","umbrella"):
            self.on = not self.on
            return NAMES[key] + ("  ✓" if self.on else "  –")
        if key == "camera":
            self.photo = True
            return
        if key in ("rod","magnet"):
            item = target(sim,key) if key == "magnet" else None
            self.find = item[2] if item else None
            if item:
                self.cast = item[:2]
            else:
                for d in range(12,2,-1):
                    x,y = wk.x+d*math.cos(wk.h), wk.y+d*math.sin(wk.h)
                    if sim.w.wet(x,y,-1e6) and not crosses_wall(sim.w,wk.x,wk.y,x,y):
                        self.cast = x,y
                        break
            if not self.cast:
                return "Застани на кеј и сврти се кон водата."
            self.origin = wk.x,wk.y
            self.elapsed = 0.
            self.bite = .65 if item else 1.6 + abs(math.sin(sim.sim_t))*1.6
            return "Почекај да повлече."
        obj = target(sim,key)
        if key == "recorder":
            if obj:
                from street_tone import ROLES, lines
                voice = vehicles.PED_IDS[obj.arch]
                pool = lines(voice,sim.lang,sim.aggro) if voice in ROLES else ("Абе кај ме најде баш мене?",)
                self.recording = sim.rng.choice(pool), vehicles.ped_who(obj)
                obj.h = math.atan2(wk.y-obj.y,wk.x-obj.x)
                obj.encounter = max(obj.encounter, 1.8)
            if not self.recording:
                return "Доближи се до минувач."
            text, voice = self.recording
            sim.ev("shout", encounter=True, text=text, who=voice, x=(obj or wk).x, y=(obj or wk).y)
            return "Снимено" if obj else "Снимка"
        if obj is None:
            return "Доближи се и сврти се кон целта."
        if key == "wrench":
            if obj.flat_tires:
                obj.flat_tires -= 1
                return "Гумата е средена."
            if obj.dents:
                obj.dents.pop()
                obj.dirty = True
            elif obj.health >= 100:
                return "Ништо не ѝ фали."
            obj.set_health(min(100.,obj.health+12.))
            return f"Поправено   •   {obj.health:.0f}%"
        if isinstance(obj,tuple):
            if key == "sponge":
                return "Избришано." if self.marks.pop(obj,None) else "Чисто е."
            self.marks[obj] = sim.w.ground_y(*obj[:2])+.6
        else:
            if key == "sponge":
                if not hasattr(obj,"before_spray"):
                    return "Чисто е."
                obj.color = obj.before_spray
                del obj.before_spray
            else:
                obj.before_spray = getattr(obj,"before_spray",obj.color)
                obj.color = (obj.color+7) % vehicles.N_COLORS
            obj.dirty = True
        return "Избришано." if key == "sponge" else "Обоено."

    def overlay(self, sw, sh):
        import pyray as rl
        import font
        if not self.key:
            return
        if self.key == "camera" or (self.key == "binoculars" and self.on):
            x,y = sw//2, sh//2
            rl.draw_line(x-9,y,x+9,y,rl.WHITE)
            rl.draw_line(x,y-9,x,y+9,rl.WHITE)
            for sx in (-1,1):
                for sy in (-1,1):
                    a,b = x+sx*int(sw*.31), y+sy*int(sh*.29)
                    rl.draw_line(a,b,a-sx*28,b,rl.WHITE)
                    rl.draw_line(a,b,a,b-sy*28,rl.WHITE)
            if self.photo:
                rl.draw_rectangle(0,0,sw,sh,rl.Color(255,255,255,150))
        title = NAMES[self.key]
        if self.cast:
            title += "   •   " + ("Влечи!  [Ctrl]" if self.elapsed >= self.bite else "Чекај…")
        elif self.key in ("torch","umbrella","binoculars"):
            verbs = {"umbrella": ("Отвори","Затвори"), "torch": ("Запали","Изгаси"),
                     "binoculars": ("Приближи","Оддалечи")}
            title += "   •   " + verbs[self.key][self.on] + "  [Ctrl]"
        else:
            title += "   •   Ctrl"
        w = int(font.measure_text(title,18,True))+32
        rl.draw_rectangle((sw-w)//2,sh-124,w,32,rl.Color(8,21,30,215))
        font.draw_text(title,(sw-w)//2+16,sh-118,18,rl.Color(111,238,206,255),True)


def save_photo(texture, root):
    import pyray as rl
    from datetime import datetime
    from pathlib import Path
    dest = Path(root)/"camera"
    image = rl.load_image_from_texture(texture)
    try:
        dest.mkdir(parents=True,exist_ok=True)
        rl.image_flip_vertical(image)
        rl.image_format(image,rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8)
        path = dest / (datetime.now().strftime("%Y%m%d_%H%M%S_%f")+".png")
        if rl.export_image(image,str(path)):
            return "Фотографијата е зачувана."
    except OSError:
        pass
    finally:
        rl.unload_image(image)
    return "Фотографијата не е зачувана."
