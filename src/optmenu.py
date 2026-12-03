"""Settings / pause menu screen (v2): category sidebar, search across every option, a description pane,
per-option reset to default, "changed" markers, keyboard / mouse / gamepad.
The option rows themselves still come from menu._rows (one place that lists every option); this module only shows and edits them."""
from texts import TXT
import random
import time

import pyray as rl
import font
import poster
import settings as S

CD = "cond"
RESET = "Врати стандардно"
RESET_SURE = "Сигурно? Притисни пак"
SEARCH = "Пребарај (Ctrl+F)"
NOTHING = "Нема таква поставка"
HINTS = "Стрелки: ред и промена   Tab/Q/E категорија   R врати стандардно   Ctrl+F пребарај   Esc затвори"

NOTES = {key: lines for key, *lines in
         (row.split("|") for row in (TXT("optmenu.0001") + "\n" + TXT("optmenu.0002")).splitlines())}


def _default(r):
    return S.DEFAULTS.get(r.key, 1.0 if r.key.startswith("_vp") else 0)


def _same(a, b):
    return abs(float(a) - float(b)) < 1e-6 if isinstance(a, float) or isinstance(b, float) else a == b


def _clamp(cfg, r):
    """Whatever a hand-edited / older settings.json held, a row's value is always inside its range."""
    try:
        if r.kind == "choice":
            cfg[r.key] = max(0, min(len(r.options) - 1, int(cfg[r.key])))
        elif r.kind == "slider":
            cfg[r.key] = max(r.lo, min(r.hi, float(cfg[r.key])))
    except (KeyError, TypeError, ValueError):
        cfg[r.key] = _default(r)


def _text(r, v):
    if r.kind == "choice":
        return str(r.options[max(0, min(len(r.options) - 1, v))])
    if r.kind == "toggle":
        return TXT("menu.0060") if v else TXT("menu.0061")
    return r.fmt(v)


def _is_opt(r):
    return r.kind in ("choice", "toggle", "slider")


def loop(M, cfg, apply, in_game, settings_only, draw_bg, aud, save_fn, music, slots):
    """-> 'play' | 'quit' | 'chars' | 'mainmenu' | 'load1'..  (same results the old menu loop gave)"""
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
    query, typing, qflash = "", False, 0.0
    sel, scr, drag, dd, dd_scr, just_opened = 0, 0, None, None, 0, False
    flash, flash_t, arm_t = "", 0.0, 0.0
    frames = 0
    M._cfg = cfg
    M.set_theme(cfg["theme"])
    rh = 48

    def build():
        if query.strip():
            q = query.strip().lower()
            out = []
            for t, r in rows_all:
                if t and _is_opt(r) and (q in r.label.lower() or q in (r.note or "").lower()
                                         or q in (notes.get(r.key) or "").lower()):
                    out.append((r, t))
            return out
        out = []
        for t, r in rows_all:
            if t == cat:
                out.append((r, t))
        return out

    def first(items):
        return next((i for i, (r, _) in enumerate(items) if r.kind != "head"), 0)

    items = build()
    sel = first(items)

    def rebuild(keep=False):
        nonlocal items, sel, scr, dd, drag
        old = items[sel][0] if keep and items and sel < len(items) else None
        items = build()
        sel = next((i for i, (r, _) in enumerate(items) if r is old), first(items)) if old else first(items)
        scr, dd, drag = 0, None, None

    def changed_n(t):
        return sum(1 for tt, r in rows_all if tt == t and _is_opt(r) and r.key in cfg and not _same(cfg[r.key], _default(r)))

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

    while True:
        frames += 1
        if rl.window_should_close():
            return "quit"
        th = M._th
        W, H = rl.get_screen_width(), rl.get_screen_height()
        m = rl.get_mouse_position()
        pw = min(1500, W - 40)
        x0 = (W - pw) // 2
        sw = 250 if W >= 1100 else 200                      # sidebar
        cx, cw = x0 + sw + 28, pw - sw - 28                  # content column
        y0 = 112
        foot = 178                                           # description + buttons under the list
        avail = H - y0 - foot
        vx, bw = cx + int(cw * 0.46), int(cw * 0.27)
        click = rl.is_mouse_button_pressed(rl.MOUSE_BUTTON_LEFT)
        wheel = int(rl.get_mouse_wheel_move())
        changed = False

        # ---- search box (Ctrl+F or "/" or a click focuses it; Esc clears it)
        ctrl = rl.is_key_down(rl.KEY_LEFT_CONTROL) or rl.is_key_down(rl.KEY_RIGHT_CONTROL)
        box = (x0 + 10, y0 - 2, sw - 20, 40)
        if click:
            inside = box[0] <= m.x < box[0] + box[2] and box[1] <= m.y < box[1] + box[3]
            typing = inside or (typing and False)
        if ctrl and rl.is_key_pressed(rl.KEY_F):
            typing = True
        if typing:
            ch = rl.get_char_pressed()
            q0 = query
            while ch:
                if ch >= 32 and not (ctrl and ch in (70, 102)) and len(query) < 28:
                    query += chr(ch)
                ch = rl.get_char_pressed()
            if rl.is_key_pressed(rl.KEY_BACKSPACE) or rl.is_key_pressed_repeat(rl.KEY_BACKSPACE):
                query = query[:-1]
            if ctrl and rl.is_key_pressed(rl.KEY_F):
                query = q0
            if query != q0:
                rebuild()
        else:
            while rl.get_char_pressed():
                pass

        # ---- category switch
        shift = rl.is_key_down(rl.KEY_LEFT_SHIFT) or rl.is_key_down(rl.KEY_RIGHT_SHIFT)
        pad = rl.is_gamepad_available(0)
        nc = cat
        if not query.strip():
            if click:
                for k, t in enumerate(cats):
                    if x0 + 10 <= m.x < x0 + sw and y0 + 58 + k * 54 <= m.y < y0 + 58 + k * 54 + 50:
                        nc = t
            ci = cats.index(cat)
            if rl.is_key_pressed(rl.KEY_PAGE_DOWN) or (rl.is_key_pressed(rl.KEY_TAB) and not shift) or \
                    (not typing and rl.is_key_pressed(rl.KEY_E)) or (pad and rl.is_gamepad_button_pressed(0, rl.GAMEPAD_BUTTON_RIGHT_TRIGGER_1)):
                nc = cats[(ci + 1) % len(cats)]
            if rl.is_key_pressed(rl.KEY_PAGE_UP) or (rl.is_key_pressed(rl.KEY_TAB) and shift) or \
                    (not typing and rl.is_key_pressed(rl.KEY_Q)) or (pad and rl.is_gamepad_button_pressed(0, rl.GAMEPAD_BUTTON_LEFT_TRIGGER_1)):
                nc = cats[(ci - 1) % len(cats)]
        if nc != cat:
            cat = nc
            M.run.tab0 = cat
            rebuild()
            continue

        # ---- layout of the rows in the window
        offs, yy = [], 0
        for r, t in items:
            if r.kind == "head":
                yy += 8
            offs.append(yy)
            yy += rh
        if dd is None and cx <= m.x < cx + cw and y0 <= m.y < y0 + avail:
            scr -= wheel * rh * 2
        if items:
            top_i = offs[sel] - (rh + 8 if sel > 0 and items[sel - 1][0].kind == "head" else 0)
            scr = min(scr, top_i) if top_i < scr else scr
            scr = max(scr, offs[sel] + rh - avail)
        scr = max(0, min(scr, max(0, yy - avail)))

        # ---- hover / selection
        hover = None
        for i, (r, t) in enumerate(items):
            y = y0 - scr + offs[i]
            if r.kind != "head" and cx - 8 <= m.x <= cx + cw and y <= m.y < y + rh and y0 <= m.y < y0 + avail:
                hover = i
        if dd is not None:
            hover = None
        if hover is not None and (m.x != getattr(loop, "_mx", -1) or click):
            sel = hover
        loop._mx = m.x
        cur = items[sel][0] if items and items[sel][0].kind != "head" else None

        # ---- keys
        def move(d):
            nonlocal sel
            if not items:
                return
            sel = (sel + d) % len(items)
            while items[sel][0].kind == "head":
                sel = (sel + d) % len(items)
        up = rl.is_key_pressed(rl.KEY_UP) or rl.is_key_pressed_repeat(rl.KEY_UP) or (pad and rl.is_gamepad_button_pressed(0, rl.GAMEPAD_BUTTON_LEFT_FACE_UP))
        dn = rl.is_key_pressed(rl.KEY_DOWN) or rl.is_key_pressed_repeat(rl.KEY_DOWN) or (pad and rl.is_gamepad_button_pressed(0, rl.GAMEPAD_BUTTON_LEFT_FACE_DOWN))
        lf = rl.is_key_pressed(rl.KEY_LEFT) or rl.is_key_pressed_repeat(rl.KEY_LEFT) or (pad and rl.is_gamepad_button_pressed(0, rl.GAMEPAD_BUTTON_LEFT_FACE_LEFT))
        rt = rl.is_key_pressed(rl.KEY_RIGHT) or rl.is_key_pressed_repeat(rl.KEY_RIGHT) or (pad and rl.is_gamepad_button_pressed(0, rl.GAMEPAD_BUTTON_LEFT_FACE_RIGHT))
        if dd is None:
            if up:
                move(-1)
            if dn:
                move(1)
            if (up or dn) and aud is not None:
                aud.play("ui_click", 0.5)
            if rl.is_key_pressed(rl.KEY_HOME):
                sel = first(items)
            if cur is not None and _is_opt(cur):
                if lf:
                    changed = step(cur, -1)
                if rt:
                    changed = step(cur, 1) or changed
        act = rl.is_key_pressed(rl.KEY_ENTER) or rl.is_key_pressed(rl.KEY_SPACE) or (pad and rl.is_gamepad_button_pressed(0, rl.GAMEPAD_BUTTON_RIGHT_FACE_DOWN))
        if typing and rl.is_key_pressed(rl.KEY_SPACE):
            act = False
        if typing and (rl.is_key_pressed(rl.KEY_ENTER) or rl.is_key_pressed(rl.KEY_DOWN)):
            typing = False
        if aud is not None and act:
            aud.play("ui_confirm", 0.6)
        clicked = click and hover is not None
        # reset one row: R, or a click on its small mark
        if cur is not None and _is_opt(cur) and cur.key in cfg and not typing:
            ry_ = y0 - scr + offs[sel]
            mark = click and cx + cw - 40 <= m.x < cx + cw and ry_ <= m.y < ry_ + rh
            if (rl.is_key_pressed(rl.KEY_R) or mark) and not _same(cfg[cur.key], _default(cur)):
                cfg[cur.key] = _default(cur)
                changed, clicked = True, False

        # ---- drop-down list of a choice row
        dd_geo = None
        if dd is not None and (dd >= len(items) or items[dd][0].kind != "choice"):
            dd = None
        if dd is not None:
            r = items[dd][0]
            opts, ih = r.options, 40
            vis = min(len(opts), 8)
            ry = y0 - scr + offs[dd]
            ly = ry + rh if ry + rh + vis * ih <= H - 20 else max(8, ry - vis * ih)
            lw = max(bw + 60, max(font.measure_text(str(o), 30, CD) for o in opts) + 50)
            dd_scr = max(0, min(dd_scr - wheel, len(opts) - vis))
            dd_geo = (vx, ly, lw, ih, vis, opts, r.key)
            if click and not just_opened:
                if vx <= m.x < vx + lw and ly <= m.y < ly + vis * ih:
                    cfg[r.key] = dd_scr + int((m.y - ly) // ih)
                    changed = True
                dd = None
            elif rl.is_key_pressed(rl.KEY_ESCAPE):
                dd = None
            clicked = False
        just_opened = False

        # ---- sliders drag, lists open, toggles flip
        slider_like = cur is not None and (cur.kind == "slider" or (cur.kind == "choice" and cur.bar))
        if clicked and slider_like and m.x >= vx - 10:
            drag = sel
        if not rl.is_mouse_button_down(rl.MOUSE_BUTTON_LEFT):
            drag = None
        if drag is not None and drag < len(items):
            rr = items[drag][0]
            f = max(0.0, min(1.0, (m.x - vx) / bw))
            cfg[rr.key] = rr.lo + (rr.hi - rr.lo) * f if rr.kind == "slider" else int(round(f * (len(rr.options) - 1)))
            changed = True
        elif clicked and cur is not None and cur.kind == "choice" and not cur.bar:
            dd, just_opened = sel, True
            dd_scr = max(0, min(cfg[cur.key] - 4, len(cur.options) - 8))
        elif (clicked or (act and not typing)) and cur is not None and cur.kind in ("choice", "toggle") and dd is None:
            changed = step(cur, 1) or changed

        # ---- the "Игра" actions (pause / load / save / quit)
        if (act or clicked) and cur is not None and cur.kind == "action" and not typing:
            k = cur.key
            if k == "play":
                cfg.save()
                return "play"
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
                cfg.save()
                return k
            if k in ("quit", "chars"):
                cfg.save()
                return k
            if k.startswith("load"):
                if savegame.read(int(k[4:])):
                    cfg.save()
                    return k
                flash, flash_t = TXT("menu.0055"), time.time()
            elif k.startswith("save") and save_fn is not None:
                n = int(k[4:])
                ok = save_fn(n)
                flash, flash_t = (TXT("menu.0056") % n) if ok else TXT("menu.0057"), time.time()
                slots = [savegame.summary(i) for i in range(1, savegame.SLOTS + 1)]
                rows_all = M._rows(in_game, slots, settings_only, cfg)
                rebuild(True)

        # ---- footer buttons
        bh = 52
        by = H - 20 - bh
        sl = ("Зачувај и затвори" if in_game else (M.BACK if settings_only else "Играј")).upper()
        bw_s = font.measure_text(sl, 30, CD) + 64
        bx_s = x0 + pw - bw_s
        over_s = bx_s <= m.x < bx_s + bw_s and by <= m.y < by + bh
        rl_t = RESET.upper() if time.time() - arm_t > 3.0 else RESET_SURE.upper()
        bw_r = font.measure_text(RESET_SURE.upper(), 24, CD) + 56
        bx_r = bx_s - bw_r - 22
        over_r = bx_r <= m.x < bx_r + bw_r and by <= m.y < by + bh
        can_reset = cat != 0 or query.strip()
        if click and over_s:
            cfg.save()
            return "play"
        if click and over_r and can_reset:
            if time.time() - arm_t <= 3.0:
                for t, r in rows_all:
                    if _is_opt(r) and r.key in cfg and (t == cat or query.strip() and (r, t) in items):
                        cfg[r.key] = _default(r)
                changed, arm_t, flash, flash_t = True, 0.0, "Вратено стандардно", time.time()
            else:
                arm_t = time.time()
        if rl.is_key_pressed(rl.KEY_ESCAPE) and dd_geo is None:
            if typing or query:
                typing, query = False, ""
                rebuild()
            elif (in_game or settings_only) and frames > 1:      # the Esc that opened the menu must not close it
                cfg.save()
                return "play"
        if pad and rl.is_gamepad_button_pressed(0, rl.GAMEPAD_BUTTON_RIGHT_FACE_RIGHT) and (in_game or settings_only) and frames > 1:
            cfg.save()
            return "play"

        if changed:
            M._voice_peer_apply(cfg)
            if M._MIC:
                cfg["voice_mic"] = M._MIC[cfg["voice_mic_i"] % len(M._MIC)] if cfg["voice_mic_i"] % len(M._MIC) else ""
            M.set_theme(cfg["theme"])
            apply(cfg)

        # ================= draw
        th = M._th
        rl.begin_drawing()
        if draw_bg:
            draw_bg()
            M._veil(W, H, None if not in_game else 190)
        elif not in_game and M._title() is not None:
            poster.draw_fit(M._title(), 0, 0, W, H, 255, cover=True)
            M._veil(W, H)
        else:
            rl.clear_background(rl.Color(16, 10, 24, 255))
        M._panel(x0 - 24, 6, pw + 48, H - 12)
        lx = max(x0 + 10, 96) if music is not None else x0 + 10
        M._logo(lx, 10, 54)
        font.draw_text(TXT("menu.0059").upper(), lx + 6, 66, 20, th["mu"], bold=CD)
        # sidebar
        bx_, by_, bw_, bh_ = box
        rl.draw_rectangle(bx_, by_, bw_, bh_, th["p2"])
        rl.draw_rectangle_lines_ex(rl.Rectangle(bx_, by_, bw_, bh_), 3 if typing else 2, th["a1"] if typing else th["ink"])
        shown = query + ("|" if typing and int(time.time() * 2) % 2 == 0 else "") if (query or typing) else SEARCH
        font.draw_text(font.fit(shown, 24, bw_ - 20, CD), bx_ + 10, by_ + 7, 24, th["fg"] if (query or typing) else th["mu"], bold=CD)
        if not query.strip():
            for k, t in enumerate(cats):
                yk = y0 + 58 + k * 54
                on_c = t == cat
                M._skew(x0 + 14, yk + 4, sw - 24, 46, -8, th["shadow"]) if on_c else None
                M._skew(x0 + 10, yk, sw - 24, 46, -8, (th["tabon"] or th["a2"]) if on_c else th["p2"])
                name = M.TABS[t].upper()
                col = (th["ink"] if th["tabon"] is None else th["fg"]) if on_c else (th["hlt"] or th["fg"])
                font.draw_text(name, x0 + 32, yk + 6, 30 if font.measure_text(name, 30, CD) <= sw - 90 else 22, col, bold=CD)
                n = changed_n(t) if t else 0
                if n:
                    rl.draw_circle(x0 + sw - 42, yk + 23, 11, th["a1"])
                    font.draw_text(str(n), x0 + sw - 42 - font.measure_text(str(n), 18, CD) // 2, yk + 12, 18, M.WHITE, bold=CD)
        else:
            font.draw_text("РЕЗУЛТАТИ: %d" % len(items), x0 + 14, y0 + 58, 26, th["a1"], bold=CD)
        # option rows
        rl.begin_scissor_mode(cx - 20, y0, cw + 40, avail)
        if query.strip() and not items:
            font.draw_text(NOTHING, cx + 6, y0 + 10, 32, th["mu"], bold=CD)
        for i, (r, t) in enumerate(items):
            y = y0 - scr + offs[i]
            if y + rh < y0 or y > y0 + avail:
                continue
            if r.kind == "head":
                if r.label:
                    M._head(cx, y, cw, r.label.upper())
                continue
            on = i == sel
            if on:
                M._rowhl(cx, y, cw - 12, rh)
            col = (th["hlt"] or th["fg"]) if on else th["fg"]
            if r.kind == "action":
                big = r.key in ("play", "chars", "quit")
                font.draw_text(r.label.upper() if big else r.label, cx + 6, y + 5, 36 if big else 32, th["a1"] if (r.key == "play" and not on) else col, bold=CD)
                continue
            lab = r.label if not query.strip() else f"{r.label}   ·   {M.TABS[t]}"
            dif = r.key in cfg and not _same(cfg[r.key], _default(r))
            if dif:
                rl.draw_rectangle(cx - 14, y + 8, 5, rh - 16, th["a1"])
            font.draw_text(font.fit(lab, 31, vx - cx - 16, CD), cx + 6, y + 4, 31, col, bold=CD)
            v = cfg[r.key]
            if r.kind == "choice" and not r.bar:
                font.draw_text(f"<  {_text(r, v)}  >" if on else _text(r, v), vx, y + 4, 31, th["a1"] if on else th["fg"], bold=CD)
            elif r.kind == "toggle":
                M._toggle(vx, y + 3, v, (TXT("menu.0060"), TXT("menu.0061")))
            else:
                f = v / max(1, len(r.options) - 1) if r.kind == "choice" else (v - r.lo) / (r.hi - r.lo)
                M._slider(vx, y + rh // 2 - 15, bw, f)
                font.draw_text(_text(r, v), vx + bw + 20, y + 5, 29, col, bold=CD)
            if dif:
                font.draw_text("R", cx + cw - 38, y + 3, 32, th["a1"], bold=CD)
        rl.end_scissor_mode()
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
                font.draw_text(str(opts[o_i]), lx_ + 12, ry_ + 3, 30, th["hlt"] or th["fg"] if (over_ or cur_) else th["fg"], bold=CD)
            if len(opts) > vis:
                b = max(20, int(vis * ih * vis / len(opts)))
                rl.draw_rectangle(lx_ + lw - 6, ly + int((vis * ih - b) * dd_scr / (len(opts) - vis)), 5, b, th["a1"])
        if yy > avail:
            b = max(24, int(avail * avail / yy))
            rl.draw_rectangle(cx + cw + 6, y0, 6, avail, th["p2"])
            rl.draw_rectangle(cx + cw + 6, y0 + int((avail - b) * scr / max(1, yy - avail)), 6, b, th["a1"])
        # description pane: note, default value, what the key does
        dy = H - foot + 6
        rl.draw_rectangle(cx - 8, dy, cw, 96, th["p2"])
        rl.draw_rectangle_lines_ex(rl.Rectangle(cx - 8, dy, cw, 96), 2, th["ink"])
        if cur is not None and cur.kind != "action":
            font.draw_text(font.fit(cur.label.upper() + ("   ·   Задржи го глувчето тука за упатство" if cur.key == "gpu_mode" else ""), 26, cw - 30, CD), cx + 6, dy + 4, 26, th["a1"], bold=CD)
            note = notes.get(cur.key, cur.note)
            if note:
                lines = font.wrap(note, 20, cw - 30, CD)
                font.draw_text(lines[0], cx + 6, dy + 33, 20, th["fg"], bold=CD)
                if len(lines) > 1:
                    font.draw_text(font.fit(" ".join(lines[1:]), 20, cw - 30, CD),
                                   cx + 6, dy + 54, 20, th["fg"], bold=CD)
            if cur.key == "gpu_mode":
                import gpu_choice
                import sys
                name = gpu_choice.targets[cfg[cur.key]]
                font.draw_text(font.fit(f"По рестартирање — {name}   (R = најбрза)", 22, cw - 30), cx + 6, dy + 64, 22, th["mu"])
                if cx <= m.x < cx + cw and dy <= m.y < dy + 96:
                    policy = "Power saving" if cfg[cur.key] else "High performance"
                    lines = ["Windows → Settings → System → Display → Graphics → Add desktop app",
                             *font.wrap(sys.executable, 20, cw - 24), f"Options → {policy} → Save"]
                    top = dy - 26 * len(lines) - 16
                    rl.draw_rectangle(cx, top, cw, dy - top, th["paper"])
                    rl.draw_rectangle_lines_ex(rl.Rectangle(cx, top, cw, dy - top), 2, th["a1"])
                    for i, line in enumerate(lines):
                        font.draw_text(line, cx + 10, top + 6 + 26 * i, 20, th["fg"])
            elif _is_opt(cur) and cur.key in cfg:
                d = _default(cur)
                same = _same(cfg[cur.key], d)
                font.draw_text("Стандардно: " + _text(cur, d) + ("" if same else "   (R = врати)"), cx + 6, dy + 76, 17, th["mu"], bold=CD)
        # buttons + hints
        if can_reset:
            M._btn(bx_r, by, bw_r, bh, rl_t if time.time() - arm_t <= 3.0 else RESET.upper(), over_r or time.time() - arm_t <= 3.0, 24)
        M._btn(bx_s, by, bw_s, bh, sl, over_s, 30)
        font.draw_text(font.fit(HINTS, 20, bx_r - x0 - 20, CD), x0 + 10, H - 52, 20, th["mu"], bold=CD)
        if flash and time.time() - flash_t < 2.5:
            font.draw_text(flash, x0 + pw - font.measure_text(flash, 30, CD), 24, 30, th["a1"], bold=CD)
        import corner
        corner.avoid((x0 - 16, 90, pw + 32, H - 90), (W - 120, 10, 108, 34), (x0, 0, 420, 100))
        if (settings_only or in_game) and music is not None:
            music.widget(keys=False)
        font.exit_button()
        if not font.draw_version(W, H, th["mu"]):
            from updater import GAME_VERSION
            vt = "v" + GAME_VERSION
            font.draw_text(vt, x0 + pw - font.measure_text(vt, 22, CD), 70, 22, th["mu"], bold=CD)
        rl.end_drawing()
