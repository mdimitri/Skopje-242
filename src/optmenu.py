"""Skopje 242 Settings & Pause Menu (v3 — rebuilt from scratch).

Features:
- Critically damped spring physics (Game Programming Gems 4) for gliding row
  highlight, sidebar indicator, toggle thumbs, slider fills, and entrance.
- Inertial mouse-wheel scrolling with elastic rubber-band bounds.
- Fuzzy subsequence search with automatic Latin->Cyrillic phonetic mapping so
  players can search regardless of keyboard layout (e.g. 'smog', 'zvuk', 'fps').
- Live interactive 3D/2D Game Stage (optstage.Stage) in the right pane showing
  the real 3D Skopje vehicle, 3D animated hero, sky/smog/exhaust/DOF/lane-assist,
  24h rush-hour graph, 7-band live audio mixer + bus-targeted sound previews,
  display/AA loupe, and hero dossier.
- Game-linked inline row controls (day/night gradient clock bar, VU-meter audio
  sliders, clickable wanted stars, heat-graded aggro bar, theme color swatches).
- Full Keyboard, Mouse, and Gamepad support with dynamic input-aware hints.
"""
import math
import random
import sys
import time

import pyray as rl

import font
import optstage
import poster
import settings as S
from texts import TXT

CD = "cond"
RESET = "Врати стандардно"
RESET_SURE = "Сигурно? Притисни пак"
SEARCH = "Пребарај (Ctrl+F или /)"
NOTHING = "Нема таква поставка"
HINTS_KB = "Стрелки: избор и промена   Tab/Q/E: категорија   R: врати стандардно   Ctrl+F: пребарај   Esc: затвори"
HINTS_PAD = "D-Pad: избор и промена   LB/RB: категорија   A: потврди   B: затвори"

NOTES = {key: lines for key, *lines in
         (row.split("|") for row in (TXT("optmenu.0001") + "\n" + TXT("optmenu.0002")).splitlines())}

# Keys that require a game restart to take effect
_RESTART_KEYS = frozenset({"aa", "gpu_mode"})
_SESSION_KEYS = frozenset(S.SESSION_ONLY)

# Live audio preview mapping: setting key -> (sound_name, bus, pitch)
_AUDIO_PREVIEW = {
    "vol_master": ("chime", "sfx", 1.0),
    "vol_sfx": ("cash", "sfx", 1.05),
    "vol_engine": ("exhaust_pop", "engine", 1.0),
    "vol_traffic": ("horn_small", "traffic", 1.0),
    "vol_ambient": ("splash", "ambient", 0.9),
    "vol_speech": ("pick", "speech", 1.05),
    "vol_radio": ("chime", "sfx", 1.18),
    "voice": ("pick", "speech", 1.0),
    "speech_speed": ("tick", "speech", 1.15),
}

# Latin -> Macedonian Cyrillic phonetic transliteration for layout-agnostic search
_LAT_DIGRAPHS = (
    ("dzh", "џ"), ("lj", "љ"), ("nj", "њ"), ("zh", "ж"), ("ch", "ч"),
    ("sh", "ш"), ("kj", "ќ"), ("gj", "ѓ"), ("dj", "ѓ"), ("dz", "ѕ"), ("ts", "ц"),
)
_LAT_CHARS = str.maketrans({
    "a": "а", "b": "б", "v": "в", "g": "г", "d": "д", "e": "е", "z": "з",
    "i": "и", "j": "ј", "k": "к", "l": "л", "m": "м", "n": "н", "o": "о",
    "p": "п", "r": "р", "s": "с", "t": "т", "u": "у", "f": "ф", "h": "х",
    "c": "ц", "w": "в", "y": "ј", "q": "к", "x": "кс",
})


def _lat_to_cyr(s):
    out = s.lower()
    for lat, cyr in _LAT_DIGRAPHS:
        out = out.replace(lat, cyr)
    return out.translate(_LAT_CHARS)


def _subseq_score(q, text):
    """Score query `q` against `text` (0 = no match, higher = better match)."""
    if not q or not text:
        return 0
    if q in text:
        idx = text.find(q)
        bonus = 60 if idx == 0 or text[idx - 1] in " -·(/" else 35
        return 100 + bonus - min(30, idx)
    qi, streak, score, first_idx = 0, 0, 0, -1
    qn = len(q)
    for ti, ch in enumerate(text):
        if ch == q[qi]:
            if first_idx < 0:
                first_idx = ti
            streak += 1
            score += 10 + streak * 6
            if ti == 0 or text[ti - 1] in " -·(/":
                score += 14
            qi += 1
            if qi == qn:
                return max(1, score - (ti - first_idx - qn))
        else:
            streak = 0
    return 0


def fuzzy_score(query, label, note="", extra=""):
    """Layout-agnostic fuzzy scorer (matches both raw query and Latin->Cyrillic)."""
    q_raw = query.strip().lower()
    if not q_raw:
        return 1
    q_cyr = _lat_to_cyr(q_raw)
    queries = (q_raw,) if q_cyr == q_raw else (q_raw, q_cyr)
    best = 0
    l_low = label.lower()
    n_low = (note or "").lower()
    e_low = (extra or "").lower()
    for q in queries:
        s1 = _subseq_score(q, l_low) * 3
        s2 = _subseq_score(q, n_low)
        s3 = _subseq_score(q, e_low)
        best = max(best, s1, s2, s3)
    return best


def _default(r):
    return S.DEFAULTS.get(r.key, 1.0 if r.key.startswith("_vp") else 0)


def _same(a, b):
    return abs(float(a) - float(b)) < 1e-6 if isinstance(a, float) or isinstance(b, float) else a == b


def _clamp(cfg, r):
    try:
        if r.kind == "choice":
            cfg[r.key] = max(0, min(len(r.options) - 1, int(cfg[r.key])))
        elif r.kind == "slider":
            cfg[r.key] = max(r.lo, min(r.hi, float(cfg[r.key])))
    except (KeyError, TypeError, ValueError):
        cfg[r.key] = _default(r)


def _text(r, v):
    if r.kind == "choice":
        return str(r.options[max(0, min(len(r.options) - 1, int(v)))])
    if r.kind == "toggle":
        return TXT("menu.0060") if v else TXT("menu.0061")
    return r.fmt(v)


def _is_opt(r):
    return r.kind in ("choice", "toggle", "slider")


def _preview_audio(aud, key, last_t):
    """Play a throttled live preview sound on the matching audio bus."""
    if aud is None or key not in _AUDIO_PREVIEW:
        return last_t
    now = time.perf_counter()
    if now - last_t < 0.16:
        return last_t
    name, bus, pitch = _AUDIO_PREVIEW[key]
    try:
        aud.play(name, 0.72, pitch, bus=bus)
    except Exception:  # noqa: BLE001
        pass
    return now


def _draw_row_control(M, th, r, v, vx, y, bw, rh, on, anim_f, m):
    """Draw game-linked custom controls for each setting row."""
    key = r.key
    if r.kind == "toggle":
        # Slanted comic toggle switch with animated thumb
        tw, th_h = 152, 34
        ty = y + (rh - th_h) // 2
        f = max(0.0, min(1.0, anim_f))
        M._skew(vx + 3, ty + 3, tw, th_h, -7, th["shadow"])
        bg = th["a1"] if v else th["p2"]
        M._skew(vx, ty, tw, th_h, -7, bg)
        # Animated thumb pill
        kx = int(vx + 6 + f * (tw - 42))
        M._skew(kx, ty + 4, 30, th_h - 8, -5, M.WHITE if v else th["a2"])
        lab = TXT("menu.0060") if v else TXT("menu.0061")
        tx = vx + (12 if v else 44)
        font.draw_text(lab, tx, ty + 4, 24, M.WHITE if v else th["mu"], bold=CD)
        return

    if key == "debug_stars":
        # 6 clickable Skopje wanted stars directly on the row!
        stars = int(v)
        for si in range(6):
            sx = vx + 16 + si * 32
            sy = y + rh // 2
            lit = si < stars
            col = rl.Color(255, 212, 46, 255) if lit else th["p2"]
            rl.draw_poly(rl.Vector2(sx, sy), 5, 12.0, -90.0, col)
            rl.draw_poly_lines(rl.Vector2(sx, sy), 5, 12.0, -90.0, th["ink"])
        font.draw_text(_text(r, v), vx + 214, y + 8, 24, th["a1"] if on else th["fg"], bold=CD)
        return

    if r.kind == "choice" and not r.bar:
        # Inline palette swatch for theme selector
        tx_off = vx
        if key == "theme" and 0 <= int(v) < len(M.THEMES):
            td = M.THEMES[int(v)]
            rl.draw_rectangle(vx, y + 11, 16, 24, td[1])
            rl.draw_rectangle(vx + 16, y + 11, 14, 24, td[3])
            rl.draw_rectangle(vx + 30, y + 11, 14, 24, td[4])
            rl.draw_rectangle_lines_ex(rl.Rectangle(vx, y + 11, 44, 24), 2, th["ink"])
            tx_off = vx + 54
        txt = f"<  {_text(r, v)}  >" if on else _text(r, v)
        font.draw_text(font.fit(txt, 26, bw + 120, CD), tx_off, y + 9, 26, th["a1"] if on else th["fg"], bold=CD)
        return

    # Slider or bar-choice: custom themed tracks!
    f = max(0.0, min(1.0, anim_f))
    sy = y + rh // 2 - 8
    sh = 16
    rl.draw_rectangle(vx, sy, bw, sh, th["ink"])

    if key == "hour":
        # Day / Sunset / Night gradient track!
        q = bw // 4
        rl.draw_rectangle_gradient_h(vx + 2, sy + 2, q, sh - 4, rl.Color(18, 24, 52, 255), rl.Color(246, 152, 76, 255))
        rl.draw_rectangle_gradient_h(vx + 2 + q, sy + 2, q, sh - 4, rl.Color(246, 152, 76, 255), rl.Color(102, 184, 246, 255))
        rl.draw_rectangle_gradient_h(vx + 2 + q * 2, sy + 2, q, sh - 4, rl.Color(102, 184, 246, 255), rl.Color(246, 128, 68, 255))
        rl.draw_rectangle_gradient_h(vx + 2 + q * 3, sy + 2, bw - 4 - q * 3, sh - 4, rl.Color(246, 128, 68, 255), rl.Color(18, 24, 52, 255))
        kx = int(vx + bw * f)
        is_night = float(v) < 6.0 or float(v) >= 20.0
        rl.draw_circle(kx, sy + sh // 2, 13, rl.Color(232, 238, 255, 255) if is_night else rl.Color(255, 224, 62, 255))
        rl.draw_circle_lines(kx, sy + sh // 2, 13, th["ink"])
    elif key.startswith("vol_") or key.startswith("_vp"):
        # Segmented VU-meter bar (green -> gold -> crimson)
        segs = 14
        sw = max(4, (bw - 6) // segs)
        lit = int(round(f * segs))
        for si in range(segs):
            if si < lit:
                sc = rl.Color(66, 220, 124, 255) if si < 9 else (rl.Color(250, 212, 54, 255) if si < 12 else rl.Color(248, 64, 82, 255))
            else:
                sc = th["p2"]
            rl.draw_rectangle(vx + 3 + si * sw, sy + 3, sw - 2, sh - 6, sc)
        kx = int(vx + bw * f)
        rl.draw_rectangle(kx - 4, sy - 4, 8, sh + 8, th["a2"])
        rl.draw_rectangle_lines_ex(rl.Rectangle(kx - 4, sy - 4, 8, sh + 8), 2, th["ink"])
    elif key == "aggro":
        # 4-tier heat bar
        cols = (rl.Color(74, 214, 128, 255), rl.Color(238, 210, 62, 255),
                rl.Color(246, 134, 44, 255), rl.Color(242, 54, 68, 255))
        n_opt = max(1, len(r.options))
        sw = (bw - 6) // n_opt
        for si in range(n_opt):
            rl.draw_rectangle(vx + 3 + si * sw, sy + 3, sw - 3, sh - 6, cols[min(3, si)] if si <= int(v) else th["p2"])
    elif key in ("smog_level", "pollution"):
        # Amber/smoke hazy bar
        fill_w = int((bw - 6) * f)
        rl.draw_rectangle_gradient_h(vx + 3, sy + 3, max(1, fill_w), sh - 6,
                                     rl.Color(150, 140, 118, 255), rl.Color(218, 174, 92, 255))
        kx = int(vx + bw * f)
        rl.draw_circle(kx, sy + sh // 2, 12, th["a2"])
        rl.draw_circle_lines(kx, sy + sh // 2, 12, th["ink"])
    else:
        # Signature Skopje comic slider with diagonal accent ticks
        fill_w = int((bw - 6) * f)
        rl.draw_rectangle(vx + 3, sy + 3, fill_w, sh - 6, th["a1"])
        for ti in range(0, fill_w, 12):
            rl.draw_rectangle(vx + 3 + ti, sy + 3, 3, sh - 6, th["a2"])
        if r.kind == "choice" and len(r.options) > 1:
            for ti in range(len(r.options)):
                tx_t = vx + int(bw * ti / (len(r.options) - 1))
                rl.draw_rectangle(tx_t - 1, sy + sh, 2, 5, th["mu"])
        kx = int(vx + bw * f)
        rl.draw_circle(kx, sy + sh // 2, 12, th["a2"])
        rl.draw_circle_lines(kx, sy + sh // 2, 12, th["ink"])

    val_s = _text(r, v)
    font.draw_text(val_s, vx + bw + 14, y + 10, 24, (th["hlt"] or th["fg"]) if on else th["fg"], bold=CD)


def loop(M, cfg, apply, in_game, settings_only, draw_bg, aud, save_fn, music, slots, game_ctx=None):
    """-> 'play' | 'quit' | 'chars' | 'mainmenu' | 'load1'..  (compatible with menu.run)."""
    import savegame

    rows_all = M._rows(in_game, slots, settings_only, cfg)
    notes = {r.key: random.choice(([r.note] if r.note else []) + NOTES[r.key])
             for _, r in rows_all if r.key in NOTES}
    for _, r in rows_all:
        if _is_opt(r) and r.key in cfg:
            _clamp(cfg, r)

    cats = [i for i in range(len(M.TABS)) if i or not settings_only]
    cat = getattr(M.run, "tab0", 0)
    cat = cat if cat in cats else cats[0]

    query, typing, only_changed = "", False, False
    sel, drag, dd, dd_scr, just_opened = 0, None, None, 0, False
    flash, flash_t, arm_t = "", 0.0, 0.0
    frames = 0
    last_audio_t = 0.0
    last_t = time.perf_counter()
    using_pad = False

    M._cfg = cfg
    M.set_theme(cfg["theme"])
    rh = 48

    # Critically damped springs & inertial scroll state
    scroll_y = 0.0
    scroll_vel = 0.0
    hl_spring = optstage.Spring(0.0, omega=22.0)
    cat_spring = optstage.Spring(float(cats.index(cat)), omega=18.0)
    enter_spring = optstage.Spring(0.0, omega=12.0)
    val_springs = {}

    stage = optstage.Stage(cfg, game_ctx=game_ctx)

    def _norm_val(r):
        if r.key not in cfg:
            return 0.0
        v = cfg[r.key]
        if r.kind == "toggle":
            return 1.0 if v else 0.0
        if r.kind == "choice":
            return float(v) / max(1, len(r.options) - 1)
        span = (r.hi - r.lo) or 1.0
        return (float(v) - r.lo) / span

    def build():
        if query.strip():
            scored = []
            for t, r in rows_all:
                if t and _is_opt(r):
                    sc = fuzzy_score(query, r.label, r.note, notes.get(r.key, ""))
                    if sc > 0:
                        scored.append((sc, r, t))
            scored.sort(key=lambda x: -x[0])
            return [(r, t) for _, r, t in scored]
        if only_changed:
            return [(r, t) for t, r in rows_all
                    if t and _is_opt(r) and r.key in cfg and not _same(cfg[r.key], _default(r))]
        return [(r, t) for t, r in rows_all if t == cat]

    def first(itms):
        return next((i for i, (r, _) in enumerate(itms) if r.kind != "head"), 0)

    items = build()
    sel = first(items)

    def rebuild(keep=False):
        nonlocal items, sel, scroll_y, scroll_vel, dd, drag
        old = items[sel][0] if keep and items and sel < len(items) else None
        items = build()
        sel = next((i for i, (r, _) in enumerate(items) if r is old), first(items)) if old else first(items)
        scroll_y, scroll_vel, dd, drag = 0.0, 0.0, None, None

    def changed_n(t=None):
        return sum(1 for tt, r in rows_all
                   if (t is None or tt == t) and tt and _is_opt(r) and r.key in cfg and not _same(cfg[r.key], _default(r)))

    def step(r, d):
        if r.kind == "choice":
            cfg[r.key] = (cfg[r.key] + d) % len(r.options) if not r.bar else max(0, min(len(r.options) - 1, cfg[r.key] + d))
        elif r.kind == "toggle":
            cfg[r.key] = not cfg[r.key]
        elif r.kind == "slider":
            span = r.hi - r.lo
            cfg[r.key] = max(r.lo, min(r.hi, cfg[r.key] + d * span * (0.05 if r.key != "hour" else 0.0417)))
        else:
            return False
        return True

    def _finish(code):
        if code != "quit":
            cfg.save()
        return code

    try:
        while True:
            frames += 1
            now_t = time.perf_counter()
            dt = max(0.001, min(0.05, now_t - last_t))
            last_t = now_t

            if rl.window_should_close():
                return "quit"

            enter_spring.step(1.0, dt)
            th = M._th
            W, H = rl.get_screen_width(), rl.get_screen_height()
            m = rl.get_mouse_position()
            click = rl.is_mouse_button_pressed(rl.MOUSE_BUTTON_LEFT)
            wheel = float(rl.get_mouse_wheel_move())
            changed = False
            changed_key = None

            # ---- responsive 3-column studio geometry (generous live 3D showcase)
            pw = min(1760, W - 24)
            x0 = (W - pw) // 2
            sw = 218 if W >= 1180 else 186
            show_stage = W >= 960
            stage_w = min(740, max(400, int(pw * 0.43))) if show_stage else 0
            cx = x0 + sw + 20
            cw = pw - sw - 20 - (stage_w + 20 if show_stage else 0)
            sx = cx + cw + 20
            y0 = 100
            foot_h = 74 if show_stage else 174
            avail = max(160, H - y0 - foot_h)
            vx = cx + int(cw * 0.47)
            bw = max(84, int(cw * 0.27))

            # Right stage rect (top ~70% large high-res live 3D/2D stage, bottom ~30% spec card)
            stage_h = min(int(stage_w * 9 / 16) + 34, int(avail * 0.70)) if show_stage else 0
            stage_rect = (sx, y0, stage_w, stage_h)
            desc_rect = (sx, y0 + stage_h + 12, stage_w, max(120, avail - stage_h - 12)) if show_stage else (cx - 8, H - foot_h + 6, cw, 96)

            # Allow 3D viewport cycler clicks & orbit drag before list click handling
            stage_dragging = show_stage and stage.handle_input(stage_rect, m, dt, aud=aud)
            if stage_dragging:
                click = False

            # ---- search box (Ctrl+F, '/', or click focuses it)
            ctrl = rl.is_key_down(rl.KEY_LEFT_CONTROL) or rl.is_key_down(rl.KEY_RIGHT_CONTROL)
            sbox = (x0 + 10, y0, sw - 20, 40)
            if click:
                typing = sbox[0] <= m.x < sbox[0] + sbox[2] and sbox[1] <= m.y < sbox[1] + sbox[3]
            if (ctrl and rl.is_key_pressed(rl.KEY_F)) or (not typing and rl.is_key_pressed(rl.KEY_SLASH)):
                typing = True
            if typing:
                ch = rl.get_char_pressed()
                q0 = query
                while ch:
                    if ch >= 32 and not (ctrl and ch in (70, 102)) and not (ch == 47 and not query) and len(query) < 28:
                        query += chr(ch)
                    ch = rl.get_char_pressed()
                if rl.is_key_pressed(rl.KEY_BACKSPACE) or rl.is_key_pressed_repeat(rl.KEY_BACKSPACE):
                    query = query[:-1]
                if query != q0:
                    only_changed = False
                    rebuild()
            else:
                while rl.get_char_pressed():
                    pass

            # ---- category sidebar & "Modified Only" filter pill
            shift = rl.is_key_down(rl.KEY_LEFT_SHIFT) or rl.is_key_down(rl.KEY_RIGHT_SHIFT)
            pad = rl.is_gamepad_available(0)
            if pad and any(rl.is_gamepad_button_pressed(0, b) for b in (
                rl.GAMEPAD_BUTTON_LEFT_FACE_UP, rl.GAMEPAD_BUTTON_LEFT_FACE_DOWN,
                rl.GAMEPAD_BUTTON_LEFT_FACE_LEFT, rl.GAMEPAD_BUTTON_LEFT_FACE_RIGHT,
                rl.GAMEPAD_BUTTON_RIGHT_FACE_DOWN, rl.GAMEPAD_BUTTON_RIGHT_FACE_RIGHT,
                rl.GAMEPAD_BUTTON_LEFT_TRIGGER_1, rl.GAMEPAD_BUTTON_RIGHT_TRIGGER_1,
            )):
                using_pad = True
            elif rl.get_key_pressed() or click:
                using_pad = False

            nc = cat
            tot_mod = changed_n()
            mod_y = y0 + 54 + len(cats) * 52 + 10
            mod_rect = (x0 + 10, mod_y, sw - 20, 38)
            if click and tot_mod > 0 and mod_rect[0] <= m.x < mod_rect[0] + mod_rect[2] and mod_rect[1] <= m.y < mod_rect[1] + mod_rect[3]:
                only_changed = not only_changed
                query, typing = "", False
                if aud is not None:
                    aud.play("ui_click", 0.5)
                rebuild()
                continue

            if not query.strip():
                if click:
                    for k, t in enumerate(cats):
                        yk = y0 + 54 + k * 52
                        if x0 + 10 <= m.x < x0 + sw - 8 and yk <= m.y < yk + 46:
                            nc = t
                            only_changed = False
                ci = cats.index(cat)
                if rl.is_key_pressed(rl.KEY_PAGE_DOWN) or (rl.is_key_pressed(rl.KEY_TAB) and not shift) or \
                        (not typing and rl.is_key_pressed(rl.KEY_E)) or (pad and rl.is_gamepad_button_pressed(0, rl.GAMEPAD_BUTTON_RIGHT_TRIGGER_1)):
                    nc = cats[(ci + 1) % len(cats)]
                    only_changed = False
                if rl.is_key_pressed(rl.KEY_PAGE_UP) or (rl.is_key_pressed(rl.KEY_TAB) and shift) or \
                        (not typing and rl.is_key_pressed(rl.KEY_Q)) or (pad and rl.is_gamepad_button_pressed(0, rl.GAMEPAD_BUTTON_LEFT_TRIGGER_1)):
                    nc = cats[(ci - 1) % len(cats)]
                    only_changed = False
            if nc != cat:
                cat = nc
                M.run.tab0 = cat
                if aud is not None:
                    aud.play("tick", 0.55, 0.95 + 0.05 * (cats.index(cat) % 5))
                rebuild()
                continue

            cat_spring.step(float(cats.index(cat)), dt)

            # ---- row layout + inertial scrolling with elastic rubber-banding
            offs, yy = [], 0
            for r, _t in items:
                if r.kind == "head":
                    yy += 10
                offs.append(yy)
                yy += rh
            max_scr = float(max(0, yy - avail))
            if dd is None and cx - 12 <= m.x < cx + cw + 12 and y0 <= m.y < y0 + avail and abs(wheel) > 1e-4:
                scroll_vel -= wheel * rh * 12.0
            scroll_y += scroll_vel * dt
            scroll_vel *= math.exp(-10.5 * dt)
            # Elastic boundary rubber-band spring
            if scroll_y < 0.0:
                scroll_y += (0.0 - scroll_y) * min(1.0, 18.0 * dt)
                scroll_vel *= 0.65
            elif scroll_y > max_scr:
                scroll_y += (max_scr - scroll_y) * min(1.0, 18.0 * dt)
                scroll_vel *= 0.65
            scr = int(round(scroll_y))

            # ---- hover & keyboard/gamepad navigation
            hover = None
            for i, (r, _t) in enumerate(items):
                y = y0 - scr + offs[i]
                if r.kind != "head" and cx - 8 <= m.x <= cx + cw and y <= m.y < y + rh and y0 <= m.y < y0 + avail:
                    hover = i
            if dd is not None:
                hover = None
            if hover is not None and (m.x != getattr(loop, "_mx", -1) or m.y != getattr(loop, "_my", -1) or click):
                sel = hover
            loop._mx, loop._my = m.x, m.y

            def move(d):
                nonlocal sel, scroll_y, scroll_vel
                if not items:
                    return
                sel = (sel + d) % len(items)
                guard_n = 0
                while items[sel][0].kind == "head" and guard_n < len(items):
                    sel = (sel + d) % len(items)
                    guard_n += 1
                # Ensure selected row scrolls smoothly into view
                top_i = float(offs[sel] - (rh + 10 if sel > 0 and items[sel - 1][0].kind == "head" else 0))
                if top_i < scroll_y:
                    scroll_y = max(0.0, top_i)
                    scroll_vel = 0.0
                elif offs[sel] + rh > scroll_y + avail:
                    scroll_y = min(max_scr, float(offs[sel] + rh - avail))
                    scroll_vel = 0.0

            up = rl.is_key_pressed(rl.KEY_UP) or rl.is_key_pressed_repeat(rl.KEY_UP) or (pad and rl.is_gamepad_button_pressed(0, rl.GAMEPAD_BUTTON_LEFT_FACE_UP))
            dn = rl.is_key_pressed(rl.KEY_DOWN) or rl.is_key_pressed_repeat(rl.KEY_DOWN) or (pad and rl.is_gamepad_button_pressed(0, rl.GAMEPAD_BUTTON_LEFT_FACE_DOWN))
            lf = rl.is_key_pressed(rl.KEY_LEFT) or rl.is_key_pressed_repeat(rl.KEY_LEFT) or (pad and rl.is_gamepad_button_pressed(0, rl.GAMEPAD_BUTTON_LEFT_FACE_LEFT))
            rt = rl.is_key_pressed(rl.KEY_RIGHT) or rl.is_key_pressed_repeat(rl.KEY_RIGHT) or (pad and rl.is_gamepad_button_pressed(0, rl.GAMEPAD_BUTTON_LEFT_FACE_RIGHT))

            cur = items[sel][0] if items and sel < len(items) and items[sel][0].kind != "head" else None
            if dd is None:
                if up:
                    move(-1)
                if dn:
                    move(1)
                if (up or dn) and aud is not None:
                    aud.play("ui_click", 0.45)
                if rl.is_key_pressed(rl.KEY_HOME):
                    sel = first(items)
                    scroll_y, scroll_vel = 0.0, 0.0
                cur = items[sel][0] if items and sel < len(items) and items[sel][0].kind != "head" else None
                if cur is not None and _is_opt(cur):
                    if lf:
                        if step(cur, -1):
                            changed, changed_key = True, cur.key
                    if rt:
                        if step(cur, 1):
                            changed, changed_key = True, cur.key

            act = rl.is_key_pressed(rl.KEY_ENTER) or rl.is_key_pressed(rl.KEY_SPACE) or (pad and rl.is_gamepad_button_pressed(0, rl.GAMEPAD_BUTTON_RIGHT_FACE_DOWN))
            if typing and rl.is_key_pressed(rl.KEY_SPACE):
                act = False
            if typing and (rl.is_key_pressed(rl.KEY_ENTER) or rl.is_key_pressed(rl.KEY_DOWN)):
                typing = False
            if aud is not None and act and not typing:
                aud.play("ui_confirm", 0.55)
            clicked = click and hover is not None

            # Per-row reset: R key or click on the 'R' badge
            if cur is not None and _is_opt(cur) and cur.key in cfg and not typing:
                ry_ = y0 - scr + offs[sel]
                mark = click and cx + cw - 38 <= m.x < cx + cw and ry_ <= m.y < ry_ + rh
                if (rl.is_key_pressed(rl.KEY_R) or mark) and not _same(cfg[cur.key], _default(cur)):
                    cfg[cur.key] = _default(cur)
                    changed, changed_key, clicked = True, cur.key, False

            # ---- dropdown for choice rows
            dd_geo = None
            if dd is not None and (dd >= len(items) or items[dd][0].kind != "choice"):
                dd = None
            if dd is not None:
                r = items[dd][0]
                opts, ih = r.options, 38
                vis = min(len(opts), 8)
                ry = y0 - scr + offs[dd]
                ly = ry + rh if ry + rh + vis * ih <= H - 20 else max(8, ry - vis * ih)
                lw = max(bw + 70, max(font.measure_text(str(o), 26, CD) for o in opts) + 46)
                dd_scr = max(0, min(dd_scr - int(wheel), len(opts) - vis))
                dd_geo = (vx, ly, lw, ih, vis, opts, r.key)
                if click and not just_opened:
                    if vx <= m.x < vx + lw and ly <= m.y < ly + vis * ih:
                        cfg[r.key] = dd_scr + int((m.y - ly) // ih)
                        changed, changed_key = True, r.key
                    dd = None
                elif rl.is_key_pressed(rl.KEY_ESCAPE):
                    dd = None
                clicked = False
            just_opened = False

            # ---- direct click on wanted stars row
            if clicked and cur is not None and cur.key == "debug_stars" and vx <= m.x < vx + 6 * 32 + 12:
                pick = int((m.x - vx) // 32) + 1
                cfg["debug_stars"] = 0 if cfg["debug_stars"] == pick else max(0, min(6, pick))
                changed, changed_key, clicked = True, "debug_stars", False

            # ---- slider drag, dropdown open, toggle flip
            slider_like = cur is not None and (cur.kind == "slider" or (cur.kind == "choice" and cur.bar))
            if clicked and slider_like and m.x >= vx - 10:
                drag = sel
            if not rl.is_mouse_button_down(rl.MOUSE_BUTTON_LEFT):
                drag = None
            if drag is not None and drag < len(items):
                rr = items[drag][0]
                f_drag = max(0.0, min(1.0, (m.x - vx) / float(bw)))
                nv = rr.lo + (rr.hi - rr.lo) * f_drag if rr.kind == "slider" else int(round(f_drag * (len(rr.options) - 1)))
                if not _same(cfg[rr.key], nv):
                    cfg[rr.key] = nv
                    changed, changed_key = True, rr.key
            elif clicked and cur is not None and cur.kind == "choice" and not cur.bar:
                dd, just_opened = sel, True
                dd_scr = max(0, min(cfg[cur.key] - 4, len(cur.options) - 8))
            elif (clicked or (act and not typing)) and cur is not None and cur.kind in ("choice", "toggle") and dd is None:
                if step(cur, 1):
                    changed, changed_key = True, cur.key

            # ---- Игра tab actions (play / save / load / mainmenu / quit)
            if (act or clicked) and cur is not None and cur.kind == "action" and not typing:
                k = cur.key
                if k == "play":
                    return _finish("play")
                if k == "quit" and not font.confirm_quit():
                    continue
                if k == "mainmenu":
                    ans = font.confirm_leave()
                    if ans is None:
                        continue
                    if ans == "save" and save_fn is not None:
                        n = next((i for i in range(1, savegame.SLOTS + 1) if savegame.read(i) is None), 1)
                        if not save_fn(n):
                            flash, flash_t = TXT("menu.0057"), time.time()
                            continue
                    return _finish(k)
                if k in ("quit", "chars"):
                    return _finish(k)
                if k.startswith("load"):
                    if savegame.read(int(k[4:])):
                        return _finish(k)
                    flash, flash_t = TXT("menu.0055"), time.time()
                elif k.startswith("save") and save_fn is not None:
                    n = int(k[4:])
                    ok = save_fn(n)
                    flash, flash_t = (TXT("menu.0056") % n) if ok else TXT("menu.0057"), time.time()
                    slots = [savegame.summary(i) for i in range(1, savegame.SLOTS + 1)]
                    rows_all = M._rows(in_game, slots, settings_only, cfg)
                    rebuild(True)

            # ---- footer buttons
            bh = 48
            by = H - 16 - bh
            sl = ("Зачувај и затвори" if in_game else (M.BACK if settings_only else "Играј")).upper()
            bw_s = font.measure_text(sl, 26, CD) + 56
            bx_s = x0 + pw - bw_s
            over_s = bx_s <= m.x < bx_s + bw_s and by <= m.y < by + bh
            rl_t = RESET.upper() if time.time() - arm_t > 3.0 else RESET_SURE.upper()
            bw_r = font.measure_text(RESET_SURE.upper(), 22, CD) + 46
            bx_r = bx_s - bw_r - 18
            over_r = bx_r <= m.x < bx_r + bw_r and by <= m.y < by + bh
            can_reset = cat != 0 or bool(query.strip()) or only_changed

            if click and over_s:
                return _finish("play")
            if click and over_r and can_reset:
                if time.time() - arm_t <= 3.0:
                    for t, r in rows_all:
                        if _is_opt(r) and r.key in cfg and (
                            (not query.strip() and not only_changed and t == cat) or
                            ((query.strip() or only_changed) and (r, t) in items)
                        ):
                            cfg[r.key] = _default(r)
                    changed, arm_t, flash, flash_t = True, 0.0, "Вратено стандардно", time.time()
                    if only_changed:
                        only_changed = False
                        rebuild()
                else:
                    arm_t = time.time()

            if rl.is_key_pressed(rl.KEY_ESCAPE) and dd_geo is None:
                if typing or query or only_changed:
                    typing, query, only_changed = False, "", False
                    rebuild()
                elif (in_game or settings_only) and frames > 1:
                    return _finish("play")
            if pad and rl.is_gamepad_button_pressed(0, rl.GAMEPAD_BUTTON_RIGHT_FACE_RIGHT) and (in_game or settings_only) and frames > 1:
                return _finish("play")

            # ---- apply changes live + trigger game-linked feedback
            if changed:
                M._voice_peer_apply(cfg)
                if M._MIC:
                    cfg["voice_mic"] = M._MIC[cfg["voice_mic_i"] % len(M._MIC)] if cfg["voice_mic_i"] % len(M._MIC) else ""
                M.set_theme(cfg["theme"])
                apply(cfg)
                if changed_key:
                    stage.pulse_audio(changed_key)
                    if changed_key == "shake":
                        stage.trigger_shake()
                    last_audio_t = _preview_audio(aud, changed_key, last_audio_t)
                    if changed_key not in _AUDIO_PREVIEW and aud is not None:
                        aud.play("tick", 0.45, 1.05)

            # ---- step animation springs & update live 3D stage
            if items and sel < len(items):
                target_hl = float(offs[sel])
                if frames == 1:
                    hl_spring.snap(target_hl)
                else:
                    hl_spring.step(target_hl, dt)
            for r, _t in items:
                if _is_opt(r) and r.key in cfg:
                    nv = _norm_val(r)
                    sp = val_springs.get(r.key)
                    if sp is None:
                        sp = optstage.Spring(nv, omega=24.0)
                        val_springs[r.key] = sp
                    else:
                        sp.step(nv, dt)

            cur_key = cur.key if cur is not None else ""
            if show_stage:
                stage.update(cfg, cur_key, cat, dt)

            # ================= DRAW =================
            th = M._th
            rl.begin_drawing()
            if draw_bg:
                draw_bg()
                M._veil(W, H, None if not in_game else 195)
            elif not in_game and M._title() is not None:
                poster.draw_fit(M._title(), 0, 0, W, H, 255, cover=True)
                M._veil(W, H)
            else:
                rl.clear_background(rl.Color(14, 10, 22, 255))

            # Main comic panel with subtle spring entrance slide
            slide_y = int((1.0 - enter_spring.x) * 28.0)
            M._panel(x0 - 18, 6 + slide_y, pw + 36, H - 12)

            # Header: Skopje 242 logo + subtitle
            lx = max(x0 + 10, 96) if music is not None else x0 + 10
            M._logo(lx, 10 + slide_y, 50)
            font.draw_text(TXT("menu.0059").upper(), lx + 6, 62 + slide_y, 18, th["mu"], bold=CD)

            # ---- LEFT SIDEBAR: Search + Categories + Modified filter
            bx_, by_, bw_, bh_ = sbox
            by_ += slide_y
            rl.draw_rectangle(bx_, by_, bw_, bh_, th["p2"])
            rl.draw_rectangle_lines_ex(rl.Rectangle(bx_, by_, bw_, bh_), 3 if typing else 2, th["a1"] if typing else th["ink"])
            shown = query + ("|" if typing and int(time.time() * 2) % 2 == 0 else "") if (query or typing) else SEARCH
            font.draw_text(font.fit(shown, 21, bw_ - 18, CD), bx_ + 9, by_ + 8, 21, th["fg"] if (query or typing) else th["mu"], bold=CD)

            if not query.strip():
                # Gliding spring indicator bar behind active category
                if not only_changed:
                    ind_y = int(y0 + 54 + cat_spring.x * 52) + slide_y
                    rl.draw_rectangle(x0 + 2, ind_y + 4, 6, 38, th["a1"])
                for k, t in enumerate(cats):
                    yk = y0 + 54 + k * 52 + slide_y
                    on_c = (t == cat) and not only_changed
                    if on_c:
                        M._skew(x0 + 14, yk + 4, sw - 22, 44, -7, th["shadow"])
                    M._skew(x0 + 10, yk, sw - 22, 44, -7, (th["tabon"] or th["a2"]) if on_c else th["p2"])
                    name = M.TABS[t].upper()
                    col = (th["ink"] if th["tabon"] is None else th["fg"]) if on_c else (th["hlt"] or th["fg"])
                    fs_c = 27 if font.measure_text(name, 27, CD) <= sw - 82 else 21
                    font.draw_text(name, x0 + 26, yk + 7, fs_c, col, bold=CD)
                    n = changed_n(t) if t else 0
                    if n:
                        rl.draw_circle(x0 + sw - 36, yk + 22, 11, th["a1"])
                        font.draw_text(str(n), x0 + sw - 36 - font.measure_text(str(n), 17, CD) // 2, yk + 12, 17, M.WHITE, bold=CD)
                if tot_mod > 0:
                    mx_, my_, mw_, mh_ = mod_rect
                    my_ += slide_y
                    rl.draw_rectangle(mx_, my_, mw_, mh_, th["a1"] if only_changed else th["p2"])
                    rl.draw_rectangle_lines_ex(rl.Rectangle(mx_, my_, mw_, mh_), 2, th["a1"] if only_changed else th["ink"])
                    mlab = f"ИЗМЕНЕТИ ({tot_mod})"
                    font.draw_text(mlab, mx_ + (mw_ - font.measure_text(mlab, 20, CD)) // 2, my_ + 8, 20,
                                   M.WHITE if only_changed else th["a1"], bold=CD)
            else:
                font.draw_text(f"РЕЗУЛТАТИ: {len(items)}", x0 + 14, y0 + 56 + slide_y, 24, th["a1"], bold=CD)
                font.draw_text("Поддржува и латиница", x0 + 14, y0 + 86 + slide_y, 17, th["mu"], bold=CD)

            # ---- CENTER COLUMN: Settings List
            rl.begin_scissor_mode(cx - 18, y0 + slide_y, cw + 30, avail)
            if (query.strip() or only_changed) and not items:
                font.draw_text(NOTHING, cx + 6, y0 + 12 + slide_y, 28, th["mu"], bold=CD)

            # Smooth spring-gliding highlight bar behind selected row
            if cur is not None:
                hy_g = int(y0 + slide_y - scr + hl_spring.x)
                if hy_g + rh >= y0 + slide_y and hy_g <= y0 + slide_y + avail:
                    M._rowhl(cx, hy_g, cw - 10, rh)

            for i, (r, t) in enumerate(items):
                y = y0 + slide_y - scr + offs[i]
                if y + rh < y0 + slide_y or y > y0 + slide_y + avail:
                    continue
                if r.kind == "head":
                    if r.label:
                        M._head(cx, y + 4, cw, r.label.upper())
                    continue
                on = (i == sel)
                col = (th["hlt"] or th["fg"]) if on else th["fg"]
                if r.kind == "action":
                    big = r.key in ("play", "chars", "quit")
                    font.draw_text(r.label.upper() if big else r.label, cx + 8, y + 7,
                                   33 if big else 28, th["a1"] if (r.key == "play" and not on) else col, bold=CD)
                    continue

                lab = r.label if not (query.strip() or only_changed) else f"{r.label}  ·  {M.TABS[t]}"
                dif = r.key in cfg and not _same(cfg[r.key], _default(r))
                if dif:
                    rl.draw_rectangle(cx - 12, y + 8, 5, rh - 16, th["a1"])
                font.draw_text(font.fit(lab, 27, vx - cx - 18, CD), cx + 6, y + 8, 27, col, bold=CD)
                anim_f = val_springs[r.key].x if r.key in val_springs else _norm_val(r)
                _draw_row_control(M, th, r, cfg[r.key], vx, y, bw, rh, on, anim_f, m)
                if dif:
                    font.draw_text("R", cx + cw - 34, y + 7, 26, th["a1"], bold=CD)
            rl.end_scissor_mode()

            # Scrollbar
            if yy > avail:
                sb_h = max(24, int(avail * avail / yy))
                sb_y = y0 + slide_y + int((avail - sb_h) * max(0.0, min(max_scr, scroll_y)) / max(1.0, max_scr))
                rl.draw_rectangle(cx + cw + 4, y0 + slide_y, 6, avail, th["p2"])
                rl.draw_rectangle(cx + cw + 4, sb_y, 6, sb_h, th["a1"])

            # ---- RIGHT COLUMN: Live 3D/2D Stage + Skopje Description & Spec Card
            if show_stage:
                sr_draw = (stage_rect[0], stage_rect[1] + slide_y, stage_rect[2], stage_rect[3])
                stage.draw(M, th, sr_draw, cfg, cur_key, cat, in_game, slots)

            dx, dy, dw, dh = desc_rect[0], desc_rect[1] + slide_y, desc_rect[2], desc_rect[3]
            rl.draw_rectangle(dx + 5, dy + 5, dw, dh, th["shadow"])
            rl.draw_rectangle(dx, dy, dw, dh, th["p2"])
            rl.draw_rectangle_lines_ex(rl.Rectangle(dx, dy, dw, dh), 3, th["ink"])

            if cur is not None and cur.kind != "action":
                # Impact badge (Веднаш / По рестарт / Оваа сесија)
                if cur.key in _RESTART_KEYS:
                    badge, bcol = "ПО РЕСТАРТ", rl.Color(246, 152, 46, 255)
                elif cur.key in _SESSION_KEYS:
                    badge, bcol = "ОВАА СЕСИЈА", rl.Color(92, 168, 246, 255)
                else:
                    badge, bcol = "ВЕДНАШ", rl.Color(66, 206, 122, 255)
                bw_b = font.measure_text(badge, 15, CD) + 16
                rl.draw_rectangle(dx + dw - bw_b - 10, dy + 10, bw_b, 22, bcol)
                font.draw_text(badge, dx + dw - bw_b - 2, dy + 13, 15, rl.Color(14, 12, 20, 255), bold=CD)

                title_s = cur.label.upper()
                font.draw_text(font.fit(title_s, 24, dw - bw_b - 28, CD), dx + 12, dy + 8, 24, th["a1"], bold=CD)
                note = notes.get(cur.key, cur.note)
                ny = dy + 40
                if note:
                    max_lines = 4 if show_stage else 2
                    for ln in font.wrap(note, 19, dw - 24, CD)[:max_lines]:
                        font.draw_text(ln, dx + 12, ny, 19, th["fg"], bold=CD)
                        ny += 22

                if cur.key == "gpu_mode":
                    import gpu_choice
                    gname = gpu_choice.targets[cfg[cur.key]]
                    font.draw_text(font.fit(f"По рестарт: {gname}  (R = најбрза)", 19, dw - 24, CD),
                                   dx + 12, dy + dh - 50, 19, th["mu"], bold=CD)
                    font.draw_text("Задржи го глувчето тука за Windows упатство", dx + 12, dy + dh - 26, 17, th["a1"], bold=CD)
                    if dx <= m.x < dx + dw and dy <= m.y < dy + dh:
                        policy = "Power saving" if cfg[cur.key] else "High performance"
                        glines = ["Windows -> Settings -> System -> Display -> Graphics -> Add desktop app",
                                  *font.wrap(sys.executable, 19, dw - 24), f"Options -> {policy} -> Save"]
                        top = max(12, dy - 24 * len(glines) - 18)
                        rl.draw_rectangle(dx, top, dw, dy - top, th["paper"])
                        rl.draw_rectangle_lines_ex(rl.Rectangle(dx, top, dw, dy - top), 2, th["a1"])
                        for gi, gline in enumerate(glines):
                            font.draw_text(gline, dx + 10, top + 8 + 24 * gi, 19, th["fg"])
                elif _is_opt(cur) and cur.key in cfg:
                    d_val = _default(cur)
                    same = _same(cfg[cur.key], d_val)
                    rl.draw_line(dx + 12, dy + dh - 56, dx + dw - 12, dy + dh - 56, th["ink"])
                    cur_s = f"Тековно: {_text(cur, cfg[cur.key])}"
                    def_s = "Стандардно: " + _text(cur, d_val) + ("" if same else "   ·   R = врати")
                    font.draw_text(font.fit(cur_s, 18, dw - 24, CD), dx + 12, dy + dh - 48, 18, th["fg"], bold=CD)
                    font.draw_text(font.fit(def_s, 17, dw - 24, CD), dx + 12, dy + dh - 25, 17, th["mu"], bold=CD)
            elif cur is not None and cur.kind == "action":
                font.draw_text(cur.label.upper(), dx + 12, dy + 10, 24, th["a1"], bold=CD)
                hint_a = "Притисни Enter или кликни за да продолжиш."
                font.draw_text(hint_a, dx + 12, dy + 44, 19, th["fg"], bold=CD)

            # ---- Dropdown popup (drawn on top of everything)
            if dd_geo is not None:
                lx_, ly, lw, ih, vis, opts, dkey = dd_geo
                rl.draw_rectangle(lx_ - 3, ly - 3, lw + 6, vis * ih + 6, th["a1"])
                rl.draw_rectangle(lx_, ly, lw, vis * ih, th["paper"])
                for k in range(vis):
                    o_i = dd_scr + k
                    ry_ = ly + k * ih
                    over_ = lx_ <= m.x < lx_ + lw and ry_ <= m.y < ry_ + ih
                    cur_ = o_i == cfg[dkey]
                    if over_ or cur_:
                        rl.draw_rectangle(lx_, ry_, lw, ih, th["a1"] if over_ else th["a2"])
                    font.draw_text(str(opts[o_i]), lx_ + 12, ry_ + 5, 26,
                                   (th["hlt"] or th["fg"]) if (over_ or cur_) else th["fg"], bold=CD)
                if len(opts) > vis:
                    b = max(20, int(vis * ih * vis / len(opts)))
                    rl.draw_rectangle(lx_ + lw - 6, ly + int((vis * ih - b) * dd_scr / (len(opts) - vis)), 5, b, th["a1"])

            # ---- Footer bar: dynamic hints + Reset + Save & Close
            if can_reset:
                M._btn(bx_r, by, bw_r, bh, rl_t if time.time() - arm_t <= 3.0 else RESET.upper(),
                       over_r or time.time() - arm_t <= 3.0, 22)
            M._btn(bx_s, by, bw_s, bh, sl, over_s, 26)
            hints_s = HINTS_PAD if using_pad else HINTS_KB
            font.draw_text(font.fit(hints_s, 19, max(120, bx_r - x0 - 20), CD), x0 + 10, H - 46, 19, th["mu"], bold=CD)

            if flash and time.time() - flash_t < 2.5:
                font.draw_text(flash, x0 + pw - font.measure_text(flash, 28, CD), 22, 28, th["a1"], bold=CD)

            import corner
            corner.avoid((x0 - 16, 86, pw + 32, H - 86), (W - 120, 10, 108, 34), (x0, 0, 420, 92))
            if (settings_only or in_game) and music is not None:
                music.widget(keys=False)
            font.exit_button()
            if not font.draw_version(W, H, th["mu"]):
                from updater import GAME_VERSION
                vt = "v" + GAME_VERSION
                font.draw_text(vt, x0 + pw - font.measure_text(vt, 20, CD), 66, 20, th["mu"], bold=CD)
            rl.end_drawing()
    finally:
        stage.close()
