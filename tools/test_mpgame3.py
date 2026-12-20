"""Four players (host + three guests) over loopback UDP: actions of one guest reach the others through the host.
Usage: python3 tools/test_mpgame3.py <world_dir>"""
import math, os, random, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
import mp, mpgame, mpprofile
mp.net.ensure_firewall = lambda: None
from world import World
from actors import Sim, Body, door_point
import vehicles

world = World(sys.argv[1], lambda f, note="": None)
names = ["Домаќин", "Гостин1", "Гостин2", "Гостин3"]
profs, sims = [], []
for i, n in enumerate(names):
    p = mpprofile.Profile("/nonexistent/p.json"); p.name, p.uid = n, "u%d" % i
    sim = Sim(world, random.Random(i + 1), 60, 40); sim.ev = lambda *a, **k: None
    profs.append(p); sims.append(sim)
host = mp.Session(profs[0]); host.host(internet=False)
guests = []
for p in profs[1:]:
    g = mp.Session(p); g.join({"addr": ["127.0.0.1", host.net.port], "lan": True}); guests.append(g)
ses = [host] + guests
def pump(n=1, cond=None):
    for _ in range(n):
        for s in ses: s.update()
        time.sleep(0.005)
        if cond and cond(): return True
    return False
assert pump(600, lambda: all(g.state == "lobby" for g in guests))
assert len(host.players) == 4, host.players
host.set_cfg(ff=True)
host.set_ready(True)
for g_ in guests: g_.set_ready(True)
assert pump(400, lambda: host.all_ready())
host.start()
assert pump(400, lambda: all(g.state == "playing" for g in guests))
games = [mpgame.Game(s, e) for s, e in zip(sims, ses)]
for s, e in zip(sims, ses):
    mpgame.spawn(s, world, e); s.exit_car()
dt = 1 / 30
IDLE = {"throttle": 0, "steer": 0, "handbrake": False, "horn": False, "move": (0, 0), "run": False, "attack": False, "buy": None, "jump": False}
def frames(n):
    for _ in range(n):
        for s in sims: s.update(dt, IDLE, 2)
        for g in games: g.update(dt)
        time.sleep(0.003)
hs, g1s, g2s, g3s = sims
hx, hy = hs.focus()[:2]
for s in (g1s, g2s, g3s):
    nw = world.nearest_walk_point(hx + 5, hy + 5, 400)
    x, y, _a, _b = world.edge_point(world.edges[nw[0]], nw[1])
    w = s.walker; w.x, w.y, w.lx, w.ly, w.az = x, y, x, y, world.ground_y(x, y)
frames(150)
print("auth:", games[0].auth)
assert len(games[0].auth) == 4 and len(set(games[0].auth.values())) == 1 and all(s.client for s in sims[1:])
# All four routes, guest-to-guest rerouting and cancellation.
sys.path.insert(1, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from missions.gps import MissionGPS
for s in sims:
    s.mission_gps = MissionGPS(world)
    s.map_wp = world.nearest_drive_point(hx + 250, hy + 150, 500)[:2]
    assert s.mission_gps.toggle(s) and len(s.mission_gps.path) > 1

def check_routes():
    frames(12)
    for s in sims:
        for player in s.mp_view["players"]:
            owner = next(g.sim for g in games if g.pid == player["pid"])
            route = player["gps"]
            if owner.mission_gps.active:
                assert route.path[1:] == owner.mission_gps.path[1:] and route.turns == owner.mission_gps.turns
                assert player["color"] == owner.mp_view["me_color"]
            else:
                assert route is None

check_routes()
g1s.map_wp = world.nearest_drive_point(hx - 250, hy - 150, 500)[:2]
g1s.mission_gps.update(g1s, dt)
for s in (hs, g2s, g3s):
    s.mission_gps.toggle(s)
check_routes()
g1s.map_wp = None
g1s.mission_gps.update(g1s, dt)
check_routes()
print("shared GPS routes, rerouting and cancellation OK")
# guest 1 punches guest 2: guest 2 loses health and sees guest 1's punch frame
w1, w2 = g1s.walker, g2s.walker
w1.x, w1.y = w2.x - 1.0, w2.y; w1.lx, w1.ly = w1.x, w1.y; w1.h = 0.0
frames(20)
h0, seen = w2.health, set()
for _ in range(3):
    w1.atk_cd = 0; g1s.attack()
    for _ in range(8):
        frames(1)
        if 1 in g2s.remote_foot: seen.add(g2s.remote_foot[1]["frame"])
print("guest1 punches guest2: health %.0f -> %.0f, frames seen by guest2 %s" % (h0, w2.health, seen))
assert w2.health < h0 and seen & {4, 5}
# guest 1 punches a pedestrian: the authority (host) and guest 2 both see the result
puppet = next(p for p in g1s.peds.list if p.mode == "walk")
wid = next(i for i, e in games[1].peds.items() if e["obj"] is puppet); real = games[0].byid[wid]
for _ in range(8):
    puppet = games[1].peds[wid]["obj"]
    w1.h = math.atan2(puppet.y - w1.y, puppet.x - w1.x); w1.x, w1.y = puppet.x - 1.0, puppet.y; w1.atk_cd = 0; g1s.attack(); frames(5)
    if real.hp < 40 or real.mode in ("ko", "dead", "flee", "fight"): break
frames(15)
other = games[2].peds.get(wid, {}).get("obj")
print("ped: host hp %.0f mode %s, guest2 sees mode %s" % (real.hp, real.mode, other.mode if other else None))
assert real.hp < 40 or real.mode != "walk"
assert other is not None and other.mode == real.mode
# One guest drives, the other three enter from both sides and behind.
car = Body(hx + 14, hy, 0)
g1s.bodies.append(car)
g1s._board(car)
car.door = 0.6
frames(15)
for i, (along, side) in zip((0, 2, 3), ((0, -1.6), (0, 1.6), (-vehicles.HALF_L[car.kind] - 0.8, 0))):
    s = sims[i]
    b = games[i].remote[1]["body"]
    assert abs(b.door - 0.6) < 0.01
    s.walker.x, s.walker.y, s.walker.az = b.x + along, b.y + side, b.az
    assert s.try_enter() and s.riding is b
    s.take_bus()
    assert s.riding is b and not b.player_car
car.door = 0
car.x += 8
frames(30)
for i in (0, 2, 3):
    b = sims[i].riding
    assert b is games[i].remote[1]["body"] and not b.door and abs(b.x - car.x) < 1
    assert sum(r["body"] is not None for r in games[i].remote.values()) == 1
hs.exit_car()
frames(8)
assert g1s.car is car and g2s.riding is not None
g1s.exit_car()
frames(12)
assert all(s.mode == "foot" for s in sims)

bus = Body(hx + 32, hy, 0, vehicles.BUS)
bus.bus_line, bus.ctl, bus.empty = "T1", (0, 0, True), False
hs.bodies.append(bus)
frames(20)
for i in (2, 1):
    s = sims[i]
    b = games[i].bods[games[0]._wid(bus)]["obj"]
    s.walker.x, s.walker.y = door_point(b, 0.4)
    assert s.try_enter() and s.riding is b
    frames(12)
g1s.take_bus()
frames(12)
assert g1s.riding is not None and bus in hs.bodies
g2s.take_bus()
frames(30)
assert g2s.riding is None and g2s.car.player_car and not g2s.car.remote
assert bus not in hs.bodies and g1s.riding is games[1].remote[2]["body"] and g1s.riding is not None
print("OK 4 players")
