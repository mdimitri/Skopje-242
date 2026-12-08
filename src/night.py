"""Night look: a blue multiply tint over the 3D scene plus additive light pools (street lamps, headlights,
tail lights, emergency light bars, burning wrecks).  Screen-space, drawn after the 3D pass and before the HUD."""
import math
import time

import numpy as np
import pyray as rl
import raylib as RL

import carmesh
import clock
import fx
import vehicles
import gl3d
import carbody
from lightmap import LightMap

V3 = rl.Vector3
CELL = 60.0
OG = 16.0


def _col(r, g, b, a):
    return rl.Color(int(r), int(g), int(b), int(max(0, min(255, a))))


FAR_LIGHT2 = 32.0 ** 2                                       # beyond this distance from the view centre a car gets two glows instead of beams and four glows
NEON_OUT, NEON_WIDTH = 0.05, 1.0                              # m: underglow strip centre beyond the doors, and its width
BEAM_RAYS = 6                                                 # rays across a headlight beam, each clipped by building walls
LIGHT_CARS = 44                                               # most cars that get headlight beams and glows in one frame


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
        self.own = None                  # the car whose cabin the camera is in: its own lamps are below the driver's eyes, so no glow/beams
        self.occ = []
        self.st = None                                 # the Streamer (set by main): its meshes are redrawn with the light shader
        self.lm = None                                 # the light map (lightmap.py), made on first use
        self.active = False                            # prepare() queued lights for this frame
        self.lamp_r = {}
        self.lamp_height = {}

    def _seen(self, cam, x, z, y):
        """False when a building wall stands between the camera and the point (x, height y, z)."""
        px, py, pz = self._cp
        key = (int(px) >> 1, int(py) >> 1, int(pz) >> 1)   # 2 m steps: a moving camera reuses visibility for several frames
        if key != self.vis_cam:
            self.vis, self.vis_cam = {}, key
        k = (int(x * 2.0), int(z * 2.0), int(y * 2.0))
        r = self.vis.get(k)
        if r is not None:
            return r
        dx, dz, dy = x - px, z - pz, y - py
        dist = math.hypot(dx, dz)
        n = int(dist * (2.0 / OG)) + 1
        inv_n = 1.0 / n
        inv_og = 1.0 / OG
        og_get = self.og.get
        r = True
        last_c = None
        for i in range(n + 1):
            t_i = i * inv_n
            gx = (px + dx * t_i) * inv_og
            gz = (pz + dz * t_i) * inv_og
            c = (int(gx) if gx >= 0.0 else math.floor(gx), int(gz) if gz >= 0.0 else math.floor(gz))
            if c == last_c:
                continue
            last_c = c
            walls = og_get(c)
            if not walls:
                continue
            for ax, ay, bx, by, top in walls:
                ex, ey = bx - ax, by - ay
                den = dx * ey - dz * ex
                if -1e-9 < den < 1e-9:
                    continue
                inv_d = 1.0 / den
                t = ((ax - px) * ey - (ay - pz) * ex) * inv_d       # along camera -> light
                if not 0.0 < t < 0.97:
                    continue
                u = ((ax - px) * dz - (ay - pz) * dx) * inv_d       # along the wall
                if 0.0 <= u <= 1.0 and py + dy * t < top:
                    r = False
                    break
            if not r:
                break
        if r and self.occ:                         # vehicles near the camera hide lights too (not the one the light belongs to)
            l2 = dx * dx + dz * dz or 1e-9
            inv_l2 = 1.0 / l2
            for ox, oz, orad, orad2, skip2, top in self.occ:
                if (x - ox) ** 2 + (z - oz) ** 2 < skip2:
                    continue
                t = ((ox - px) * dx + (oz - pz) * dz) * inv_l2
                if 0.0 < t < 0.97 and (px + dx * t - ox) ** 2 + (pz + dz * t - oz) ** 2 < orad2 and py + dy * t < top:
                    r = False
                    break
        self.vis[k] = r
        return r

    def _proj(self, x, gy, z):
        """Fast inline world-to-screen projection using the frame's cached camera basis -> (sx, sy, zc) or None if behind."""
        px, py, pz, fx_, fy_, fz_, rx, ry, rz, ux, uy, uz, fpx, hsw, hsh = self._cam_basis
        dx, dy, dz = x - px, gy - py, z - pz
        zc = dx * fx_ + dy * fy_ + dz * fz_
        if zc <= 0.1:
            return None
        inv_z = fpx / zc
        sx = hsw + (dx * rx + dy * ry + dz * rz) * inv_z
        sy = hsh - (dx * ux + dy * uy + dz * uz) * inv_z
        return sx, sy, zc

    def _glow(self, cam, x, z, y, rad_px, col, a, base_gy=None, skip_seen=False):
        gy = y + (base_gy if base_gy is not None else self.w.ground_y(x, z))
        pr = self._proj(x, gy, z)
        if pr is None:
            return
        sx, sy, zc = pr
        if self.street:
            px, py, pz = self._cp
            d = math.sqrt((x - px) ** 2 + (gy - py) ** 2 + (z - pz) ** 2)
            rad_px *= self.street / (d if d > 2.0 else 2.0)
            if rad_px < 0.7:
                return                                         # far away: smaller than a pixel
        sw, sh = self._sw, self._sh
        if not (-rad_px < sx < sw + rad_px and -rad_px < sy < sh + rad_px):
            return                                             # off screen: no need for the (costly) wall test
        if skip_seen or self._seen(cam, x, z, gy):
            ai = int(a)
            if ai > 255:
                ai = 255
            elif ai <= 0:
                return
            self._glow_q.append((sx, sy, rad_px, col[0], col[1], col[2], ai))

    _GLOW_TEX = None

    @classmethod
    def _glow_tex_id(cls):
        """64x64 linear radial gradient texture matching rl.draw_circle_gradient falloff exactly."""
        if cls._GLOW_TEX is None:
            img = rl.gen_image_gradient_radial(64, 64, 0.0, rl.WHITE, rl.BLANK)
            tex = rl.load_texture_from_image(img)
            rl.unload_image(img)
            rl.set_texture_filter(tex, rl.TEXTURE_FILTER_BILINEAR)
            cls._GLOW_TEX = tex
        return cls._GLOW_TEX.id

    def _flush_glows(self):
        if not self._glow_q:
            return
        RL.rlSetTexture(self._glow_tex_id())
        RL.rlBegin(RL.RL_QUADS)
        c4 = RL.rlColor4ub
        tc = RL.rlTexCoord2f
        v2 = RL.rlVertex2f
        for sx, sy, r, cr, cg, cb, ca in self._glow_q:
            c4(cr, cg, cb, ca)
            x0, x1, y0, y1 = sx - r, sx + r, sy - r, sy + r
            tc(0.0, 0.0); v2(x0, y0)
            tc(0.0, 1.0); v2(x0, y1)
            tc(1.0, 1.0); v2(x1, y1)
            tc(1.0, 0.0); v2(x1, y0)
        RL.rlEnd()
        RL.rlSetTexture(0)
        self._glow_q.clear()

    def _flush_beams(self):
        if not self._beam_q:
            return
        RL.rlSetTexture(0)
        RL.rlBegin(RL.RL_TRIANGLES)
        c4 = RL.rlColor4ub
        v2 = RL.rlVertex2f
        for x0, y0, x1, y1, x2, y2, a0, f1, f2 in self._beam_q:
            c4(255, 238, 190, a0)
            v2(x0, y0)
            c4(255, 238, 190, int(a0 * 0.35 * (1.0 - f1)) if f1 < 1.0 else 0)   # a ray stopped by a wall ends lit, then falls off
            v2(x1, y1)
            c4(255, 238, 190, int(a0 * 0.35 * (1.0 - f2)) if f2 < 1.0 else 0)
            v2(x2, y2)
        RL.rlEnd()
        self._beam_q.clear()

    def draw(self, cam, rect, ppm, sim, dark, t, sw, sh, street=False, frustum=None):
        p, q, up = cam.position, cam.target, cam.up
        px, py, pz = p.x, p.y, p.z
        self._cp = (px, py, pz)
        self._sw, self._sh = sw, sh
        fx_, fy_, fz_ = q.x - px, q.y - py, q.z - pz
        fl = math.sqrt(fx_ * fx_ + fy_ * fy_ + fz_ * fz_) or 1.0
        fx_, fy_, fz_ = fx_ / fl, fy_ / fl, fz_ / fl
        rx = fy_ * up.z - fz_ * up.y
        ry = fz_ * up.x - fx_ * up.z
        rz = fx_ * up.y - fy_ * up.x
        rn = math.sqrt(rx * rx + ry * ry + rz * rz) or 1.0
        rx, ry, rz = rx / rn, ry / rn, rz / rn
        ux = ry * fz_ - rz * fy_
        uy = rz * fx_ - rx * fz_
        uz = rx * fy_ - ry * fx_
        fpx = (sh * 0.5) / math.tan(math.radians(cam.fovy) * 0.5)
        self._cam_basis = (px, py, pz, fx_, fy_, fz_, rx, ry, rz, ux, uy, uz, fpx, sw * 0.5, sh * 0.5)
        self._glow_q = []
        self._beam_q = []
        self.nf = getattr(self, "nf", 0) + 1
        if self.nf % 6 == 0:
            self.vis_cam = None                    # vehicles move: redo the visibility every 6th frame even if the camera stands
        self.street = fpx / ppm if street else 0.0   # street view: glows shrink with distance
        if dark > 0.02 or (self.nf & 3 == 0) or not hasattr(self, "_emerg_cache"):
            emerg = []
            for c in sim.traffic.cars:
                if c.kind in clock.EMERGENCY and rect[0] < c.x < rect[2] and rect[1] < c.y < rect[3]:
                    emerg.append((c.x, c.y, c.h, c.v > 3, c.kind, c.gz))
            for b in sim.bodies:
                if b.kind in clock.EMERGENCY and rect[0] < b.x < rect[2] and rect[1] < b.y < rect[3] and b.alive:
                    emerg.append((b.x, b.y, b.h, bool(getattr(b, "siren", False) or getattr(b, "service", False)) or (b.player_car and b.speed > 3), b.kind, b.az))
            self._emerg_cache = emerg
        else:
            emerg = self._emerg_cache
        occ = []
        if dark > 0.02 or emerg:
            dims = vehicles.DIMS
            for c in sim.traffic.cars:
                if (c.x - px) ** 2 + (c.y - pz) ** 2 < 3600.0:
                    orad = dims[c.kind][1] * 0.5
                    occ.append((c.x, c.y, orad, orad * orad, (orad * 2.6) ** 2, c.gz + dims[c.kind][4]))
            for b in sim.bodies:
                if b.alive and not b.exploded and (b.x - px) ** 2 + (b.y - pz) ** 2 < 3600.0:
                    orad = dims[b.kind][1] * 0.5
                    bg = b.az if b.az is not None else self.w.ground_y(b.x, b.y)
                    occ.append((b.x, b.y, orad, orad * orad, (orad * 2.6) ** 2, bg + dims[b.kind][4]))
        self.occ = occ
        import sunshadow
        hour_ = getattr(getattr(sim, "clock", None), "hour", 13.0)
        tr, tg, tb = sunshadow.sun_city_tint(hour_, dark)
        if dark > 0.02 or min(tr, tg, tb) < 0.992:
            tint = _col(tr * 255.0, tg * 255.0, tb * 255.0, 255)
            rl.begin_blend_mode(rl.BLEND_MULTIPLIED)
            rl.draw_rectangle(0, 0, sw, sh, tint)
            rl.end_blend_mode()
        if dark > 0.02:
            for p_ in (sim.peds.list if self.detail >= 1 else ()):         # NPC cyclists / mopeds / scooters: one lamp, one tail light
                if p_.mode == "walk" and p_.arch in vehicles.JACK_KIND and self._vis(cam, rect, p_.x, p_.y):
                    self._lights(cam, p_.x, p_.y, p_.h, vehicles.JACK_KIND[p_.arch], ppm, dark, False, base_gy=p_.gz)
            seen_ = [c for c in (sim.traffic.cars if self.detail >= 1 else ()) if self._vis(cam, rect, c.x, c.y)]
            if len(seen_) > LIGHT_CARS:                        # a crowd: lamps and beams only for the nearest ones (the rest are specks)
                tx_, tz_ = q.x, q.z
                seen_.sort(key=lambda c: (c.x - tx_) ** 2 + (c.y - tz_) ** 2)
                del seen_[LIGHT_CARS:]
            tx_, tz_ = q.x, q.z
            for c in seen_:
                self._lights(cam, c.x, c.y, c.h, c.kind, ppm, dark, c.braking, c.trh, (c.x - tx_) ** 2 + (c.y - tz_) ** 2 > FAR_LIGHT2,
                             c.v < -0.2, base_gy=c.gz)
            for b in sim.bodies:
                if b is not self.own and self._vis(cam, rect, b.x, b.y) and b.alive and not b.empty and not b.exploded:
                    reversing = b.vx * math.cos(b.h) + b.vy * math.sin(b.h) < -0.4
                    self._lights(cam, b.x, b.y, b.h, b.kind, ppm, dark, b.braking, b.trh, reversing=reversing,
                                 base_gy=b.az, headlights=vehicles.headlights(b, dark))
        elif sim.mode == "car" and sim.car is not None and getattr(sim.car, "headlights", None) is True:
            b = sim.car
            self._lights(cam, b.x, b.y, b.h, b.kind, ppm, 0.18, b.braking, b.trh, base_gy=b.az)
        lights = getattr(sim, "lights", None)
        if lights is not None:                                       # traffic lights glow like tail lights: faint by day, bright at night
            col = ((60, 255, 110), (255, 205, 40), (255, 40, 30))
            if street:
                tx_, tz_ = q.x, q.z
                sr_ = 130.0 if dark > 0.02 else 65.0
                lrect = (max(rect[0], tx_ - sr_), max(rect[1], tz_ - sr_),
                         min(rect[2], tx_ + sr_), min(rect[3], tz_ + sr_))
            else:
                lrect = rect
            for lx, lz, ly, st in lights.lit(lrect):
                self._glow(cam, lx, lz, ly, (1.3 + 2.0 * dark) * ppm, col[st], 105 + 115 * dark)
                if dark > 0.3:
                    self._glow(cam, lx, lz, ly, 0.8 * ppm, (255, 255, 255), 90 * dark)
        for b in sim.bodies:
            if b.health <= 0 and not b.out and rect[0] < b.x < rect[2] and rect[1] < b.y < rect[3]:
                fl_ = 0.75 + 0.25 * math.sin(t * 17 + b.x)
                self._glow(cam, b.x, b.y, 1.2, 7 * ppm * fl_, (255, 140, 40), 170 * max(0.35, dark), base_gy=b.az)
        for x, y, h, on, kind, bgy in emerg:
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
                    px_, py_ = x + ca * hl - sa * 0.3 * side, y + sa * hl + ca * 0.3 * side
                    self._glow(cam, px_, py_, top, 6.5 * ppm, col, a, base_gy=bgy)
                    self._glow(cam, px_, py_, top, 2.2 * ppm, (255, 255, 255), a * 0.6, base_gy=bgy)
                    if windshield_x is not None:
                        px_ = x + ca * windshield_x - sa * 0.27 * side
                        py_ = y + sa * windshield_x + ca * 0.27 * side
                        self._glow(cam, px_, py_, windshield_y, 4.0 * ppm, col, a, base_gy=bgy)
                        self._glow(cam, px_, py_, windshield_y, 1.5 * ppm, (255, 255, 255), a * 0.6, base_gy=bgy)
        crews = getattr(sim, "crews", None)
        if crews is not None and crews.convoys and dark > 0.02:        # work lights, beacons, flashing arrow board, cones, vests
            for x, y, h, r, col, a in crews.night_items(rect)[1]:
                self._glow(cam, x, y, h, r * ppm, col, a * min(1.0, dark * 1.4))
        if self._beam_q or self._glow_q:
            rl.begin_blend_mode(rl.BLEND_ADDITIVE)
            self._flush_beams()
            self._flush_glows()
            rl.end_blend_mode()
        if self.active and dark > 0.02:
            self.lm.overlay(cam, dark)                             # the light map laid over the ground, then lamp bulbs
            if dark > 0.12 and self.cells:
                self._lamp_shadows(cam, rect, sim, dark)           # nearest-lamp radial shadows cut into the street-lamp pools
            self.lm.windows(cam, dark, frustum)                    # some windows glow

    def _vis(self, cam, rect, x, y):
        """Is (x, y) worth a glow: in the visible rect (top-down) or ahead and within 80 m of the camera (street view)."""
        if self.street:
            px, _py, pz, fx_, _fy, fz_ = self._cam_basis[:6]
            dx, dz = x - px, y - pz
            return dx * dx + dz * dz < 6400.0 and dx * fx_ + dz * fz_ > -8.0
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
        if dark <= 0.02 or self.st is None:
            self.active = False
            return
        if self.lm is None:
            self.lm = LightMap(self.w, self.st)
        lm = self.lm
        # Refresh the ground light-pool FBO at 20 Hz when the camera barely moved: keeps the previous texture intact
        lp = getattr(self, "_lm_pos", None)
        self._lm_skip = (getattr(self, "_lm_skip", 0) + 1) % 3
        if self.active and self._lm_skip != 0 and lp is not None and (cam.target.x - lp[0]) ** 2 + (cam.target.z - lp[1]) ** 2 < 6.25:
            return
        self._lm_pos = (cam.target.x, cam.target.z)
        self.active = False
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
            if b is not self.own and b.alive and not b.exploded and lm.inside(b.x, b.y, 10.0):
                neon_ = b.color if dark > vehicles.NIGHT else None
                if not b.empty:
                    reversing = b.vx * math.cos(b.h) + b.vy * math.sin(b.h) < -0.4
                    self._vehicle(b.x, b.y, b.h, b.kind, b.braking, b.trh, neon_, reversing, vehicles.headlights(b, dark))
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
            length = vehicles.HALF_L[kind] + vehicles.ARTIC_HINGE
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
                self.lm.spot(sx, sy, h, length, NEON_WIDTH, neon, 0.7)
                self.lm.spot(sx, sy, h, length, NEON_WIDTH * 1.6, neon, 0.3745)

    def _vehicle(self, x, y, h, kind, braking, rear_heading=None, neon_color=None, reversing=False, headlights=True):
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
            if headlights or braking:
                lm.pool(lx, ly, 3.2, (255, 30, 20), 0.7 if braking else 0.3)
            if reversing:
                lm.pool(lx, ly, 2.4, (245, 248, 255), 0.62)

    def _clip(self, x, y, dx, dy, length, gy):
        """How far a beam ray from (x, y) along (dx, dy) travels before a building wall taller than the road stops it."""
        inv_og = 1.0 / OG
        og_get = self.og.get
        best = length
        n = int(length * inv_og * 2.0) + 2
        last_c = None
        for i in range(n + 1):
            d = length * i / n
            gx, gz = (x + dx * d) * inv_og, (y + dy * d) * inv_og
            c = (math.floor(gx), math.floor(gz))
            if c == last_c:
                continue
            last_c = c
            for ax, ay, bx, by, top in og_get(c, ()):
                if top < gy + 0.5:
                    continue
                ex, ey = bx - ax, by - ay
                den = dx * ey - dy * ex
                if -1e-9 < den < 1e-9:
                    continue
                t = ((ax - x) * ey - (ay - y) * ex) / den
                if not 0.0 < t < best:
                    continue
                u = ((ax - x) * dy - (ay - y) * dx) / den
                if 0.0 <= u <= 1.0:
                    best = t
        return best

    def _beam(self, cam, x, y, ca, sa, a, length=13.0, spread=0.3, base_gy=None):
        """A headlight beam: a soft fan from the lamp forward; each ray stops at the first building wall, so the beam leaves a shadow behind it."""
        gy0 = (base_gy if base_gy is not None else self.w.ground_y(x, y)) + 0.15
        p0 = self._proj(x + ca * 0.2, gy0, y + sa * 0.2)
        if p0 is None or p0[2] <= 1.5:
            return
        w_ = length * spread
        pts = []
        for k in range(BEAM_RAYS + 1):
            f = 2.0 * k / BEAM_RAYS - 1.0                       # -1 .. 1 across the beam
            ex, ey = ca * length + sa * w_ * f, sa * length - ca * w_ * f
            el = math.hypot(ex, ey)
            hit = self._clip(x, y, ex / el, ey / el, el, gy0) if self.og else el
            k_ = max(0.0, hit - 0.4) / el                       # stop just short of the wall
            p = self._proj(x + ex * k_, gy0, y + ey * k_)
            if p is None or p[2] <= 1.5:
                return
            pts.append((p[0], p[1], 1.0 if hit >= el else 0.55 * k_))   # a blocked ray fades sooner: soft edge
        x0, y0 = p0[0], p0[1]
        a0 = int(min(255, a * 0.4))
        for (x1, y1, f1), (x2, y2, f2) in zip(pts, pts[1:]):
            if (x1 - x0) * (y2 - y0) - (y1 - y0) * (x2 - x0) > 0:   # raylib needs counter-clockwise
                x1, y1, x2, y2, f1, f2 = x2, y2, x1, y1, f2, f1
            self._beam_q.append((x0, y0, x1, y1, x2, y2, a0, f1, f2))

    _LAMP_GEOM = {}

    def _lights(self, cam, x, y, h, kind, ppm, dark, braking, rear_heading=None, far=False, reversing=False, base_gy=None, headlights=True):
        ca, sa = math.cos(h), math.sin(h)
        geom = self._LAMP_GEOM.get(kind)
        if geom is None:
            L, W = vehicles.DIMS[kind][0] * 0.5, vehicles.DIMS[kind][1] * 0.5
            lamp_y = max(0.45, vehicles.DIMS[kind][3] - 0.3)
            name = vehicles.IDS[kind]
            head_y, head_z, tail_y, tail_z = carmesh.lamps(name) if carmesh.has(name) else (None,) * 4
            head_y, head_z = head_y or lamp_y, head_z or W * 0.7
            tail_y, tail_z = tail_y or lamp_y, tail_z or W * 0.7
            if kind in vehicles.RIGS:
                tail_y, tail_z = vehicles.RIGS[kind].lamp[1:3]
            geom = self._LAMP_GEOM[kind] = (L, W, head_y, head_z, tail_y, tail_z, kind in vehicles.BIKES, kind == vehicles.HELI)
        L, W, head_y, head_z, tail_y, tail_z, is_bike, is_heli = geom
        bgy = base_gy if base_gy is not None else self.w.ground_y(x, y)
        if not self._seen(cam, x, y, bgy + 1.0):
            return                                                  # one occlusion ray per vehicle instead of 4-6 per lamp
        a = 150 * dark
        if is_bike:                                                 # two-wheelers: a single lamp and tail light on the centre line
            lamp_y = 0.95 if vehicles.EXTRA[kind] != "kick" else 0.9
            hx, hy = x + ca * L * 0.8, y + sa * L * 0.8
            self._beam(cam, hx, hy, ca, sa, a, 10.0, 0.25, bgy)
            self._glow(cam, hx, hy, lamp_y, 0.8 * ppm, (255, 250, 230), a * 1.4, bgy, True)
            tx, ty = x - ca * L * 0.9, y - sa * L * 0.9
            self._glow(cam, tx, ty, 0.6, (1.8 if braking else 1.0) * ppm, (255, 20, 20), a * (1.6 if braking else 0.7), bgy, True)
            return
        tx, ty, rc, rs = self._tail(x, y, h, kind, rear_heading)
        if is_heli:
            self._glow(cam, tx, ty, tail_y, 2.2 * ppm, (255, 20, 20), a * (1.6 if braking else 0.7), bgy, True)
            return
        if far:                                                     # a speck from here: one wide beam, one head glow and one tail glow
            self._beam(cam, x + ca * L, y + sa * L, ca, sa, a, 13.0, 0.42, bgy)
            self._glow(cam, x + ca * L, y + sa * L, head_y, 1.5 * ppm, (255, 250, 230), a * 1.4, bgy, True)
            self._glow(cam, tx, ty, tail_y, (3.2 if braking else 1.9) * ppm, (255, 20, 20), a * (1.6 if braking else 0.7), bgy, True)
            if reversing:
                self._glow(cam, tx, ty, tail_y, 1.2 * ppm, (245, 248, 255), a * 1.1, bgy, True)
            return
        for s in (-1, 1):
            hx, hy = x + ca * L - sa * s * head_z, y + sa * L + ca * s * head_z
            if headlights:
                self._beam(cam, hx, hy, ca, sa, a, base_gy=bgy)
                self._glow(cam, hx, hy, head_y, 0.9 * ppm, (255, 250, 230), a * 1.4, bgy, True)
            if headlights or braking:
                self._glow(cam, tx - rs * s * tail_z, ty + rc * s * tail_z, tail_y,
                           (2.2 if braking else 1.2) * ppm, (255, 20, 20), a * (1.6 if braking else 0.7), bgy, True)
            if reversing:
                self._glow(cam, tx - rs * s * tail_z, ty + rc * s * tail_z, tail_y,
                           0.8 * ppm, (245, 248, 255), a * 1.1, bgy, True)

    def _lamp_shadows(self, cam, rect, sim, dark):
        """Nearest-lamp radial shadows for nearby cars and pedestrians, batched into one dynamic VBO."""
        lamp_k = min(1.0, max(0.0, (dark - 0.12) / 0.45))
        if lamp_k <= 0.01:
            return
        tx_, tz_ = cam.target.x, cam.target.z
        rx0, rz0, rx1, rz1 = rect[0] - 6.0, rect[1] - 6.0, rect[2] + 6.0, rect[3] + 6.0
        car_r2 = 90.0 * 90.0
        ped_r2 = 55.0 * 55.0
        dims = vehicles.DIMS
        fly_set = vehicles.FLY
        w = self.w
        actors_ = []
        for c in sim.traffic.cars:
            if c.kind in fly_set:
                continue
            x, z = c.x, c.y
            if not (rx0 < x < rx1 and rz0 < z < rz1):
                continue
            if (x - tx_) ** 2 + (z - tz_) ** 2 > car_r2:
                continue
            d_ = dims[c.kind]
            actors_.append((x, z, c.h, d_[0] * 0.5, d_[1] * 0.5, c.gz, d_[4], 115.0))
        for b in sim.bodies:
            if not b.alive or b.kind in fly_set:
                continue
            x, z = b.x, b.y
            if not (rx0 < x < rx1 and rz0 < z < rz1):
                continue
            if (x - tx_) ** 2 + (z - tz_) ** 2 > car_r2:
                continue
            gy = b.az if b.az is not None else w.ground_y(x, z)
            d_ = dims[b.kind]
            actors_.append((x, z, b.h, d_[0] * 0.5, d_[1] * 0.5, gy, d_[4], 120.0))
        peds_obj = getattr(sim, "peds", None)
        if peds_obj is not None:
            for p in peds_obj.list:
                if p.mode in ("dead", "ko") or p.down_t > 0.0:
                    continue
                x, z = p.x, p.y
                if not (rx0 < x < rx1 and rz0 < z < rz1):
                    continue
                if (x - tx_) ** 2 + (z - tz_) ** 2 > ped_r2:
                    continue
                actors_.append((x, z, p.h, 0.18, 0.28, p.gz, 1.75, 88.0))
        wk = getattr(sim, "walker", None)
        if sim.mode == "foot" and wk is not None and not getattr(wk, "hidden", False):
            gy = wk.az if wk.az is not None else w.ground_y(wk.x, wk.y)
            actors_.append((wk.x, wk.y, wk.h, 0.18, 0.28, gy, 1.75, 95.0))
        if not actors_:
            return
        # Gather street lamps within reach of the actor search radius
        pad = 120.0
        cx0, cx1 = int((tx_ - pad) // CELL), int((tx_ + pad) // CELL)
        cz0, cz1 = int((tz_ - pad) // CELL), int((tz_ + pad) // CELL)
        lx_list, lz_list = [], []
        cells_get = self.cells.get
        for gcx in range(cx0, cx1 + 1):
            for gcz in range(cz0, cz1 + 1):
                bucket = cells_get((gcx, gcz))
                if bucket:
                    for lx_, lz_, _base in bucket:
                        lx_list.append(lx_)
                        lz_list.append(lz_)
        m = len(lx_list)
        if m == 0:
            return
        arr = np.asarray(actors_, dtype=np.float32)                # (N, 8)
        lx = np.asarray(lx_list, dtype=np.float32)                 # (M,)
        lz = np.asarray(lz_list, dtype=np.float32)                 # (M,)
        dx_all = arr[:, 0:1] - lx[None, :]                         # (N, M)
        dz_all = arr[:, 1:2] - lz[None, :]
        d2_all = dx_all * dx_all + dz_all * dz_all
        idx = np.argmin(d2_all, axis=1)
        row = np.arange(len(arr))
        d2 = d2_all[row, idx]                                      # (N,)
        LAMP_R2 = 26.0 * 26.0
        keep = d2 < LAMP_R2
        if not keep.any():
            return
        sel = arr[keep]
        l_idx = idx[keep]
        x, z, h, hl, hw, gy, ht, base_a = (
            sel[:, 0], sel[:, 1], sel[:, 2], sel[:, 3], sel[:, 4], sel[:, 5], sel[:, 6], sel[:, 7]
        )
        dx = x - lx[l_idx]
        dz = z - lz[l_idx]
        dd2 = d2[keep]
        falloff = np.maximum(0.0, 1.0 - dd2 * (1.0 / LAMP_R2))
        alpha = np.clip(base_a * (lamp_k * falloff * 0.78), 0.0, 105.0).astype(np.uint8)
        vis = alpha > 4
        if not vis.any():
            return
        x, z, h, hl, hw, gy, ht = x[vis], z[vis], h[vis], hl[vis], hw[vis], gy[vis], ht[vis]
        dx, dz, alpha = dx[vis], dz[vis], alpha[vis]
        n = len(x)
        # Project radially away from a 7.5 m street-lamp bulb, clamped to 1.4x object height so shadows stay compact
        sx, sz = dx * (1.0 / 7.5), dz * (1.0 / 7.5)
        slen = np.hypot(sx, sz)
        over = slen > 1.4
        if over.any():
            sc_ = 1.4 / np.maximum(slen[over], 1e-5)
            sx[over] *= sc_
            sz[over] *= sc_
        vx, vz = sx * ht, sz * ht
        ca, sa = np.cos(h), np.sin(h)
        ex = (hl + 0.30 * np.abs(vx * ca + vz * sa)) * 1.12
        ez = (hw + 0.30 * np.abs(-vx * sa + vz * ca)) * 1.12
        cx_, cz_, y = x + 0.35 * vx, z + 0.35 * vz, gy + 0.05
        fx_, fz_, rx_, rz_ = ca * ex, sa * ex, -sa * ez, ca * ez
        x0, z0 = cx_ - fx_ - rx_, cz_ - fz_ - rz_
        x1, z1 = cx_ + fx_ + rx_, cz_ + fz_ + rz_
        x2, z2 = cx_ + fx_ - rx_, cz_ + fz_ - rz_
        x3, z3 = cx_ - fx_ + rx_, cz_ - fz_ + rz_
        cap = getattr(self, "_lsh_cap", 0)
        if n > cap:
            cap = max(256, n * 2)
            self._lsh_cap = cap
            self._lsh_pos = np.empty((cap * 6, 3), dtype=np.float32)
            self._lsh_col = np.empty((cap * 6, 4), dtype=np.uint8)
            self._lsh_uv = np.tile(np.array([[0, 0], [1, 1], [1, 0], [0, 0], [0, 1], [1, 1]], dtype=np.float32), (cap, 1))
            self._lsh_col[:, 0] = 6
            self._lsh_col[:, 1] = 8
            self._lsh_col[:, 2] = 18
            if getattr(self, "_lsh_model", None) is not None:
                rl.unload_model(self._lsh_model)
            mesh = rl.Mesh()
            mesh.vertexCount = cap * 6
            mesh.triangleCount = cap * 2
            mesh.vertices = RL.ffi.from_buffer("float[]", self._lsh_pos)
            mesh.texcoords = RL.ffi.from_buffer("float[]", self._lsh_uv)
            mesh.colors = RL.ffi.from_buffer("unsigned char[]", self._lsh_col)
            rl.upload_mesh(RL.ffi.addressof(mesh), True)
            mesh.vertices = mesh.texcoords = mesh.colors = RL.ffi.NULL
            self._lsh_model = rl.load_model_from_mesh(mesh)
            self._lsh_model.materials[0].maps[rl.MATERIAL_MAP_ALBEDO].texture = fx.soft_tex()
            self._lsh_ident = rl.matrix_identity()
        pos = self._lsh_pos[:n * 6].reshape(n, 6, 3)
        pos[:, 0, 0], pos[:, 0, 1], pos[:, 0, 2] = x0, y, z0
        pos[:, 1, 0], pos[:, 1, 1], pos[:, 1, 2] = x1, y, z1
        pos[:, 2, 0], pos[:, 2, 1], pos[:, 2, 2] = x2, y, z2
        pos[:, 3, 0], pos[:, 3, 1], pos[:, 3, 2] = x0, y, z0
        pos[:, 4, 0], pos[:, 4, 1], pos[:, 4, 2] = x3, y, z3
        pos[:, 5, 0], pos[:, 5, 1], pos[:, 5, 2] = x1, y, z1
        col = self._lsh_col[:n * 6].reshape(n, 6, 4)
        col[:, :, 3] = alpha[:, None]
        mesh = self._lsh_model.meshes[0]
        mesh.vertexCount = n * 6
        mesh.triangleCount = n * 2
        RL.UpdateMeshBuffer(mesh, 0, RL.ffi.from_buffer(self._lsh_pos), n * 6 * 12, 0)
        RL.UpdateMeshBuffer(mesh, 3, RL.ffi.from_buffer(self._lsh_col), n * 6 * 4, 0)
        rl.begin_mode_3d(cam)
        try:
            rl.rl_disable_backface_culling()
            rl.rl_enable_depth_test()
            RL.rlDisableDepthMask()
            RL.DrawMesh(mesh, self._lsh_model.materials[0], self._lsh_ident)
        finally:
            RL.rlEnableDepthMask()
            rl.end_mode_3d()
