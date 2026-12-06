"""Selfie: key P.  The camera swings round in front of the avatar at eye level, the avatar blurts a catchy phrase,
and a burst of frames is saved to selfies/<date-time>/frame_NNN.jpg.  The world is drawn with a short view distance
(cheap city overview beyond it), over a procedural sky: clouds by day, stars and moon at night."""
from texts import TXT
import math
import os
import random
import time

import pyray as rl

import font
import vehicles
import poi

V3 = rl.Vector3
UP = V3(0, 1, 0)
DUR = 2.6
SHOTS = 10
FOVY = 68.0
VIEW = 150.0                                         # metres of full-detail world around the avatar

PHRASES = [TXT("selfie.0001"), TXT("selfie.0002"), TXT("selfie.0003"), TXT("selfie.0004"), TXT("selfie.0005"),
           TXT("selfie.0006"), TXT("selfie.0007"), TXT("selfie.0008"), TXT("selfie.0009"), TXT("selfie.0010")]


def _mix(a, b, k):
    return tuple(int(a[i] + (b[i] - a[i]) * k) for i in range(3))


MOON_AZ = 2.2                                             # fixed moon azimuth (rad)

class Selfie:
    def __init__(self, root):
        self.root = os.path.join(root, "selfies")
        self.t = None
        self.dir = None
        self.n = 0
        self.rng = random.Random(5)
        self.clouds = [(self.rng.uniform(0, math.tau), self.rng.uniform(0.1, 0.85), self.rng.uniform(0.8, 1.9),
                        [(self.rng.uniform(-1, 1), self.rng.uniform(-0.3, 0.3), self.rng.uniform(0.5, 1.0)) for _ in range(5)]) for _ in range(30)]
        # cartoon shape: puffs in a row, biggest in the middle, all resting on one flat base line
        self.clouds = [(az, el, sz, sorted((ox, 0.0, (0.6 + 0.4 * (1 - abs(ox))) * r) for ox, _oy, r in puffs)) for az, el, sz, puffs in self.clouds]
        self.stars = [(self.rng.uniform(0, math.tau), self.rng.uniform(0.05, 0.9), self.rng.uniform(0.4, 1.0)) for _ in range(190)]
        self.phrase = ""
        self.cam = None
        self.flash = 0.0
        self.saved_dir = ""

    @property
    def active(self):
        return self.t is not None

    def start(self, sim, lik_id, say):
        wk = sim.walker
        if self.active or sim.mode != "foot" or wk is None or wk.health <= 0:
            return False
        self.t, self.n = 0.0, 0
        stamp = time.strftime("%Y%m%d_%H%M%S")
        self.dir = os.path.join(self.root, "selfie_" + stamp)
        self.phrase = f"{self.rng.choice(PHRASES)} {poi.tail_for(lik_id, self.rng)}"
        say(self.phrase, wk.x, wk.y)
        return True

    def camera(self, sim, world):
        """-> (Camera3D, rect) looking at the avatar's face from slightly to one side."""
        wk = sim.walker
        s = self.t / DUR
        ang = wk.h + math.sin(s * 3.1) * 0.55 + 0.1
        d = 1.35 + 0.25 * math.sin(s * 2.0)
        az = wk.az if wk.az is not None else world.ground_y(wk.x, wk.y)
        px, pz = wk.x + math.cos(ang) * d, wk.y + math.sin(ang) * d
        eye = az + 1.62 + 0.08 * math.sin(s * 5.0)
        cam = rl.Camera3D(V3(px, eye, pz), V3(wk.x, az + 1.52, wk.y), UP, FOVY, rl.CAMERA_PERSPECTIVE)
        rect = (wk.x - VIEW, wk.y - VIEW, wk.x + VIEW, wk.y + VIEW)
        return cam, rect

    def tunnel(self, world, o):
        """-> (blend 0..1, heading) when o is down in a covered road underpass: 0 -> 1 over the first 10% of its length, back over the last 10%."""
        best = (0.0, 0.0)
        for u in getattr(world, "underpass", None) or ():
            path = u.get("_camera_path")
            if path is None:
                P = u.get("camera_pts", u["pts"])
                if len(P) < 2:
                    continue
                roof = u.get("camera_roof", u["roof"])
                cum = [0.0]
                for (ax, ay), (bx, by) in zip(P, P[1:]):
                    cum.append(cum[-1] + math.hypot(bx - ax, by - ay))
                xs, ys = zip(*P)
                r = u["hw"]
                path = u["_camera_path"] = (min(xs) - r, min(ys) - r, max(xs) + r, max(ys) + r, P, roof, cum)
            x0, y0, x1, y1, P, roof, cum = path
            if not (x0 <= o.x <= x1 and y0 <= o.y <= y1):
                continue
            L = cum[-1]
            if L < 1.0:
                continue
            for i, ((ax, ay), (bx, by)) in enumerate(zip(P, P[1:])):
                dx, dy = bx - ax, by - ay
                l2 = dx * dx + dy * dy or 1e-9
                t = max(0.0, min(1.0, ((o.x - ax) * dx + (o.y - ay) * dy) / l2))
                if math.hypot(o.x - ax - dx * t, o.y - ay - dy * t) < u["hw"] and o.az is not None and o.az < roof[i] - 2.0:
                    sd = cum[i] + t * (cum[i + 1] - cum[i])
                    k = max(0.0, min(1.0, min(sd, L - sd) / (0.1 * L)))
                    if k > best[0]:
                        hd = math.atan2(dy, dx)
                        if math.cos(o.h - hd) < 0:                 # face the way the avatar goes
                            hd += math.pi
                        best = (k, hd)
        return best

    def tunnel_cam(self, cam, o, world, dt):
        """Top view -> low wide 3rd-person view through a covered underpass (under its ceiling), blended by tunnel()."""
        k, hd = self.tunnel(world, o)
        k_ = getattr(self, "tk_", 0.0)
        k_ += (k - k_) * (-math.expm1(-8.0 * dt))          # just smooths the step at the mouths
        self.tk_ = k_
        if k_ < 1e-3:
            return cam
        d = (hd - getattr(self, "th_", hd) + math.pi) % math.tau - math.pi
        self.th_ = getattr(self, "th_", hd) + d * (-math.expm1(-3.0 * dt))
        h = self.th_
        az = o.az if o.az is not None else world.ground_y(o.x, o.y)
        P = (o.x - math.cos(h) * 7.0, az + 2.7, o.y - math.sin(h) * 7.0)      # 4.4 m headroom: well under the ceiling
        T = (o.x + math.cos(h) * 3.0, az + 1.0, o.y + math.sin(h) * 3.0)
        p, t = cam.position, cam.target
        s = k_ * k_ * (3 - 2 * k_)
        m = lambda a, b: a + (b - a) * s
        return rl.Camera3D(V3(m(p.x, P[0]), m(p.y, P[1]), m(p.z, P[2])), V3(m(t.x, T[0]), m(t.y, T[1]), m(t.z, T[2])),
                           UP, m(cam.fovy, FOVY * 1.12), rl.CAMERA_PERSPECTIVE)

    def chase(self, sim, world, dt):
        """Street-level chase camera: slightly behind and above the avatar or car."""
        o = sim.car if sim.mode == "car" else sim.walker
        tgt = o.h
        d = (tgt - getattr(self, "cy_", tgt) + math.pi) % math.tau - math.pi
        self.cy_ = getattr(self, "cy_", tgt) + d * (-math.expm1(-5.0 * dt))
        h = self.cy_
        az_tgt = o.az if o.az is not None else world.ground_y(o.x, o.y)
        az = getattr(self, "ch_az_", None)
        if az is None or abs(az_tgt - az) > 6.0:
            az = az_tgt
        else:
            az += (az_tgt - az) * (-math.expm1(-10.0 * dt))
        self.ch_az_ = az
        heli = sim.mode == "car" and sim.car is not None and sim.car.kind in vehicles.FLY
        length = vehicles.DIMS[o.kind][0] if sim.mode == "car" else 0.0
        back, up, ahead = (17.0, 8.5, 5.0) if heli else (max(8.0, length * 0.9), 5.0, 3.0) if sim.mode == "car" else (4.5, 3.6, 2.0)
        tunnel, _ = self.tunnel(world, o) if not heli else (0.0, 0.0)
        smooth = getattr(self, "ch_tunnel_", 0.0)
        smooth += (tunnel - smooth) * (-math.expm1(-8.0 * dt))
        self.ch_tunnel_ = smooth
        up -= 2.3 * smooth
        h += getattr(self, "look_yaw", 0.0)                # mouse free-look orbit (0 when the mouse steers)
        lp = getattr(self, "look_pitch", 0.0)
        up += max(lp, 0.0) * back
        lift = max(-lp, 0.0) * 30.0                     # mouse up: the camera tilts up towards the sky
        ind = getattr(o, "indoor", None)
        px, pz = o.x - math.cos(h) * back, o.y - math.sin(h) * back
        cy_ = az + up
        if ind is not None:                                # in the mall: its own walls and ceiling
            px, pz = ind.cam_fit(px, pz)
            cy_ = min(cy_, az + ind.cam_top(px, pz))        # under the mall's ceiling (lower in the corridors and doors)
        cam = rl.Camera3D(V3(px, cy_, pz), V3(o.x + math.cos(h) * ahead, az + 0.4 + 0.6 * smooth + lift, o.y + math.sin(h) * ahead), UP, FOVY, rl.CAMERA_PERSPECTIVE)
        self.cam = cam
        f = VIEW * 1.35 * (2.0 if heli else 1.0)           # matches main.py streaming ring; FarView + buildinglod seamlessly cover beyond
        return cam, (o.x - f, o.y - f, o.x + f, o.y + f)

    _CLOUD_DISC = None

    @classmethod
    def _cloud_disc_id(cls):
        if cls._CLOUD_DISC is None:
            n = 64
            img = rl.gen_image_color(n, n, rl.Color(255, 255, 255, 0))
            for j in range(n):
                dy = (j + 0.5) / n * 2.0 - 1.0
                for i in range(n):
                    dx = (i + 0.5) / n * 2.0 - 1.0
                    d = math.hypot(dx, dy)
                    if d <= 0.94:
                        a = 255
                    elif d < 1.0:
                        a = int(255 * (1.0 - d) / 0.06)
                    else:
                        continue
                    rl.image_draw_pixel(img, i, j, rl.Color(255, 255, 255, a))
            tex = rl.load_texture_from_image(img)
            rl.unload_image(img)
            rl.set_texture_filter(tex, rl.TEXTURE_FILTER_BILINEAR)
            cls._CLOUD_DISC = tex
        return cls._CLOUD_DISC.id

    def sky(self, cam, dark, hour, t, sw, sh, cloud=0.0, rain=0.0, simple=False):
        """Gradient + clouds / stars, drawn before the 3D pass; returns the horizon screen y."""
        import raylib as RL
        # Fast inline horizon projection (avoids rl.get_world_to_screen CFFI alloc)
        p_, q_, up_ = cam.position, cam.target, cam.up
        fx_, fy_, fz_ = q_.x - p_.x, q_.y - p_.y, q_.z - p_.z
        fl_ = math.sqrt(fx_ * fx_ + fy_ * fy_ + fz_ * fz_) or 1.0
        fx_, fy_, fz_ = fx_ / fl_, fy_ / fl_, fz_ / fl_
        rx_ = fy_ * up_.z - fz_ * up_.y
        ry_ = fz_ * up_.x - fx_ * up_.z
        rz_ = fx_ * up_.y - fy_ * up_.x
        rn_ = math.sqrt(rx_ * rx_ + ry_ * ry_ + rz_ * rz_) or 1.0
        rx_, ry_, rz_ = rx_ / rn_, ry_ / rn_, rz_ / rn_
        ux_, uy_, uz_ = ry_ * fz_ - rz_ * fy_, rz_ * fx_ - rx_ * fz_, rx_ * fy_ - ry_ * fx_
        fpx_ = (sh * 0.5) / math.tan(math.radians(cam.fovy) * 0.5)
        yaw = math.atan2(fz_, fx_)
        dx_, dz_ = math.cos(yaw) * 4000.0, math.sin(yaw) * 4000.0
        zc_ = dx_ * fx_ + dz_ * fz_
        hz_raw = sh * 0.5 - ((dx_ * ux_ + dz_ * uz_) * (fpx_ / zc_)) if zc_ > 0.1 else -3.0 * sh
        hz = max(-3.0 * sh, min(4.0 * sh, hz_raw))   # true horizon: sky objects hang off it
        hy = int(max(sh * 0.15, min(sh * 0.9, hz)))
        dusk = 1.0 - abs(dark - 0.5) * 2.0 if 0.0 < dark < 1.0 else 0.0
        top = _mix(_mix((60, 120, 215), (230, 120, 90), dusk * 0.5), (6, 8, 26), dark)
        hor = _mix(_mix((190, 220, 245), (255, 175, 120), dusk * 0.8), (28, 34, 70), dark)
        ov = min(1.0, max(cloud, rain))
        if ov > 0.01:
            top = _mix(top, _mix((76, 84, 96), (12, 16, 26), dark), ov * 0.82)
            hor = _mix(hor, _mix((132, 140, 152), (28, 34, 48), dark), ov * 0.85)
        rl.draw_rectangle_gradient_v(0, 0, sw, hy, rl.Color(*top, 255), rl.Color(*hor, 255))
        rl.draw_rectangle(0, hy, sw, sh - hy, rl.Color(*hor, 255))
        if simple:
            return hy
        hfov = 2 * math.atan(math.tan(math.radians(cam.fovy) / 2) * sw / sh)
        ppr = sw / (2 * math.tan(hfov / 2))                           # pixels per radian near the centre
        def sx(az):
            d = (az - yaw + math.pi) % math.tau - math.pi
            return None if abs(d) > hfov * 0.7 else sw / 2 + math.tan(d) * ppr
        def ey(el):                                               # screen y of an elevation (el*0.6 rad above the horizon)
            return hz - math.tan(el * 0.6) * ppr
        c4, v2, tc = RL.rlColor4ub, RL.rlVertex2f, RL.rlTexCoord2f
        if dark > 0.35:
            a = int(255 * min(1.0, (dark - 0.35) * 2.0))
            RL.rlSetTexture(0)
            RL.rlBegin(RL.RL_QUADS)
            yaw_ = yaw
            hfov_lim = hfov * 0.7
            hsw = sw * 0.5
            tau_, pi_ = math.tau, math.pi
            sin_, tan_ = math.sin, math.tan
            t2 = t * 2.0
            stars_t = getattr(self, "_stars_t", None)
            if stars_t is None:
                stars_t = self._stars_t = [(az, math.tan(el * 0.6), br, 1.4 if br > 0.8 else 1.0, az * 9.0) for az, el, br in self.stars]
            for az, tan_el, br, rr, ph in stars_t:
                d = (az - yaw_ + pi_) % tau_ - pi_
                if -hfov_lim <= d <= hfov_lim:
                    y = hz - tan_el * ppr
                    if -4.0 < y < hy:
                        x = hsw + tan_(d) * ppr
                        tw = 0.6 + 0.4 * sin_(t2 + ph)
                        c4(255, 255, 235, int(a * br * tw))
                        v2(x - rr, y - rr); v2(x - rr, y + rr); v2(x + rr, y + rr); v2(x + rr, y - rr)
            RL.rlEnd()
            mx = sx(MOON_AZ)                                      # fixed spot in the world sky: only turning the camera moves it on screen
            if mx is not None:
                my = int(ey(0.6))
                r = int(sh * 0.11)                                # cartoonishly big
                rl.draw_circle_gradient(rl.Vector2(int(mx), my), r * 2.6, rl.Color(200, 215, 255, int(70 * a / 255)), rl.Color(200, 215, 255, 0))
                rl.draw_circle(int(mx), my, r, rl.Color(244, 242, 220, a))
                for cx, cy, cr in ((-0.35, -0.25, 0.22), (0.30, 0.1, 0.16), (-0.1, 0.38, 0.12)):   # craters
                    rl.draw_circle(int(mx + cx * r), int(my + cy * r), int(cr * r), rl.Color(214, 212, 190, a))
        night = min(1.0, max(0.0, dark - 0.45) / 0.45)                              # cartoon clouds: outline, shaded body, bright top, flat bottom
        top_rgb = _mix(_mix((255, 255, 255), (255, 226, 196), dusk), (92, 102, 140), night)
        body_rgb = _mix(_mix((206, 218, 238), (236, 158, 150), dusk), (50, 58, 92), night)
        line_rgb = _mix(_mix((118, 146, 192), (160, 92, 108), dusk), (26, 30, 56), night)
        if ov > 0.01:
            top_rgb = _mix(top_rgb, _mix((116, 124, 136), (34, 40, 54), night), ov * 0.90)
            body_rgb = _mix(body_rgb, _mix((68, 76, 88), (20, 24, 36), night), ov * 0.92)
            line_rgb = _mix(line_rgb, _mix((40, 46, 58), (12, 14, 24), night), ov * 0.92)
        vis_clouds = []
        for az, el, sz, puffs in self.clouds:
            x = sx(az + t * 0.004)
            if x is None:
                continue
            base = ey(el) + 20 * sz
            if base - 80 * sz > hy + 40:
                continue
            pc = [(x + ox * 90 * sz, r * 40 * sz) for ox, _oy, r in puffs]
            vis_clouds.append((pc, pc[0][0], pc[-1][0], base, min(r for _x, r in pc) * 1.2))
        if vis_clouds:
            # 1) Outline + body flat-bottom slabs (untextured quads)
            # 2) Outline + body + lit-top puffs (4-vert textured disc quads = 10x fewer CFFI calls)
            disc_id = self._cloud_disc_id()
            for grow, rgb in ((3.0, line_rgb), (0.0, body_rgb)):
                RL.rlSetTexture(0)
                RL.rlBegin(RL.RL_QUADS)
                c4(rgb[0], rgb[1], rgb[2], 255)
                for _pc, x0, x1, base, hb in vis_clouds:
                    rx0, ry0, rx1, ry1 = x0 - grow, base - hb - grow, x1 + grow, base + grow
                    v2(rx0, ry0); v2(rx0, ry1); v2(rx1, ry1); v2(rx1, ry0)
                RL.rlEnd()
                RL.rlSetTexture(disc_id)
                RL.rlBegin(RL.RL_QUADS)
                c4(rgb[0], rgb[1], rgb[2], 255)
                for pc, _x0, _x1, base, _hb in vis_clouds:
                    for px, r in pc:
                        rr = r + grow
                        cy_ = base - r
                        tc(0.0, 0.0); v2(px - rr, cy_ - rr)
                        tc(0.0, 1.0); v2(px - rr, cy_ + rr)
                        tc(1.0, 1.0); v2(px + rr, cy_ + rr)
                        tc(1.0, 0.0); v2(px + rr, cy_ - rr)
                RL.rlEnd()
            RL.rlSetTexture(disc_id)
            RL.rlBegin(RL.RL_QUADS)
            c4(top_rgb[0], top_rgb[1], top_rgb[2], 255)
            for pc, _x0, _x1, base, _hb in vis_clouds:
                for px, r in pc:
                    rr = r * 0.78
                    cx_ = px - r * 0.08
                    cy_ = base - r * 1.22
                    tc(0.0, 0.0); v2(cx_ - rr, cy_ - rr)
                    tc(0.0, 1.0); v2(cx_ - rr, cy_ + rr)
                    tc(1.0, 1.0); v2(cx_ + rr, cy_ + rr)
                    tc(1.0, 0.0); v2(cx_ + rr, cy_ - rr)
            RL.rlEnd()
            RL.rlSetTexture(0)
            # Subtle dark rain curtains hanging beneath storm clouds when raining
            if rain > 0.15:
                RL.rlBegin(RL.RL_QUADS)
                rc = _mix((96, 108, 124), (24, 30, 44), night)
                ra = int(52 * rain)
                for _pc, x0, x1, base, _hb in vis_clouds:
                    drop_h = max(35.0, (hy - base) * 0.55)
                    c4(rc[0], rc[1], rc[2], ra); v2(x0 + 8, base); v2(x1 - 8, base)
                    c4(rc[0], rc[1], rc[2], 0);  v2(x1 - 24, base + drop_h); v2(x0 - 8, base + drop_h)
                RL.rlEnd()
        return hy

    def haze(self, hy, dark, sw, rain=0.0, cloud=0.0):
        """Subtle far-clip blend at the horizon; fades out when 3D isotropic rain haze is active."""
        ov = min(1.0, max(cloud * 0.5, rain))
        a = int(110 * max(0.2, 1.0 - ov * 0.75))
        c = _mix((200, 215, 230), (30, 36, 70), dark)
        if ov > 0.01:
            c = _mix(c, _mix((142, 152, 166), (26, 32, 46), dark), ov * 0.8)
        rl.draw_rectangle_gradient_v(0, hy - 55, sw, 55, rl.Color(*c, 0), rl.Color(*c, a))
        rl.draw_rectangle_gradient_v(0, hy, sw, 40, rl.Color(*c, a), rl.Color(*c, 0))

    def overlay(self, sw, sh):
        """Phone-style frame, caption and the flash of a shot."""
        rl.draw_rectangle_lines_ex(rl.Rectangle(10, 10, sw - 20, sh - 20), 6, rl.Color(255, 255, 255, 190))
        wpx = font.measure_text(self.phrase, 34)
        font.draw_text(self.phrase, sw // 2 - wpx // 2 + 2, sh - 92, 34, rl.Color(0, 0, 0, 200))
        font.draw_text(self.phrase, sw // 2 - wpx // 2, sh - 94, 34, rl.Color(255, 240, 150, 255))
        if self.flash > 0:
            rl.draw_rectangle(0, 0, sw, sh, rl.Color(255, 255, 255, int(150 * self.flash)))

    def advance(self, dt):
        """Call once per frame; returns True on frames that must be saved AFTER end_drawing's draw (see take)."""
        self.t += dt
        self.flash = max(0.0, self.flash - dt * 6.0)
        due = self.t >= (self.n + 1) * (DUR - 0.2) / (SHOTS + 1) and self.n < SHOTS
        if self.t >= DUR:
            self.t = None
        return due

    def take(self, tex=None):
        """Save one selfie.  Call after the frame is complete (the world lives in the offscreen buffer `tex`, the window's own
        framebuffer is not what the player sees), as a polaroid JPEG."""
        if self.dir is None:
            self.n += 1
            return
        try:
            os.makedirs(self.dir, exist_ok=True)
        except OSError:
            self.n += 1
            return
        try:
            if tex is not None:
                img = rl.load_image_from_texture(tex)
                rl.image_flip_vertical(img)
            else:
                img = rl.load_image_from_screen()
            rl.image_format(img, rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8)
            w, h = img.width, img.height
            raw = bytes(rl.ffi.buffer(img.data, w * h * 4))
            rl.unload_image(img)
            from PIL import Image
            polaroid(Image.frombytes("RGBA", (w, h), raw).convert("RGB")).save(
                os.path.join(self.dir, f"frame_{self.n:03d}.jpg"), "JPEG", quality=92)
        except Exception as e:               # a failed photo must never take the game down
            print("[selfie] save failed:", e)
        self.n += 1
        self.flash = 1.0
        self.saved_dir = self.dir


def polaroid(im):
    """Instant-film look: warm faded tint, soft vignette, white frame with a thick bottom border and 'Скопје 242' inscribed."""
    from PIL import Image, ImageDraw, ImageFont, ImageEnhance
    import numpy as np
    w, h = im.size
    a = np.asarray(im, dtype=np.float32) / 255.0
    a = 0.06 + a * 0.90                                             # lifted blacks, softer whites
    a *= np.array([1.05, 1.00, 0.90], dtype=np.float32)             # warm tint
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    r = np.hypot((xx - w / 2) / (w / 2), (yy - h / 2) / (h / 2))
    a *= (1.0 - 0.28 * np.clip(r - 0.55, 0.0, 1.0) ** 1.5)[..., None]   # vignette
    im = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))
    im = ImageEnhance.Color(im).enhance(0.88)
    side = max(12, w // 28)
    bottom = side * 4
    out = Image.new("RGB", (w + 2 * side, h + side + bottom), (250, 248, 242))
    out.paste(im, (side, side))
    d = ImageDraw.Draw(out)
    try:
        f = ImageFont.truetype(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "fonts", "Oswald-SemiBold.ttf"), int(bottom * 0.5))
    except OSError:
        f = ImageFont.load_default()
    txt = "Скопје 242"
    tw = d.textlength(txt, font=f)
    d.text(((out.width - tw) / 2, h + side + bottom * 0.2), txt, font=f, fill=(70, 62, 55))
    return out
