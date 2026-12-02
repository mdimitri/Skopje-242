"""Night look: a blue multiply tint over the 3D scene plus additive light pools (street lamps, headlights,
tail lights, emergency light bars, burning wrecks).  Screen-space, drawn after the 3D pass and before the HUD."""
import math
import time

import pyray as rl

import carmesh
import clock
import vehicles
import gl3d
import carbody
from lightmap import LightMap

V3 = rl.Vector3
CELL = 60.0
OG = 16.0


def _col(r, g, b, a):
    return rl.Color(int(r), int(g), int(b), int(max(0, min(255, a))))


FAR_LIGHT2 = 45.0 ** 2                                       # beyond this distance from the view centre a car gets two glows instead of beams and four glows
NEON_OUT, NEON_WIDTH = 0.05, 1.0                              # m: underglow strip centre beyond the doors, and its width
LIGHT_CARS = 110                                              # most cars that get headlight beams and glows in one frame


class Night:
    def __init__(self, world):
        self.cells = {}
        self.w = world
        self.detail = 2
        for lamp in getattr(world, "lamps", ()):
            x, y = lamp[:2]
            base = lamp[2] if len(lamp) > 2 else None
            self.cells.setdefault((int(x // CELL), int(y // CELL)), []).append((x, y, base))
        self.og = {}                                   # building walls with their roof height, for hiding glows behind buildings
        for b in getattr(world, "buildings", ()):
            ring = b["ring"]
            cx_, cy_ = ring[0]
            top = world.th(cx_, cy_) + b.get("h", 8.0)
            for i in range(len(ring)):
                (ax, ay), (bx, by) = ring[i], ring[(i + 1) % len(ring)]
                for gx in range(int(min(ax, bx) // OG), int(max(ax, bx) // OG) + 1):
                    for gy in range(int(min(ay, by) // OG), int(max(ay, by) // OG) + 1):
                        self.og.setdefault((gx, gy), []).append((ax, ay, bx, by, top))
        self.vis, self.vis_cam = {}, None
        self.street = 0.0
        self.occ = []
        self.st = None                                 # the Streamer (set by main): its meshes are redrawn with the light shader
        self.lm = None                                 # the light map (lightmap.py), made on first use
        self.active = False                            # prepare() queued lights for this frame
        self.lamp_r = {}
        self.lamp_height = {}

    def _seen(self, cam, x, z, y):
        """False when a building wall stands between the camera and the point (x, height y, z)."""
        p = cam.position
        px, py, pz = p.x, p.y, p.z
        key = (round(px), round(py), round(pz))          # 1 m steps: a moving camera reuses the answers for a few frames
        if key != self.vis_cam:
            self.vis, self.vis_cam = {}, key
        k = (round(x, 1), round(z, 1), round(y, 1))
        r = self.vis.get(k)
        if r is not None:
            return r
        dx, dz, dy = x - px, z - pz, y - py
        n = max(1, int(math.hypot(dx, dz) / (OG * 0.5)))
        cells = {(int((px + dx * i / n) // OG), int((pz + dz * i / n) // OG)) for i in range(n + 1)}
        r = True
        for c in cells:
            for ax, ay, bx, by, top in self.og.get(c, ()):
                ex, ey = bx - ax, by - ay
                den = dx * ey - dz * ex
                if abs(den) < 1e-9:
                    continue
                t = ((ax - px) * ey - (ay - pz) * ex) / den       # along camera -> light
                if not 0.0 < t < 0.97:
                    continue
                u = ((ax - px) * dz - (ay - pz) * dx) / den        # along the wall
                if 0.0 <= u <= 1.0 and py + dy * t < top:
                    r = False
                    break
            if not r:
                break
        if r:                                      # vehicles near the camera hide lights too (not the one the light belongs to)
            l2 = dx * dx + dz * dz or 1e-9
            for ox, oz, orad, top in self.occ:
                if (x - ox) ** 2 + (z - oz) ** 2 < (orad * 2.6) ** 2:
                    continue
                t = ((ox - px) * dx + (oz - pz) * dz) / l2
                if 0.0 < t < 0.97 and (px + dx * t - ox) ** 2 + (pz + dz * t - oz) ** 2 < orad * orad and py + dy * t < top:
                    r = False
                    break
        self.vis[k] = r
        return r

    def _glow(self, cam, x, z, y, rad_px, col, a):
        gy = y + self.w.ground_y(x, z)
        if self.street:
            p, q = cam.position, cam.target
            if (x - p.x) * (q.x - p.x) + (gy - p.y) * (q.y - p.y) + (z - p.z) * (q.z - p.z) <= 0:
                return                                         # behind the camera
            rad_px *= self.street / max(2.0, math.sqrt((x - p.x) ** 2 + (gy - p.y) ** 2 + (z - p.z) ** 2))
            if rad_px < 0.5:
                return                                         # far away: smaller than a pixel
        sp = rl.get_world_to_screen(V3(x, gy, z), cam)
        if not (-rad_px < sp.x < rl.get_screen_width() + rad_px and -rad_px < sp.y < rl.get_screen_height() + rad_px):
            return                                             # off screen: no need for the (costly) wall test
        if self._seen(cam, x, z, gy):
            rl.draw_circle_gradient(rl.Vector2(sp.x, sp.y), rad_px, _col(col[0], col[1], col[2], a), _col(0, 0, 0, 0))

    def draw(self, cam, rect, ppm, sim, dark, t, sw, sh, street=False):
        cp = cam.position
        self.occ = [(c.x, c.y, vehicles.DIMS[c.kind][1] / 2, self.w.ground_y(c.x, c.y) + vehicles.DIMS[c.kind][4])
                    for c in list(sim.traffic.cars) + [b for b in sim.bodies if b.alive and not b.exploded]
                    if (c.x - cp.x) ** 2 + (c.y - cp.z) ** 2 < 3600.0]
        self.nf = getattr(self, "nf", 0) + 1
        if self.nf % 4 == 0:
            self.vis_cam = None                    # vehicles move: redo the visibility every 4th frame even if the camera stands
        self.street = (sh / 2) / math.tan(math.radians(cam.fovy) / 2) / ppm if street else 0.0   # street view: glows shrink with distance
        emerg = []
        for c in sim.traffic.cars:
            if c.kind in clock.EMERGENCY and rect[0] < c.x < rect[2] and rect[1] < c.y < rect[3]:
                emerg.append((c.x, c.y, c.h, c.v > 3, c.kind))
        for b in sim.bodies:
            if b.kind in clock.EMERGENCY and rect[0] < b.x < rect[2] and rect[1] < b.y < rect[3] and b.alive:
                emerg.append((b.x, b.y, b.h, bool(getattr(b, "siren", False) or getattr(b, "service", False)) or (b.player_car and b.speed > 3), b.kind))
        if dark > 0.02:
            tint = _col(255 - dark * 175, 255 - dark * 160, 255 - dark * 100, 255)      # never darker than ~30% / 37% / 61%: a baseline ambient light everywhere
            rl.begin_blend_mode(rl.BLEND_MULTIPLIED)
            rl.draw_rectangle(0, 0, sw, sh, tint)
            rl.end_blend_mode()
        rl.begin_blend_mode(rl.BLEND_ADDITIVE)
        if dark > 0.02:
            for p in (sim.peds.list if self.detail >= 1 else ()):         # NPC cyclists / mopeds / scooters: one lamp, one tail light
                if p.mode == "walk" and p.arch in vehicles.JACK_KIND and self._vis(cam, rect, p.x, p.y):
                    self._lights(cam, p.x, p.y, p.h, vehicles.JACK_KIND[p.arch], ppm, dark, False)
            seen_ = [c for c in (sim.traffic.cars if self.detail >= 1 else ()) if self._vis(cam, rect, c.x, c.y)]
            if len(seen_) > LIGHT_CARS:                        # a crowd: lamps and beams only for the nearest ones (the rest are specks)
                tx_, tz_ = cam.target.x, cam.target.z
                seen_.sort(key=lambda c: (c.x - tx_) ** 2 + (c.y - tz_) ** 2)
                del seen_[LIGHT_CARS:]
            tx_, tz_ = cam.target.x, cam.target.z
            for c in seen_:
                self._lights(cam, c.x, c.y, c.h, c.kind, ppm, dark, c.braking, c.trh, (c.x - tx_) ** 2 + (c.y - tz_) ** 2 > FAR_LIGHT2,
                             c.v < -0.2)
            for b in sim.bodies:
                if self._vis(cam, rect, b.x, b.y) and b.alive and not b.empty and not b.exploded:
                    reversing = b.vx * math.cos(b.h) + b.vy * math.sin(b.h) < -0.4
                    self._lights(cam, b.x, b.y, b.h, b.kind, ppm, dark, b.braking, b.trh, reversing=reversing)
        lights = getattr(sim, "lights", None)
        if lights is not None:                                       # traffic lights glow like tail lights: faint by day, bright at night
            col = ((60, 255, 110), (255, 205, 40), (255, 40, 30))
            for lx, lz, ly, st in lights.lit(rect):
                self._glow(cam, lx, lz, ly, (1.3 + 2.0 * dark) * ppm, col[st], 105 + 115 * dark)
                if dark > 0.3:
                    self._glow(cam, lx, lz, ly, 0.8 * ppm, (255, 255, 255), 90 * dark)
        for b in sim.bodies:
            if b.health <= 0 and not b.out and rect[0] < b.x < rect[2] and rect[1] < b.y < rect[3]:
                fl = 0.75 + 0.25 * math.sin(t * 17 + b.x)
                self._glow(cam, b.x, b.y, 1.2, 7 * ppm * fl, (255, 140, 40), 170 * max(0.35, dark))
        for x, y, h, on, kind in emerg:
            if not on:
                continue
            ph = int(t * 6.0) & 1
            L, _, _, belt, roof = gl3d.visual_dims(kind)
            if vehicles.STYLE[kind] == "truck":
                hl = L / 2 - min(2.85, 0.40 * L) / 2
            else:
                layout = carbody.layout(vehicles.IDS[kind], L)
                hl = layout["cx"] + (layout["cl"] * 0.35 if vehicles.EXTRA[kind] == "ambulance" else 0.0)
            windshield_x = windshield_y = None
            if vehicles.EXTRA[kind] in ("police", "marica"):
                profile = carbody.spec(vehicles.IDS[kind], L)
                windshield_x = L * 0.5 - profile["fc"] * L + 0.035
                windshield_y = belt + profile["dc"] + 0.095
            top = roof + 0.14
            ca, sa = math.cos(h), math.sin(h)
            a = 235 * max(0.55, dark)
            for side, col in ((-1, (40, 80, 255) if vehicles.EXTRA[kind] == "ambulance" else (255, 30, 30)), (1, (40, 80, 255))):
                lit = (ph == 0) == (side < 0)
                if lit:
                    px, py = x + ca * hl - sa * 0.3 * side, y + sa * hl + ca * 0.3 * side
                    self._glow(cam, px, py, top, 6.5 * ppm, col, a)
                    self._glow(cam, px, py, top, 2.2 * ppm, (255, 255, 255), a * 0.6)
                    if windshield_x is not None:
                        px = x + ca * windshield_x - sa * 0.27 * side
                        py = y + sa * windshield_x + ca * 0.27 * side
                        self._glow(cam, px, py, windshield_y, 4.0 * ppm, col, a)
                        self._glow(cam, px, py, windshield_y, 1.5 * ppm, (255, 255, 255), a * 0.6)
        crews = getattr(sim, "crews", None)
        if crews is not None and crews.convoys and dark > 0.02:        # work lights, beacons, flashing arrow board, cones, vests
            for x, y, h, r, col, a in crews.night_items(rect)[1]:
                self._glow(cam, x, y, h, r * ppm, col, a * min(1.0, dark * 1.4))
        rl.end_blend_mode()
        if self.active and dark > 0.02:
            self.lm.overlay(cam, dark)                             # the light map laid over the ground, then lamp bulbs
            self.lm.windows(cam, dark)                             # some windows glow

    def _vis(self, cam, rect, x, y):
        """Is (x, y) worth a glow: in the visible rect (top-down) or within 90 m of the camera (street view)."""
        if self.street:
            return (x - cam.position.x) ** 2 + (y - cam.position.z) ** 2 < 8100.0
        return rect[0] < x < rect[2] and rect[1] < y < rect[3]

    def _lamp_r(self, x, y):
        """Reach of a street lamp: 22 m, up to 34 m beside boulevards (wide roads), looked up once per lamp."""
        k = (x, y)
        r = self.lamp_r.get(k)
        if r is None:
            sg, w = self.w.sg, self.w
            wmax = max((w.edges[i]["w"] for cx in (int((x - 12) // sg), int((x + 12) // sg)) for cy in (int((y - 12) // sg), int((y + 12) // sg))
                        for i in w.drive_cells.get((cx, cy), ())), default=7.0)
            r = self.lamp_r[k] = min(34.0, 22.0 + 1.5 * max(0.0, wmax - 8.0))
        return r

    def prepare(self, cam, rect, ppm, sim, dark, sh, street=False):
        """Before the frame is drawn (it renders a texture, which is not allowed inside the scene target): queue the lamps and
        vehicle lights and paint the light map."""
        self.street = (sh / 2) / math.tan(math.radians(cam.fovy) / 2) / ppm if street else 0.0
        self.active = False
        if dark <= 0.02 or self.st is None:
            return
        if self.lm is None:
            self.lm = LightMap(self.w, self.st)
        lm = self.lm
        lm.begin(cam, rect, street)
        for cx in range(int((lm.cx - lm.span / 2) // CELL) - 1, int((lm.cx + lm.span / 2) // CELL) + 2):
            for cy in range(int((lm.cz - lm.span / 2) // CELL) - 1, int((lm.cz + lm.span / 2) // CELL) + 2):
                for x, y, base in self.cells.get((cx, cy), ()):
                    if lm.inside(x, y, 30.0):
                        lm.pool(x, y, self._lamp_r(x, y), (255, 205, 120), 0.55)
                        key = x, y
                        height = self.lamp_height.get(key)
                        if height is None:
                            ground = base if base is not None else self.w.ground_y(x, y)
                            height = self.lamp_height[key] = ground + 4.6
                        lm.bulb(x, height, y, (255, 215, 140))
        if self.detail >= 1:
            for p in sim.peds.list:
                if p.mode == "walk" and p.arch in vehicles.JACK_KIND and lm.inside(p.x, p.y, 10.0):
                    self._vehicle(p.x, p.y, p.h, vehicles.JACK_KIND[p.arch], False)
            for c in sim.traffic.cars:
                if lm.inside(c.x, c.y, 10.0):
                    self._vehicle(c.x, c.y, c.h, c.kind, c.braking, c.trh, c.color if dark > vehicles.NIGHT else None,
                                  c.v < -0.2)
        for b in sim.bodies:
            if b.alive and not b.exploded and lm.inside(b.x, b.y, 10.0):
                neon_ = b.color if dark > vehicles.NIGHT else None
                if not b.empty:
                    reversing = b.vx * math.cos(b.h) + b.vy * math.sin(b.h) < -0.4
                    self._vehicle(b.x, b.y, b.h, b.kind, b.braking, b.trh, neon_, reversing)
                elif neon_ is not None:                          # a parked striped car keeps its underglow on
                    self._underglow(b.x, b.y, b.h, b.kind, neon_)
        crews = getattr(sim, "crews", None)
        if crews is not None and crews.convoys:
            for x, y, r, col, k in crews.night_items(rect)[0]:
                if lm.inside(x, y, r):
                    lm.pool(x, y, r, col, k)
        lm.render()
        self.active = True

    @staticmethod
    def _tail(x, y, h, kind, rear_heading):
        length = vehicles.HALF_L[kind]
        if kind in vehicles.RIGS:
            rig = vehicles.RIGS[kind]
            rear = rear_heading if rear_heading is not None else h
            x += math.cos(h) * rig.hitch
            y += math.sin(h) * rig.hitch
            h = rear
            length = rig.length
        elif kind == vehicles.ARTIC_BUS and rear_heading is not None:
            x += math.cos(h) * vehicles.ARTIC_HINGE
            y += math.sin(h) * vehicles.ARTIC_HINGE
            h = rear_heading
            length = (vehicles.ARTIC_LENGTH + vehicles.ARTIC_HINGE) / 2.0
        return x - math.cos(h) * length, y - math.sin(h) * length, math.cos(h), math.sin(h)

    def _underglow(self, x, y, h, kind, color):
        """The neon pooled on the road under a striped car (nothing for any other vehicle)."""
        neon = vehicles.underglow(kind, color, time.monotonic())
        if neon:
            L, W = vehicles.DIMS[kind][0] / 2, vehicles.DIMS[kind][1] / 2
            ca, sa = math.cos(h), math.sin(h)
            door_front, door_len = vehicles.door_geom(kind)
            door_mid = door_front - door_len * 0.5
            length = min(L * 0.82, max(2.2, door_len * 1.6))
            center_x = x + ca * door_mid
            center_y = y + sa * door_mid
            out = W + NEON_OUT
            if carmesh.has(vehicles.IDS[kind]):
                skin = carmesh.door_skin(vehicles.IDS[kind])
                if skin is not None:
                    out = -skin[1] + NEON_OUT
            for s in (-1, 1):
                sx = center_x - sa * s * out
                sy = center_y + ca * s * out
                self.lm.spot(sx, sy, h, length, NEON_WIDTH, neon, 0.875)
                self.lm.spot(sx, sy, h, length, NEON_WIDTH * 1.6, neon, 0.3745)

    def _vehicle(self, x, y, h, kind, braking, rear_heading=None, neon_color=None, reversing=False):
        """Headlight beams and tail light pools of one vehicle into the light map; neon_color (the car's colour number, after
        dark only) adds the underglow of a striped car."""
        lm = self.lm
        ca, sa = math.cos(h), math.sin(h)
        L, W = vehicles.DIMS[kind][0] / 2, vehicles.DIMS[kind][1] / 2
        if neon_color is not None:
            self._underglow(x, y, h, kind, neon_color)
        if kind == vehicles.HELI:
            tx, ty, _rc, _rs = self._tail(x, y, h, kind, rear_heading)
            lm.pool(tx, ty, 3.2, (255, 30, 20), 0.7 if braking else 0.3)
            if reversing:
                lm.pool(tx, ty, 2.4, (245, 248, 255), 0.62)
            return
        if kind in vehicles.BIKES:
            lm.pool(x - ca * L * 0.9, y - sa * L * 0.9, 2.5, (255, 30, 20), 0.7 if braking else 0.3)
            return
        tx, ty, rc, rs = self._tail(x, y, h, kind, rear_heading)
        tail_z = vehicles.RIGS[kind].lamp[2] if kind in vehicles.RIGS else W * 0.7
        for s in (-1, 1):
            lx, ly = tx - rs * s * tail_z, ty + rc * s * tail_z
            lm.pool(lx, ly, 3.2, (255, 30, 20), 0.7 if braking else 0.3)
            if reversing:
                lm.pool(lx, ly, 2.4, (245, 248, 255), 0.62)

    def _beam(self, cam, x, y, ca, sa, a, length=13.0, spread=0.3):
        """A headlight beam: exactly one soft triangle from the lamp forward, even if its glow is occluded."""
        p, q = cam.position, cam.target
        L = math.sqrt((q.x - p.x) ** 2 + (q.y - p.y) ** 2 + (q.z - p.z) ** 2)
        def scr(d, side):
            w_ = d * spread * side
            px, py = x + ca * d - sa * w_, y + sa * d + ca * w_
            gy = self.w.ground_y(px, py) + 0.15
            if (px - p.x) * (q.x - p.x) + (gy - p.y) * (q.y - p.y) + (py - p.z) * (q.z - p.z) <= 1.5 * L:
                return None                                   # behind / right at the camera: it would project mirrored and screen-sized
            return rl.get_world_to_screen(V3(px, gy, py), cam)
        p0, p1, p2 = scr(0.2, 0), scr(length, -1), scr(length, 1)
        if p0 is None or p1 is None or p2 is None:
            return
        if (p1.x - p0.x) * (p2.y - p0.y) - (p1.y - p0.y) * (p2.x - p0.x) > 0:   # raylib needs counter-clockwise
            p1, p2 = p2, p1
        # vertex colours: full at the lamp, fading to nothing at the far edge
        rl.rl_set_texture(0)
        rl.rl_begin(rl.RL_TRIANGLES)
        rl.rl_color4ub(255, 238, 190, int(min(255, a * 0.4)))
        rl.rl_vertex2f(p0.x, p0.y)
        rl.rl_color4ub(255, 238, 190, 0)
        rl.rl_vertex2f(p1.x, p1.y)
        rl.rl_vertex2f(p2.x, p2.y)
        rl.rl_end()

    def _lights(self, cam, x, y, h, kind, ppm, dark, braking, rear_heading=None, far=False, reversing=False):
        ca, sa = math.cos(h), math.sin(h)
        L, W = vehicles.DIMS[kind][0] / 2, vehicles.DIMS[kind][1] / 2
        a = 150 * dark
        lamp_y = max(0.45, vehicles.DIMS[kind][3] - 0.3)            # headlight height (belt line), not one fixed value
        name = vehicles.IDS[kind]
        head_y, head_z, tail_y, tail_z = carmesh.lamps(name) if carmesh.has(name) else (None,) * 4
        head_y, head_z = head_y or lamp_y, head_z or W * 0.7        # where the model carries its lamps
        tail_y, tail_z = tail_y or lamp_y, tail_z or W * 0.7
        if kind in vehicles.RIGS:
            tail_y, tail_z = vehicles.RIGS[kind].lamp[1:3]
        if kind in vehicles.BIKES:                                  # two-wheelers: a single lamp and tail light on the centre line
            lamp_y = 0.95 if vehicles.EXTRA[kind] != "kick" else 0.9
            hx, hy = x + ca * L * 0.8, y + sa * L * 0.8
            self._beam(cam, hx, hy, ca, sa, a, 10.0, 0.25)
            self._glow(cam, hx, hy, lamp_y, 0.8 * ppm, (255, 250, 230), a * 1.4)
            tx, ty = x - ca * L * 0.9, y - sa * L * 0.9
            self._glow(cam, tx, ty, 0.6, (1.8 if braking else 1.0) * ppm, (255, 20, 20), a * (1.6 if braking else 0.7))
            return
        tx, ty, rc, rs = self._tail(x, y, h, kind, rear_heading)
        if kind == vehicles.HELI:
            self._glow(cam, tx, ty, tail_y, 2.2 * ppm, (255, 20, 20), a * (1.6 if braking else 0.7))
            return
        if far:                                                     # a speck from here: one wide beam, one head glow and one tail glow
            self._beam(cam, x + ca * L, y + sa * L, ca, sa, a, 13.0, 0.42)
            self._glow(cam, x + ca * L, y + sa * L, head_y, 1.5 * ppm, (255, 250, 230), a * 1.4)
            self._glow(cam, tx, ty, tail_y, (3.2 if braking else 1.9) * ppm, (255, 20, 20), a * (1.6 if braking else 0.7))
            if reversing:
                self._glow(cam, tx, ty, tail_y, 1.2 * ppm, (245, 248, 255), a * 1.1)
            return
        for s in (-1, 1):
            hx, hy = x + ca * L - sa * s * head_z, y + sa * L + ca * s * head_z
            self._beam(cam, hx, hy, ca, sa, a)
            self._glow(cam, hx, hy, head_y, 0.9 * ppm, (255, 250, 230), a * 1.4)
            self._glow(cam, tx - rs * s * tail_z, ty + rc * s * tail_z, tail_y,
                       (2.2 if braking else 1.2) * ppm, (255, 20, 20), a * (1.6 if braking else 0.7))
            if reversing:
                self._glow(cam, tx - rs * s * tail_z, ty + rc * s * tail_z, tail_y,
                           0.8 * ppm, (245, 248, 255), a * 1.1)
