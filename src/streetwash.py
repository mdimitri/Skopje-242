"""Short-lived street washing effects for ambient traffic."""
import math
from collections import deque

import vehicles


def aim(sim, c):
    # Test the whole fan in truck space, including the outer nozzle.
    co, si = math.cos(c.h), math.sin(c.h)
    reach = 3.2
    for group, parked in ((sim.peds.list, False), (sim.parked.values(), True),
                          ((sim.walker,) if sim.mode == "foot" else (), False)):
        for obj in group:
            dx, dy = obj.x - c.x, obj.y - c.y
            if abs(dx) > 12 or abs(dy) > 12:
                continue
            r = vehicles.HALF_L[obj.kind] + 0.4 if parked else 0.85
            if 3.6 - r <= dx * co + dy * si <= 6.5 + r:
                side = dy * co - dx * si
                if side >= -0.75 - r:
                    reach = min(reach, side - r - 0.75)
    return max(0.0, reach)


class Wash:
    def __init__(self):
        self.trail = deque()
        self.active = {}

    def update(self, sim, t, fx, fy):
        while self.trail and t - self.trail[0][0] >= 20:
            self.trail.popleft()
        active = {}
        for c in sim.traffic.cars:
            if c.kind != vehicles.WASHER or c.gz is None:
                continue
            if (c.x - fx)**2 + (c.y - fy)**2 > 130**2:
                continue
            reach = aim(sim, c) if c.v >= 0.6 and not c.stuck and not c.rev else 0
            if reach < 0.12:
                continue
            last = self.active.get(c, (0, None))[1]
            if last is None or (c.x - last[0])**2 + (c.y - last[1])**2 >= 0.65**2:
                last = c.x, c.y
                for _, _, x, y in jets(c, reach):
                    if sim.w._asphalt(x, y):
                        self.trail.append((t, x, y, sim.w.ground_y(x, y)))
            active[c] = reach, last
        self.active = active

    def draw(self, rl, t, soft, cam, darkness, cars):
        discs = []
        for born, x, y, z in self.trail:
            if (x - cam[0])**2 + (y - cam[1])**2 > 85**2:
                continue
            age = t - born
            discs.append((x, z + 0.024, y, 1.55, 0, (26, 38, 42, int(75 * (1 - age / 20)))))
            if age < 1.25:
                dust = int((158 + 30 * math.sin(x * 23)) * (1 - 0.6 * darkness))
                discs.append((x, z + 0.12 + age * 0.58, y + age * 0.18, 0.45 + age, 1,
                              (dust, dust, int(dust * 0.91), int(115 * (1 - age / 1.25)))))
        for c in cars:
            if c.kind != vehicles.WASHER or c.gz is None or (c.x-cam[0])**2 + (c.y-cam[1])**2 > 85**2:
                continue
            reach = self.active.get(c, (0, None))[0]
            for ax, ay, bx, by in jets(c, reach):
                length = math.hypot(bx-ax, by-ay)
                ux, uy = (bx-ax)/length, (by-ay)/length
                def tip(d):
                    return rl.Vector3(ax + ux*d, c.gz + 0.35 - d*0.17, ay + uy*d)
                rl.draw_sphere_ex(tip(0), 0.098, 6, 12, rl.Color(64, 69, 73, 255))
                rl.draw_cylinder_ex(tip(0), tip(0.19), 0.068, 0.046, 12, rl.Color(183, 142, 72, 255))
                rl.draw_cylinder_ex(tip(0.12), tip(0.15), 0.066, 0.066, 12, rl.Color(119, 89, 46, 255))
                rl.draw_cylinder_ex(tip(0.16), tip(0.22), 0.067, 0.058, 12, rl.Color(122, 132, 133, 255))
                rl.draw_cylinder_ex(tip(0.22), tip(0.225), 0.044, 0.044, 12, rl.Color(32, 36, 38, 255))
                if not reach:
                    continue
                for i in range(48):
                    u = 0.22 / length + (1 - 0.22 / length) * (i + (t * 52) % 1) / 48
                    x, y = ax + u * (bx - ax), ay + u * (by - ay)
                    z = c.gz + 0.32 - 0.28 * u * u
                    jitter = math.sin(i * 2.37 + t * 31) * u * u
                    discs.append((x, z, y, 0.078 + u * 0.136, 1, (183, 210, 221, 110-i)))
                    discs.append((x, z + jitter*.064, y + jitter*.12, 0.022, 1, (226, 238, 242, 139)))
                    if u > .7:
                        discs.append((x, z + abs(jitter)*.25, y + jitter*.26, .014, 1, (219, 231, 236, 144)))
        if not discs:
            return
        rl.rl_draw_render_batch_active()
        rl.rl_disable_depth_mask()
        rl.rl_set_texture(soft)
        rl.rl_begin(rl.RL_QUADS)
        for x, z, y, r, vertical, color in discs:
            dx, dy = 1, 0
            if vertical:
                d = max(0.01, math.hypot(x - cam[0], y - cam[1]))
                dx, dy = (cam[1] - y) / d, (x - cam[0]) / d
            rl.rl_color4ub(*color)
            for u, v, a, b in ((0, 0, -r, -r), (1, 0, r, -r), (1, 1, r, r), (0, 1, -r, r)):
                rl.rl_tex_coord2f(u, v)
                rl.rl_vertex3f(x + dx*a, z + vertical*b, y + dy*a - (1-vertical)*b)
        rl.rl_end()
        rl.rl_set_texture(0)
        rl.rl_draw_render_batch_active()
        rl.rl_enable_depth_mask()


def jets(c, reach):
    co, si = math.cos(c.h), math.sin(c.h)
    for side in (-0.74, 0.74):
        x = c.x + 3.63 * co - side * si
        y = c.y + 3.63 * si + side * co
        forward = 1.3 + 0.45 * (3.2 - reach)
        yield x, y, x + forward * co - reach * si, y + forward * si + reach * co
