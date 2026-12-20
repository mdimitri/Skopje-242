"""Text drawing with a Cyrillic-capable font (DejaVu Sans, free licence: assets/fonts/LICENSE_DEJAVU).

raylib's built-in font only has Latin glyphs, so every text call of the game goes through here:
    font.draw_text(text, x, y, size, color)      font.measure_text(text, size)
Pass bold="cond" for the condensed caps face of the title menu and loading bars (Oswald SemiBold, OFL: LICENSE_OSWALD.txt).
Call font.load() once after the window exists; before that (or if the file is missing) it falls back to the default font.
"""
from texts import TXT
import os

import pyray as rl
import raylib as RL

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR = os.path.join(ROOT, "assets", "fonts")
BASE = 40                                   # glyph raster size; drawn scaled (bilinear)
_fonts = {}
_default = True
ERR = []                                    # why a font could not be loaded (the game logs it)


def _codepoints():
    cps = list(range(32, 127)) + list(range(0xA0, 0x180)) + list(range(0x400, 0x500))
    cps += [0x2013, 0x2014, 0x2018, 0x2019, 0x201A, 0x201C, 0x201D, 0x201E, 0x2022, 0x2026, 0x2190, 0x2191, 0x2192, 0x2193,
            0x20AC, 0x2116, 0x25B6, 0x2713, 0x2717, 0x00D7]
    return cps


def load():
    """Load regular and bold (idempotent)."""
    global _default
    if _fonts:
        return True
    cps = _codepoints()
    arr = rl.ffi.new("int[]", cps)
    rl.set_trace_log_level(rl.LOG_ERROR)                       # silence "glyph taller than the font size" notes
    for key, fn in (("r", "DejaVuSans.ttf"), ("b", "DejaVuSans-Bold.ttf"), ("c", "Oswald-SemiBold.ttf")):
        path = os.path.join(DIR, fn)
        if not os.path.exists(path):
            continue
        try:
            f = rl.load_font_ex(path, BASE, rl.ffi.cast("int *", arr), len(cps))
            if rl.is_font_valid(f):
                rl.set_texture_filter(f.texture, rl.TEXTURE_FILTER_BILINEAR)
                _fonts[key] = f
        except Exception as e:  # noqa: BLE001 - fall back to raylib's font
            ERR.append(f"{fn}: {e}")
    rl.set_trace_log_level(rl.LOG_WARNING)
    _default = "r" not in _fonts
    return not _default


def _f(bold):
    if bold == "cond":
        return _fonts.get("c") or _fonts.get("b") or _fonts.get("r")
    return _fonts.get("b" if bold else "r") or _fonts.get("r")


_measure_cache = {}
_fit_cache = {}
_enc_cache = {}


def draw_text(text, x, y, size, color, bold=False):
    f = _f(bold)
    if f is None:
        rl.draw_text(text, int(x), int(y), int(size), color)
    else:
        b = _enc_cache.get(text)
        if b is None:
            if len(_enc_cache) > 2048:
                _enc_cache.clear()
            b = _enc_cache[text] = text.encode("utf-8")
        RL.DrawTextEx(f, b, (float(x), float(y)), float(size), size / 18.0, color)


def measure_text(text, size, bold=False):
    key = (text, size, bold, _default)
    w = _measure_cache.get(key)
    if w is not None:
        return w
    f = _f(bold)
    if f is None:
        w = rl.measure_text(text, int(size))
    else:
        w = int(rl.measure_text_ex(f, text, float(size), size / 18.0).x)
    if len(_measure_cache) > 4096:
        _measure_cache.clear()
    _measure_cache[key] = w
    return w


def fit(text, size, width, bold=False):
    """Shorten `text` with an ellipsis so it is at most `width` pixels wide."""
    key = (text, size, width, bold, _default)
    res = _fit_cache.get(key)
    if res is not None:
        return res
    if measure_text(text, size, bold) <= width:
        res = text
    else:
        t = text
        while len(t) > 1 and measure_text(t + "…", size, bold) > width:
            t = t[:-1]
        res = t + "…"
    if len(_fit_cache) > 2048:
        _fit_cache.clear()
    _fit_cache[key] = res
    return res


def wrap(text, size, width, bold=False):
    """Greedy word wrap -> list of lines."""
    lines, cur = [], ""
    for word in text.split():
        t = (cur + " " + word).strip()
        if measure_text(t, size, bold) <= width or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


# ---------------------------------------------------------------------------- clickable buttons (menu / exit)
_latch = {"p": False, "pos": None}
_loading_keys = (rl.KEY_Q, rl.KEY_E, rl.KEY_LEFT, rl.KEY_RIGHT, rl.KEY_ESCAPE, rl.KEY_ENTER, rl.KEY_Y, rl.KEY_N)
_latched_keys = set()


def poll_latch():
    """For screens that only draw now and then (the loading splash): poll input between draws and remember a mouse press,
    so a click made while the loader was busy is not lost (a press+release inside one poll gap would otherwise vanish)."""
    if rl.is_mouse_button_pressed(rl.MOUSE_BUTTON_LEFT):
        _latch["p"], _latch["pos"] = True, rl.get_mouse_position()
    _latched_keys.update(key for key in _loading_keys if rl.is_key_pressed(key))
    rl.poll_input_events()
    if rl.is_mouse_button_pressed(rl.MOUSE_BUTTON_LEFT):
        _latch["p"], _latch["pos"] = True, rl.get_mouse_position()
    _latched_keys.update(key for key in _loading_keys if rl.is_key_pressed(key))


def clicked():
    """Left mouse press this frame, or one latched by poll_latch since the last draw."""
    return _latch["p"] or rl.is_mouse_button_pressed(rl.MOUSE_BUTTON_LEFT)


def clear_latch():
    _latch["p"] = False
    _latch["pos"] = None
    _latched_keys.clear()


def key_pressed(key):
    return key in _latched_keys or rl.is_key_pressed(key)


def pointer():
    """The mouse position; on a frame that applies a click latched between two draws, where the press happened (the pointer may have moved on)."""
    if _latch["p"] and _latch["pos"] is not None:
        return _latch["pos"]
    return rl.get_mouse_position()


def button_width(label, size=18, min_w=88, pad=28):
    """Minimum button width so `label` never touches or escapes the borders."""
    return max(int(min_w), int(measure_text(label, size, True)) + int(pad))


def button(label, x, y, w, h, size=18):
    """Flat button with a gold edge on the left; True on the frame it is clicked."""
    m = pointer()
    x, y, w, h = int(x), int(y), int(w), int(h)
    on = x <= m.x < x + w and y <= m.y < y + h
    rl.draw_rectangle_rounded(rl.Rectangle(x, y, w, h), 0.25, 6, rl.Color(70, 46, 40, 240) if on else rl.Color(18, 20, 30, 225))
    rl.draw_rectangle_lines(x, y, w, h, rl.Color(255, 205, 90, 255) if on else rl.Color(110, 112, 128, 255))
    rl.draw_rectangle(x + 6, y + 8, 3, h - 16, rl.Color(240, 200, 60, 255))
    avail = max(16, w - 20)
    sz = int(size)
    while sz > 12 and measure_text(label, sz, True) > avail:
        sz -= 1
    shown = fit(label, sz, avail, True)
    tw = measure_text(shown, sz, True)
    draw_text(shown, int(x + 12 + (avail - tw) / 2), int(y + (h - sz) / 2 - 1), sz, rl.WHITE, bold=True)
    return on and clicked()


def seal(x, y, r=26):
    """The "§ 242" court stamp, used next to titles."""
    rl.draw_circle_lines(int(x), int(y), r, rl.Color(240, 200, 60, 255))
    rl.draw_circle_lines(int(x), int(y), r - 4, rl.Color(240, 200, 60, 160))
    t = "242"
    draw_text(t, int(x - measure_text(t, int(r * 0.7), True) / 2), int(y - r * 0.38), int(r * 0.7), rl.Color(240, 200, 60, 255), bold=True)


def confirm_quit(in_frame=False):
    """Modal "really quit?" card.  -> True when the player confirms.  `in_frame`: the caller is between begin/end_drawing."""
    import time
    clear_latch()                                      # the click opening the dialog has already been consumed
    if in_frame:
        rl.end_drawing()
    t0 = time.time()
    ans = None
    while ans is None:
        if rl.window_should_close():
            ans = True
            break
        W, H = rl.get_screen_width(), rl.get_screen_height()
        rl.begin_drawing()
        rl.clear_background(rl.Color(12, 14, 20, 255))
        bw, bh = min(520, W - 40), 190
        bx, by = (W - bw) // 2, (H - bh) // 2
        rl.draw_rectangle(bx, by, bw, bh, rl.Color(28, 30, 40, 250))
        rl.draw_rectangle_lines(bx, by, bw, bh, rl.Color(255, 205, 90, 255))
        q = TXT("font.0001")
        draw_text(q, bx + (bw - measure_text(q, 24, True)) // 2, by + 34, 24, rl.WHITE, bold=True)
        hint = TXT("font.0002")
        draw_text(hint, bx + (bw - measure_text(hint, 16)) // 2, by + 76, 16, rl.Color(170, 174, 185, 255))
        stay = button("Остани", bx + bw // 2 + 10, by + 116, bw // 2 - 40, 44, 20)
        leave = button("Излези", bx + 30, by + 116, bw // 2 - 40, 44, 20)
        leave = leave or key_pressed(rl.KEY_Y) or key_pressed(rl.KEY_ENTER)
        stay = stay or key_pressed(rl.KEY_N) or key_pressed(rl.KEY_ESCAPE)
        clear_latch()
        rl.end_drawing()
        if time.time() - t0 > 0.25:                      # the click that opened the card must not answer it
            if leave:
                ans = True
            elif stay:
                ans = False
    if in_frame:
        rl.begin_drawing()
    return ans


def confirm_leave(slot=0, summary=""):
    """Modal "back to the main menu" card.  -> 'save' | 'lose' | None (cancel)."""
    import time
    t0 = time.time()
    while True:
        if rl.window_should_close():
            return None
        W, H = rl.get_screen_width(), rl.get_screen_height()
        rl.begin_drawing()
        rl.clear_background(rl.Color(12, 14, 20, 255))
        bw, bh = min(620, W - 40), 200
        bx, by = (W - bw) // 2, (H - bh) // 2
        rl.draw_rectangle(bx, by, bw, bh, rl.Color(28, 30, 40, 250))
        rl.draw_rectangle_lines(bx, by, bw, bh, rl.Color(255, 205, 90, 255))
        q = f"Да се препише слот {slot}?" if slot else "Назад на главното мени?"
        draw_text(q, bx + (bw - measure_text(q, 24, True)) // 2, by + 28, 24, rl.WHITE, bold=True)
        hint = summary or "Дали да го зачуваш напредокот или да го изгубиш?"
        draw_text(hint, bx + (bw - measure_text(hint, 16)) // 2, by + 70, 16, rl.Color(170, 174, 185, 255))
        bwid = (bw - 80) // 3
        save = button("Зачувај", bx + 20, by + 116, bwid, 44, 20)
        lose = not slot and button("Изгуби", bx + 40 + bwid, by + 116, bwid, 44, 20)
        cancel = button("Откажи", bx + 60 + 2 * bwid, by + 116, bwid, 44, 20)
        rl.end_drawing()
        if time.time() - t0 > 0.25:                      # the click that opened the card must not answer it
            if save or rl.is_key_pressed(rl.KEY_ENTER):
                return "save"
            if lose:
                return "lose"
            if cancel or rl.is_key_pressed(rl.KEY_ESCAPE):
                return None


def exit_button(x=None, y=10, w=None):
    """The always-there "× Излез" button: asks first, then closes the game."""
    lab = TXT("font.0005")
    bw = int(w) if w is not None else button_width(lab, 18, min_w=112, pad=30)
    if x is None:
        x = rl.get_screen_width() - bw - 12
    if button(lab, x, y, bw, 34):
        import present
        if present.vw:                       # inside the game frame buffer: the main loop asks, outside it
            present.pending_quit = True
            return
        if not confirm_quit(True):
            return
        try:
            rl.close_window()
        finally:
            import os
            os._exit(0)



MUSIC_EXTRA = 0          # (old layout hook, kept so nothing breaks) -- placement now lives in corner.py


def draw_version(W, H, col=None):
    """Small major.minor version label (+ the background photogrammetry's progress), placed by corner.py clear of the music bar and of the screen's content."""
    import corner
    from updater import GAME_VERSION
    vt = "Верзија " + GAME_VERSION
    vw = measure_text(vt, 25, "cond")
    pl = ""
    tiers = []                                       # (progress text or "", block width, block height), roomiest first
    if pl:
        tiers.append((pl, max(vw, min(max(300, W // 2), measure_text(pl, 18))) + 4, 56))
        parts = pl.split()
        if parts and parts[0].endswith("%"):
            tiers.append((parts[0], vw + measure_text(parts[0], 18) + 16, 30))
    tiers.append(("", vw + 4, 30))
    for txt, w, h in tiers:
        spot = corner.version_spot(W, H, int(w), h)
        if spot is None:
            continue
        x, y = spot
        if col is None:                                  # a faint plate so the text reads over the splash art
            rl.draw_rectangle(x - 4, y - 2, int(w) + 8, h, rl.Color(10, 8, 16, 110))
        draw_text(vt, x, y, 25, col or rl.Color(232, 226, 232, 200), bold="cond")
        if txt and txt == pl:
            draw_text(fit(txt, 18, int(w)), x, y + 32, 18, col or rl.Color(232, 226, 232, 210))
        elif txt:
            draw_text(txt, x + vw + 12, y + 6, 18, col or rl.Color(232, 226, 232, 210))
        return True
    return False
