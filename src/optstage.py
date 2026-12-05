"""Live interactive 3D/2D game stage for the settings menu (v2 — high-res Skopje boulevard).

Renders a crisp 960x540 Raylib 3D RenderTexture viewport with:
- Detailed Skopje boulevard: multi-lane asphalt with wear tracks, crosswalk,
  kerbstones, tiled sidewalks, street lamps with dusk/night light cones & pools,
  layered trees, and multi-story Skopje buildings with lit windows & balconies.
- Layered Vodno mountain silhouette + illuminated Millennium Cross + clouds.
- Iconic Zastava Yugo by default (or player's current car in-game) with clickable
  ◀ / ▶ and auto-cycling through iconic Skopje vehicles and all playable heroes.
- Smooth, jitter-free 3D hero using characterart's real idle (12), 8-frame walk
  cycle (20..27), and combat (4) poses grounded cleanly on the sidewalk.
- Live setting-linked visuals: gloss clearcoat shader, 24h sky/sun/moon, smog,
  exhaust plumes, headlights/taillights, sirens, lane-assist, cones, DOF, shake,
  plus contextual 2D telemetry (24h rush-hour curve, 7-band audio mixer, display
  loupe, theme studio, and player dossier).
"""
import math

import pyray as rl

import characters as C
import clock as clk_mod
import font
import gl3d
import settings as S
import smog as smog_mod
import vehicles as V

CD = "cond"
_RT_W, _RT_H = 960, 540

# Iconic Skopje vehicles starting with Zastava Yugo! (kind_index, color_code)
_SHOWCASE_CARS = (
    (0, 1),    # Zastava Yugo
    (1, 3),    # Golf Dvojka
    (7, 2),    # Fico
    (9, 5),    # Zastava 101 Skala
    (5, 0),    # Taxi Zlatna Zolta
    (3, 4),    # Lada Niva
    (4, 0),    # Mercedes 190
    (26, 0),   # BMW E36 Bavarka
    (29, 0),   # Mercedes G Politichar
    (42, 0),   # Tesla Elon
)

_SPEECH_SAMPLES = (
    ("Добар ден, комшија!", "Убав ден денес во Скопје.", "Извинете, каде е плоштадот?"),
    ("Еј друже, пази малце!", "Пак гужва на Партизанска…", "Ајде бе, зелена е!"),
    ("Абе глеј кај возиш, бе!", "Шо ти е филмот денес?!", "Ај бегај таму, жими сѐ!"),
)

_CHAR_KEYS = frozenset({
    "peds", "aggro", "speech_freq", "voice_colour", "lang",
    "character_detail", "faces_on", "faces_mesh", "faces_size",
})
_AUDIO_KEYS = frozenset({
    "vol_master", "vol_sfx", "vol_engine", "vol_traffic",
    "vol_ambient", "vol_speech", "vol_radio", "voice", "speech_speed",
    "voice_on", "voice_mic_i", "voice_mode", "voice_ptt",
    "voice_gain", "voice_vad", "voice_vol", "voice_quality",
})
_CLOCK_KEYS = frozenset({"hour", "time_speed", "traffic", "smog", "smog_level"})


class Spring:
    """Critically damped harmonic oscillator (Game Programming Gems 4 / Thomas Lowe).
    Frame-rate independent, zero overshoot, interruptible mid-motion without pops."""
    __slots__ = ("x", "v", "omega")

    def __init__(self, x=0.0, omega=12.0):
        self.x = float(x)
        self.v = 0.0
        self.omega = float(omega)

    def step(self, target, dt):
        dt = max(0.0, min(0.05, float(dt)))
        w = self.omega
        x0 = self.x - float(target)
        e = math.exp(-w * dt)
        self.x = float(target) + (x0 + (self.v + w * x0) * dt) * e
        self.v = (self.v - w * (self.v + w * x0) * dt) * e
        return self.x

    def snap(self, x):
        self.x = float(x)
        self.v = 0.0


def _lerp(a, b, t):
    return a + (b - a) * t


def _mix_col(c0, c1, t, a=255):
    t = max(0.0, min(1.0, float(t)))
    return rl.Color(
        int(c0[0] + (c1[0] - c0[0]) * t),
        int(c0[1] + (c1[1] - c0[1]) * t),
        int(c0[2] + (c1[2] - c0[2]) * t),
        int(a),
    )


def _sky_palette(hour):
    """Returns (dark, zenith_rgb, horizon_rgb, sun_rgb, sun_vec3, elev) for hour 0..24."""
    h = hour % 24.0
    dark = clk_mod._lerp(clk_mod._DARK, h)
    ang = (h - 6.0) / 13.0 * math.pi
    elev = math.sin(ang) if 5.5 <= h <= 19.5 else -0.3
    sun_x = math.cos(ang) * 0.85
    sun_y = max(0.10, elev)
    sun_z = -0.45
    n = math.sqrt(sun_x * sun_x + sun_y * sun_y + sun_z * sun_z) or 1.0
    sun_v = (sun_x / n, sun_y / n, sun_z / n)

    low = 1.0 - min(1.0, max(0.0, elev) / 0.45)
    zen_day = (_lerp(56, 62, low), _lerp(124, 68, low), _lerp(214, 134, low))
    hor_day = (_lerp(182, 252, low), _lerp(214, 142, low), _lerp(244, 88, low))
    zen = (_lerp(zen_day[0], 8, dark), _lerp(zen_day[1], 12, dark), _lerp(zen_day[2], 28, dark))
    hor = (_lerp(hor_day[0], 24, dark), _lerp(hor_day[1], 30, dark), _lerp(hor_day[2], 54, dark))
    sunc = (_lerp(255, 255, low), _lerp(246, 162, low), _lerp(212, 86, low))
    return dark, zen, hor, sunc, sun_v, elev


def _perf_score(cfg):
    w, h = S.RESOLUTIONS[max(0, min(len(S.RESOLUTIONS) - 1, cfg["resolution"]))]
    res_k = min(1.6, (w * h) / (1920.0 * 1080.0))
    aa_cost = (0, 12, 5, 16)[max(0, min(3, cfg["aa"]))]
    det_cost = (12, 24, 38)[max(0, min(2, cfg["detail"]))]
    ch_cost = (4, 9, 15)[max(0, min(2, cfg["character_detail"]))]
    gloss_c = 7 if cfg["car_gloss"] else 0
    dof_c = 14 if cfg["dof"] else 0
    pop_c = int(6 * cfg.traffic_mult + 5 * cfg.ped_mult)
    raw = (det_cost + ch_cost + aa_cost + gloss_c + dof_c) * (0.55 + 0.45 * res_k) + pop_c
    return max(8, min(100, int(raw)))


class Stage:
    """Manages the high-res 960x540 live 3D RenderTexture viewport & contextual telemetry."""

    def __init__(self, cfg, game_ctx=None):
        self.cfg = cfg
        self.ctx = game_ctx or {}
        self.t = 0.0
        self.rt = None
        self.car_mod = None
        self.car_key = None
        self.ped_mods = {}
        self.ped_atlas = None
        self.ped_key = None
        self.ok_3d = False

        # Car & Hero showcase cycler (defaults to Zastava Yugo from title, or player's car in-game)
        self.car_idx = 0
        self.custom_car = None
        sim = self.ctx.get("sim")
        if sim is not None and getattr(sim, "car", None) is not None:
            k = getattr(sim.car, "kind", 0)
            c = getattr(sim.car, "color", 1)
            if 0 <= k < len(V.NAMES):
                self.custom_car = (int(k), int(c))
        self.hero_idx = int(cfg.get("lik", 0)) % max(1, len(C.LIKOVI))
        self.auto_cycle = (self.custom_car is None)
        self.cycle_t = 0.0
        self._btn_rects = {}

        # Camera springs
        self.yaw = Spring(0.58, omega=7.5)
        self.pitch = Spring(0.24, omega=7.5)
        self.dist = Spring(6.3, omega=8.5)
        self.target_x = Spring(0.0, omega=8.5)
        self.target_y = Spring(0.88, omega=8.5)
        self.fov = Spring(38.0, omega=8.0)

        # User orbit drag state
        self.orbit_offset = 0.0
        self.orbit_pitch = 0.0
        self.dragging = False
        self._last_mx = 0.0
        self._last_my = 0.0

        # Audio pulse levels & trauma
        self.bus_pulse = {k: 0.0 for k in ("vol_master", "vol_sfx", "vol_engine", "vol_traffic",
                                           "vol_ambient", "vol_speech", "vol_radio")}
        self.shake_trauma = 0.0
        self.sim_hour = float(cfg.get("hour", 17.0))
        self._last_cfg_hour = float(cfg.get("hour", 17.0))
        self.bubble_t = 0.0
        self.bubble_idx = 0

        self._init_rt()

    def _init_rt(self):
        try:
            self.rt = rl.load_render_texture(_RT_W, _RT_H)
            if self.rt and self.rt.id > 0:
                rl.set_texture_filter(self.rt.texture, rl.TEXTURE_FILTER_BILINEAR)
                self.ok_3d = True
        except Exception:  # noqa: BLE001
            self.rt = None
            self.ok_3d = False

    def _pick_car_spec(self):
        if self.custom_car is not None:
            return self.custom_car
        return _SHOWCASE_CARS[self.car_idx % len(_SHOWCASE_CARS)]

    def car_name(self):
        k, _c = self._pick_car_spec()
        return V.NAMES[k] if 0 <= k < len(V.NAMES) else "Zastava Yugo"

    def hero_name(self):
        i = self.hero_idx % max(1, len(C.LIKOVI))
        return C.LIKOVI[i][1] if C.LIKOVI else "Херој"

    def step_car(self, delta):
        self.custom_car = None
        self.car_idx = (self.car_idx + delta) % len(_SHOWCASE_CARS)
        self.auto_cycle = False
        self.cycle_t = 0.0

    def step_hero(self, delta):
        self.hero_idx = (self.hero_idx + delta) % max(1, len(C.LIKOVI))
        self.auto_cycle = False
        self.cycle_t = 0.0

    def _ensure_car(self, cfg):
        if not self.ok_3d:
            return
        kind, color = self._pick_car_spec()
        key = (kind, color, bool(cfg.get("car_gloss", True)))
        if key == self.car_key and self.car_mod is not None:
            return
        if self.car_mod is not None:
            gl3d.free_model(self.car_mod)
            self.car_mod = None
        try:
            gl3d.gloss_frame(rl.Vector3(0.0, 2.0, 6.0), float(cfg["hour"]), 0.0,
                             None, bool(cfg["car_gloss"]), float(cfg["car_gloss_k"]))
            self.car_mod = gl3d.car_model(kind, color, steer_wheels=False)
            self.car_key = key
        except Exception:  # noqa: BLE001
            self.car_mod = None
            self.car_key = None

    def _ensure_ped(self, cfg):
        if not self.ok_3d:
            return
        lik = self.hero_idx % max(1, len(C.LIKOVI))
        tier = max(1, min(3, int(cfg.get("character_detail", 2)) + 1))
        key = (lik, tier)
        if key == self.ped_key and self.ped_mods:
            return
        self._free_ped()
        try:
            self.ped_atlas = gl3d.ped_atlas(tier)
            # Load real smooth poses: 12 = calm idle, 20..27 = 8-frame walk cycle, 4 = punch
            for fr in (12, 4, 20, 21, 22, 23, 24, 25, 26, 27):
                arrays, _grip = gl3d.ped_visual(100 + lik, 0, fr, 0, tier)
                m = gl3d.make_model(*arrays)
                if self.ped_atlas is not None:
                    gl3d.set_texture(m, self.ped_atlas)
                self.ped_mods[fr] = m
            self.ped_key = key
        except Exception:  # noqa: BLE001
            self._free_ped()

    def _free_ped(self):
        for m in self.ped_mods.values():
            gl3d.free_model(m)
        self.ped_mods.clear()
        if self.ped_atlas is not None:
            try:
                rl.unload_texture(self.ped_atlas)
            except Exception:  # noqa: BLE001
                pass
            self.ped_atlas = None
        self.ped_key = None

    def close(self):
        if self.car_mod is not None:
            gl3d.free_model(self.car_mod)
            self.car_mod = None
        self._free_ped()
        if self.rt is not None:
            try:
                rl.unload_render_texture(self.rt)
            except Exception:  # noqa: BLE001
                pass
            self.rt = None
        self.ok_3d = False

    def pulse_audio(self, key):
        if key in self.bus_pulse:
            self.bus_pulse[key] = 1.0
        elif key in ("voice", "speech_speed", "voice_vol", "voice_gain"):
            self.bus_pulse["vol_speech"] = 1.0

    def trigger_shake(self):
        self.shake_trauma = 1.0

    def handle_input(self, rect, m, dt, aud=None):
        """Handle clickable car/hero cycler buttons AND drag-to-orbit inside the 3D viewport."""
        rx, ry, rw, rh = rect
        inside = rx <= m.x < rx + rw and ry <= m.y < ry + rh
        pressed = rl.is_mouse_button_pressed(rl.MOUSE_BUTTON_LEFT)

        if pressed and inside:
            for name, (bx, by, bw, bh) in self._btn_rects.items():
                if bx <= m.x < bx + bw and by <= m.y < by + bh:
                    if name == "car_prev":
                        self.step_car(-1)
                    elif name == "car_next":
                        self.step_car(1)
                    elif name == "hero_prev":
                        self.step_hero(-1)
                    elif name == "hero_next":
                        self.step_hero(1)
                    elif name == "auto":
                        self.auto_cycle = not self.auto_cycle
                        self.cycle_t = 0.0
                    if aud is not None:
                        aud.play("tick", 0.5, 1.1)
                    return True
            self.dragging = True
            self._last_mx, self._last_my = m.x, m.y

        if not rl.is_mouse_button_down(rl.MOUSE_BUTTON_LEFT):
            self.dragging = False
        if self.dragging:
            dx = m.x - self._last_mx
            dy = m.y - self._last_my
            self._last_mx, self._last_my = m.x, m.y
            self.orbit_offset += dx * 0.011
            self.orbit_pitch = max(-0.18, min(0.55, self.orbit_pitch + dy * 0.007))
            return True
        return False

    def update(self, cfg, cur_key, cat, dt):
        dt = max(0.001, min(0.05, float(dt)))
        self.t += dt

        # Gentle auto-cycle through iconic Skopje cars & heroes every 8 seconds
        if self.auto_cycle:
            self.cycle_t += dt
            if self.cycle_t >= 8.0:
                self.cycle_t = 0.0
                if (cat == 2) or (cur_key in _CHAR_KEYS):
                    self.hero_idx = (self.hero_idx + 1) % max(1, len(C.LIKOVI))
                else:
                    self.car_idx = (self.car_idx + 1) % len(_SHOWCASE_CARS)

        cfg_h = float(cfg.get("hour", 17.0))
        if abs(cfg_h - self._last_cfg_hour) > 1e-4:
            self.sim_hour = cfg_h
            self._last_cfg_hour = cfg_h
        elif cur_key == "time_speed":
            spd = S.TIME_SPEEDS[max(0, min(len(S.TIME_SPEEDS) - 1, cfg["time_speed"]))]
            self.sim_hour = (self.sim_hour + dt * spd * 0.45) % 24.0
        else:
            self.sim_hour = cfg_h

        for k in self.bus_pulse:
            self.bus_pulse[k] = max(0.0, self.bus_pulse[k] - dt * 2.2)
        if cur_key == "shake" and self.shake_trauma < 0.25:
            self.shake_trauma = 0.65
        self.shake_trauma = max(0.0, self.shake_trauma - dt * 1.6)

        freq = S.SPEECH_FREQ[max(0, min(len(S.SPEECH_FREQ) - 1, cfg.get("speech_freq", 3)))]
        self.bubble_t += dt * max(0.25, freq)
        if self.bubble_t > 2.8:
            self.bubble_t = 0.0
            self.bubble_idx = (self.bubble_idx + 1) % 3

        # Smooth spring camera framing
        char_focus = (cat == 2) or (cur_key in _CHAR_KEYS)
        if char_focus:
            want_tx, want_ty = 3.8, 1.05
            want_dist = 3.3 / max(0.55, min(1.5, cfg.get("zoom_walk", 1.0) * 0.85 + 0.15)) if cur_key == "zoom_walk" else 3.25
            want_pitch = 0.16 + self.orbit_pitch
            want_yaw = 0.42 + math.sin(self.t * 0.42) * 0.35 + self.orbit_offset
            want_fov = 36.0
        else:
            want_tx, want_ty = 0.0, 0.86
            z_car = float(cfg.get("zoom_car", 1.0))
            if cur_key == "zoom_car":
                want_dist = 7.4 / max(0.45, min(2.2, z_car))
                want_pitch = 0.44 + self.orbit_pitch
                want_yaw = 0.58 + self.t * 0.24 + self.orbit_offset
            elif cur_key == "zoom_walk":
                want_tx, want_ty = 3.8, 1.02
                want_dist = 4.6 / max(0.45, min(2.2, float(cfg.get("zoom_walk", 1.0))))
                want_pitch = 0.36 + self.orbit_pitch
                want_yaw = 0.42 + self.orbit_offset
            elif cur_key in ("lane_assist", "lane_assist_str", "steer_sens", "road_crews"):
                want_dist = 6.2
                want_pitch = 0.30 + self.orbit_pitch
                want_yaw = math.pi + 0.10 * math.sin(self.t * 1.2) + self.orbit_offset
            elif cur_key in ("car_gloss", "car_gloss_k"):
                want_dist = 5.1
                want_pitch = 0.22 + self.orbit_pitch
                want_yaw = 0.55 + self.t * 0.42 + self.orbit_offset
            else:
                want_dist = 6.2
                want_pitch = 0.24 + self.orbit_pitch
                want_yaw = 0.58 + self.t * 0.24 + self.orbit_offset
            want_fov = 38.0

        self.target_x.step(want_tx, dt)
        self.target_y.step(want_ty, dt)
        self.dist.step(want_dist, dt)
        self.pitch.step(want_pitch, dt)
        self.yaw.step(want_yaw, dt)
        self.fov.step(want_fov, dt)

        if self.ok_3d and not (cat == 5 and cur_key in _AUDIO_KEYS):
            self._render_3d(cfg, cur_key, cat)

    def _draw_building(self, bx, bz, bw, bh, bd, dark, seed):
        """Detailed Skopje brutalist/modern facade with balconies, cornice, and lit windows."""
        # Subtle warm/cool architectural concrete variation
        base_d = (146 + (seed * 17) % 28, 138 + (seed * 13) % 24, 128 + (seed * 11) % 22)
        base_n = (30 + (seed * 5) % 12, 33 + (seed * 7) % 12, 44 + (seed * 9) % 14)
        body_c = _mix_col(base_d, base_n, dark)
        trim_c = _mix_col((112, 108, 102), (22, 24, 34), dark)
        shop_c = _mix_col((82, 86, 94), (20, 22, 30), dark)

        # Main tower + ground-floor shopfront + roof parapet
        rl.draw_cube(rl.Vector3(bx, bh * 0.5, bz), bw, bh, bd, body_c)
        rl.draw_cube(rl.Vector3(bx, 1.1, bz), bw + 0.14, 2.2, bd + 0.14, shop_c)
        rl.draw_cube(rl.Vector3(bx, bh + 0.18, bz), bw + 0.28, 0.36, bd + 0.28, trim_c)

        # Street-facing side (+x for left buildings, -x for right buildings)
        face_x = bx + (bw * 0.5 + 0.04 if bx < 0 else -bw * 0.5 - 0.04)
        floors = max(2, int((bh - 2.4) // 2.3))
        cols = max(2, int(bd // 1.9))
        for fl in range(floors):
            fy = 3.1 + fl * 2.25
            if fy > bh - 0.8:
                break
            # Concrete balcony slab
            rl.draw_cube(rl.Vector3(face_x, fy - 0.72, bz), 0.34, 0.16, bd * 0.84, trim_c)
            for ci in range(cols):
                wz = bz - (cols - 1) * 0.78 + ci * 1.56
                lit = ((seed + fl * 5 + ci * 3) % 3) != 0
                if dark > 0.32 and lit:
                    warm = ((seed + fl + ci) % 2) == 0
                    wc = rl.Color(255, 220, 134, 235) if warm else rl.Color(186, 222, 255, 225)
                else:
                    wc = _mix_col((78, 102, 128), (18, 22, 34), dark)
                rl.draw_cube(rl.Vector3(face_x, fy, wz), 0.06, 1.12, 0.96, wc)

    def _draw_lamp(self, lx, lz, dark):
        """Skopje boulevard street lamp with warm sodium light cone & ground pool at dusk/night."""
        side = -1.0 if lx < 0 else 1.0
        pole_c = _mix_col((68, 72, 78), (26, 28, 36), dark)
        rl.draw_cylinder(rl.Vector3(lx, 0.12, lz), 0.06, 0.09, 5.2, 8, pole_c)
        # Arm reaching over the road
        arm_x = lx - side * 0.75
        rl.draw_cube(rl.Vector3(arm_x, 5.25, lz), 1.55, 0.09, 0.09, pole_c)
        bulb_x = lx - side * 1.42
        bulb_c = rl.Color(255, 224, 142, 255) if dark > 0.28 else rl.Color(210, 214, 220, 255)
        rl.draw_cube(rl.Vector3(bulb_x, 5.18, lz), 0.42, 0.10, 0.24, bulb_c)
        if dark > 0.28:
            a_pool = int(68 * dark)
            # Glowing bulb halo + soft warm sodium pool on the asphalt (never occludes the car!)
            rl.draw_sphere(rl.Vector3(bulb_x, 5.12, lz), 0.34, rl.Color(255, 222, 130, int(115 * dark)))
            rl.draw_cylinder(rl.Vector3(bulb_x, 0.012, lz), 2.8, 2.8, 0.01, 18, rl.Color(255, 198, 108, a_pool))

    def _draw_tree(self, tx, tz, dark, seed):
        """Layered Skopje boulevard tree with subtle breeze sway."""
        sway = math.sin(self.t * 1.1 + seed) * 0.05
        trunk_c = _mix_col((88, 66, 48), (28, 22, 18), dark)
        rl.draw_cylinder(rl.Vector3(tx, 0.12, tz), 0.13, 0.19, 2.2, 8, trunk_c)
        c1 = _mix_col((62, 108, 56), (16, 30, 18), dark)
        c2 = _mix_col((78, 124, 64), (22, 38, 22), dark)
        rl.draw_sphere(rl.Vector3(tx + sway, 2.85, tz), 1.12, c1)
        rl.draw_sphere(rl.Vector3(tx + 0.55 + sway, 2.55, tz + 0.4), 0.78, c2)
        rl.draw_sphere(rl.Vector3(tx - 0.50 + sway, 2.60, tz - 0.35), 0.82, c1)
        rl.draw_sphere(rl.Vector3(tx + sway * 1.3, 3.45, tz + 0.1), 0.72, c2)

    def _render_3d(self, cfg, cur_key, cat):
        self._ensure_car(cfg)
        self._ensure_ped(cfg)

        hour = self.sim_hour
        dark, zen, hor, sunc, sun_v, elev = _sky_palette(hour)

        d = max(2.2, self.dist.x)
        cy = self.target_y.x + math.sin(self.pitch.x) * d
        ch = math.cos(self.pitch.x) * d
        cx = self.target_x.x + math.sin(self.yaw.x) * ch
        cz = math.cos(self.yaw.x) * ch

        shk = float(cfg.get("shake", 1.0)) * (self.shake_trauma ** 2) * (0.28 if cur_key == "shake" else 0.0)
        sx_off = math.sin(self.t * 47.0) * shk
        sy_off = math.cos(self.t * 53.0) * shk * 0.7

        cam = rl.Camera3D(
            rl.Vector3(cx + sx_off, max(0.45, cy + sy_off), cz),
            rl.Vector3(self.target_x.x + sx_off * 0.4, self.target_y.x + sy_off * 0.4, 0.0),
            rl.Vector3(0.0, 1.0, 0.0),
            self.fov.x,
            rl.CAMERA_PERSPECTIVE,
        )

        try:
            gl3d.gloss_frame(cam.position, hour, dark, sun_v,
                             bool(cfg.get("car_gloss", True)),
                             float(cfg.get("car_gloss_k", 1.0)))
        except Exception:  # noqa: BLE001
            pass

        rl.begin_texture_mode(self.rt)
        rl.clear_background(_mix_col(zen, zen, 0.0))

        # ---- 2D Atmospheric Sky Dome + Clouds + Layered Vodno + Millennium Cross
        mid_sky = (_lerp(zen[0], hor[0], 0.48), _lerp(zen[1], hor[1], 0.48), _lerp(zen[2], hor[2], 0.48))
        rl.draw_rectangle_gradient_v(0, 0, _RT_W, int(_RT_H * 0.42),
                                     rl.Color(int(zen[0]), int(zen[1]), int(zen[2]), 255),
                                     rl.Color(int(mid_sky[0]), int(mid_sky[1]), int(mid_sky[2]), 255))
        rl.draw_rectangle_gradient_v(0, int(_RT_H * 0.42), _RT_W, int(_RT_H * 0.58),
                                     rl.Color(int(mid_sky[0]), int(mid_sky[1]), int(mid_sky[2]), 255),
                                     rl.Color(int(hor[0]), int(hor[1]), int(hor[2]), 255))

        # Sun / Moon orb + subtle drifting clouds
        orb_x = int(_RT_W * (0.14 + 0.72 * ((hour - 6.0) % 24.0) / 13.0)) if dark < 0.6 else int(_RT_W * 0.80)
        orb_y = int(_RT_H * (0.46 - 0.34 * max(0.0, elev))) if dark < 0.6 else int(_RT_H * 0.20)
        if dark < 0.6:
            rl.draw_circle_gradient(rl.Vector2(orb_x, orb_y), 86,
                                    rl.Color(int(sunc[0]), int(sunc[1]), int(sunc[2]), 115),
                                    rl.Color(int(sunc[0]), int(sunc[1]), int(sunc[2]), 0))
            rl.draw_circle(orb_x, orb_y, 20, rl.Color(int(sunc[0]), int(sunc[1]), int(sunc[2]), 255))
            # Soft drifting sky clouds
            cc = _mix_col((255, 252, 246), (255, 198, 146), 1.0 - min(1.0, max(0.0, elev) / 0.45), int(65 * (1.0 - dark)))
            for ci in range(5):
                cx_cl = int(((ci * 230 + self.t * (6 + ci * 1.5)) % (_RT_W + 220)) - 110)
                cy_cl = int(_RT_H * (0.12 + 0.06 * (ci % 3)))
                rl.draw_ellipse(cx_cl, cy_cl, 88, 18, cc)
                rl.draw_ellipse(cx_cl + 34, cy_cl - 6, 56, 15, cc)
        else:
            for si in range(42):
                stx = (si * 131 + 23) % _RT_W
                sty = (si * 73 + 13) % int(_RT_H * 0.46)
                tw = max(0, min(255, int((135 + 115 * math.sin(self.t * 2.2 + si * 1.9)) * dark)))
                rl.draw_circle(stx, sty, 1.2 if si % 3 == 0 else 0.8, rl.Color(235, 242, 255, tw))
            rl.draw_circle_gradient(rl.Vector2(orb_x, orb_y), 44, rl.Color(210, 224, 255, 70), rl.Color(210, 224, 255, 0))
            rl.draw_circle(orb_x, orb_y, 16, rl.Color(236, 242, 255, 245))

        # Far & near Vodno mountain silhouettes + Millennium Cross
        hy = int(_RT_H * 0.55)
        far_hill = _mix_col((92, 108, 128), (18, 24, 40), dark)
        near_hill = _mix_col((62, 76, 94), (12, 16, 30), dark)
        rl.draw_triangle(rl.Vector2(-60, hy + 55), rl.Vector2(_RT_W * 0.85, hy + 55),
                         rl.Vector2(_RT_W * 0.55, hy - 54), far_hill)
        rl.draw_triangle(rl.Vector2(-40, hy + 55), rl.Vector2(_RT_W * 0.68, hy + 55),
                         rl.Vector2(_RT_W * 0.27, hy - 78), near_hill)
        rl.draw_triangle(rl.Vector2(_RT_W * 0.40, hy + 55), rl.Vector2(_RT_W + 60, hy + 55),
                         rl.Vector2(_RT_W * 0.82, hy - 44), near_hill)
        # Millennium Cross on Vodno peak
        mx_c, my_c = int(_RT_W * 0.27), hy - 78
        cross_c = rl.Color(255, 228, 136, 245) if dark > 0.30 else near_hill
        rl.draw_rectangle(mx_c - 2, my_c - 28, 4, 30, cross_c)
        rl.draw_rectangle(mx_c - 10, my_c - 20, 20, 4, cross_c)
        if dark > 0.30:
            rl.draw_circle_gradient(rl.Vector2(mx_c, my_c - 18), 32,
                                    rl.Color(255, 212, 104, int(115 * dark)), rl.Color(255, 212, 104, 0))

        # ---- 3D SKOPJE BOULEVARD SCENE
        rl.begin_mode_3d(cam)
        rl.rl_disable_backface_culling()

        asph = _mix_col((58, 60, 66), (20, 22, 28), dark)
        wear = _mix_col((48, 50, 56), (16, 18, 24), dark)
        kerb_c = _mix_col((164, 160, 152), (54, 56, 66), dark)
        sw_a = _mix_col((138, 134, 126), (44, 46, 54), dark)
        sw_b = _mix_col((128, 124, 116), (38, 40, 48), dark)
        grass_c = _mix_col((72, 102, 62), (18, 28, 20), dark)

        # Ground grass verge + boulevard asphalt + tire wear tracks
        rl.draw_plane(rl.Vector3(0.0, -0.04, 0.0), rl.Vector2(64.0, 64.0), grass_c)
        rl.draw_cube(rl.Vector3(0.0, -0.025, 0.0), 8.4, 0.05, 56.0, asph)
        for tx_w in (-2.5, -1.3, 1.3, 2.5):
            rl.draw_cube(rl.Vector3(tx_w, 0.002, 0.0), 0.55, 0.004, 56.0, wear)

        # Beveled concrete kerbstones & tiled sidewalks
        for side in (-1.0, 1.0):
            rl.draw_cube(rl.Vector3(side * 4.32, 0.06, 0.0), 0.24, 0.14, 56.0, kerb_c)
            rl.draw_cube(rl.Vector3(side * 6.5, 0.06, 0.0), 4.1, 0.13, 56.0, sw_a)
            for ti in range(-18, 20, 2):
                rl.draw_cube(rl.Vector3(side * 6.5, 0.126, ti), 3.9, 0.004, 0.92, sw_b)

        # Boulevard lane markings + zebra crosswalk ahead
        moving = cur_key in ("lane_assist", "lane_assist_str", "steer_sens", "pollution")
        scroll_z = (self.t * 4.8) % 4.0 if moving else 0.0
        mark_c = _mix_col((238, 234, 218), (176, 174, 158), dark * 0.45)
        for zi in range(-22, 26, 4):
            rl.draw_cube(rl.Vector3(0.0, 0.005, zi - scroll_z), 0.13, 0.006, 1.85, mark_c)
        rl.draw_cube(rl.Vector3(-4.0, 0.005, 0.0), 0.12, 0.006, 54.0, mark_c)
        rl.draw_cube(rl.Vector3(4.0, 0.005, 0.0), 0.12, 0.006, 54.0, mark_c)
        # Zebra crossing stripes
        if not moving:
            for xi in range(-3, 4):
                rl.draw_cube(rl.Vector3(xi * 1.05, 0.006, 6.2), 0.52, 0.006, 2.3, mark_c)

        # Skopje buildings, street lamps, and boulevard trees
        for bi, (bx, bz, bw, bh, bd) in enumerate((
            (-12.2, -13.0, 6.4, 11.5, 7.6), (12.2, -14.0, 6.8, 13.0, 8.0),
            (-12.0, -3.2, 6.0, 8.8, 7.2), (12.0, -3.5, 6.2, 9.6, 7.0),
            (-12.2, 7.2, 6.2, 10.2, 7.4), (12.2, 7.5, 6.4, 8.6, 7.2),
            (-12.5, -24.0, 7.0, 15.0, 8.5), (12.5, -25.0, 7.2, 14.0, 8.5),
        )):
            self._draw_building(bx, bz, bw, bh, bd, dark, bi + 1)

        for lz in (-14.5, -5.5, 11.5):
            self._draw_lamp(-4.7, lz, dark)
        for lz in (-11.5, 10.5):
            self._draw_lamp(4.7, lz, dark)

        for ti, (tx, tz) in enumerate(((-6.8, -8.5), (-6.8, 3.2), (6.8, -9.5), (6.8, 6.8))):
            self._draw_tree(tx, tz, dark, ti + 1)

        # Road-crew cones when relevant
        if cfg.get("road_crews", True) and (cur_key == "road_crews" or cat == 4):
            for ci in range(4):
                cz_c = -3.2 + ci * 2.2
                rl.draw_cylinder(rl.Vector3(-2.6, 0.01, cz_c), 0.05, 0.21, 0.52, 10, rl.Color(246, 112, 24, 255))
                rl.draw_cylinder(rl.Vector3(-2.6, 0.23, cz_c), 0.11, 0.14, 0.11, 10, rl.Color(250, 250, 250, 255))

        # Car weave & lane-assist showcase
        car_x = 0.0
        car_yaw = 0.0
        if cur_key in ("lane_assist", "lane_assist_str", "steer_sens"):
            sens = float(cfg.get("steer_sens", 1.0))
            la_on = bool(cfg.get("lane_assist", True))
            la_str = (0.35, 0.65, 1.0)[max(0, min(2, int(cfg.get("lane_assist_str", 2))))]
            amp = 0.85 * (1.0 - 0.62 * la_str) if la_on else 1.05
            car_x = math.sin(self.t * (1.2 + 0.9 * sens)) * amp
            car_yaw = -math.cos(self.t * (1.2 + 0.9 * sens)) * 12.0 * amp
            if la_on:
                cor_c = rl.Color(60, 240, 140, int(85 + 75 * la_str))
                rl.draw_cube(rl.Vector3(-1.35, 0.012, 0.0), 0.14, 0.008, 11.0, cor_c)
                rl.draw_cube(rl.Vector3(1.35, 0.012, 0.0), 0.14, 0.008, 11.0, cor_c)

        # Draw the real 3D Skopje vehicle with grounded soft contact + directional sun shadow
        if self.car_mod is not None:
            # Soft directional sun shadow + tight ambient contact shadow
            sh_dx = -sun_v[0] * 0.65 if dark < 0.55 else 0.0
            sh_dz = -sun_v[2] * 0.65 if dark < 0.55 else 0.0
            rl.draw_cube(rl.Vector3(car_x + sh_dx, 0.006, sh_dz), 2.1, 0.004, 4.3, rl.Color(8, 10, 16, int(75 * (1.0 - dark * 0.5))))
            rl.draw_cube(rl.Vector3(car_x, 0.008, 0.0), 1.82, 0.004, 3.85, rl.Color(6, 8, 14, 155))
            rl.draw_model_ex(self.car_mod, rl.Vector3(car_x, 0.015, 0.0),
                             rl.Vector3(0.0, 1.0, 0.0), car_yaw - 90.0, rl.Vector3(1.0, 1.0, 1.0), rl.WHITE)

        # Realistic night headlights & red taillights
        if dark > 0.30:
            hl_a = int(110 * dark)
            rl.draw_cube(rl.Vector3(car_x - 0.58, 0.02, 3.9), 0.95, 0.015, 4.4, rl.Color(255, 244, 198, hl_a))
            rl.draw_cube(rl.Vector3(car_x + 0.58, 0.02, 3.9), 0.95, 0.015, 4.4, rl.Color(255, 244, 198, hl_a))
            rl.draw_sphere(rl.Vector3(car_x - 0.58, 0.62, 1.92), 0.11, rl.Color(255, 250, 224, int(230 * dark)))
            rl.draw_sphere(rl.Vector3(car_x + 0.58, 0.62, 1.92), 0.11, rl.Color(255, 250, 224, int(230 * dark)))
            rl.draw_sphere(rl.Vector3(car_x - 0.58, 0.64, -1.90), 0.09, rl.Color(255, 36, 42, int(220 * dark)))
            rl.draw_sphere(rl.Vector3(car_x + 0.58, 0.64, -1.90), 0.09, rl.Color(255, 36, 42, int(220 * dark)))

        # Live exhaust plumes scaled by pollution
        poll = float(cfg.get("pollution", 1.0))
        if poll > 0.05:
            puffs = max(2, min(14, int(3 + poll * 4)))
            for pi in range(puffs):
                age = (self.t * 1.25 + pi / puffs) % 1.0
                px_e = car_x - 0.52 + math.sin(self.t * 1.8 + pi) * 0.16 * age
                py_e = 0.30 + age * (0.52 + 0.32 * poll)
                pz_e = -2.08 - age * (1.35 + 0.65 * poll)
                rad = (0.08 + age * 0.24) * (0.65 + 0.35 * poll)
                pa = int(min(175, (1.0 - age) * 90 * min(2.2, poll)))
                rl.draw_sphere(rl.Vector3(px_e, py_e, pz_e), rad, rl.Color(126, 122, 116, pa))

        # Emergency / Wanted siren flashers
        stars = int(cfg.get("debug_stars", 0))
        siren_on = (cur_key in ("debug_stars", "wanted_on") and (stars > 0 or cfg.get("wanted_on"))) or \
                   (cur_key == "ambulance" and cfg.get("ambulance")) or \
                   (cur_key == "fire" and cfg.get("fire"))
        if siren_on:
            phase = int(self.t * 7.0) % 2
            c_l = rl.Color(255, 42, 60, 215) if phase == 0 else rl.Color(40, 120, 255, 50)
            c_r = rl.Color(40, 120, 255, 215) if phase == 1 else rl.Color(255, 42, 60, 50)
            rl.draw_sphere(rl.Vector3(car_x - 0.42, 1.62, 0.12), 0.22, c_l)
            rl.draw_sphere(rl.Vector3(car_x + 0.42, 1.62, 0.12), 0.22, c_r)
            glow_c = rl.Color(255, 42, 60, 72) if phase == 0 else rl.Color(40, 120, 255, 72)
            rl.draw_cube(rl.Vector3(car_x, 0.014, 0.0), 4.6, 0.008, 6.2, glow_c)

        # ---- SMOOTH, JITTER-FREE 3D HERO ON THE SIDEWALK
        if self.ped_mods:
            aggro = int(cfg.get("aggro", 1))
            if cur_key == "aggro" and aggro >= 2:
                # Clean steady punch stance (no erratic flickering)
                fr = 4 if (self.t % 2.4) < 0.7 else 12
                ped_z = 0.2
            elif cur_key == "peds":
                # Smooth 8-frame walk cycle actually strolling gently along the sidewalk
                fr = 20 + int(self.t * 7.0) % 8
                ped_z = ((self.t * 1.15 + 3.0) % 6.0) - 3.0
            else:
                # Calm, grounded standing idle pose (frame 12) with subtle natural breathing!
                fr = 12
                ped_z = 0.2
            pm = self.ped_mods.get(fr) or self.ped_mods.get(12) or next(iter(self.ped_mods.values()))
            ped_x, ped_y = 4.95 if cur_key == "peds" else 4.85, 0.13  # exact sidewalk top
            if (cat == 2) or (cur_key in _CHAR_KEYS):
                ped_x = 3.8  # step near curb when hero is the focal subject
                ped_y = 0.015 if ped_x < 4.2 else 0.13
            breath = 1.0 + 0.008 * math.sin(self.t * 2.2)
            # Grounded circular contact shadow under the hero's shoes
            rl.draw_cylinder(rl.Vector3(ped_x, ped_y + 0.004, ped_z), 0.34, 0.34, 0.005, 14, rl.Color(8, 8, 14, 145))
            yaw_p = 0.0 if cur_key == "peds" else -38.0
            rl.draw_model_ex(pm, rl.Vector3(ped_x, ped_y, ped_z),
                             rl.Vector3(0.0, 1.0, 0.0), yaw_p,
                             rl.Vector3(1.0, breath, 1.0), rl.WHITE)

        rl.rl_enable_backface_culling()
        rl.end_mode_3d()

        # ---- 2D Post-Overlays: Live Skopje Smog Haze
        if cfg.get("smog", True):
            s_str = float(cfg.get("smog_level", 1.0))
            sd = smog_mod.density(hour, cfg.traffic_mult * 0.45) * s_str
            if sd > 0.02:
                rl.draw_rectangle(0, 0, _RT_W, _RT_H, rl.Color(154, 140, 114, min(190, int(58 * sd))))
                for ci in range(8):
                    sx_c = ((ci * 163 + self.t * (18 + ci * 3.5)) % (_RT_W + 220)) - 110
                    sy_c = int(_RT_H * (0.28 + 0.11 * (ci % 4)))
                    rl.draw_circle_gradient(rl.Vector2(sx_c, sy_c), 115 + 38 * (ci % 3),
                                            rl.Color(166, 152, 126, min(135, int(48 * sd))),
                                            rl.Color(166, 152, 126, 0))

        # Live DOF Bokeh ring when adjusting DOF
        if cur_key in ("dof", "dof_k", "dof_g") and cfg.get("dof", False):
            dk = float(cfg.get("dof_k", 1.0))
            dg = float(cfg.get("dof_g", 0.4))
            focus_r = int(120 + 145 * min(1.8, dg))
            blur_a = min(175, int(48 * dk))
            if blur_a > 5:
                for bi in range(14):
                    ang = bi * (math.pi * 2 / 14) + self.t * 0.14
                    bx_o = int(_RT_W * 0.5 + math.cos(ang) * (_RT_W * 0.43))
                    by_o = int(_RT_H * 0.5 + math.sin(ang) * (_RT_H * 0.43))
                    rl.draw_circle_gradient(rl.Vector2(bx_o, by_o), 40 + 22 * dk,
                                            rl.Color(255, 224, 160, blur_a // 2), rl.Color(255, 224, 160, 0))
            rl.draw_circle_lines(_RT_W // 2, _RT_H // 2 + 12, focus_r, rl.Color(255, 224, 70, 210))

        # Live Skopje comic speech bubble above the 3D hero
        if (cat == 2 or cur_key in ("lang", "speech_freq", "voice_colour")) and self.bubble_t < 2.1:
            tier_l = max(0, min(2, int(cfg.get("lang", 1))))
            line = _SPEECH_SAMPLES[tier_l][self.bubble_idx % len(_SPEECH_SAMPLES[tier_l])]
            tw = font.measure_text(line, 26, CD) + 32
            bx_s = max(20, min(_RT_W - tw - 20, _RT_W // 2 - tw // 2 + 28))
            by_s = 36
            rl.draw_rectangle(bx_s + 4, by_s + 4, tw, 42, rl.Color(0, 0, 0, 165))
            rl.draw_rectangle(bx_s, by_s, tw, 42, rl.Color(255, 250, 236, 248))
            rl.draw_rectangle_lines_ex(rl.Rectangle(bx_s, by_s, tw, 42), 3, rl.Color(20, 14, 28, 255))
            font.draw_text(line, bx_s + 16, by_s + 7, 26, rl.Color(20, 14, 28, 255), bold=CD)

        if cur_key == "show_fps" and cfg.get("show_fps", True):
            fps_s = f"{max(1, rl.get_fps())} FPS"
            rl.draw_rectangle(_RT_W - 140, 16, 122, 38, rl.Color(12, 12, 18, 210))
            font.draw_text(fps_s, _RT_W - 126, 22, 28, rl.Color(90, 255, 130, 255), bold=CD)

        rl.end_texture_mode()

    def draw(self, M, th, rect, cfg, cur_key, cat, in_game, slots=()):
        rx, ry, rw, rh = rect
        self._btn_rects.clear()
        rl.draw_rectangle(rx + 6, ry + 6, rw, rh, th["shadow"])
        rl.draw_rectangle(rx, ry, rw, rh, th["p2"])

        if cat == 5 and cur_key in _AUDIO_KEYS:
            self._draw_audio_studio(M, th, rect, cfg, cur_key)
        elif cat == 0 and in_game:
            self._draw_dossier(M, th, rect, cfg, slots)
        elif cur_key in ("resolution", "fullscreen", "scale", "aa"):
            self._draw_display_loupe(M, th, rect, cfg, cur_key)
        elif cur_key == "theme":
            self._draw_theme_studio(M, th, rect, cfg)
        else:
            self._draw_3d_viewport(M, th, rect, cfg, cur_key, cat)

        rl.draw_rectangle_lines_ex(rl.Rectangle(rx, ry, rw, rh), 3, th["ink"])

    def _draw_cycler_bar(self, th, rx, ry, rw, char_focus):
        """Compact clickable ◀ / ▶ switcher for Skopje cars & heroes + Auto toggle."""
        by = ry + 10
        bh = 26
        m = rl.get_mouse_position()

        def pill_btn(name, x, w, label, active=False):
            self._btn_rects[name] = (x, by, w, bh)
            hot = x <= m.x < x + w and by <= m.y < by + bh
            bg = th["a1"] if (hot or active) else rl.Color(16, 14, 26, 205)
            rl.draw_rectangle(x, by, w, bh, bg)
            rl.draw_rectangle_lines_ex(rl.Rectangle(x, by, w, bh), 1, th["a2"] if (hot or active) else rl.Color(95, 90, 115, 200))
            tw = font.measure_text(label, 16, CD)
            font.draw_text(label, x + (w - tw) // 2, by + 4, 16, rl.WHITE, bold=CD)

        # Auto-cycle pill on the far right
        auto_w = 56
        auto_x = rx + rw - auto_w - 10
        pill_btn("auto", auto_x, auto_w, "АВТО", active=self.auto_cycle)

        # Active model switcher pill (< Model Name >)
        if char_focus:
            prev_k, next_k, title = "hero_prev", "hero_next", self.hero_name()
        else:
            prev_k, next_k, title = "car_prev", "car_next", self.car_name()

        name_w = min(210, max(120, font.measure_text(title, 16, CD) + 20))
        nx_r = auto_x - 28 - 6
        nx_mid = nx_r - name_w
        nx_l = nx_mid - 28
        pill_btn(prev_k, nx_l, 26, "<")
        rl.draw_rectangle(nx_mid, by, name_w, bh, rl.Color(16, 14, 26, 205))
        rl.draw_rectangle_lines_ex(rl.Rectangle(nx_mid, by, name_w, bh), 1, rl.Color(95, 90, 115, 200))
        fit_t = font.fit(title, 16, name_w - 12, CD)
        font.draw_text(fit_t, nx_mid + (name_w - font.measure_text(fit_t, 16, CD)) // 2, by + 4, 16, rl.WHITE, bold=CD)
        pill_btn(next_k, nx_r, 26, ">")

    def _draw_3d_viewport(self, M, th, rect, cfg, cur_key, cat):
        rx, ry, rw, rh = rect
        if self.ok_3d and self.rt is not None:
            src = rl.Rectangle(0, 0, float(self.rt.texture.width), -float(self.rt.texture.height))
            dst = rl.Rectangle(float(rx), float(ry), float(rw), float(rh))
            rl.draw_texture_pro(self.rt.texture, src, dst, rl.Vector2(0, 0), 0.0, rl.WHITE)
        else:
            rl.draw_rectangle(rx, ry, rw, rh, rl.Color(24, 28, 44, 255))

        char_focus = (cat == 2) or (cur_key in _CHAR_KEYS)
        h_int = int(self.sim_hour) % 24
        m_int = int((self.sim_hour % 1.0) * 60)
        tag = f"ВО ЖИВО · {h_int:02d}:{m_int:02d}"
        if char_focus:
            tag = f"ЛИК · ДЕТАЛИ {cfg['character_detail'] + 1}/3"
        elif cur_key in ("car_gloss", "car_gloss_k"):
            tag = f"СЈАЈ · {int(cfg['car_gloss_k'] * 100)}%" if cfg["car_gloss"] else "СЈАЈ · ИСКЛУЧЕН"
        elif cur_key in ("zoom_car", "zoom_walk"):
            tag = f"КАМЕРА · {cfg[cur_key]:.2f}x".replace(".", ",")
        tw = font.measure_text(tag, 17, CD) + 22
        rl.draw_rectangle(rx + 10, ry + 10, tw, 26, rl.Color(12, 10, 20, 205))
        rl.draw_circle(rx + 20, ry + 23, 4, th["a1"])
        font.draw_text(tag, rx + 28, ry + 13, 17, rl.WHITE, bold=CD)

        # Clickable car/hero cycler + Auto toggle
        self._draw_cycler_bar(th, rx, ry, rw, char_focus)

        # Contextual bottom telemetry strip
        if cur_key in _CLOCK_KEYS:
            self._draw_clock_graph(th, rx + 10, ry + rh - 72, rw - 20, 62, cfg)
        elif cur_key in ("detail", "material_pack", "character_detail", "car_gloss", "car_gloss_k", "dof", "dof_k", "dof_g"):
            self._draw_perf_strip(th, rx + 10, ry + rh - 42, rw - 20, 32, cfg)
        elif cur_key in ("debug_stars", "wanted_on"):
            self._draw_wanted_strip(th, rx + 10, ry + rh - 44, rw - 20, 34, cfg)
        elif cur_key == "aggro":
            self._draw_aggro_strip(th, rx + 10, ry + rh - 42, rw - 20, 32, cfg)
        else:
            hint = "влечи со глувчето за да го завртиш моделот · < > смени модел"
            hw = font.measure_text(hint, 15, CD) + 16
            rl.draw_rectangle(rx + 10, ry + rh - 30, hw, 22, rl.Color(12, 10, 20, 155))
            font.draw_text(hint, rx + 18, ry + rh - 27, 15, rl.Color(224, 224, 236, 220), bold=CD)

    def _draw_clock_graph(self, th, x, y, w, h, cfg):
        rl.draw_rectangle(x, y, w, h, rl.Color(12, 10, 22, 200))
        rl.draw_rectangle_lines_ex(rl.Rectangle(x, y, w, h), 1, th["a1"])
        pts_t, pts_s = [], []
        n = 36
        for i in range(n + 1):
            hr = 24.0 * i / n
            px = x + 6 + (w - 12) * i / n
            tv = min(1.0, clk_mod._lerp(clk_mod._TRAFFIC, hr) / 1.8)
            sv = min(1.0, smog_mod.density(hr, tv * 0.5) * (cfg["smog_level"] if cfg["smog"] else 0.0))
            pts_t.append((px, y + h - 8 - tv * (h - 24)))
            pts_s.append((px, y + h - 8 - sv * (h - 24)))
        for i in range(n):
            rl.draw_line_ex(rl.Vector2(*pts_t[i]), rl.Vector2(*pts_t[i + 1]), 2.0, rl.Color(255, 214, 60, 230))
            if cfg["smog"]:
                rl.draw_line_ex(rl.Vector2(*pts_s[i]), rl.Vector2(*pts_s[i + 1]), 2.0, rl.Color(196, 174, 138, 200))
        hx = int(x + 6 + (w - 12) * (self.sim_hour % 24.0) / 24.0)
        rl.draw_line(hx, y + 4, hx, y + h - 4, th["a1"])
        rl.draw_circle(hx, y + 10, 4, th["a1"])
        font.draw_text("24ч: СООБРАЌАЈ (жолта) · СМОГ (сива)", x + 8, y + 3, 14, rl.Color(235, 235, 245, 225), bold=CD)

    def _draw_perf_strip(self, th, x, y, w, h, cfg):
        score = _perf_score(cfg)
        rl.draw_rectangle(x, y, w, h, rl.Color(12, 10, 22, 205))
        col = rl.Color(74, 220, 120, 255) if score < 48 else (rl.Color(246, 200, 62, 255) if score < 76 else rl.Color(245, 76, 86, 255))
        lab = "ОПТОВАРУВАЊЕ НА GPU:"
        lw = font.measure_text(lab, 16, CD)
        font.draw_text(lab, x + 8, y + 8, 16, rl.WHITE, bold=CD)
        bx, bw = x + lw + 16, max(60, w - lw - 76)
        rl.draw_rectangle(bx, y + 9, bw, 14, rl.Color(44, 42, 56, 255))
        rl.draw_rectangle(bx, y + 9, int(bw * score / 100.0), 14, col)
        font.draw_text(f"{score}%", bx + bw + 8, y + 7, 17, col, bold=CD)

    def _draw_wanted_strip(self, th, x, y, w, h, cfg):
        rl.draw_rectangle(x, y, w, h, rl.Color(12, 10, 22, 210))
        stars = int(cfg.get("debug_stars", 0))
        on = bool(cfg.get("wanted_on", True))
        pulse = 0.65 + 0.35 * math.sin(self.t * 8.0)
        for i in range(6):
            sx = x + 18 + i * 34
            lit = on and i < stars
            c = rl.Color(255, int(200 * pulse), 48, 255) if lit else rl.Color(75, 72, 86, 200)
            rl.draw_poly(rl.Vector2(sx, y + h // 2), 5, 11.0, -90.0, c)
        txt = f"ПОТЕРА: {stars}/6" if on else "ПОТЕРА: ИСКЛУЧЕНА"
        font.draw_text(txt, x + 230, y + 8, 18, rl.WHITE, bold=CD)

    def _draw_aggro_strip(self, th, x, y, w, h, cfg):
        rl.draw_rectangle(x, y, w, h, rl.Color(12, 10, 22, 205))
        ag = max(0, min(3, int(cfg.get("aggro", 1))))
        cols = (rl.Color(74, 214, 128, 255), rl.Color(238, 210, 62, 255),
                rl.Color(246, 134, 44, 255), rl.Color(242, 54, 68, 255))
        font.draw_text("ТЕМПЕРАМЕНТ:", x + 10, y + 7, 16, rl.WHITE, bold=CD)
        for i in range(4):
            rl.draw_rectangle(x + 132 + i * 36, y + 8, 28, 16, cols[i] if i <= ag else rl.Color(48, 46, 58, 255))
        font.draw_text(S.AGGRO[ag].upper(), x + 286, y + 7, 17, cols[ag], bold=CD)

    def _draw_audio_studio(self, M, th, rect, cfg, cur_key):
        rx, ry, rw, rh = rect
        rl.draw_rectangle(rx, ry, rw, rh, rl.Color(16, 14, 26, 255))
        for gy in range(ry + 36, ry + rh - 20, 28):
            rl.draw_line(rx + 12, gy, rx + rw - 12, gy, rl.Color(42, 38, 60, 140))

        font.draw_text("СКОПЈЕ АУДИО МИКСЕР · ВО ЖИВО", rx + 14, ry + 10, 20, th["a1"], bold=CD)

        channels = [
            ("vol_master", "ГЛАВЕН", float(cfg["vol_master"])),
            ("vol_sfx", "ЕФЕКТИ", float(cfg["vol_sfx"])),
            ("vol_engine", "МОТОР", float(cfg["vol_engine"])),
            ("vol_traffic", "СООБР.", float(cfg["vol_traffic"])),
            ("vol_ambient", "ГРАД", float(cfg["vol_ambient"])),
            ("vol_speech", "ГОВОР", float(cfg["vol_speech"])),
            ("vol_radio", "РАДИО", float(cfg["vol_radio"])),
        ]
        master = float(cfg["vol_master"])
        top_y, bot_y = ry + 44, ry + rh - 80
        bar_h = max(44, bot_y - top_y)
        col_w = (rw - 36) // len(channels)
        for i, (k, lab, val) in enumerate(channels):
            bx = rx + 18 + i * col_w
            bw = max(18, col_w - 14)
            eff = val if k == "vol_master" else val * master
            anim = 0.62 + 0.38 * abs(math.sin(self.t * (3.2 + i * 0.9) + i * 1.4))
            lvl = min(1.0, eff * (0.55 + 0.45 * anim) + self.bus_pulse.get(k, 0.0) * 0.35)
            segs = 16
            lit = int(round(lvl * segs))
            is_cur = (k == cur_key)
            if is_cur:
                rl.draw_rectangle(bx - 4, top_y - 4, bw + 8, bar_h + 26, rl.Color(255, 255, 255, 22))
            for s in range(segs):
                sy = bot_y - int((s + 1) * (bar_h / segs)) + 2
                sh = max(3, int(bar_h / segs) - 3)
                if s < lit:
                    sc = rl.Color(68, 224, 128, 255) if s < 10 else (rl.Color(250, 212, 56, 255) if s < 14 else rl.Color(250, 62, 82, 255))
                else:
                    sc = rl.Color(38, 36, 52, 255)
                rl.draw_rectangle(bx, sy, bw, sh, sc)
            font.draw_text(font.fit(lab, 14, bw + 10, CD), bx, bot_y + 6, 14, th["a1"] if is_cur else rl.Color(210, 210, 224, 220), bold=CD)

        oy, oh = ry + rh - 54, 42
        rl.draw_rectangle(rx + 14, oy, rw - 28, oh, rl.Color(10, 9, 18, 255))
        rl.draw_rectangle_lines_ex(rl.Rectangle(rx + 14, oy, rw - 28, oh), 1, th["a2"])
        mid_y = oy + oh // 2
        amp = max(0.08, master) * (oh * 0.38)
        prev = None
        for i in range(48):
            wx = rx + 18 + (rw - 36) * i / 47.0
            wy = mid_y + math.sin(self.t * 9.0 + i * 0.45) * math.cos(self.t * 3.1 + i * 0.17) * amp
            if prev is not None:
                rl.draw_line_ex(rl.Vector2(*prev), rl.Vector2(wx, wy), 2.0, th["a1"])
            prev = (wx, wy)
        if cur_key in ("voice_vad", "voice_gain"):
            vad_n = min(1.0, float(cfg.get("voice_vad", 0.02)) / 0.12)
            vy = int(oy + oh - 4 - vad_n * (oh - 8))
            rl.draw_line(rx + 16, vy, rx + rw - 16, vy, rl.Color(255, 224, 60, 230))
            font.draw_text(f"VAD ПРАГ: {cfg['voice_vad']:.3f}", rx + 20, oy + 4, 14, rl.Color(255, 224, 60, 240), bold=CD)

    def _draw_display_loupe(self, M, th, rect, cfg, cur_key):
        rx, ry, rw, rh = rect
        rl.draw_rectangle(rx, ry, rw, rh, rl.Color(16, 18, 28, 255))
        w, h = S.RESOLUTIONS[max(0, min(len(S.RESOLUTIONS) - 1, cfg["resolution"]))]
        font.draw_text(f"ПРИКАЗ · {S.res_label(w, h)}", rx + 14, ry + 10, 20, th["a1"], bold=CD)

        if cur_key in ("resolution", "fullscreen"):
            max_mw, max_mh = rw - 72, rh - 96
            asp = w / float(h)
            if max_mw / asp <= max_mh:
                mw, mh = int(max_mw), int(max_mw / asp)
            else:
                mh, mw = int(max_mh), int(max_mh * asp)
            mx, my = rx + (rw - mw) // 2, ry + 42 + (max_mh - mh) // 2
            rl.draw_rectangle(mx - 6, my - 6, mw + 12, mh + 12, rl.Color(44, 48, 64, 255))
            rl.draw_rectangle(mx, my, mw, mh, rl.Color(28, 42, 68, 255))
            rl.draw_rectangle(mx, my + int(mh * 0.65), mw, int(mh * 0.35), rl.Color(42, 46, 56, 255))
            rl.draw_rectangle_lines_ex(rl.Rectangle(mx, my, mw, mh), 3 if cfg["fullscreen"] else 2,
                                       th["a1"] if cfg["fullscreen"] else th["a2"])
            mode_s = "ЦЕЛ ЕКРАН (БЕЗ РАМКА)" if cfg["fullscreen"] else "ВО ПРОЗОРЕЦ"
            tw = font.measure_text(mode_s, 19, CD)
            font.draw_text(mode_s, mx + (mw - tw) // 2, my + mh // 2 - 10, 19, rl.WHITE, bold=CD)
            self._draw_perf_strip(th, rx + 10, ry + rh - 42, rw - 20, 32, cfg)
        elif cur_key == "scale":
            nearest = int(cfg["scale"]) == 0
            sz = min(160, rh - 100)
            step_s = max(12, sz // 8)
            sz = step_s * 8
            cx0, cy0 = rx + (rw - sz) // 2, ry + 48
            for gx in range(8):
                for gy in range(8):
                    v = (gx + gy) / 14.0
                    c = _mix_col((255, 80, 120), (255, 224, 60), v)
                    rl.draw_rectangle(cx0 + gx * step_s, cy0 + gy * step_s, step_s - (1 if nearest else 0), step_s - (1 if nearest else 0), c)
            if not nearest:
                rl.draw_rectangle_gradient_ex(rl.Rectangle(cx0, cy0, sz, sz),
                                              rl.Color(255, 80, 120, 220), rl.Color(255, 160, 90, 220),
                                              rl.Color(255, 224, 60, 220), rl.Color(255, 150, 90, 220))
            rl.draw_rectangle_lines_ex(rl.Rectangle(cx0, cy0, sz, sz), 3, rl.WHITE)
            lab = "ОСТРИ ПИКСЕЛИ (8× лупа)" if nearest else "МАЗНО БИЛИНЕАРНО (8× лупа)"
            font.draw_text(lab, rx + (rw - font.measure_text(lab, 19, CD)) // 2, cy0 + sz + 14, 19, rl.WHITE, bold=CD)
        else:
            aa = max(0, min(3, int(cfg["aa"])))
            cx0, cy0, cw0, ch0 = rx + 30, ry + 48, rw - 60, rh - 104
            rl.draw_rectangle(cx0, cy0, cw0, ch0, rl.Color(24, 28, 42, 255))
            if aa == 0:
                steps = 12
                sw_s, sh_s = cw0 // steps, ch0 // steps
                for i in range(steps):
                    rl.draw_rectangle(cx0, cy0 + i * sh_s, (i + 1) * sw_s, sh_s, th["a1"])
            else:
                rl.draw_triangle(rl.Vector2(cx0, cy0), rl.Vector2(cx0, cy0 + ch0), rl.Vector2(cx0 + cw0, cy0 + ch0), th["a1"])
                if aa >= 2:
                    rl.draw_line_ex(rl.Vector2(cx0, cy0), rl.Vector2(cx0 + cw0, cy0 + ch0), 5.0 if aa == 2 else 3.0,
                                    rl.Color(255, 255, 255, 110))
            rl.draw_rectangle_lines_ex(rl.Rectangle(cx0, cy0, cw0, ch0), 2, th["a2"])
            lab = f"РАБОВИ (10× лупа): {S.AA[aa]}"
            font.draw_text(lab, rx + (rw - font.measure_text(lab, 19, CD)) // 2, cy0 + ch0 + 12, 19, rl.WHITE, bold=CD)

    def _draw_theme_studio(self, M, th, rect, cfg):
        rx, ry, rw, rh = rect
        rl.draw_rectangle(rx, ry, rw, rh, th["paper"])
        font.draw_text("10 СКОПСКИ СТРИП ТЕМИ", rx + 14, ry + 10, 20, th["a1"], bold=CD)
        cur_t = int(cfg.get("theme", 5))
        cols = 2
        cw = (rw - 36) // cols
        ch = (rh - 54) // 5
        for i, tdata in enumerate(M.THEMES):
            r, c = divmod(i, cols)
            tx = rx + 14 + c * (cw + 8)
            ty = ry + 42 + r * ch
            on = (i == cur_t)
            rl.draw_rectangle(tx, ty, cw, ch - 6, tdata[1])
            rl.draw_rectangle(tx + cw - 36, ty + 4, 14, ch - 14, tdata[3])
            rl.draw_rectangle(tx + cw - 18, ty + 4, 14, ch - 14, tdata[4])
            rl.draw_rectangle_lines_ex(rl.Rectangle(tx, ty, cw, ch - 6), 3 if on else 1, th["a1"] if on else tdata[2])
            font.draw_text(font.fit(tdata[0], 17, cw - 46, CD), tx + 8, ty + (ch - 22) // 2, 17, tdata[7], bold=CD)

    def _draw_dossier(self, M, th, rect, cfg, slots):
        rx, ry, rw, rh = rect
        rl.draw_rectangle(rx, ry, rw, rh, th["paper"])
        lik = int(cfg.get("lik", 0))
        name = C.LIKOVI[lik][1] if 0 <= lik < len(C.LIKOVI) else "Херој"
        tex = M._portrait(lik)
        pw = int(rw * 0.34)
        if tex:
            import poster
            poster.draw_fit(tex, rx + 12, ry + 12, pw, rh - 24)
        tx = rx + pw + 24
        tw = rw - pw - 34
        font.draw_text("АКТИВНА ИГРА", tx, ry + 14, 18, th["mu"], bold=CD)
        font.draw_text(font.fit(name.upper(), 28, tw, CD), tx, ry + 36, 28, th["a1"], bold=CD)
        sim = self.ctx.get("sim")
        y = ry + 78
        if sim is not None:
            money = getattr(sim, "money", 0)
            mode = "Во возило" if getattr(sim, "mode", "") == "car" else "Пешки"
            if getattr(sim, "mode", "") == "car" and getattr(sim, "car", None) is not None:
                k = getattr(sim.car, "kind", 0)
                if 0 <= k < len(V.NAMES):
                    mode = V.NAMES[k]
            hr = getattr(getattr(sim, "clock", None), "hour", cfg["hour"])
            lines = [
                f"Паричник: {int(money):,} ден.".replace(",", "."),
                f"Превоз: {mode}",
                f"Градски саат: {int(hr) % 24:02d}:{int((hr % 1.0) * 60):02d}",
                f"Зачувани игри: {sum(1 for s in slots if s and 'праз' not in s.lower())}/{len(slots)}",
            ]
        else:
            lines = [f"Зачувани игри: {len(slots)}"]
        for ln in lines:
            font.draw_text(font.fit(ln, 20, tw, CD), tx, y, 20, th["fg"], bold=CD)
            y += 28
