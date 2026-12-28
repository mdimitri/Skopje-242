"""Save slots (saves/slot<N>.json): player, car, money, time of day, pickups, stats.  Traffic and pedestrians respawn."""
from texts import TXT
import json
import math
import os
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR = os.path.join(ROOT, "saves")
SLOTS = 5
VERSION = 1


def _path(n):
    return os.path.join(DIR, f"slot{n}.json")


def capture(sim, cfg):
    c, wk = sim.car, sim.walker
    d = {"v": VERSION, "t": time.time(), "mode": sim.mode, "lik": getattr(sim, "lik", 0), "money": sim.money,
         "hour": sim.clock.hour, "day": sim.clock.day, "stats": dict(sim.stats), "gone": sorted(sim.gone),
         "weapon": wk.weapon if wk is not None else sim.weapon, "guns": dict(wk.guns if wk is not None else sim.guns),
         "pickups": [list(p) for p in sim.pickups],
         "car": None if c is None else {"x": c.x, "y": c.y, "h": c.h, "kind": c.kind, "color": c.color, "health": c.health,
                 "fuel": getattr(c, "fuel", 1.0), "ammo": getattr(c, "ammo", 300), "flat_tires": c.flat_tires}}
    if getattr(sim,"neighbourhood",None):
        d["maalo"] = sim.neighbourhood.life.news.save()
    if getattr(sim, "kit", None):
        d["gear"] = sorted(sim.kit.owned)
    if wk is not None:
        d["walker"] = {"x": wk.x, "y": wk.y, "h": wk.h, "health": wk.health, "weapon": wk.weapon, "guns": dict(wk.guns)}
    if (missions := getattr(sim, "missions", None)) is not None:
        d["side_quests"] = missions.save(sim)
    if getattr(sim, "sandbox_data", None):
        from sandboxes.activities.ajvar import shelf
        d["sandbox"] = shelf.snapshot(sim.sandbox_data)
    return d


def save(sim, cfg, n):
    try:
        os.makedirs(DIR, exist_ok=True)
        with open(_path(n) + ".tmp", "w", encoding="utf-8") as f:
            d = capture(sim, cfg)
            if not valid(d):
                return False
            json.dump(d, f, allow_nan=False)
        os.replace(_path(n) + ".tmp", _path(n))
        sim.save_slot = n
        return True
    except Exception:  # noqa: BLE001
        return False


def occupied(n):
    return os.path.isfile(_path(n))


def valid(d):
    import characters
    import vehicles

    def numbers(row, *keys):
        return isinstance(row, dict) and all(type(row.get(k)) in (int, float) and math.isfinite(row[k]) for k in keys)

    def inventory(row):
        guns = row.get("guns", {})
        return isinstance(row.get("weapon", "fist"), str) and isinstance(guns, dict) and numbers(guns, *guns)

    if not numbers(d, "t", "money", "hour") or d.get("v") != VERSION or not 0 <= d["hour"] < 24:
        return False
    if not isinstance(d.get("gear", []), list) or not all(isinstance(k, str) for k in d.get("gear", [])):
        return False
    if type(d.get("day", 0)) is not int:
        return False
    if type(d.get("lik")) is not int or not 0 <= d["lik"] < len(characters.LIKOVI):
        return False
    if d.get("mode") not in ("car", "foot") or "car" not in d or not inventory(d):
        return False
    if d["mode"] == "foot":
        w = d.get("walker")
        if not numbers(w, "x", "y", "h", "health") or not inventory(w):
            return False
    c = d["car"]
    if c is not None or d["mode"] == "car":
        if not numbers(c, "x", "y", "h", "health") or type(c.get("kind")) is not int or not 0 <= c["kind"] < vehicles.N:
            return False
        if type(c.get("color")) is not int or not numbers(c, *(k for k in ("fuel", "ammo", "flat_tires") if k in c)):
            return False
    stats = d.get("stats", {})
    if not isinstance(stats, dict) or not numbers(stats, *stats) or not isinstance(d.get("side_quests", {}), dict):
        return False
    if not isinstance(d.get("gone", []), list) or not all(type(i) is int for i in d.get("gone", [])):
        return False
    return isinstance(d.get("pickups", []), list) and all(
        isinstance(p, list) and len(p) == 5 and isinstance(p[2], str) and
        all(type(p[i]) in (float, int) and math.isfinite(p[i]) for i in (0, 1, 4)) for p in d.get("pickups", []))


def read(n):
    try:
        with open(_path(n), "r", encoding="utf-8") as f:
            d = json.load(f)
        if valid(d):
            time.localtime(d["t"])
            return d
    except Exception:  # noqa: BLE001
        return None


def summary(n):
    """One line for the menu: 'dd.mm HH:MM  лик  пари  час' or 'празно'."""
    d = read(n)
    if not d:
        return "Оштетена игра" if occupied(n) else TXT("savegame.0001")
    import characters
    h = d.get("hour", 0.0)
    return ((f"{time.strftime('%d.%m %H:%M', time.localtime(d['t']))}   {characters.LIKOVI[d['lik'] % len(characters.LIKOVI)][1]}   {d['money']}" + TXT("savegame.0002") + f'{int(h):02d}:{int(h % 1 * 60):02d}'))


def restore(sim, cfg, d, slot=0):
    """Apply a save to a running Sim.  Returns (x, y) to snap the camera to."""
    import actors
    import characters
    import vehicles
    if not valid(d):
        raise ValueError("Invalid save")
    sim.save_slot = slot
    if getattr(sim,"neighbourhood",None):
        sim.neighbourhood.life.news.load(d.get("maalo",[]))
    from sandboxes.activities.ajvar import shelf
    sim.sandbox_data = shelf.snapshot(d.get("sandbox", {}))
    if (missions := getattr(sim, "missions", None)) is not None:
        missions.clear_entities(sim)
    sim.lik = d["lik"]
    characters.set_hero(sim.lik)
    sim.money = d["money"]
    sim.clock.day = int(d.get("day", 0))
    sim.clock.hour = cfg["hour"] = float(d["hour"])
    sim.stats.update(d.get("stats", {}))
    if getattr(sim, "kit", None):
        import fieldgear
        sim.kit = fieldgear.Kit(sim.kit.locations, d.get("gear", []))
    sim.gone = set(d.get("gone", []))
    sim.weapon, sim.guns = d.get("weapon", "fist"), dict(d.get("guns", {}))
    if "pickups" in d:
        sim.pickups = [list(p) for p in d["pickups"]]
    for b in sim.bodies:
        b.player_car = False
    sim.jack = sim.riding = sim.train_ride = None          # a load in the middle of a carjack or a bus / train ride
    sim.respawn_t = 0.0
    if sim.car in sim.bodies:
        sim.bodies.remove(sim.car)
    sim.car = None
    sim.safe_z = None
    s = d["car"]
    if s is not None:
        kind = s["kind"]
        cls = actors.Apc if kind == vehicles.BTR else actors.Heli if kind in vehicles.FLY else actors.Body
        c = sim.car = cls(s["x"], s["y"], s["h"], kind, s["color"])
        c.set_health(s["health"])
        c.fuel = s.get("fuel", 1.0)
        c.flat_tires = s.get("flat_tires", 0)
        if kind == vehicles.BTR:
            c.ammo = s.get("ammo", 300)
        sim.bodies.append(c)
    if missions is not None:
        missions.restore(sim, d.get("side_quests"))
    if d["mode"] == "foot" and d.get("walker"):
        w = d["walker"]
        wk = actors.Walker(w["x"], w["y"], w["h"])
        wk.health, wk.weapon, wk.guns = w["health"], w.get("weapon", "fist"), dict(w.get("guns", {}))
        wk.guns.pop("sniper", None)                     # the sniper rifle was removed from the game
        if wk.weapon == "sniper":
            wk.weapon = "fist"
        sim.weapon, sim.guns = wk.weapon, wk.guns
        sim.walker = wk
        sim.mode = "foot"
        sim.safe = (wk.x, wk.y, 0.0)
        return wk.x, wk.y
    sim.walker = None
    sim.mode = "car"
    c.empty, c.player_car = False, True
    sim.safe = (c.x, c.y, c.h)
    sim.safe_z = None
    return c.x, c.y
