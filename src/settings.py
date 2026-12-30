"""User settings, saved to settings.json next to run.bat."""
from texts import TXT
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(ROOT, "settings.json")

RESOLUTIONS = sorted({(w, h) for w, h in [
    (1280, 720), (1366, 768), (1600, 900), (1920, 1080), (2560, 1440), (3840, 2160), (960, 540),          # 16:9
    (1280, 800), (1440, 900), (1680, 1050), (1920, 1200), (2560, 1600),                                   # 16:10
    (1024, 768), (1280, 960), (1600, 1200),                                                               # 4:3
    (2560, 1080), (3440, 1440),                                                                           # 21:9
    (1280, 1024)]})                                                                                       # 5:4, sorted by width then height


def res_label(w, h):
    from math import gcd
    g = gcd(w, h)
    a, b = w // g, h // g
    a, b = {(8, 5): (16, 10), (64, 27): (21, 9), (43, 18): (21, 9), (683, 384): (16, 9), (85, 48): (16, 9)}.get((a, b), (a, b))
    return f"{w} x {h}  ({a}:{b})"


SCALE = ["Блиски соседи (остри пиксели)", "Мазно (билинеарно)"]
AA = ["Исклучено", "MSAA 4x", "FXAA", "MSAA 4x + FXAA"]
DETAIL = [TXT("settings.0001"), TXT("settings.0002"), TXT("settings.0003")]
CHARACTER_DETAIL = [TXT("settings.0016"), TXT("settings.0017"), TXT("settings.0018")]
MATERIAL_PACKS = [TXT("settings.0019"), TXT("settings.0020"), TXT("settings.0021")]
TIME_SPEEDS = [0.0, 0.25, 0.5, 1.0, 2.0, 4.0, 8.0, 16.0]
DENSITY = [0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0]
MAP_SOURCES = [TXT("settings.0004"), TXT("settings.0005"), TXT("settings.0006")]
MAP_SOURCE_IDS = ["auto", "geofabrik", "overpass"]
SPEECH_SPEEDS = [1.0, 1.15, 1.3, 1.5, 1.75]
SPEECH_FREQ = [0.1, 0.25, 0.5, 1.0, 1.5, 2.0]
AGGRO = [TXT("settings.0007"), TXT("settings.0008"), TXT("settings.0009"), TXT("settings.0010")]
LANGUAGE = [TXT("settings.0011"), TXT("settings.0012"), TXT("settings.0013")]
VOICES = [TXT("settings.0014"), TXT("settings.0015")]

RENDER_VIEWS = ["Сцена", "Длабочина", "Нормали", "Движење", "Индиректна светлина", "Атмосфера", "Претходна длабочина", "Атлас на сенки"]
SESSION_ONLY = ("render_view", "debug_chase", "debug_nolaw", "voice_mic_i", "voice_output_i", "wanted_on", "debug_stars")

WANTED_PICK = ["Нема", "1 ѕвезда", "2 ѕвезди", "3 ѕвезди", "4 ѕвезди", "5 ѕвезди", "6 ѕвезди"]

MOUSE_MODE = ["Следење", "Управување", "Слободно гледање"]
WALK_CROSSHAIRS = ["Исклучен", "Точка", "Круг", "Крст", "Агли"]
WEATHER = ["Исклучено (ведро)", "Автоматски циклус", "Секогаш дожд"]
CAR_QUALITY = ["Стандарден", "Ултра"]
BUILDING_QUALITY = ["Стандардни", "Ултра"]

PIGEON = {                                     # the pigeon's sliders in the debug tab: default, lowest, highest
    "pigeon_tilt": (-24.0, -60.0, 20.0),
    "pigeon_tilt_air": (0.45, 0.0, 1.0),
    "pigeon_fov": (1.0, 0.6, 1.4),
    "pigeon_res": (1.0, 0.5, 2.0),
    "pigeon_spread": (0.5, 0.0, 1.0),
    "pigeon_eye": (0.0, -4.0, 10.0),
    "pigeon_eye_x": (0.0, -5.0, 6.0),
    "pigeon_sway": (1.0, 0.0, 2.0),
    "pigeon_roll": (1.0, 0.0, 3.0),
    "pigeon_edge": (1.0, 0.0, 2.0),
    "pigeon_color": (1.0, 0.0, 2.0),
    "pigeon_light": (1.0, 0.5, 1.6),
    "pigeon_lod": (0.7, 0.4, 1.2),
    "pigeon_sharp": (0.5, 0.0, 1.0),
    "pigeon_feet": (10.4, 0.0, 30.0),
    "pigeon_legs": (0.32, 0.0, 2.0),
    "pigeon_beak": (1.0, 0.0, 1.4),
    "pigeon_beak_y": (0.67, 0.1, 0.8),
    "pigeon_snap": (1.0, 0.0, 2.5),
    "pigeon_fidget": (1.0, 0.0, 3.0),
    "pigeon_blink": (1.0, 0.0, 3.0),
    "pigeon_voice": (1.0, 0.0, 2.0),
    "pigeon_wind": (1.0, 0.0, 2.0),
}
DEFAULTS = {
    "walk_crosshair": 1,
    "map_layers": "", "map_hidden": "",
    "adrenaline": True, "health_prism": True,
    "resolution": RESOLUTIONS.index((1600, 900)), "aa": 1, "scale": 1, "fullscreen": False, "detail": 2, "character_detail": 2,
    "material_pack": 0, "show_fps": True, "gpu_mode": 0, "hdr_adapt": False, "reconstruct": False, "render_view": 0,
    "vol_master": 0.8, "vol_sfx": 1.0, "vol_engine": 0.8, "vol_traffic": 0.5, "vol_ambient": 0.8, "vol_speech": 1.0, "vol_radio": 0.7, "vol_chase": 0.55,
    "lik": 0, "hour": 17.0, "time_speed": 3, "traffic": 3, "peds": 3,
    "ambulance": True, "fire": True, "voice": 1, "speech_speed": 2, "speech_freq": 3, "voice_colour": True, "aggro": 1, "lang": 1, "osm_source": 0, "smog": True, "smog_level": 1.0, "pollution": 1.0, "weather": 1, "car_quality": 1, "building_quality": 1, "car_gloss": True, "wet_glints": True, "car_gloss_k": 1.0, "car_wear_k": 0.2, "dof": False, "dof_k": 1.0, "dof_g": 0.4, "haze_k": 1.0, "haze_g": 1.0, "ambient_k": 1.0,
    "lane_assist": True, "lane_assist_str": 2, "road_crews": True, "zoom_walk": 1.0, "zoom_car": 1.0, "cockpit_zoom": 1.0, "shake": 1.0, "labels": True, "debug_chase": False, "debug": True, "debug_nolaw": False, "wanted_on": True, "debug_stars": 0, "mouse_sens": 1.0, "steer_sens": 1.0, "mouse_mode": 0, "theme": 5, "hud_style": 0, "photogram_bg": False,
    "voice_on": True, "voice_mic": "", "voice_mic_i": 0, "voice_output": "", "voice_output_i": 0, "voice_mode": 0, "voice_ptt": 0, "voice_gain": 1.0, "voice_vol": 1.0, "voice_vad": 0.02, "voice_quality": 0, "faces_on": True, "faces_size": 1, "faces_mesh": True, "player_paint": {},
    **{k: v[0] for k, v in PIGEON.items()},
}


class Settings(dict):
    def __init__(self):
        super().__init__(DEFAULTS)
        try:
            with open(PATH, "r", encoding="utf-8") as f:
                saved = json.load(f)
                for k, v in saved.items():
                    if k in DEFAULTS and k not in SESSION_ONLY and type(v) is type(DEFAULTS[k]):
                        self[k] = v
                if "material_pack" not in saved and saved.get("generated_textures") is True:
                    self["material_pack"] = 1
        except Exception:  # noqa: BLE001 - first run or unreadable file: defaults
            pass
        for key, choices in (("resolution", RESOLUTIONS), ("time_speed", TIME_SPEEDS), ("traffic", DENSITY),
                             ("peds", DENSITY), ("detail", DETAIL), ("aa", AA), ("scale", SCALE),
                             ("voice", VOICES), ("aggro", AGGRO), ("lang", LANGUAGE), ("osm_source", MAP_SOURCES),
                             ("walk_crosshair", WALK_CROSSHAIRS)):
            if not 0 <= self[key] < len(choices):
                self[key] = DEFAULTS[key]
        self["character_detail"] = max(0, min(len(CHARACTER_DETAIL) - 1, self["character_detail"]))
        self["material_pack"] = max(0, min(len(MATERIAL_PACKS) - 1, self["material_pack"]))
        self["weather"] = max(0, min(len(WEATHER) - 1, self["weather"]))
        self["car_wear_k"] = max(0.0, min(1.0, float(self["car_wear_k"])))
        self["haze_k"] = max(0.0, min(3.0, float(self["haze_k"])))
        self["haze_g"] = max(0.2, min(3.0, float(self["haze_g"])))
        self["ambient_k"] = max(0.0, min(3.0, float(self["ambient_k"])))
        self["hud_style"] = max(0, min(9, int(self["hud_style"])))
        self["cockpit_zoom"] = max(0.5, min(2.0, float(self["cockpit_zoom"])))
        for key, (_, lo, hi) in PIGEON.items():
            self[key] = max(lo, min(hi, float(self[key])))
        self["mouse_mode"] = max(0, min(len(MOUSE_MODE) - 1, int(self["mouse_mode"])))
        if self.get("player_paint"):
            try:
                import carpaint
                carpaint.set_player_paint(self["player_paint"])
            except Exception:  # noqa: BLE001
                pass

    def save(self):
        try:
            with open(PATH + ".tmp", "w", encoding="utf-8") as f:
                json.dump({k: v for k, v in self.items() if k not in SESSION_ONLY and not k.startswith("_")}, f, indent=1)
            os.replace(PATH + ".tmp", PATH)
        except Exception:  # noqa: BLE001
            pass

    @property
    def time_mult(self):
        return 0.5 * TIME_SPEEDS[self["time_speed"]]

    @property
    def traffic_mult(self):
        return DENSITY[self["traffic"]]

    @property
    def ped_mult(self):
        return DENSITY[self["peds"]]
