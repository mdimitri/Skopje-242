"""Run with the game runtime. Exercises both sides of replication without a built world."""
import math
from pathlib import Path
import random
import sys
from types import SimpleNamespace as NS

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import numpy as np
import actors, compounds, mpgame, projectiles, vehicles, voice


def peer(pid):
    g = mpgame.Game.__new__(mpgame.Game)
    g.host, g.pid, g.now = False, pid, 0
    g.player_tick = g.pending_bus = g.parking_by_xy = None
    g.ses = NS(players={0: {"name": "Driver"}, 1: {"name": "Passenger"}})
    g.remote, g.gaps, g._gone_seen = {}, [], set()
    s = g.sim = actors.Sim.__new__(actors.Sim)
    s.w = NS(cgrid={}, cg=16, ground_y=lambda x, y: 0.0)
    s.car = s.riding = None
    s.mode, s.money, s.weapon, s.guns = "car", 0, "pistol", {"pistol": 3}
    s.bodies, s.remote_foot, s.events, s.gone = [], {}, [], set()
    s.peds, s.rng, s.scare = NS(list=[]), random.Random(1), lambda *args: None
    s.shots = projectiles.Projectiles(s)
    return g


a, b = peer(0), peer(1)
s, r = a.sim, b.sim
s.mp_send, r.mp_send = b._rel, a._rel
for tick, kind in enumerate((vehicles.SEMI, vehicles.BTR)):
    car = s.car = mpgame._body(0, 0, 0.3, kind, 2)
    car.trh, car.turret, car.fuel = -0.5, 1.4, 0.42
    if kind == vehicles.BTR:
        car.ammo = 290
    b._rx(None, mpgame.HDR.pack(mpgame.K_PLAYER, tick, 1, 0, mpgame.ALL) + a._my_state() + a._gauges())
    b._apply_remote(0.1)
    other = b.remote[0]["body"]
    assert other.name == car.name and other.fuel == car.fuel
    if kind == vehicles.SEMI:
        assert abs(other.trh - car.trh) < 0.015 and len(actors.parts(other)) == 2
    else:
        assert other.ammo == car.ammo
        assert abs(other.turret - car.turret) < 0.015

s._btr(car, {"attack": True}, 0.1)
assert r.shots.list[0][7] == "shell30" and r.shots.list[0][6] == 0
r.shots.update(3)
assert not r.shots.list
r.riding = r.car = other
r.driveby_cd = r.aim_offset = 0
r._driveby({"aim_dx": math.pi/2, "attack": True}, 0.1)
assert r.guns["pistol"] == 2 and r.shots.list[0][3] > 30 and s.shots.list[-1][7] == "bullet"
car.ammo, car.turret = 12, 1
b._rel(a._drop_message(car, 0))
assert r.bodies[-1].fuel == car.fuel
r.car, r.riding = r.bodies[-1], None
r._btr(r.car, {"attack": True}, 0.1)
assert r.car.ammo == 11 and r.car.turret == 1

for game in (a, b):
    cm = game.sim.compounds = compounds.Compounds.__new__(compounds.Compounds)
    cm.sim, cm.w, cm.sim.mp_gaps = game.sim, game.sim.w, game.gaps
    cm.list = [NS(fence=[(0, 0, 10, 0, 2, True)], ver=0, kind="army")]
    cm._add_wall(0, 0, 10, 0)
c = s.compounds.list[0]
s.compounds._break(c, c.fence[0], 5, 0, 0.8, "fence_cut")
assert r.w.cgrid == s.w.cgrid and len(r.w.cgrid[0, 0]) == 2
spaces = [(1, 2, 0, 1, 1), (3, 4, 0, 1, 1)]
s.w.parked, r.w.parked = vehicles.mix_parked(spaces), vehicles.mix_parked(spaces[::-1])
assert s.w.parked == r.w.parked[::-1]
b._apply_late({"g": [a._space(0)]})
assert r.gone == {1}

s.breath = 1.0
s.w.wet = lambda x, y, z: abs(x) < 6
s._breathing(3)
assert s.breath == 0.8
s.car.x = 4
s._breathing(1)
assert s.breath == 1
s.mode, s.walker = "foot", actors.Walker(0, 0, 0)
s._breathing(15)
assert s.walker.health == 0 and s.walker.cause == "drown"

j = voice.Jitter()
for i in range(25):
    j.push(i, [np.full(voice.FRAME, i)], False, i * .02)
assert j.pop(.5)[0] >= 22
j.push(0, [np.ones(voice.FRAME)], True, 2)
assert j.pop(2)[0] == 1
print("OK vehicles, fire, fence, parking, breath, playout")
