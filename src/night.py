"""Night look: a blue multiply tint over the 3D scene plus additive light pools (street lamps, headlights,
tail lights, emergency light bars, burning wrecks).  Screen-space, drawn after the 3D pass and before the HUD."""
import math
import os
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
import fastpath
from lightmap import LightMap

V3 = rl.Vector3
CELL = 60.0
OG = 16.0
_NO_F, _NO_6, _NO_3 = np.empty(0), np.empty((0, 6)), np.empty((0, 3))


def _col(r, g, b, a):
    return rl.Color(int(r), int(g), int(b), int(max(0, min(255, a))))


FAR_LIGHT2 = 65.0 ** 2                                       # beyond this distance from the view centre a car gets two glows instead of beams and four glows
BEAM_MAX2 = 85.0 ** 2                                        # beyond 85 m, NPC cars keep crisp front/rear glows out to 220 m without headlight cone raycasts
NEON_OUT, NEON_WIDTH = -0.30, 0.55                              # m: underglow strip centre beyond the doors, and its width
BEAM_WIDEN = 1.0                                              # extra widening factor; the 20% widening is already in the spread values
GPU_BEAMS = os.environ.get("SK242_GPU_BEAMS", "1") != "0"                # headlight beams as per-pixel spot lights in the world shaders (0: the old triangle fans)
MAX_SPOTS = 16
BEAM_LONG, BEAM_WIDE = 1.5, 1.35        # 1.35 = the 35% wider beam (0.9) made another 50% wider
BEAM_NEAR2 = 45.0 ** 2                                        # NPC beams nearer than this to the player's car keep all their rays
BEAM_RAYS = 4                                                 # rays across an NPC headlight beam, each clipped by building walls
HERO_BEAM_RAYS = 28                                           # focused rays for hero shadow-casting headlight beams
LIGHT_CARS = 64                                               # most cars that get glows in one frame
LIGHT_CARS_STREET = 40                                        # fewer overlapping traffic lights in the narrow chase-view frustum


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
        self._beam_hits = {}                           # NPC beam ray -> distance to the first wall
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
        self._tgt = (0.0, 0.0)
        self._spot_new, self._vel, self._t_prev = [], (0.0, 0.0), None
        self.own = None                  # the car whose cabin the camera is in: its own lamps are below the driver's eyes, so no glow/beams
        self.occ = []
        self.st = None                                 # the Streamer (set by main): its meshes are redrawn with the light shader
        self.lm = None                                 # the light map (lightmap.py), made on first use
        self.active = False                            # prepare() queued lights for this frame
        self.lamp_r = {}
        self.lamp_height = {}
        self.doors = self._door_lights()

    def _door_lights(self):
        """One entrance lamp per building (two on big ones), on the wall that faces the nearest street lamp, so side streets are not pitch dark:
        [(x, y up, z, reach)]. The map has no door positions, so this is a guess in the same spirit as tools/footpaths.py's door spurs."""
        out = []
        if os.environ.get("SK242_DOORS") == "0":
            return out
        w, cells = self.w, self.cells
        for b in getattr(w, "buildings", ()):
            ring = b["ring"]
            if b.get("area", 0.0) < 120.0 or len(ring) < 3:
                continue
            cx = sum(p[0] for p in ring) / len(ring)
            cy = sum(p[1] for p in ring) / len(ring)
            lamp, bd = None, 3600.0
            gx, gy = int(cx // CELL), int(cy // CELL)
            for ix in (gx - 1, gx, gx + 1):
                for iy in (gy - 1, gy, gy + 1):
                    for lx, ly, _ in cells.get((ix, iy), ()):
                        d = (lx - cx) ** 2 + (ly - cy) ** 2
                        if d < bd:
                            lamp, bd = (lx, ly), d
            edges = []
            for i in range(len(ring)):
                p, q = ring[i], ring[(i + 1) % len(ring)]
                L = math.hypot(q[0] - p[0], q[1] - p[1])
                if L < 4.0:
                    continue
                mx, my = (p[0] + q[0]) * 0.5, (p[1] + q[1]) * 0.5
                nx, ny = (q[1] - p[1]) / L, -(q[0] - p[0]) / L
                if nx * (mx - cx) + ny * (my - cy) < 0.0:
                    nx, ny = -nx, -ny
                face = 0.0
                if lamp is not None:
                    dl = math.hypot(lamp[0] - mx, lamp[1] - my) or 1.0
                    face = (nx * (lamp[0] - mx) + ny * (lamp[1] - my)) / dl
                edges.append((face + 0.02 * min(L, 30.0), mx, my, nx, ny))
            if not edges:
                continue
            edges.sort(reverse=True)
            picks = [edges[0]]
            if b["area"] >= 900.0:
                for e in edges[1:]:
                    if math.hypot(e[1] - picks[0][1], e[2] - picks[0][2]) > 10.0:
                        picks.append(e)
                        break
            for _, mx, my, nx, ny in picks:
                x, y = mx + nx * 0.7, my + ny * 0.7
                out.append((x, w.ground_y(x, y) + 2.6, y, 6.0))
        return out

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
        px, py, pz = self._cp
        dx, dy, dz = x - px, gy - py, z - pz
        d = math.sqrt(dx * dx + dy * dy + dz * dz) or 1.0
        if self.street:
            rad_px *= self.street / (d if d > 2.0 else 2.0)
            if rad_px < 0.45:
                return                                         # far away: smaller than half a pixel
        sw, sh = self._sw, self._sh
        if not (-rad_px < sx < sw + rad_px and -rad_px < sy < sh + rad_px):
            return                                             # off screen
        ai = int(a * 1.35)                                     # the gradient's centre only reaches alpha*1: push the core to full white-hot
        if ai > 255:
            ai = 255
        elif ai <= 0:
            return
        fpx = self._cam_basis[12]
        r_world = rad_px * zc / fpx
        if self.street:
            min_r = zc * 0.0022
            if r_world < min_r:
                r_world = min_r
        # Pull billboard slightly toward camera so the lamp's own lens never z-clips its glow,
        # while the hardware Z-buffer cleanly occludes glows behind buildings, hills, and vehicle bodies.
        bias = 0.16 if d > 2.0 else d * 0.08
        inv_d = bias / d
        self._glow_q.append((x - dx * inv_d, gy - dy * inv_d, z - dz * inv_d, r_world, col[0], col[1], col[2], ai))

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
        _, _, _, _, _, _, rx, ry, rz, ux, uy, uz = self._cam_basis[:12]
        RL.rlSetTexture(self._glow_tex_id())
        RL.rlBegin(RL.RL_QUADS)
        c4 = RL.rlColor4ub
        tc = RL.rlTexCoord2f
        v3 = RL.rlVertex3f
        for bx, by, bz, r, cr, cg, cb, ca in self._glow_q:
            rxr, ryr, rzr = rx * r, ry * r, rz * r
            uxr, uyr, uzr = ux * r, uy * r, uz * r
            c4(cr, cg, cb, ca)
            tc(0.0, 0.0); v3(bx - rxr - uxr, by - ryr - uyr, bz - rzr - uzr)
            tc(0.0, 1.0); v3(bx - rxr + uxr, by - ryr + uyr, bz - rzr + uzr)
            tc(1.0, 1.0); v3(bx + rxr + uxr, by + ryr + uyr, bz + rzr + uzr)
            tc(1.0, 0.0); v3(bx + rxr - uxr, by + ryr - uyr, bz + rzr - uzr)
        RL.rlEnd()
        RL.rlSetTexture(0)
        self._glow_q.clear()

    def _flush_beams(self):
        if not self._beam_q:
            return
        RL.rlSetTexture(0)
        RL.rlBegin(RL.RL_TRIANGLES)
        c4 = RL.rlColor4ub
        v3 = RL.rlVertex3f
        for x0, y0, z0, a0, x1, y1, z1, a1, x2, y2, z2, a2, cr, cg, cb in self._beam_q:
            c4(cr, cg, cb, a0); v3(x0, y0, z0)
            c4(cr, cg, cb, a1); v3(x1, y1, z1)
            c4(cr, cg, cb, a2); v3(x2, y2, z2)
        RL.rlEnd()
        self._beam_q.clear()

    def draw(self, cam, rect, ppm, sim, dark, t, sw, sh, street=False, frustum=None, mirror=False):
        p, q, up = cam.position, cam.target, cam.up
        px, py, pz = p.x, p.y, p.z
        self._cp = (px, py, pz)
        self._tgt = (q.x, q.z)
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
        self._hour = hour_
        tr, tg, tb = sunshadow.sun_city_tint(hour_, dark)
        if dark > 0.02 or min(tr, tg, tb) < 0.992:
            tint = _col(tr * 255.0, tg * 255.0, tb * 255.0, 255)
            rl.begin_blend_mode(rl.BLEND_MULTIPLIED)
            rl.draw_rectangle(0, 0, sw, sh, tint)
            rl.end_blend_mode()
        hero_car = sim.car if sim.mode == "car" else None
        if dark > 0.02:
            for p_ in (sim.peds.list if self.detail >= 1 else ()):         # NPC cyclists / mopeds / scooters: one lamp, one tail light
                if p_.mode == "walk" and p_.arch in vehicles.JACK_KIND and self._vis(cam, rect, p_.x, p_.y):
                    self._vel = (0.0, 0.0)
                    self._lights(cam, p_.x, p_.y, p_.h, vehicles.JACK_KIND[p_.arch], ppm, dark, False, base_gy=p_.gz)
            seen_ = [c for c in (sim.traffic.cars if self.detail >= 1 else ()) if self._vis(cam, rect, c.x, c.y)]
            car_limit = LIGHT_CARS_STREET if street else LIGHT_CARS
            if len(seen_) > car_limit:                          # a crowd: lamps and beams only for the nearest ones (the rest are specks)
                tx_, tz_ = q.x, q.z
                seen_.sort(key=lambda c: (c.x - tx_) ** 2 + (c.y - tz_) ** 2)
                del seen_[car_limit:]
            tx_, tz_ = q.x, q.z
            now_ = time.monotonic()
            brk = self.__dict__.setdefault("_brk", {})              # traffic brake lights: lit after 0.15 s of braking, out after 0.6 s of not braking
            for key in [k for k, v in brk.items() if now_ - v[2] > 2.0]:
                del brk[key]
            for c in seen_:
                d2_ = (c.x - tx_) ** 2 + (c.y - tz_) ** 2
                st = brk.get(id(c))
                if st is None:
                    st = brk[id(c)] = [bool(c.braking), bool(c.braking), now_, now_]
                if bool(c.braking) != st[1]:
                    st[1], st[3] = bool(c.braking), now_
                st[2] = now_
                if st[1] != st[0] and now_ - st[3] >= (0.15 if st[1] else 0.6):
                    st[0] = st[1]
                self._vel = (c.v * math.cos(c.h), c.v * math.sin(c.h))
                self._lights(cam, c.x, c.y, c.h, c.kind, ppm, dark, st[0], c.trh, d2_ > FAR_LIGHT2,
                             c.v < -0.2, base_gy=c.gz, draw_beam=(not mirror and d2_ <= BEAM_MAX2))
            for b in sim.bodies:
                is_own = b is self.own
                if (is_own or self._vis(cam, rect, b.x, b.y)) and b.alive and not b.empty and not b.exploded:
                    if mirror and is_own:
                        continue
                    reversing = b.vx * math.cos(b.h) + b.vy * math.sin(b.h) < -0.4
                    d2_ = (b.x - tx_) ** 2 + (b.y - tz_) ** 2
                    self._vel = (b.vx, b.vy)
                    self._lights(cam, b.x, b.y, b.h, b.kind, ppm, dark, b.braking, b.trh, reversing=reversing,
                                 base_gy=b.az, headlights=vehicles.headlights(b, dark),
                                 hero_sim=sim if (b is hero_car and not mirror) else None,
                                 hero_body=b if (b is hero_car and not mirror) else None,
                                 skip_glows=is_own, draw_beam=(not mirror and (b is hero_car or d2_ <= BEAM_MAX2)))
        elif not mirror and hero_car is not None and getattr(hero_car, "headlights", None) is True:
            b = hero_car
            self._vel = (b.vx, b.vy)
            self._lights(cam, b.x, b.y, b.h, b.kind, ppm, 0.22, b.braking, b.trh, base_gy=b.az,
                         hero_sim=sim, hero_body=b, skip_glows=(b is self.own))
        lights = getattr(sim, "lights", None)
        if lights is not None:                                       # traffic lights glow like tail lights: faint by day, bright at night
            col = ((60, 255, 110), (255, 205, 40), (255, 40, 30))
            if street:
                tx_, tz_ = q.x, q.z
                sr_ = 240.0 if dark > 0.02 else 65.0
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
        if not mirror:
            dt_ = 0.0 if self._t_prev is None else max(0.0, min(0.05, t - self._t_prev))
            self._t_prev = t
            self._spot_flush((q.x, q.z), dt_)                     # headlight spots for the next frame's world shaders (one frame behind: moved ahead by the car's speed)
        if self._beam_q or self._glow_q:
            rl.begin_mode_3d(cam)
            try:
                rl.rl_disable_backface_culling()
                rl.rl_enable_depth_test()
                rl.rl_disable_depth_mask()
                rl.begin_blend_mode(rl.BLEND_ADDITIVE)
                self._flush_beams()
                self._flush_glows()
                rl.end_blend_mode()
            finally:
                rl.rl_enable_depth_mask()
                rl.end_mode_3d()
        if self.active and dark > 0.02:
            self.lm.overlay(cam, dark)                             # the light map laid over the ground, then lamp bulbs
            if not mirror:
                if False and dark > 0.12 and self.cells:    # pools are per-pixel lights now
                    self._lamp_shadows(cam, rect, sim, dark)       # nearest-lamp radial shadows cut into the street-lamp pools
                self.lm.windows(cam, dark, frustum)                # some windows glow

    def _vis(self, cam, rect, x, y):
        """Is (x, y) worth a glow: in the visible rect (top-down) or ahead and within 220 m of the camera (street view)."""
        if self.street:
            px, _py, pz, fx_, _fy, fz_ = self._cam_basis[:6]
            dx, dz = x - px, y - pz
            return dx * dx + dz * dz < 48400.0 and dx * fx_ + dz * fz_ > -12.0
        return rect[0] < x < rect[2] and rect[1] < y < rect[3]

    def _shader_lamps(self, cam, dark, street):
        """The ~12 street lamps nearest the view focus become real per-pixel lights in the world shaders (gl3d.lampLight)."""
        if dark <= 0.02:
            gl3d.set_lamps([], 0.0, (1, 1, 1))
            self.__dict__["_hl"] = []
            if self.__dict__.get("_lg_c") is not None:
                self._lg_c = None
                gl3d.set_lamp_grid(None, None, None, 1.0)
            return
        fx_, fz_ = cam.target.x, cam.target.z
        if street:                                         # look ahead: the street in front matters more than the one behind
            dx, dz = fx_ - cam.position.x, fz_ - cam.position.z
            dl = math.hypot(dx, dz) or 1.0
            fx_, fz_ = fx_ + dx / dl * 25.0, fz_ + dz / dl * 25.0
        self._lamp_grid(fx_, fz_)
        cand = []
        for cx in range(int((fx_ - 90) // CELL), int((fx_ + 90) // CELL) + 1):
            for cy in range(int((fz_ - 90) // CELL), int((fz_ + 90) // CELL) + 1):
                for x, y, base in self.cells.get((cx, cy), ()):
                    d2 = (x - fx_) ** 2 + (y - fz_) ** 2
                    if d2 < 8100.0:
                        cand.append((d2, x, y, base))
        cand.sort()
        out = []
        for d2, x, y, base in cand[:16]:
            hgt = self.lamp_height.get((x, y))
            if hgt is None:
                hgt = self.lamp_height[(x, y)] = (base if base is not None else self.w.ground_y(x, y)) + 4.6
            r_ = self._lamp_r(x, y)
            if base is not None:                           # a bridge lamp hangs high above the river and the ground below: reach down to them
                r_ += max(0.0, base - self.w.th(x, y))
            out.append((x, hgt, y, r_))
        import sunshadow
        tr, tg, tb = sunshadow.sun_city_tint(getattr(self, "_hour", 22.0), dark)
        cx_, cz_ = cam.position.x, cam.position.z
        cars = sorted(self.__dict__.get("_hl", ()), key=lambda c: (c[0] - cx_) ** 2 + (c[2] - cz_) ** 2)[:16]
        self.__dict__["_hl"] = []
        gl3d.set_lamps(out, 1.5 * min(1.0, dark * 1.5), (tr, tg, tb), cars)

    def _lamp_grid(self, fx, fz):
        """Every lamp of the 1 km window around the view goes to the shaders through lampgrid's cell grid (rebuilt when the view moves 200 m)."""
        if not gl3d.LAMPGRID_ON:
            return
        boards = getattr(self.w, "billboards", None)
        nb = len(boards.items) if boards is not None else 0
        if self.__dict__.get("_lg_arr") is not None and nb != self.__dict__.get("_lg_nb", 0):
            self._lg_arr = self._lg_c = None                     # the billboards were placed after the lamps were gathered
        c = self.__dict__.get("_lg_c")
        if c is not None and (fx - c[0]) ** 2 + (fz - c[1]) ** 2 < 40000.0:
            return
        if self.__dict__.get("_lg_arr") is None:
            pos, rr, wt = [], [], []
            for cell in self.cells.values():
                for x, y, base in cell:
                    hgt = self.lamp_height.get((x, y))
                    if hgt is None:
                        hgt = self.lamp_height[(x, y)] = (base if base is not None else self.w.ground_y(x, y)) + 4.6
                    r_ = self._lamp_r(x, y)
                    if base is not None:
                        r_ += max(0.0, base - self.w.th(x, y))
                    pos.append((x, hgt, y))
                    rr.append(r_)
                    wt.append(1.0)
            for x, hgt, y, r_ in self.doors:
                pos.append((x, hgt, y))
                rr.append(r_)
                wt.append(0.45)
            if boards is not None:                               # billboards and shop windows throw light on the pavement in front of them
                for b in boards.items:
                    if b.mount == "shop":
                        pos.append((b.x + b.nx * 0.8, b.ground + b.base + b.height * 0.5, b.z + b.nz * 0.8))
                        rr.append(4.0 + 0.5 * b.width)
                        wt.append(0.5)
                    else:
                        pos.append((b.x + b.nx * 1.0, b.ground + b.base + b.height + 0.4, b.z + b.nz * 1.0))
                        rr.append(min(16.0, 8.0 + 0.4 * b.width))
                        wt.append(0.5)
            self._lg_nb = nb
            self._lg_arr = (np.asarray(pos, np.float32).reshape(-1, 3), np.asarray(rr, np.float32), np.asarray(wt, np.float32))
        import lampgrid
        grid, data, origin = lampgrid.build(self._lg_arr[0], self._lg_arr[1], fx, fz, self._lg_arr[2])
        gl3d.set_lamp_grid(grid, data, origin, lampgrid.CELL)
        self._lg_c = (fx, fz)

    def _lamp_r(self, x, y):
        """Reach of a street lamp: 31 m, up to 48 m beside boulevards (wide roads), looked up once per lamp."""
        k = (x, y)
        r = self.lamp_r.get(k)
        if r is None:
            sg, w = self.w.sg, self.w
            wmax = max((w.edges[i]["w"] for cx in (int((x - 12) // sg), int((x + 12) // sg)) for cy in (int((y - 12) // sg), int((y + 12) // sg))
                        for i in w.drive_cells.get((cx, cy), ())), default=7.0)
            r = self.lamp_r[k] = min(48.0, 31.0 + 2.1 * max(0.0, wmax - 8.0))
        return r

    def prepare(self, cam, rect, ppm, sim, dark, sh, street=False):
        """Before the frame is drawn (it renders a texture, which is not allowed inside the scene target): queue the lamps and
        vehicle lights and paint the light map."""
        self.street = (sh / 2) / math.tan(math.radians(cam.fovy) / 2) / ppm if street else 0.0
        self._shader_lamps(cam, dark, street)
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
        bulb_r = 360.0 if street else lm.span * 0.5 + 30.0
        bulb_r2 = bulb_r * bulb_r
        bx0, bz0 = cam.target.x, cam.target.z
        for cx in range(int((bx0 - bulb_r) // CELL) - 1, int((bx0 + bulb_r) // CELL) + 2):
            for cy in range(int((bz0 - bulb_r) // CELL) - 1, int((bz0 + bulb_r) // CELL) + 2):
                for x, y, base in self.cells.get((cx, cy), ()):
                    in_lm = lm.inside(x, y, 30.0)
                    if in_lm:
                        pass                                           # the lamp's light is per-pixel in the world shaders now (gl3d.lampLight)
                    if in_lm or (x - bx0) ** 2 + (y - bz0) ** 2 <= bulb_r2:
                        key = x, y
                        height = self.lamp_height.get(key)
                        if height is None:
                            ground = base if base is not None else self.w.ground_y(x, y)
                            height = self.lamp_height[key] = ground + 4.6
                        lm.bulb(x, height, y, (255, 215, 140))
        if self.detail >= 1 and dark > vehicles.NIGHT:
            for c in sim.traffic.cars:
                if lm.inside(c.x, c.y, 10.0):
                    self._underglow(c.x, c.y, c.h, c.kind, c.color)
        if dark > vehicles.NIGHT:
            for b in sim.bodies:
                if b is not self.own and b.alive and not b.exploded and lm.inside(b.x, b.y, 10.0):
                    self._underglow(b.x, b.y, b.h, b.kind, b.color)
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
            core = tuple(int(c + (255 - c) * 0.35) for c in neon)       # a tube under the sill: a hot, slightly whitened core ...
            halo = tuple(int(c * 0.85) for c in neon)
            for s in (-1, 1):
                sx = center_x - sa * s * out
                sy = center_y + ca * s * out
                self.lm.spot(sx, sy, h, length * 0.92, NEON_WIDTH, core, 0.55)
                self.lm.spot(sx, sy, h, length, NEON_WIDTH * 2.6, neon, 0.42)       # ... spilling into a soft pool on the road ...
                self.lm.spot(sx, sy, h, length * 1.25, NEON_WIDTH * 5.2, halo, 0.13)  # ... and a faint wide bounce

    def _vehicle(self, x, y, h, kind, braking, rear_heading=None, neon_color=None, reversing=False, headlights=True):
        """Underglow of a striped car into the light map (car front/rear lights are crisp per-frame glows, not baked on the ground)."""
        if neon_color is not None:
            self._underglow(x, y, h, kind, neon_color)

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

    @staticmethod
    def _root(q, x0, y0, z0, a0, ca, sa, p1, a1, p2, a2, cr, cg, cb, cut=0.20, a0b=None):
        """The fan triangle (apex, p1, p2) without the first `cut` m behind the lamp: the part inside the car body is not drawn.
        a0 / a0b are the apex alpha along p1's and p2's ray (equal if a0b is None): neighbouring triangles must agree on their shared ray, or each shows as a separate wedge."""
        pts = []
        for px, py, pz, al, a0 in ((p1[0], p1[1], p1[2], a1, a0), (p2[0], p2[1], p2[2], a2, a0 if a0b is None else a0b)):
            proj = (px - x0) * ca + (pz - z0) * sa
            t = min(1.0, cut / proj) if proj > 1e-3 else 1.0
            pts.append((x0 + (px - x0) * t, y0 + (py - y0) * t, z0 + (pz - z0) * t, int(a0 + (al - a0) * t)))
        (l1x, l1y, l1z, la1), (l2x, l2y, l2z, la2) = pts
        q.append((l1x, l1y, l1z, la1, p1[0], p1[1], p1[2], a1, p2[0], p2[1], p2[2], a2, cr, cg, cb))
        q.append((l1x, l1y, l1z, la1, p2[0], p2[1], p2[2], a2, l2x, l2y, l2z, la2, cr, cg, cb))

    _HEAD_COL = {}
    _HEAD_TEMPS = ((255, 228, 172), (255, 238, 196), (255, 246, 226), (236, 242, 255), (214, 230, 255))   # halogen ... xenon ... LED

    @classmethod
    def _head_col(cls, kind):
        """Headlight colour temperature of a vehicle model (warm halogen to blue-white LED), fixed per model."""
        col = cls._HEAD_COL.get(kind)
        if col is None:
            r = ((kind * 2654435761) >> 7) % 100
            col = cls._HEAD_COL[kind] = cls._HEAD_TEMPS[0 if r < 25 else 1 if r < 50 else 2 if r < 72 else 3 if r < 88 else 4]
        return col

    def _beam(self, cam, x, y, ca, sa, a, length=13.0, spread=0.36, base_gy=None, lamp_y=0.0, col=(255, 238, 190)):
        """A 3D depth-tested headlight cone: a soft fan from the lamp forward; each ray stops at building walls."""
        gy0 = (base_gy if base_gy is not None else self.w.ground_y(x, y)) + 0.16
        x0, z0 = x - ca * 0.20, y - sa * 0.20                    # the cone's apex sits 20 cm behind the lamp, so it leaves the lens already spread
        length += 0.35
        w_ = length * spread * BEAM_WIDEN
        pts = []
        hilly = self.w.hilly
        th = self.w.th
        tg = self._tgt
        nr = BEAM_RAYS if (x - tg[0]) ** 2 + (y - tg[1]) ** 2 < BEAM_NEAR2 else 2        # beyond ~45 m a beam is a few pixels wide: two segments are enough
        for k in range(nr + 1):
            f = 2.0 * k / nr - 1.0                              # -1 .. 1 across the beam
            ex, ey = ca * length + sa * w_ * f, sa * length - ca * w_ * f
            el = math.hypot(ex, ey)
            if self.og:                                         # walls do not move: reuse the clip until the car moves ~0.5 m or turns ~2 degrees
                key = (round(x * 2.0), round(y * 2.0), round(ex * 2.0), round(ey * 2.0), round(gy0))
                hit = self._beam_hits.get(key)
                if hit is None:
                    if len(self._beam_hits) > 8000:
                        self._beam_hits.clear()
                    hit = self._beam_hits[key] = self._clip(x, y, ex / el, ey / el, el, gy0)
            else:
                hit = el
            k_ = max(0.0, hit - 0.35) / el                      # stop just short of the wall
            wx, wz = x + ex * k_, y + ey * k_
            wy = (th(wx, wz) + 0.16) if hilly else gy0
            pts.append((wx, wy, wz, 1.0 if hit >= el else 0.55 * k_))
        a0 = int(min(255, a * 0.42))
        if a0 <= 0:
            return
        q = self._beam_q
        for (x1, y1, z1, f1), (x2, y2, z2, f2) in zip(pts, pts[1:]):
            a1 = int(a0 * 0.35 * (1.0 - f1)) if f1 < 1.0 else 0
            a2 = int(a0 * 0.35 * (1.0 - f2)) if f2 < 1.0 else 0
            self._root(q, x0, gy0 + lamp_y, z0, a0, ca, sa, (x1, y1, z1), a1, (x2, y2, z2), a2, col[0], col[1], col[2])   # from the lamp's height, landing on the ground

    def _hero_occluders(self, sim, hero, x, y, ca, sa, reach):
        """Gather nearby vehicles (OBBs), pedestrians (circles), and static props/trees (circles) in front of the hero car."""
        obbs = []
        circs = []
        mx, my = x + ca * (reach * 0.5), y + sa * (reach * 0.5)
        r_check = reach * 0.65 + 5.0
        r_check2 = r_check * r_check
        dims = vehicles.DIMS
        for c in sim.traffic.cars:
            dx, dy = c.x - mx, c.y - my
            if dx * dx + dy * dy <= r_check2:
                d = dims[c.kind]
                obbs.append((c.x, c.y, math.cos(c.h), math.sin(c.h), d[0] * 0.5, d[1] * 0.5))
        for b in sim.bodies:
            if b is hero or not b.alive or b.exploded:
                continue
            dx, dy = b.x - mx, b.y - my
            if dx * dx + dy * dy <= r_check2:
                d = dims[b.kind]
                obbs.append((b.x, b.y, math.cos(b.h), math.sin(b.h), d[0] * 0.5, d[1] * 0.5))
        for p in sim.peds.list:
            dx, dy = p.x - mx, p.y - my
            if dx * dx + dy * dy <= r_check2:
                circs.append((p.x, p.y, 0.38))
        pgrid = getattr(self.w, "pgrid", None)
        if pgrid is not None:
            cg = getattr(self.w, "cg", 16.0)
            bgy = hero.az if hero.az is not None else self.w.ground_y(x, y)
            x0, x1 = int((mx - r_check) // cg), int((mx + r_check) // cg)
            y0, y1 = int((my - r_check) // cg), int((my + r_check) // cg)
            for cx in range(x0, x1 + 1):
                for cy in range(y0, y1 + 1):
                    for px_, py_, pr_, plo_, phi_ in pgrid.get((cx, cy), ()):
                        if plo_ <= bgy + 1.5 and phi_ >= bgy + 0.3:
                            dx, dy = px_ - mx, py_ - my
                            if dx * dx + dy * dy <= r_check2:
                                circs.append((px_, py_, max(0.24, min(0.75, pr_))))
        return obbs, circs

    @staticmethod
    def _clip_dynamic(ox, oy, dx, dy, best, obbs, circs):
        """Clip ray (ox, oy) + t*(dx, dy) against vehicle OBBs and ped/tree/post circles."""
        for cx, cy, rad in circs:
            vx, vy = cx - ox, cy - oy
            proj = vx * dx + vy * dy
            if proj <= 0.0 or proj >= best + rad:
                continue
            d2 = vx * vx + vy * vy - proj * proj
            rr = rad * rad
            if d2 < rr:
                t = proj - math.sqrt(rr - d2)
                if 0.15 < t < best:
                    best = t
        for cx, cy, ca, sa, hl, hw in obbs:
            rx0, ry0 = ox - cx, oy - cy
            lx0 = rx0 * ca + ry0 * sa
            ly0 = -rx0 * sa + ry0 * ca
            ldx = dx * ca + dy * sa
            ldy = -dx * sa + dy * ca
            if abs(ldx) < 1e-7:
                if abs(lx0) > hl:
                    continue
                txmin, txmax = -1e9, 1e9
            else:
                inv = 1.0 / ldx
                t1, t2 = (-hl - lx0) * inv, (hl - lx0) * inv
                txmin, txmax = (t1, t2) if t1 < t2 else (t2, t1)
            if abs(ldy) < 1e-7:
                if abs(ly0) > hw:
                    continue
                tymin, tymax = -1e9, 1e9
            else:
                inv = 1.0 / ldy
                t1, t2 = (-hw - ly0) * inv, (hw - ly0) * inv
                tymin, tymax = (t1, t2) if t1 < t2 else (t2, t1)
            tmin = txmin if txmin > tymin else tymin
            tmax = txmax if txmax < tymax else tymax
            if tmax >= tmin and 0.15 < tmin < best:
                best = tmin
        return best

    def _og_arrays(self, cell):
        """The walls of one grid cell as numpy columns (ax, ay, ex, ey, top); the walls never move, so each cell is converted once."""
        cache = self.__dict__.setdefault("_og_np", {})
        arr = cache.get(cell)
        if arr is None:
            w = self.og.get(cell)
            if w:
                m = np.array(w, dtype=np.float64)
                arr = (m[:, 0], m[:, 1], m[:, 2] - m[:, 0], m[:, 3] - m[:, 1], m[:, 4])
            else:
                arr = ()
            cache[cell] = arr
        return arr

    def _hero_walls(self, x0, z0, dx, dy, el):
        """The wall columns (ax, ay, ex, ey, top) of every grid cell the hero beam's bounding box touches, or None."""
        ex_, ey_ = x0 + dx * el, z0 + dy * el
        cx0, cx1 = math.floor(min(x0, float(ex_.min())) / OG), math.floor(max(x0, float(ex_.max())) / OG)
        cy0, cy1 = math.floor(min(z0, float(ey_.min())) / OG), math.floor(max(z0, float(ey_.max())) / OG)
        cols = [self._og_arrays((gx, gz)) for gx in range(cx0, cx1 + 1) for gz in range(cy0, cy1 + 1)]
        cols = [c for c in cols if c]
        if not cols:
            return None
        return tuple(np.concatenate([c[i] for c in cols]) for i in range(5))

    def _hero_hits(self, x0, z0, dx, dy, el, gy0, obbs, circs):
        """How far each hero-beam ray (origin x0, z0; unit directions dx, dy; lengths el) travels before a building wall, a vehicle, a pedestrian,
        a tree or a post stops it: _clip and _clip_dynamic for all rays at once (rays x walls / circles / boxes as numpy arrays)."""
        if fastpath.HAVE:
            walls = self._hero_walls(x0, z0, dx, dy, el) if self.og else None
            if walls is None:
                walls = (_NO_F, _NO_F, _NO_F, _NO_F, _NO_F)
            return fastpath.hero_hits(x0, z0, dx, dy, el, gy0, *walls,
                                      np.asarray(obbs, dtype=np.float64).reshape(-1, 6) if obbs else _NO_6,
                                      np.asarray(circs, dtype=np.float64).reshape(-1, 3) if circs else _NO_3)
        hit = el.copy()
        if self.og:
            ex_, ey_ = x0 + dx * el, z0 + dy * el
            cx0, cx1 = math.floor(min(x0, float(ex_.min())) / OG), math.floor(max(x0, float(ex_.max())) / OG)
            cy0, cy1 = math.floor(min(z0, float(ey_.min())) / OG), math.floor(max(z0, float(ey_.max())) / OG)
            cols = [self._og_arrays((gx, gz)) for gx in range(cx0, cx1 + 1) for gz in range(cy0, cy1 + 1)]
            cols = [c for c in cols if c]
            if cols:
                ax, ay, sx, sy, top = (np.concatenate([c[i] for c in cols]) for i in range(5))
                keep = top >= gy0 + 0.5
                if keep.any():
                    ax, ay, sx, sy = ax[keep], ay[keep], sx[keep], sy[keep]
                    den = dx[:, None] * sy[None, :] - dy[:, None] * sx[None, :]
                    ok = np.abs(den) >= 1e-9
                    den = np.where(ok, den, 1.0)
                    t = ((ax - x0) * sy - (ay - z0) * sx)[None, :] / den
                    u = ((ax - x0)[None, :] * dy[:, None] - (ay - z0)[None, :] * dx[:, None]) / den
                    ok &= (t > 0.0) & (t < el[:, None]) & (u >= 0.0) & (u <= 1.0)
                    hit = np.minimum(hit, np.where(ok, t, np.inf).min(axis=1))
        if circs:
            c = np.array(circs, dtype=np.float64)
            vx, vy = c[:, 0][None, :] - x0, c[:, 1][None, :] - z0
            proj = vx * dx[:, None] + vy * dy[:, None]
            d2 = vx * vx + vy * vy - proj * proj
            rr = (c[:, 2] * c[:, 2])[None, :]
            ok = (proj > 0.0) & (d2 < rr)
            t = proj - np.sqrt(np.where(ok, rr - d2, 0.0))
            ok &= (t > 0.15)
            hit = np.minimum(hit, np.where(ok, t, np.inf).min(axis=1))
        if obbs:
            o = np.array(obbs, dtype=np.float64)
            cxs, cys, cas, sas, hls, hws = (o[:, i][None, :] for i in range(6))
            rx0, ry0 = x0 - cxs, z0 - cys
            lx0 = rx0 * cas + ry0 * sas
            ly0 = -rx0 * sas + ry0 * cas
            ldx = dx[:, None] * cas + dy[:, None] * sas
            ldy = -dx[:, None] * sas + dy[:, None] * cas
            okx, oky = np.abs(ldx) >= 1e-7, np.abs(ldy) >= 1e-7
            invx = 1.0 / np.where(okx, ldx, 1.0)
            invy = 1.0 / np.where(oky, ldy, 1.0)
            t1, t2 = (-hls - lx0) * invx, (hls - lx0) * invx
            txmin, txmax = np.minimum(t1, t2), np.maximum(t1, t2)
            t1, t2 = (-hws - ly0) * invy, (hws - ly0) * invy
            tymin, tymax = np.minimum(t1, t2), np.maximum(t1, t2)
            inx = np.abs(lx0) <= hls
            iny = np.abs(ly0) <= hws
            txmin, txmax = np.where(okx, txmin, -1e9), np.where(okx, txmax, 1e9)
            tymin, tymax = np.where(oky, tymin, -1e9), np.where(oky, tymax, 1e9)
            valid = (okx | inx) & (oky | iny)
            tmin, tmax = np.maximum(txmin, tymin), np.minimum(txmax, tymax)
            valid &= (tmax >= tmin) & (tmin > 0.15)
            hit = np.minimum(hit, np.where(valid, tmin, np.inf).min(axis=1))
        return hit

    # ---- headlight beams as GPU spot lights (gl3d.spotLight): the CPU only casts the rays; the shader paints the cone ----
    def _spot_add(self, x0, z0, lamp_y, ca, sa, a, length, spread, gy0, col, obbs, circs, npc):
        """Queue one headlight spot for this frame (the nearest MAX_SPOTS go to the shaders in _spot_flush)."""
        length, spread = length * BEAM_LONG, spread * BEAM_WIDE      # every vehicle: 50% longer, 35% wider (spread is the half width per metre, so it shrinks as the length grows)
        a_ = (min(255.0, a * 0.74) if not npc else min(255.0, a * 0.42)) / 255.0
        if a_ <= 0.004:
            return
        sp = self._spot_new
        vx, vy = self._vel
        if npc and sp:
            q = sp[-1]
            if q["npc"] and abs(q["ca"] - ca) + abs(q["sa"] - sa) < 0.02 and (q["x"] - x0) ** 2 + (q["z"] - z0) ** 2 < 6.0:
                q["half"] = 0.5 * math.hypot(q["x"] - x0, q["z"] - z0)             # the car's second lamp: one spot entry, the shader draws both cones
                q["x"], q["z"] = 0.5 * (q["x"] + x0), 0.5 * (q["z"] + z0)
                return
        sp.append(dict(x=x0, z=z0, y=gy0 + lamp_y, gy0=gy0, ca=ca, sa=sa, inten=a_, length=length, spread=spread, col=col, obbs=obbs, circs=circs, half=0.0,
                       npc=npc, vx=vx, vy=vy))

    def _spot_flush(self, tgt, dt, tint_div=1.0):
        """Pick the nearest spots, cast their rays (16 per spot, numba when available) and hand them to the shaders."""
        sp = self._spot_new
        self._spot_new = []
        if not sp:
            gl3d.set_spots(())
            return
        tx, tz = tgt
        hero = [q for q in sp if not q["npc"]]
        rest = sorted((q for q in sp if q["npc"]), key=lambda q: (q["x"] - tx) ** 2 + (q["z"] - tz) ** 2)
        out = []
        fs = 2.0 * np.arange(16) / 15.0 - 1.0
        for q in (hero + rest)[:MAX_SPOTS]:
            ca, sa = q["ca"], q["sa"]
            x0, z0 = q["x"] + q["vx"] * dt, q["z"] + q["vy"] * dt                  # the shaders draw next frame: move the lamp to where the car will be
            length, spread = q["length"], q["spread"]
            w_ = length * spread
            exs, eys = ca * length + sa * w_ * fs, sa * length - ca * w_ * fs
            els = np.hypot(exs, eys)
            dxs, dys = exs / els, eys / els
            if self.og or q["obbs"] or q["circs"]:
                if q["npc"] and not fastpath.HAVE:                                   # numpy path: 8 rays, interpolated, to keep the CPU cost down
                    sel = np.arange(0, 16, 2)
                    h8 = self._hero_hits(x0, z0, dxs[sel], dys[sel], els[sel], q["gy0"], q["obbs"], q["circs"])
                    hits = np.interp(np.arange(16), sel, h8)
                else:
                    hits = self._hero_hits(x0, z0, dxs, dys, els, q["gy0"], q["obbs"], q["circs"])
            else:
                hits = els
            hf = np.minimum(1.0, hits / els)
            if not q["npc"]:
                for _ in range(4):                                                    # 1-2-1 blur of the reach across neighbouring rays (soft shadow edges)
                    hs = hf.copy()
                    hf[1:-1] = np.minimum(1.0, 0.25 * hs[:-2] + 0.5 * hs[1:-1] + 0.25 * hs[2:])
            c = q["col"]
            out.append((x0, q["y"], z0, length, ca, sa, spread, q["inten"] * 1.0, (c[0] / 255.0, c[1] / 255.0, c[2] / 255.0), hf.tolist(), q["half"]))
        gl3d.set_spots(out)

    def _hero_beam_r(self, x, y, ca, sa, a, length, spread, base_gy, lamp_y, obbs, circs, col=(255, 242, 204)):
        if not GPU_BEAMS:
            return self._hero_beam(x, y, ca, sa, a, length, spread, base_gy, lamp_y, obbs, circs, col)
        bike = length < 30.0                                          # the player's own lamps: the same cones as every other vehicle (no car / person shadows)
        self._beam_r(None, x, y, ca, sa, a, 10.0 if bike else 13.0, 0.30 if bike else 0.36, base_gy, lamp_y, col)

    def _beam_r(self, cam, x, y, ca, sa, a, length=13.0, spread=0.36, base_gy=None, lamp_y=0.0, col=(255, 238, 190)):
        if not GPU_BEAMS:
            return self._beam(cam, x, y, ca, sa, a, length, spread, base_gy, lamp_y, col)
        gy0 = (base_gy if base_gy is not None else self.w.ground_y(x, y)) + 0.16
        self._spot_add(x - ca * 0.20, y - sa * 0.20, lamp_y, ca, sa, a, length + 0.35, spread, gy0, col, None, None, True)

    def _hero_beam(self, x, y, ca, sa, a, length, spread, base_gy, lamp_y, obbs, circs, col=(255, 242, 204)):
        """Single focused 3D shadow-casting hero headlight beam: same cone shape, terrain-hugging light
        that casts crisp shadows behind buildings, cars, pedestrians, trees, and posts."""
        gy0 = (base_gy if base_gy is not None else self.w.ground_y(x, y)) + 0.15
        x0, z0 = x - ca * 0.20, y - sa * 0.20                    # apex 20 cm behind the lamp: the beam leaves the lens already spread
        length += 0.32
        w_ = length * spread * BEAM_WIDEN
        n_rays = HERO_BEAM_RAYS
        ground_y = self.w.ground_y
        rays = []
        cast = []
        fs = 2.0 * np.arange(n_rays + 1) / n_rays - 1.0
        exs, eys = ca * length + sa * w_ * fs, sa * length - ca * w_ * fs
        els = np.hypot(exs, eys)
        dxs, dys = exs / els, eys / els
        hits = self._hero_hits(x0, z0, dxs, dys, els, gy0, obbs, circs)
        for f, dx, dy, el, hit in zip(fs.tolist(), dxs.tolist(), dys.tolist(), els.tolist(), hits.tolist()):
            cast.append([f, dx, dy, el, hit])
        for _ in range(4):                                     # 1-2-1 blur of the reach across neighbouring rays: soft, blended edges where the beam meets things
            hs = [r[4] for r in cast]
            for k in range(1, len(cast) - 1):
                cast[k][4] = min(cast[k][3], 0.25 * hs[k - 1] + 0.5 * hs[k] + 0.25 * hs[k + 1])
        for f, dx, dy, el, hit in cast:
            blocked = hit < el - 0.05
            reach_k = max(0.0, hit - (0.08 if blocked else 0.0))
            ang_k = 0.02 + 0.98 * (max(0.0, math.cos(f * 1.5707963)) ** 2.0)          # bell-shaped across the beam: no visible edge or ray seams, two lamps merge into one pool
            # Midpoint + endpoint rings (2 ground_y samples per ray) for smooth terrain hugging at low CPU cost
            d1 = reach_k * 0.48
            m1x, m1z = x0 + dx * d1, z0 + dy * d1
            m1y = ground_y(m1x, m1z) + 0.14
            nd1 = d1 / el
            f1 = (1.0 - nd1) ** 1.35 if not blocked else max(0.22, (1.0 - nd1 * 0.78) ** 1.15)
            m2x, m2z = x0 + dx * reach_k, z0 + dy * reach_k
            m2y = ground_y(m2x, m2z) + 0.14
            nd2 = reach_k / el
            f2 = 0.0 if not blocked else max(0.18, (1.0 - nd2 * 0.82) ** 1.15)
            rays.append((m1x, m1y, m1z, f1, m2x, m2y, m2z, f2, ang_k, blocked))
        base_a = min(255.0, a * 0.74)
        if base_a <= 1.0:
            return
        q = self._beam_q
        cr, cg, cb = col
        for r1, r2 in zip(rays, rays[1:]):
            ax, ay, az, fa, cx_, cy_, cz_, fc, ang1, blk1 = r1
            bx, by, bz, fb, dx_, dy_, dz_, fd, ang2, blk2 = r2
            aa = int(base_a * ang1 * fa)
            ab = int(base_a * ang2 * fb)
            ac = int(base_a * ang1 * fc)
            ad = int(base_a * ang2 * fd)
            self._root(q, x0, gy0 + lamp_y, z0, int(base_a * ang1), ca, sa, (ax, ay, az), aa, (bx, by, bz), ab, cr, cg, cb, a0b=int(base_a * ang2))
            mx_, my_, mz_ = (ax + bx + cx_ + dx_) * 0.25, (ay + by + cy_ + dy_) * 0.25, (az + bz + cz_ + dz_) * 0.25
            am = int((aa + ab + ac + ad) * 0.25 + 0.5)          # four triangles round the middle: one diagonal per strip would show as thin spokes
            q.append((mx_, my_, mz_, am, ax, ay, az, aa, cx_, cy_, cz_, ac, cr, cg, cb))
            q.append((mx_, my_, mz_, am, cx_, cy_, cz_, ac, dx_, dy_, dz_, ad, cr, cg, cb))
            q.append((mx_, my_, mz_, am, dx_, dy_, dz_, ad, bx, by, bz, ab, cr, cg, cb))
            q.append((mx_, my_, mz_, am, bx, by, bz, ab, ax, ay, az, aa, cr, cg, cb))
            # Lit contact splash on the front face of an object blocking both adjacent rays
            if blk1 and blk2:
                sa1 = int(min(165, base_a * 0.62 * ang1 * fc))
                sa2 = int(min(165, base_a * 0.62 * ang2 * fd))
                q.append((cx_, cy_, cz_, sa1, cx_, cy_ + 0.9, cz_, 0, dx_, dy_ + 0.9, dz_, 0, cr, cg, cb))
                q.append((cx_, cy_, cz_, sa1, dx_, dy_ + 0.9, dz_, 0, dx_, dy_, dz_, sa2, cr, cg, cb))

    _LAMP_GEOM = {}

    def _lights(self, cam, x, y, h, kind, ppm, dark, braking, rear_heading=None, far=False, reversing=False,
                base_gy=None, headlights=True, hero_sim=None, hero_body=None, skip_glows=False, draw_beam=True):
        ca, sa = math.cos(h), math.sin(h)
        geom = self._LAMP_GEOM.get(kind)
        if geom is None:
            L, W = vehicles.DIMS[kind][0] * 0.5, vehicles.DIMS[kind][1] * 0.5
            lamp_y = max(0.45, vehicles.DIMS[kind][3] - 0.3)
            name = vehicles.IDS[kind]
            if carmesh.has(name):
                head_x, head_y, head_z, tail_x, tail_y, tail_z = carmesh.lamp_positions(name)
            else:
                head_x = head_y = head_z = tail_x = tail_y = tail_z = None
            mesh_head = head_x is not None                       # the cab model's measured lamp (in its own frame), not the default at the rig's front
            head_x = head_x if head_x is not None else L
            head_y = head_y if head_y is not None else lamp_y
            head_z = head_z if head_z is not None else W * 0.7
            tail_x = tail_x if tail_x is not None else -L
            tail_y = tail_y if tail_y is not None else lamp_y
            tail_z = tail_z if tail_z is not None else W * 0.7
            if kind in vehicles.RIGS:
                rig = vehicles.RIGS[kind]
                tail_y, tail_z = rig.lamp[1:3]
                if mesh_head:
                    head_x += rig.shift                         # the cab model's own frame: its front is `shift` ahead of the rig's middle, not on the tank
                tail_x = rig.hitch - rig.length                  # the tail lamps are on the trailer's rear
            is_artic = (kind in vehicles.RIGS) or (kind == vehicles.ARTIC_BUS)
            geom = self._LAMP_GEOM[kind] = (head_x, head_y, head_z, tail_x, tail_y, tail_z,
                                            kind in vehicles.BIKES, kind == vehicles.HELI, is_artic)
        head_x, head_y, head_z, tail_x, tail_y, tail_z, is_bike, is_heli, is_artic = geom
        bgy = base_gy if base_gy is not None else self.w.ground_y(x, y)
        a = 150 * dark
        hc = self._head_col(kind)
        hcg = tuple(min(255, int(c * 0.4 + 153)) for c in hc)          # glow: the same temperature, a little whiter
        hl = self.__dict__.setdefault("_hl", [])                   # lamps remembered for next frame's wet-surface reflections
        lit_tail = (headlights or braking) and not is_heli
        if len(hl) < 160 and (headlights or lit_tail) and not is_heli:
            if is_bike:
                if headlights:
                    hl.append((x + ca * head_x * 0.85, bgy + 0.95, y + sa * head_x * 0.85, ca, sa, 1.0))
                hl.append((x + ca * tail_x * 0.9, bgy + 0.6, y + sa * tail_x * 0.9, -ca, -sa, 0.0))
            else:
                for s_ in (-1, 1):
                    if headlights:
                        hl.append((x + ca * head_x - sa * s_ * head_z, bgy + head_y, y + sa * head_x + ca * s_ * head_z, ca, sa, 1.0))
                    hl.append((x + ca * tail_x - sa * s_ * tail_z, bgy + tail_y, y + sa * tail_x + ca * s_ * tail_z, -ca, -sa, 0.0))
        if is_bike:                                                 # two-wheelers: a single lamp and tail light on the centre line
            lamp_y = 0.95 if vehicles.EXTRA[kind] != "kick" else 0.9
            hx, hy = x + ca * (head_x * 0.85), y + sa * (head_x * 0.85)
            if headlights:
                if hero_sim is not None:
                    obbs, circs = (None, None) if GPU_BEAMS else self._hero_occluders(hero_sim, hero_body, x, y, ca, sa, 24.0)
                    self._hero_beam_r(hx, hy, ca, sa, a, 24.0, 0.47, bgy, lamp_y, obbs, circs, hc)
                elif draw_beam:
                    self._beam_r(cam, hx, hy, ca, sa, a, 10.0, 0.30, bgy, lamp_y=lamp_y, col=hc)
                if not skip_glows:
                    self._glow(cam, hx + ca * 0.05, hy + sa * 0.05, lamp_y, 0.8 * ppm, hcg, a * 1.4, bgy, True)
            if not skip_glows:
                tx, ty = x + ca * (tail_x * 0.9), y + sa * (tail_x * 0.9)
                self._glow(cam, tx - ca * 0.05, ty - sa * 0.05, 0.6, (1.8 if braking else 1.0) * ppm, (255, 20, 20), a * (1.6 if braking else 0.7), bgy, True)
            return
        if is_artic:
            tx, ty, rc, rs = self._tail(x, y, h, kind, rear_heading)
        else:
            tx, ty, rc, rs = x + ca * tail_x, y + sa * tail_x, ca, sa
        if is_heli:
            if not skip_glows:
                self._glow(cam, tx, ty, tail_y, 2.2 * ppm, (255, 20, 20), a * (1.6 if braking else 0.7), bgy, True)
            return
        if far and hero_sim is None:                                # beyond 65 m: crisp front/rear glows, cone only within 85 m
            if headlights:
                if draw_beam:                                       # one cone per headlamp, starting at the lamp itself
                    for s in (-1, 1):
                        self._beam_r(cam, x + ca * (head_x - 0.10) - sa * s * head_z, y + sa * (head_x - 0.10) + ca * s * head_z, ca, sa, a * 0.7, 13.0, 0.36, bgy, lamp_y=head_y, col=hc)
                if not skip_glows:
                    self._glow(cam, x + ca * (head_x + 0.06), y + sa * (head_x + 0.06), head_y, 1.5 * ppm, hcg, a * 1.4, bgy, True)
            if not skip_glows:
                if headlights or braking:
                    self._glow(cam, tx - rc * 0.06, ty - rs * 0.06, tail_y, (3.2 if braking else 1.9) * ppm, (255, 20, 20), a * (1.6 if braking else 0.7), bgy, True)
                if reversing:
                    self._glow(cam, tx - rc * 0.06, ty - rs * 0.06, tail_y, 1.2 * ppm, (245, 248, 255), a * 1.1, bgy, True)
            return
        obbs = circs = None
        if hero_sim is not None and headlights and not GPU_BEAMS:
            obbs, circs = self._hero_occluders(hero_sim, hero_body, x, y, ca, sa, 36.0)
        for s in (-1, 1):
            hx, hy = x + ca * head_x - sa * s * head_z, y + sa * head_x + ca * s * head_z
            if headlights:
                bx_, by_ = hx - ca * 0.10, hy - sa * 0.10                  # the beam leaves from inside the lamp housing, not from the bumper's edge
                if hero_sim is not None:
                    self._hero_beam_r(bx_, by_, ca, sa, a, 36.0, 0.54, bgy, head_y, obbs, circs, hc)
                elif draw_beam:
                    self._beam_r(cam, bx_, by_, ca, sa, a, base_gy=bgy, lamp_y=head_y, col=hc)
                if not skip_glows:
                    self._glow(cam, hx + ca * 0.06, hy + sa * 0.06, head_y, 0.9 * ppm, hcg, a * 1.4, bgy, True)
            if not skip_glows:
                rtx, rty = tx - rc * 0.06 - rs * s * tail_z, ty - rs * 0.06 + rc * s * tail_z
                if headlights or braking:
                    self._glow(cam, rtx, rty, tail_y,
                               (2.2 if braking else 1.2) * ppm, (255, 20, 20), a * (1.6 if braking else 0.7), bgy, True)
                if reversing:
                    self._glow(cam, rtx, rty, tail_y,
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
