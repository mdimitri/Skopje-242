"""Rental e-scooters: a few stand on the pavement beside every other bus stop; F pays the fare and you ride off.

They are ordinary physics bodies (kind "E-Trotinet") with b.rental set, spawned near the player and removed again
far away while nobody has moved them."""
import math

import vehicles

FARE = 60
KIND = vehicles.IDS.index("E-Trotinet")


class Rentals:
    def __init__(self, sim):
        self.sim = sim
        self.spots = []           # (x, y, heading)
        for i, st in enumerate(getattr(sim.w, "bus_stops", None) or []):
            if i % 2:
                continue
            px, py, dx, dy = st[:4]
            # The kerb can end at a side street immediately past a stop.
            # Try the other end of the shelter before omitting the rack.
            h = math.atan2(dy, dx) + 0.5
            u, v = math.cos(h), math.sin(h)
            for side in (1, -1):
                row = [(px + dx * side * (4.5 + 0.9 * k), py + dy * side * (4.5 + 0.9 * k), h)
                       for k in range(2 + i % 3)]
                if all(sim.w.pedestrian_ground(x, y) and not sim.w.on_zebra(x, y)
                       for cx, cy, _ in row
                       for a in (-vehicles.HALF_L[KIND], 0, vehicles.HALF_L[KIND])
                       for b in (-vehicles.HALF_W[KIND], 0, vehicles.HALF_W[KIND])
                       for x, y in [(cx + u*a - v*b, cy + v*a + u*b)]):
                    self.spots.extend(row)
                    break
        self.live = {}            # spot index -> Body
        self._grid = {}
        for i, (x, y, _h) in enumerate(self.spots):
            self._grid.setdefault((int(x // 160), int(y // 160)), []).append(i)
        self._acc = 0.0

    def update(self, dt):
        self._acc += dt
        if self._acc < 0.1 and self.live:
            return
        self._acc = 0.0
        import actors
        sim = self.sim
        fx, fy = sim.focus()[:2]
        cand = set(self.live.keys())
        gx0, gy0 = int(fx // 160), int(fy // 160)
        grid = self._grid
        for gx in (gx0 - 1, gx0, gx0 + 1):
            for gy in (gy0 - 1, gy0, gy0 + 1):
                cand.update(grid.get((gx, gy), ()))
        spots = self.spots
        bodies = sim.bodies
        for i in cand:
            x, y, h = spots[i]
            b = self.live.get(i)
            near = (x - fx) ** 2 + (y - fy) ** 2 < 19600.0
            if b is not None:
                if b not in bodies or not b.rental:     # ridden away or wrecked: the spot fills again later
                    del self.live[i]
                elif not near and (b.x - x) ** 2 + (b.y - y) ** 2 < 1.0:
                    bodies.remove(b)
                    del self.live[i]
            elif near:
                b = actors.Body(x, y, h, KIND, 0)
                b.rental = True
                bodies.append(b)
                self.live[i] = b
