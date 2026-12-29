"""Pedestrians, counters and camera ceilings in the two Aerodrom shopping centres.

Their installed interior plans use the City Trade Centre's world-space shop and
lane coordinates. Only GTC has moving escalators, and pigeons.
"""
import json
import random

import gtchall


# The shell cuts doorways in the city. The independent inside supplies the floors.
SITES = {
    "osm_189887862_Retail_centre_189887862": "osm_square_biser_inside",
    "osm_38002609_Jane_Sandanski_retail_centre": "osm_square_tri_inside",
}


class Hall(gtchall.Hall):
    def __init__(self, plan):
        self.floors, self.ceilings = plan["floors"], plan["ceilings"]
        self.rooms, self.voids = plan["rooms"], plan["voids"]
        self.shops = plan["shops"]
        self.light = None
        if "lighting" in plan:
            x, z, c, s, boxes = plan["lighting"]
            self.grid = [x, z, self.floors[1]-self.floors[0], self.floors[0]]
            u, v = x*c + z*s, z*c - x*s
            rects = [value for a, b, r, t in boxes for value in
                     (u + (a+r)/2, v + (b+t)/2, (r-a)/2, (t-b)/2)]
            self.light = rects + [0.] * (20-len(rects)), [c, s, self.floors[0]-.35, self.ceilings[-1]+.1]
        self.lanes = [gtchall.Lane(points) for points in plan["lanes"]]
        xs, zs = zip(*(point for room in self.rooms for ring in room for point in ring))
        self.box = min(xs), max(xs), min(zs), max(zs)
        # The shortest court loop is only 7 by 6 m. Even at its centre a
        # visitor must be able to appear, and keep clear of the stair railing.
        self.spawn_distance = min(12., min(max(e.box[1]-e.box[0], e.box[3]-e.box[2]) for e in self.lanes) * .4)
        self.guest_limit = min(gtchall.GUESTS, max(1, round(sum(e.s[-1] for e in self.lanes) / 11.)))
        self.spread = .35
        self.rng = random.Random(round(self.box[0]))
        self.people = {}
        self.t = self.rest = 0.

    def level(self, x, z, y):
        x0, x1, z0, z1 = self.box
        if y is None or not (x0 < x < x1 and z0 < z < z1 and self.floors[0] - .7 < y < self.ceilings[-1]):
            return None
        k = sum(y > floor - .7 for floor in self.floors[1:])
        if gtchall._in(x, z, self.rooms[k]) or (k and gtchall._in(x, z, self.voids[k-1])):
            return k
        return None

    def _free(self, x, z, y):
        """Check the camera and its near plane, including stairs through the floor above."""
        k = sum(y > floor for floor in self.floors[1:])
        if y > self.ceilings[k] - .25:
            return k + 1 < len(self.rooms) and gtchall._in(x, z, self.voids[k])
        return all(gtchall._in(x + dx, z + dz, self.rooms[k])
                   or (k and gtchall._in(x + dx, z + dz, self.voids[k-1]))
                   for dx, dz in ((0., 0.), (.3, 0.), (-.3, 0.), (0., .3), (0., -.3)))

    def update(self, sim, dt):
        self.t += dt
        wk = sim.walker if sim.mode == "foot" else None
        if wk and wk.health > 0 and self.level(wk.x, wk.y, wk.az) is not None:
            wk.roof = self
        elif wk and wk.roof is self:
            wk.roof = None
        if not sim.client:
            self._people(sim, dt)


class Malls:
    enabled = True

    def __init__(self, gtc, halls, pois):
        import gl3d
        self.gtc, self.halls = gtc, halls
        self.gtc_light = gl3d._sun_state.get("hall", ([0.]*20, [0.]*4))
        self.original_sale = pois.served
        self.counters = {}
        for hall in halls:
            hall.open_shops(pois)
            for s in hall.shops:
                self.counters[(*s["at"], s["y"])] = hall
        pois.served = self.sold

    def sold(self, place):
        hall = self.counters.get((place[0], place[1], place[4]))
        if hall:
            hall.sold(place)
        elif self.original_sale:
            self.original_sale(place)

    def in_hall(self, x, z):
        return (self.gtc.enabled and self.gtc.in_hall(x, z)) or any(h.in_hall(x, z) for h in self.halls)

    def update(self, sim, dt):
        import gl3d
        self.gtc.update(sim, dt)
        # GTC and these two malls are far apart. Share the shader's five rectangles.
        x, z = sim.focus()[:2]
        grid = (0., 0., 0., 0.)
        light = self.gtc_light
        for hall in self.halls:
            hall.update(sim, dt)
            a, b, c, d = hall.box
            if hall.light and a-80 < x < b+80 and c-80 < z < d+80:
                light, grid = hall.light, hall.grid
        gl3d._sun_state["mallGrid"] = grid
        gl3d._sun_state["hall"] = light


def load(world, gtc, pois):
    """Only add a crowd if both the matching shell gates and interior collision were applied."""
    if not getattr(world, "ultra_roofs", None):
        return gtc
    sources = world._ultra.sources
    interiors = {sources[b].stem: sources[b] for b, shape, _ in world.ultra_shapes if shape.get("all") and b in sources}
    halls = []
    for i, (b, *_) in world.ultra_roofs.items():
        if not world.gates.get(i) or b not in sources:
            continue
        interior = interiors.get(SITES.get(sources[b].stem))
        if interior is not None:
            with interior.with_name("manifest.json").open(encoding="utf-8") as file:
                plan = json.load(file)[0]["hall"]
            halls.append(Hall(plan))
            # Exact flat platforms for the open steel staircase at Tri Biseri.
            for tread in plan.get("treads", ()):
                x, z = tread[:2]
                platform = (0, *tread, tread[-1])
                for i in range(int((x - 1.3) // 8), int((x + 1.3) // 8) + 1):
                    for j in range(int((z - 1.3) // 8), int((z + 1.3) // 8) + 1):
                        world.pg2.setdefault((i, j), []).append(platform)
    return Malls(gtc, halls, pois) if halls else gtc
