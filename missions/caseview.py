"""Point-and-click evidence desk and the square chase."""

import pyray as rl

import font
import poster

from . import cases

INK = rl.Color(13, 26, 29, 248)
PAPER = rl.Color(246, 232, 198, 255)
TEAL = rl.Color(97, 212, 188, 255)
GOLD = rl.Color(255, 188, 81, 255)
DIM = rl.Color(149, 169, 167, 255)
LINE = rl.Color(64, 86, 85, 255)


def label(text, x, y, w, h, size, color=PAPER, bold=False):
    while size > 10:
        lines = font.wrap(text, size, w, bold)
        if len(lines) * (size + 3) <= h and all(font.measure_text(s, size, bold) <= w for s in lines):
            break
        size -= 1
    else:
        lines = font.wrap(text, size, w, bold)
    y += (h - len(lines) * (size + 3)) // 2
    for line in lines:
        font.draw_text(line, x, y, size, color, bold)
        y += size + 3


def key(text, x, y, w, h, size, selected=False):
    over = rl.check_collision_point_rec(font.pointer(), rl.Rectangle(x, y, w, h))
    rl.draw_rectangle(x, y, w, h, GOLD if over else TEAL if selected else INK)
    rl.draw_rectangle_lines(x, y, w, h, TEAL if selected else LINE)
    label(text, x + 7, y, w - 14, h, size, INK if over or selected else PAPER, True)
    return over and font.clicked()


def tile(tex, index, x, y, side):
    if tex:
        a, b = tex.width / 2, tex.height / 2
        src = rl.Rectangle(index % 2 * a + 2, index // 2 * b + 2, a - 4, b - 4)
        rl.draw_texture_pro(tex, src, rl.Rectangle(x, y, side, side), rl.Vector2(0, 0), 0, rl.WHITE)


def draw(briefing, missions, w, h):
    run = missions.active
    c = run["case"]
    scene, kind = c["scene"], c["kind"]
    thread = cases.THREADS[scene]
    if tex := briefing.texture("desk"):
        poster.draw_fit(tex, 0, 0, w, h, cover=True)
    else:
        rl.clear_background(INK)
    pad = max(10, min(w, h) // 28)
    side = min(int(w * 0.43), int(h * 0.76))
    width = min(w - 2 * pad, side + int(h * 1.1))
    left = (w - width) // 2
    x, y = left + side + pad, pad
    rw = width - side - pad
    u = (h - 2 * pad) // 20
    size = min(23, max(13, min(rw // 26, u * 2 // 3)))
    rl.draw_rectangle(left - 5, pad - 5, width + 10, h - pad * 2 + 10, INK)
    count = missions.case_count(scene)
    label(
        f"СК  242    /    {run['id']}     {missions.current()['hood'].upper()}",
        left,
        y,
        side,
        2 * u,
        size,
        GOLD,
        True,
    )
    label(f"{thread[0].upper()}    /    {count} решени", x, y, rw, u, size, TEAL, True)
    label(c["story"], x, y + u, rw, 3 * u, size + 2, PAPER, True)
    if kind == "flight":
        if tex := briefing.texture("square"):
            poster.draw_fit(tex, left, y + 4 * u, width, 12 * u, cover=False)
        label(
            "W/S  темпо    A/D  настрана    Q/E  висина    R  следи    Space  пушти измет",
            left,
            y + 16 * u,
            width,
            2 * u,
            size,
            TEAL,
            True,
        )
        if key("Полетај", left, y + 18 * u, width // 2, 2 * u, size, True) or font.key_pressed(rl.KEY_ENTER):
            c["flying"] = True
        elif key("Прескокни", left + width // 2, y + 18 * u, width // 2, 2 * u, size):
            run.pop("case")
            missions.review()
        return
    py = y + 2 * u
    index = list(cases.SCENES).index(scene)
    tile(briefing.texture("stories" if kind == "decision" else "scenes"), index, left, py, side)
    rl.draw_rectangle_lines(left, py, side, side, LINE)
    if kind == "decision":
        for i, effect in enumerate(("Образ +2", "Врски +2   /   +400 ден.")):
            if key(thread[2 + i] + "   ·   " + effect, x, y + (6 + 4 * i) * u, rw, 3 * u, size):
                missions.submit_case(i)
                return
        return
    spots = cases.SCENES[scene]
    for i, (fx, fy) in enumerate(spots[1:]):
        cx, cy = left + int(fx * side), py + int(fy * side)
        r = max(14, side // 29)
        over = rl.check_collision_point_circle(font.pointer(), rl.Vector2(cx, cy), r * 1.6)
        if over and font.clicked() and i not in c["seen"]:
            c["seen"].append(i)
            c["message"] = ""
        color = TEAL if i in c["seen"] else GOLD
        rl.draw_circle(cx, cy, r + 3, INK)
        rl.draw_circle_lines(cx, cy, r + int(over) * 4, color)
        font.draw_text(str(i + 1), cx - size // 3, cy - size // 2, size, color, True)
        top = y + (4 + 2 * i) * u
        rl.draw_rectangle(x, top, rw, 2 * u - 3, LINE if i in c["seen"] else INK)
        font.draw_text(str(i + 1), x + 8, top + u - size // 2, size, color, True)
        text = c["clues"][i] if i in c["seen"] else "Прегледај ја трагата на сликата"
        label(text, x + 34, top, rw - 42, 2 * u - 3, size)
    label(
        spots[0] + "   /   " + str(len(c["seen"])) + " од 3 траги",
        left,
        py + side,
        side,
        h - pad - py - side,
        size,
        TEAL,
        True,
    )
    label(c["rule"], x, y + 10 * u, rw, 2 * u, size, GOLD, True)
    picked = c["picked"]
    if kind == "rollers":
        text = "    ".join(f"{name} {n:+d}" for name, n in zip(("Лево", "Десно", "Рачна"), c["gauges"]))
    elif kind == "switch":
        text = "   ".join(f"{n} {'✓' if str(n) in c['lamps'] else '–'}" for n in range(1, 7))
    else:
        text = "  ·  ".join(picked + ["_"] * (len(c["answer"]) - len(picked)))
    label(text, x, y + 12 * u, rw, 2 * u, size + 2, TEAL, True)
    opts = c["buttons"]
    cols = (len(opts) + 1) // 2
    for i, option in enumerate(opts):
        if key(
            option,
            x + (i % cols) * (rw // cols),
            y + (14 + i // cols * 2) * u,
            rw // cols - 4,
            2 * u - 4,
            size,
            option in picked and kind not in ("bill", "clock", "seal", "word"),
        ):
            cases.select(c, option)
    if c["hint"]:
        rl.draw_rectangle(left, py + side - 4 * u, side, 4 * u, INK)
        label(c["help"], left + 10, py + side - 4 * u, side - 20, 4 * u, size, GOLD)
    elif c["message"]:
        rl.draw_rectangle(left, py + side - 3 * u, side, 3 * u, INK)
        label(c["message"], left + 10, py + side - 3 * u, side - 20, 3 * u, size, GOLD)
    by = y + 18 * u
    if key("← Назад", x, by, rw // 4 - 4, 2 * u, size) and picked:
        if kind == "rollers":
            cases.adjust(c, (opts.index(picked.pop()) + 3) % 6)
        elif kind == "switch":
            cases.select(c, picked[-1])
        else:
            picked.pop()
        c["message"] = ""
    if key("Помош", x + rw // 4, by, rw // 4 - 4, 2 * u, size, c["hint"]):
        c["hint"] = not c["hint"]
    if key("Провери", x + rw // 2, by, rw // 4 - 4, 2 * u, size, True):
        c["hint"] = False
        missions.submit_case()
    elif key("Прескокни", x + 3 * rw // 4, by, rw // 4, 2 * u, size):
        run.pop("case")
        missions.review()
