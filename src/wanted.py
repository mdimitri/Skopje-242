"""Wanted level: a 6-star policing system in the manner of the GTA games (own code, own numbers).

CRIMES -> HEAT -> STARS.  Everything the player does wrong (punching or shooting people, running them over, carjacking, stealing
a police car, blowing things up, hurting an officer ...) is a crime with a heat value.  A crime only counts once somebody has
reported it: a cop who saw it, a pedestrian or driver who saw it and had time to phone (kill the witness first and nothing
happens), or - for loud crimes (gunfire, explosions) - anybody within earshot.  The heat adds up; stars are thresholds on it.

STATES.  pursuit = at least one officer can see you; search = they lost you (stars flash, the officers comb the area round the
last place they saw you); stay out of sight for a while and the stars go.  Also lost by: a re-spray (stations.py calls
sim.clear_wanted), being arrested (Compounds' bust screen, you are let out at the nearest police station), dying, or the
debug switch.

RESPONSE per star (PLAN): 1: patrol cars, they arrest you and shoot only if you hurt an officer; 2: more cars, they shoot if you
are armed or hostile; 3: cars shoot on sight, a helicopter, two roadblocks ahead of you; 4: special-unit vans (Марица), gunship,
three roadblocks; 5: army Хамер trucks with soldiers and a second gunship, army roadblocks; 6: the БТР-80 with its 30 mm gun.

Patrol cars, vans, army trucks and the БТР are ordinary Bodies steered by a pursuit controller (road route when far, straight
pursuit when close, reverse when stuck); their crews are Peds in mode "guard" (the one Compounds uses, so nothing else in the game
touches them) that get out, chase, arrest and shoot.  Helicopters fly with actors.fly() driven by Body.ai_inp.

Off by default in runDebug.bat (cfg "wanted_on", set in main.py); Опции > Дебаг has the switch and a star picker.
Texts are Macedonian and live here, not in text/ (hand-edited folder)."""
import math
import random
import types

import numpy as np

import actors
import characterart
import clock
import junctiongate
import polpads
import street_speech
import vehicles
from crosswalks import begin_frame, crosses_wall, walk_path
from driving import brake_speed, follow_speed, road_control_speed

# ------------------------------------------------------------------------------------------------ numbers
STAR_HEAT = (0.0, 10.0, 40.0, 100.0, 220.0, 420.0, 700.0)       # heat that earns star n
HEAT_MAX = 1400.0
EVADE_S = (0, 16, 26, 38, 54, 72, 95)                            # seconds out of sight before the stars go
SIGHT_M = (0, 55, 65, 75, 85, 95, 105)                           # how far an officer sees you (less at night)
HELI_SIGHT = (0, 0, 0, 68, 80, 92, 104)
LOSE_S = 2.4                                                     # seconds without a sighting before the stars start to flash
PLAN = {1: (3, 0, 0, 0, 0, 0), 2: (4, 1, 0, 0, 0, 0), 3: (5, 1, 0, 0, 1, 2), 4: (5, 2, 0, 0, 1, 3), 5: (5, 2, 2, 0, 2, 4), 6: (5, 2, 3, 1, 2, 5)}
ROLES = ("patrol", "van", "army", "apc")
CREW = {"patrol": 2, "van": 4, "army": 3, "apc": 0}
BODY_KIND = {"patrol": 47, "van": vehicles.MARITSA, "army": vehicles.ARMY_CARS[0], "apc": vehicles.BTR}
HP = {"patrol": 150.0, "van": 240.0, "army": 260.0, "block": 170.0}
FOOT_SPEED = {"patrol": 6.4, "van": 6.7, "army": 6.5, "block": 6.4}
SLOW_WALK_SPEED = 1.45                                           # 1-star fat cops do not run: they walk slowly shouting to surrender
FAT_COP_CHANCE = (0.0, 1.0, 0.75, 0.50, 0.25, 0.0, 0.0)          # probability a dispatched police officer has a fat cop skin per star level
# role -> (weapon name for the sound, damage per hit, seconds between shots, range m, spread rad, shots per burst, pause after a burst s)
GUN = {"patrol": ("pistol", 7.0, 1.5, 34.0, 0.09, 1, 0.0), "van": ("pistol", 7.0, 1.0, 38.0, 0.10, 2, 2.0),
       "army": ("pistol", 8.0, 0.9, 45.0, 0.08, 2, 2.0), "block": ("pistol", 7.0, 1.5, 36.0, 0.09, 1, 0.0)}
BULLET_SPEED = 24.0                                              # police / army pistol rounds are slow enough to see coming and step out of (m/s; the player's are 38)
CRUISE = (0.0, 23.0, 26.0, 29.0, 32.0, 34.0, 36.0)               # top cruising speed of a chasing car per star (m/s)

# crime -> (heat, needs a witness, loud: heard from afar).  Texts in the banner when the star count rises are below.
CRIMES = {"assault": (12.0, True, False), "ko": (14.0, True, False), "kill": (45.0, True, False), "gunfire": (14.0, False, True),
          "crash": (6.0, True, False), "carjack": (45.0, True, False), "theft": (22.0, True, False),
          "theft_police": (80.0, False, False), "theft_service": (50.0, True, False), "assault_cop": (100.0, False, False),
          "kill_cop": (240.0, False, True), "assault_soldier": (130.0, False, False), "kill_soldier": (300.0, False, True),
          "cop_car": (45.0, False, False), "wreck_cop": (150.0, False, True), "blast": (45.0, False, True)}
BUST_LABELS = {"assault": "Напад врз граѓанин", "ko": "Нокаутирање на граѓанин", "kill": "Убиство на граѓанин",
               "gunfire": "Пукање на јавно место", "crash": "Опасно возење", "carjack": "Кражба на возило со сила",
               "theft": "Кражба на возило", "theft_police": "Кражба на полициско возило",
               "theft_service": "Кражба на службено возило", "assault_cop": "Напад врз полицаец",
               "kill_cop": "Убиство на полицаец", "assault_soldier": "Напад врз војник",
               "kill_soldier": "Убиство на војник", "cop_car": "Кражба на полициски автомобил",
               "wreck_cop": "Уништување на полициско возило", "blast": "Предизвикување на експлозија"}
COOL = {"gunfire": 2.0, "crash": 4.0, "blast": 2.0, "cop_car": 5.0, "assault_cop": 2.5, "assault_soldier": 2.5, "kill": 0.4}
CRIMES.update({"quest_theft": (25.0, False, False), "quest_fraud": (30.0, False, False),
               "quest_damage": (32.0, False, False)})
BUST_LABELS.update({"quest_theft": "Кражба", "quest_fraud": "Измама", "quest_damage": "Оштетување имот"})
HOSTILE = ("gunfire", "assault_cop", "kill_cop", "assault_soldier", "kill_soldier", "cop_car", "wreck_cop", "blast")
COP_SIDE = ("assault_cop", "kill_cop", "assault_soldier", "kill_soldier", "theft_police", "cop_car", "wreck_cop")   # the victim is the police: they know at once

HELI_SHOUT = ("Овде полицијата! Запрете веднаш!", "Предадете се! Опкружени сте!", "Стој кај што си! Рацете горе!", "Не мрдај! Хеликоптерот те следи!", "Запри го возилото! Веднаш!", "Легни на земја! Полиција!")
TXT_HELI = "Хеликоптер"
TXT_FIRST = "ПОТЕРА! Полицијата те бара"
TXT_UP = "Потера: %d %s"
TXT_SEEN = "Те видоа!"
TXT_LOST = "Те изгубија од вид – скриј се!"
TXT_CLEAR = {"evaded": "Ѝ избега на полицијата!", "respray": "Ја префарба колата. Полицијата веќе не те бара.", "busted": "", "wasted": "",
             "debug": "Ѕвездите се избришани (дебаг).", "off": ""}
SHOUT = {"stop": ("Полиција! Стој!", "Стој! Полиција!", "Застани веднаш!", "Не мрдај!", "Рацете горе, да ти ги видам!"),
         "surrender": ("Предади се! Полиција!", "Ајде, предади се веднаш!", "Стој! Предади се, не бегај!",
                       "Предади се, рацете горе!", "Полиција! Застани и предади се!", "Ајде бре, предади се, не ме терај да трчам!"),
         "arrest": ("Легни на земја!", "Доста беше, уапсен си!", "Рацете горе!"),
         "fire": ("Пукај!", "Отвори оган!", "Има оружје!", "Пукаат во полицајци!"),
         "seen": ("Таму е!", "Го гледам!", "Контакт! Контакт!", "Тој е! Тој е!"),
         "lost": ("Го изгубивме.", "Каде отиде?", "Прочешлајте го подрачјето!", "Не може да е далеку.")}
ARMY_SHOUT = {"stop": ("Војска! Стој!", "Предади се!", "Стој или пукаме!"), "fire": ("Оган!", "Цели го!", "Уништете го!"),
              "seen": ("Ја гледам целта!", "Го имам!"), "lost": ("Ја изгубив целта од вид.", "Пребарај го секторот!")}


def level_of(heat):
    n = 0
    for i in range(1, 7):
        if heat >= STAR_HEAT[i]:
            n = i
    return n


def foot_speed(level, role, rush=False, armed_aim=False):
    """Officer foot speed: slow walk at 1 star (no running), linearly scaling to full speed at 6 stars."""
    base = FOOT_SPEED.get(role, 5.5)
    pace6 = 1.36 + 0.10 * 6 if rush else (0.8 if armed_aim else 1.0)
    full = base * pace6
    t = max(0.0, min(1.0, (level - 1) / 5.0))
    return SLOW_WALK_SPEED + (full - SLOW_WALK_SPEED) * t


def _wrap(a):
    return (a + math.pi) % math.tau - math.pi


class Me:
    """The player this frame: on foot (wk) or in a vehicle (car)."""
    __slots__ = ("x", "y", "vx", "vy", "car", "wk", "hidden")

    def __init__(self, x, y, vx, vy, car, wk):
        self.x, self.y, self.vx, self.vy, self.car, self.wk = x, y, vx, vy, car, wk
        self.hidden = bool(wk is not None and getattr(wk, "indoor", None) is not None)      # inside the GTC mall: nobody sees you

    @property
    def speed(self):
        return math.hypot(self.vx, self.vy)


class Unit:
    """A police / army vehicle with its crew, a roadblock (role "block", no vehicle of its own to drive) or a helicopter (role "heli")."""

    def __init__(self, role, body):
        self.role, self.body = role, body
        self.state = "drive"                   # drive | foot (crew out) | recall (crew walking back) | leave | wreck
        self.crew = []                         # crew standing / running about outside
        self.inside = CREW.get(role, 0)        # crew still in the vehicle (or still to get out)
        self.path, self.pi = [], 0
        self.replan = 0.0
        self.stuck = 0.0
        self.rev = 0.0
        self.rev_steer = 1.0
        self.age = 0.0
        self.clear_t = 0.0
        self.clear = False                     # straight line to the goal free of walls
        self.thr = 0.0
        self.far_t = 0.0
        self.jam_t = 0.0                       # seconds crawling in traffic near the player: the crew gets out and runs
        self.said = 0.0
        self.phase = random.random() * math.tau          # helicopters: where on its circle
        self.gun_cd = 0.0
        self.burst = 0
        self.shout_cd = 2.0
        self.los_t, self.los = 0.0, False       # БТР: line of sight to you, refreshed every 0.3 s
        self.pass_side = 1 if random.random() < 0.5 else -1
        self.cars = []                         # roadblock: its cars
        self.centre = None
        self.spike = None
        self.spike_hit = False
        self.barricades = []
        self.out_t = 0.0                       # seconds the crew has been out (a patrol car lets them go after a while)


class Wanted:
    def __init__(self, sim):
        self.sim = sim
        self.rng = random.Random(2424)
        self.enabled = True              # main.py: cfg "wanted_on"
        self.active = False              # enabled and the law is on (debug "Без апсење" off), this frame
        self.heat = 0.0
        self.level = 0
        self.state = "none"              # none | pursuit | search
        self.last_seen = (0.0, 0.0)
        self.sight_t = self.evade_t = 0.0
        self.hostile_t = 0.0             # seconds since the player fired a gun / hit an officer ... : the police shoot back
        self.cop_hurt_t = 0.0            # ... and since an officer or soldier was hurt: even a one-star patrol shoots
        self.t = 0.0
        self.units = []                  # Unit (cars, vans, trucks, БТР, helicopters, roadblocks)
        self.pending = []                # reports still being phoned in: [time left, witness, heat, kind, x, y, seen]
        self.crimes = {}                 # kind -> count (stats, tests)
        self._cool = {}
        self._own = set()                # ids of the vehicles the player has driven (getting into one of those is no theft)
        self._last_event = None
        self._hp = {}
        self._dead = set()
        self.air_track = self.air_break = 0.0
        self._sight_cd = 0.25
        self._mgr_t = 0.0
        self._spawn_t = 0.0
        self._heli_t = 0.0
        self._block_t = 0.0
        self._shout_t = 0.0
        self._routes = 0                 # route searches this frame (one per frame at most)
        self._emid = None                # drivable edge mid points (roadblock sites), built on first use
        self._errors = 0
        self._cfg_stars = 0
        self.flash = 0.0                 # HUD: flashing phase
        self.arrest_until = 0.0          # suppress reports witnessed during the arrest and release sequence
        self.log = print
        sim.clear_wanted = self.clear_respray            # stations.py calls this after the expensive re-spray
        try:                                             # one pad and one parked police helicopter per station (yard or roof)
            n = polpads.build(sim)
            self.log("[wanted] police helicopter pads: %d" % n)
        except Exception as e:  # noqa: BLE001 - the chases then use helicopters that fly in from outside
            import traceback
            self.log("[wanted] helicopter pads failed: %r\n%s" % (e, traceback.format_exc()))
            sim.polpads = []

    # ------------------------------------------------------------------ switches (main.py, once a frame)
    def sync_cfg(self, cfg):
        """cfg "wanted_on" is the debug switch, cfg "debug_stars" jumps to a star level (menu: Опции > Дебаг)."""
        stars = int(cfg.get("debug_stars", 0))
        if stars != self._cfg_stars:
            self._cfg_stars = stars
            if stars > 0:
                cfg["wanted_on"] = True
            self.enabled = bool(cfg.get("wanted_on", True))
            self.set_level(stars)
        self.enabled = bool(cfg.get("wanted_on", True))

    def set_level(self, n):
        """Debug: jump straight to n stars (0 clears them)."""
        if n <= 0:
            self.clear("debug")
            return
        me = self._me()
        self.heat = STAR_HEAT[n]
        self.level = n
        if me is not None:
            self.last_seen = (me.x, me.y)
        self.state, self.sight_t, self.evade_t = "pursuit", 0.0, 0.0
        self._mgr_t = 0.0
        self._spawn_t = 0.0
        self.sim.ev("wanted_up", level=n, first=False, text=TXT_UP % (n, self._star_word(n)))

    @staticmethod
    def _star_word(n):
        return "ѕвезда" if n == 1 else "ѕвезди"

    # ------------------------------------------------------------------ the frame
    def update(self, dt):
        try:
            self._update(dt)
        except Exception as e:  # noqa: BLE001 - a broken police system must never take the game down (like main.Guard)
            import traceback
            self._errors += 1
            if self._errors <= 3:
                self.log("[wanted] error %d: %r\n%s" % (self._errors, e, traceback.format_exc()))
            if self._errors >= 6:
                self.log("[wanted] too many errors: switched off")
                self.enabled = False
                self._wipe()

    def _update(self, dt):
        sim = self.sim
        self.flash = (self.flash + dt) % 1.0
        if sim.client:
            return
        polpads.update(sim, dt)
        self.active = bool(self.enabled and not getattr(sim, "cfg_ignore_law", False))
        if not self.active:
            if self.level or self.units or self.pending:
                self.clear("off")
            self._last_event = sim.events[-1] if sim.events else None
            return
        self.t += dt
        self._routes = 0
        begin_frame()
        me = self._me()
        if me is None:
            return
        self.hostile_t = max(0.0, self.hostile_t - dt)
        self.cop_hurt_t = max(0.0, self.cop_hurt_t - dt)
        if self._player_down():
            if self.level or self.heat or self.pending or self.units:
                self.clear("wasted")
            self._last_event = sim.events[-1] if sim.events else None
            return
        if self.t >= self.arrest_until:
            self._scan_events(me)
        if me.car is not None:
            self._own.add(id(me.car))
        if self.t < self.arrest_until:
            self.heat, self.level, self.state = 0.0, 0, "none"
            self.pending = []
            self._last_event = sim.events[-1] if sim.events else None
            self._tick_units(dt, me)
            return
        if getattr(getattr(sim, "compounds", None), "bust", None) is not None:
            return
        self._watch_police()
        self._phone(dt)
        if self.level == 0:
            self.heat = max(0.0, self.heat - dt * 0.1)              # petty crimes are forgotten slowly
            if self.units:
                self._release_all()
            self._tick_units(dt, me)
            return
        self._sight(dt, me)
        if self.level:                                          # sight can end the search on this tick
            self._manage(dt, me)
        self._tick_units(dt, me)

    def _me(self):
        sim = self.sim
        if sim.mode == "car" and sim.car is not None:
            c = sim.car
            return Me(c.x, c.y, c.vx, c.vy, c, None)
        wk = sim.walker
        if wk is None:
            return None
        return Me(wk.x, wk.y, wk.vx, wk.vy, None, wk)

    def _player_down(self):
        wk = self.sim.walker
        return self.sim.mode == "foot" and wk is not None and wk.health <= 0

    # ------------------------------------------------------------------ what the player did (events and hit points)
    def _scan_events(self, me):
        evs = self.sim.events
        # main clears the same list between frames. Length alone can skip a whole new batch.
        start = 0
        if self._last_event is not None:
            for i, event in enumerate(evs):
                if event is self._last_event:
                    start = i + 1
                    break
        new = evs[start:]
        self._last_event = evs[-1] if evs else None
        for kind, d in new:
            if kind == "busted":
                self.clear("busted")
                return
            fn = getattr(self, "_ev_" + kind, None)
            if fn is not None:
                fn(d, me)

    def _victim(self, x, y, r=1.6, modes=None):
        best, bd = None, r * r
        for p in self.sim.peds.list:
            if modes is not None and p.mode not in modes:
                continue
            d2 = (p.x - x) ** 2 + (p.y - y) ** 2
            if d2 < bd:
                best, bd = p, d2
        return best

    def _kind_of(self, p, killed):
        """Crime name for hurting / killing this ped: officers and soldiers weigh more."""
        if p is not None and p.mode in ("guard", "dead", "air") and p.arch == vehicles.COP and getattr(p, "w_unit", None) is not None:
            return "kill_cop" if killed else "assault_cop"
        if p is not None and p.arch == vehicles.COP and p.mode in ("guard", "dead"):
            return "kill_cop" if killed else "assault_cop"
        if p is not None and p.arch == vehicles.SOLDIER and p.mode in ("guard", "dead", "air"):
            return "kill_soldier" if killed else "assault_soldier"
        return "kill" if killed else "assault"

    def _ev_punch(self, d, me):
        if d.get("hit") and me.wk is not None:
            p = self._victim(d["x"], d["y"], 1.8, ("walk", "flee", "rage", "fight", "brawl", "guard", "queue", "board", "alight", "play"))
            if p is not None:
                self.crime(self._kind_of(p, False), p.x, p.y, p)

    _ev_kick = _ev_punch

    def _ev_swing(self, d, me):
        if d.get("hit") and me.wk is not None:
            p = self._victim(d["x"], d["y"], 1.0)
            if p is not None and p.mode not in ("dead", "air"):
                self.crime(self._kind_of(p, False), p.x, p.y, p)

    def _ev_hit(self, d, me):
        if d.get("npc"):
            return                                             # a cop's or soldier's bullet, not yours
        if me.wk is not None and self.sim.walker is not None and math.hypot(d["x"] - me.x, d["y"] - me.y) < 60.0:
            p = self._victim(d["x"], d["y"], 0.7)
            if p is not None and p.mode not in ("dead", "air", "ko"):
                self.crime(self._kind_of(p, False), p.x, p.y, p)

    def _ev_ko(self, d, me):
        p = self._victim(d["x"], d["y"], 1.0)
        self.crime("ko", d["x"], d["y"], p)

    def _ev_ped_shot(self, d, me):
        if d.get("npc"):
            return
        p = self._victim(d["x"], d["y"], 1.0, ("dead", "air"))
        self.crime(self._kind_of(p, True), d["x"], d["y"], p)

    def _ev_ped_hit(self, d, me):
        b = d.get("body")
        if b is not None and b.player_car:
            self.crime(self._kind_of(d.get("ped"), True), d["ped"].x, d["ped"].y, d.get("ped"))

    def _ev_gunfire(self, d, me):
        if d.get("by") or math.hypot(d["x"] - me.x, d["y"] - me.y) > 3.5:
            return
        self.crime("gunfire", d["x"], d["y"])

    def _ev_rocket(self, d, me):
        self.crime("blast", d["x"], d["y"])

    def _ev_explode(self, d, me):
        b = d["body"]
        if getattr(b, "w_unit", None) is not None or getattr(b, "police", False):
            if self.hostile_t > 0 or self.level > 0:
                self.crime("wreck_cop", b.x, b.y, b)
        elif self.hostile_t > 0 and math.hypot(b.x - me.x, b.y - me.y) < 45.0:
            self.crime("blast", b.x, b.y, b, 0.6)

    def _ev_stolen(self, d, me):
        b = d["body"]
        if getattr(b, "police", False) or b.kind == vehicles.MARITSA:
            self.crime("theft_police", b.x, b.y, b)
        elif b.kind in clock.EMERGENCY:
            self.crime("theft_service", b.x, b.y, b)
        elif id(b) not in self._own:
            self.crime("carjack", b.x, b.y, b)

    def _ev_enter(self, d, me):
        b = d["body"]
        if getattr(b, "police", False) or b.kind == vehicles.MARITSA:
            self.crime("theft_police", b.x, b.y, b)
        elif b.kind in clock.EMERGENCY:
            self.crime("theft_service", b.x, b.y, b)
        elif id(b) not in self._own and b.kind not in vehicles.BIKES:
            self.crime("theft", b.x, b.y, b)

    def _ev_crash(self, d, me):
        b = d.get("body")
        if b is None or not b.player_car or d.get("kind") != "car" or d.get("impact", 0) < 4.5:
            return
        for u in self.units:
            if u.body is not None and math.hypot(u.body.x - d["x"], u.body.y - d["y"]) < 7.0:
                return                                         # you were chased into it, not a new crime
        for c in self.sim.compounds.list if getattr(self.sim, "compounds", None) else ():
            if c.kind == "police" and c.near(d["x"], d["y"], 30.0):
                self.crime("cop_car", d["x"], d["y"])
                return
        self.crime("crash", d["x"], d["y"])

    def _watch_police(self):
        """Officers and soldiers (ours and the compounds' guards) that lose hit points or die near the player: the player's doing."""
        sim = self.sim
        me_car = sim.mode == "car" and sim.car is not None and sim.car.speed > 3.0           # a rammed officer counts too
        seen = []
        for u in self.units:
            seen.extend(u.crew)
        cmp_ = getattr(sim, "compounds", None)
        if cmp_ is not None:
            for c in cmp_.list:
                if c.active:
                    seen.extend(c.guards)
        for p in seen:
            h = self._hp.get(id(p))
            if p.mode in ("dead", "air"):
                if id(p) not in self._dead:
                    self._dead.add(id(p))
                    if not (self.hostile_t > 0 or me_car):
                        continue                               # killed by something else (a fire, a crash): not the player's doing
                    self.crime("kill_soldier" if p.arch == vehicles.SOLDIER else "kill_cop", p.x, p.y, p)
                continue
            if h is not None and p.hp < h - 0.01 and (self.hostile_t > 0 or me_car):
                self.cop_hurt_t = 40.0
                self.crime("assault_soldier" if p.arch == vehicles.SOLDIER else "assault_cop", p.x, p.y, p)
            self._hp[id(p)] = p.hp
        if len(self._hp) > 400:
            live = {id(p) for p in seen}
            self._hp = {k: v for k, v in self._hp.items() if k in live}

    # ------------------------------------------------------------------ crimes, witnesses, reports
    def crime(self, kind, x, y, victim=None, mult=1.0):
        """Somebody (the player) committed `kind` at (x, y).  It only costs heat if somebody reports it."""
        if not self.active or self.t < self.arrest_until or getattr(getattr(self.sim, "compounds", None), "bust", None) is not None:
            return
        heat, need_w, loud = CRIMES[kind]
        key = (kind, id(victim) if victim is not None else None)
        if self.t < self._cool.get(key, -1.0):
            return
        self._cool[key] = self.t + COOL.get(kind, 1.5)
        if len(self._cool) > 300:
            self._cool = {k: v for k, v in self._cool.items() if v > self.t}
        if kind in HOSTILE:
            self.hostile_t = 25.0
        if kind in COP_SIDE and kind != "theft_police":
            self.cop_hurt_t = 40.0
        heat *= mult
        witness, delay, seen = None, 0.0, False
        cop = self._cop_near(x, y, 95.0)
        if cop is not None:
            seen = True
        elif kind == "theft_police":
            seen = True                                           # stealing a police vehicle starts the chase at once
        elif kind in COP_SIDE:
            delay = 0.8                                             # the officer radios it in
        else:
            witness = self._civ_near(x, y, 55.0, True, victim)
            if witness is None and loud:
                witness = self._civ_near(x, y, 170.0, False, victim)
                if witness is None and self._cop_near(x, y, 220.0, False) is not None:
                    delay = 3.0
                elif witness is None:
                    return                                         # nobody within earshot
            elif witness is None and need_w:
                witness = self._civ_near(x, y, 60.0, False, victim)           # nobody in sight: somebody close enough heard the commotion
                if witness is None:
                    return                                         # nobody saw it
            elif witness is None:
                delay = 1.5
            if witness is not None:
                delay = self.rng.uniform(0.5, 1.5) + math.hypot(witness.x - x, witness.y - y) / 140.0
                if self.level > 0:
                    delay = min(delay, 0.6)                            # the police are already about: a call goes straight through
        self.crimes[kind] = self.crimes.get(kind, 0) + 1
        if delay <= 0.0:
            self._add_heat(heat, kind, x, y, seen)
        else:
            self.pending.append([delay, witness, heat, kind, x, y, seen])

    def _cop_near(self, x, y, r, los=True):
        for u in self.units:
            b = u.body
            if u.role == "heli" and u.state not in ("leave", "wreck") and b is not None and b.alive:
                if math.hypot(b.x - x, b.y - y) < r and (not los or self._heli_los_to(b, x, y)):
                    return (b.x, b.y)
        for px, py, _k in self._watchers():
            if (px - x) ** 2 + (py - y) ** 2 < r * r and (not los or not crosses_wall(self.sim.w, px, py, x, y)):
                return (px, py)
        return None

    def _civ_near(self, x, y, r, los, victim):
        sim = self.sim
        best, bd = None, r * r
        for p in sim.peds.list:
            if p.mode in ("dead", "air", "ko", "guard", "svc", "crew") or p is victim and p.mode in ("ko",):
                continue
            d2 = (p.x - x) ** 2 + (p.y - y) ** 2
            if d2 < bd and (not los or not crosses_wall(sim.w, p.x, p.y, x, y)):
                best, bd = p, d2
        for c in sim.traffic.cars:
            d2 = (c.x - x) ** 2 + (c.y - y) ** 2
            if d2 < min(bd, 40.0 ** 2 if los else 1e18):
                best, bd = c, d2
        return best

    def _alive_witness(self, who):
        if who is None:
            return True
        if isinstance(who, actors.Ped):
            return who in self.sim.peds.list and who.mode not in ("dead", "air", "ko")
        return who in self.sim.traffic.cars

    def _phone(self, dt):
        keep = []
        for r in self.pending:
            r[0] -= dt
            if not self._alive_witness(r[1]):
                continue                                           # the witness was silenced before the call went through
            if r[0] <= 0:
                self._add_heat(r[2], r[3], r[4], r[5], r[6])
            else:
                keep.append(r)
        self.pending = keep

    def _add_heat(self, h, kind, x, y, seen):
        sim = self.sim
        prev = self.level
        self.heat = min(HEAT_MAX, self.heat + h * 0.33)
        lvl = level_of(self.heat)
        me = self._me()
        if lvl > self.level:
            self.level = lvl
            sim.ev("wanted_up", level=lvl, first=prev == 0, text=TXT_FIRST if prev == 0 else TXT_UP % (lvl, self._star_word(lvl)))
        if self.level == 0:
            return
        if prev == 0:
            self.state, self.sight_t, self.evade_t = ("pursuit" if seen else "search"), 0.0, 0.0
            self.last_seen = (me.x, me.y) if seen and me is not None else (x, y)
        else:
            self.evade_t = 0.0                                     # a fresh crime restarts the clock
            if seen and me is not None:
                self.last_seen = (me.x, me.y)
            elif self.state == "search":
                self.last_seen = (x, y)

    # ------------------------------------------------------------------ who can see the player
    def _watchers(self):
        """(x, y, kind) of everything that can spot or hear the player: officers on foot, driving cars, roadblocks, station guards."""
        out = []
        for u in self.units:
            if u.state == "leave" or u.role == "heli":
                continue
            for p in u.crew:
                if p.mode == "guard" and getattr(p, "down_t", 0.0) <= 0.0:
                    out.append((p.x, p.y, "foot"))
            if u.body is not None and u.state == "drive" and u.body.alive and u.role != "block":
                out.append((u.body.x, u.body.y, "car"))
        cmp_ = getattr(self.sim, "compounds", None)
        if cmp_ is not None:
            for c in cmp_.list:
                if c.active and c.kind in ("police", "army"):
                    for p in c.guards:
                        if p.mode == "guard" and getattr(p, "down_t", 0.0) <= 0.0:
                            out.append((p.x, p.y, "foot"))
        return out

    def _heli_los_to(self, b, x, y):
        """Can a helicopter see a ground point? The ray must clear every roof it passes over."""
        w = self.sim.w
        z1 = w.ground_y(x, y) + 1.0
        z0 = b.az if b.az is not None else z1 + 30.0
        n = max(2, math.ceil(math.hypot(x - b.x, y - b.y) / 2.0))
        for i in range(1, n + 1):
            t = i / n
            hit = actors._bld_at(w, b.x + (x - b.x) * t, b.y + (y - b.y) * t)
            if hit is not None and hit[1] > z0 + (z1 - z0) * t:
                return False
        return True

    def _heli_los(self, b, me):
        radius = HELI_SIGHT[self.level] * (1.0 - 0.25 * self.sim.clock.dark)
        if self.air_break > 0:
            return False
        if self.sight_t > 0 or self.state == "search":
            radius *= 0.55
        return math.hypot(b.x - me.x, b.y - me.y) < radius and self._heli_los_to(b, me.x, me.y)

    def _sight(self, dt, me):
        self._sight_cd -= dt
        if self._sight_cd > 0:
            return
        elapsed = 0.25 - self._sight_cd
        self._sight_cd = 0.25
        sim, w = self.sim, self.sim.w
        R = SIGHT_M[self.level] * (1.0 - 0.35 * sim.clock.dark)
        seen_by = None
        if not me.hidden:
            for x, y, k in self._watchers():
                d2 = (x - me.x) ** 2 + (y - me.y) ** 2
                if d2 < R * R and not crosses_wall(w, x, y, me.x, me.y):
                    seen_by = k
                    break
        self.air_break = max(0.0, self.air_break - elapsed)
        if seen_by is None and not me.hidden:
            for u in self.units:
                if u.role == "heli" and u.state not in ("leave", "wreck") and u.body is not None and u.body.alive and self._heli_los(u.body, me):
                    seen_by = "heli"
                    break
        # Without ground updates the flight must turn for another pass. A second
        # helicopter extends coverage, but cannot keep a permanent shared lock.
        self.air_track = self.air_track + elapsed if seen_by == "heli" else 0.0
        if self.air_track >= 4.0 + 3.0 * self.level:
            self.air_break = 8.0 - 0.5 * self.level
            self.air_track = 0.0
            seen_by = None
        if seen_by is not None:
            self.sight_t = 0.0
            self.last_seen = (me.x, me.y)
            if self.state != "pursuit":
                self.state, self.evade_t = "pursuit", 0.0
                sim.ev("wanted_seen", text=TXT_SEEN)
                self._say("seen")
            return
        self.sight_t += elapsed
        if self.state == "pursuit" and self.sight_t > LOSE_S:
            self.state = "search"
            sim.ev("wanted_lost", text=TXT_LOST)
            self._say("lost")
        if self.state == "search":
            self.evade_t += elapsed
            if self.evade_t >= EVADE_S[self.level]:
                self.clear("evaded")

    def evade_fraction(self):
        return min(1.0, self.evade_t / EVADE_S[self.level]) if self.level and self.state == "search" else 0.0

    def _say(self, key):
        """One officer near the player says a line (the speech system voices it); not more than one every few seconds."""
        if self.t < self._shout_t:
            return
        me = self._me()
        best, bd = None, 1e18
        for u in self.units:
            for p in u.crew:
                d2 = (p.x - me.x) ** 2 + (p.y - me.y) ** 2
                if p.mode == "guard" and getattr(p, "down_t", 0.0) <= 0.0 and d2 < bd and d2 < 70.0 ** 2:
                    best, bd = p, d2
        if best is None:
            return
        army = best.arch == vehicles.SOLDIER
        lines = (ARMY_SHOUT if army else SHOUT).get(key) or SHOUT[key]
        if not army and key in street_speech.ORDERS:
            lines += street_speech.ORDERS[key][getattr(self.sim, "lang", 1)]
        if key == "arrest" and not army and getattr(self.sim, "lang", 1) >= 2:
            lines += street_speech.ARREST
        self._shout_t = self.t + 2.0
        self.sim.ev("shout", text=self.rng.choice(lines), x=best.x, y=best.y, who=vehicles.ped_who(best), cop=True)

    # ------------------------------------------------------------------ ending it
    def wash_car(self):
        if self.level == 1:
            self.clear("wash")
        elif self.level > 1:
            self.level -= 1
            self.heat = STAR_HEAT[self.level]

    def clear_respray(self):
        self.clear("respray")

    def clear(self, reason):
        """Stars gone: the units drive / walk / fly off (and are removed once out of sight)."""
        if reason == "busted":
            self.arrest_until = self.t + 15.0
        elif reason in ("off", "wasted"):
            self.arrest_until = 0.0
        cmp_ = getattr(self.sim, "compounds", None)
        if cmp_ is not None:
            cmp_._bust_crime_counts = dict(self.crimes)
        had = self.level > 0
        self.heat, self.level, self.state = 0.0, 0, "none"
        self.sight_t = self.evade_t = 0.0
        self.air_track = self.air_break = 0.0
        self.pending = []
        self.hostile_t = self.cop_hurt_t = 0.0
        if reason in ("off", "wasted"):
            self._wipe()
        else:
            self._release_all()
        if had and reason != "off":
            self.sim.ev("wanted_clear", reason=reason, text=TXT_CLEAR.get(reason, ""))

    def _release_all(self):
        for u in self.units:
            if u.state not in ("leave", "wreck"):
                self._leave(u)

    def _wipe(self):
        """Remove every police unit at once (switched off, player dead)."""
        for u in list(self.units):
            self._drop(u)
        self.units = []
        self.pending = []
        self._hp.clear()
        self._dead.clear()

    # ------------------------------------------------------------------ keeping the right number of units about
    def _count(self, role):
        return sum(1 for u in self.units if u.role == role and u.state not in ("leave", "wreck"))

    def _manage(self, dt, me):
        if self.t < self._mgr_t:
            return
        self._mgr_t = self.t + 0.35
        plan = PLAN[self.level]
        scale = 1.0 if self.state == "pursuit" else 0.65
        need = [int(math.ceil(n * scale)) for n in plan]
        for i, role in enumerate(ROLES):
            while self._count(role) > need[i] + (0 if self.state == "pursuit" else 1):       # (surplus after a drop in stars)
                extra = next(u for u in reversed(self.units) if u.role == role and u.state not in ("leave", "wreck"))
                self._leave(extra)
            if self._count(role) < need[i] and self.t >= self._spawn_t:
                if self._spawn_car(role, me):
                    self._spawn_t = self.t + (0.45 if self._count(role) < 2 else 0.85)
                    break
        if self._count("heli") > need[4]:
            self._leave(next(u for u in reversed(self.units) if u.role == "heli" and u.state not in ("leave", "wreck")))
        elif self._count("heli") < need[4] and self.t >= self._heli_t:
            self._heli_t = self.t + 5.0
            self._spawn_heli(me)
        if self.state == "pursuit" and not self.sight_t and not me.hidden and me.car is not None and me.speed > 6.0 and self._count("block") < need[5] and self.t >= self._block_t:
            self._block_t = self.t + max(2.5, 7.5 - self.level)
            self._spawn_block(me)

    def _on_screen(self, x, y, margin=25.0):
        # Reject only the player's immediate visual area so patrols can spawn around nearby corners/side streets
        # even in street/chase views where sim.view_rect spans the entire 200 m streaming ring.
        fx, fy = self.sim.focus()[:2]
        if (x - fx) ** 2 + (y - fy) ** 2 < 52.0 ** 2:
            return True
        vr = getattr(self.sim, "view_rect", None)
        if vr is not None:
            half_w = (vr[2] - vr[0]) * 0.5
            # Top-down view has a tight camera rect (<160 m half-width): respect it; chase/heli uses a huge streaming ring.
            if half_w < 160.0:
                return vr[0] - margin <= x <= vr[2] + margin and vr[1] - margin <= y <= vr[3] + margin
        return False

    def _graph(self):
        sv = self.sim.services
        sv._graph()
        return sv

    def _route(self, x0, y0, x1, y1):
        """Lane waypoints (x, y, speed) from the road node nearest (x0, y0) to the one nearest (x1, y1); capped per frame."""
        if self._routes >= 2:
            return None
        self._routes += 1
        path = self._graph().route(x0, y0, x1, y1)
        return path or []

    def _spawn_car(self, role, me):
        sim, rng = self.sim, self.rng
        sv = self._graph()
        if not sv._nodes:
            return False
        gx, gy = self.last_seen
        d2 = np.square(sv._node_xy[:, 0] - gx) + np.square(sv._node_xy[:, 1] - gy)
        bands = ((55.0, 125.0), (125.0, 195.0)) if role != "apc" else ((85.0, 165.0), (165.0, 230.0))
        spd = me.speed
        vx, vy = (me.vx / spd, me.vy / spd) if spd > 3.0 else (0.0, 0.0)
        for lo, hi in bands:
            idx = np.nonzero((d2 > lo * lo) & (d2 < hi * hi))[0]
            if not len(idx):
                continue
            cand = rng.sample(list(idx), min(10, len(idx)))
            if spd > 3.0:
                # Slightly favour nodes ahead or flanking the player's travel direction for an active intercept feel
                cand.sort(key=lambda k: -((float(sv._node_xy[k, 0]) - gx) * vx + (float(sv._node_xy[k, 1]) - gy) * vy) / max(1.0, math.sqrt(float(d2[k]))))
            for k in cand:
                x, y = (float(v) for v in sv._node_xy[k])
                if self._on_screen(x, y):
                    continue
                path = self._route(x, y, gx, gy)
                if path is None:
                    return False
                if len(path) < 2:
                    continue
                h = math.atan2(path[1][1] - path[0][1], path[1][0] - path[0][0])
                b = self._new_body(role, path[0][0], path[0][1], h)
                if b is None:
                    continue
                u = Unit(role, b)
                u.path, u.pi = path, 1
                self.units.append(u)
                sim.ev("siren_on", x=b.x, y=b.y, kind=b.kind)
                return True
        return False

    def _new_body(self, role, x, y, h, probe=True):
        sim, w = self.sim, self.sim.w
        kind = BODY_KIND[role]
        b = (actors.Apc if role == "apc" else actors.Body)(x, y, h, kind, 0)
        b.az = w.ground_y(x, y)
        if probe:
            if actors._bld_top(w, x, y) is not None:
                return None
            actors.collide_static(b, w)
            if math.hypot(b.x - x, b.y - y) > 0.05:
                return None
            r2 = (vehicles.HALF_L[kind] + 3.0) ** 2
            if any((o.x - x) ** 2 + (o.y - y) ** 2 < r2 for o in sim.bodies) or any((c.x - x) ** 2 + (c.y - y) ** 2 < r2 for c in sim.traffic.cars):
                return None
        b.empty, b.service, b.police, b.locked = False, True, True, True
        b.hostile = role == "apc"                                   # its shells count as enemy fire (projectiles._npc)
        b.siren = kind in vehicles.SIREN_SOUND
        b.fuel = 1.0
        b.ctl = (0.0, 0.0, True)
        if role == "apc":
            b.ammo = 9999
        sim.bodies.append(b)
        return b

    # ------------------------------------------------------------------ helicopters
    def _spawn_heli(self, me):
        """Send up the parked helicopter of the nearest station.  Only on a map without police stations does one fly in from outside."""
        sim, w = self.sim, self.sim.w
        if getattr(sim, "polpads", None):
            best, bd = None, 1e18
            for pad in sim.polpads:
                b = pad["heli"]
                if b is None or b not in sim.bodies or not polpads.parked(sim, b):
                    continue
                d = math.hypot(pad["x"] - self.last_seen[0], pad["y"] - self.last_seen[1])
                if d < bd:
                    best, bd = b, d
            if best is None:
                return                                              # all of them are already out (or shot down)
            b = best
            b.ai_pilot = b.hostile = True
            b.ai_inp = {"throttle": 0.0, "steer": 0.0, "handbrake": True, "run": False}
            b.ctl = (0.0, 0.0, False)
        else:
            a = self.rng.uniform(0, math.tau)
            x, y = self.last_seen[0] + math.cos(a) * 280.0, self.last_seen[1] + math.sin(a) * 280.0
            x = max(-w.hx + 60, min(w.hx - 60, x))
            y = max(-w.hy + 60, min(w.hy - 60, y))
            b = actors.Heli(x, y, a + math.pi, vehicles.POLHELI, 0)
            b.az = w.ground_y(x, y) + 60.0
            b.fuel, b.rpm, b.empty, b.police, b.locked = 1.0, 1.0, False, True, True
            b.ai_pilot = b.hostile = True
            b.ai_inp = {"throttle": 1.0, "steer": 0.0, "handbrake": False, "run": False}
            b.ctl = (0.0, 0.0, False)
            sim.bodies.append(b)
        u = Unit("heli", b)
        u.inside = 0
        self.units.append(u)

    def _clear_top(self, b, ks=(8.0, 20.0, 38.0, 60.0)):
        """Highest roof under the helicopter's nose (absolute), so it climbs before it gets there."""
        w, top = self.sim.w, -1e9
        c, s_ = math.cos(b.h), math.sin(b.h)
        for k in ks:
            t = actors._bld_top(w, b.x + c * k, b.y + s_ * k)
            if t is not None and t > top:
                top = t
        t = actors._bld_top(w, b.x, b.y)
        return max(top, t if t is not None else -1e9)

    def _park_heli(self, u, snap=False):
        """Back on its pad: rotor winds down, not hijackable, the unit is over (the helicopter stays)."""
        b, pad = u.body, u.body.home
        b.ai_inp, b.ai_pilot, b.hostile, b.service, b.ctl = None, False, False, False, None
        b.vx = b.vy = b.vz = 0.0
        if snap or math.hypot(b.x - pad["x"], b.y - pad["y"]) < 4.0:
            b.x, b.y, b.h, b.az = pad["x"], pad["y"], pad["h"], pad["z"] + 0.18
        if u in self.units:
            self.units.remove(u)

    def _tick_heli(self, u, dt, me):
        b, w = u.body, self.sim.w
        if not b.alive:
            b.ai_inp = None
            u.state = "wreck"
            return
        home = getattr(b, "home", None)
        top = self._clear_top(b)
        g = w.ground_y(b.x, b.y)
        landing = False
        if u.state == "leave":
            if home is not None:                                  # back to its pad: cruise, glide down the last 30 m, land
                tx, ty = home["x"], home["y"]
                dh = math.hypot(tx - b.x, ty - b.y)
                pad_az = home["z"] + 0.18
                if dh < 30.0:
                    taz, landing = pad_az + (min(22.0, dh * 0.8) if dh > 3.0 else 0.0), True
                else:
                    taz = max(g + 45.0, top + 12.0)
                if dh < 3.5 and b.az - pad_az < 0.6:
                    self._park_heli(u, snap=True)
                    return
                if u.age > 600.0 and not self._on_screen(b.x, b.y, 40.0):          # never found its way: it is simply back
                    self._park_heli(u, snap=True)
                    return
            else:
                tx, ty, taz = b.x + math.cos(b.h) * 400.0, b.y + math.sin(b.h) * 400.0, max(g + 90.0, top + 12.0)
        else:
            cx, cy = self.last_seen
            tracking = self.state == "pursuit" and not self.sight_t
            u.phase += dt * (0.30 if tracking else 0.18)
            rad = 22.0 if tracking else 55.0
            tx, ty, taz = cx + math.cos(u.phase) * rad, cy + math.sin(u.phase) * rad, max(g + 30.0, top + 10.0)
        err = _wrap(math.atan2(ty - b.y, tx - b.x) - b.h)
        d = math.hypot(tx - b.x, ty - b.y)
        thr = (1.0 if d > 90.0 else max(0.18, d / 70.0)) * (0.35 if abs(err) > 1.0 else 1.0)
        if landing:
            thr = min(thr, max(0.0, (d - 1.5) / 40.0))
        if b.az < top + 3.0 and not landing:                      # a roof ahead (or this one): straight up first
            thr = 0.0
        elif b.az < taz - 8.0:
            thr *= 0.45
        b.ai_inp = {"throttle": thr, "steer": max(-1.0, min(1.0, err * 1.6)), "handbrake": b.az < taz - 2.0, "run": b.az > taz + 3.0}
        u.shout_cd = max(0.0, u.shout_cd - dt)
        if u.state != "leave" and self.state == "pursuit" and not me.hidden and u.shout_cd <= 0.0:
            if math.hypot(me.x - b.x, me.y - b.y) < 110.0 and self._heli_los(b, me):
                u.shout_cd = self.rng.uniform(4.0, 6.5)
                lines = HELI_SHOUT + street_speech.ORDERS["helicopter"][getattr(self.sim, "lang", 1)]
                self.sim.ev("shout", text=self.rng.choice(lines), x=b.x, y=b.y, who=TXT_HELI, cop=True, heli=True)
        if u.state == "leave" and math.hypot(b.x - me.x, b.y - me.y) > 380.0 and getattr(b, "home", None) is None:
            self._drop(u)

    # ------------------------------------------------------------------ roadblocks
    def _spawn_block(self, me):
        w, rng = self.sim.w, self.rng
        if self._emid is None:
            ids = [i for i, e in enumerate(w.edges) if e["drive"] and e["len"] >= 26 and e["cls"] not in ("service", "living_street")]
            self._emid = (ids, np.array([w.edge_point(w.edges[i], w.edges[i]["len"] / 2)[:2] for i in ids], np.float64).reshape(-1, 2))
        ids, mid = self._emid
        if not ids:
            return
        sp = me.speed or 1.0
        fx, fy = me.vx / sp, me.vy / sp
        dx, dy = mid[:, 0] - me.x, mid[:, 1] - me.y
        d = np.hypot(dx, dy)
        ahead = (dx * fx + dy * fy) / np.maximum(d, 1.0)
        ok = np.nonzero((d > 170.0) & (d < 350.0) & (ahead > 0.55))[0]
        # Prefer roads in the travel corridor, especially at higher levels.
        sites = sorted(ok, key=lambda k: (1 - ahead[k]) * 500 + d[k] + rng.random() * (50 if self.level == 3 else 15))
        for k in sites:
            e = w.edges[ids[k]]
            x, y, ex, ey = w.edge_point(e, e["len"] / 2)
            if self._on_screen(x, y, 12.0) or abs(ex * fx + ey * fy) < 0.55:
                continue
            if any(u.role == "block" and math.dist(u.centre, (x, y)) < 45 for u in self.units):
                continue
            self._build_block(e, x, y, ex, ey, me)
            return

    def _build_block(self, e, x, y, ex, ey, me):
        army = self.level >= 5
        role = "army" if army else "patrol"
        nx, ny = -ey, ex
        width = e["w"]
        n = max(2, min(6, int(math.ceil(width / 2.6))))
        u = Unit("block", None)
        u.inside, u.centre = 0, (x, y)
        away = 1.0 if (ex * me.vx + ey * me.vy) > 0 else -1.0            # which way along the road the player comes from is the other way
        u.spike = (x - ex * away * 8.0, y - ey * away * 8.0, ex, ey, width, away)
        u.barricades = [(x - ex * away * 5.5, y - ey * away * 5.5, ex, ey, width)]
        if self.level >= 4:
            # Stagger the advance rails on alternate sides, inside the road width.
            for side, distance in ((1, 9.5), (-1, 11.5))[:1 if self.level == 4 else 2]:
                offset = side * width * 0.2
                u.barricades.append((x - ex * away * distance + nx * offset,
                                     y - ey * away * distance + ny * offset, ex, ey, width * 0.6))
        u.spike_hit = False
        for i in range(n):
            off = (i - (n - 1) / 2.0) * (width - 1.6) / max(1, n - 1)
            cx, cy = x + nx * off, y + ny * off
            h = math.atan2(ey, ex) + math.pi / 2 + (0.3 if i % 2 else -0.3)
            b = self._new_body(role, cx, cy, h)
            if b is None:
                continue
            b.ctl, b.locked, b.siren = None, True, not army
            b.w_unit = u
            u.cars.append(b)
        if not u.cars:
            return
        for i in range(max(2, n)):
            off = (i - (max(2, n) - 1) / 2.0) * (width - 2.0) / max(1, max(2, n) - 1)
            cx, cy = x + nx * off - ex * away * 4.5, y + ny * off - ey * away * 4.5
            p = self._make_cop(u, "block" if not army else "army", cx, cy, math.atan2(me.y - cy, me.x - cx))
            p.w_st, p.w_post = "hold", (cx, cy)
        u.state = "foot"
        self.units.append(u)

    # ------------------------------------------------------------------ crews
    def _make_cop(self, u, role, x, y, h):
        sim, rng, w = self.sim, self.rng, self.sim.w
        army = role == "army"
        p = actors.Ped()
        p.arch = vehicles.SOLDIER if army else vehicles.COP
        fat_p = 0.0 if army else FAT_COP_CHANCE[max(0, min(6, self.level))]
        p.shirt = rng.choice(characterart.FAT_COP_TONES) if (fat_p > 0.0 and rng.random() < fat_p) else rng.randrange(3)
        p.skin = rng.randrange(4)
        p.hp = HP.get(role, 150.0)
        p.x, p.y, p.h = x, y, h
        p.mode, p.t, p.v = "guard", 0.0, 0.0
        p.svc = True                                        # (no ambulance revives a fallen officer)
        p.gz = w.level(x, y, -1e9)
        p.w_unit, p.w_role, p.w_st = u, role, "run"
        p.w_cd, p.w_lt, p.w_los, p.w_burst, p.w_side = rng.uniform(0.4, 1.2), 0.0, False, 0, rng.choice((-1.0, 1.0))
        p.w_stuck, p.w_last, p.w_say, p.w_path = 0.0, (x, y), 0.0, []
        sim.peds.list.append(p)
        u.crew.append(p)
        self._hp[id(p)] = p.hp
        return p

    def _deploy(self, u, n=None):
        """The crew gets out at the doors."""
        b = u.body
        n = u.inside if n is None else min(n, u.inside)
        for i in range(n):
            x, y = actors.door_point(b, 0.8, 1 if i % 2 == 0 else -1)
            x, y = x + math.cos(b.h) * (i // 2) * -1.1, y + math.sin(b.h) * (i // 2) * -1.1
            self._make_cop(u, u.role, x, y, b.h)
        u.inside -= n
        u.state, u.out_t = "foot", 0.0
        b.locked = False
        b.ctl = (0.0, 0.0, True)

    # ------------------------------------------------------------------ per frame: every unit
    def _tick_units(self, dt, me):
        for u in list(self.units):
            u.age += dt
            u.crew = [p for p in u.crew if p in self.sim.peds.list and p.mode == "guard"]
            if getattr(getattr(self.sim, "compounds", None), "bust", None) is not None:
                return
            if u.role == "heli":
                self._tick_heli(u, dt, me)
                if u.state == "wreck" and (u.body not in self.sim.bodies or u.body.exploded):
                    self._drop(u)
                continue
            if u.role == "block":
                self._tick_block(u, dt, me)
                continue
            b = u.body
            if b not in self.sim.bodies or b.exploded:
                self._drop(u)
                continue
            if u.state in ("foot", "recall") and not u.crew and not u.inside:       # the whole crew is down or ran off: the car stays, a fresh one is sent
                self._drop(u, keep_body=True)
                continue
            if not b.alive and u.state != "wreck":                     # shot to pieces: the crew bails out and fights on foot
                if u.inside:
                    self._deploy(u)
                u.state = "wreck"
                b.ctl, b.siren, b.service = None, False, False
                b.locked = False
            if u.state == "wreck":
                if not self.level:
                    self._drop(u, keep_body=True)
                    continue
                self._tick_foot(u, dt, me)
                if not u.crew and not u.inside:
                    self._drop(u, keep_body=True)
                continue
            if u.role == "apc" and u.state != "leave":
                self._apc_fire(u, dt, me)
            if u.state == "drive":
                self._drive(u, dt, me)
            elif u.state == "foot":
                self._tick_foot(u, dt, me)
                u.out_t += dt
                self._maybe_recall(u, me)
            elif u.state == "recall":
                self._tick_recall(u, dt)
            elif u.state == "leave":
                self._tick_leave(u, dt, me)
            if u.state == "drive":                                      # caught in a traffic jam far from the action: a fresh car comes from another side
                u.far_t = u.far_t + dt if b.speed < 3.0 and math.hypot(b.x - me.x, b.y - me.y) > 80.0 else max(0.0, u.far_t - dt)
                if u.far_t > 7.0 and not self._on_screen(b.x, b.y, 15.0):
                    self._drop(u)
                    continue
            if math.hypot(b.x - me.x, b.y - me.y) > 420.0:
                self._drop(u)

    def _apc_fire(self, u, dt, me):
        """The БТР's 30 mm cannon: the turret swings round to you, bursts of shells once you are in sight (and weapons are free)."""
        b = u.body
        if not b.alive:
            return
        b.gun_cd = max(0.0, b.gun_cd - dt)
        u.gun_cd = max(0.0, u.gun_cd - dt)
        aim = 0.0
        if self.state == "pursuit" and not self.sight_t and not me.hidden:
            d = math.hypot(me.x - b.x, me.y - b.y)
            u.los_t -= dt
            if u.los_t <= 0:
                u.los_t = 0.3
                u.los = d < 120.0 and not crosses_wall(self.sim.w, b.x, b.y, me.x, me.y)
            if u.los:
                aim = _wrap(math.atan2(me.y - b.y, me.x - b.x) - b.h)                # your current position, no lead
        else:
            u.los = False
        err = _wrap(aim - b.turret)
        b.turret = _wrap(b.turret + max(-1.4 * dt, min(1.4 * dt, err)))
        if u.los and abs(err) < 0.09 and not crosses_wall(self.sim.w, b.x, b.y, me.x, me.y) and b.gun_cd <= 0 and u.gun_cd <= 0 and self._weapons_free("apc") and actors.on_camera(self.sim, b.x, b.y):
            u.burst += 1
            b.gun_cd = 0.3
            if u.burst % 5 == 0:
                u.gun_cd = 2.2
            import gl3d
            a = b.h + b.turret + self.rng.uniform(-0.012, 0.012)
            tx, ty = b.x + math.cos(b.h) * gl3d.APC_TURRET[0], b.y + math.sin(b.h) * gl3d.APC_TURRET[0]
            g0 = self.sim.w.ground_y(b.x, b.y)
            gz = (b.az - g0 if b.az is not None else 0.0) + gl3d.APC_TURRET[1] + 0.28
            self.sim.shots.fire(tx + math.cos(a) * 3.1, ty + math.sin(a) * 3.1, a, "shell30", 22.0, 160.0, gz, src=b)
            self.sim.ev("gunfire", x=tx, y=ty, kind="btr", by="cop")
            self.sim.ev("muzzle", x=tx + math.cos(a) * 3.1, y=ty + math.sin(a) * 3.1, z=gz, ex=tx + math.cos(a) * 0.5, ey=ty + math.sin(a) * 0.5, ea=a, ez=gz - 0.15)

    def _drop(self, u, keep_body=False):
        sim = self.sim
        if u.role == "heli" and getattr(u.body, "home", None) is not None and u.body.alive and u.body in sim.bodies:
            self._park_heli(u, snap=True)                  # a station helicopter is not removed: it is put back on its pad
            return
        for p in u.crew:
            if p in sim.peds.list:
                sim.peds.list.remove(p)
        u.crew = []
        for b in ([u.body] if u.body is not None else []) + list(u.cars):
            if keep_body:
                b.police, b.locked, b.siren, b.service, b.hostile, b.ctl, b.w_unit = False, False, False, False, False, None, None      # left behind, empty
            elif b in sim.bodies and not b.player_car:
                sim.bodies.remove(b)
                if b.model is not None:
                    sim.ev("free_model", model=b.model)
        if u in self.units:
            self.units.remove(u)

    def _leave(self, u):
        """Called off: drive away / walk back to the car and go."""
        if u.role in ("block", "heli"):
            u.state = "leave"
            return
        if u.state == "wreck":
            return
        u.state = "leave"
        u.path, u.pi = [], 0
        if u.body is not None:
            u.body.service = True

    def _tick_leave(self, u, dt, me):
        if u.crew:
            self._tick_recall(u, dt)
            if u.age > 400.0 and not self._on_screen(u.body.x, u.body.y, 10.0):
                self._drop(u)
            return
        b = u.body
        if not u.path:
            sv = self._graph()
            x, y = self.rng.choice(list(sv._nodes.values())) if sv._nodes else (b.x + 300, b.y)
            p = self._route(b.x, b.y, x, y)
            if p is None:
                return
            u.path, u.pi = p, 1
            if len(p) < 2:
                self._drop(u)
                return
        self._follow(u, dt, 13.0, me, direct=False)
        if math.hypot(b.x - me.x, b.y - me.y) > 160.0 and not self._on_screen(b.x, b.y, 10.0) or u.age > 400.0:
            self._drop(u)

    def _tick_block(self, u, dt, me):
        if u.state != "leave":
            # Keep one fit guard covering the road. Prefer committed runners so
            # two equally close officers do not swap jobs every frame.
            ready = [p for p in u.crew if p.down_t <= 0.0]
            rushers = []
            radius = 18.0 + 5.0 * (self.level - 3)
            if (self.level >= 3 and self.state == "pursuit" and not self.sight_t and not me.hidden and len(ready) > 1
                    and (me.wk is not None or self._stopped(me.car))
                    and math.dist(u.centre, (me.x, me.y)) <= radius):
                ready.sort(key=lambda p: (p.w_st != "run", math.hypot(p.x - me.x, p.y - me.y)))
                limit = min(len(ready) - 1, self.level - 2)
                for p in ready:
                    if not crosses_wall(self.sim.w, p.x, p.y, me.x, me.y):
                        rushers.append(p)
                        if len(rushers) >= limit:
                            break
            for p in u.crew:
                p.w_st = "run" if p in rushers else "hold"
            self._tick_foot(u, dt, me)
        car = me.car if u.state != "leave" else None
        if car is not None and not u.spike_hit and u.spike is not None:
            sx, sy, ex, ey, width, _away = u.spike
            dx, dy = car.x - sx, car.y - sy
            along = dx * ex + dy * ey
            across = abs(dx * -ey + dy * ex)
            if (abs(along) < vehicles.HALF_L[car.kind] + 0.55
                    and across < width * 0.5 + vehicles.HALF_W[car.kind]
                    and car.speed > 3.0):
                car.flat_tires = max(2, getattr(car, "flat_tires", 0))
                car.vx *= 0.78
                car.vy *= 0.78
                u.spike_hit = True
        d = math.hypot(u.centre[0] - me.x, u.centre[1] - me.y)
        gone = self.level == 0 or u.state == "leave" or u.age > 100.0 or (d > 130.0 and u.age > 8.0 and (u.centre[0] - me.x) * me.vx + (u.centre[1] - me.y) * me.vy < 0)
        if gone and not self._on_screen(*u.centre, 15.0):
            self._drop(u)
        elif d > 380.0:
            self._drop(u)
        if self.level == 0 or u.state == "leave":
            u.state = "leave"
            for b in u.cars:
                b.siren = False

    # ------------------------------------------------------------------ driving
    def _drive(self, u, dt, me):
        b = u.body
        sim = self.sim
        hosted = getattr(b, "hosted", False) if not b.player_car else False      # (the fid of its worker record, or False)
        u.hostable = False
        if hosted:
            b.hosted = False                                    # the game drives it this frame unless it is on its road route (below)
        pursuing = self.state == "pursuit" and not self.sight_t and not me.hidden
        gx, gy = (me.x, me.y) if pursuing else self.last_seen
        d = math.hypot(gx - b.x, gy - b.y)
        u.clear_t -= dt
        if u.clear_t <= 0:
            u.clear_t = 0.35
        u.clear = d < 90.0 and not crosses_wall(sim.w, b.x, b.y, gx, gy) and (me.car is None or me.car.az is None or b.az is None or abs(me.car.az - b.az) < 3.0)
        direct = pursuing and u.clear and d < 75.0
        u.jam_t = u.jam_t + dt if pursuing and u.inside and b.speed < 1.5 and d < 110.0 and me.speed < 8.0 else 0.0
        if u.jam_t > 2.2:                                       # stuck in a queue close to you: out and on foot
            self._deploy(u)
            return
        # on foot, close enough: stop and get out (and a stopped car: the officers come to take you out of it)
        deploy_range = 14.0 if me.speed > 7.0 else (30.0 if b.speed > 2.5 else 48.0)
        if u.inside and pursuing and ((me.wk is not None and u.clear and d < deploy_range) or (me.car is not None and d < 16.0 and me.speed < 2.5 and u.clear)
                         or (me.car is not None and self.level >= 4 and 14.0 < d < 42.0 and u.clear and me.speed < 14.0)):
            if b.speed < 3.5 and u.inside:
                self._deploy(u)
                return
            b.ctl = (-0.6 if b.speed > 3.5 else 0.0, 0.0, b.speed < 1.0)
            return
        if not pursuing and d < 25.0 and not u.path:
            self._pick_patrol(u)
        if direct:
            self._follow(u, dt, CRUISE[self.level], me, direct=True, goal=(gx + me.vx * 0.5, gy + me.vy * 0.5), goal_speed=me.speed, ram=True)
            return
        # road route to the goal; replan now and then (one search a frame, spread over the units)
        u.replan -= dt
        if (not u.path or u.pi >= len(u.path) - 1 or u.replan <= 0) and u.replan <= 0.0:
            end = u.path[-1] if u.path else None
            if not u.path or end is None or math.hypot(end[0] - gx, end[1] - gy) > 30.0 or u.pi >= len(u.path) - 1:
                p = self._route(b.x, b.y, gx, gy)
                if p is not None:
                    u.replan = 2.5 + self.rng.random()
                    if len(p) >= 2:
                        u.path, u.pi = p, 1
                    else:
                        u.path = []
            else:
                u.replan = 1.0
        if u.path:
            u.vcruise = CRUISE[self.level] if pursuing else 13.0
            u.hostable = not pursuing                           # off a chase on its road route: a traffic worker may drive it (fleetproc.py)
            if hosted and u.hostable:
                b.hosted = hosted
                return
            self._follow(u, dt, u.vcruise, me, direct=False)
        else:
            b.ctl = (0.0, 0.0, True)

    def _pick_patrol(self, u):
        """Lost the trail: cruise to a random place near where you were last seen."""
        sv = self._graph()
        near = [p for p in sv._nodes.values() if math.hypot(p[0] - self.last_seen[0], p[1] - self.last_seen[1]) < 160.0]
        if not near:
            return
        x, y = self.rng.choice(near)
        p = self._route(u.body.x, u.body.y, x, y)
        if p:
            u.path, u.pi = p, 1

    def _follow(self, u, dt, vcruise, me, direct, goal=None, goal_speed=0.0, ram=False):
        """Pure pursuit along u.path (or straight at `goal`), speed from the road, bends, the gap ahead; reverse when stuck."""
        b = u.body
        fx, fy = math.cos(b.h), math.sin(b.h)
        vf = b.vx * fx + b.vy * fy
        if u.rev > 0:                                               # backing out of a jam, wheels the other way
            u.rev -= dt
            b.ctl = (-1.0, u.rev_steer, False)
            return
        if direct:
            tx, ty = goal
            d = math.hypot(tx - b.x, ty - b.y)
            v = min(vcruise, max(goal_speed + 3.0 + max(0.0, d - 8.0) * 0.6, 4.0))
            if me.wk is not None:
                v = min(v, 4.0 + d * 0.3)
        else:
            if u.pi >= len(u.path):
                b.ctl = (0.0, 0.0, True)
                return
            while u.pi < len(u.path) - 1:
                px, py, _ = u.path[u.pi]
                qx, qy, _ = u.path[u.pi + 1]
                dist = math.hypot(px - b.x, py - b.y)
                if dist > 3.1 and (dist > 6.0 or (b.x - px) * (qx - px) + (b.y - py) * (qy - py) < 0.0):
                    break
                u.pi += 1
            if math.hypot(u.path[u.pi][0] - b.x, u.path[u.pi][1] - b.y) > 30.0:       # shoved off the route: plan again from here
                u.path, u.replan = [], 0.0
                b.ctl = (0.0, 0.0, False)
                return
            k, look = u.pi, 6.0 + 0.9 * max(vf, 0.0)
            while k < len(u.path) - 1 and math.hypot(u.path[k][0] - b.x, u.path[k][1] - b.y) < look:
                k += 1
            tx, ty = u.path[k][0], u.path[k][1]
            chase = self.state == "pursuit" and u.state != "leave"
            urgent = self.level > 0 and u.state != "leave"        # searching: hurry, but through junctions with care
            boost = 2.9 if chase else 1.6 if urgent else 1.0
            v = min(vcruise, u.path[max(0, u.pi - 1)][2] * boost)
            dist, px, py = 0.0, b.x, b.y
            for i in range(u.pi, min(u.pi + 9, len(u.path))):
                x, y, speed = u.path[i]
                dist += math.hypot(x - px, y - py)
                if 0 < i < len(u.path) - 1:
                    ax, ay, _ = u.path[i - 1]
                    nx_, ny_, _ = u.path[i + 1]
                    bend = abs(_wrap(math.atan2(ny_ - y, nx_ - x) - math.atan2(y - ay, x - ax)))
                    if bend > 0.35:
                        speed = min(speed * boost, (11.5 if bend < 0.85 else 7.0) if chase else (5.5 if bend < 0.85 else 3.8))
                    else:
                        speed *= boost
                else:
                    speed *= boost
                v = min(v, brake_speed(dist - 1.0, 6.0 if chase else 3.0, speed))
                px, py = x, y
            if not chase:                                           # not on a chase: lights and junction manners like the
                hl = vehicles.HALF_L[b.kind]                         # other traffic; searching, a red is only a stop sign
                red = road_control_speed(self.sim, b.x, b.y, b.h, hl, vf)
                u.red_t = getattr(u, "red_t", 0.0) + dt if red < 1.0 and abs(vf) < 0.5 else 0.0 if red == math.inf else getattr(u, "red_t", 0.0)
                if not urgent or u.red_t < 1.5:
                    v = min(v, red)
                ahead = [(b.x, b.y)] + [(p[0], p[1]) for p in u.path[u.pi:u.pi + 16]]
                stop_at = junctiongate.gate(self.sim, b, ahead, dt=dt, careful=urgent and u.red_t >= 1.5)
                if stop_at is not None:
                    v = min(v, brake_speed(stop_at, 3.0))
        gap = self._gap(b, 9.0 + max(vf, 0.0) * 2.4, skip=me.car if ram else None)
        if gap is not None:
            passed = None
            if direct and ram and gap[0] < 14.0:
                preferred = -1 if gap[2] > 0.1 else 1 if gap[2] < -0.1 else u.pass_side
                for side in (preferred, -preferred):
                    passed = self._pass_point(b, side, gap, me)
                    if passed is not None:
                        u.pass_side = side
                        break
            if passed is not None:
                tx, ty = passed
                v = min(v, max(6.0, min(10.0, follow_speed(gap[0], gap[1]))))
            else:
                v = min(v, follow_speed(gap[0], gap[1]))
        err = _wrap(math.atan2(ty - b.y, tx - b.x) - b.h)
        v *= 1.0 - min(0.75, abs(err) / 1.1)
        v = max(v, 0.0)
        thr = max(-1.0, min(1.0, (v - vf) * 0.8))
        steer = max(-1.0, min(1.0, err * 1.8))
        if direct and abs(err) > 2.3 and math.hypot(tx - b.x, ty - b.y) < 14.0 and abs(vf) < 5.0:      # the target is behind: back up and turn
            u.rev, u.rev_steer = 0.9, -steer
        u.thr = thr
        if not direct and v < 0.3 and self.state != "pursuit" and junctiongate.standoff(self.sim, b, 2 if self.level > 0 else 1, dt):
            u.rev, u.rev_steer = 1.2, 0.0                           # nose to nose off a chase: back off a little, then try again
        if self.state == "pursuit" and not direct and abs(vf) < 0.5 and gap is not None and gap[0] < 3.0 and abs(gap[1]) < 0.3:
            u.wall_t = getattr(u, "wall_t", 0.0) + dt            # chasing, but a standing car blocks the way: back out, plan round it
            if u.wall_t > 4.0:
                u.wall_t, u.rev, u.rev_steer, u.path = 0.0, 1.4, (-1.0 if steer >= 0 else 1.0), []
        else:
            u.wall_t = 0.0
        if abs(vf) < 0.8 and thr > 0.4 and v > 1.0 and (gap is None or direct):
            u.stuck += dt
            if u.stuck > (1.7 if direct or self.state == "pursuit" else 4.0):     # off a chase: no hasty three-point turns
                u.stuck, u.rev, u.rev_steer = 0.0, 1.1, (-1.0 if steer >= 0 else 1.0)
                u.path = [] if not direct else u.path
        else:
            u.stuck = max(0.0, u.stuck - dt * 2.0)
        b.signal_turn(0, dt)
        b.ctl = (thr, steer, v < 0.3 and abs(vf) < 0.8)

    def _pass_point(self, b, side, gap, me):
        """A clear-side waypoint lets a pursuing car pass a vehicle blocking its lane."""
        sim = self.sim
        fx, fy = math.cos(b.h), math.sin(b.h)
        rx, ry = -fy, fx
        ahead = gap[3] + gap[5] + vehicles.HALF_L[b.kind] + 2.0
        offset = vehicles.HALF_W[b.kind] + gap[4] + 0.8
        x, y = b.x + fx * ahead + rx * side * offset, b.y + fy * ahead + ry * side * offset
        if crosses_wall(sim.w, b.x, b.y, x, y):
            return None
        radius = vehicles.HALF_W[b.kind] + 0.2
        for o in sim.bodies:
            if o is b or o is me.car or o.kind in vehicles.FLY:
                continue
            if o.az is not None and b.az is not None and abs(o.az - b.az) > 3.0:
                continue
            if abs(o.x - x) < 5.0 and abs(o.y - y) < 5.0 and actors.push_from_box(o, x, y, radius) is not None:
                return None
        for c in sim.traffic.cars:
            if c.gz is not None and b.az is not None and abs(c.gz - b.az) > 3.0:
                continue
            clearance = radius + vehicles.HALF_W[c.kind] + 0.5
            if (c.x - x) ** 2 + (c.y - y) ** 2 < clearance * clearance:
                return None
        return x, y

    def _gap(self, b, look, skip=None):
        """(bumper gap, speed of the thing ahead) of the nearest obstacle in front at the same level (like Services._gap, but a car being rammed is no obstacle)."""
        sim = self.sim
        hx, hy = math.cos(b.h), math.sin(b.h)
        rx, ry = -hy, hx
        hw_b, hl_b = vehicles.HALF_W[b.kind] + 0.3, vehicles.HALF_L[b.kind]
        best = None

        def test(ox, oy, hw, hl, oh, height, speed=0.0):
            nonlocal best
            if height is not None and b.az is not None and abs(height - b.az) > 3.0:
                return
            dx, dy = ox - b.x, oy - b.y
            fwd = dx * hx + dy * hy
            if fwd < 0.3 or fwd > look + hl:
                return
            if oh is not None:
                ca, sa = abs(math.cos(oh - b.h)), abs(math.sin(oh - b.h))
                hw, hl = ca * hw + sa * hl, ca * hl + sa * hw
            if abs(dx * rx + dy * ry) > hw + hw_b:
                return
            g = fwd - hl_b - hl
            if best is None or g < best[0]:
                best = (g, max(0.0, speed), dx * rx + dy * ry, fwd, hw, hl)

        import junctiongate
        cs, bs, ps = junctiongate.near_actors(sim, b.x, b.y, look + 8.0)
        for o in bs:
            if o is not b and o is not skip and abs(o.x - b.x) < look + 8 and abs(o.y - b.y) < look + 8 and o.kind not in vehicles.FLY:
                test(o.x, o.y, vehicles.HALF_W[o.kind], vehicles.HALF_L[o.kind], o.h, o.az, o.vx * hx + o.vy * hy)
        for c in cs:
            if abs(c.x - b.x) < look + 8 and abs(c.y - b.y) < look + 8:
                test(c.x, c.y, vehicles.HALF_W[c.kind], vehicles.HALF_L[c.kind], c.h, c.gz, c.v * math.cos(c.h - b.h))
        for p in ps:
            if abs(p.x - b.x) < look + 4 and abs(p.y - b.y) < look + 4:
                test(p.x, p.y, 1.2, 0.4, None, p.gz)
        if skip is None:
            wk = sim.walker
            if wk is not None and sim.mode == "foot":
                test(wk.x, wk.y, 1.2, 0.4, None, wk.az)
        return best

    # ------------------------------------------------------------------ officers on foot
    def _tick_foot(self, u, dt, me):
        for p in u.crew:
            self._cop_tick(u, p, dt, me)

    def _maybe_recall(self, u, me):
        """The player got away on wheels / far: back into the car and after him."""
        if not u.crew:
            if u.inside:
                u.state = "drive"
                u.body.locked = True
            return
        far = min(math.hypot(p.x - me.x, p.y - me.y) for p in u.crew)
        if (far > 60.0 and not any(p.w_los for p in u.crew)) or (me.car is not None and me.speed > 9.0 and far > 25.0) or self.state == "search" and u.out_t > 25.0:
            u.state = "recall"

    def _tick_recall(self, u, dt):
        b = u.body
        done = []
        for p in u.crew:
            if getattr(p, "down_t", 0.0) > 0:
                continue
            x, y = actors.door_point(b, 0.6, 1)
            if self._walk(p, x, y, foot_speed(max(1, self.level), p.w_role) * 1.05, dt) < 1.3:
                done.append(p)
        for p in done:
            u.crew.remove(p)
            if p in self.sim.peds.list:
                self.sim.peds.list.remove(p)
            u.inside += 1
        if not u.crew:
            u.state = "drive" if self.level and u.state != "leave" else "leave"
            b.locked = True
            if u.state == "leave":
                u.path = []

    def _walk(self, p, tx, ty, sp, dt):
        """Step towards (tx, ty) at sp m/s round walls, trees and parked cars; returns the distance left."""
        sim, w = self.sim, self.sim.w
        dx, dy = tx - p.x, ty - p.y
        d = math.hypot(dx, dy)
        if d < 0.05 or sp <= 0:
            p.v = 0.0
            return d
        st = min(d, sp * dt)
        ang = math.atan2(dy, dx)
        import junctiongate
        _, near_bs, _ = junctiongate.near_actors(sim, p.x, p.y, st + 6.0)
        for da in (0.0, 0.6, -0.6, 1.2, -1.2, 1.9, -1.9):
            a = ang + da * p.w_side
            nx, ny = p.x + math.cos(a) * st, p.y + math.sin(a) * st
            if crosses_wall(w, p.x, p.y, nx, ny) or w.surface(nx, ny) == 1:
                continue
            blocked = False
            for tx_, ty_, tr, lo, hi in w.points_near(nx, ny, 1.2):
                if (tx_ - nx) ** 2 + (ty_ - ny) ** 2 < (tr + 0.3) ** 2 and hi > (p.gz or 0.0) - 0.5 and lo < (p.gz or 0.0) + 1.8:
                    blocked = True
                    break
            if blocked:
                continue
            for b in near_bs:
                if abs(b.x - nx) < 4.0 and abs(b.y - ny) < 4.0 and b.kind not in vehicles.FLY and actors.push_from_box(b, nx, ny, 0.3) is not None:
                    blocked = True
                    break
            if blocked:
                continue
            p.x, p.y = nx, ny
            p.h = a
            p.anim += st
            p.v = sp
            return d
        p.v = 0.0
        p.w_side = -p.w_side
        return d

    def _weapons_free(self, role):
        if role in ("army", "apc"):
            return self.level >= 4 or self.hostile_t > 0
        if self.level >= 3:
            return True
        if self.level == 2:
            return self.hostile_t > 0
        return self.cop_hurt_t > 0

    @staticmethod
    def _stopped(car):
        return car is not None and car.alive and car.speed < 2.0 and car.kind != vehicles.BTR

    @staticmethod
    def _approach_door(p, car, door):
        # From the passenger side, round the nearer end before turning in.
        fx, fy = math.cos(car.h), math.sin(car.h)
        dx, dy = p.x - car.x, p.y - car.y
        along, side = dx * fx + dy * fy, dx * fy - dy * fx
        width = vehicles.HALF_W[car.kind] + 0.4
        if side >= width:
            return door
        end = vehicles.HALF_L[car.kind] + 0.6
        corner = math.copysign(end, along)
        offset = -width if abs(along) < end - 0.2 and side < 0 else width + 0.2
        return car.x + fx * corner + fy * offset, car.y + fy * corner - fx * offset

    def _cop_tick(self, u, p, dt, me):
        sim, w = self.sim, self.sim.w
        cmp_ = getattr(sim, "compounds", None)
        if cmp_ is not None and cmp_.bust is not None:               # the player is being cuffed: everybody holds still
            p.v = 0.0
            return
        if getattr(p, "down_t", 0.0) > 0.0:                          # knocked down by a bullet: lies there (projectiles.py counts the 10 s)
            p.v = 0.0
            return
        role = p.w_role
        p.w_cd = max(0.0, p.w_cd - dt)
        p.w_lt -= dt
        d = math.hypot(me.x - p.x, me.y - p.y)
        if p.w_lt <= 0:
            p.w_lt = 0.3 + self.rng.random() * 0.2
            p.w_los = d < 90.0 and not me.hidden and not crosses_wall(w, p.x, p.y, me.x, me.y)
        gun = GUN[role if role in GUN else "patrol"]
        screen = getattr(sim, "shoot_rect", None)
        half_screen = max(0.0, max(screen[2] - screen[0], screen[3] - screen[1]) * 0.5) if screen else 40.0
        chase_range = min(gun[3] * 0.55, half_screen)
        pursuing = self.state == "pursuit" and not self.sight_t and not me.hidden
        car = me.car
        stopped = self._stopped(car)
        door = actors.door_point(car, 0.75) if stopped and car.kind not in vehicles.BIKES and car.kind not in vehicles.FLY else None
        if pursuing and d < 14.0:
            close = math.hypot(door[0] - p.x, door[1] - p.y) < 1.6 if door else d < 1.6
            if close and (me.wk is not None or stopped) and self._bust(p):
                self._say("arrest")
                return
        rush = p.w_st == "run" and (u.role == "block" or d <= chase_range) and (me.wk is not None or stopped)
        armed = self._weapons_free(role)
        if p.w_st == "hold":
            p.w_path.clear()
            self._walk(p, *p.w_post, foot_speed(self.level, role), dt)
        elif pursuing:
            tx, ty = self._approach_door(p, car, door) if door and d < 14.0 else (me.x, me.y)
            if p.w_path and math.dist(p.w_path[0], (p.x, p.y)) < 0.6:
                p.w_path.pop(0)
            if p.w_path:
                tx, ty = p.w_path[0]
            sp = foot_speed(self.level, role, rush=rush, armed_aim=armed and p.w_los and d < gun[3])
            self._walk(p, tx, ty, sp, dt)
            if d > 3.0 and u.role != "block":
                self._unstick(p, me, dt)
        else:
            p.w_path.clear()
            tx, ty = self.last_seen
            if math.hypot(tx - p.x, ty - p.y) > 6.0:
                self._walk(p, tx, ty, foot_speed(self.level, role, armed_aim=True), dt)
            else:
                p.v = 0.0
                p.h += dt * 0.7 * p.w_side
        if (pursuing and p.w_los and not rush and 2.0 < d < gun[3] and armed and p.w_cd <= 0
                and actors.on_camera(sim, p.x, p.y) and not crosses_wall(w, p.x, p.y, me.x, me.y)):
            p.h = math.atan2(me.y - p.y, me.x - p.x)
            self._fire(p, me, gun, d)
        if pursuing and p.w_los and p.w_say <= 0 and d < 60.0:
            p.w_say = self.rng.uniform(3.0, 5.0 if self.level == 1 else 6.0)
            if role != "block" and self._weapons_free(role):
                self._say("fire") if self.rng.random() < 0.5 else self._say("stop")
            elif self.level == 1:
                self._say("surrender")
            else:
                self._say("stop")
        p.w_say -= dt

    def _unstick(self, p, me, dt):
        """An officer that makes no headway towards the player for a while takes a A* detour (crossings only), or gives up."""
        moved = math.hypot(p.x - p.w_last[0], p.y - p.w_last[1])
        p.w_stuck += dt
        if p.w_stuck > 1.5:
            if moved < 0.8:
                path = walk_path(self.sim.w, (p.x, p.y), (me.x, me.y))
                if path:
                    p.w_path = list(path)
                elif not self._on_screen(p.x, p.y, 5.0) and self.rng.random() < 0.2:
                    p.mode, p.t = "dead", 0.0                      # wedged somewhere unseen: removed by the ped update
            p.w_stuck, p.w_last = 0.0, (p.x, p.y)

    def _fire(self, p, me, gun, d):
        sim = self.sim
        name, dmg, cd, rng_m, spread, burst, pause = gun
        skill = max(0, self.level - 2)
        lead = min(0.75, d / BULLET_SPEED) * skill * 0.2
        a = math.atan2(me.y + me.vy * lead - p.y, me.x + me.vx * lead - p.x)
        a += self.rng.uniform(-spread, spread) * (1.0 - 0.13 * skill) * (1.0 + d / 60.0)
        gz = ((p.gz - sim.w.ground_y(p.x, p.y)) if p.gz is not None else 0.0) + 1.15
        sim.shots.fire(p.x + math.cos(a) * 0.7, p.y + math.sin(a) * 0.7, a, "bullet", dmg, rng_m + 25.0, gz, src=p, speed=BULLET_SPEED)
        sim.ev("gunfire", x=p.x, y=p.y, kind=name, by="cop")
        p.atk_t, p.atk_kind = 0.18, 4
        p.w_burst += 1
        if p.w_burst >= burst:
            p.w_burst, p.w_cd = 0, pause + self.rng.uniform(0.0, 0.5) + (cd if burst == 1 else 0.0)
        else:
            p.w_cd = cd

    def _bust(self, p):
        """Cuffs on: the compounds' arrest sequence, ending at the nearest police station (event "busted" clears the stars)."""
        sim = self.sim
        cmp_ = getattr(sim, "compounds", None)
        if cmp_ is None or cmp_.bust is not None or sim.jack is not None:
            return False
        me = self._me()
        pol = [c for c in cmp_.list if c.kind == "police" and getattr(c, "out_pt", None)]
        if pol:
            c = min(pol, key=lambda c_: (c_.out_pt[0] - me.x) ** 2 + (c_.out_pt[1] - me.y) ** 2)
        else:
            c = types.SimpleNamespace(kind="police", out_pt=(me.x, me.y), inside=lambda x, y: False, guards=[], state="calm", calm_t=0.0, name="Полициска станица")
        cmp_._start_bust(c, p)
        return cmp_.bust is not None
