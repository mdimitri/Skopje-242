"""Headless: walk / run the player straight at building walls from all angles and frame times; report any time it ends up inside.
Usage: python3 tools/test_walk_walls.py <world_dir> [trials] """
import math, os, random, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from world import World
from actors import Sim


class Rings:
    def __init__(self, blds):
        self.b = [(b["bb"], b["ring"]) for b in blds]

    def inside(self, x, y):
        for (x0, y0, x1, y1), r in self.b:
            if x < x0 or x > x1 or y < y0 or y > y1:
                continue
            ins, j = False, len(r) - 1
            for i in range(len(r)):
                if (r[i][1] > y) != (r[j][1] > y) and x < (r[j][0] - r[i][0]) * (y - r[i][1]) / ((r[j][1] - r[i][1]) or 1e-9) + r[i][0]:
                    ins = not ins
                j = i
            if ins:
                return True
        return False

path = sys.argv[1]
N = int(sys.argv[2]) if len(sys.argv) > 2 else 300
world = World(path, lambda f, note="": None)
rng = random.Random(11)
rings = Rings(world.buildings)
sim = Sim(world, random.Random(3), 60, 20)
sim.ev = lambda *a, **k: None
sim.exit_car()
bl = [b for b in world.buildings if len(b["ring"]) >= 4 and b["area"] > 40]
res = {}
bad = []
for t in range(N):
    b = rng.choice(bl)
    r = b["ring"]
    i = rng.randrange(len(r))
    (ax, ay), (bx, by) = r[i], r[(i + 1) % len(r)]
    L = math.hypot(bx - ax, by - ay)
    if L < 3:
        continue
    u = rng.uniform(0.2, 0.8)
    px, py = ax + (bx - ax) * u, ay + (by - ay) * u
    nx, ny = -(by - ay) / L, (bx - ax) / L
    if rings.inside(px + nx * 0.5, py + ny * 0.5):
        nx, ny = -nx, -ny
    if rings.inside(px + nx * 0.5, py + ny * 0.5):
        continue
    d0 = 5.0
    sx, sy = px + nx * d0, py + ny * d0
    if rings.inside(sx, sy):
        continue
    dt = rng.choice((0.016, 0.033, 0.05, 0.1))
    run = rng.random() < 0.5
    wk = sim.walker
    wk.x, wk.y, wk.az, wk.vx, wk.vy, wk.vz, wk.z = sx, sy, None, 0.0, 0.0, 0.0, 0.0
    wk.lx, wk.ly = sx, sy
    wk.h = math.atan2(py - sy, px - sx) + rng.uniform(-0.6, 0.6)
    wk.health = 1e9
    inside = False
    for _ in range(int(4.0 / dt)):
        sim.update(dt, {"throttle": 0, "steer": 0, "handbrake": False, "horn": False, "move": (0.0, 1.0), "run": run,
                        "attack": False, "buy": None, "jump": False}, 1)
        if wk.az is not None and wk.az - world.ground_y(wk.x, wk.y) > 2.0:
            break                                                         # got onto a roof / deck: another story
        if rings.inside(wk.x, wk.y):
            inside = True
            break
    k = (dt, run)
    c = res.setdefault(k, [0, 0])
    c[0] += 1
    c[1] += inside
    if inside:
        bad.append((round(wk.x), round(wk.y), dt, run))
for k, (n, bad_n) in sorted(res.items()):
    print(f"dt={k[0]:<6} run={k[1]!s:<5} trials={n:<4} ended inside a building: {bad_n}")
print("examples:", bad[:8])
