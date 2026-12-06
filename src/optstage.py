"""Live interactive 3D Skopje boulevard effects stage for the reworked settings menu.

Renders a crisp 960x540 Raylib 3D RenderTexture viewport that stays alive across
every category and demonstrates real visual effects for every setting:
- Live Weather (Clear / Auto Cycle / Always Rain) with overcast tint, darkened
  wet reflective asphalt, puddle ripples, lamp/headlight streaks, and rain.
- Live Atmospheric Smog & Vehicle Pollution (layered depth haze + exhaust plumes).
- Live Depth-of-Field blur preview driven by dof / dof_k / dof_g.
- Live Car Gloss & Car Wear shaders on real 3D Skopje vehicles.
- Live Detail & Material Pack visual richness (skyline, balconies, lamps, trees).
- Live Traffic density (cruising 3D cars in adjacent lanes) & Road Crews.
- Live Pedestrian density, Aggro stance, Character Detail, Language & Speech bubbles.
- Live 3D World Labels projected onto Skopje buildings.
- Live Emergency / Wanted lightbars & sweeping helicopter searchlight cone.
- Live 10-style Gameplay HUD preview overlaid directly on the 3D boulevard.
- Translucent Audio 7-band VU mixer, Display/AA loupe, and Hero Dossier overlays.
"""
import math

import pyray as rl

import carwear
import characterart
import characters as C
import clock as clk_mod
import font
import gl3d
import hudkit as hk
import settings as S
import smog as smog_mod
import vehicles as V

CD = "cond"
_RT_W, _RT_H = 960, 540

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

_BUILDING_LABELS = (
    ("Бурекџилница „Вардар“", -12.0, 9.4, -3.2, "shop"),
    ("Кафеана „Дебар Маало“", 12.2, 10.2, -3.5, "shop"),
    ("Пекара „Скопје 242“", -12.2, 12.2, -13.0, "shop"),
    ("Водно · Милениумски Крст", -12.5, 16.0, -24.0, "land"),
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
_CLOCK_KEYS = frozenset({"hour", "time_speed", "traffic", "smog", "smog_level", "weather", "pollution"})
_PERF_KEYS = frozenset({
    "detail", "material_pack", "character_detail",
    "car_gloss", "car_gloss_k", "car_wear_k", "dof", "dof_k", "dof_g",
})
_DISPLAY_KEYS = frozenset({"resolution", "fullscreen", "scale", "aa", "gpu_mode"})


class Spring:
    """Critically damped harmonic oscillator (frame-rate independent, zero overshoot)."""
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
        int(max(0, min(255, a))),
    )


def _sky_palette(hour, rain=0.0):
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
    zen_day = (_lerp(52, 62, low), _lerp(122, 68, low), _lerp(216, 136, low))
    hor_day = (_lerp(182, 252, low), _lerp(214, 142, low), _lerp(244, 88, low))
    zen = (_lerp(zen_day[0], 8, dark), _lerp(zen_day[1], 12, dark), _lerp(zen_day[2], 28, dark))
    hor = (_lerp(hor_day[0], 24, dark), _lerp(hor_day[1], 30, dark), _lerp(hor_day[2], 54, dark))
    if rain > 0.01:
        r_zen = (_lerp(82, 16, dark), _lerp(90, 20, dark), _lerp(104, 32, dark))
        r_hor = (_lerp(118, 28, dark), _lerp(126, 32, dark), _lerp(138, 44, dark))
        zen = tuple(_lerp(zen[i], r_zen[i], rain * 0.82) for i in range(3))
        hor = tuple(_lerp(hor[i], r_hor[i], rain * 0.82) for i in range(3))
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
    """High-res 960x540 live 3D Skopje boulevard viewport & contextual telemetry."""

    def __init__(self, cfg, game_ctx=None):
        self.cfg = cfg
        self.ctx = game_ctx or {}
        self.t = 0.0
        self.rt = None
        self.car_mod = None
        self.car_key = None
        self.traf_mod = None
        self.traf_key = None
        self.ped_mods = {}
        self.ped_atlas = None
        self.ped_key = None
        self.ok_3d = False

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

        self.yaw = Spring(0.58, omega=7.5)
        self.pitch = Spring(0.24, omega=7.5)
        self.dist = Spring(6.3, omega=8.5)
        self.target_x = Spring(0.0, omega=8.5)
        self.target_y = Spring(0.88, omega=8.5)
        self.fov = Spring(38.0, omega=8.0)

        self.orbit_offset = 0.0
        self.orbit_pitch = 0.0
        self.dragging = False
        self._last_mx = 0.0
        self._last_my = 0.0

        self.bus_pulse = {k: 0.0 for k in ("vol_master", "vol_sfx", "vol_engine", "vol_traffic",
                                           "vol_ambient", "vol_speech", "vol_radio")}
        self.shake_trauma = 0.0
        self.sim_hour = float(cfg.get("hour", 17.0))
        self._last_cfg_hour = float(cfg.get("hour", 17.0))
        self.rain_lvl = 0.0
        self.bubble_t = 0.0
        self.bubble_idx = 0
        self._proj_labels = []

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

    def _pick_car_spec(self, cur_key=""):
        if cur_key == "ambulance" and hasattr(V, "AMBULANCE"):
            return (int(V.AMBULANCE), 0)
        if cur_key == "fire" and hasattr(V, "FIRE"):
            return (int(V.FIRE), 0)
        if cur_key in ("wanted_on", "debug_stars") and hasattr(V, "POLICE"):
            return (int(V.POLICE), 0)
        if self.custom_car is not None:
            return self.custom_car
        return _SHOWCASE_CARS[self.car_idx % len(_SHOWCASE_CARS)]

    def car_name(self, cur_key=""):
        k, _c = self._pick_car_spec(cur_key)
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

    def _ensure_car(self, cfg, cur_key=""):
        if not self.ok_3d:
            return
        kind, color = self._pick_car_spec(cur_key)
        key = (kind, color, bool(cfg.get("car_gloss", True)))
        if key != self.car_key or self.car_mod is None:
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

        # Secondary passing traffic car (Taxi / Golf) for traffic density demo
        tkey = (5, 0, bool(cfg.get("car_gloss", True)))
        if tkey != self.traf_key or self.traf_mod is None:
            if self.traf_mod is not None:
                gl3d.free_model(self.traf_mod)
                self.traf_mod = None
            try:
                self.traf_mod = gl3d.car_model(5, 0, steer_wheels=False)
                self.traf_key = tkey
            except Exception:  # noqa: BLE001
                self.traf_mod = None
                self.traf_key = None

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
            self.ped_grips = {}
            frames = (12, characterart.UMB_IDLE,
                      *range(characterart.WALK_BASE, characterart.WALK_BASE + characterart.GAIT_STEPS),
                      *range(characterart.UMB_WALK_BASE, characterart.UMB_WALK_BASE + characterart.GAIT_STEPS),
                      *range(characterart.PUNCH_BASE, characterart.PUNCH_BASE + 4))
            for fr in frames:
                arrays, grip = gl3d.ped_visual(100 + lik, 0, fr, 0, tier)
                m = gl3d.make_model(*arrays)
                if self.ped_atlas is not None:
                    gl3d.set_texture(m, self.ped_atlas)
                self.ped_mods[fr] = m
                self.ped_grips[fr] = grip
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
        if self.traf_mod is not None:
            gl3d.free_model(self.traf_mod)
            self.traf_mod = None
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
            self.orbit_pitch = max(-0.18, min(0.68, self.orbit_pitch + dy * 0.007))
            return True
        return False

    def update(self, cfg, cur_key, cat, dt):
        dt = max(0.001, min(0.05, float(dt)))
        self.t += dt

        if self.auto_cycle:
            self.cycle_t += dt
            if self.cycle_t >= 8.0:
                self.cycle_t = 0.0
                if cur_key in _CHAR_KEYS:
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

        # Live weather target (0 = clear, 1 = auto cycle, 2 = always rain)
        wmode = int(cfg.get("weather", 1))
        if wmode == 0:
            want_rain = 0.0
        elif wmode == 2:
            want_rain = 1.0
        else:
            # Gentle live shower cycle when viewing weather, light mist otherwise
            want_rain = max(0.0, min(1.0, 0.5 + 0.65 * math.sin(self.t * 0.45))) if cur_key == "weather" else 0.0
        self.rain_lvl += (want_rain - self.rain_lvl) * min(1.0, dt * 3.5)

        for k in self.bus_pulse:
            self.bus_pulse[k] = max(0.0, self.bus_pulse[k] - dt * 2.2)
        if cur_key == "shake" and self.shake_trauma < 0.25:
            self.shake_trauma = 0.72
        self.shake_trauma = max(0.0, self.shake_trauma - dt * 1.5)

        freq = S.SPEECH_FREQ[max(0, min(len(S.SPEECH_FREQ) - 1, cfg.get("speech_freq", 3)))]
        self.bubble_t += dt * max(0.25, freq)
        if self.bubble_t > 2.8:
            self.bubble_t = 0.0
            self.bubble_idx = (self.bubble_idx + 1) % 3

        # Camera framing tailored to the focused setting
        char_focus = cur_key in _CHAR_KEYS
        if char_focus:
            want_tx, want_ty = 4.2, 1.05
            want_dist = 3.25
            want_pitch = 0.16 + self.orbit_pitch
            want_yaw = 0.42 + math.sin(self.t * 0.42) * 0.32 + self.orbit_offset
            want_fov = 36.0
        elif cur_key == "debug_chase":
            want_tx, want_ty = 0.0, 1.15
            if cfg.get("debug_chase", False):
                want_dist, want_pitch, want_yaw, want_fov = 4.8, 0.14 + self.orbit_pitch, math.pi + self.orbit_offset, 44.0
            else:
                want_dist, want_pitch, want_yaw, want_fov = 11.2, 0.85 + self.orbit_pitch, 0.2 + self.orbit_offset, 38.0
        elif cur_key == "zoom_car":
            want_tx, want_ty = 0.0, 0.86
            want_dist = 8.0 / max(0.45, min(2.2, float(cfg.get("zoom_car", 1.0))))
            want_pitch = 0.50 + self.orbit_pitch
            want_yaw = 0.58 + self.t * 0.18 + self.orbit_offset
            want_fov = 38.0
        elif cur_key == "zoom_walk":
            want_tx, want_ty = 4.2, 1.02
            want_dist = 4.8 / max(0.45, min(2.2, float(cfg.get("zoom_walk", 1.0))))
            want_pitch = 0.42 + self.orbit_pitch
            want_yaw = 0.42 + self.orbit_offset
            want_fov = 38.0
        elif cur_key in ("lane_assist", "lane_assist_str", "steer_sens", "road_crews"):
            want_tx, want_ty = 0.0, 0.92
            want_dist = 6.6
            want_pitch = 0.28 + self.orbit_pitch
            want_yaw = math.pi + 0.08 * math.sin(self.t * 1.1) + self.orbit_offset
            want_fov = 40.0
        elif cur_key in ("car_gloss", "car_gloss_k", "car_wear_k"):
            want_tx, want_ty = 0.0, 0.78
            want_dist = 4.6
            want_pitch = 0.20 + self.orbit_pitch
            want_yaw = 0.55 + self.t * 0.40 + self.orbit_offset
            want_fov = 35.0
        elif cur_key in ("labels", "detail", "material_pack", "smog", "smog_level", "weather", "traffic"):
            want_tx, want_ty = 0.0, 1.6
            want_dist = 9.4
            want_pitch = 0.24 + self.orbit_pitch
            want_yaw = 0.36 + math.sin(self.t * 0.22) * 0.20 + self.orbit_offset
            want_fov = 44.0
        else:
            want_tx, want_ty = 0.0, 0.90
            want_dist = 6.4
            want_pitch = 0.24 + self.orbit_pitch
            want_yaw = 0.58 + self.t * 0.22 + self.orbit_offset
            want_fov = 38.0

        self.target_x.step(want_tx, dt)
        self.target_y.step(want_ty, dt)
        self.dist.step(want_dist, dt)
        self.pitch.step(want_pitch, dt)
        self.yaw.step(want_yaw, dt)
        self.fov.step(want_fov, dt)

        if self.ok_3d:
            self._render_3d(cfg, cur_key, cat)

    def _draw_building(self, bx, bz, bw, bh, bd, dark, seed, detail_lvl, pack_lvl):
        """Skopje brutalist/modern facade scaling detail with detail_lvl and palette with material_pack."""
        pack_shift = (0, 12, -10)[pack_lvl]
        base_d = (146 + (seed * 17) % 28 + pack_shift, 138 + (seed * 13) % 24 + pack_shift // 2, 128 + (seed * 11) % 22)
        base_n = (30 + (seed * 5) % 12, 33 + (seed * 7) % 12, 44 + (seed * 9) % 14)
        body_c = _mix_col(base_d, base_n, dark)
        trim_c = _mix_col((112, 108, 102), (22, 24, 34), dark)
        shop_c = _mix_col((82, 86, 94), (20, 22, 30), dark)

        rl.draw_cube(rl.Vector3(bx, bh * 0.5, bz), bw, bh, bd, body_c)
        if detail_lvl >= 1:
            rl.draw_cube(rl.Vector3(bx, 1.1, bz), bw + 0.14, 2.2, bd + 0.14, shop_c)
            rl.draw_cube(rl.Vector3(bx, bh + 0.18, bz), bw + 0.28, 0.36, bd + 0.28, trim_c)

        face_x = bx + (bw * 0.5 + 0.04 if bx < 0 else -bw * 0.5 - 0.04)
        floors = max(2, int((bh - 2.4) // 2.3))
        cols = max(2, int(bd // 1.9))
        for fl in range(floors):
            fy = 3.1 + fl * 2.25
            if fy > bh - 0.8:
                break
            if detail_lvl >= 2:
                rl.draw_cube(rl.Vector3(face_x, fy - 0.72, bz), 0.34, 0.16, bd * 0.84, trim_c)
            for ci in range(cols):
                wz = bz - (cols - 1) * 0.78 + ci * 1.56
                lit = ((seed + fl * 5 + ci * 3) % 3) != 0
                if dark > 0.30 and lit:
                    warm = ((seed + fl + ci) % 2) == 0
                    wc = rl.Color(255, 220, 134, 235) if warm else rl.Color(186, 222, 255, 225)
                else:
                    wc = _mix_col((78, 102, 128), (18, 22, 34), dark)
                rl.draw_cube(rl.Vector3(face_x, fy, wz), 0.06, 1.12, 0.96, wc)

    def _draw_lamp(self, lx, lz, dark, wet=0.0):
        side = -1.0 if lx < 0 else 1.0
        pole_c = _mix_col((68, 72, 78), (26, 28, 36), dark)
        rl.draw_cylinder(rl.Vector3(lx, 0.12, lz), 0.06, 0.09, 5.2, 8, pole_c)
        arm_x = lx - side * 0.75
        rl.draw_cube(rl.Vector3(arm_x, 5.25, lz), 1.55, 0.09, 0.09, pole_c)
        bulb_x = lx - side * 1.42
        lit = dark > 0.28 or wet > 0.45
        bulb_c = rl.Color(255, 224, 142, 255) if lit else rl.Color(210, 214, 220, 255)
        rl.draw_cube(rl.Vector3(bulb_x, 5.18, lz), 0.42, 0.10, 0.24, bulb_c)
        if lit:
            k = max(dark, wet * 0.55)
            rl.draw_sphere(rl.Vector3(bulb_x, 5.12, lz), 0.34, rl.Color(255, 222, 130, int(115 * k)))
            rl.draw_cylinder(rl.Vector3(bulb_x, 0.012, lz), 2.8, 2.8, 0.01, 18, rl.Color(255, 198, 108, int(68 * k)))
            if wet > 0.2:
                # Wet-asphalt elongated specular reflection streak
                rl.draw_cube(rl.Vector3(bulb_x, 0.015, lz), 0.75, 0.008, 3.6, rl.Color(255, 214, 144, int(92 * wet * k)))

    def _draw_tree(self, tx, tz, dark, seed, detail_lvl):
        sway = math.sin(self.t * 1.1 + seed) * 0.05
        trunk_c = _mix_col((88, 66, 48), (28, 22, 18), dark)
        rl.draw_cylinder(rl.Vector3(tx, 0.12, tz), 0.13, 0.19, 2.2, 8, trunk_c)
        c1 = _mix_col((62, 108, 56), (16, 30, 18), dark)
        c2 = _mix_col((78, 124, 64), (22, 38, 22), dark)
        rl.draw_sphere(rl.Vector3(tx + sway, 2.85, tz), 1.12, c1)
        if detail_lvl >= 1:
            rl.draw_sphere(rl.Vector3(tx + 0.55 + sway, 2.55, tz + 0.4), 0.78, c2)
            rl.draw_sphere(rl.Vector3(tx - 0.50 + sway, 2.60, tz - 0.35), 0.82, c1)
        if detail_lvl >= 2:
            rl.draw_sphere(rl.Vector3(tx + sway * 1.3, 3.45, tz + 0.1), 0.72, c2)

    def _render_3d(self, cfg, cur_key, cat):
        self._ensure_car(cfg, cur_key)
        self._ensure_ped(cfg)

        hour = self.sim_hour
        rain = self.rain_lvl
        detail_lvl = max(0, min(2, int(cfg.get("detail", 2))))
        pack_lvl = max(0, min(2, int(cfg.get("material_pack", 0))))
        dark, zen, hor, sunc, sun_v, elev = _sky_palette(hour, rain)

        d = max(2.2, self.dist.x)
        cy = self.target_y.x + math.sin(self.pitch.x) * d
        ch = math.cos(self.pitch.x) * d
        cx = self.target_x.x + math.sin(self.yaw.x) * ch
        cz = self.target_x.x * 0.0 + math.cos(self.yaw.x) * ch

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

        # Pre-project 3D world labels if labels setting is on
        self._proj_labels = []
        if cfg.get("labels", True):
            for ltxt, lx, ly, lz, lkind in _BUILDING_LABELS:
                sp = rl.get_world_to_screen_ex(rl.Vector3(lx, ly, lz), cam, _RT_W, _RT_H)
                if 20 < sp.x < _RT_W - 20 and 20 < sp.y < _RT_H - 30:
                    self._proj_labels.append((ltxt, int(sp.x), int(sp.y), lkind))

        try:
            gl3d.gloss_frame(cam.position, hour, dark, sun_v,
                             bool(cfg.get("car_gloss", True)),
                             float(cfg.get("car_gloss_k", 1.0)))
            carwear.set_strength(float(cfg.get("car_wear_k", 0.2)))
        except Exception:  # noqa: BLE001
            pass

        rl.begin_texture_mode(self.rt)
        rl.clear_background(_mix_col(zen, zen, 0.0))

        # ---- 2D Atmospheric Sky Dome + Clouds + Vodno + Millennium Cross
        mid_sky = (_lerp(zen[0], hor[0], 0.48), _lerp(zen[1], hor[1], 0.48), _lerp(zen[2], hor[2], 0.48))
        rl.draw_rectangle_gradient_v(0, 0, _RT_W, int(_RT_H * 0.42),
                                     rl.Color(int(zen[0]), int(zen[1]), int(zen[2]), 255),
                                     rl.Color(int(mid_sky[0]), int(mid_sky[1]), int(mid_sky[2]), 255))
        rl.draw_rectangle_gradient_v(0, int(_RT_H * 0.42), _RT_W, int(_RT_H * 0.58),
                                     rl.Color(int(mid_sky[0]), int(mid_sky[1]), int(mid_sky[2]), 255),
                                     rl.Color(int(hor[0]), int(hor[1]), int(hor[2]), 255))

        orb_x = int(_RT_W * (0.14 + 0.72 * ((hour - 6.0) % 24.0) / 13.0)) if dark < 0.6 else int(_RT_W * 0.80)
        orb_y = int(_RT_H * (0.46 - 0.34 * max(0.0, elev))) if dark < 0.6 else int(_RT_H * 0.20)
        if dark < 0.6:
            sun_a = max(0.0, 1.0 - rain * 0.85)
            if sun_a > 0.05:
                rl.draw_circle_gradient(rl.Vector2(orb_x, orb_y), 86,
                                        rl.Color(int(sunc[0]), int(sunc[1]), int(sunc[2]), int(115 * sun_a)),
                                        rl.Color(int(sunc[0]), int(sunc[1]), int(sunc[2]), 0))
                rl.draw_circle(orb_x, orb_y, 20, rl.Color(int(sunc[0]), int(sunc[1]), int(sunc[2]), int(255 * sun_a)))
            cloud_c = _mix_col((255, 252, 246), (112, 118, 128), rain, int((65 + 95 * rain) * (1.0 - dark * 0.6)))
            for ci in range(7 if rain > 0.3 else 5):
                cx_cl = int(((ci * 195 + self.t * (6 + ci * 1.5)) % (_RT_W + 240)) - 120)
                cy_cl = int(_RT_H * (0.10 + 0.06 * (ci % 3)))
                rl.draw_ellipse(cx_cl, cy_cl, 96, 20, cloud_c)
                rl.draw_ellipse(cx_cl + 36, cy_cl - 6, 62, 16, cloud_c)
        else:
            star_a = max(0.0, 1.0 - rain)
            if star_a > 0.08:
                for si in range(42):
                    stx = (si * 131 + 23) % _RT_W
                    sty = (si * 73 + 13) % int(_RT_H * 0.46)
                    tw = max(0, min(255, int((135 + 115 * math.sin(self.t * 2.2 + si * 1.9)) * dark * star_a)))
                    rl.draw_circle(stx, sty, 1.2 if si % 3 == 0 else 0.8, rl.Color(235, 242, 255, tw))
                rl.draw_circle_gradient(rl.Vector2(orb_x, orb_y), 44, rl.Color(210, 224, 255, int(70 * star_a)), rl.Color(210, 224, 255, 0))
                rl.draw_circle(orb_x, orb_y, 16, rl.Color(236, 242, 255, int(245 * star_a)))

        # Vodno silhouettes + Millennium Cross
        hy = int(_RT_H * 0.55)
        far_hill = _mix_col((92, 108, 128), (18, 24, 40), dark)
        near_hill = _mix_col((62, 76, 94), (12, 16, 30), dark)
        rl.draw_triangle(rl.Vector2(-60, hy + 55), rl.Vector2(_RT_W * 0.85, hy + 55),
                         rl.Vector2(_RT_W * 0.55, hy - 54), far_hill)
        rl.draw_triangle(rl.Vector2(-40, hy + 55), rl.Vector2(_RT_W * 0.68, hy + 55),
                         rl.Vector2(_RT_W * 0.27, hy - 78), near_hill)
        rl.draw_triangle(rl.Vector2(_RT_W * 0.40, hy + 55), rl.Vector2(_RT_W + 60, hy + 55),
                         rl.Vector2(_RT_W * 0.82, hy - 44), near_hill)
        mx_c, my_c = int(_RT_W * 0.27), hy - 78
        cross_c = rl.Color(255, 228, 136, 245) if dark > 0.30 else near_hill
        rl.draw_rectangle(mx_c - 2, my_c - 28, 4, 30, cross_c)
        rl.draw_rectangle(mx_c - 10, my_c - 20, 20, 4, cross_c)
        if dark > 0.30:
            rl.draw_circle_gradient(rl.Vector2(mx_c, my_c - 18), 32,
                                    rl.Color(255, 212, 104, int(115 * dark)), rl.Color(255, 212, 104, 0))

        # Distance atmospheric smog veil over Vodno & horizon (before 3D foreground!)
        sd = 0.0
        if cfg.get("smog", True):
            s_str = float(cfg.get("smog_level", 1.0))
            sd = smog_mod.density(hour, cfg.traffic_mult * 0.45) * s_str
            if sd > 0.02:
                smog_a = min(215, int(78 * sd))
                rl.draw_rectangle_gradient_v(0, int(_RT_H * 0.22), _RT_W, int(_RT_H * 0.44),
                                             rl.Color(158, 146, 122, 0),
                                             rl.Color(158, 146, 122, smog_a))

        # ---- 3D SKOPJE BOULEVARD SCENE
        rl.begin_mode_3d(cam)
        rl.rl_disable_backface_culling()

        # Wet asphalt darkens & gains reflective sheen during rain
        wet_k = rain * 0.45
        pack_asph = (0, 8, -8)[pack_lvl]
        asph_day = (max(20, int((58 + pack_asph) * (1.0 - wet_k))),
                    max(22, int((60 + pack_asph) * (1.0 - wet_k))),
                    max(26, int((66 + pack_asph) * (1.0 - wet_k * 0.85))))
        asph = _mix_col(asph_day, (14, 16, 22), dark)
        wear = _mix_col((int(48 * (1.0 - wet_k)), int(50 * (1.0 - wet_k)), int(56 * (1.0 - wet_k))), (11, 13, 18), dark)
        kerb_c = _mix_col((164, 160, 152), (54, 56, 66), dark)
        sw_a = _mix_col((138, 134, 126), (44, 46, 54), dark)
        sw_b = _mix_col((124, 120, 112), (38, 40, 48), dark)
        grass_c = _mix_col((72, 102, 62), (18, 28, 20), dark)

        rl.draw_plane(rl.Vector3(0.0, -0.04, 0.0), rl.Vector2(68.0, 68.0), grass_c)
        rl.draw_cube(rl.Vector3(0.0, -0.025, 0.0), 8.6, 0.05, 58.0, asph)
        for tx_w in (-2.5, -1.3, 1.3, 2.5):
            rl.draw_cube(rl.Vector3(tx_w, 0.002, 0.0), 0.55, 0.004, 58.0, wear)

        # Wet puddles & animated ripple rings on the asphalt when raining
        if rain > 0.15:
            pud_c = _mix_col((int(hor[0] * 0.85), int(hor[1] * 0.88), int(hor[2] * 0.96)),
                             (46, 58, 86), dark, int(118 * rain))
            for pi, (px_p, pz_p, pr_p) in enumerate(((-2.2, 2.6, 1.35), (2.4, -2.2, 1.5), (-1.8, -6.5, 1.6), (1.9, 5.2, 1.2))):
                rl.draw_cylinder(rl.Vector3(px_p, 0.006, pz_p), pr_p, pr_p, 0.004, 16, pud_c)
                rip = ((self.t * 1.4 + pi * 0.31) % 1.0) * pr_p * 0.9
                rl.draw_cylinder_wires(rl.Vector3(px_p, 0.011, pz_p), rip, rip, 0.002, 14,
                                       rl.Color(210, 232, 255, int(140 * (1.0 - rip / pr_p) * rain)))

        # Kerbstones & tiled sidewalks
        for side in (-1.0, 1.0):
            rl.draw_cube(rl.Vector3(side * 4.4, 0.06, 0.0), 0.24, 0.14, 58.0, kerb_c)
            rl.draw_cube(rl.Vector3(side * 6.6, 0.06, 0.0), 4.2, 0.13, 58.0, sw_a)
            if pack_lvl >= 1 or detail_lvl >= 1:
                for ti in range(-18, 20, 2):
                    rl.draw_cube(rl.Vector3(side * 6.6, 0.126, ti), 3.9, 0.004, 0.92, sw_b)

        # Boulevard lane markings + zebra crosswalk
        moving = cur_key in ("lane_assist", "lane_assist_str", "steer_sens", "pollution", "traffic")
        scroll_z = (self.t * 4.8) % 4.0 if moving else 0.0
        mark_c = _mix_col((238, 234, 218), (176, 174, 158), dark * 0.45)
        for zi in range(-22, 26, 4):
            rl.draw_cube(rl.Vector3(0.0, 0.005, zi - scroll_z), 0.13, 0.006, 1.85, mark_c)
        rl.draw_cube(rl.Vector3(-4.05, 0.005, 0.0), 0.12, 0.006, 56.0, mark_c)
        rl.draw_cube(rl.Vector3(4.05, 0.005, 0.0), 0.12, 0.006, 56.0, mark_c)
        if not moving:
            for xi in range(-3, 4):
                rl.draw_cube(rl.Vector3(xi * 1.05, 0.006, 6.2), 0.52, 0.006, 2.3, mark_c)

        # Skopje buildings (count & detail respond to detail setting)
        b_list = (
            (-12.2, -13.0, 6.4, 11.5, 7.6), (12.2, -14.0, 6.8, 13.0, 8.0),
            (-12.0, -3.2, 6.0, 8.8, 7.2), (12.2, -3.5, 6.2, 9.6, 7.0),
            (-12.2, 7.2, 6.2, 10.2, 7.4), (12.2, 7.5, 6.4, 8.6, 7.2),
            (-12.5, -24.0, 7.0, 15.0, 8.5), (12.5, -25.0, 7.2, 14.0, 8.5),
        )
        max_b = (4, 6, 8)[detail_lvl]
        for bi, (bx, bz, bw, bh, bd) in enumerate(b_list[:max_b]):
            self._draw_building(bx, bz, bw, bh, bd, dark, bi + 1, detail_lvl, pack_lvl)

        for lz in ((-14.5, -5.5, 11.5) if detail_lvl >= 1 else (-5.5, 11.5)):
            self._draw_lamp(-4.8, lz, dark, rain)
        for lz in ((-11.5, 10.5) if detail_lvl >= 1 else (10.5,)):
            self._draw_lamp(4.8, lz, dark, rain)

        trees = ((-6.9, -8.5), (-6.9, 3.2), (6.9, -9.5), (6.9, 6.8))
        for ti, (tx, tz) in enumerate(trees[: (2, 3, 4)[detail_lvl]]):
            self._draw_tree(tx, tz, dark, ti + 1, detail_lvl)

        # Road-crew cones + animated fresh white paint strip when enabled
        if cfg.get("road_crews", True) and (cur_key == "road_crews" or cat == 3):
            for ci in range(5):
                cz_c = -4.2 + ci * 2.1
                rl.draw_cylinder(rl.Vector3(-2.6, 0.01, cz_c), 0.05, 0.21, 0.52, 10, rl.Color(246, 112, 24, 255))
                rl.draw_cylinder(rl.Vector3(-2.6, 0.23, cz_c), 0.11, 0.14, 0.11, 10, rl.Color(250, 250, 250, 255))
            paint_len = 2.0 + ((self.t * 2.2) % 7.5)
            rl.draw_cube(rl.Vector3(-2.05, 0.008, -4.0 + paint_len * 0.5), 0.18, 0.006, paint_len, rl.Color(255, 255, 255, 250))

        # Passing 3D traffic cars scaled by traffic density
        if self.traf_mod is not None and (cur_key == "traffic" or cfg.traffic_mult >= 1.0):
            n_cars = max(1, min(5, int(round(cfg.traffic_mult * 2.0)))) if cur_key == "traffic" else 1
            for ti in range(n_cars):
                lane_x = -2.35 if ti % 2 == 0 else 2.35
                dir_s = 1.0 if lane_x < 0 else -1.0
                tz_c = (((self.t * 7.2 + ti * (42.0 / n_cars)) % 42.0) - 21.0) * dir_s
                if abs(tz_c) < 3.6 and abs(lane_x) < 1.5:
                    continue
                yaw_t = -90.0 if dir_s > 0 else 90.0
                rl.draw_cube(rl.Vector3(lane_x, 0.008, tz_c), 1.8, 0.004, 3.8, rl.Color(6, 8, 14, 140))
                rl.draw_model_ex(self.traf_mod, rl.Vector3(lane_x, 0.015, tz_c),
                                 rl.Vector3(0.0, 1.0, 0.0), yaw_t, rl.Vector3(1.0, 1.0, 1.0), rl.WHITE)

        # Car weave & lane-assist showcase
        car_x, car_yaw = 0.0, 0.0
        if cur_key in ("lane_assist", "lane_assist_str", "steer_sens"):
            sens = float(cfg.get("steer_sens", 1.0))
            la_on = bool(cfg.get("lane_assist", True))
            la_str = (0.35, 0.65, 1.0)[max(0, min(2, int(cfg.get("lane_assist_str", 2))))]
            amp = 0.85 * (1.0 - 0.62 * la_str) if la_on else 1.05
            car_x = math.sin(self.t * (1.2 + 0.9 * sens)) * amp
            car_yaw = -math.cos(self.t * (1.2 + 0.9 * sens)) * 12.0 * amp
            if la_on:
                cor_c = rl.Color(60, 240, 140, int(90 + 80 * la_str))
                rl.draw_cube(rl.Vector3(-1.35, 0.012, 0.0), 0.14, 0.008, 11.0, cor_c)
                rl.draw_cube(rl.Vector3(1.35, 0.012, 0.0), 0.14, 0.008, 11.0, cor_c)

        # Main 3D Skopje vehicle
        if self.car_mod is not None:
            sh_dx = -sun_v[0] * 0.65 if dark < 0.55 else 0.0
            sh_dz = -sun_v[2] * 0.65 if dark < 0.55 else 0.0
            rl.draw_cube(rl.Vector3(car_x + sh_dx, 0.006, sh_dz), 2.1, 0.004, 4.3, rl.Color(8, 10, 16, int(75 * (1.0 - dark * 0.5))))
            rl.draw_cube(rl.Vector3(car_x, 0.008, 0.0), 1.82, 0.004, 3.85, rl.Color(6, 8, 14, 155))
            rl.draw_model_ex(self.car_mod, rl.Vector3(car_x, 0.015, 0.0),
                             rl.Vector3(0.0, 1.0, 0.0), car_yaw - 90.0, rl.Vector3(1.0, 1.0, 1.0), rl.WHITE)

        # Headlights & taillights (night or rain)
        if dark > 0.28 or rain > 0.35:
            hl_k = max(dark, rain * 0.7)
            hl_a = int(115 * hl_k)
            rl.draw_cube(rl.Vector3(car_x - 0.58, 0.02, 3.9), 0.95, 0.015, 4.4, rl.Color(255, 244, 198, hl_a))
            rl.draw_cube(rl.Vector3(car_x + 0.58, 0.02, 3.9), 0.95, 0.015, 4.4, rl.Color(255, 244, 198, hl_a))
            rl.draw_sphere(rl.Vector3(car_x - 0.58, 0.62, 1.92), 0.11, rl.Color(255, 250, 224, int(230 * hl_k)))
            rl.draw_sphere(rl.Vector3(car_x + 0.58, 0.62, 1.92), 0.11, rl.Color(255, 250, 224, int(230 * hl_k)))
            rl.draw_sphere(rl.Vector3(car_x - 0.58, 0.64, -1.90), 0.09, rl.Color(255, 36, 42, int(220 * hl_k)))
            rl.draw_sphere(rl.Vector3(car_x + 0.58, 0.64, -1.90), 0.09, rl.Color(255, 36, 42, int(220 * hl_k)))

        # Exhaust plumes scaled by pollution
        poll = float(cfg.get("pollution", 1.0))
        if poll > 0.05:
            puffs = max(2, min(14, int(3 + poll * 4)))
            for pi in range(puffs):
                age = (self.t * 1.25 + pi / puffs) % 1.0
                px_e = car_x - 0.52 + math.sin(self.t * 1.8 + pi) * 0.16 * age
                py_e = 0.30 + age * (0.52 + 0.32 * poll)
                pz_e = -2.08 - age * (1.35 + 0.65 * poll)
                rad = (0.08 + age * 0.24) * (0.65 + 0.35 * poll)
                pa = int(min(185, (1.0 - age) * 95 * min(2.2, poll)))
                rl.draw_sphere(rl.Vector3(px_e, py_e, pz_e), rad, rl.Color(126, 122, 116, pa))

        # Emergency sirens + helicopter searchlight cone at 3+ stars
        stars = int(cfg.get("debug_stars", 0))
        siren_on = (cur_key in ("debug_stars", "wanted_on") and (stars > 0 or cfg.get("wanted_on"))) or \
                   (cur_key == "ambulance" and cfg.get("ambulance")) or \
                   (cur_key == "fire" and cfg.get("fire"))
        if siren_on:
            phase = int(self.t * 7.5) % 2
            c_l = rl.Color(255, 42, 60, 220) if phase == 0 else rl.Color(40, 120, 255, 55)
            c_r = rl.Color(40, 120, 255, 220) if phase == 1 else rl.Color(255, 42, 60, 55)
            rl.draw_sphere(rl.Vector3(car_x - 0.42, 1.82, 0.12), 0.22, c_l)
            rl.draw_sphere(rl.Vector3(car_x + 0.42, 1.82, 0.12), 0.22, c_r)
            glow_c = rl.Color(255, 42, 60, 72) if phase == 0 else rl.Color(40, 120, 255, 72)
            rl.draw_cube(rl.Vector3(car_x, 0.014, 0.0), 4.8, 0.008, 6.4, glow_c)
            if cur_key in ("debug_stars", "wanted_on") and stars >= 3:
                # Sweeping police helicopter searchlight pool on the boulevard
                sx_h = math.sin(self.t * 1.7) * 3.2
                sz_h = math.cos(self.t * 1.2) * 3.4
                rl.draw_cylinder(rl.Vector3(sx_h, 0.016, sz_h), 2.2, 2.2, 0.01, 20, rl.Color(220, 236, 255, 90))
                rl.draw_cylinder(rl.Vector3(sx_h, 0.02, sz_h), 0.35, 2.2, 7.5, 16, rl.Color(210, 232, 255, 34))

        # ---- 3D HERO + EXTRA PEDESTRIANS (scaled by peds density)
        if self.ped_mods:
            aggro = int(cfg.get("aggro", 1))
            n_peds = max(1, min(5, int(round(cfg.ped_mult * 1.8)))) if cur_key == "peds" else 1
            raining_stage = rain > 0.08
            umbs = gl3d.umbrella_models() if raining_stage else None
            for pi in range(n_peds):
                use_umb = raining_stage and not (pi == 0 and cur_key == "aggro" and aggro >= 2)
                if pi == 0:
                    if cur_key == "aggro" and aggro >= 2:
                        phase_a = self.t % 2.2
                        fr = (characterart.PUNCH_BASE + min(3, int(phase_a / 0.7 * 4))) if phase_a < 0.7 else 12
                        ped_z = 0.2
                    elif cur_key == "peds":
                        base = characterart.UMB_WALK_BASE if use_umb else characterart.WALK_BASE
                        fr = base + int(self.t * 14.0) % characterart.GAIT_STEPS
                        ped_z = ((self.t * 1.15 + 3.0) % 6.0) - 3.0
                    else:
                        fr = characterart.UMB_IDLE if use_umb else 12
                        ped_z = 0.2
                    ped_x = 4.2 if cur_key in _CHAR_KEYS else 5.0
                    yaw_p = 0.0 if cur_key == "peds" else -38.0
                else:
                    base = characterart.UMB_WALK_BASE if use_umb else characterart.WALK_BASE
                    fr = base + int(self.t * (13.0 + pi * 0.8) + pi * 5) % characterart.GAIT_STEPS
                    side_p = 1.0 if pi % 2 == 1 else -1.0
                    ped_x = side_p * (5.2 + (pi % 2) * 0.7)
                    ped_z = ((((self.t * (1.0 + pi * 0.2) + pi * 3.1) % 14.0) - 7.0) * side_p)
                    yaw_p = 0.0 if side_p > 0 else 180.0
                pm = self.ped_mods.get(fr) or self.ped_mods.get(12) or next(iter(self.ped_mods.values()))
                ped_y = 0.13 if abs(ped_x) >= 4.35 else 0.015
                breath = 1.0 + 0.008 * math.sin(self.t * 2.2 + pi)
                rl.draw_cylinder(rl.Vector3(ped_x, ped_y + 0.004, ped_z), 0.34, 0.34, 0.005, 14, rl.Color(8, 8, 14, 145))
                rl.draw_model_ex(pm, rl.Vector3(ped_x, ped_y, ped_z),
                                 rl.Vector3(0.0, 1.0, 0.0), yaw_p,
                                 rl.Vector3(1.0, breath, 1.0), rl.WHITE)
                if use_umb and umbs:
                    grip = getattr(self, "ped_grips", {}).get(fr)
                    if grip is not None and len(grip) > 2 and grip[2] is not None:
                        lh = grip[2]
                        yr = math.radians(-yaw_p)
                        c_, s_ = math.cos(yr), math.sin(yr)
                        ux = ped_x + c_ * lh[0] - s_ * lh[2]
                        uy = ped_y + lh[1] * breath
                        uz = ped_z + s_ * lh[0] + c_ * lh[2]
                        rl.draw_model_ex(umbs[(self.hero_idx + pi) % len(umbs)], rl.Vector3(ux, uy, uz),
                                         rl.Vector3(0.0, 1.0, 0.0), yaw_p, rl.Vector3(1.0, 1.0, 1.0), rl.WHITE)

        rl.rl_enable_backface_culling()
        rl.end_mode_3d()

        # ---- 2D POST-PASSES INSIDE THE 3D STAGE
        # 1. Foreground atmospheric smog tint
        if sd > 0.02:
            rl.draw_rectangle(0, 0, _RT_W, _RT_H, rl.Color(154, 142, 118, min(145, int(44 * sd))))

        # 2. Animated slanted rain streaks
        if rain > 0.08:
            n_drops = int(28 + 95 * rain)
            rc = rl.Color(200, 224, 255, int(155 * rain))
            for ri in range(n_drops):
                rx_d = ((ri * 97 + self.t * (140 + (ri % 5) * 28)) % (_RT_W + 80)) - 40
                ry_d = ((ri * 131 + self.t * (680 + (ri % 7) * 65)) % (_RT_H + 60)) - 30
                rl.draw_line_ex(rl.Vector2(rx_d, ry_d), rl.Vector2(rx_d - 6, ry_d + 22 + (ri % 3) * 6), 1.5, rc)

        # 3. Live 3D projected world labels (when labels setting is ON)
        if cfg.get("labels", True) and (cur_key == "labels" or cat == 1):
            for ltxt, lx, ly, lkind in self._proj_labels:
                sz = 18 if lkind == "land" else 15
                wpx = font.measure_text(ltxt, sz, True)
                px, py = lx - wpx // 2, ly
                if lkind == "land":
                    rl.draw_rectangle_rounded(rl.Rectangle(px - 8, py - 4, wpx + 16, sz + 8), 0.3, 5, rl.Color(20, 40, 90, 215))
                    font.draw_text(ltxt, px, py, sz, rl.WHITE, True)
                else:
                    rl.draw_rectangle_rounded(rl.Rectangle(px - 6, py - 3, wpx + 12, sz + 6), 0.3, 5, rl.Color(250, 214, 80, 232))
                    font.draw_text(ltxt, px, py, sz, rl.Color(36, 26, 10, 255), True)

        # 4. Live Skopje comic speech bubble above the 3D hero
        if cur_key in ("lang", "speech_freq", "voice_colour", "peds", "aggro") and self.bubble_t < 2.1:
            tier_l = max(0, min(2, int(cfg.get("lang", 1))))
            line = _SPEECH_SAMPLES[tier_l][self.bubble_idx % len(_SPEECH_SAMPLES[tier_l])]
            tw = font.measure_text(line, 24, CD) + 28
            bx_s = max(20, min(_RT_W - tw - 20, _RT_W // 2 - tw // 2 + 36))
            by_s = 50
            rl.draw_rectangle(bx_s + 4, by_s + 4, tw, 38, rl.Color(0, 0, 0, 165))
            rl.draw_rectangle(bx_s, by_s, tw, 38, rl.Color(255, 250, 236, 248))
            rl.draw_rectangle_lines_ex(rl.Rectangle(bx_s, by_s, tw, 38), 3, rl.Color(20, 14, 28, 255))
            font.draw_text(line, bx_s + 14, by_s + 6, 24, rl.Color(20, 14, 28, 255), bold=CD)

        rl.end_texture_mode()

    def draw(self, M, th, rect, cfg, cur_key, cat, in_game, slots=()):
        """Draw the always-alive 3D viewport + contextual overlays for the active setting."""
        rx, ry, rw, rh = rect
        self._btn_rects.clear()
        rl.draw_rectangle(rx + 5, ry + 5, rw, rh, th["shadow"])
        rl.draw_rectangle(rx, ry, rw, rh, rl.Color(16, 18, 28, 255))

        # Always draw the live 3D Skopje boulevard first!
        if self.ok_3d and self.rt is not None:
            src = rl.Rectangle(0, 0, float(self.rt.texture.width), -float(self.rt.texture.height))
            dst = rl.Rectangle(float(rx), float(ry), float(rw), float(rh))
            rl.draw_texture_pro(self.rt.texture, src, dst, rl.Vector2(0, 0), 0.0, rl.WHITE)

            # Real soft-focus bokeh preview pass when inspecting DOF!
            if cur_key in ("dof", "dof_k", "dof_g") and cfg.get("dof", False):
                dk = max(0.0, min(3.0, float(cfg.get("dof_k", 1.0))))
                dg = max(0.0, min(3.0, float(cfg.get("dof_g", 0.4))))
                if dk > 0.05 and dg > 0.02:
                    band_h = max(32, int(rh * (0.18 + 0.12 * min(2.0, dg))))
                    # Blur top (background) & bottom (foreground) bands using multi-tap offset draws
                    for sy_b, sh_b in ((ry, max(20, (rh - band_h) // 2)),
                                       (ry + (rh + band_h) // 2, max(20, (rh - band_h) // 2))):
                        rl.begin_scissor_mode(int(rx), int(sy_b), int(rw), int(sh_b))
                        spread = 2.5 + dk * 3.8
                        for ox, oy in ((-spread, 0), (spread, 0), (0, -spread * 0.7), (0, spread * 0.7)):
                            rl.draw_texture_pro(self.rt.texture, src,
                                                rl.Rectangle(rx + ox, ry + oy, float(rw), float(rh)),
                                                rl.Vector2(0, 0), 0.0, rl.Color(255, 255, 255, 72))
                        rl.end_scissor_mode()
                    # Crisp focus band indicator lines
                    fy0, fy1 = ry + (rh - band_h) // 2, ry + (rh + band_h) // 2
                    rl.draw_line(rx + 12, fy0, rx + rw - 12, fy0, rl.Color(255, 224, 70, 140))
                    rl.draw_line(rx + 12, fy1, rx + rw - 12, fy1, rl.Color(255, 224, 70, 140))

        char_focus = cur_key in _CHAR_KEYS

        # Live Gameplay HUD Preview overlaid directly on the 3D world when inspecting HUD style or FPS!
        if cur_key in ("hud_style", "show_fps"):
            hk.draw_mini_preview(rx + 6, ry + 42, rw - 12, rh - 84, int(cfg.get("hud_style", 0)), bool(cfg.get("show_fps", True)))
            st_hud = hk.STYLES[int(cfg.get("hud_style", 0)) % len(hk.STYLES)]
            sub = f"HUD СТИЛ {int(cfg.get('hud_style', 0)) + 1}/10 · {st_hud['name']} — {st_hud['desc']}"
            rl.draw_rectangle(rx + 10, ry + rh - 34, rw - 20, 26, rl.Color(10, 10, 18, 215))
            font.draw_text(font.fit(sub, 16, rw - 36, CD), rx + 18, ry + rh - 30, 16, th["a2"], bold=CD)
        elif cat == 5 and cur_key in _AUDIO_KEYS:
            self._draw_audio_overlay(th, rx + 10, ry + rh - 146, rw - 20, 136, cfg, cur_key)
        elif cat == 0 and in_game:
            self._draw_dossier_overlay(th, rx + 10, ry + rh - 134, rw - 20, 124, cfg, slots)
        elif cur_key in _DISPLAY_KEYS:
            self._draw_display_overlay(th, rx + 10, ry + rh - 96, rw - 20, 86, cfg, cur_key)
        elif cur_key == "theme":
            self._draw_theme_strip(M, th, rx + 10, ry + rh - 76, rw - 20, 66, cfg)
        elif cur_key in _CLOCK_KEYS:
            self._draw_clock_graph(th, rx + 10, ry + rh - 70, rw - 20, 60, cfg)
        elif cur_key in _PERF_KEYS:
            self._draw_perf_strip(th, rx + 10, ry + rh - 42, rw - 20, 32, cfg)
        elif cur_key in ("debug_stars", "wanted_on", "debug_nolaw"):
            self._draw_wanted_strip(th, rx + 10, ry + rh - 44, rw - 20, 34, cfg)
        elif cur_key == "aggro":
            self._draw_aggro_strip(th, rx + 10, ry + rh - 42, rw - 20, 32, cfg)
        else:
            hint = "влечи со глувчето за ротација · < > смени модел"
            hw = font.measure_text(hint, 15, CD) + 16
            rl.draw_rectangle(rx + 10, ry + rh - 30, hw, 22, rl.Color(12, 10, 20, 165))
            font.draw_text(hint, rx + 18, ry + rh - 27, 15, rl.Color(224, 224, 236, 225), bold=CD)

        # Top-left live status tag + top-right model switcher
        self._draw_top_bar(th, rx, ry, rw, cfg, cur_key, char_focus)
        rl.draw_rectangle_lines_ex(rl.Rectangle(rx, ry, rw, rh), 3, th["ink"])

    def _draw_top_bar(self, th, rx, ry, rw, cfg, cur_key, char_focus):
        h_int = int(self.sim_hour) % 24
        m_int = int((self.sim_hour % 1.0) * 60)
        tag = f"ВО ЖИВО · {h_int:02d}:{m_int:02d}"
        if cur_key == "weather":
            tag = f"ВРЕМЕ · {S.WEATHER[int(cfg['weather'])].upper()}"
        elif cur_key in ("car_gloss", "car_gloss_k"):
            tag = f"СЈАЈ · {int(cfg['car_gloss_k'] * 100)}%" if cfg["car_gloss"] else "СЈАЈ · ИСКЛУЧЕН"
        elif cur_key == "car_wear_k":
            wk = int(round(cfg.get("car_wear_k", 0.2) * 100))
            tag = f"ИСТРОШЕНОСТ · {wk}%" if wk > 0 else "ИСТРОШЕНОСТ · НОВИ"
        elif cur_key == "hud_style":
            tag = f"HUD · {hk.STYLE_NAMES[int(cfg.get('hud_style', 0)) % len(hk.STYLE_NAMES)].upper()}"
        elif char_focus:
            tag = f"ЛИК · ДЕТАЛИ {cfg['character_detail'] + 1}/3"
        elif cur_key in ("zoom_car", "zoom_walk"):
            tag = f"КАМЕРА · {cfg[cur_key]:.2f}x".replace(".", ",")
        elif cur_key in ("dof", "dof_k", "dof_g"):
            tag = f"DOF · {int(cfg['dof_k'] * 100)}%" if cfg["dof"] else "DOF · ИСКЛУЧЕНО"

        tw = min(rw // 2, font.measure_text(tag, 16, CD) + 26)
        rl.draw_rectangle(rx + 10, ry + 10, tw, 26, rl.Color(12, 10, 20, 210))
        rl.draw_circle(rx + 20, ry + 23, 4, th["a1"])
        font.draw_text(font.fit(tag, 16, tw - 24, CD), rx + 28, ry + 14, 16, rl.WHITE, bold=CD)

        # Clickable < Model Name > + АВТО switcher on top-right
        by, bh = ry + 10, 26
        m = rl.get_mouse_position()

        def pill_btn(name, x, w, label, active=False):
            self._btn_rects[name] = (x, by, w, bh)
            hot = x <= m.x < x + w and by <= m.y < by + bh
            bg = th["a1"] if (hot or active) else rl.Color(16, 14, 26, 210)
            rl.draw_rectangle(x, by, w, bh, bg)
            rl.draw_rectangle_lines_ex(rl.Rectangle(x, by, w, bh), 1, th["a2"] if (hot or active) else rl.Color(95, 90, 115, 200))
            t_w = font.measure_text(label, 15, CD)
            font.draw_text(label, x + (w - t_w) // 2, by + 5, 15, rl.WHITE, bold=CD)

        auto_w = 52
        auto_x = rx + rw - auto_w - 10
        pill_btn("auto", auto_x, auto_w, "АВТО", active=self.auto_cycle)

        if char_focus:
            prev_k, next_k, title = "hero_prev", "hero_next", self.hero_name()
        else:
            prev_k, next_k, title = "car_prev", "car_next", self.car_name(cur_key)

        name_w = min(190, max(108, font.measure_text(title, 15, CD) + 18))
        nx_r = auto_x - 28 - 4
        nx_mid = nx_r - name_w
        nx_l = nx_mid - 28
        if nx_l > rx + tw + 16:
            pill_btn(prev_k, nx_l, 26, "<")
            rl.draw_rectangle(nx_mid, by, name_w, bh, rl.Color(16, 14, 26, 210))
            rl.draw_rectangle_lines_ex(rl.Rectangle(nx_mid, by, name_w, bh), 1, rl.Color(95, 90, 115, 200))
            fit_t = font.fit(title, 15, name_w - 10, CD)
            font.draw_text(fit_t, nx_mid + (name_w - font.measure_text(fit_t, 15, CD)) // 2, by + 5, 15, rl.WHITE, bold=CD)
            pill_btn(next_k, nx_r, 26, ">")

    def _draw_clock_graph(self, th, x, y, w, h, cfg):
        rl.draw_rectangle(x, y, w, h, rl.Color(12, 10, 22, 208))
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
        font.draw_text("24ч: СООБРАЌАЈ (жолта) · СМОГ (сива)", x + 8, y + 3, 14, rl.Color(235, 235, 245, 230), bold=CD)

    def _draw_perf_strip(self, th, x, y, w, h, cfg):
        score = _perf_score(cfg)
        rl.draw_rectangle(x, y, w, h, rl.Color(12, 10, 22, 212))
        col = rl.Color(74, 220, 120, 255) if score < 48 else (rl.Color(246, 200, 62, 255) if score < 76 else rl.Color(245, 76, 86, 255))
        lab = "ОПТОВАРУВАЊЕ НА GPU:"
        lw = font.measure_text(lab, 16, CD)
        font.draw_text(lab, x + 8, y + 8, 16, rl.WHITE, bold=CD)
        bx, bw = x + lw + 16, max(60, w - lw - 76)
        rl.draw_rectangle(bx, y + 10, bw, 12, rl.Color(42, 42, 54, 255))
        rl.draw_rectangle(bx, y + 10, int(bw * score / 100.0), 12, col)
        font.draw_text(f"{score}%", bx + bw + 8, y + 7, 17, col, bold=CD)

    def _draw_wanted_strip(self, th, x, y, w, h, cfg):
        stars = int(cfg.get("debug_stars", 0))
        rl.draw_rectangle(x, y, w, h, rl.Color(12, 10, 22, 212))
        on = bool(cfg.get("wanted_on", True)) and not bool(cfg.get("debug_nolaw", False))
        lbl = f"ПОТЕРА: {stars}/6" if on else "ПОТЕРА: ИСКЛУЧЕНА"
        font.draw_text(lbl, x + 10, y + 8, 17, rl.Color(255, 214, 60, 255) if on else rl.Color(160, 160, 175, 220), bold=CD)
        for i in range(6):
            sx = x + w - 165 + i * 26
            col = rl.Color(255, 214, 60, 255) if (on and i < stars) else rl.Color(62, 60, 74, 220)
            rl.draw_poly(rl.Vector2(sx, y + h // 2), 5, 9.0, -90.0, col)

    def _draw_aggro_strip(self, th, x, y, w, h, cfg):
        a = max(0, min(len(S.AGGRO) - 1, int(cfg.get("aggro", 1))))
        rl.draw_rectangle(x, y, w, h, rl.Color(12, 10, 22, 212))
        cols = (rl.Color(74, 220, 120, 255), rl.Color(246, 210, 62, 255),
                rl.Color(246, 134, 44, 255), rl.Color(242, 58, 72, 255))
        font.draw_text(f"АГРЕСИВНОСТ: {S.AGGRO[a].upper()}", x + 10, y + 7, 17, cols[a], bold=CD)

    def _draw_audio_overlay(self, th, x, y, w, h, cfg, cur_key):
        rl.draw_rectangle(x, y, w, h, rl.Color(12, 10, 22, 218))
        rl.draw_rectangle_lines_ex(rl.Rectangle(x, y, w, h), 1.5, th["a1"])
        font.draw_text("ЗВУЧЕН МИКСЕР ВО ЖИВО", x + 12, y + 8, 17, th["a2"], bold=CD)
        buses = (
            ("vol_master", "ГЛАВЕН"), ("vol_sfx", "ЕФЕКТИ"), ("vol_engine", "МОТОР"),
            ("vol_traffic", "СООБР."), ("vol_ambient", "АМБИЕНТ"), ("vol_speech", "ГОВОР"), ("vol_radio", "РАДИО"),
        )
        n = len(buses)
        gap = 8
        cw = max(24, (w - 24 - gap * (n - 1)) // n)
        bh_max = h - 54
        base_y = y + h - 22
        master = float(cfg.get("vol_master", 0.8))
        for i, (k, lbl) in enumerate(buses):
            bx = x + 12 + i * (cw + gap)
            val = float(cfg.get(k, 0.8))
            eff = val if k == "vol_master" else val * master
            pulse = self.bus_pulse.get(k, 0.0)
            wave = 0.05 * math.sin(self.t * (4.2 + i * 0.7) + i) * eff
            lvl = max(0.0, min(1.0, eff + pulse * 0.25 + wave))
            rl.draw_rectangle(bx, base_y - bh_max, cw, bh_max, rl.Color(28, 26, 40, 220))
            segs = 10
            sh = max(3, (bh_max - 4) // segs)
            lit = int(round(lvl * segs))
            for si in range(lit):
                sc = rl.Color(66, 224, 128, 255) if si < 6 else (rl.Color(250, 212, 54, 255) if si < 8 else rl.Color(246, 62, 82, 255))
                rl.draw_rectangle(bx + 3, base_y - 4 - (si + 1) * sh, cw - 6, sh - 2, sc)
            if k == cur_key:
                rl.draw_rectangle_lines_ex(rl.Rectangle(bx - 1, base_y - bh_max - 1, cw + 2, bh_max + 2), 2, th["a1"])
            tw = font.measure_text(lbl, 13, CD)
            font.draw_text(lbl, bx + (cw - tw) // 2, base_y + 3, 13, th["a2"] if k == cur_key else rl.Color(220, 220, 232, 225), bold=CD)

    def _draw_display_overlay(self, th, x, y, w, h, cfg, cur_key):
        rl.draw_rectangle(x, y, w, h, rl.Color(12, 10, 22, 216))
        rl.draw_rectangle_lines_ex(rl.Rectangle(x, y, w, h), 1.5, th["a1"])
        rw_s, rh_s = S.RESOLUTIONS[max(0, min(len(S.RESOLUTIONS) - 1, cfg["resolution"]))]
        aa_s = S.AA[max(0, min(len(S.AA) - 1, cfg["aa"]))]
        sc_s = S.SCALE[max(0, min(len(S.SCALE) - 1, cfg["scale"]))]
        mode_s = "ЦЕЛ ЕКРАН" if cfg.get("fullscreen") else "ПРОЗОРЕЦ"
        font.draw_text(f"ЕКРАН · {S.res_label(rw_s, rh_s)} · {mode_s}", x + 12, y + 10, 19, th["a2"], bold=CD)
        font.draw_text(f"AA: {aa_s}   ·   СКАЛИРАЊЕ: {sc_s}", x + 12, y + 36, 15, rl.WHITE, bold=CD)
        self._draw_perf_strip(th, x + 8, y + h - 34, w - 16, 26, cfg)

    def _draw_theme_strip(self, M, th, x, y, w, h, cfg):
        rl.draw_rectangle(x, y, w, h, rl.Color(12, 10, 22, 218))
        rl.draw_rectangle_lines_ex(rl.Rectangle(x, y, w, h), 1.5, th["a1"])
        cur_i = int(cfg.get("theme", 5)) % len(M.THEMES)
        font.draw_text(f"ТЕМА {cur_i + 1}/{len(M.THEMES)}: {M.THEMES[cur_i][0].upper()}", x + 10, y + 6, 16, th["a2"], bold=CD)
        gap = 6
        sw = max(20, (w - 20 - gap * (len(M.THEMES) - 1)) // len(M.THEMES))
        for ti, td in enumerate(M.THEMES):
            sx = x + 10 + ti * (sw + gap)
            sy = y + 30
            rl.draw_rectangle(sx, sy, sw, 26, td[1])
            rl.draw_rectangle(sx, sy + 18, sw // 2, 8, td[3])
            rl.draw_rectangle(sx + sw // 2, sy + 18, sw - sw // 2, 8, td[4])
            rl.draw_rectangle_lines_ex(rl.Rectangle(sx, sy, sw, 26), 2.5 if ti == cur_i else 1.0,
                                       rl.WHITE if ti == cur_i else rl.Color(90, 90, 105, 180))

    def _draw_dossier_overlay(self, th, x, y, w, h, cfg, slots):
        rl.draw_rectangle(x, y, w, h, rl.Color(12, 10, 22, 218))
        rl.draw_rectangle_lines_ex(rl.Rectangle(x, y, w, h), 1.5, th["a1"])
        sim = self.ctx.get("sim")
        hero = self.hero_name()
        money = getattr(sim, "money", 0) if sim is not None else 0
        car_n = getattr(getattr(sim, "car", None), "name", self.car_name()) if sim is not None else self.car_name()
        font.draw_text(f"ДОСИЕ · {hero.upper()}", x + 12, y + 10, 20, th["a2"], bold=CD)
        font.draw_text(f"ПАРИ: {money:,} ден.   ·   ВОЗИЛО: {car_n}".replace(",", " "), x + 12, y + 38, 17, rl.WHITE, bold=CD)
        used = sum(1 for s in slots if s and s != "празно")
        font.draw_text(f"ЗАЧУВАНИ СЛОТОВИ: {used}/{len(slots)}", x + 12, y + 66, 16, rl.Color(195, 202, 220, 230), bold=CD)
        font.draw_text("Одбери слот лево за зачувување или вчитување.", x + 12, y + 92, 15, rl.Color(170, 178, 198, 220), bold=CD)
