"""Interactive 3D Asset Explorer Showroom ('Галерија' tab in the Options/Pause Menu).

Allows players to visually inspect every Vehicle (438+), Hero (24), and NPC archetype
in real time with:
  - Live Detail Quality switching: Max / Ultra / High / Medium (cars) and Tier 1 / 2 / 3 (people)
  - Full 3D orbit camera: Left-drag Rotate, Right/Middle-drag Pan, Scroll Zoom, Presets, Auto-Spin
  - 30 x 20 = 600 automotive paint finishes (gloss, metallic flake, pearl, candy, matte, satin,
    brushed, rare chameleon) + Two-Tone Roof, Racing Stripes, OEM Fixed, and Randomizer
  - Interactive Lights: Headlights (Off/Low/High), Brake, Reverse, Blinking Turn Indicators,
    Emergency Red/Blue Lightbar Strobe, and Underglow Neon
  - Interactive Movable Parts: Driver Door Open/Close hinge animation, Front Wheel Steering & Spin,
    BTR-80 Turret Rotation, Helicopter Spinning Rotors, Articulated Trailer/Bus Bend, Dents & Wear
  - Character Poses & Live Animations: Idle, Walk, Run, Jump, Roll, Hands-Up, Punch, Kick, Cuffed,
    Umbrella, and Weapon stances (Pistol, Kalash, Bat, Machete, Zolja) with real 3D attachments
  - Day / Night Time-of-Day slider & presets, Wetness/Rain effects, and Studio/Asphalt/Plaza floors
  - Compact crisp technical telemetry overlay (triangles, vertices, mesh file, dimensions, specs)
"""
import colorsys
from contextlib import contextmanager
import math
import os
import random
import time

import numpy as np
import pyray as rl

import carmesh
import carpaint
import carsketch
import carwear
import characterart
import characters as C
import clock as clk_mod
import cockpit_art
import font
import gl3d
import optmenu as _optmenu_ref
import optstage
import sunshadow
import vehicles as V

CD = "cond"
_RT_W, _RT_H = 1024, 680

# Macedonian labels for car detail levels and paint families
_CAR_LEVELS = (("max", "Макс"), ("ultra", "Ултра"), ("high", "Висок"), ("medium", "Среден"))
_PED_TIERS = ((1, "Ниво 1"), (2, "Ниво 2"), (3, "Ниво 3"))

_FAMILY_MK = {
    "gloss": ("Сјај", (110, 185, 255)),
    "metallic": ("Металик", (168, 206, 240)),
    "pearl": ("Бисерна", (245, 178, 232)),
    "candy": ("Кенди", (255, 118, 128)),
    "matte": ("Мат", (162, 168, 178)),
    "satin": ("Сатен", (152, 198, 224)),
    "brushed": ("Брусен", (196, 202, 212)),
    "chameleon": ("Камелеон", (96, 248, 224)),
}

_QUICK_COLORS = (
    (242, 242, 246), (192, 198, 208), (92, 98, 108), (26, 28, 34),
    (216, 32, 36),   (142, 20, 42),   (236, 114, 24), (242, 198, 28),
    (118, 212, 38),  (22, 148, 72),   (20, 166, 158), (32, 186, 240),
    (28, 92, 224),   (44, 42, 168),   (138, 36, 212), (226, 38, 152),
)

_STYLE_MK = {
    "hatch": "Хечбек", "sedan": "Лимузина", "mini": "Микро", "suv": "СУВ / Џип",
    "van": "Комбе", "pickup": "Пикап", "bus": "Автобус", "truck": "Камион",
    "wagon": "Караван", "limo": "Лимузина XL", "taxi": "Такси", "bike": "Двотркалец",
    "heli": "Хеликоптер", "apc": "Оклопно", "tractor": "Трактор",
}

_CAR_FILTERS = (
    ("all", "Сите"),
    ("car", "Авто"),
    ("suv", "СУВ"),
    ("van", "Комбе"),
    ("truck", "Камион"),
    ("bus", "Бус"),
    ("service", "Служб."),
    ("special", "Хели/Мото"),
)

_NPC_FILTERS = (
    ("all", "Сите"),
    ("walk", "Граѓани"),
    ("ride", "Возачи"),
)

_PED_POSES = (
    ("idle",     "Мирување",   (12,), None, False),
    ("walk",     "Одење",      tuple(range(characterart.WALK_BASE, characterart.WALK_BASE + characterart.GAIT_STEPS)), None, False),
    ("run",      "Трчање",     tuple(range(characterart.RUN_BASE, characterart.RUN_BASE + characterart.GAIT_STEPS)), None, False),
    ("jump",     "Скок",       (16,), None, False),
    ("roll",     "Тркалање",   tuple(range(48, 56)), None, False),
    ("handsup",  "Раце горе",  (3,), None, False),
    ("punch",    "Удар",       (400, 401, 402, 403), None, False),
    ("kick",     "Шут",        (404, 405, 406, 407), None, False),
    ("umb",      "Чадор",      tuple(range(characterart.UMB_WALK_BASE, characterart.UMB_WALK_BASE + characterart.GAIT_STEPS)), None, True),
    ("pistol",   "Пиштол",     (300, 301, 302, 303), "pistol", False),
    ("kalash",   "Калаш",      (330, 331, 332, 333), "kalash", False),
    ("bat",      "Палка",      (60, 61, 62, 63, 64, 65, 66, 67), "bat", False),
    ("machete",  "Мачета",     (390, 391, 392, 393, 394, 395, 396, 397), "machete", False),
    ("zolja",    "Зоља",       (360, 361, 362, 363), "zolja", False),
)

_CAM_PRESETS = (
    ("3/4",    0.72,  0.30, 1.00),
    ("Напред", 0.02,  0.18, 0.96),
    ("Назад",  3.12,  0.22, 0.98),
    ("Страна", 1.57,  0.14, 1.05),
    ("Горе",   0.72,  1.12, 1.15),
    ("Ниско",  0.52,  0.04, 0.84),
)

_TIME_PRESETS = (
    ("Зора",   6.5),
    ("Пладне", 13.5),
    ("Залез",  18.25),
    ("Ноќ",    23.0),
)

_FLOOR_NAMES = ("Асфалт", "Студио", "Ноќен плоштад")
_HEADLIGHT_NAMES = ("Искл", "Кратки", "Долги")
_BLINK_NAMES = ("Искл", "Лев", "Десен", "Сите 4")

_SERVICE_EXTRAS = frozenset((
    "police", "marica", "ambulance", "fire", "army", "armytruck", "btr",
    "tow", "post", "garbage", "mixer", "burek", "icecream", "linepaint",
    "arrowboard", "conetruck", "medheli", "polheli", "service",
))


@contextmanager
def _car_level_env(level):
    """Temporarily configure carmesh detail level + SK242_CAR_ULTRA without polluting global game state."""
    prev_env = os.environ.get("SK242_CAR_ULTRA")
    os.environ["SK242_CAR_ULTRA"] = "1" if level in ("max", "ultra") else "0"
    try:
        with carmesh.detail(level):
            yield
    finally:
        if prev_env is None:
            os.environ.pop("SK242_CAR_ULTRA", None)
        else:
            os.environ["SK242_CAR_ULTRA"] = prev_env


def _car_label(kind):
    nm = V.IDS[kind]
    return V.MK_CAR.get(nm, nm)


def _ped_label(arch):
    if arch >= 100:
        return C.LIKOVI[(arch - 100) % len(C.LIKOVI)][1]
    nm = V.PED_IDS[arch]
    return V.MK_PED.get(nm, nm)


def _car_matches_filter(kind, flt):
    if flt == "all":
        return True
    st, ex = V.STYLE[kind], V.EXTRA[kind]
    if flt == "car":
        return st in ("hatch", "sedan", "mini", "wagon", "limo", "taxi") and ex not in _SERVICE_EXTRAS
    if flt == "suv":
        return st in ("suv", "pickup")
    if flt == "van":
        return st == "van"
    if flt == "truck":
        return st in ("truck", "tractor")
    if flt == "bus":
        return st == "bus"
    if flt == "service":
        return ex in _SERVICE_EXTRAS or st == "taxi"
    if flt == "special":
        return st in ("heli", "bike", "apc")
    return True


def _glow_disc(cx, cy, cz, radius, col):
    """Small luminous billboarded/sphere glow for lamps and emergency strobes."""
    rl.draw_sphere(rl.Vector3(float(cx), float(cy), float(cz)), float(radius), col)


class AssetExplorer:
    """Full interactive 3D showroom for all Skopje 242 vehicles, heroes, and NPCs."""

    def __init__(self, cfg):
        self.cfg = cfg
        self.rt = None
        self.rt_w = _RT_W
        self.rt_h = _RT_H

        # Roster & selection
        self.mode = "car"          # "car" | "hero" | "npc"
        self.filter_id = "all"
        self.search = ""
        self.typing_search = False
        self.list_scroll = 0.0
        self.insp_scroll = 0.0
        self.car_ids = [k for k in range(V.N) if k not in V.NO_MODEL]
        self.hero_ids = [100 + i for i in range(len(C.LIKOVI))]
        self.npc_ids = list(range(V.PED_COUNT))
        self.selected_car = V.IDS.index("BMW E36 Bavarka") if "BMW E36 Bavarka" in V.IDS else 0
        self.selected_hero = 100 + (cfg.get("lik", 0) % len(C.LIKOVI))
        self.selected_npc = 0

        # Vehicle controls
        self.side_tab = "paint"    # "paint" | "models" | "details"
        self.car_level = 0         # 0=max, 1=ultra, 2=high, 3=medium
        self.use_fixed = False
        saved_p = carpaint.get_player_paint()
        self.mat_id = saved_p["mat_id"] if saved_p else 5  # Fine OEM Metallic default
        self.var_id = 0
        self.custom_rgb = tuple(saved_p["rgb"]) if saved_p else (36, 118, 228)
        self.custom_rgb2 = tuple(saved_p["rgb2"]) if (saved_p and saved_p.get("rgb2")) else (24, 214, 172)
        self.cham_slot = 0         # 0 = primary Color 1, 1 = secondary Color 2 (Chameleon)
        self._hsv1 = list(colorsys.rgb_to_hsv(*(c / 255.0 for c in self.custom_rgb)))
        self._hsv2 = list(colorsys.rgb_to_hsv(*(c / 255.0 for c in self.custom_rgb2)))
        self._picker_drag = None   # "sv" | "hue" | None
        self._paint_rev = 0
        self._last_rebuild_t = 0.0
        self._pending_rebuild = False
        self._applied_msg_t = 0.0
        self.two_tone = bool(saved_p["two_tone"]) if saved_p else False
        self.stripes = bool(saved_p["stripes"]) if saved_p else False
        self.door_open = False
        self.door_spring = optstage.Spring(0.0, omega=9.0)
        self.steer_deg = 16.0
        self.wheel_spin = False
        self.wheel_angle = 0.0
        self.turret_deg = 0.0
        self.rotor_spin = True
        self.rotor_angle = 0.0
        self.artic_deg = 0.0
        self.dents_on = False
        self.wear_k = 0.08
        self.headlights = 1        # 0=off, 1=low, 2=high
        self.brake_on = False
        self.reverse_on = False
        self.blink_mode = 0        # 0=off, 1=left, 2=right, 3=hazard
        self.strobe_on = False
        self.neon_on = False

        # Character controls
        self.ped_tier = 3          # 1, 2, 3
        self.pose_idx = 1          # Walk
        self.anim_play = True
        self.anim_speed = 1.0
        self.anim_t = 0.0
        self.ped_tone = 0
        self.ped_skin = 0

        # Environment controls
        self.hour = 15.5
        self.rain = 0.0
        self.floor_mode = 0        # 0=Asphalt, 1=Studio, 2=Wet Night Plaza
        self.auto_spin = True

        # Smooth 3D Orbit / Pan / Zoom camera
        self.yaw_t = 0.72
        self.pitch_t = 0.28
        self.dist_t = 6.2
        self.pan_t = [0.0, 0.78, 0.0]
        self.yaw_s = optstage.Spring(self.yaw_t, omega=14.0)
        self.pitch_s = optstage.Spring(self.pitch_t, omega=14.0)
        self.dist_s = optstage.Spring(self.dist_t, omega=14.0)
        self.pan_x_s = optstage.Spring(0.0, omega=14.0)
        self.pan_y_s = optstage.Spring(0.78, omega=14.0)
        self.pan_z_s = optstage.Spring(0.0, omega=14.0)
        self._drag_mode = None     # "orbit" | "pan" | None
        self._drag_last = (0.0, 0.0)
        self._active_slider = None
        self._last_click_t = 0.0
        self._t = 0.0

        # Built GPU assets (owned and freed on change / close)
        self._asset_key = None
        self._car_body = None
        self._car_door = None
        self._car_fw = None        # (x, r, track, model)
        self._car_ra = []          # [(x, r, track, model), ...]
        self._car_extra = None     # turret / trailer / bus_rear
        self._car_rotors = None    # (main_m, tail_m)
        self._ped_model = None
        self._ped_grip = None
        self._ped_atlas = {}
        self._weapon_cache = {}
        self._tech_lines = []
        self._tri_count = 0
        self._vert_count = 0
        self._has_door = False
        self._rain_drops = [(random.uniform(-5.5, 5.5), random.uniform(0.0, 6.5), random.uniform(-5.5, 5.5), random.uniform(0.7, 1.3))
                            for _ in range(95)]
        self._filtered = []
        self._rebuild_roster()
        self._frame_camera_for_selection(snap=True)

    # ------------------------------------------------------------------ lifecycle & model building
    def _ensure_rt(self, w, h):
        tw = max(480, min(1400, int(w)))
        th = max(360, min(960, int(h)))
        if self.rt is None or abs(self.rt_w - tw) > 48 or abs(self.rt_h - th) > 48:
            if self.rt is not None:
                rl.unload_render_texture(self.rt)
            self.rt = rl.load_render_texture(tw, th)
            rl.set_texture_filter(self.rt.texture, rl.TEXTURE_FILTER_BILINEAR)
            self.rt_w, self.rt_h = tw, th

    def _free_current(self):
        for attr in ("_car_body", "_car_door", "_car_extra", "_ped_model"):
            m = getattr(self, attr, None)
            if m is not None:
                gl3d.free_model(m)
                setattr(self, attr, None)
        if self._car_fw is not None and self._car_fw[3] is not None:
            gl3d.free_model(self._car_fw[3])
        self._car_fw = None
        for item in self._car_ra:
            if item[3] is not None:
                gl3d.free_model(item[3])
        self._car_ra = []
        if self._car_rotors is not None:
            for rm in self._car_rotors:
                if rm is not None:
                    gl3d.free_model(rm)
            self._car_rotors = None

    def close(self):
        self._free_current()
        for wm in self._weapon_cache.values():
            gl3d.free_model(wm)
        self._weapon_cache.clear()
        for tex in self._ped_atlas.values():
            rl.unload_texture(tex)
        self._ped_atlas.clear()
        if self.rt is not None:
            rl.unload_render_texture(self.rt)
            self.rt = None
        # Restore game wear strength from cfg
        carwear.set_strength(self.cfg.get("car_wear_k", 0.5))

    def _set_slot_rgb(self, rgb, slot=None):
        s = self.cham_slot if slot is None else slot
        clamped = (max(18, min(248, int(rgb[0]))), max(18, min(248, int(rgb[1]))), max(18, min(248, int(rgb[2]))))
        hsv = list(colorsys.rgb_to_hsv(*(c / 255.0 for c in clamped)))
        if s == 0:
            self.custom_rgb = clamped
            self._hsv1 = hsv
            self.use_fixed = False
            self._paint_rev += 1
            self._pending_rebuild = True
        else:
            self.custom_rgb2 = clamped
            self._hsv2 = hsv
            self.use_fixed = False

    def _set_slot_hsv(self, h, s, v):
        h = max(0.0, min(0.9999, float(h)))
        s = max(0.0, min(1.0, float(s)))
        v = max(0.08, min(1.0, float(v)))
        r, g, b = colorsys.hsv_to_rgb(h, s, v)
        clamped = (max(18, min(248, int(round(r * 255)))),
                   max(18, min(248, int(round(g * 255)))),
                   max(18, min(248, int(round(b * 255)))))
        if self.cham_slot == 0:
            self._hsv1 = [h, s, v]
            if clamped != self.custom_rgb:
                self.custom_rgb = clamped
                self.use_fixed = False
                self._paint_rev += 1
                self._pending_rebuild = True
        else:
            self._hsv2 = [h, s, v]
            self.custom_rgb2 = clamped
            self.use_fixed = False

    def _car_color_code(self):
        if self.use_fixed:
            return 0
        carpaint.set_preview_paint(
            self.mat_id, self.custom_rgb,
            self.custom_rgb2 if carpaint.is_chameleon(self.mat_id) else None,
            two_tone=self.two_tone, stripes=self.stripes,
        )
        return carpaint.CUSTOM_PREVIEW_COLOR

    def _rebuild_roster(self):
        q = self.search.strip()
        if self.mode == "car":
            pool = [k for k in self.car_ids if _car_matches_filter(k, self.filter_id)]
            if q:
                scored = []
                for k in pool:
                    sc = _optmenu_ref.fuzzy_score(q, _car_label(k), V.IDS[k], _STYLE_MK.get(V.STYLE[k], ""))
                    if sc > 0:
                        scored.append((sc, k))
                scored.sort(key=lambda t: (-t[0], t[1]))
                pool = [k for _, k in scored]
            self._filtered = pool
        elif self.mode == "hero":
            pool = list(self.hero_ids)
            if q:
                scored = []
                for a in pool:
                    hid, name, bio, _cash = C.LIKOVI[a - 100]
                    sc = _optmenu_ref.fuzzy_score(q, name, bio, hid)
                    if sc > 0:
                        scored.append((sc, a))
                scored.sort(key=lambda t: (-t[0], t[1]))
                pool = [a for _, a in scored]
            self._filtered = pool
        else:
            pool = list(self.npc_ids)
            if self.filter_id == "walk":
                pool = [a for a in pool if V.PED_IDS[a] not in V.RIDERS]
            elif self.filter_id == "ride":
                pool = [a for a in pool if V.PED_IDS[a] in V.RIDERS]
            if q:
                scored = []
                for a in pool:
                    sc = _optmenu_ref.fuzzy_score(q, _ped_label(a), V.PED_IDS[a], "")
                    if sc > 0:
                        scored.append((sc, a))
                scored.sort(key=lambda t: (-t[0], t[1]))
                pool = [a for _, a in scored]
            self._filtered = pool

    def _frame_camera_for_selection(self, snap=False):
        if self.mode == "car":
            L, W, _y0, _belt, H = gl3d.visual_dims(self.selected_car)
            span = max(L, W * 1.4, H * 1.6)
            self.dist_t = max(3.6, min(18.5, span * 1.38))
            self.pan_t = [0.0, max(0.55, H * 0.48), 0.0]
            self.pitch_t = 0.28
        else:
            sc = gl3d.ped_scale(self.selected_hero if self.mode == "hero" else self.selected_npc)
            self.dist_t = max(2.4, 3.1 * sc)
            self.pan_t = [0.0, 0.92 * sc, 0.0]
            self.pitch_t = 0.16
        if snap:
            self.yaw_s.snap(self.yaw_t)
            self.pitch_s.snap(self.pitch_t)
            self.dist_s.snap(self.dist_t)
            self.pan_x_s.snap(self.pan_t[0])
            self.pan_y_s.snap(self.pan_t[1])
            self.pan_z_s.snap(self.pan_t[2])

    def _current_pose_frame(self):
        _pid, _lbl, frames, _weap, _umb = _PED_POSES[self.pose_idx % len(_PED_POSES)]
        if len(frames) == 1:
            return frames[0]
        idx = int(self.anim_t * 11.0 * self.anim_speed) % len(frames)
        return frames[idx]

    def _sync_asset(self):
        if self.mode == "car":
            kind = self.selected_car
            lvl = _CAR_LEVELS[self.car_level][0]
            col = self._car_color_code()
            key = ("car", kind, lvl, col, self.mat_id, self.custom_rgb, self.two_tone, self.stripes, self.use_fixed, self.dents_on)
            if key == self._asset_key:
                return
            # While dragging the primary color picker, throttle mesh rebuilds to ~12 Hz so UI stays 60 FPS
            now_m = time.monotonic()
            if self._picker_drag is not None and self._car_body is not None and (now_m - self._last_rebuild_t) < 0.085:
                return
            self._last_rebuild_t = now_m
            self._pending_rebuild = False
            self._free_current()
            self._asset_key = key
            name = V.IDS[kind]
            dents = ((1.2, -0.5, 0.7, -0.7, 0.18), (-1.1, 0.6, -0.8, 0.6, 0.15)) if self.dents_on else ()
            tris = verts = 0
            with _car_level_env(lvl):
                has_mesh = carmesh.has(name)
                skin = carmesh.door_skin(name) if has_mesh else None
                self._has_door = skin is not None
                door_arg = "open" if self._has_door else None
                arr = gl3d.car_scene_arrays(kind, col, dents=dents, door=door_arg)
                verts += len(arr[0])
                tris += len(arr[0]) // 3
                self._car_body = gl3d.upload_car(kind, col, arr)
                if self._has_door:
                    self._car_door = gl3d.door_model(kind, col)
                    if self._car_door is not None:
                        verts += self._car_door.meshes[0].vertexCount
                        tris += self._car_door.meshes[0].triangleCount
                if V.STYLE[kind] != "heli":
                    self._car_fw = gl3d.front_wheel(kind)
                    self._car_ra = gl3d.rear_axles(kind)
                    if self._car_fw and self._car_fw[3] is not None:
                        verts += self._car_fw[3].meshes[0].vertexCount * 2
                        tris += self._car_fw[3].meshes[0].triangleCount * 2
                    for ra in self._car_ra:
                        if ra[3] is not None:
                            verts += ra[3].meshes[0].vertexCount
                            tris += ra[3].meshes[0].triangleCount
                if V.STYLE[kind] == "apc":
                    self._car_extra = gl3d.turret_model()
                    if self._car_extra is not None:
                        verts += self._car_extra.meshes[0].vertexCount
                        tris += self._car_extra.meshes[0].triangleCount
                elif V.STYLE[kind] == "heli":
                    self._car_rotors = (gl3d.rotor_model(kind, False), gl3d.rotor_model(kind, True))
                elif kind == V.ARTIC_BUS:
                    self._car_extra = gl3d.bus_rear_model()
                elif kind in V.RIGS:
                    self._car_extra = gl3d.trailer_model(kind, 0)
                if has_mesh:
                    mf = carmesh.mesh_file(name)
                    mesh_src = os.path.basename(mf[1] if isinstance(mf, tuple) else str(mf))
                else:
                    mesh_src = "процедурален (carbody)"
                roof_y = carmesh.roof_cut_y(name) if has_mesh else None
            self._tri_count, self._vert_count = tris, verts
            L, W, _y0, belt, H = gl3d.visual_dims(kind)
            mat_id, var_id, rgb = carpaint.resolve(kind, col)
            spec = carpaint.MATERIALS[mat_id]
            res_cab = cockpit_art.resolve(kind)
            if res_cab is None:
                cab_txt = "Нема (двотркалец)"
            elif res_cab == kind:
                cab_txt = "Сопствена"
            else:
                cab_txt = f"Наследена: {_car_label(res_cab)}"
            ax_n = (1 if (self._car_fw and self._car_fw[3] is not None) else 0) + len(self._car_ra)
            cham_txt = f" -> RGB({self.custom_rgb2[0]},{self.custom_rgb2[1]},{self.custom_rgb2[2]})" if (not self.use_fixed and carpaint.is_chameleon(mat_id)) else ""
            self._tech_lines = [
                f"ID #{kind} · {name} · {_STYLE_MK.get(V.STYLE[kind], V.STYLE[kind])}" + (f" ({V.EXTRA[kind]})" if V.EXTRA[kind] else ""),
                f"Мрежа: {mesh_src}  |  Ниво: {lvl.upper()}  |  {tris:,} триаг. / {verts:,} тем.".replace(",", " "),
                f"Димензии: {L:.2f} × {W:.2f} × {H:.2f} м  |  Оски: {ax_n}  |  Врата: {'Да' if self._has_door else 'Не'}" + (f"  |  Пресек покрив: {roof_y:.2f} м" if roof_y else ""),
                f"Боја: #{mat_id + 1:02d} {spec.name} · RGB({rgb[0]},{rgb[1]},{rgb[2]}){cham_txt}",
                f"Кабина: {cab_txt}",
            ]
        else:
            arch = self.selected_hero if self.mode == "hero" else self.selected_npc
            frame = self._current_pose_frame()
            tier = self.ped_tier
            key = ("ped", arch, self.ped_tone, frame, self.ped_skin, tier)
            if key == self._asset_key:
                return
            self._free_current()
            self._asset_key = key
            arrays, grip = gl3d.ped_visual(arch, self.ped_tone, frame, self.ped_skin, tier, with_normals=True)
            m = gl3d.object_detail(gl3d.make_model(*arrays), "character", arch)
            if m is not None and arch in characterart.DESIGNS:
                if tier not in self._ped_atlas:
                    self._ped_atlas[tier] = gl3d.ped_atlas(tier)
                gl3d.set_texture(m, self._ped_atlas[tier])
            self._ped_model = m
            self._ped_grip = grip
            verts = len(arrays[0])
            tris = verts // 3
            self._tri_count, self._vert_count = tris, verts
            sc = gl3d.ped_scale(arch)
            pose_lbl = _PED_POSES[self.pose_idx % len(_PED_POSES)][1]
            if arch >= 100:
                hid, hname, hbio, hcash = C.LIKOVI[(arch - 100) % len(C.LIKOVI)]
                self._tech_lines = [
                    f"Јунак #{arch - 100 + 1} · {hname} ({hid})  |  Почетен паричник: {hcash * 10 + 3000} ден.",
                    f"Детал: Ниво {tier}  |  {tris:,} триаг. / {verts:,} тем.  |  Поза: {pose_lbl} (кадар #{frame})".replace(",", " "),
                    f"Скала: {sc:.2f}x (~{1.75 * sc:.2f} м)  |  Облека: {self.ped_tone + 1}/3  |  Тен: {self.ped_skin + 1}/4",
                    hbio[:110],
                ]
            else:
                nm = V.PED_IDS[arch]
                self._tech_lines = [
                    f"Минувач #{arch} · {_ped_label(arch)} ({nm})" + (" · Возач" if nm in V.RIDERS else ""),
                    f"Детал: Ниво {tier}  |  {tris:,} триаг. / {verts:,} тем.  |  Поза: {pose_lbl} (кадар #{frame})".replace(",", " "),
                    f"Скала: {sc:.2f}x (~{1.75 * sc:.2f} м)  |  Облека: {self.ped_tone + 1}/3  |  Тен: {self.ped_skin + 1}/4",
                ]

    def _get_weapon(self, name):
        m = self._weapon_cache.get(name)
        if m is None:
            m = self._weapon_cache[name] = gl3d.weapon_model(name)
        return m

    # ------------------------------------------------------------------ 3D rendering
    def _render_3d(self, dt):
        self._sync_asset()
        self._t += dt
        if self.anim_play and self.mode != "car":
            self.anim_t += dt
        if self.auto_spin and self._drag_mode != "orbit":
            self.yaw_t += dt * 0.32
        self.door_spring.step(1.0 if self.door_open else 0.0, dt)
        if self.wheel_spin:
            self.wheel_angle = (self.wheel_angle + dt * 7.5) % math.tau
        if self.rotor_spin:
            self.rotor_angle = (self.rotor_angle + dt * 16.0) % math.tau

        yaw = self.yaw_s.step(self.yaw_t, dt)
        pitch = self.pitch_s.step(self.pitch_t, dt)
        dist = self.dist_s.step(self.dist_t, dt)
        px = self.pan_x_s.step(self.pan_t[0], dt)
        py = self.pan_y_s.step(self.pan_t[1], dt)
        pz = self.pan_z_s.step(self.pan_t[2], dt)

        cx = px + math.cos(yaw) * math.cos(pitch) * dist
        cy = max(0.22, py + math.sin(pitch) * dist)
        cz = pz + math.sin(yaw) * math.cos(pitch) * dist
        cam_pos = rl.Vector3(cx, cy, cz)
        cam_tgt = rl.Vector3(px, py, pz)
        cam = rl.Camera3D(cam_pos, cam_tgt, rl.Vector3(0.0, 1.0, 0.0), 36.0, rl.CAMERA_PERSPECTIVE)

        dark, zen, hor, sunc, sun_v, elev = optstage._sky_palette(self.hour, self.rain)
        sun_np = np.array(sun_v, np.float64)
        gl3d.gloss_frame(cam_pos, self.hour, dark, sun_np, True, 1.0)
        gl3d.weather_frame(cam_pos, self.rain, self.rain, dark, self._t, sun=sun_np, hour=self.hour)
        gl3d.set_sun(sun_np, max(0.25, 0.92 * (1.0 - dark * 0.72)), np.eye(4), 1.0 / 2048.0, 0.001,
                     tuple(c / 255.0 for c in sunc))
        carwear.set_strength(self.wear_k if self.mode == "car" else 0.0)
        # Overhead warm studio/street lamp at night
        if dark > 0.15 or self.floor_mode == 1:
            lamp_i = 0.85 if self.floor_mode == 1 else dark * 1.1
            gl3d.set_lamps([(3.2, 6.2, 3.0, 26.0), (-3.5, 5.8, -2.8, 24.0)], lamp_i, (1.0, 0.96, 0.90))
        else:
            gl3d.set_lamps([], 0.0, (1.0, 1.0, 1.0))

        # Headlight spot illumination onto floor & vehicle
        if self.mode == "car" and self.headlights > 0:
            kind = self.selected_car
            L, W = gl3d.visual_dims(kind)[:2]
            hx_l, hy_l, hz_l = L * 0.48, 0.65, W * 0.34
            if carmesh.has(V.IDS[kind]):
                lp = carmesh.lamp_positions(V.IDS[kind])
                if lp[0] is not None:
                    hx_l, hy_l, hz_l = lp[0], lp[1], lp[2]
            reach = 18.0 if self.headlights == 1 else 28.0
            inten = 0.95 if self.headlights == 1 else 1.55
            gl3d.set_spots([
                (hx_l, hy_l, -hz_l, reach, 1.0, 0.0, 0.38, inten, (1.0, 0.96, 0.86), (), 0.0),
                (hx_l, hy_l,  hz_l, reach, 1.0, 0.0, 0.38, inten, (1.0, 0.96, 0.86), (), 0.0),
            ])
        else:
            gl3d.set_spots([])

        rl.begin_texture_mode(self.rt)
        rl.clear_background(rl.Color(int(zen[0]), int(zen[1]), int(zen[2]), 255))
        # Sky / studio gradient backdrop
        if self.floor_mode == 1:
            top_c = rl.Color(26, 30, 42, 255) if dark > 0.4 else rl.Color(52, 62, 78, 255)
            bot_c = rl.Color(14, 16, 24, 255) if dark > 0.4 else rl.Color(28, 34, 46, 255)
            rl.draw_rectangle_gradient_v(0, 0, self.rt_w, self.rt_h, top_c, bot_c)
        else:
            rl.draw_rectangle_gradient_v(
                0, 0, self.rt_w, self.rt_h,
                rl.Color(int(zen[0]), int(zen[1]), int(zen[2]), 255),
                rl.Color(int(hor[0]), int(hor[1]), int(hor[2]), 255),
            )
            # Subtle twinkling stars at night
            if dark > 0.35:
                sa = int(min(220, (dark - 0.35) * 340))
                for i in range(42):
                    sx = (i * 197 + 31) % self.rt_w
                    sy = (i * 89 + 17) % (self.rt_h // 2)
                    tw = int(sa * (0.55 + 0.45 * math.sin(self._t * (1.8 + (i % 5) * 0.4) + i)))
                    rl.draw_circle(sx, sy, 1.3 if i % 4 == 0 else 0.9, rl.Color(240, 244, 255, tw))

        rl.begin_mode_3d(cam)
        self._draw_showroom_floor(dark)

        if self.mode == "car":
            self._draw_car_3d(dark)
        else:
            self._draw_ped_3d()

        # Live 3D rain streaks
        if self.rain > 0.05:
            ra = int(min(185, 65 + self.rain * 120))
            rc = rl.Color(196, 220, 248, ra)
            spd = 9.5 + self.rain * 5.0
            for rx, ry0, rz, rlen in self._rain_drops:
                ry = (ry0 - self._t * spd) % 6.5
                rl.draw_line_3d(rl.Vector3(rx, ry, rz), rl.Vector3(rx + 0.06, ry - 0.35 * rlen, rz + 0.04), rc)
        rl.end_mode_3d()
        rl.end_texture_mode()
        gl3d.set_spots([])

    def _draw_showroom_floor(self, dark):
        # Stylized floor + turntable pedestal ring + subtle contact shadow
        wet = max(self.rain, 0.55 if self.floor_mode == 2 else 0.0)
        if self.floor_mode == 1:
            base = (34, 38, 48) if dark > 0.4 else (58, 64, 76)
            ring_c = rl.Color(86, 214, 255, 160)
        elif self.floor_mode == 2:
            base = (28, 32, 42)
            ring_c = rl.Color(255, 178, 72, 160)
        else:
            k = (1.0 - 0.55 * dark) * (1.0 - 0.25 * wet)
            base = (int(66 * k), int(68 * k), int(74 * k))
            ring_c = rl.Color(232, 198, 74, 150)
        rl.draw_plane(rl.Vector3(0.0, -0.01, 0.0), rl.Vector2(36.0, 36.0), rl.Color(*base, 255))
        # Subtle turntable disc + concentric guide rings
        disc_r = 3.2 if self.mode == "car" else 1.35
        if self.mode == "car":
            L = gl3d.visual_dims(self.selected_car)[0]
            disc_r = max(2.8, L * 0.62)
        rl.draw_cylinder(rl.Vector3(0.0, -0.025, 0.0), disc_r, disc_r + 0.08, 0.025, 48,
                         rl.Color(max(12, base[0] - 12), max(12, base[1] - 12), max(16, base[2] - 10), 255))
        rl.draw_circle_3d(rl.Vector3(0.0, 0.005, 0.0), disc_r, rl.Vector3(1.0, 0.0, 0.0), 90.0, ring_c)
        rl.draw_circle_3d(rl.Vector3(0.0, 0.005, 0.0), disc_r * 1.14, rl.Vector3(1.0, 0.0, 0.0), 90.0,
                          rl.Color(ring_c.r, ring_c.g, ring_c.b, 65))
        # Soft contact shadow under subject
        if self.mode == "car":
            L, W = gl3d.visual_dims(self.selected_car)[:2]
            rl.draw_cube(rl.Vector3(0.0, 0.004, 0.0), L * 0.92, 0.004, W * 0.94, rl.Color(6, 8, 12, 145))
        else:
            rl.draw_cylinder(rl.Vector3(0.0, 0.003, 0.0), 0.46, 0.46, 0.004, 24, rl.Color(6, 8, 12, 130))

    def _draw_car_3d(self, dark):
        kind = self.selected_car
        ident = rl.matrix_identity()
        use_cham2 = (not self.use_fixed) and carpaint.is_chameleon(self.mat_id)
        if use_cham2:
            gl3d.set_cham_color2(self.custom_rgb2)
        try:
            if self._car_body is not None:
                rl.draw_mesh(self._car_body.meshes[0], self._car_body.materials[0], ident)
            # Animated driver door hinge
            if self._car_door is not None:
                px, pz = gl3d.door_pivot(kind)
                ang = self.door_spring.x * math.radians(66.0)
                mat = rl.matrix_multiply(rl.matrix_rotate_y(-ang), rl.matrix_translate(px, 0.0, pz))
                rl.draw_mesh(self._car_door.meshes[0], self._car_door.materials[0], mat)
        finally:
            if use_cham2:
                gl3d.set_cham_color2(None)
        # Steerable front wheels + spinning rear axles
        if self._car_fw is not None and self._car_fw[3] is not None:
            wx, wr, track, wm = self._car_fw
            st_rad = math.radians(self.steer_deg)
            spin_m = rl.matrix_rotate_z(-self.wheel_angle)
            if track > 0.01:
                for side in (-1.0, 1.0):
                    flip = rl.matrix_rotate_y(math.pi) if side < 0 else ident
                    m_w = rl.matrix_multiply(flip, spin_m)
                    m_w = rl.matrix_multiply(m_w, rl.matrix_rotate_y(st_rad))
                    m_w = rl.matrix_multiply(m_w, rl.matrix_translate(wx, wr, side * track))
                    rl.draw_mesh(wm.meshes[0], wm.materials[0], m_w)
            else:
                m_w = rl.matrix_multiply(spin_m, rl.matrix_rotate_y(st_rad))
                m_w = rl.matrix_multiply(m_w, rl.matrix_translate(wx, wr, 0.0))
                rl.draw_mesh(wm.meshes[0], wm.materials[0], m_w)
        for rx, rr, rtrack, rm in self._car_ra:
            if rm is not None:
                m_r = rl.matrix_multiply(rl.matrix_rotate_z(-self.wheel_angle), rl.matrix_translate(rx, rr, rtrack))
                rl.draw_mesh(rm.meshes[0], rm.materials[0], m_r)
        # BTR turret / helicopter rotors / articulated rear section
        if self._car_extra is not None:
            if V.STYLE[kind] == "apc":
                tx, ty = gl3d.APC_TURRET
                m_t = rl.matrix_multiply(rl.matrix_rotate_y(math.radians(self.turret_deg)), rl.matrix_translate(tx, ty, 0.0))
                rl.draw_mesh(self._car_extra.meshes[0], self._car_extra.materials[0], m_t)
            elif kind == V.ARTIC_BUS:
                bend = math.radians(self.artic_deg)
                hinge = V.ARTIC_HINGE
                m_b = rl.matrix_multiply(rl.matrix_translate(-hinge, 0.0, 0.0), rl.matrix_rotate_y(bend))
                m_b = rl.matrix_multiply(m_b, rl.matrix_translate(hinge, 0.0, 0.0))
                rl.draw_mesh(self._car_extra.meshes[0], self._car_extra.materials[0], m_b)
            elif kind in V.RIGS:
                rig = V.RIGS[kind]
                bend = math.radians(self.artic_deg)
                m_tr = rl.matrix_multiply(rl.matrix_rotate_y(bend), rl.matrix_translate(rig.hitch, 0.0, 0.0))
                rl.draw_mesh(self._car_extra.meshes[0], self._car_extra.materials[0], m_tr)
        if self._car_rotors is not None:
            main_m, tail_m = self._car_rotors
            spec = gl3d.HELI_ROT.get(V.EXTRA[kind], gl3d.HELI_ROT["medheli"])
            (mx, my), _mr, (tx, ty, tz), _tr = spec
            if main_m is not None:
                m1 = rl.matrix_multiply(rl.matrix_rotate_y(self.rotor_angle), rl.matrix_translate(mx, my, 0.0))
                rl.draw_mesh(main_m.meshes[0], main_m.materials[0], m1)
            if tail_m is not None:
                m2 = rl.matrix_multiply(rl.matrix_rotate_z(self.rotor_angle * 2.4), rl.matrix_translate(tx, ty, tz))
                rl.draw_mesh(tail_m.meshes[0], tail_m.materials[0], m2)

        # ---- Interactive 3D Lights (Headlights, Tail/Brake, Reverse, Blinkers, Strobe, Underglow)
        L, W, y0, belt, H = gl3d.visual_dims(kind)
        name = V.IDS[kind]
        hx_l, hy_l, hz_l = L * 0.49, max(0.55, belt * 0.68), W * 0.35
        tx_l, ty_l, tz_l = -L * 0.49, max(0.58, belt * 0.72), W * 0.35
        if carmesh.has(name):
            lp = carmesh.lamp_positions(name)
            if lp[0] is not None:
                hx_l, hy_l, hz_l = lp[0] + 0.02, lp[1], lp[2]
            if lp[3] is not None:
                tx_l, ty_l, tz_l = lp[3] - 0.02, lp[4], lp[5]
        # Underglow neon
        if self.neon_on:
            nc = V.NEON[int(self._t * 0.6 + kind) % len(V.NEON)]
            rl.draw_cube(rl.Vector3(0.0, 0.014, 0.0), L * 0.86, 0.01, W * 1.06, rl.Color(nc[0], nc[1], nc[2], 130))
            rl.draw_cube(rl.Vector3(0.0, 0.022, 0.0), L * 0.72, 0.01, W * 0.88, rl.Color(nc[0], nc[1], nc[2], 185))
        # Headlights + volumetric cones
        if self.headlights > 0:
            hi = self.headlights == 2
            lcol = rl.Color(246, 250, 255, 220) if hi else rl.Color(255, 242, 204, 210)
            cone_l = 4.2 if hi else 2.6
            cone_r = 0.85 if hi else 0.54
            cone_a = 42 if (dark > 0.35 or hi) else 22
            sides = (0.0,) if V.STYLE[kind] == "bike" else (-hz_l, hz_l)
            for sz in sides:
                _glow_disc(hx_l, hy_l, sz, 0.055 if hi else 0.045, lcol)
                _glow_disc(hx_l + 0.02, hy_l, sz, 0.115 if hi else 0.09, rl.Color(lcol.r, lcol.g, lcol.b, 85))
                rl.draw_cylinder_ex(
                    rl.Vector3(hx_l + 0.02, hy_l, sz),
                    rl.Vector3(hx_l + cone_l, max(0.08, hy_l - 0.34), sz * 1.35),
                    0.05, cone_r, 14, rl.Color(lcol.r, lcol.g, lcol.b, cone_a),
                )
        # Taillights & brake lights
        if self.headlights > 0 or self.brake_on:
            r_rad = 0.062 if self.brake_on else 0.045
            r_col = rl.Color(255, 42, 34, 230) if self.brake_on else rl.Color(220, 28, 28, 195)
            sides = (0.0,) if V.STYLE[kind] == "bike" else (-tz_l, tz_l)
            for sz in sides:
                _glow_disc(tx_l, ty_l, sz, r_rad, r_col)
                if self.brake_on:
                    _glow_disc(tx_l - 0.03, ty_l, sz, 0.13, rl.Color(255, 36, 28, 75))
        # Reverse white lights
        if self.reverse_on and V.STYLE[kind] != "bike":
            for sz in (-tz_l * 0.72, tz_l * 0.72):
                _glow_disc(tx_l - 0.01, ty_l - 0.04, sz, 0.048, rl.Color(250, 252, 255, 225))
        # Blinking amber turn indicators
        blink_lit = self.blink_mode > 0 and (int(self._t * 3.2) % 2 == 0)
        if blink_lit and V.STYLE[kind] != "bike":
            ind = carmesh.indicator_mounts(name) if carmesh.has(name) else None
            b_sides = (-1,) if self.blink_mode == 1 else ((1,) if self.blink_mode == 2 else (-1, 1))
            for s in b_sides:
                if ind is not None:
                    (fx, fy, fz, _fw, _fh), (rx, ry, rz, _rw, _rh) = ind
                    _glow_disc(fx + 0.015, fy, s * abs(fz), 0.048, rl.Color(255, 174, 24, 225))
                    _glow_disc(fx + 0.02, fy, s * abs(fz), 0.095, rl.Color(255, 168, 20, 80))
                    _glow_disc(rx - 0.015, ry, s * abs(rz), 0.048, rl.Color(255, 174, 24, 225))
                    _glow_disc(rx - 0.02, ry, s * abs(rz), 0.095, rl.Color(255, 168, 20, 80))
                else:
                    _glow_disc(hx_l, hy_l, s * (hz_l + 0.12), 0.048, rl.Color(255, 174, 24, 225))
                    _glow_disc(tx_l, ty_l, s * (tz_l + 0.10), 0.048, rl.Color(255, 174, 24, 225))
        # Emergency strobe lightbar (red / blue alternating)
        if self.strobe_on:
            phase = int(self._t * 9.0) % 2
            c_l = rl.Color(255, 34, 46, 255) if phase == 0 else rl.Color(44, 118, 255, 255)
            c_r = rl.Color(44, 118, 255, 255) if phase == 0 else rl.Color(255, 34, 46, 255)
            bar_y = H + 0.14
            _glow_disc(0.10, bar_y, -0.32, 0.13, c_l)
            _glow_disc(0.10, bar_y, -0.32, 0.34, rl.Color(c_l.r, c_l.g, c_l.b, 65))
            _glow_disc(0.10, bar_y,  0.32, 0.13, c_r)
            _glow_disc(0.10, bar_y,  0.32, 0.34, rl.Color(c_r.r, c_r.g, c_r.b, 65))

    def _draw_ped_3d(self):
        if self._ped_model is not None:
            rl.draw_mesh(self._ped_model.meshes[0], self._ped_model.materials[0], rl.matrix_identity())
        _pid, _lbl, _frames, weap, umb = _PED_POSES[self.pose_idx % len(_PED_POSES)]
        if self._ped_grip is not None:
            # grip = (right_hand_xyz, forearm_angle_float, left_hand_xyz_or_None)
            if weap and self._ped_grip[0] is not None:
                wm = self._get_weapon(weap)
                if wm is not None:
                    rx, ry, rz = self._ped_grip[0]
                    fa = float(self._ped_grip[1]) if isinstance(self._ped_grip[1], (int, float)) else 0.0
                    mw = rl.matrix_multiply(rl.matrix_rotate_z(fa), rl.matrix_translate(rx, ry, rz))
                    rl.draw_mesh(wm.meshes[0], wm.materials[0], mw)
            elif umb and len(self._ped_grip) >= 3 and self._ped_grip[2] is not None:
                umbs = gl3d.umbrella_models()
                um = umbs[(self.selected_hero if self.mode == "hero" else self.selected_npc) % len(umbs)]
                lx, ly, lz = self._ped_grip[2]
                rl.draw_mesh(um.meshes[0], um.materials[0], rl.matrix_translate(lx, ly, lz))

    # ------------------------------------------------------------------ UI helpers
    @staticmethod
    def _hit(r, m):
        return r[0] <= m.x < r[0] + r[2] and r[1] <= m.y < r[1] + r[3]

    def _draw_pill(self, th, rect, label, active, hover, sz=16, accent=None):
        x, y, w, h = rect
        ac = accent or th["a1"]
        bg = ac if active else (th["hl"] if hover else th["p2"])
        fg = rl.Color(255, 255, 255, 255) if active else th["fg"]
        rl.draw_rectangle_rounded(rl.Rectangle(x, y, w, h), 0.25, 6, bg)
        rl.draw_rectangle_rounded_lines_ex(rl.Rectangle(x, y, w, h), 0.25, 6, 1.5 if (active or hover) else 1.0,
                                           ac if (active or hover) else th["ink"])
        txt = font.fit(label, sz, w - 10, CD)
        font.draw_text(txt, x + (w - font.measure_text(txt, sz, CD)) // 2, y + (h - sz) // 2, sz, fg, bold=CD)

    def _draw_slider(self, th, rect, label, val_txt, frac, active):
        x, y, w, h = rect
        font.draw_text(label, x, y, 16, th["fg"], bold=CD)
        vw = font.measure_text(val_txt, 15, CD)
        font.draw_text(val_txt, x + w - vw, y, 15, th["a1"], bold=CD)
        ty = y + 22
        th_bar = 8
        rl.draw_rectangle_rounded(rl.Rectangle(x, ty, w, th_bar), 0.5, 4, th["paper"])
        fw = max(6, int(w * max(0.0, min(1.0, frac))))
        rl.draw_rectangle_rounded(rl.Rectangle(x, ty, fw, th_bar), 0.5, 4, th["a1"])
        rl.draw_rectangle_rounded_lines_ex(rl.Rectangle(x, ty, w, th_bar), 0.5, 4, 1.0, th["ink"])
        kx = x + int(w * max(0.0, min(1.0, frac)))
        rl.draw_circle(kx, ty + th_bar // 2, 7.5 if active else 6.0, th["a2"] if active else rl.WHITE)
        rl.draw_circle_lines(kx, ty + th_bar // 2, 7.5 if active else 6.0, th["ink"])

    def _draw_color_picker(self, th, x, y, w, m, click, down, clip_r):
        """Interactive 2D Saturation/Value box + 360° Hue rainbow bar + 16-color quick strip. Returns bottom y."""
        hsv = self._hsv1 if self.cham_slot == 0 else self._hsv2
        hue, sat, val = hsv[0], hsv[1], hsv[2]
        sv_h = 112
        sv_r = (x, y, w, sv_h)
        # Draw smooth 2D SV gradient using raylib's 4-corner gradient quad + black-to-transparent vertical overlay
        hr, hg, hb = colorsys.hsv_to_rgb(hue, 1.0, 1.0)
        hue_col = rl.Color(int(hr * 255), int(hg * 255), int(hb * 255), 255)
        rl.draw_rectangle_gradient_h(x, y, w, sv_h, rl.WHITE, hue_col)
        rl.draw_rectangle_gradient_v(x, y, w, sv_h, rl.Color(0, 0, 0, 0), rl.Color(0, 0, 0, 255))
        rl.draw_rectangle_lines_ex(rl.Rectangle(*sv_r), 1.5, th["ink"])
        # Crosshair cursor
        cx_p = x + int(sat * w)
        cy_p = y + int((1.0 - val) * sv_h)
        rl.draw_circle_lines(cx_p, cy_p, 7.0, rl.BLACK)
        rl.draw_circle_lines(cx_p, cy_p, 6.0, rl.WHITE)
        if click and self._hit(sv_r, m) and self._hit(clip_r, m):
            self._picker_drag = "sv"
            click = False
        if self._picker_drag == "sv" and down:
            ns = max(0.0, min(1.0, (m.x - x) / max(1.0, float(w))))
            nv = max(0.08, min(1.0, 1.0 - (m.y - y) / max(1.0, float(sv_h))))
            self._set_slot_hsv(hue, ns, nv)
        y += sv_h + 7

        # 360-degree Hue rainbow bar (6 linear segments)
        hue_h = 18
        hue_r = (x, y, w, hue_h)
        stops = (
            rl.Color(255, 0, 0, 255), rl.Color(255, 255, 0, 255), rl.Color(0, 255, 0, 255),
            rl.Color(0, 255, 255, 255), rl.Color(0, 0, 255, 255), rl.Color(255, 0, 255, 255),
            rl.Color(255, 0, 0, 255),
        )
        for i in range(6):
            sx0 = x + int(i * w / 6)
            sx1 = x + int((i + 1) * w / 6)
            rl.draw_rectangle_gradient_h(sx0, y, max(1, sx1 - sx0), hue_h, stops[i], stops[i + 1])
        rl.draw_rectangle_lines_ex(rl.Rectangle(*hue_r), 1.2, th["ink"])
        hx_p = x + int(hue * w)
        rl.draw_rectangle(hx_p - 3, y - 2, 6, hue_h + 4, rl.WHITE)
        rl.draw_rectangle_lines(hx_p - 3, y - 2, 6, hue_h + 4, rl.BLACK)
        if click and self._hit(hue_r, m) and self._hit(clip_r, m):
            self._picker_drag = "hue"
            click = False
        if self._picker_drag == "hue" and down:
            nh = max(0.0, min(0.9999, (m.x - x) / max(1.0, float(w))))
            self._set_slot_hsv(nh, sat, val)
        y += hue_h + 8

        # 16 wide curated quick-pick swatches (2 rows x 8)
        cols_q = 8
        sw_w = (w - (cols_q - 1) * 4) // cols_q
        sw_h = 18
        cur_rgb = self.custom_rgb if self.cham_slot == 0 else self.custom_rgb2
        for qi, qrgb in enumerate(_QUICK_COLORS):
            qx = x + (qi % cols_q) * (sw_w + 4)
            qy = y + (qi // cols_q) * (sw_h + 4)
            qr = (qx, qy, sw_w, sw_h)
            is_cur = (not self.use_fixed) and (abs(cur_rgb[0] - qrgb[0]) + abs(cur_rgb[1] - qrgb[1]) + abs(cur_rgb[2] - qrgb[2]) < 14)
            rl.draw_rectangle_rounded(rl.Rectangle(*qr), 0.22, 4, rl.Color(qrgb[0], qrgb[1], qrgb[2], 255))
            rl.draw_rectangle_rounded_lines_ex(rl.Rectangle(*qr), 0.22, 4, 2.2 if is_cur else 1.0, rl.WHITE if is_cur else th["ink"])
            if click and self._hit(qr, m) and self._hit(clip_r, m):
                self._set_slot_rgb(qrgb)
                click = False
        y += 2 * (sw_h + 4) + 4
        return y, click

    def _step_selection(self, delta, aud=None):
        if not self._filtered:
            return
        cur = self.selected_car if self.mode == "car" else (self.selected_hero if self.mode == "hero" else self.selected_npc)
        idx = self._filtered.index(cur) if cur in self._filtered else 0
        nxt = self._filtered[(idx + delta) % len(self._filtered)]
        if self.mode == "car":
            self.selected_car = nxt
            self.strobe_on = V.EXTRA[nxt] in ("police", "marica", "ambulance", "fire")
        elif self.mode == "hero":
            self.selected_hero = nxt
        else:
            self.selected_npc = nxt
        self._frame_camera_for_selection()
        if aud:
            aud.play("tick", 0.42, 1.04)

    # ------------------------------------------------------------------ main update & draw
    def update_and_draw(self, M, th, rect, dt, m, click, down, wheel, aud=None):
        """Render the Asset Explorer with 1 Top Tab Bar + Huge 3D Viewport + 1 Side Panel. Returns True if typing search."""
        rx, ry, rw, rh = rect
        gap = 10
        top_h = 44
        side_w = max(310, min(390, int(rw * 0.30)))
        vp_w = max(380, rw - side_w - gap)
        vp_h = max(300, rh - top_h - gap)
        top_r = (rx, ry, rw, top_h)
        mid_r = (rx, ry + top_h + gap, vp_w, vp_h)
        side_r = (rx + vp_w + gap, ry + top_h + gap, side_w, vp_h)

        # ---- 1. Viewport Camera Input (Rotate, Pan, Zoom, Reset)
        in_mid = self._hit(mid_r, m)
        r_down = rl.is_mouse_button_down(rl.MOUSE_BUTTON_RIGHT) or rl.is_mouse_button_down(rl.MOUSE_BUTTON_MIDDLE)
        shift = rl.is_key_down(rl.KEY_LEFT_SHIFT) or rl.is_key_down(rl.KEY_RIGHT_SHIFT)
        if not down and not r_down:
            self._drag_mode = None
            self._active_slider = None
            if self._picker_drag is not None:
                self._picker_drag = None
                self._last_rebuild_t = 0.0  # force immediate final mesh build on release
        if in_mid:
            if rl.is_mouse_button_pressed(rl.MOUSE_BUTTON_RIGHT) or rl.is_mouse_button_pressed(rl.MOUSE_BUTTON_MIDDLE) or (click and shift):
                self._drag_mode = "pan"
                self._drag_last = (m.x, m.y)
            elif click and m.y > mid_r[1] + 44:
                now_c = time.monotonic()
                if now_c - self._last_click_t < 0.28:
                    self._frame_camera_for_selection()
                self._last_click_t = now_c
                self._drag_mode = "orbit"
                self._drag_last = (m.x, m.y)
                self.auto_spin = False
            if wheel:
                self.dist_t = max(1.6, min(22.0, self.dist_t * (0.89 ** wheel)))
        if self._drag_mode == "orbit" and down:
            dx, dy = m.x - self._drag_last[0], m.y - self._drag_last[1]
            self._drag_last = (m.x, m.y)
            self.yaw_t += dx * 0.0085
            self.pitch_t = max(-0.18, min(1.36, self.pitch_t + dy * 0.0068))
        elif self._drag_mode == "pan" and (r_down or down):
            dx, dy = m.x - self._drag_last[0], m.y - self._drag_last[1]
            self._drag_last = (m.x, m.y)
            scale = self.dist_t * 0.0018
            yaw = self.yaw_s.x
            self.pan_t[0] = max(-5.0, min(5.0, self.pan_t[0] + math.sin(yaw) * dx * scale))
            self.pan_t[2] = max(-5.0, min(5.0, self.pan_t[2] - math.cos(yaw) * dx * scale))
            self.pan_t[1] = max(0.05, min(4.2, self.pan_t[1] + dy * scale))

        if self._applied_msg_t > 0.0:
            self._applied_msg_t = max(0.0, self._applied_msg_t - dt)

        # ---- 2. Keyboard shortcuts when not typing search
        if not self.typing_search:
            if rl.is_key_pressed(rl.KEY_R):
                self._frame_camera_for_selection()
            if rl.is_key_pressed(rl.KEY_SPACE):
                if self.mode == "car":
                    self.door_open = not self.door_open
                else:
                    self.anim_play = not self.anim_play

        # ---- 3. Render 3D Showroom into RenderTexture
        self._ensure_rt(vp_w, vp_h)
        self._render_3d(dt)

        # ================== DRAW TOP TAB BAR ==================
        tx, ty, tw, th_top = top_r
        rl.draw_rectangle(tx, ty, tw, th_top, th["p2"])
        rl.draw_rectangle_lines_ex(rl.Rectangle(tx, ty, tw, th_top), 2, th["ink"])

        px = tx + 8
        py = ty + 7
        bh = th_top - 14
        # Mode pills: Возила | Јунаци | Луѓе
        modes = (("car", f"Возила ({len(self.car_ids)})"), ("hero", f"Јунаци ({len(self.hero_ids)})"), ("npc", f"Луѓе ({len(self.npc_ids)})"))
        for mid_k, m_lbl in modes:
            mw_p = font.measure_text(m_lbl, 14, CD) + 18
            pr = (px, py, mw_p, bh)
            hov = self._hit(pr, m)
            self._draw_pill(th, pr, m_lbl, self.mode == mid_k, hov, sz=14)
            if click and hov:
                if self.mode != mid_k:
                    self.mode = mid_k
                    self.filter_id = "all"
                    self.list_scroll = 0.0
                    self.insp_scroll = 0.0
                    if mid_k != "car" and self.side_tab == "paint":
                        self.side_tab = "details"
                    self._rebuild_roster()
                    self._frame_camera_for_selection()
                    if aud:
                        aud.play("tick", 0.45, 1.08)
                click = False
            px += mw_p + 5

        # Right side of top bar: Detail Quality pills
        qual_items = _CAR_LEVELS if self.mode == "car" else _PED_TIERS
        q_widths = [font.measure_text(lbl, 14, CD) + 16 for _, lbl in qual_items]
        q_total = sum(q_widths) + 4 * (len(q_widths) - 1)
        qx = tx + tw - q_total - 8
        for idx, (qv, qlbl) in enumerate(qual_items):
            qw = q_widths[idx]
            qr = (qx, py, qw, bh)
            act = (self.car_level == idx) if self.mode == "car" else (self.ped_tier == qv)
            hov = self._hit(qr, m)
            self._draw_pill(th, qr, qlbl, act, hov, sz=14)
            if click and hov:
                if self.mode == "car":
                    self.car_level = idx
                else:
                    self.ped_tier = qv
                if aud:
                    aud.play("tick", 0.45, 1.06)
                click = False
            qx += qw + 4

        # Center of top bar: Quick model stepper (< | Model Name | > | Случаен)
        px += 6
        avail_c = max(120, (tx + tw - q_total - 18) - px)
        rnd_w = 72
        arw_w = 26
        name_w = max(80, avail_c - rnd_w - arw_w * 2 - 14)
        prev_m = (px, py, arw_w, bh)
        name_r = (px + arw_w + 3, py, name_w, bh)
        next_m = (name_r[0] + name_w + 3, py, arw_w, bh)
        rnd_r = (next_m[0] + arw_w + 5, py, rnd_w, bh)
        self._draw_pill(th, prev_m, "<", False, self._hit(prev_m, m), sz=15)
        self._draw_pill(th, next_m, ">", False, self._hit(next_m, m), sz=15)
        if click and self._hit(prev_m, m):
            self._step_selection(-1, aud)
            click = False
        if click and self._hit(next_m, m):
            self._step_selection(1, aud)
            click = False
        head_txt = _car_label(self.selected_car) if self.mode == "car" else _ped_label(self.selected_hero if self.mode == "hero" else self.selected_npc)
        hov_nm = self._hit(name_r, m)
        rl.draw_rectangle_rounded(rl.Rectangle(*name_r), 0.22, 4, th["hl"] if hov_nm else th["paper"])
        rl.draw_rectangle_rounded_lines_ex(rl.Rectangle(*name_r), 0.22, 4, 1.2, th["a1"] if self.side_tab == "models" else th["ink"])
        font.draw_text(font.fit(head_txt, 16, name_w - 14, CD), name_r[0] + 8, name_r[1] + 7, 16, th["fg"], bold=CD)
        if click and hov_nm:
            self.side_tab = "models"
            click = False
        self._draw_pill(th, rnd_r, "Случаен", False, self._hit(rnd_r, m), sz=13, accent=th["a2"])
        if click and self._hit(rnd_r, m) and self._filtered:
            pick = random.choice(self._filtered)
            if self.mode == "car":
                self.selected_car = pick
                self.strobe_on = V.EXTRA[pick] in ("police", "marica", "ambulance", "fire")
            elif self.mode == "hero":
                self.selected_hero = pick
            else:
                self.selected_npc = pick
            self._frame_camera_for_selection()
            if aud:
                aud.play("tick", 0.5, 1.15)
            click = False

        # ================== DRAW HUGE 3D VIEWPORT ==================
        mx, my, mw, mh = mid_r
        rl.draw_rectangle(mx + 4, my + 4, mw, mh, th["shadow"])
        rl.draw_texture_pro(
            self.rt.texture,
            rl.Rectangle(0, 0, self.rt_w, -self.rt_h),
            rl.Rectangle(mx, my, mw, mh),
            rl.Vector2(0, 0), 0.0, rl.WHITE,
        )
        rl.draw_rectangle_lines_ex(rl.Rectangle(mx, my, mw, mh), 2, th["ink"])

        # Top floating bar inside viewport: Camera presets + Auto-Spin
        px_c = mx + 10
        py_c = my + 10
        for plbl, pyaw, ppitch, pdist_k in _CAM_PRESETS:
            pw = font.measure_text(plbl, 14, CD) + 16
            pr = (px_c, py_c, pw, 25)
            hov = self._hit(pr, m)
            rl.draw_rectangle_rounded(rl.Rectangle(*pr), 0.25, 4, rl.Color(18, 16, 28, 200) if not hov else th["a1"])
            rl.draw_rectangle_rounded_lines_ex(rl.Rectangle(*pr), 0.25, 4, 1.0, rl.Color(255, 255, 255, 90))
            font.draw_text(plbl, pr[0] + 8, pr[1] + 5, 14, rl.WHITE, bold=CD)
            if click and hov:
                self.auto_spin = False
                self._frame_camera_for_selection()
                self.dist_t *= pdist_k
                self.yaw_t, self.pitch_t = pyaw, ppitch
                click = False
            px_c += pw + 5
        sp_lbl = "Вртење: ВКЛ" if self.auto_spin else "Вртење: ИСКЛ"
        sp_w = font.measure_text(sp_lbl, 14, CD) + 18
        sp_r = (mx + mw - sp_w - 10, py_c, sp_w, 25)
        hov_sp = self._hit(sp_r, m)
        rl.draw_rectangle_rounded(rl.Rectangle(*sp_r), 0.25, 4,
                                  th["a1"] if self.auto_spin else (th["hl"] if hov_sp else rl.Color(18, 16, 28, 195)))
        font.draw_text(sp_lbl, sp_r[0] + 9, sp_r[1] + 5, 14, rl.WHITE, bold=CD)
        if click and hov_sp:
            self.auto_spin = not self.auto_spin
            click = False

        # Applied-to-game toast banner inside viewport
        if self._applied_msg_t > 0.0:
            toast = "Бојата е применета на твоето возило во игра!"
            tw_t = font.measure_text(toast, 15, CD) + 28
            tr_t = (mx + (mw - tw_t) // 2, my + 44, tw_t, 28)
            rl.draw_rectangle_rounded(rl.Rectangle(*tr_t), 0.3, 4, rl.Color(24, 156, 86, 235))
            font.draw_text(toast, tr_t[0] + 14, tr_t[1] + 6, 15, rl.WHITE, bold=CD)

        # Bottom compact Technical Telemetry Card
        tl_h = 18 + len(self._tech_lines) * 16 + 10
        ty_card = my + mh - tl_h - 10
        tw_card = mw - 20
        rl.draw_rectangle_rounded(rl.Rectangle(mx + 10, ty_card, tw_card, tl_h), 0.14, 4, rl.Color(10, 12, 20, 195))
        rl.draw_rectangle_rounded_lines_ex(rl.Rectangle(mx + 10, ty_card, tw_card, tl_h), 0.14, 4, 1.0, rl.Color(255, 255, 255, 55))
        font.draw_text("ТЕХНИЧКИ ПОДАТОЦИ", mx + 18, ty_card + 5, 12, rl.Color(128, 226, 255, 240), bold=CD)
        hint_cam = "Лев клик: ротација · Десен/Shift: помести · Тркалце: зум · R: ресет"
        hw_c = font.measure_text(hint_cam, 12, CD)
        if hw_c < tw_card - 160:
            font.draw_text(hint_cam, mx + 10 + tw_card - hw_c - 10, ty_card + 5, 12, rl.Color(185, 190, 205, 210), bold=CD)
        cy_t = ty_card + 22
        for line in self._tech_lines:
            font.draw_text(font.fit(line, 13, tw_card - 20, CD), mx + 18, cy_t, 13, rl.Color(228, 232, 240, 235), bold=CD)
            cy_t += 16

        # ================== DRAW SINGLE SIDE PANEL ==================
        ix, iy, iw, ih = side_r
        rl.draw_rectangle(ix, iy, iw, ih, th["p2"])
        rl.draw_rectangle_lines_ex(rl.Rectangle(ix, iy, iw, ih), 2, th["ink"])

        # Side panel sub-tabs: Боја | Модели | Детали (or Модели | Поза и амбиент for people)
        pad = 10
        sub_tabs = (("paint", "Боја"), ("models", "Модели"), ("details", "Детали")) if self.mode == "car" else (("models", "Модели"), ("details", "Поза и амбиент"))
        st_w = (iw - pad * 2 - 4 * (len(sub_tabs) - 1)) // len(sub_tabs)
        for s_idx, (sk, slbl) in enumerate(sub_tabs):
            sr_t = (ix + pad + s_idx * (st_w + 4), iy + 8, st_w, 28)
            hov = self._hit(sr_t, m)
            self._draw_pill(th, sr_t, slbl, self.side_tab == sk, hov, sz=14)
            if click and hov:
                self.side_tab = sk
                self.insp_scroll = 0.0
                if sk != "models":
                    self.typing_search = False
                click = False

        body_y = iy + 44
        body_h = max(100, ih - 48)
        body_r = (ix, body_y, iw, body_h)
        cx0 = ix + pad
        cw0 = iw - pad * 2 - 6

        if self.side_tab == "models":
            # ---- Search + Category filters + Scrollable Roster List
            sr = (cx0, body_y, cw0 + 6, 28)
            if click and self._hit(sr, m):
                self.typing_search = True
                click = False
            elif click:
                self.typing_search = False
            if self.typing_search:
                ch = rl.get_char_pressed()
                while ch:
                    if ch >= 32 and len(self.search) < 28:
                        self.search += chr(ch)
                        self.list_scroll = 0.0
                        self._rebuild_roster()
                    ch = rl.get_char_pressed()
                if rl.is_key_pressed(rl.KEY_BACKSPACE) and self.search:
                    self.search = self.search[:-1]
                    self.list_scroll = 0.0
                    self._rebuild_roster()
                if rl.is_key_pressed(rl.KEY_ENTER) or rl.is_key_pressed(rl.KEY_ESCAPE):
                    self.typing_search = False
            rl.draw_rectangle_rounded(rl.Rectangle(*sr), 0.2, 4, th["paper"])
            rl.draw_rectangle_rounded_lines_ex(rl.Rectangle(*sr), 0.2, 4, 1.8 if self.typing_search else 1.0,
                                               th["a1"] if self.typing_search else th["ink"])
            sq = (self.search + ("|" if self.typing_search and int(time.time() * 2) % 2 == 0 else "")) if (self.search or self.typing_search) else "Барај модел…"
            font.draw_text(font.fit(sq, 15, sr[2] - 12, CD), sr[0] + 7, sr[1] + 6, 15,
                           th["fg"] if (self.search or self.typing_search) else th["mu"], bold=CD)

            fy = body_y + 34
            filters = _CAR_FILTERS if self.mode == "car" else (_NPC_FILTERS if self.mode == "npc" else ())
            if filters:
                fx = cx0
                for fk, flbl in filters:
                    fw = font.measure_text(flbl, 13, CD) + 14
                    if fx + fw > ix + iw - pad:
                        fx = cx0
                        fy += 24
                    fr = (fx, fy, fw, 21)
                    hov = self._hit(fr, m)
                    self._draw_pill(th, fr, flbl, self.filter_id == fk, hov, sz=13)
                    if click and hov:
                        self.filter_id = fk
                        self.list_scroll = 0.0
                        self._rebuild_roster()
                        click = False
                    fx += fw + 4
                fy += 27
            else:
                fy += 4

            list_top = fy
            list_h = max(80, iy + ih - list_top - 6)
            item_h = 34
            max_sc = max(0.0, len(self._filtered) * item_h - list_h)
            if self._hit((ix, list_top, iw, list_h), m) and wheel:
                self.list_scroll = max(0.0, min(max_sc, self.list_scroll - wheel * 86.0))
            self.list_scroll = max(0.0, min(max_sc, self.list_scroll))

            rl.begin_scissor_mode(ix + 2, list_top, iw - 4, list_h)
            cur_sel = self.selected_car if self.mode == "car" else (self.selected_hero if self.mode == "hero" else self.selected_npc)
            first_i = max(0, int(self.list_scroll // item_h))
            last_i = min(len(self._filtered), first_i + list_h // item_h + 2)
            for i in range(first_i, last_i):
                aid = self._filtered[i]
                iy_i = int(list_top + i * item_h - self.list_scroll)
                ir = (ix + 6, iy_i + 1, iw - 16, item_h - 2)
                is_sel = (aid == cur_sel)
                hov = self._hit(ir, m) and self._hit((ix, list_top, iw, list_h), m)
                if is_sel or hov:
                    rl.draw_rectangle(ir[0], ir[1], ir[2], ir[3], th["hl"] if is_sel else th["paper"])
                    if is_sel:
                        rl.draw_rectangle(ir[0], ir[1], 4, ir[3], th["a1"])
                title = _car_label(aid) if self.mode == "car" else _ped_label(aid)
                sub = _STYLE_MK.get(V.STYLE[aid], "") if self.mode == "car" else (f"#{aid - 99}" if self.mode == "hero" else V.PED_IDS[aid])
                sub_w = font.measure_text(sub, 12, CD) + 8
                font.draw_text(font.fit(title, 16, ir[2] - sub_w - 14, CD), ir[0] + 10, ir[1] + 7, 16,
                               (th["hlt"] or th["fg"]) if is_sel else th["fg"], bold=CD)
                font.draw_text(sub, ir[0] + ir[2] - sub_w, ir[1] + 9, 12, th["mu"], bold=CD)
                if click and hov:
                    if self.mode == "car":
                        self.selected_car = aid
                        self.strobe_on = V.EXTRA[aid] in ("police", "marica", "ambulance", "fire")
                    elif self.mode == "hero":
                        self.selected_hero = aid
                    else:
                        self.selected_npc = aid
                    self._frame_camera_for_selection()
                    if aud:
                        aud.play("tick", 0.42, 1.04)
                    click = False
            rl.end_scissor_mode()
            if max_sc > 0:
                sbh = max(22, int(list_h * list_h / (len(self._filtered) * item_h)))
                sby = list_top + int((list_h - sbh) * self.list_scroll / max_sc)
                rl.draw_rectangle(ix + iw - 6, sby, 4, sbh, th["a1"])
            return self.typing_search

        # ---- Scrollable Paint Studio or Details Panel
        content_h = 540 if self.side_tab == "paint" else (610 if self.mode == "car" else 560)
        max_isc = max(0.0, content_h - (body_h - 8))
        if self._hit(body_r, m) and wheel and self._active_slider is None and self._picker_drag is None:
            self.insp_scroll = max(0.0, min(max_isc, self.insp_scroll - wheel * 64.0))
        self.insp_scroll = max(0.0, min(max_isc, self.insp_scroll))

        rl.begin_scissor_mode(ix + 2, body_y, iw - 4, body_h)
        y = int(body_y + 4 - self.insp_scroll)

        def section(title):
            nonlocal y
            font.draw_text(title.upper(), cx0, y, 14, th["a1"], bold=CD)
            rl.draw_line(cx0, y + 17, cx0 + cw0, y + 17, th["ink"])
            y += 23

        def do_slider(sid, label, val_txt, frac, on_set):
            nonlocal y, click
            sr_ = (cx0, y, cw0, 34)
            hov = self._hit(sr_, m) and self._hit(body_r, m)
            if click and hov:
                self._active_slider = sid
                click = False
            if self._active_slider == sid and down:
                nf = max(0.0, min(1.0, (m.x - cx0) / max(1.0, float(cw0))))
                on_set(nf)
            self._draw_slider(th, sr_, label, val_txt, frac, self._active_slider == sid)
            y += 39

        if self.side_tab == "paint" and self.mode == "car":
            spec = carpaint.MATERIALS[self.mat_id]
            cur_fam = spec.family

            # 1. Paint Family selector (8 families in 2 rows of 4)
            section("Фамилија на боја")
            bw4 = (cw0 - 12) // 4
            for f_idx, fam in enumerate(carpaint.FAMILIES):
                fx = cx0 + (f_idx % 4) * (bw4 + 4)
                fy = y + (f_idx // 4) * 28
                flbl, fcol = _FAMILY_MK[fam]
                fr = (fx, fy, bw4, 24)
                hov = self._hit(fr, m) and self._hit(body_r, m)
                self._draw_pill(th, fr, flbl, (not self.use_fixed) and (cur_fam == fam), hov, sz=13,
                                accent=rl.Color(fcol[0], fcol[1], fcol[2], 255) if fam == "chameleon" else None)
                if click and hov:
                    mats = carpaint.FAMILY_MATS[fam]
                    if self.mat_id not in mats:
                        self.mat_id = mats[0]
                    if fam != "chameleon":
                        self.cham_slot = 0
                    self.use_fixed = False
                    if aud:
                        aud.play("tick", 0.45, 1.08)
                    click = False
            y += 60

            # 2. Sub-finish stepper within the selected family
            fam_mats = carpaint.FAMILY_MATS[cur_fam]
            sub_idx = fam_mats.index(self.mat_id) if self.mat_id in fam_mats else 0
            arw = 26
            prev_f = (cx0, y, arw, 26)
            next_f = (cx0 + cw0 - arw, y, arw, 26)
            self._draw_pill(th, prev_f, "<", False, self._hit(prev_f, m) and self._hit(body_r, m), sz=15)
            self._draw_pill(th, next_f, ">", False, self._hit(next_f, m) and self._hit(body_r, m), sz=15)
            if click and self._hit(prev_f, m) and self._hit(body_r, m):
                self.mat_id = fam_mats[(sub_idx - 1) % len(fam_mats)]
                self.use_fixed = False
                click = False
            if click and self._hit(next_f, m) and self._hit(body_r, m):
                self.mat_id = fam_mats[(sub_idx + 1) % len(fam_mats)]
                self.use_fixed = False
                click = False
            mid_box = (cx0 + arw + 4, y, cw0 - arw * 2 - 8, 26)
            rl.draw_rectangle_rounded(rl.Rectangle(*mid_box), 0.2, 4, th["paper"])
            rl.draw_rectangle_rounded_lines_ex(rl.Rectangle(*mid_box), 0.2, 4, 1.0, th["ink"])
            m_txt = f"{spec.name} ({sub_idx + 1}/{len(fam_mats)})"
            font.draw_text(font.fit(m_txt, 14, mid_box[2] - 10, CD), mid_box[0] + 6, mid_box[1] + 5, 14, th["fg"], bold=CD)
            y += 34

            # 3. Color Picker (with 2-color selector tabs for Chameleon!)
            is_cham = carpaint.is_chameleon(self.mat_id)
            section("Избор на боја (2 бои за Камелеон)" if is_cham else "Избор на боја")
            if is_cham:
                sw_btn_w = (cw0 - 44) // 2
                for sl_i, (sl_lbl, sl_rgb) in enumerate((("Боја 1 (Основна)", self.custom_rgb), ("Боја 2 (Прелив)", self.custom_rgb2))):
                    bx = cx0 + sl_i * (sw_btn_w + 40)
                    br = (bx, y, sw_btn_w, 30)
                    act = self.cham_slot == sl_i
                    hov = self._hit(br, m) and self._hit(body_r, m)
                    rl.draw_rectangle_rounded(rl.Rectangle(*br), 0.22, 4, th["hl"] if act else (th["paper"] if hov else th["p2"]))
                    rl.draw_rectangle_rounded_lines_ex(rl.Rectangle(*br), 0.22, 4, 2.2 if act else 1.0, th["a1"] if act else th["ink"])
                    rl.draw_rectangle_rounded(rl.Rectangle(bx + 5, y + 5, 20, 20), 0.25, 4, rl.Color(sl_rgb[0], sl_rgb[1], sl_rgb[2], 255))
                    rl.draw_rectangle_rounded_lines_ex(rl.Rectangle(bx + 5, y + 5, 20, 20), 0.25, 4, 1.0, rl.WHITE)
                    font.draw_text(font.fit(sl_lbl, 13, sw_btn_w - 32, CD), bx + 30, y + 8, 13, th["fg"], bold=CD)
                    if click and hov:
                        self.cham_slot = sl_i
                        click = False
                # Swap Color 1 <-> Color 2 button
                swap_r = (cx0 + sw_btn_w + 5, y, 30, 30)
                self._draw_pill(th, swap_r, "<>", False, self._hit(swap_r, m) and self._hit(body_r, m), sz=13)
                if click and self._hit(swap_r, m) and self._hit(body_r, m):
                    c1, c2 = self.custom_rgb, self.custom_rgb2
                    self._set_slot_rgb(c2, 0)
                    self._set_slot_rgb(c1, 1)
                    click = False
                y += 36
            else:
                self.cham_slot = 0
                c1 = self.custom_rgb
                rl.draw_rectangle_rounded(rl.Rectangle(cx0, y, 36, 22), 0.25, 4, rl.Color(c1[0], c1[1], c1[2], 255))
                rl.draw_rectangle_rounded_lines_ex(rl.Rectangle(cx0, y, 36, 22), 0.25, 4, 1.2, rl.WHITE)
                font.draw_text(f"RGB ({c1[0]}, {c1[1]}, {c1[2]})  ·  #{c1[0]:02X}{c1[1]:02X}{c1[2]:02X}",
                               cx0 + 44, y + 4, 14, th["fg"], bold=CD)
                y += 28

            y, click = self._draw_color_picker(th, cx0, y, cw0, m, click, down, body_r)

            # 4. Style toggles: Двобоен | Ленти | Фабричка | Микс
            p_btns = (
                ("Двобоен", self.two_tone, "two"),
                ("Ленти", self.stripes, "str"),
                ("Фабричка", self.use_fixed, "fix"),
                ("Микс!", False, "rnd"),
            )
            for idx, (lbl, act, tag) in enumerate(p_btns):
                br = (cx0 + idx * (bw4 + 4), y, bw4, 26)
                hov = self._hit(br, m) and self._hit(body_r, m)
                self._draw_pill(th, br, lbl, act, hov, sz=13)
                if click and hov:
                    if tag == "two":
                        self.two_tone = not self.two_tone
                        self.use_fixed = False
                    elif tag == "str":
                        self.stripes = not self.stripes
                        self.use_fixed = False
                    elif tag == "fix":
                        self.use_fixed = not self.use_fixed
                    elif tag == "rnd":
                        self.mat_id = random.randrange(carpaint.N_MATERIALS)
                        self._set_slot_rgb((random.randint(24, 242), random.randint(24, 242), random.randint(24, 242)), 0)
                        if carpaint.is_chameleon(self.mat_id):
                            self._set_slot_rgb((random.randint(24, 242), random.randint(24, 242), random.randint(24, 242)), 1)
                        self.use_fixed = False
                    click = False
            y += 34

            # 5. Apply to Game button + Reset
            app_w = cw0 - 78
            app_r = (cx0, y, app_w, 30)
            rst_r = (cx0 + app_w + 6, y, 72, 30)
            self._draw_pill(th, app_r, "Примени на моето возило", True, self._hit(app_r, m) and self._hit(body_r, m),
                            sz=14, accent=rl.Color(34, 152, 86, 255))
            self._draw_pill(th, rst_r, "Ресет", False, self._hit(rst_r, m) and self._hit(body_r, m), sz=13)
            if click and self._hit(app_r, m) and self._hit(body_r, m):
                spec_save = None if self.use_fixed else {
                    "mat_id": self.mat_id,
                    "rgb": list(self.custom_rgb),
                    "rgb2": list(self.custom_rgb2) if carpaint.is_chameleon(self.mat_id) else None,
                    "two_tone": self.two_tone,
                    "stripes": self.stripes,
                }
                carpaint.set_player_paint(spec_save)
                self.cfg["player_paint"] = spec_save or {}
                self.cfg.save()
                self._applied_msg_t = 2.6
                if aud:
                    aud.play("tick", 0.55, 1.22)
                click = False
            if click and self._hit(rst_r, m) and self._hit(body_r, m):
                carpaint.set_player_paint(None)
                self.cfg["player_paint"] = {}
                self.cfg.save()
                self._applied_msg_t = 2.0
                if aud:
                    aud.play("tick", 0.45, 0.92)
                click = False

        elif self.mode == "car":
            # ---- Lights Board
            section("Светла и сигнализација")
            bw3 = (cw0 - 8) // 3
            for idx, lbl in enumerate(_HEADLIGHT_NAMES):
                br = (cx0 + idx * (bw3 + 4), y, bw3, 26)
                hov = self._hit(br, m) and self._hit(body_r, m)
                self._draw_pill(th, br, f"Фарови: {lbl}" if idx == 0 else lbl, self.headlights == idx, hov, sz=13)
                if click and hov:
                    self.headlights = idx
                    click = False
            y += 31
            bw4 = (cw0 - 12) // 4
            for idx, lbl in enumerate(_BLINK_NAMES):
                br = (cx0 + idx * (bw4 + 4), y, bw4, 25)
                hov = self._hit(br, m) and self._hit(body_r, m)
                self._draw_pill(th, br, lbl, self.blink_mode == idx, hov, sz=13, accent=rl.Color(235, 152, 24, 255))
                if click and hov:
                    self.blink_mode = idx
                    click = False
            y += 30
            l_togs = (
                ("Кочница", self.brake_on, "brk", rl.Color(220, 42, 42, 255)),
                ("Рикверц", self.reverse_on, "rev", rl.Color(150, 170, 200, 255)),
                ("Ротација", self.strobe_on, "strb", rl.Color(48, 108, 240, 255)),
                ("Неон", self.neon_on, "neo", rl.Color(196, 48, 224, 255)),
            )
            for idx, (lbl, act, tag, acc) in enumerate(l_togs):
                br = (cx0 + idx * (bw4 + 4), y, bw4, 26)
                hov = self._hit(br, m) and self._hit(body_r, m)
                self._draw_pill(th, br, lbl, act, hov, sz=13, accent=acc)
                if click and hov:
                    if tag == "brk":
                        self.brake_on = not self.brake_on
                    elif tag == "rev":
                        self.reverse_on = not self.reverse_on
                    elif tag == "strb":
                        self.strobe_on = not self.strobe_on
                    elif tag == "neo":
                        self.neon_on = not self.neon_on
                    click = False
            y += 36

            # ---- Doors, Hatches & Movable Parts
            section("Врати и подвижни делови")
            door_lbl = ("Врата: Отв." if self.door_open else "Врата: Зат.") if self._has_door else "Нема врата"
            m_togs = (
                (door_lbl, self.door_open and self._has_door, "door"),
                ("Тркала" if V.STYLE[self.selected_car] != "heli" else "Елиса",
                 self.rotor_spin if V.STYLE[self.selected_car] == "heli" else self.wheel_spin, "spin"),
                ("Оштетување", self.dents_on, "dent"),
            )
            for idx, (lbl, act, tag) in enumerate(m_togs):
                br = (cx0 + idx * (bw3 + 4), y, bw3, 26)
                hov = self._hit(br, m) and self._hit(body_r, m)
                self._draw_pill(th, br, lbl, act, hov, sz=13)
                if click and hov:
                    if tag == "door" and self._has_door:
                        self.door_open = not self.door_open
                    elif tag == "spin":
                        if V.STYLE[self.selected_car] == "heli":
                            self.rotor_spin = not self.rotor_spin
                        else:
                            self.wheel_spin = not self.wheel_spin
                    elif tag == "dent":
                        self.dents_on = not self.dents_on
                    click = False
            y += 34
            do_slider("steer", "Волан (предни тркала)", f"{self.steer_deg:+.0f}°", (self.steer_deg + 35.0) / 70.0,
                      lambda f: setattr(self, "steer_deg", -35.0 + f * 70.0))
            if V.STYLE[self.selected_car] == "apc":
                do_slider("turret", "Купола (БТР-80)", f"{self.turret_deg:.0f}°", self.turret_deg / 360.0,
                          lambda f: setattr(self, "turret_deg", f * 360.0))
            elif self.selected_car in V.ARTICULATED:
                do_slider("artic", "Зглоб / Приколка", f"{self.artic_deg:+.0f}°", (self.artic_deg + 42.0) / 84.0,
                          lambda f: setattr(self, "artic_deg", -42.0 + f * 84.0))
            do_slider("wear", "Абење и прашина", f"{int(self.wear_k * 100)}%", self.wear_k,
                      lambda f: setattr(self, "wear_k", f))

        else:
            # ---- Character Poses & Animations
            section("Поза и анимација")
            bw2 = (cw0 - 6) // 2
            for idx, (_pid, plbl, _fr, _wp, _um) in enumerate(_PED_POSES):
                px_ = cx0 + (idx % 2) * (bw2 + 6)
                py_ = y + (idx // 2) * 28
                br = (px_, py_, bw2, 24)
                hov = self._hit(br, m) and self._hit(body_r, m)
                self._draw_pill(th, br, plbl, self.pose_idx == idx, hov, sz=13)
                if click and hov:
                    self.pose_idx = idx
                    self.anim_t = 0.0
                    click = False
            y += ((len(_PED_POSES) + 1) // 2) * 28 + 8

            play_r = (cx0, y, cw0, 26)
            hov_pl = self._hit(play_r, m) and self._hit(body_r, m)
            self._draw_pill(th, play_r, "Анимација: ПУШТЕНА (Space)" if self.anim_play else "Анимација: ПАУЗА (Space)",
                            self.anim_play, hov_pl, sz=14)
            if click and hov_pl:
                self.anim_play = not self.anim_play
                click = False
            y += 34
            do_slider("aspeed", "Брзина на анимација", f"{self.anim_speed:.1f}x", (self.anim_speed - 0.2) / 2.3,
                      lambda f: setattr(self, "anim_speed", 0.2 + f * 2.3))

            section("Изглед")
            bw3 = (cw0 - 8) // 3
            for ti in range(3):
                br = (cx0 + ti * (bw3 + 4), y, bw3, 25)
                hov = self._hit(br, m) and self._hit(body_r, m)
                self._draw_pill(th, br, f"Облека {ti + 1}", self.ped_tone == ti, hov, sz=13)
                if click and hov:
                    self.ped_tone = ti
                    click = False
            y += 30
            bw4 = (cw0 - 12) // 4
            for si in range(4):
                br = (cx0 + si * (bw4 + 4), y, bw4, 25)
                hov = self._hit(br, m) and self._hit(body_r, m)
                self._draw_pill(th, br, f"Тен {si + 1}", self.ped_skin == si, hov, sz=13)
                if click and hov:
                    self.ped_skin = si
                    click = False
            y += 34

        # ---- Shared Environment (in Details tab)
        if self.side_tab == "details":
            section("Ден / Ноќ и амбиент")
            bw4 = (cw0 - 12) // 4
            for idx, (tlbl, thour) in enumerate(_TIME_PRESETS):
                br = (cx0 + idx * (bw4 + 4), y, bw4, 25)
                hov = self._hit(br, m) and self._hit(body_r, m)
                self._draw_pill(th, br, tlbl, abs(self.hour - thour) < 0.7, hov, sz=13)
                if click and hov:
                    self.hour = thour
                    if thour >= 20.0 or thour < 6.5:
                        self.headlights = max(1, self.headlights)
                    click = False
            y += 32
            hh = int(self.hour) % 24
            mm = int((self.hour - int(self.hour)) * 60)
            do_slider("hour", "Час во денот", f"{hh:02d}:{mm:02d}", self.hour / 24.0,
                      lambda f: setattr(self, "hour", f * 23.95))
            do_slider("rain", "Дожд и мокро", f"{int(self.rain * 100)}%", self.rain,
                      lambda f: setattr(self, "rain", f))
            bw3 = (cw0 - 8) // 3
            for idx, flbl in enumerate(_FLOOR_NAMES):
                br = (cx0 + idx * (bw3 + 4), y, bw3, 25)
                hov = self._hit(br, m) and self._hit(body_r, m)
                self._draw_pill(th, br, flbl, self.floor_mode == idx, hov, sz=13)
                if click and hov:
                    self.floor_mode = idx
                    click = False

        rl.end_scissor_mode()

        if max_isc > 0:
            sbh = max(24, int((body_h - 8) * (body_h - 8) / content_h))
            sby = body_y + 4 + int((body_h - 8 - sbh) * self.insp_scroll / max_isc)
            rl.draw_rectangle(ix + iw - 6, sby, 4, sbh, th["a1"])

        return self.typing_search
