"""Live interactive 3D/2D game stage for the settings menu.

Renders a real Raylib 3D RenderTexture viewport with the player's actual Skopje
vehicle (with live gloss shader, sky/sun/moon lighting, smog, exhaust plumes,
headlights, emergency flashers, lane-assist chevrons, road cones, zoom/shake,
and DOF depth-focus preview) and 3D animated Skopje hero/pedestrian (with live
character_detail LOD mesh switching, aggro pose, and tiered Skopje speech
bubbles), plus live 2D telemetry overlays (24h rush-hour/smog curve, 7-band
audio equalizer + VAD gate, display/AA loupe, GPU budget, and hero dossier).
"""
import math
import time

import numpy as np
import pyray as rl

import clock as clk_mod
import font
import gl3d
import smog as smog_mod
import settings as S
import vehicles as V

CD = "cond"
_RT_W, _RT_H = 560, 315

# Sample Skopje speech lines by language tier (0=polite, 1=street, 2=uncensored-mild)
_SPEECH_SAMPLES = (
    ("Добар ден, комшија!", "Убав ден денес во Скопје.", "Извинете, каде е плоштадот?"),
    ("Еј друже, пази малце!", "Гужва на Партизанска пак...", "Ајде бе, зелена е!"),
    ("Абе глеј кај возиш, бе!", "Што ти е филмот денес?!", "Оди бегај таму, живти сè!"),
)

# Settings that focus the 3D camera on the character instead of the vehicle
_CHAR_KEYS = frozenset({
    "peds", "aggro", "speech_freq", "voice_colour", "lang",
    "character_detail", "faces_on", "faces_mesh", "faces_size",
})
# Settings that show the Skopje Audio Studio visualizer
_AUDIO_KEYS = frozenset({
    "vol_master", "vol_sfx", "vol_engine", "vol_traffic",
    "vol_ambient", "vol_speech", "vol_radio", "voice", "speech_speed",
    "voice_on", "voice_mic_i", "voice_mode", "voice_ptt",
    "voice_gain", "voice_vad", "voice_vol", "voice_quality",
})
# Settings that overlay the 24h Skopje rush-hour & smog curve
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
    """Returns (dark, zenith_rgb, horizon_rgb, sun_rgb, sun_vec3) for any hour 0..24."""
    h = hour % 24.0
    dark = clk_mod._lerp(clk_mod._DARK, h)
    # Sun arc: rises ~6:00, peaks 12:30, sets ~19:00
    ang = (h - 6.0) / 13.0 * math.pi
    elev = math.sin(ang) if 5.5 <= h <= 19.5 else -0.3
    sun_x = math.cos(ang) * 0.85
    sun_y = max(0.08, elev)
    sun_z = -0.45
    n = math.sqrt(sun_x * sun_x + sun_y * sun_y + sun_z * sun_z) or 1.0
    sun_v = (sun_x / n, sun_y / n, sun_z / n)

    low = 1.0 - min(1.0, max(0.0, elev) / 0.42)
    zen_day = (_lerp(72, 68, low), _lerp(136, 74, low), _lerp(218, 138, low))
    hor_day = (_lerp(186, 250, low), _lerp(214, 148, low), _lerp(240, 96, low))
    zen = (_lerp(zen_day[0], 10, dark), _lerp(zen_day[1], 14, dark), _lerp(zen_day[2], 32, dark))
    hor = (_lerp(hor_day[0], 26, dark), _lerp(hor_day[1], 32, dark), _lerp(hor_day[2], 58, dark))
    sunc = (_lerp(255, 255, low), _lerp(246, 165, low), _lerp(215, 92, low))
    return dark, zen, hor, sunc, sun_v, elev


def _perf_score(cfg):
    """Estimated GPU/CPU load 0..100 based on live settings."""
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
    """Manages the live 3D RenderTexture viewport and contextual 2D telemetry."""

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

        # Camera springs
        self.yaw = Spring(0.55, omega=7.5)
        self.pitch = Spring(0.28, omega=7.5)
        self.dist = Spring(6.6, omega=8.5)
        self.target_x = Spring(0.0, omega=8.5)
        self.target_y = Spring(0.95, omega=8.5)
        self.fov = Spring(40.0, omega=8.0)

        # User orbit drag state
        self.orbit_offset = 0.0
        self.orbit_pitch = 0.0
        self.dragging = False
        self._last_mx = 0.0
        self._last_my = 0.0

        # Audio pulse levels per bus (decays smoothly)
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
        sim = self.ctx.get("sim")
        if sim is not None and getattr(sim, "car", None) is not None:
            k = getattr(sim.car, "kind", 1)
            c = getattr(sim.car, "color", 3)
            if 0 <= k < len(V.NAMES):
                return int(k), int(c)
        # Default iconic Skopje car: Golf Dvojka / BMW E36 depending on hero
        lik = int(self.cfg.get("lik", 0))
        picks = ((1, 3), (4, 1), (26, 0), (0, 2), (5, 0), (9, 5))
        return picks[lik % len(picks)]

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
            # Ensure gloss shader state matches setting before building car model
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
        lik = int(cfg.get("lik", 0))
        tier = max(1, min(3, int(cfg.get("character_detail", 2)) + 1))
        key = (lik, tier)
        if key == self.ped_key and self.ped_mods:
            return
        self._free_ped()
        try:
            self.ped_atlas = gl3d.ped_atlas(tier)
            for fr in (0, 1, 2, 20):  # idle, walk A, walk B, punch/aggro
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

    def handle_input(self, rect, m, dt):
        """Allow dragging inside the 3D viewport to orbit the live camera."""
        rx, ry, rw, rh = rect
        inside = rx <= m.x < rx + rw and ry <= m.y < ry + rh
        if rl.is_mouse_button_pressed(rl.MOUSE_BUTTON_LEFT) and inside:
            self.dragging = True
            self._last_mx, self._last_my = m.x, m.y
        if not rl.is_mouse_button_down(rl.MOUSE_BUTTON_LEFT):
            self.dragging = False
        if self.dragging:
            dx = m.x - self._last_mx
            dy = m.y - self._last_my
            self._last_mx, self._last_my = m.x, m.y
            self.orbit_offset += dx * 0.012
            self.orbit_pitch = max(-0.22, min(0.55, self.orbit_pitch + dy * 0.008))
            return True
        return False

    def update(self, cfg, cur_key, cat, dt):
        dt = max(0.001, min(0.05, float(dt)))
        self.t += dt

        # Sync simulated clock with cfg["hour"]; tick live when focusing time_speed
        cfg_h = float(cfg.get("hour", 17.0))
        if abs(cfg_h - self._last_cfg_hour) > 1e-4:
            self.sim_hour = cfg_h
            self._last_cfg_hour = cfg_h
        elif cur_key == "time_speed":
            spd = S.TIME_SPEEDS[max(0, min(len(S.TIME_SPEEDS) - 1, cfg["time_speed"]))]
            self.sim_hour = (self.sim_hour + dt * spd * 0.45) % 24.0
        else:
            self.sim_hour = cfg_h

        # Decay audio pulses and shake trauma
        for k in self.bus_pulse:
            self.bus_pulse[k] = max(0.0, self.bus_pulse[k] - dt * 2.2)
        if cur_key == "shake" and self.shake_trauma < 0.25:
            self.shake_trauma = 0.65
        self.shake_trauma = max(0.0, self.shake_trauma - dt * 1.6)

        # Speech bubble cadence scaled by speech_freq
        freq = S.SPEECH_FREQ[max(0, min(len(S.SPEECH_FREQ) - 1, cfg.get("speech_freq", 3)))]
        self.bubble_t += dt * max(0.25, freq)
        if self.bubble_t > 2.6:
            self.bubble_t = 0.0
            self.bubble_idx = (self.bubble_idx + 1) % 3

        # Choose camera framing based on active category / setting
        char_focus = (cat == 2) or (cur_key in _CHAR_KEYS)
        if char_focus:
            want_tx, want_ty = 3.2, 0.98
            want_dist = 3.1 / max(0.55, min(1.5, cfg.get("zoom_walk", 1.0) * 0.85 + 0.15)) if cur_key == "zoom_walk" else 3.0
            want_pitch = 0.18 + self.orbit_pitch
            want_yaw = 0.35 + math.sin(self.t * 0.55) * 0.45 + self.orbit_offset
            want_fov = 38.0
        else:
            want_tx, want_ty = 0.0, 0.88
            z_car = float(cfg.get("zoom_car", 1.0))
            if cur_key == "zoom_car":
                want_dist = 7.4 / max(0.45, min(2.2, z_car))
                want_pitch = 0.48 + self.orbit_pitch
            elif cur_key == "zoom_walk":
                want_tx, want_ty = 3.2, 0.95
                want_dist = 4.6 / max(0.45, min(2.2, float(cfg.get("zoom_walk", 1.0))))
                want_pitch = 0.42 + self.orbit_pitch
            elif cur_key in ("lane_assist", "lane_assist_str", "steer_sens", "road_crews"):
                want_dist = 6.2
                want_pitch = 0.34 + self.orbit_pitch
                want_yaw = math.pi + 0.12 * math.sin(self.t * 1.4) + self.orbit_offset
            elif cur_key in ("car_gloss", "car_gloss_k"):
                want_dist = 5.2
                want_pitch = 0.24 + self.orbit_pitch
                want_yaw = self.t * 0.55 + self.orbit_offset
            else:
                want_dist = 6.5
                want_pitch = 0.28 + self.orbit_pitch
                want_yaw = 0.6 + self.t * 0.30 + self.orbit_offset
            if cur_key not in ("lane_assist", "lane_assist_str", "steer_sens", "road_crews", "car_gloss", "car_gloss_k"):
                want_yaw = 0.6 + self.t * 0.30 + self.orbit_offset
            want_fov = 40.0

        self.target_x.step(want_tx, dt)
        self.target_y.step(want_ty, dt)
        self.dist.step(want_dist, dt)
        self.pitch.step(want_pitch, dt)
        self.yaw.step(want_yaw, dt)
        self.fov.step(want_fov, dt)

        # Render 3D texture when not in pure audio studio mode
        if self.ok_3d and not (cat == 5 and cur_key in _AUDIO_KEYS):
            self._render_3d(cfg, cur_key, cat)

    def _render_3d(self, cfg, cur_key, cat):
        self._ensure_car(cfg)
        self._ensure_ped(cfg)

        hour = self.sim_hour
        dark, zen, hor, sunc, sun_v, elev = _sky_palette(hour)

        # Camera position with optional live trauma shake
        d = max(2.0, self.dist.x)
        cy = self.target_y.x + math.sin(self.pitch.x) * d
        ch = math.cos(self.pitch.x) * d
        cx = self.target_x.x + math.sin(self.yaw.x) * ch
        cz = math.cos(self.yaw.x) * ch

        shk = float(cfg.get("shake", 1.0)) * (self.shake_trauma ** 2) * (0.28 if cur_key == "shake" else 0.0)
        sx_off = math.sin(self.t * 47.0) * shk
        sy_off = math.cos(self.t * 53.0) * shk * 0.7

        cam = rl.Camera3D(
            rl.Vector3(cx + sx_off, max(0.4, cy + sy_off), cz),
            rl.Vector3(self.target_x.x + sx_off * 0.4, self.target_y.x + sy_off * 0.4, 0.0),
            rl.Vector3(0.0, 1.0, 0.0),
            self.fov.x,
            rl.CAMERA_PERSPECTIVE,
        )

        # Push live lighting & gloss uniforms to the game's actual car shader
        try:
            gl3d.gloss_frame(cam.position, hour, dark, sun_v,
                             bool(cfg.get("car_gloss", True)),
                             float(cfg.get("car_gloss_k", 1.0)))
        except Exception:  # noqa: BLE001
            pass

        rl.begin_texture_mode(self.rt)
        rl.clear_background(_mix_col(zen, zen, 0.0))

        # 2D Sky gradient + Vodno mountain & Millennium Cross silhouette behind 3D scene
        rl.draw_rectangle_gradient_v(0, 0, _RT_W, _RT_H,
                                     rl.Color(int(zen[0]), int(zen[1]), int(zen[2]), 255),
                                     rl.Color(int(hor[0]), int(hor[1]), int(hor[2]), 255))
        # Sun or Moon orb
        orb_x = int(_RT_W * (0.15 + 0.7 * ((hour - 6.0) % 24.0) / 13.0)) if dark < 0.6 else int(_RT_W * 0.78)
        orb_y = int(_RT_H * (0.48 - 0.34 * max(0.0, elev))) if dark < 0.6 else int(_RT_H * 0.22)
        if dark < 0.6:
            rl.draw_circle_gradient(rl.Vector2(orb_x, orb_y), 46,
                                    rl.Color(int(sunc[0]), int(sunc[1]), int(sunc[2]), 130),
                                    rl.Color(int(sunc[0]), int(sunc[1]), int(sunc[2]), 0))
            rl.draw_circle(orb_x, orb_y, 14, rl.Color(int(sunc[0]), int(sunc[1]), int(sunc[2]), 255))
        else:
            # Stars & Moon
            for si in range(28):
                stx = (si * 97 + 19) % _RT_W
                sty = (si * 53 + 11) % (_RT_H // 2)
                tw = int(140 + 110 * math.sin(self.t * 2.5 + si * 1.7))
                rl.draw_pixel(stx, sty, rl.Color(235, 242, 255, int(tw * dark)))
            rl.draw_circle(orb_x, orb_y, 12, rl.Color(232, 238, 252, 240))

        # Vodno hill + Millennium Cross silhouette on the horizon
        hill_c = _mix_col((64, 78, 96), (16, 20, 34), dark)
        hy = int(_RT_H * 0.56)
        rl.draw_triangle(rl.Vector2(-30, hy + 40), rl.Vector2(_RT_W * 0.65, hy + 40),
                         rl.Vector2(_RT_W * 0.28, hy - 48), hill_c)
        rl.draw_triangle(rl.Vector2(_RT_W * 0.35, hy + 40), rl.Vector2(_RT_W + 40, hy + 40),
                         rl.Vector2(_RT_W * 0.78, hy - 30), _mix_col((54, 66, 84), (12, 16, 28), dark))
        # Millennium Cross perched on Vodno peak (lit gold at night!)
        mx_c, my_c = int(_RT_W * 0.28), hy - 48
        cross_c = rl.Color(255, 224, 130, 235) if dark > 0.35 else hill_c
        rl.draw_rectangle(mx_c - 1, my_c - 18, 3, 20, cross_c)
        rl.draw_rectangle(mx_c - 6, my_c - 13, 13, 3, cross_c)
        if dark > 0.35:
            rl.draw_circle_gradient(rl.Vector2(mx_c, my_c - 12), 18,
                                    rl.Color(255, 210, 100, int(90 * dark)), rl.Color(255, 210, 100, 0))

        # 3D Scene
        rl.begin_mode_3d(cam)

        # Ground & Skopje boulevard asphalt
        asph = _mix_col((66, 68, 74), (24, 26, 32), dark)
        sidewalk = _mix_col((136, 132, 124), (44, 44, 52), dark)
        rl.draw_plane(rl.Vector3(0.0, 0.0, 0.0), rl.Vector2(44.0, 44.0), _mix_col((86, 112, 74), (22, 30, 24), dark))
        rl.draw_cube(rl.Vector3(0.0, -0.02, 0.0), 8.2, 0.05, 42.0, asph)
        # Raised sidewalks on both sides
        rl.draw_cube(rl.Vector3(5.6, 0.06, 0.0), 3.2, 0.14, 42.0, sidewalk)
        rl.draw_cube(rl.Vector3(-5.6, 0.06, 0.0), 3.2, 0.14, 42.0, sidewalk)

        # Animated dashed lane markings
        scroll_z = (self.t * 4.5) % 4.0 if cur_key in ("lane_assist", "lane_assist_str", "steer_sens", "pollution") else 0.0
        mark_c = _mix_col((236, 232, 214), (170, 168, 152), dark * 0.5)
        for zi in range(-18, 22, 4):
            rl.draw_cube(rl.Vector3(0.0, 0.015, zi - scroll_z), 0.14, 0.01, 1.8, mark_c)
        # Edge lines
        rl.draw_cube(rl.Vector3(-3.8, 0.015, 0.0), 0.12, 0.01, 40.0, mark_c)
        rl.draw_cube(rl.Vector3(3.8, 0.015, 0.0), 0.12, 0.01, 40.0, mark_c)

        # Road crew cones if road_crews enabled and relevant
        if cfg.get("road_crews", True) and (cur_key == "road_crews" or cat == 4):
            for ci in range(4):
                cz_c = -3.0 + ci * 2.2
                rl.draw_cylinder(rl.Vector3(-2.6, 0.02, cz_c), 0.06, 0.22, 0.52, 8, rl.Color(246, 112, 24, 255))
                rl.draw_cylinder(rl.Vector3(-2.6, 0.24, cz_c), 0.12, 0.15, 0.11, 8, rl.Color(250, 250, 250, 255))

        # Background Skopje brutalist blocks (for depth & DOF preview)
        b_col = _mix_col((148, 142, 134), (36, 38, 48), dark)
        b_win = rl.Color(255, 226, 140, 220) if dark > 0.35 else _mix_col((92, 112, 132), (36, 40, 52), dark)
        for bx, bz, bw, bh, bd in ((-11.5, -10.0, 5.0, 8.0, 5.0), (11.5, -12.0, 5.5, 10.0, 5.5),
                                   (-12.0, -2.0, 4.5, 6.5, 5.0), (12.0, 2.0, 4.8, 7.2, 4.8),
                                   (-10.5, 9.0, 5.2, 9.0, 5.0), (11.0, -20.0, 6.5, 13.0, 6.0)):
            rl.draw_cube(rl.Vector3(bx, bh * 0.5, bz), bw, bh, bd, b_col)
            if dark > 0.35:
                rl.draw_cube(rl.Vector3(bx + (bw * 0.51 if bx < 0 else -bw * 0.51), bh * 0.55, bz),
                             0.05, bh * 0.45, bd * 0.55, b_win)

        # Car weave & lane-assist demonstration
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
                # Glowing green/gold lane-assist correction corridor
                cor_c = rl.Color(60, 240, 140, int(80 + 70 * la_str))
                rl.draw_cube(rl.Vector3(-1.35, 0.025, 0.0), 0.14, 0.01, 10.0, cor_c)
                rl.draw_cube(rl.Vector3(1.35, 0.025, 0.0), 0.14, 0.01, 10.0, cor_c)

        # Draw the real 3D Skopje vehicle aligned along the +Z boulevard lane!
        if self.car_mod is not None:
            # Ground contact shadow
            rl.draw_cube(rl.Vector3(car_x, 0.018, 0.0), 1.95, 0.01, 4.35, rl.Color(10, 10, 16, 130))
            rl.draw_model_ex(self.car_mod, rl.Vector3(car_x, 0.02, 0.0),
                             rl.Vector3(0.0, 1.0, 0.0), car_yaw - 90.0, rl.Vector3(1.0, 1.0, 1.0), rl.WHITE)

        # Night headlights cone
        if dark > 0.35:
            hl_a = int(115 * dark)
            rl.draw_cube(rl.Vector3(car_x - 0.62, 0.04, 3.6), 0.85, 0.02, 3.6, rl.Color(255, 244, 195, hl_a))
            rl.draw_cube(rl.Vector3(car_x + 0.62, 0.04, 3.6), 0.85, 0.02, 3.6, rl.Color(255, 244, 195, hl_a))

        # Live exhaust plumes scaled by cfg["pollution"]
        poll = float(cfg.get("pollution", 1.0))
        if poll > 0.05:
            puffs = max(2, min(14, int(3 + poll * 4)))
            for pi in range(puffs):
                age = (self.t * 1.4 + pi / puffs) % 1.0
                px_e = car_x - 0.52 + math.sin(self.t * 2.0 + pi) * 0.18 * age
                py_e = 0.34 + age * (0.55 + 0.35 * poll)
                pz_e = -2.15 - age * (1.4 + 0.7 * poll)
                rad = (0.10 + age * 0.28) * (0.65 + 0.35 * poll)
                pa = int(min(185, (1.0 - age) * 95 * min(2.2, poll)))
                rl.draw_sphere(rl.Vector3(px_e, py_e, pz_e), rad, rl.Color(122, 118, 112, pa))

        # Emergency / Wanted siren flashers over the car
        stars = int(cfg.get("debug_stars", 0))
        siren_on = (cur_key in ("debug_stars", "wanted_on") and (stars > 0 or cfg.get("wanted_on"))) or \
                   (cur_key == "ambulance" and cfg.get("ambulance")) or \
                   (cur_key == "fire" and cfg.get("fire"))
        if siren_on:
            phase = int(self.t * 7.0) % 2
            c_l = rl.Color(255, 42, 60, 210) if phase == 0 else rl.Color(40, 120, 255, 50)
            c_r = rl.Color(40, 120, 255, 210) if phase == 1 else rl.Color(255, 42, 60, 50)
            rl.draw_sphere(rl.Vector3(car_x - 0.42, 1.68, 0.15), 0.24, c_l)
            rl.draw_sphere(rl.Vector3(car_x + 0.42, 1.68, 0.15), 0.24, c_r)
            glow_c = rl.Color(255, 42, 60, 75) if phase == 0 else rl.Color(40, 120, 255, 75)
            rl.draw_cube(rl.Vector3(car_x, 0.03, 0.0), 4.6, 0.01, 6.2, glow_c)

        # Draw the real 3D animated Skopje hero/pedestrian cleanly on the sidewalk!
        if self.ped_mods:
            aggro = int(cfg.get("aggro", 1))
            if cur_key == "aggro" and aggro >= 2:
                fr = 20 if int(self.t * 3.5) % 2 == 0 else 0
            else:
                fr = (0, 1, 0, 2)[int(self.t * 3.2) % 4]
            pm = self.ped_mods.get(fr) or next(iter(self.ped_mods.values()))
            rl.draw_cube(rl.Vector3(3.2, 0.02, 0.35), 0.65, 0.01, 0.65, rl.Color(10, 10, 16, 120))
            rl.draw_model_ex(pm, rl.Vector3(3.2, 0.02, 0.35),
                             rl.Vector3(0.0, 1.0, 0.0), -35.0 + math.sin(self.t * 0.8) * 14.0,
                             rl.Vector3(1.0, 1.0, 1.0), rl.WHITE)

        rl.end_mode_3d()

        # 2D Viewport Post-Overlays: Live Skopje Smog Haze!
        if cfg.get("smog", True):
            s_str = float(cfg.get("smog_level", 1.0))
            sd = smog_mod.density(hour, cfg.traffic_mult * 0.45) * s_str
            if sd > 0.02:
                rl.draw_rectangle(0, 0, _RT_W, _RT_H, rl.Color(154, 140, 114, min(195, int(62 * sd))))
                for ci in range(7):
                    sx_c = ((ci * 113 + self.t * (14 + ci * 3)) % (_RT_W + 140)) - 70
                    sy_c = int(_RT_H * (0.28 + 0.1 * (ci % 4)))
                    rl.draw_circle_gradient(rl.Vector2(sx_c, sy_c), 70 + 25 * (ci % 3),
                                            rl.Color(166, 152, 126, min(140, int(52 * sd))),
                                            rl.Color(166, 152, 126, 0))

        # Live DOF Bokeh depth-ring overlay when adjusting DOF
        if cur_key in ("dof", "dof_k", "dof_g") and cfg.get("dof", False):
            dk = float(cfg.get("dof_k", 1.0))
            dg = float(cfg.get("dof_g", 0.4))
            focus_r = int(75 + 90 * min(1.8, dg))
            blur_a = min(175, int(45 * dk))
            if blur_a > 5:
                # Vignette bokeh circles around outer frame showing defocus strength
                for bi in range(12):
                    ang = bi * (math.pi * 2 / 12) + self.t * 0.15
                    bx_o = int(_RT_W * 0.5 + math.cos(ang) * (_RT_W * 0.42))
                    by_o = int(_RT_H * 0.5 + math.sin(ang) * (_RT_H * 0.42))
                    rl.draw_circle_gradient(rl.Vector2(bx_o, by_o), 24 + 14 * dk,
                                            rl.Color(255, 224, 160, blur_a // 2), rl.Color(255, 224, 160, 0))
            rl.draw_circle_lines(_RT_W // 2, _RT_H // 2 + 10, focus_r, rl.Color(255, 224, 70, 200))

        # Live Skopje comic speech bubble above the 3D hero when in People tab / speech / lang
        if (cat == 2 or cur_key in ("lang", "speech_freq", "voice_colour")) and self.bubble_t < 2.0:
            tier_l = max(0, min(2, int(cfg.get("lang", 1))))
            line = _SPEECH_SAMPLES[tier_l][self.bubble_idx % len(_SPEECH_SAMPLES[tier_l])]
            tw = font.measure_text(line, 18, CD) + 22
            bx_s = max(14, min(_RT_W - tw - 14, _RT_W // 2 - tw // 2 + 24))
            by_s = 22
            rl.draw_rectangle(bx_s + 3, by_s + 3, tw, 30, rl.Color(0, 0, 0, 160))
            rl.draw_rectangle(bx_s, by_s, tw, 30, rl.Color(255, 250, 236, 245))
            rl.draw_rectangle_lines_ex(rl.Rectangle(bx_s, by_s, tw, 30), 2, rl.Color(20, 14, 28, 255))
            font.draw_text(line, bx_s + 11, by_s + 5, 18, rl.Color(20, 14, 28, 255), bold=CD)

        # Live FPS badge inside the viewport when focusing show_fps
        if cur_key == "show_fps" and cfg.get("show_fps", True):
            fps_s = f"{max(1, rl.get_fps())} FPS"
            rl.draw_rectangle(_RT_W - 96, 10, 84, 28, rl.Color(12, 12, 18, 200))
            font.draw_text(fps_s, _RT_W - 86, 14, 20, rl.Color(90, 255, 130, 255), bold=CD)

        rl.end_texture_mode()

    def draw(self, M, th, rect, cfg, cur_key, cat, in_game, slots=()):
        """Draw the complete right-pane interactive stage into `rect = (x, y, w, h)`."""
        rx, ry, rw, rh = rect
        # Comic frame shadow & border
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

    def _draw_3d_viewport(self, M, th, rect, cfg, cur_key, cat):
        rx, ry, rw, rh = rect
        if self.ok_3d and self.rt is not None:
            # RenderTexture2D is vertically flipped in OpenGL: negative height flips it right-side up
            src = rl.Rectangle(0, 0, float(self.rt.texture.width), -float(self.rt.texture.height))
            dst = rl.Rectangle(float(rx), float(ry), float(rw), float(rh))
            rl.draw_texture_pro(self.rt.texture, src, dst, rl.Vector2(0, 0), 0.0, rl.WHITE)
        else:
            rl.draw_rectangle(rx, ry, rw, rh, rl.Color(24, 28, 44, 255))

        # Top-left live tag pill
        h_int = int(self.sim_hour) % 24
        m_int = int((self.sim_hour % 1.0) * 60)
        tag = f"ВО ЖИВО · {h_int:02d}:{m_int:02d}"
        if cat == 2 or cur_key in _CHAR_KEYS:
            tag = f"ЛИК · ДЕТАЛИ {cfg['character_detail'] + 1}/3"
        elif cur_key in ("car_gloss", "car_gloss_k"):
            tag = f"СЈАЈ · {int(cfg['car_gloss_k'] * 100)}%" if cfg["car_gloss"] else "СЈАЈ · ИСКЛУЧЕН"
        elif cur_key in ("zoom_car", "zoom_walk"):
            tag = f"КАМЕРА · {cfg[cur_key]:.2f}x".replace(".", ",")
        tw = font.measure_text(tag, 18, CD) + 20
        rl.draw_rectangle(rx + 10, ry + 10, tw, 26, rl.Color(12, 10, 20, 195))
        rl.draw_circle(rx + 20, ry + 23, 4, th["a1"])
        font.draw_text(tag, rx + 28, ry + 13, 18, rl.WHITE, bold=CD)

        # Orbit drag hint top-right
        hint = "влечи за ротација"
        hw = font.measure_text(hint, 15, CD) + 14
        rl.draw_rectangle(rx + rw - hw - 10, ry + 10, hw, 22, rl.Color(12, 10, 20, 150))
        font.draw_text(hint, rx + rw - hw - 3, ry + 13, 15, rl.Color(220, 220, 230, 210), bold=CD)

        # Contextual bottom telemetry strip inside the viewport
        if cur_key in _CLOCK_KEYS:
            self._draw_clock_graph(th, rx + 10, ry + rh - 76, rw - 20, 66, cfg)
        elif cur_key in ("detail", "material_pack", "character_detail", "car_gloss", "car_gloss_k", "dof", "dof_k", "dof_g"):
            self._draw_perf_strip(th, rx + 10, ry + rh - 44, rw - 20, 34, cfg)
        elif cur_key in ("debug_stars", "wanted_on"):
            self._draw_wanted_strip(th, rx + 10, ry + rh - 46, rw - 20, 36, cfg)
        elif cur_key == "aggro":
            self._draw_aggro_strip(th, rx + 10, ry + rh - 44, rw - 20, 34, cfg)

    def _draw_clock_graph(self, th, x, y, w, h, cfg):
        rl.draw_rectangle(x, y, w, h, rl.Color(12, 10, 22, 205))
        rl.draw_rectangle_lines_ex(rl.Rectangle(x, y, w, h), 1, th["a1"])
        # Plot 24h Traffic (gold) & Smog (amber/grey) curves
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
        # Current hour playhead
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
        font.draw_text(lab, x + 8, y + 9, 16, rl.WHITE, bold=CD)
        bx, bw = x + lw + 16, max(60, w - lw - 76)
        rl.draw_rectangle(bx, y + 10, bw, 14, rl.Color(44, 42, 56, 255))
        rl.draw_rectangle(bx, y + 10, int(bw * score / 100.0), 14, col)
        font.draw_text(f"{score}%", bx + bw + 8, y + 8, 17, col, bold=CD)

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
        font.draw_text(txt, x + 230, y + 9, 18, rl.WHITE, bold=CD)

    def _draw_aggro_strip(self, th, x, y, w, h, cfg):
        rl.draw_rectangle(x, y, w, h, rl.Color(12, 10, 22, 205))
        ag = max(0, min(3, int(cfg.get("aggro", 1))))
        cols = (rl.Color(74, 214, 128, 255), rl.Color(238, 210, 62, 255),
                rl.Color(246, 134, 44, 255), rl.Color(242, 54, 68, 255))
        font.draw_text("ТЕМПЕРАМЕНТ:", x + 10, y + 8, 16, rl.WHITE, bold=CD)
        for i in range(4):
            rl.draw_rectangle(x + 132 + i * 36, y + 9, 28, 16, cols[i] if i <= ag else rl.Color(48, 46, 58, 255))
        font.draw_text(S.AGGRO[ag].upper(), x + 286, y + 8, 17, cols[ag], bold=CD)

    def _draw_audio_studio(self, M, th, rect, cfg, cur_key):
        rx, ry, rw, rh = rect
        rl.draw_rectangle(rx, ry, rw, rh, rl.Color(16, 14, 26, 255))
        # Subtle grid lines
        for gy in range(ry + 36, ry + rh - 20, 28):
            rl.draw_line(rx + 12, gy, rx + rw - 12, gy, rl.Color(42, 38, 60, 140))

        font.draw_text("СКОПЈЕ АУДИО МИКСЕР · ВО ЖИВО", rx + 14, ry + 10, 19, th["a1"], bold=CD)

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
        top_y, bot_y = ry + 42, ry + rh - 76
        bar_h = max(40, bot_y - top_y)
        col_w = (rw - 36) // len(channels)
        for i, (k, lab, val) in enumerate(channels):
            bx = rx + 18 + i * col_w
            bw = max(16, col_w - 14)
            eff = val if k == "vol_master" else val * master
            anim = 0.62 + 0.38 * abs(math.sin(self.t * (3.2 + i * 0.9) + i * 1.4))
            lvl = min(1.0, eff * (0.55 + 0.45 * anim) + self.bus_pulse.get(k, 0.0) * 0.35)
            segs = 14
            lit = int(round(lvl * segs))
            is_cur = (k == cur_key)
            if is_cur:
                rl.draw_rectangle(bx - 4, top_y - 4, bw + 8, bar_h + 26, rl.Color(255, 255, 255, 22))
            for s in range(segs):
                sy = bot_y - int((s + 1) * (bar_h / segs)) + 2
                sh = max(3, int(bar_h / segs) - 3)
                if s < lit:
                    sc = rl.Color(68, 224, 128, 255) if s < 9 else (rl.Color(250, 212, 56, 255) if s < 12 else rl.Color(250, 62, 82, 255))
                else:
                    sc = rl.Color(38, 36, 52, 255)
                rl.draw_rectangle(bx, sy, bw, sh, sc)
            font.draw_text(font.fit(lab, 13, bw + 10, CD), bx, bot_y + 6, 13, th["a1"] if is_cur else rl.Color(210, 210, 224, 220), bold=CD)

        # Live oscilloscope / Voice VAD strip at bottom
        oy, oh = ry + rh - 52, 40
        rl.draw_rectangle(rx + 14, oy, rw - 28, oh, rl.Color(10, 9, 18, 255))
        rl.draw_rectangle_lines_ex(rl.Rectangle(rx + 14, oy, rw - 28, oh), 1, th["a2"])
        mid_y = oy + oh // 2
        amp = max(0.08, master) * (oh * 0.38)
        prev = None
        for i in range(44):
            wx = rx + 18 + (rw - 36) * i / 43.0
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
        font.draw_text(f"ПРИКАЗ · {S.res_label(w, h)}", rx + 14, ry + 10, 19, th["a1"], bold=CD)

        if cur_key in ("resolution", "fullscreen"):
            # Scaled aspect-ratio monitor frame inside the stage
            max_mw, max_mh = rw - 72, rh - 92
            asp = w / float(h)
            if max_mw / asp <= max_mh:
                mw, mh = int(max_mw), int(max_mw / asp)
            else:
                mh, mw = int(max_mh), int(max_mh * asp)
            mx, my = rx + (rw - mw) // 2, ry + 42 + (max_mh - mh) // 2
            rl.draw_rectangle(mx - 6, my - 6, mw + 12, mh + 12, rl.Color(44, 48, 64, 255))
            rl.draw_rectangle(mx, my, mw, mh, rl.Color(28, 42, 68, 255))
            # Mini Skopje skyline inside monitor
            rl.draw_rectangle(mx, my + int(mh * 0.65), mw, int(mh * 0.35), rl.Color(42, 46, 56, 255))
            rl.draw_rectangle_lines_ex(rl.Rectangle(mx, my, mw, mh), 3 if cfg["fullscreen"] else 2,
                                       th["a1"] if cfg["fullscreen"] else th["a2"])
            mode_s = "ЦЕЛ ЕКРАН (БЕЗ РАМКА)" if cfg["fullscreen"] else "ВО ПРОЗОРЕЦ"
            tw = font.measure_text(mode_s, 18, CD)
            font.draw_text(mode_s, mx + (mw - tw) // 2, my + mh // 2 - 10, 18, rl.WHITE, bold=CD)
            self._draw_perf_strip(th, rx + 10, ry + rh - 42, rw - 20, 32, cfg)
        elif cur_key == "scale":
            # Crisp pixel grid vs smooth bilinear loupe
            nearest = int(cfg["scale"]) == 0
            cx0, cy0, sz = rx + rw // 2 - 64, ry + 48, 128
            for gx in range(8):
                for gy in range(8):
                    v = (gx + gy) / 14.0
                    c = _mix_col((255, 80, 120), (255, 224, 60), v)
                    if nearest:
                        rl.draw_rectangle(cx0 + gx * 16, cy0 + gy * 16, 15, 15, c)
                    else:
                        rl.draw_rectangle(cx0 + gx * 16, cy0 + gy * 16, 16, 16, c)
            if not nearest:
                rl.draw_rectangle_gradient_ex(rl.Rectangle(cx0, cy0, sz, sz),
                                              rl.Color(255, 80, 120, 220), rl.Color(255, 160, 90, 220),
                                              rl.Color(255, 224, 60, 220), rl.Color(255, 150, 90, 220))
            rl.draw_rectangle_lines_ex(rl.Rectangle(cx0, cy0, sz, sz), 3, rl.WHITE)
            lab = "ОСТРИ ПИКСЕЛИ (8× лупа)" if nearest else "МАЗНО БИЛИНЕАРНО (8× лупа)"
            font.draw_text(lab, rx + (rw - font.measure_text(lab, 18, CD)) // 2, cy0 + sz + 14, 18, rl.WHITE, bold=CD)
        else:
            # AA magnified diagonal edge comparison
            aa = max(0, min(3, int(cfg["aa"])))
            cx0, cy0, cw0, ch0 = rx + 30, ry + 48, rw - 60, rh - 104
            rl.draw_rectangle(cx0, cy0, cw0, ch0, rl.Color(24, 28, 42, 255))
            if aa == 0:
                # Visible jagged stairsteps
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
            font.draw_text(lab, rx + (rw - font.measure_text(lab, 18, CD)) // 2, cy0 + ch0 + 12, 18, rl.WHITE, bold=CD)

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
            font.draw_text(font.fit(tdata[0], 16, cw - 46, CD), tx + 8, ty + (ch - 22) // 2, 16, tdata[7], bold=CD)

    def _draw_dossier(self, M, th, rect, cfg, slots):
        """In-game Skopje player dossier card on the Игра tab."""
        rx, ry, rw, rh = rect
        rl.draw_rectangle(rx, ry, rw, rh, th["paper"])
        lik = int(cfg.get("lik", 0))
        import characters as C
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
                f"Сочувани слотови: {sum(1 for s in slots if s and 'праз' not in s.lower())}/{len(slots)}",
            ]
        else:
            lines = [f"Сочувани слотови: {len(slots)}"]
        for ln in lines:
            font.draw_text(font.fit(ln, 20, tw, CD), tx, y, 20, th["fg"], bold=CD)
            y += 28
