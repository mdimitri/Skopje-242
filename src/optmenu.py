"""Skopje 242 Settings & Pause Menu (v4 — rebuilt from scratch).

Layout:
- Clean Top Navigation Bar: Skopje 242 brand + auto-sized horizontal category
  tabs with modified-count badges + compact Latin/Cyrillic fuzzy search bar +
  modified-only filter + auto-sized Exit button.
- Two-column workspace:
  - Left (~47%): Grouped settings list with smooth spring-gliding highlight,
    inertial scroll, inline game-linked controls (24h clock gradient, 14-bar VU
    meters, clickable wanted stars, theme & HUD swatches, animated toggles),
    and per-row reset.
  - Right (~53%): Prominent live 3D Skopje boulevard effects stage (optstage.Stage)
    that stays alive across all tabs + compact description & spec card below.
- Footer: input-aware hints (keyboard / gamepad) + armed Reset + Save & Close.
"""
import math
import sys
import time

import pyray as rl

import font
import hudkit as hk
import optstage
import poster
import settings as S
from texts import TXT

CD = "cond"
RESET = "Врати стандардно"
RESET_SURE = "Сигурно? Кликни пак"
SEARCH = "Пребарај (Ctrl+F)"
NOTHING = "Нема таква поставка"
HINTS_KB = "Стрелки: избор и промена   Tab/Q/E: категорија   R: стандардно   Ctrl+F: пребарај   Esc: затвори"
HINTS_PAD = "D-Pad: избор и промена   LB/RB: категорија   A: потврди   B: затвори"

NOTES = {key: lines for key, *lines in
         (row.split("|") for row in (TXT("optmenu.0001") + "\n" + TXT("optmenu.0002")).splitlines())}

_RESTART_KEYS = frozenset({"aa", "gpu_mode"})
_SESSION_KEYS = frozenset(S.SESSION_ONLY)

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
    q_raw = query.strip().lower()
    if not q_raw:
        return 1
    q_cyr = _lat_to_cyr(q_raw)
    queries = (q_raw,) if q_cyr == q_raw else (q_raw, q_cyr)
    best = 0
    l_low, n_low, e_low = label.lower(), (note or "").lower(), (extra or "").lower()
    for q in queries:
        best = max(best, _subseq_score(q, l_low) * 3, _subseq_score(q, n_low), _subseq_score(q, e_low))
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


def _draw_row_control(M, th, r, v, vx, y, ctrl_w, rh, on, anim_f):
    """Draw clean inline control fitted strictly inside [vx, vx + ctrl_w]."""
    key = r.key
    if r.kind == "toggle":
        tw, th_h = 116, 30
        tx = vx + ctrl_w - tw
        ty = y + (rh - th_h) // 2
        f = max(0.0, min(1.0, anim_f))
        rl.draw_rectangle_rounded(rl.Rectangle(tx, ty, tw, th_h), 0.45, 6, th["a1"] if v else th["p2"])
        rl.draw_rectangle_rounded_lines_ex(rl.Rectangle(tx, ty, tw, th_h), 0.45, 6, 1.5, th["ink"])
        kx = int(tx + 4 + f * (tw - 34))
        rl.draw_rectangle_rounded(rl.Rectangle(kx, ty + 3, 26, th_h - 6), 0.45, 6, M.WHITE if v else th["a2"])
        lab = TXT("menu.0060") if v else TXT("menu.0061")
        lx = tx + (10 if v else 36)
        font.draw_text(lab, lx, ty + 4, 20, M.WHITE if v else th["mu"], bold=CD)
        return

    if key == "debug_stars":
        stars = int(v)
        sx0 = vx + max(0, ctrl_w - 6 * 28 - 4)
        for si in range(6):
            sx = sx0 + 12 + si * 28
            sy = y + rh // 2
            col = rl.Color(255, 212, 46, 255) if si < stars else th["p2"]
            rl.draw_poly(rl.Vector2(sx, sy), 5, 10.5, -90.0, col)
            rl.draw_poly_lines(rl.Vector2(sx, sy), 5, 10.5, -90.0, th["ink"])
        return

    if r.kind == "choice" and not r.bar:
        # Optional 3-color swatch for theme or hud_style
        sw_w = 0
        if key == "theme" and 0 <= int(v) < len(M.THEMES):
            td = M.THEMES[int(v)]
            rl.draw_rectangle(vx, y + 11, 14, 22, td[1])
            rl.draw_rectangle(vx + 14, y + 11, 12, 22, td[3])
            rl.draw_rectangle(vx + 26, y + 11, 12, 22, td[4])
            rl.draw_rectangle_lines_ex(rl.Rectangle(vx, y + 11, 38, 22), 1.5, th["ink"])
            sw_w = 46
        elif key == "hud_style" and 0 <= int(v) < len(hk.STYLES):
            sd = hk.STYLES[int(v)]
            rl.draw_rectangle(vx, y + 11, 14, 22, sd["bg"])
            rl.draw_rectangle(vx + 14, y + 11, 12, 22, sd["accent"])
            rl.draw_rectangle(vx + 26, y + 11, 12, 22, sd["border"])
            rl.draw_rectangle_lines_ex(rl.Rectangle(vx, y + 11, 38, 22), 1.5, th["ink"])
            sw_w = 46
        txt = f"<  {_text(r, v)}  >" if on else _text(r, v)
        avail = max(40, ctrl_w - sw_w)
        shown = font.fit(txt, 22, avail, CD)
        tw = font.measure_text(shown, 22, CD)
        font.draw_text(shown, vx + ctrl_w - tw, y + 10, 22, th["a1"] if on else th["fg"], bold=CD)
        return

    # Slider or bar-choice: reserve right 74px for value readout so it never collides
    val_s = _text(r, v)
    val_w = min(92, max(58, font.measure_text(val_s, 20, CD) + 10))
    bw = max(72, ctrl_w - val_w - 8)
    f = max(0.0, min(1.0, anim_f))
    sy = y + rh // 2 - 7
    sh = 14
    rl.draw_rectangle_rounded(rl.Rectangle(vx, sy, bw, sh), 0.4, 4, th["ink"])

    if key == "hour":
        q = bw // 4
        rl.draw_rectangle_gradient_h(vx + 2, sy + 2, q, sh - 4, rl.Color(18, 24, 52, 255), rl.Color(246, 152, 76, 255))
        rl.draw_rectangle_gradient_h(vx + 2 + q, sy + 2, q, sh - 4, rl.Color(246, 152, 76, 255), rl.Color(102, 184, 246, 255))
        rl.draw_rectangle_gradient_h(vx + 2 + q * 2, sy + 2, q, sh - 4, rl.Color(102, 184, 246, 255), rl.Color(246, 128, 68, 255))
        rl.draw_rectangle_gradient_h(vx + 2 + q * 3, sy + 2, bw - 4 - q * 3, sh - 4, rl.Color(246, 128, 68, 255), rl.Color(18, 24, 52, 255))
        kx = int(vx + bw * f)
        is_night = float(v) < 6.0 or float(v) >= 20.0
        rl.draw_circle(kx, sy + sh // 2, 10, rl.Color(232, 238, 255, 255) if is_night else rl.Color(255, 224, 62, 255))
        rl.draw_circle_lines(kx, sy + sh // 2, 10, th["ink"])
    elif key.startswith("vol_") or key.startswith("_vp"):
        segs = 12
        sw = max(4, (bw - 6) // segs)
        lit = int(round(f * segs))
        for si in range(segs):
            if si < lit:
                sc = rl.Color(66, 220, 124, 255) if si < 8 else (rl.Color(250, 212, 54, 255) if si < 10 else rl.Color(248, 64, 82, 255))
            else:
                sc = th["p2"]
            rl.draw_rectangle(vx + 3 + si * sw, sy + 3, sw - 2, sh - 6, sc)
        kx = int(vx + bw * f)
        rl.draw_rectangle(kx - 3, sy - 3, 6, sh + 6, th["a2"])
        rl.draw_rectangle_lines_ex(rl.Rectangle(kx - 3, sy - 3, 6, sh + 6), 1.5, th["ink"])
    elif key == "aggro":
        cols = (rl.Color(74, 214, 128, 255), rl.Color(238, 210, 62, 255),
                rl.Color(246, 134, 44, 255), rl.Color(242, 54, 68, 255))
        n_opt = max(1, len(r.options))
        sw = (bw - 6) // n_opt
        cur_i = int(v)
        for si in range(n_opt):
            rl.draw_rectangle(vx + 3 + si * sw, sy + 3, sw - 2, sh - 6, cols[min(si, 3)] if si <= cur_i else th["p2"])
    else:
        fw = int((bw - 4) * f)
        if fw > 0:
            rl.draw_rectangle_rounded(rl.Rectangle(vx + 2, sy + 2, fw, sh - 4), 0.4, 4, th["a1"])
        kx = int(vx + bw * f)
        rl.draw_circle(kx, sy + sh // 2, 10, th["a2"] if on else th["fg"])
        rl.draw_circle_lines(kx, sy + sh // 2, 10, th["ink"])

    fit_v = font.fit(val_s, 20, val_w, CD)
    vw_m = font.measure_text(fit_v, 20, CD)
    font.draw_text(fit_v, vx + ctrl_w - vw_m, y + 11, 20, th["a1"] if on else th["fg"], bold=CD)


def loop(M, cfg, apply, in_game, settings_only, draw_bg, aud, save_fn, music, slots, game_ctx=None, chase_music=None):
    """Run the reworked settings/pause menu until the user resumes, loads, or quits."""
    orig_cfg = dict(cfg)
    M._cfg = cfg
    M.set_theme(cfg["theme"])
    hk.set_style(cfg.get("hud_style", 0))
    rows_all = M._rows(in_game, slots, settings_only, cfg)
    for _, r in rows_all:
        if _is_opt(r) and r.key in cfg:
            _clamp(cfg, r)
    notes = {k: " ".join(v) for k, v in NOTES.items()}
    cats = [i for i in range(len(M.TABS)) if not (settings_only and i == 0)]

    cat = cats[0]
    sel = 0
    scroll_y = 0.0
    scroll_vel = 0.0
    query = ""
    typing = False
    only_changed = False
    drag = None
    dd = None
    dd_scr = 0
    arm_t = 0.0
    flash = ""
    flash_t = 0.0
    frames = 0
    last_audio_t = 0.0
    using_pad = False
    last_mouse = rl.get_mouse_position()

    hl_spring = optstage.Spring(0.0, omega=22.0)
    enter_spring = optstage.Spring(0.0, omega=15.0)
    val_springs = {}

    stage = optstage.Stage(cfg, game_ctx=game_ctx)
    asset_exp = None
    exp_typing = False
    items = []
    offs = []
    yy = 0
    rh = 44

    def _norm_val(r):
        if r.key not in cfg:
            return 0.0
        v = cfg[r.key]
        if r.kind == "toggle":
            return 1.0 if v else 0.0
        if r.kind == "slider":
            return (float(v) - r.lo) / max(1e-6, r.hi - r.lo)
        if r.kind == "choice":
            return float(v) / max(1, len(r.options) - 1)
        return 0.0

    def changed_n(t):
        return sum(1 for tt, r in rows_all if tt == t and _is_opt(r) and r.key in cfg and not _same(cfg[r.key], _default(r)))

    def total_changed():
        return sum(1 for _t, r in rows_all if _is_opt(r) and r.key in cfg and not _same(cfg[r.key], _default(r)))

    def rebuild(keep_key=None):
        nonlocal items, offs, yy, sel, scroll_y, scroll_vel
        q = query.strip()
        if q:
            scored = []
            for t, r in rows_all:
                if not _is_opt(r) or r.key not in cfg:
                    continue
                if only_changed and _same(cfg[r.key], _default(r)):
                    continue
                sc = fuzzy_score(q, r.label, notes.get(r.key, r.note), M.TABS[t])
                if sc > 0:
                    scored.append((-sc, t, r))
            scored.sort(key=lambda x: (x[0], x[1]))
            items = [(r, t) for _sc, t, r in scored]
        elif only_changed:
            items = [(r, t) for t, r in rows_all if _is_opt(r) and r.key in cfg and not _same(cfg[r.key], _default(r))]
        else:
            items = [(r, t) for t, r in rows_all if t == cat]

        offs = []
        y_acc = 4
        for r, _ in items:
            offs.append(y_acc)
            if r.kind == "head":
                y_acc += 36 if r.label else 14
            else:
                y_acc += rh + 4
        yy = y_acc

        pickable = [i for i, (r, _) in enumerate(items) if r.kind != "head"]
        if keep_key is not None:
            found = next((i for i in pickable if items[i][0].key == keep_key), None)
            sel = found if found is not None else (pickable[0] if pickable else 0)
        else:
            sel = pickable[0] if pickable else 0
        scroll_y = 0.0
        scroll_vel = 0.0
        if items and sel < len(items):
            hl_spring.snap(float(offs[sel]))

    rebuild()

    def _finish(ret):
        cfg.save()
        return ret

    def action(key):
        nonlocal slots, rows_all, flash, flash_t
        import savegame
        if key == "play":
            return key
        if key == "quit":
            return key if font.confirm_quit() else None
        if key.startswith("load"):
            if savegame.read(int(key[4:])) is not None:
                return key
            flash, flash_t = "Нема исправна игра во овој слот", time.time()
            return
        leaving = key == "mainmenu"
        if leaving:
            answer = font.confirm_leave()
            if answer == "lose":
                return key
            if answer != "save":
                return
            slot = M._slot_picker(aud, music, getattr(game_ctx["sim"], "save_slot", 0), saving=True)
        else:
            slot = int(key[4:])
        if not slot or save_fn is None:
            return
        if savegame.occupied(slot) and font.confirm_leave(slot, savegame.summary(slot)) != "save":
            return
        if not save_fn(slot):
            flash, flash_t = "Неуспешно зачувување. Обиди се повторно.", time.time()
            return
        if leaving:
            return key
        slots = [savegame.summary(k) for k in range(1, savegame.SLOTS + 1)]
        rows_all = M._rows(in_game, slots, settings_only, cfg)
        rebuild(keep_key=key)
        flash, flash_t = f"Зачувано во слот {slot}", time.time()

    def _cancel():
        cfg.clear()
        cfg.update(orig_cfg)
        M.set_theme(cfg["theme"])
        hk.set_style(cfg.get("hud_style", 0))
        apply(cfg)
        return "play"

    try:
        while True:
            if rl.window_should_close():
                return _finish("quit")
            if music is not None:
                music.update()
            if chase_music is not None:
                chase_music.menu_update()

            dt = max(0.001, min(0.05, rl.get_frame_time()))
            frames += 1
            enter_spring.step(1.0, dt)

            W, H = rl.get_screen_width(), rl.get_screen_height()
            m = rl.get_mouse_position()
            mouse_moved = abs(m.x - last_mouse.x) > 1.5 or abs(m.y - last_mouse.y) > 1.5
            if mouse_moved:
                last_mouse = m
                using_pad = False
            click = rl.is_mouse_button_pressed(rl.MOUSE_BUTTON_LEFT)
            down = rl.is_mouse_button_down(rl.MOUSE_BUTTON_LEFT)
            wheel = rl.get_mouse_wheel_move()

            # ---- Responsive Geometry (guaranteed zero overlap at 1280x720..4K)
            pad_x = max(18, min(32, W // 48))
            top_h = 112
            foot_h = 56
            body_y = top_h
            body_h = max(240, H - top_h - foot_h - 8)

            # Exit button width reserved top-right
            exit_w = font.button_width(TXT("font.0005"), 18, min_w=112, pad=30)
            exit_x = W - exit_w - pad_x
            # Search box right of logo, left of exit button
            sb_w = min(260, max(160, W // 6))
            sb_x = exit_x - sb_w - 12
            sb_rect = (sb_x, 12, sb_w, 34)

            tot_mod = total_changed()
            mod_lbl = f"ИЗМЕНЕТИ ({tot_mod})"
            mod_w = font.measure_text(mod_lbl, 17, CD) + 22
            mod_rect = (sb_x - mod_w - 10, 12, mod_w, 34)

            # Category tabs row (y = 58..96) — auto-compact if window is narrow
            tab_y, tab_h = 58, 38
            tab_rects = []
            tab_sz = 20
            tab_pad = 28
            tab_gap = 8
            est_w = sum(font.measure_text(M.TABS[t].upper(), tab_sz, CD) + tab_pad + (22 if (t and changed_n(t)) else 0) + tab_gap for t in cats)
            if est_w > W - pad_x * 2:
                tab_sz, tab_pad, tab_gap = 18, 20, 6
            tx_cur = pad_x
            for t in cats:
                name = M.TABS[t].upper()
                n_mod = changed_n(t) if t else 0
                tw = font.measure_text(name, tab_sz, CD) + tab_pad + (22 if n_mod else 0)
                tab_rects.append((t, tx_cur, tab_y, tw, tab_h, name, n_mod))
                tx_cur += tw + tab_gap
            on_explorer = (cat == getattr(M, "EXPLORER_TAB", -1)) and not query.strip() and not only_changed

            # Two-column body: Left = Settings List, Right = Live 3D Stage + Spec Card
            gap_col = 18
            inner_w = W - pad_x * 2
            show_stage = W >= 960
            if show_stage:
                left_w = max(460, min(680, int(inner_w * 0.47)))
                right_x = pad_x + left_w + gap_col
                right_w = inner_w - left_w - gap_col
                desc_h = max(132, min(168, int(body_h * 0.28)))
                stage_h = max(200, body_h - desc_h - 12)
                stage_rect = (right_x, body_y, right_w, stage_h)
                desc_rect = (right_x, body_y + stage_h + 12, right_w, body_h - stage_h - 12)
            else:
                left_w = inner_w
                stage_rect = (0, 0, 0, 0)
                desc_rect = (pad_x, body_y + body_h - 110, inner_w, 110)

            list_x = pad_x
            list_y = body_y
            list_h = body_h if show_stage else max(140, body_h - 120)
            ctrl_w = min(260, max(180, int(left_w * 0.44)))
            vx = list_x + left_w - ctrl_w - 34

            # Footer buttons (dynamically sized, never overflow!)
            sl_t = "Зачувај".upper()
            bw_s = max(140, font.measure_text(sl_t, 22, CD) + 36)
            bh_f = 38
            by_f = H - foot_h + 8
            bx_s = W - pad_x - bw_s
            over_s = bx_s <= m.x < bx_s + bw_s and by_f <= m.y < by_f + bh_f

            cl_t = "Откажи".upper()
            bw_c = max(130, font.measure_text(cl_t, 22, CD) + 36)
            bx_c = bx_s - bw_c - 10
            over_c = bx_c <= m.x < bx_c + bw_c and by_f <= m.y < by_f + bh_f

            can_reset = any(_is_opt(r) and r.key in cfg and not _same(cfg[r.key], _default(r)) for r, _ in items)
            rl_t = (RESET_SURE if time.time() - arm_t <= 3.0 else RESET).upper()
            bw_r = max(175, font.measure_text(rl_t, 19, CD) + 34)
            bx_r = bx_c - bw_r - 10
            over_r = can_reset and bx_r <= m.x < bx_r + bw_r and by_f <= m.y < by_f + bh_f

            # ---- Active dropdown geometry
            dd_geo = None
            if dd is not None and 0 <= dd < len(items):
                dr = items[dd][0]
                if dr.kind == "choice" and not dr.bar:
                    opts = dr.options
                    ih = 34
                    vis = min(len(opts), 9)
                    lw = max(ctrl_w + 16, max(font.measure_text(str(o), 22, CD) for o in opts) + 32)
                    lw = min(lw, left_w - 20)
                    lx_d = min(list_x + left_w - lw - 8, vx)
                    ly_d = int(list_y - scroll_y + offs[dd] + rh)
                    if ly_d + vis * ih > H - foot_h:
                        ly_d = max(top_h, int(list_y - scroll_y + offs[dd] - vis * ih))
                    dd_geo = (lx_d, ly_d, lw, ih, vis, opts, dr.key)
                else:
                    dd = None

            # ---- Input handling
            changed = False
            changed_key = None
            pad = rl.is_gamepad_available(0)

            # Ctrl+F or / opens search
            if not on_explorer and (rl.is_key_down(rl.KEY_LEFT_CONTROL) or rl.is_key_down(rl.KEY_RIGHT_CONTROL)) and rl.is_key_pressed(rl.KEY_F):
                typing = True
                dd = None
            elif not on_explorer and not typing and rl.is_key_pressed(rl.KEY_SLASH):
                typing = True
                dd = None

            if typing:
                ch = rl.get_char_pressed()
                while ch:
                    if ch >= 32 and len(query) < 36:
                        query += chr(ch)
                        rebuild()
                    ch = rl.get_char_pressed()
                if rl.is_key_pressed(rl.KEY_BACKSPACE) and query:
                    query = query[:-1]
                    rebuild()
                if rl.is_key_pressed(rl.KEY_ENTER):
                    typing = False

            # Dropdown interaction takes priority when open
            if dd_geo is not None:
                lx_d, ly_d, lw, ih, vis, opts, dkey = dd_geo
                in_dd = lx_d <= m.x < lx_d + lw and ly_d <= m.y < ly_d + vis * ih
                if in_dd and wheel:
                    dd_scr = max(0, min(max(0, len(opts) - vis), dd_scr - int(wheel)))
                if click:
                    if in_dd:
                        pick_i = dd_scr + int((m.y - ly_d) // ih)
                        if 0 <= pick_i < len(opts):
                            cfg[dkey] = pick_i
                            changed, changed_key = True, dkey
                    dd = None
                    click = False
                elif rl.is_key_pressed(rl.KEY_ESCAPE):
                    dd = None
            else:
                # 3D stage orbit / car-hero switcher click
                if not on_explorer and show_stage and stage.handle_input(stage_rect, m, dt, aud):
                    click = False

                # Search box click
                if click and sb_rect[0] <= m.x < sb_rect[0] + sb_rect[2] and sb_rect[1] <= m.y < sb_rect[1] + sb_rect[3]:
                    typing = True
                    click = False
                elif click:
                    typing = False

                # Modified-only filter pill click
                if click and tot_mod > 0 and mod_rect[0] <= m.x < mod_rect[0] + mod_rect[2] and mod_rect[1] <= m.y < mod_rect[1] + mod_rect[3]:
                    only_changed = not only_changed
                    rebuild()
                    click = False

                # Category tab click
                if click:
                    for t_id, tx, ty, tw, th_t, _nm, _nm_c in tab_rects:
                        if tx <= m.x < tx + tw and ty <= m.y < ty + th_t:
                            cat = t_id
                            query = ""
                            only_changed = False
                            rebuild()
                            if aud is not None:
                                aud.play("tick", 0.5, 1.05)
                            click = False
                            break

                # Tab / Q / E category switching
                if not typing and not (on_explorer and exp_typing):
                    cat_step = 0
                    if rl.is_key_pressed(rl.KEY_TAB):
                        cat_step = -1 if (rl.is_key_down(rl.KEY_LEFT_SHIFT) or rl.is_key_down(rl.KEY_RIGHT_SHIFT)) else 1
                    elif rl.is_key_pressed(rl.KEY_E) or (pad and rl.is_gamepad_button_pressed(0, rl.GAMEPAD_BUTTON_RIGHT_TRIGGER_1)):
                        cat_step = 1
                        if pad and rl.is_gamepad_button_pressed(0, rl.GAMEPAD_BUTTON_RIGHT_TRIGGER_1):
                            using_pad = True
                    elif rl.is_key_pressed(rl.KEY_Q) or (pad and rl.is_gamepad_button_pressed(0, rl.GAMEPAD_BUTTON_LEFT_TRIGGER_1)):
                        cat_step = -1
                        if pad and rl.is_gamepad_button_pressed(0, rl.GAMEPAD_BUTTON_LEFT_TRIGGER_1):
                            using_pad = True
                    if cat_step != 0:
                        ci = cats.index(cat) if cat in cats else 0
                        cat = cats[(ci + cat_step) % len(cats)]
                        query = ""
                        only_changed = False
                        rebuild()
                        if aud is not None:
                            aud.play("tick", 0.5, 1.05)
                on_explorer = (cat == getattr(M, "EXPLORER_TAB", -1)) and not query.strip() and not only_changed
                exp_click = click if on_explorer else False

                # Inertial scroll in settings list (skipped when on Explorer tab)
                max_scr = max(0.0, float(yy - list_h))
                if not on_explorer and list_x <= m.x < list_x + left_w and list_y <= m.y < list_y + list_h and wheel:
                    scroll_vel -= wheel * 420.0
                scroll_y += scroll_vel * dt
                scroll_vel *= math.exp(-12.0 * dt)
                if scroll_y < 0.0:
                    scroll_y *= math.exp(-18.0 * dt)
                elif scroll_y > max_scr:
                    scroll_y = max_scr + (scroll_y - max_scr) * math.exp(-18.0 * dt)
                scr = int(round(max(0.0, min(max_scr, scroll_y))))

                # Keyboard / gamepad row navigation
                pickable = [] if on_explorer else [i for i, (r, _) in enumerate(items) if r.kind != "head"]
                if not typing and pickable:
                    move = 0
                    if rl.is_key_pressed(rl.KEY_DOWN) or (pad and rl.is_gamepad_button_pressed(0, rl.GAMEPAD_BUTTON_LEFT_FACE_DOWN)):
                        move = 1
                    elif rl.is_key_pressed(rl.KEY_UP) or (pad and rl.is_gamepad_button_pressed(0, rl.GAMEPAD_BUTTON_LEFT_FACE_UP)):
                        move = -1
                    if move != 0:
                        pos = pickable.index(sel) if sel in pickable else 0
                        sel = pickable[(pos + move) % len(pickable)]
                        # Keep selected row visible
                        ry_top = offs[sel]
                        if ry_top < scroll_y + 12:
                            scroll_y = max(0.0, ry_top - 12)
                        elif ry_top + rh > scroll_y + list_h - 12:
                            scroll_y = min(max_scr, ry_top + rh - list_h + 12)
                        if aud is not None:
                            aud.play("tick", 0.4, 0.96)

                clicked_action = False
                # Mouse hover & click on settings rows
                if not on_explorer and list_x <= m.x < list_x + left_w and list_y <= m.y < list_y + list_h:
                    for i, (r, _t) in enumerate(items):
                        if r.kind == "head":
                            continue
                        ry_i = list_y - scr + offs[i]
                        if ry_i <= m.y < ry_i + rh:
                            if mouse_moved:
                                sel = i
                            if click:
                                sel = i
                                if r.kind == "action":
                                    clicked_action = True
                                    result = action(r.key)
                                    if result:
                                        return _finish(result)
                                    click = False
                                    break
                                # Per-row reset 'R' click on far right
                                if m.x >= list_x + left_w - 30 and r.key in cfg and not _same(cfg[r.key], _default(r)):
                                    cfg[r.key] = _default(r)
                                    changed, changed_key = True, r.key
                                    click = False
                                    break
                                if r.kind == "toggle":
                                    cfg[r.key] = not cfg[r.key]
                                    changed, changed_key = True, r.key
                                elif r.key == "debug_stars":
                                    sx0 = vx + max(0, ctrl_w - 6 * 28 - 4)
                                    st_i = int((m.x - sx0) // 28) + 1
                                    if 1 <= st_i <= 6:
                                        cfg[r.key] = 0 if cfg[r.key] == st_i else st_i
                                    else:
                                        cfg[r.key] = (int(cfg[r.key]) + 1) % len(r.options)
                                    changed, changed_key = True, r.key
                                elif r.kind == "slider" or (r.kind == "choice" and r.bar):
                                    drag = i
                                elif r.kind == "choice":
                                    if len(r.options) > 4:
                                        dd = i
                                        dd_scr = max(0, min(len(r.options) - min(len(r.options), 9), int(cfg[r.key]) - 2))
                                    else:
                                        cfg[r.key] = (int(cfg[r.key]) + 1) % len(r.options)
                                        changed, changed_key = True, r.key
                                click = False
                            break

                # Slider drag update
                if not down:
                    drag = None
                if drag is not None and 0 <= drag < len(items):
                    dr = items[drag][0]
                    val_w = min(92, max(58, font.measure_text(_text(dr, cfg[dr.key]), 20, CD) + 10))
                    bw = max(72, ctrl_w - val_w - 8)
                    frac = max(0.0, min(1.0, (m.x - vx) / max(1.0, float(bw))))
                    if dr.kind == "slider":
                        nv = dr.lo + frac * (dr.hi - dr.lo)
                        if abs(nv - cfg[dr.key]) > 1e-4:
                            cfg[dr.key] = nv
                            changed, changed_key = True, dr.key
                    elif dr.kind == "choice":
                        ni = int(round(frac * (len(dr.options) - 1)))
                        if ni != cfg[dr.key]:
                            cfg[dr.key] = ni
                            changed, changed_key = True, dr.key

                # Keyboard Left/Right/Enter/R on selected row
                cur = None if on_explorer else (items[sel][0] if (items and 0 <= sel < len(items)) else None)
                if not typing and cur is not None:
                    lr = 0
                    if rl.is_key_pressed(rl.KEY_RIGHT) or (pad and rl.is_gamepad_button_pressed(0, rl.GAMEPAD_BUTTON_LEFT_FACE_RIGHT)):
                        lr = 1
                    elif rl.is_key_pressed(rl.KEY_LEFT) or (pad and rl.is_gamepad_button_pressed(0, rl.GAMEPAD_BUTTON_LEFT_FACE_LEFT)):
                        lr = -1
                    if lr != 0 and _is_opt(cur):
                        if cur.kind == "toggle":
                            cfg[cur.key] = not cfg[cur.key]
                        elif cur.kind == "choice":
                            cfg[cur.key] = (int(cfg[cur.key]) + lr) % len(cur.options)
                        elif cur.kind == "slider":
                            step = (cur.hi - cur.lo) / 20.0
                            cfg[cur.key] = max(cur.lo, min(cur.hi, float(cfg[cur.key]) + lr * step))
                        changed, changed_key = True, cur.key
                    if not clicked_action and (rl.is_key_pressed(rl.KEY_ENTER) or rl.is_key_pressed(rl.KEY_SPACE)):
                        if cur.kind == "toggle":
                            cfg[cur.key] = not cfg[cur.key]
                            changed, changed_key = True, cur.key
                        elif cur.kind == "choice":
                            cfg[cur.key] = (int(cfg[cur.key]) + 1) % len(cur.options)
                            changed, changed_key = True, cur.key
                        elif cur.kind == "action":
                            result = action(cur.key)
                            if result:
                                return _finish(result)
                    if rl.is_key_pressed(rl.KEY_R) and _is_opt(cur) and cur.key in cfg:
                        cfg[cur.key] = _default(cur)
                        changed, changed_key = True, cur.key

                # Footer buttons
                if click and over_s:
                    return _finish("play")
                if click and over_c:
                    return _cancel()
                if click and over_r and can_reset:
                    if time.time() - arm_t <= 3.0:
                        for t_r, r in rows_all:
                            if _is_opt(r) and r.key in cfg and (
                                (not query.strip() and not only_changed and t_r == cat) or
                                ((query.strip() or only_changed) and (r, t_r) in items)
                            ):
                                cfg[r.key] = _default(r)
                        changed, arm_t, flash, flash_t = True, 0.0, "Вратено стандардно", time.time()
                        if only_changed:
                            only_changed = False
                            rebuild()
                    else:
                        arm_t = time.time()

                if rl.is_key_pressed(rl.KEY_ESCAPE):
                    if on_explorer and exp_typing:
                        pass
                    elif typing or query or only_changed:
                        typing, query, only_changed = False, "", False
                        rebuild()
                    elif (in_game or settings_only) and frames > 1:
                        return _finish("play")
                if pad and rl.is_gamepad_button_pressed(0, rl.GAMEPAD_BUTTON_RIGHT_FACE_RIGHT) and (in_game or settings_only) and frames > 1:
                    return _finish("play")

            # ---- Live Apply & Feedback
            if changed:
                M._voice_peer_apply(cfg)
                if M._OUTPUT:
                    cfg["voice_output"] = M._OUTPUT[cfg["voice_output_i"]] if cfg["voice_output_i"] else ""
                if M._MIC:
                    cfg["voice_mic"] = M._MIC[cfg["voice_mic_i"] % len(M._MIC)] if cfg["voice_mic_i"] % len(M._MIC) else ""
                M.set_theme(cfg["theme"])
                hk.set_style(cfg.get("hud_style", 0))
                apply(cfg)
                if changed_key:
                    stage.pulse_audio(changed_key)
                    if changed_key == "shake":
                        stage.trigger_shake()
                    last_audio_t = _preview_audio(aud, changed_key, last_audio_t)
                    if changed_key not in _AUDIO_PREVIEW and aud is not None:
                        aud.play("tick", 0.45, 1.05)

            # ---- Springs & 3D Stage Update
            cur = items[sel][0] if (items and 0 <= sel < len(items)) else None
            if items and sel < len(items):
                if frames == 1:
                    hl_spring.snap(float(offs[sel]))
                else:
                    hl_spring.step(float(offs[sel]), dt)
            for r, _t in items:
                if _is_opt(r) and r.key in cfg:
                    nv = _norm_val(r)
                    sp = val_springs.get(r.key)
                    if sp is None:
                        val_springs[r.key] = optstage.Spring(nv, omega=24.0)
                    else:
                        sp.step(nv, dt)

            cur_key = cur.key if cur is not None else ""
            if show_stage and not on_explorer:
                stage.update(cfg, cur_key, cat, dt)

            # ================= DRAW =================
            th = M._th
            scr = int(round(max(0.0, min(max(0.0, float(yy - list_h)), scroll_y))))
            slide_y = int((1.0 - enter_spring.x) * 20.0)

            rl.begin_drawing()
            if draw_bg:
                draw_bg()
                M._veil(W, H, None if not in_game else 190)
            elif not in_game and M._title() is not None:
                poster.draw_fit(M._title(), 0, 0, W, H, 255, cover=True)
                M._veil(W, H)
            else:
                rl.clear_background(rl.Color(14, 10, 22, 255))

            # Clean unified shell backdrop
            rl.draw_rectangle(pad_x - 10, 4 + slide_y, W - (pad_x - 10) * 2, H - 8, th["paper"])
            rl.draw_rectangle_lines_ex(rl.Rectangle(pad_x - 10, 4 + slide_y, W - (pad_x - 10) * 2, H - 8), 3, th["ink"])

            # ---- TOP BAR: Logo + Search + Modified + Exit
            lx_logo = max(pad_x + 4, 96) if music is not None else pad_x + 4
            M._logo(lx_logo, 8 + slide_y, 40)

            # Modified-only pill
            if tot_mod > 0:
                mx_, my_, mw_, mh_ = mod_rect[0], mod_rect[1] + slide_y, mod_rect[2], mod_rect[3]
                rl.draw_rectangle_rounded(rl.Rectangle(mx_, my_, mw_, mh_), 0.25, 6, th["a1"] if only_changed else th["p2"])
                rl.draw_rectangle_rounded_lines_ex(rl.Rectangle(mx_, my_, mw_, mh_), 0.25, 6, 1.5, th["a1"] if only_changed else th["ink"])
                font.draw_text(mod_lbl, mx_ + (mw_ - font.measure_text(mod_lbl, 17, CD)) // 2, my_ + 7, 17,
                               M.WHITE if only_changed else th["a1"], bold=CD)

            # Search box
            bx_, by_, bw_, bh_ = sb_rect[0], sb_rect[1] + slide_y, sb_rect[2], sb_rect[3]
            rl.draw_rectangle_rounded(rl.Rectangle(bx_, by_, bw_, bh_), 0.25, 6, th["p2"])
            rl.draw_rectangle_rounded_lines_ex(rl.Rectangle(bx_, by_, bw_, bh_), 0.25, 6, 2.0 if typing else 1.5,
                                               th["a1"] if typing else th["ink"])
            shown_q = query + ("|" if typing and int(time.time() * 2) % 2 == 0 else "") if (query or typing) else SEARCH
            font.draw_text(font.fit(shown_q, 18, bw_ - 16, CD), bx_ + 8, by_ + 7, 18,
                           th["fg"] if (query or typing) else th["mu"], bold=CD)

            # Horizontal Category Tabs
            for t_id, tx, ty, tw, th_t, name, n_mod in tab_rects:
                ty_s = ty + slide_y
                on_c = (t_id == cat) and not query.strip() and not only_changed
                bg_c = (th["tabon"] or th["a2"]) if on_c else th["p2"]
                fg_c = (th["ink"] if th["tabon"] is None else th["fg"]) if on_c else (th["hlt"] or th["fg"])
                rl.draw_rectangle_rounded(rl.Rectangle(tx, ty_s, tw, th_t), 0.22, 6, bg_c)
                rl.draw_rectangle_rounded_lines_ex(rl.Rectangle(tx, ty_s, tw, th_t), 0.22, 6, 2.0 if on_c else 1.0,
                                                   th["a1"] if on_c else th["ink"])
                if on_c:
                    rl.draw_rectangle(tx + 8, ty_s + th_t - 4, tw - 16, 4, th["a1"])
                font.draw_text(name, tx + tab_pad // 2, ty_s + (tab_h - tab_sz) // 2, tab_sz, fg_c, bold=CD)
                if n_mod:
                    rl.draw_circle(tx + tw - 15, ty_s + th_t // 2, 9, th["a1"])
                    ns = str(n_mod)
                    font.draw_text(ns, tx + tw - 15 - font.measure_text(ns, 14, CD) // 2, ty_s + th_t // 2 - 7, 14, M.WHITE, bold=CD)

            # Thin horizontal divider below tabs
            rl.draw_line(pad_x, top_h - 8 + slide_y, W - pad_x, top_h - 8 + slide_y, th["ink"])

            if on_explorer:
                if asset_exp is None:
                    import explorer as _exp_mod
                    asset_exp = _exp_mod.AssetExplorer(cfg)
                exp_typing = asset_exp.update_and_draw(
                    M, th, (pad_x, body_y + slide_y, inner_w, body_h),
                    dt, m, exp_click, down, wheel, aud=aud,
                )

            # ---- LEFT COLUMN: Settings List
            if not on_explorer:
                rl.draw_rectangle(list_x, list_y + slide_y, left_w, list_h, th["p2"])
                rl.draw_rectangle_lines_ex(rl.Rectangle(list_x, list_y + slide_y, left_w, list_h), 2, th["ink"])

                rl.begin_scissor_mode(list_x + 2, list_y + 2 + slide_y, left_w - 4, list_h - 4)
                if (query.strip() or only_changed) and not items:
                    font.draw_text(NOTHING, list_x + 18, list_y + 20 + slide_y, 24, th["mu"], bold=CD)

                if cur is not None:
                    hy_g = int(list_y + slide_y - scr + hl_spring.x)
                    if hy_g + rh >= list_y + slide_y and hy_g <= list_y + slide_y + list_h:
                        rl.draw_rectangle(list_x + 4, hy_g, left_w - 14, rh, th["hl"])
                        rl.draw_rectangle(list_x + 4, hy_g, 5, rh, th["a1"])

                for i, (r, t_id) in enumerate(items):
                    y_r = list_y + slide_y - scr + offs[i]
                    if y_r + rh < list_y + slide_y or y_r > list_y + slide_y + list_h:
                        continue
                    if r.kind == "head":
                        if r.label:
                            font.draw_text(r.label.upper(), list_x + 14, y_r + 8, 20, th["a1"], bold=CD)
                            rl.draw_line(list_x + 14, y_r + 31, list_x + left_w - 18, y_r + 31, th["ink"])
                        continue

                    on = (i == sel)
                    col = (th["hlt"] or th["fg"]) if on else th["fg"]
                    if r.kind == "action":
                        big = r.key in ("play", "quit", "mainmenu")
                        font.draw_text(r.label.upper() if big else r.label, list_x + 16, y_r + 9,
                                       26 if big else 22, th["a1"] if (r.key == "play" and not on) else col, bold=CD)
                        continue

                    lab = r.label if not (query.strip() or only_changed) else f"{r.label} · {M.TABS[t_id]}"
                    dif = r.key in cfg and not _same(cfg[r.key], _default(r))
                    if dif:
                        rl.draw_rectangle(list_x + 10, y_r + 10, 4, rh - 20, th["a1"])
                    max_lab_w = max(80, vx - (list_x + 20) - 10)
                    font.draw_text(font.fit(lab, 21, max_lab_w, CD), list_x + 18, y_r + 11, 21, col, bold=CD)
                    anim_f = val_springs[r.key].x if r.key in val_springs else _norm_val(r)
                    _draw_row_control(M, th, r, cfg[r.key], vx, y_r, ctrl_w, rh, on, anim_f)
                    if dif:
                        font.draw_text("R", list_x + left_w - 26, y_r + 11, 20, th["a1"], bold=CD)
                rl.end_scissor_mode()

                # Scrollbar
                if yy > list_h:
                    sb_h = max(24, int(list_h * list_h / yy))
                    sb_y = list_y + slide_y + int((list_h - sb_h) * max(0.0, min(float(yy - list_h), scroll_y)) / max(1.0, float(yy - list_h)))
                    rl.draw_rectangle(list_x + left_w - 7, list_y + slide_y + 2, 5, list_h - 4, th["paper"])
                    rl.draw_rectangle(list_x + left_w - 7, sb_y, 5, sb_h, th["a1"])

                # ---- RIGHT COLUMN: Live 3D Stage + Spec Card
                if show_stage:
                    sr_draw = (stage_rect[0], stage_rect[1] + slide_y, stage_rect[2], stage_rect[3])
                    stage.draw(M, th, sr_draw, cfg, cur_key, cat, in_game, slots)

                dx, dy, dw, dh = desc_rect[0], desc_rect[1] + slide_y, desc_rect[2], desc_rect[3]
                rl.draw_rectangle(dx + 4, dy + 4, dw, dh, th["shadow"])
                rl.draw_rectangle(dx, dy, dw, dh, th["p2"])
                rl.draw_rectangle_lines_ex(rl.Rectangle(dx, dy, dw, dh), 2, th["ink"])

                if cur is not None and cur.kind != "action":
                    if cur.key in _RESTART_KEYS:
                        badge, bcol = "ПО РЕСТАРТ", rl.Color(246, 152, 46, 255)
                    elif cur.key in _SESSION_KEYS:
                        badge, bcol = "ОВАА СЕСИЈА", rl.Color(92, 168, 246, 255)
                    else:
                        badge, bcol = "ВЕДНАШ", rl.Color(66, 206, 122, 255)
                    bw_b = font.measure_text(badge, 14, CD) + 14
                    rl.draw_rectangle(dx + dw - bw_b - 10, dy + 9, bw_b, 20, bcol)
                    font.draw_text(badge, dx + dw - bw_b - 3, dy + 11, 14, rl.Color(14, 12, 20, 255), bold=CD)

                    font.draw_text(font.fit(cur.label.upper(), 21, dw - bw_b - 26, CD), dx + 12, dy + 8, 21, th["a1"], bold=CD)
                    note = notes.get(cur.key, cur.note)
                    ny = dy + 35
                    if note:
                        for ln in font.wrap(note, 17, dw - 24, CD)[:3]:
                            font.draw_text(ln, dx + 12, ny, 17, th["fg"], bold=CD)
                            ny += 20

                    if cur.key == "gpu_mode":
                        import gpu_choice
                        gname = gpu_choice.targets[cfg[cur.key]]
                        font.draw_text(font.fit(f"По рестарт: {gname}  (R = најбрза)", 16, dw - 24, CD),
                                       dx + 12, dy + dh - 40, 16, th["mu"], bold=CD)
                        font.draw_text("Задржи го глувчето тука за Windows упатство", dx + 12, dy + dh - 21, 15, th["a1"], bold=CD)
                        if dx <= m.x < dx + dw and dy <= m.y < dy + dh:
                            policy = "Power saving" if cfg[cur.key] else "High performance"
                            glines = ["Windows -> Settings -> System -> Display -> Graphics -> Add desktop app",
                                      *font.wrap(sys.executable, 18, dw - 24), f"Options -> {policy} -> Save"]
                            top_g = max(12, dy - 22 * len(glines) - 16)
                            rl.draw_rectangle(dx, top_g, dw, dy - top_g, th["paper"])
                            rl.draw_rectangle_lines_ex(rl.Rectangle(dx, top_g, dw, dy - top_g), 2, th["a1"])
                            for gi, gline in enumerate(glines):
                                font.draw_text(gline, dx + 10, top_g + 8 + 22 * gi, 18, th["fg"])
                    elif _is_opt(cur) and cur.key in cfg:
                        d_val = _default(cur)
                        same = _same(cfg[cur.key], d_val)
                        rl.draw_line(dx + 12, dy + dh - 36, dx + dw - 12, dy + dh - 36, th["ink"])
                        info_s = f"Тековно: {_text(cur, cfg[cur.key])}   ·   Стандардно: {_text(cur, d_val)}" + ("" if same else "  (R)")
                        font.draw_text(font.fit(info_s, 16, dw - 24, CD), dx + 12, dy + dh - 26, 16, th["mu"], bold=CD)
                elif cur is not None and cur.kind == "action":
                    font.draw_text(cur.label.upper(), dx + 12, dy + 10, 22, th["a1"], bold=CD)
                    font.draw_text("Притисни Enter или кликни за да продолжиш.", dx + 12, dy + 40, 18, th["fg"], bold=CD)

            # ---- Dropdown Popup
            if not on_explorer and dd_geo is not None:
                lx_d, ly_d, lw, ih, vis, opts, dkey = dd_geo
                rl.draw_rectangle(lx_d - 2, ly_d - 2, lw + 4, vis * ih + 4, th["a1"])
                rl.draw_rectangle(lx_d, ly_d, lw, vis * ih, th["paper"])
                for k in range(vis):
                    o_i = dd_scr + k
                    ry_d = ly_d + k * ih
                    over_d = lx_d <= m.x < lx_d + lw and ry_d <= m.y < ry_d + ih
                    cur_d = o_i == cfg[dkey]
                    if over_d or cur_d:
                        rl.draw_rectangle(lx_d, ry_d, lw, ih, th["a1"] if over_d else th["a2"])
                    font.draw_text(font.fit(str(opts[o_i]), 21, lw - 24, CD), lx_d + 10, ry_d + 6, 21,
                                   (th["hlt"] or th["fg"]) if (over_d or cur_d) else th["fg"], bold=CD)
                if len(opts) > vis:
                    b_h = max(20, int(vis * ih * vis / len(opts)))
                    rl.draw_rectangle(lx_d + lw - 6, ly_d + int((vis * ih - b_h) * dd_scr / (len(opts) - vis)), 5, b_h, th["a1"])

            # ---- Footer Bar
            if can_reset:
                M._btn(bx_r, by_f, bw_r, bh_f, rl_t, over_r or time.time() - arm_t <= 3.0, 19)
            M._btn(bx_c, by_f, bw_c, bh_f, cl_t, over_c, 22)
            M._btn(bx_s, by_f, bw_s, bh_f, sl_t, over_s, 22)
            hints_s = ("Лев клик: ротација · Десен: помести · Тркалце: зум · Space: врата/анимација · Tab/Q/E: категорија · Esc: затвори"
                       if on_explorer else (HINTS_PAD if using_pad else HINTS_KB))
            max_hint_w = max(120, (bx_r if can_reset else bx_c) - pad_x - 16)
            font.draw_text(font.fit(hints_s, 17, max_hint_w, CD), pad_x, H - 36, 17, th["mu"], bold=CD)

            if flash and time.time() - flash_t < 2.5:
                fw_f = font.measure_text(flash, 22, CD)
                font.draw_text(flash, W // 2 - fw_f // 2, 16 + slide_y, 22, th["a1"], bold=CD)

            import corner
            corner.avoid((pad_x - 10, 54, W - (pad_x - 10) * 2, H - 54), (exit_x, 12, exit_w, 34))
            if (settings_only or in_game) and music is not None:
                music.widget(keys=False)
            font.exit_button(exit_x, 12 + slide_y, exit_w)
            rl.end_drawing()
    finally:
        if asset_exp is not None:
            asset_exp.close()
        stage.close()
