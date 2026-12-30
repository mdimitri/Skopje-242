"""Pedestrians, counters and camera ceilings in installed public interiors.

Their installed interior plans use the City Trade Centre's world-space shop and
lane coordinates. Only GTC has moving escalators and pigeons.
"""
import json
import math
import random

import gtchall


# The shell cuts doorways in the city. The independent inside supplies the floors.
SITES = {
    "osm_189887862_Retail_centre_189887862": "osm_square_biser_inside",
    "osm_38002609_Jane_Sandanski_retail_centre": "osm_square_tri_inside",
    "osm_189429723_Karpos": "osm_square_karpos_inside",
    "osm_175671949_CairGeorge": "osm_square_cair_george_inside",
    "osm_1002371696_KiselaCinema": "osm_square_kisela_cinema_inside",
    "osm_1289766262_Sky": "osm_square_cevahir_inside",
    "osm_587843385_JaneArena": "osm_square_jane_inside",
    "osm_587843393_ArenaHotel": "osm_square_arena_hotel_inside",
    "osm_929607481_GaziBusiness": "osm_square_gazi_business_inside",
    "osm_37995832_GaziOffice": "osm_square_gazi_office_inside",
    "osm_38253966_Novomak": "osm_square_novomak_inside",
    "osm_284468236_Lisice": "osm_square_lisice_inside",
    "osm_879448314_Dimitar": "osm_square_dimitar_inside",
    "osm_664612599_Clinic": "osm_square_clinic_inside",
    "osm_284663557_SchoolGym": "osm_square_school_gym_inside",
    "osm_179747895_Market56": "osm_square_market56_inside",
    "osm_37977769_Tech": "osm_square_tech_inside",
    "osm_285071260_Bread": "osm_square_bread_inside",
    "osm_28221187_EastGate": "osm_square_eastgate_inside",
    "osm_38093363_KPSport": "osm_square_kpsport_inside",
    "osm_1273549904_KPGrocery": "osm_square_kpgrocery_inside",
    "osm_175905540_CairIdrizi": "osm_square_cair_idrizi_inside",
    "osm_175905539_CairMaternity": "osm_square_cair_maternity_inside",
    "osm_120978936_Soloprom": "osm_square_soloprom_inside",
    "osm_120974473_ZitoKV": "osm_square_zitokv_inside",
    "osm_175912104_CairMunicipality": "osm_square_cair_municipality_inside",
    "osm_175912098_CairInstitute": "osm_square_cair_institute_inside",
    "osm_301761698_Nikob": "osm_square_nikob_inside",
    "osm_674127523_Promo": "osm_square_promo_inside",
    "osm_140100510_Nais": "osm_square_nais_inside",
    "osm_34321766_UkimRectorate": "osm_square_ukim_rectorate_inside",
    "osm_34321708_UkimLaw": "osm_square_ukim_law_inside",
    "osm_34321726_UkimEconomics": "osm_square_ukim_economics_inside",
    "osm_34321749_UkimPhilosophy": "osm_square_ukim_philosophy_inside",
    "osm_674126653_DomusKV": "osm_square_domuskv_inside",
    "osm_374748420_PrimaKV": "osm_square_primakv_inside",
    "osm_674126651_Denicija": "osm_square_denicija_inside",
    "osm_674126648_Vezilka": "osm_square_vezilka_inside",
    "osm_844278429_TinexKV": "osm_square_tinexkv_inside",
    "osm_223381752_KitGoKV": "osm_square_kitgokv_inside",
    "osm_120656727_DMKV": "osm_square_dmkv_inside",
    "osm_228748573_PeroElectro": "osm_square_peroelectro_inside",
}


class Hall(gtchall.Hall):
    def __init__(self, plan):
        self.floors, self.ceilings = plan["floors"], plan["ceilings"]
        self.rooms, self.voids = plan["rooms"], plan["voids"]
        self.shops = plan["shops"]
        self.light = None
        if "lighting" in plan:
            x, z, c, s, boxes = plan["lighting"]
            pitch = self.floors[1]-self.floors[0] if len(self.floors) > 1 else 0.
            self.grid = [x, z, pitch, self.floors[0]]
            if "stripOrigin" in plan and len(self.floors) == 1:
                # A negative pitch describes one shop floor with longitudinal strip lights.
                self.grid = [*plan["stripOrigin"], self.floors[0]-self.ceilings[0], self.floors[0]]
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
        # Hall footprints are immutable after the installed interiors load.
        self.cells = {}
        for hall in ([gtc] if gtc.enabled else []) + list(halls):
            x0,x1,z0,z1 = hall.box
            for i in range(math.floor(x0/64),math.floor(x1/64)+1):
                for j in range(math.floor(z0/64),math.floor(z1/64)+1):
                    self.cells.setdefault((i,j),[]).append(hall)
        self.counters = {}
        for hall in halls:
            if hall.shops:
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
        for hall in self.cells.get((math.floor(x/64),math.floor(z/64)),()):
            if hall.in_hall(x,z):
                return True
        return False

    def update(self, sim, dt):
        import gl3d
        self.gtc.update(sim, dt)
        # Share the shader mask between sites, prioritising the closest footprint.
        x, z = sim.focus()[:2]
        grid = getattr(self.gtc, "grid", (0., 0., 0., 0.))
        nearest = 80.**2
        light = self.gtc_light
        for hall in self.halls:
            hall.update(sim, dt)
            a, b, c, d = hall.box
            dist = max(a-x, 0., x-b)**2 + max(c-z, 0., z-d)**2
            if hall.light and dist < nearest:
                nearest = dist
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
    # Keep doors, merchandise and separate staircase meshes at the shell's tier
    # throughout the visit, even when their own bounds are several shops away.
    groups = {}
    if getattr(gtc, "walk_in", False) and hasattr(gtc, "box"):
        groups["osm_square_gtc_"] = ("osm_28212881_GTC", gtc)
    for i, (b, *_) in world.ultra_roofs.items():
        if not world.gates.get(i) or b not in sources:
            continue
        interior = interiors.get(SITES.get(sources[b].stem))
        if interior is not None:
            with interior.with_name("manifest.json").open(encoding="utf-8") as file:
                plan = json.load(file)[0]["hall"]
            gtchall.add_dining(world, interior.stem, plan)
            halls.append(Hall(plan))
            groups[interior.stem.removesuffix("inside")] = (sources[b].stem, halls[-1])
            # Individual platforms keep adjacent risers separate in narrow stairs.
            for tread in plan.get("treads", ()):
                x, z = tread[:2]
                platform = (0, *tread, tread[-1])
                for i in range(int((x - 1.3) // 8), int((x + 1.3) // 8) + 1):
                    for j in range(int((z - 1.3) // 8), int((z + 1.3) // 8) + 1):
                        world.pg2.setdefault((i, j), []).append(platform)
    bounds = {}
    for prefix, (shell, hall) in groups.items():
        a, b, c, d = hall.box
        box = (a, hall.floors[0], c), (b, hall.ceilings[-1], d)
        for key, file in sources.items():
            if file.stem == shell or file.stem.startswith(prefix):
                bounds[key] = box
    world._ultra.walkable_bounds = bounds
    return Malls(gtc, halls, pois) if halls else gtc
