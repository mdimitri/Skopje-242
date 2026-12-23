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
    "gloss": ("СЈАЈ", (110, 185, 255)),
    "metallic": ("МЕТАЛИК", (168, 206, 240)),
    "pearl": ("БИСЕРНА", (245, 178, 232)),
    "candy": ("КЕНДИ", (255, 118, 128)),
    "matte": ("МАТ", (162, 168, 178)),
    "satin": ("САТЕН", (152, 198, 224)),
    "brushed": ("БРУСЕН", (196, 202, 212)),
    "chameleon": ("РЕТКА КАМЕЛЕОН", (96, 248, 224)),
}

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
        self.car_level = 0         # 0=max, 1=ultra, 2=high, 3=medium
        self.use_fixed = False
        self.mat_id = 6            # Start on Coarse Flake Metallic to immediately showcase new materials!
        self.var_id = 1
        self.two_tone = False
        self.stripes = False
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

    def _car_color_code(self):
        if self.use_fixed:
            return 0
        band = (1 if self.two_tone else 0) + (2 if self.stripes else 0)
        return 60 + band * carpaint.TOTAL_FINISHES + self.mat_id * carpaint.N_VARIATIONS + self.var_id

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
            key = ("car", kind, lvl, col, self.dents_on)
            if key == self._asset_key:
                return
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
            self._tech_lines = [
                f"ID #{kind} · {name} · {_STYLE_MK.get(V.STYLE[kind], V.STYLE[kind])}" + (f" ({V.EXTRA[kind]})" if V.EXTRA[kind] else ""),
                f"Мрежа: {mesh_src}  |  Ниво: {lvl.upper()}  |  {tris:,} триаг. / {verts:,} тем.".replace(",", " "),
                f"Димензии: {L:.2f} × {W:.2f} × {H:.2f} м  |  Оски: {ax_n}  |  Врата: {'Да' if self._has_door else 'Не'}" + (f"  |  Пресек покрив: {roof_y:.2f} м" if roof_y else ""),
                f"Боја: #{mat_id:02d} {spec.name} [вар. {var_id + 1}/20] · RGB({rgb[0]}, {rgb[1]}, {rgb[2]})",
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
        if self._car_body is not None:
            rl.draw_mesh(self._car_body.meshes[0], self._car_body.materials[0], ident)
        # Animated driver door hinge
        if self._car_door is not None:
            px, pz = gl3d.door_pivot(kind)
            ang = self.door_spring.x * math.radians(66.0)
            mat = rl.matrix_multiply(rl.matrix_rotate_y(-ang), rl.matrix_translate(px, 0.0, pz))
            rl.draw_mesh(self._car_door.meshes[0], self._car_door.materials[0], mat)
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

    # ------------------------------------------------------------------ main update & draw
    def update_and_draw(self, M, th, rect, dt, m, click, down, wheel, aud=None):
        """Render the complete 3-column Asset Explorer inside `rect = (x, y, w, h)`. Returns True if typing search."""
        rx, ry, rw, rh = rect
        gap = 12
        left_w = max(230, min(315, int(rw * 0.25)))
        right_w = max(275, min(370, int(rw * 0.29)))
        mid_w = max(320, rw - left_w - right_w - gap * 2)
        left_r = (rx, ry, left_w, rh)
        mid_r = (rx + left_w + gap, ry, mid_w, rh)
        right_r = (rx + left_w + gap + mid_w + gap, ry, right_w, rh)

        # ---- 1. Viewport Camera Input (Rotate, Pan, Zoom, Reset)
        in_mid = self._hit(mid_r, m)
        r_down = rl.is_mouse_button_down(rl.MOUSE_BUTTON_RIGHT) or rl.is_mouse_button_down(rl.MOUSE_BUTTON_MIDDLE)
        shift = rl.is_key_down(rl.KEY_LEFT_SHIFT) or rl.is_key_down(rl.KEY_RIGHT_SHIFT)
        if not down and not r_down:
            self._drag_mode = None
            self._active_slider = None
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
            # Camera right vector in XZ plane: (-sin(yaw), 0, cos(yaw))
            self.pan_t[0] = max(-5.0, min(5.0, self.pan_t[0] + math.sin(yaw) * dx * scale))
            self.pan_t[2] = max(-5.0, min(5.0, self.pan_t[2] - math.cos(yaw) * dx * scale))
            self.pan_t[1] = max(0.05, min(4.2, self.pan_t[1] + dy * scale))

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
        self._ensure_rt(mid_w, rh)
        self._render_3d(dt)

        # ================== DRAW LEFT ROSTER PANEL ==================
        lx, ly, lw, lh = left_r
        rl.draw_rectangle(lx, ly, lw, lh, th["p2"])
        rl.draw_rectangle_lines_ex(rl.Rectangle(lx, ly, lw, lh), 2, th["ink"])

        # Mode tabs: ВОЗИЛА | ЈУНАЦИ | МИНУВАЧИ
        pad = 8
        mw3 = (lw - pad * 2 - 8) // 3
        modes = (("car", f"Возила ({len(self.car_ids)})"), ("hero", f"Јунаци ({len(self.hero_ids)})"), ("npc", f"Луѓе ({len(self.npc_ids)})"))
        for idx, (mid_k, m_lbl) in enumerate(modes):
            pr = (lx + pad + idx * (mw3 + 4), ly + pad, mw3, 30)
            hov = self._hit(pr, m)
            self._draw_pill(th, pr, m_lbl, self.mode == mid_k, hov, sz=14)
            if click and hov:
                if self.mode != mid_k:
                    self.mode = mid_k
                    self.filter_id = "all"
                    self.list_scroll = 0.0
                    self.insp_scroll = 0.0
                    self._rebuild_roster()
                    self._frame_camera_for_selection()
                    if aud:
                        aud.play("tick", 0.45, 1.08)
                click = False

        # Search input + Random button
        sy = ly + pad + 36
        rnd_w = 82
        sr = (lx + pad, sy, lw - pad * 2 - rnd_w - 6, 28)
        rr = (sr[0] + sr[2] + 6, sy, rnd_w, 28)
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
        hov_rnd = self._hit(rr, m)
        self._draw_pill(th, rr, "Случаен", False, hov_rnd, sz=14, accent=th["a2"])
        if click and hov_rnd and self._filtered:
            pick = random.choice(self._filtered)
            if self.mode == "car":
                self.selected_car = pick
                self.mat_id = random.randrange(carpaint.N_MATERIALS)
                self.var_id = random.randrange(carpaint.N_VARIATIONS)
                self.use_fixed = False
                self.strobe_on = V.EXTRA[pick] in ("police", "marica", "ambulance", "fire")
            elif self.mode == "hero":
                self.selected_hero = pick
            else:
                self.selected_npc = pick
            self._frame_camera_for_selection()
            if aud:
                aud.play("tick", 0.5, 1.15)
            click = False

        # Category filter chips
        fy = sy + 34
        filters = _CAR_FILTERS if self.mode == "car" else (_NPC_FILTERS if self.mode == "npc" else ())
        if filters:
            fx = lx + pad
            for fk, flbl in filters:
                fw = font.measure_text(flbl, 13, CD) + 14
                if fx + fw > lx + lw - pad:
                    fx = lx + pad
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

        # Scrollable asset list
        list_top = fy
        list_h = max(80, ly + lh - list_top - 6)
        item_h = 34
        max_sc = max(0.0, len(self._filtered) * item_h - list_h)
        if self._hit((lx, list_top, lw, list_h), m) and wheel:
            self.list_scroll = max(0.0, min(max_sc, self.list_scroll - wheel * 86.0))
        self.list_scroll = max(0.0, min(max_sc, self.list_scroll))

        rl.begin_scissor_mode(lx + 2, list_top, lw - 4, list_h)
        cur_sel = self.selected_car if self.mode == "car" else (self.selected_hero if self.mode == "hero" else self.selected_npc)
        first_i = max(0, int(self.list_scroll // item_h))
        last_i = min(len(self._filtered), first_i + list_h // item_h + 2)
        for i in range(first_i, last_i):
            aid = self._filtered[i]
            iy = int(list_top + i * item_h - self.list_scroll)
            ir = (lx + 6, iy + 1, lw - 16, item_h - 2)
            is_sel = (aid == cur_sel)
            hov = self._hit(ir, m) and self._hit((lx, list_top, lw, list_h), m)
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
            rl.draw_rectangle(lx + lw - 6, sby, 4, sbh, th["a1"])

        # ================== DRAW CENTER 3D VIEWPORT ==================
        mx, my, mw, mh = mid_r
        rl.draw_rectangle(mx + 4, my + 4, mw, mh, th["shadow"])
        rl.draw_texture_pro(
            self.rt.texture,
            rl.Rectangle(0, 0, self.rt_w, -self.rt_h),
            rl.Rectangle(mx, my, mw, mh),
            rl.Vector2(0, 0), 0.0, rl.WHITE,
        )
        rl.draw_rectangle_lines_ex(rl.Rectangle(mx, my, mw, mh), 2, th["ink"])

        # Top floating bar: Camera presets + Auto-Spin + Hint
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
                self.yaw_t = pyaw
                self.pitch_t = ppitch
                self._frame_camera_for_selection()
                self.dist_t *= pdist_k
                self.yaw_t, self.pitch_t = pyaw, ppitch
                click = False
            px_c += pw + 5
        # Auto-spin toggle pill top-right of viewport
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

        # Active asset headline badge (top-left under presets)
        head_txt = _car_label(self.selected_car) if self.mode == "car" else _ped_label(self.selected_hero if self.mode == "hero" else self.selected_npc)
        hw_b = min(mw - 24, font.measure_text(head_txt, 22, CD) + 22)
        rl.draw_rectangle_rounded(rl.Rectangle(mx + 10, my + 42, hw_b, 30), 0.22, 4, rl.Color(12, 10, 20, 175))
        font.draw_text(font.fit(head_txt, 22, hw_b - 16, CD), mx + 18, my + 45, 22, rl.WHITE, bold=CD)

        # Bottom-left compact small-text Technical Telemetry Card + controls micro-hint
        tl_h = 18 + len(self._tech_lines) * 16 + 18
        ty_card = my + mh - tl_h - 10
        tw_card = mw - 20
        rl.draw_rectangle_rounded(rl.Rectangle(mx + 10, ty_card, tw_card, tl_h), 0.14, 4, rl.Color(10, 12, 20, 195))
        rl.draw_rectangle_rounded_lines_ex(rl.Rectangle(mx + 10, ty_card, tw_card, tl_h), 0.14, 4, 1.0, rl.Color(255, 255, 255, 55))
        font.draw_text("ТЕХНИЧКИ ПОДАТОЦИ", mx + 18, ty_card + 5, 12, rl.Color(128, 226, 255, 240), bold=CD)
        hint_cam = "Лев клик: ротација · Десен/Shift: помести · Тркалце: зум · Двоен клик/R: ресет"
        hw_c = font.measure_text(hint_cam, 12, CD)
        if hw_c < tw_card - 160:
            font.draw_text(hint_cam, mx + 10 + tw_card - hw_c - 10, ty_card + 5, 12, rl.Color(185, 190, 205, 210), bold=CD)
        cy_t = ty_card + 22
        for line in self._tech_lines:
            font.draw_text(font.fit(line, 13, tw_card - 20, CD), mx + 18, cy_t, 13, rl.Color(228, 232, 240, 235), bold=CD)
            cy_t += 16

        # ================== DRAW RIGHT INSPECTOR PANEL ==================
        ix, iy, iw, ih = right_r
        rl.draw_rectangle(ix, iy, iw, ih, th["p2"])
        rl.draw_rectangle_lines_ex(rl.Rectangle(ix, iy, iw, ih), 2, th["ink"])

        # Scrollable inspector content
        content_h = 690 if self.mode == "car" else 560
        max_isc = max(0.0, content_h - (ih - 12))
        if self._hit(right_r, m) and wheel and self._active_slider is None:
            self.insp_scroll = max(0.0, min(max_isc, self.insp_scroll - wheel * 64.0))
        self.insp_scroll = max(0.0, min(max_isc, self.insp_scroll))

        rl.begin_scissor_mode(ix + 2, iy + 2, iw - 4, ih - 4)
        cx0 = ix + 12
        cw0 = iw - 28
        y = int(iy + 10 - self.insp_scroll)

        def section(title):
            nonlocal y
            font.draw_text(title.upper(), cx0, y, 15, th["a1"], bold=CD)
            rl.draw_line(cx0, y + 18, cx0 + cw0, y + 18, th["ink"])
            y += 24

        def do_slider(sid, label, val_txt, frac, on_set):
            nonlocal y, click
            sr_ = (cx0, y, cw0, 34)
            hov = self._hit(sr_, m) and self._hit(right_r, m)
            if click and hov:
                self._active_slider = sid
                click = False
            if self._active_slider == sid and down:
                nf = max(0.0, min(1.0, (m.x - cx0) / max(1.0, float(cw0))))
                on_set(nf)
            self._draw_slider(th, sr_, label, val_txt, frac, self._active_slider == sid)
            y += 40

        if self.mode == "car":
            # ---- Detail Quality: Max / Ultra / High / Medium
            section("Квалитет на модел")
            bw4 = (cw0 - 12) // 4
            for idx, (_lv, lbl) in enumerate(_CAR_LEVELS):
                br = (cx0 + idx * (bw4 + 4), y, bw4, 28)
                hov = self._hit(br, m) and self._hit(right_r, m)
                self._draw_pill(th, br, lbl, self.car_level == idx, hov, sz=15)
                if click and hov:
                    self.car_level = idx
                    if aud:
                        aud.play("tick", 0.45, 1.06)
                    click = False
            y += 38

            # ---- Paint Studio (30 materials x 20 colors = 600!)
            section("Боја и материјал (30 × 20)")
            spec = carpaint.MATERIALS[self.mat_id]
            fam_lbl, fam_col = _FAMILY_MK.get(spec.family, (spec.family.upper(), (200, 200, 200)))
            # Prev / Material Name / Next
            arw = 28
            prev_r = (cx0, y, arw, 28)
            next_r = (cx0 + cw0 - arw, y, arw, 28)
            self._draw_pill(th, prev_r, "<", False, self._hit(prev_r, m), sz=16)
            self._draw_pill(th, next_r, ">", False, self._hit(next_r, m), sz=16)
            if click and self._hit(prev_r, m):
                self.mat_id = (self.mat_id - 1) % carpaint.N_MATERIALS
                self.use_fixed = False
                click = False
            if click and self._hit(next_r, m):
                self.mat_id = (self.mat_id + 1) % carpaint.N_MATERIALS
                self.use_fixed = False
                click = False
            mid_box = (cx0 + arw + 4, y, cw0 - arw * 2 - 8, 28)
            rl.draw_rectangle_rounded(rl.Rectangle(*mid_box), 0.2, 4, th["paper"])
            rl.draw_rectangle_rounded_lines_ex(rl.Rectangle(*mid_box), 0.2, 4, 1.0, th["ink"])
            m_txt = f"#{self.mat_id + 1:02d} {spec.name}"
            font.draw_text(font.fit(m_txt, 14, mid_box[2] - 10, CD), mid_box[0] + 6, mid_box[1] + 6, 14, th["fg"], bold=CD)
            y += 32
            # Family badge + 20-color swatch grid (10 columns x 2 rows)
            fb_w = font.measure_text(fam_lbl, 12, CD) + 14
            rl.draw_rectangle_rounded(rl.Rectangle(cx0, y, fb_w, 19), 0.3, 4, rl.Color(*fam_col, 255))
            font.draw_text(fam_lbl, cx0 + 7, y + 3, 12, rl.Color(14, 16, 24, 255), bold=CD)
            font.draw_text(f"Варијација {self.var_id + 1}/20", cx0 + fb_w + 10, y + 3, 13, th["mu"], bold=CD)
            y += 24
            pal = carpaint.PALETTES[self.mat_id]
            cols_g = 10
            sw_sz = max(18, (cw0 - (cols_g - 1) * 4) // cols_g)
            for vi, rgb in enumerate(pal):
                gx = cx0 + (vi % cols_g) * (sw_sz + 4)
                gy = y + (vi // cols_g) * (sw_sz + 4)
                sr_sw = (gx, gy, sw_sz, sw_sz)
                on_sw = (not self.use_fixed) and (vi == self.var_id)
                rl.draw_rectangle_rounded(rl.Rectangle(*sr_sw), 0.22, 4, rl.Color(rgb[0], rgb[1], rgb[2], 255))
                rl.draw_rectangle_rounded_lines_ex(rl.Rectangle(*sr_sw), 0.22, 4, 2.5 if on_sw else 1.0,
                                                   rl.WHITE if on_sw else th["ink"])
                if click and self._hit(sr_sw, m) and self._hit(right_r, m):
                    self.var_id = vi
                    self.use_fixed = False
                    click = False
            y += 2 * (sw_sz + 4) + 6

            # Paint style toggles: Двобоен | Ленти | Фабричка | Микс
            bw4 = (cw0 - 12) // 4
            p_btns = (
                ("Двобоен", self.two_tone, "two"),
                ("Ленти", self.stripes, "str"),
                ("Фабричка", self.use_fixed, "fix"),
                ("Микс!", False, "rnd"),
            )
            for idx, (lbl, act, tag) in enumerate(p_btns):
                br = (cx0 + idx * (bw4 + 4), y, bw4, 26)
                hov = self._hit(br, m) and self._hit(right_r, m)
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
                        self.var_id = random.randrange(carpaint.N_VARIATIONS)
                        self.two_tone = random.random() < 0.25
                        self.stripes = random.random() < 0.20
                        self.use_fixed = False
                    click = False
            y += 36

            # ---- Lights Board
            section("Светла и сигнализација")
            bw3 = (cw0 - 8) // 3
            for idx, lbl in enumerate(_HEADLIGHT_NAMES):
                br = (cx0 + idx * (bw3 + 4), y, bw3, 26)
                hov = self._hit(br, m) and self._hit(right_r, m)
                self._draw_pill(th, br, f"Фарови: {lbl}" if idx == 0 else lbl, self.headlights == idx, hov, sz=13)
                if click and hov:
                    self.headlights = idx
                    click = False
            y += 31
            bw4 = (cw0 - 12) // 4
            for idx, lbl in enumerate(_BLINK_NAMES):
                br = (cx0 + idx * (bw4 + 4), y, bw4, 25)
                hov = self._hit(br, m) and self._hit(right_r, m)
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
                hov = self._hit(br, m) and self._hit(right_r, m)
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
            bw3 = (cw0 - 8) // 3
            door_lbl = ("Врата: Отв." if self.door_open else "Врата: Зат.") if self._has_door else "Нема врата"
            m_togs = (
                (door_lbl, self.door_open and self._has_door, "door"),
                ("Тркала" if V.STYLE[self.selected_car] != "heli" else "Елиса",
                 self.rotor_spin if V.STYLE[self.selected_car] == "heli" else self.wheel_spin, "spin"),
                ("Оштетување", self.dents_on, "dent"),
            )
            for idx, (lbl, act, tag) in enumerate(m_togs):
                br = (cx0 + idx * (bw3 + 4), y, bw3, 26)
                hov = self._hit(br, m) and self._hit(right_r, m)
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
            # ---- Character Detail Tier: 1 / 2 / 3
            section("Детал на ликот")
            bw3 = (cw0 - 8) // 3
            for idx, (tv, lbl) in enumerate(_PED_TIERS):
                br = (cx0 + idx * (bw3 + 4), y, bw3, 28)
                hov = self._hit(br, m) and self._hit(right_r, m)
                self._draw_pill(th, br, lbl, self.ped_tier == tv, hov, sz=15)
                if click and hov:
                    self.ped_tier = tv
                    click = False
            y += 38

            # ---- Poses & Animations
            section("Поза и анимација")
            bw2 = (cw0 - 6) // 2
            for idx, (_pid, plbl, _fr, _wp, _um) in enumerate(_PED_POSES):
                px_ = cx0 + (idx % 2) * (bw2 + 6)
                py_ = y + (idx // 2) * 28
                br = (px_, py_, bw2, 24)
                hov = self._hit(br, m) and self._hit(right_r, m)
                self._draw_pill(th, br, plbl, self.pose_idx == idx, hov, sz=13)
                if click and hov:
                    self.pose_idx = idx
                    self.anim_t = 0.0
                    click = False
            y += ((len(_PED_POSES) + 1) // 2) * 28 + 8

            play_r = (cx0, y, cw0, 26)
            hov_pl = self._hit(play_r, m) and self._hit(right_r, m)
            self._draw_pill(th, play_r, "Анимација: ПУШТЕНА (Space)" if self.anim_play else "Анимација: ПАУЗА (Space)",
                            self.anim_play, hov_pl, sz=14)
            if click and hov_pl:
                self.anim_play = not self.anim_play
                click = False
            y += 34
            do_slider("aspeed", "Брзина на анимација", f"{self.anim_speed:.1f}x", (self.anim_speed - 0.2) / 2.3,
                      lambda f: setattr(self, "anim_speed", 0.2 + f * 2.3))

            # ---- Appearance (Tone & Skin)
            section("Изглед")
            bw3 = (cw0 - 8) // 3
            for ti in range(3):
                br = (cx0 + ti * (bw3 + 4), y, bw3, 25)
                hov = self._hit(br, m) and self._hit(right_r, m)
                self._draw_pill(th, br, f"Облека {ti + 1}", self.ped_tone == ti, hov, sz=13)
                if click and hov:
                    self.ped_tone = ti
                    click = False
            y += 30
            bw4 = (cw0 - 12) // 4
            for si in range(4):
                br = (cx0 + si * (bw4 + 4), y, bw4, 25)
                hov = self._hit(br, m) and self._hit(right_r, m)
                self._draw_pill(th, br, f"Тен {si + 1}", self.ped_skin == si, hov, sz=13)
                if click and hov:
                    self.ped_skin = si
                    click = False
            y += 34

        # ---- Shared Environment: Day/Night + Rain + Floor
        section("Ден / Ноќ и амбиент")
        bw4 = (cw0 - 12) // 4
        for idx, (tlbl, thour) in enumerate(_TIME_PRESETS):
            br = (cx0 + idx * (bw4 + 4), y, bw4, 25)
            hov = self._hit(br, m) and self._hit(right_r, m)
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
            hov = self._hit(br, m) and self._hit(right_r, m)
            self._draw_pill(th, br, flbl, self.floor_mode == idx, hov, sz=13)
            if click and hov:
                self.floor_mode = idx
                click = False
        rl.end_scissor_mode()

        if max_isc > 0:
            sbh = max(24, int((ih - 12) * (ih - 12) / content_h))
            sby = iy + 6 + int((ih - 12 - sbh) * self.insp_scroll / max_isc)
            rl.draw_rectangle(ix + iw - 6, sby, 4, sbh, th["a1"])

        return self.typing_search
