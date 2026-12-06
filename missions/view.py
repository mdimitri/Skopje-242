"""Mission screens use the game's full-bleed splash poster renderer."""

import math
from collections import OrderedDict

import font
import poster
import pyray as rl

from .logic import ART, MULTIPLIERS, distance

PINK = rl.Color(255, 91, 211, 255)
PALE = rl.Color(255, 233, 248, 255)
MUTED = rl.Color(215, 187, 209, 255)
DARK = rl.Color(33, 12, 31, 255)


def button(label, x, y, w, h, size=18, primary=False):
    over = rl.check_collision_point_rec(font.pointer(), rl.Rectangle(x, y, w, h))
    bg = PINK if (primary or over) else DARK
    rl.draw_rectangle(x, y, w, h, bg)
    if bg == DARK:
        rl.draw_rectangle_lines(x, y, w, h, rl.Color(169, 69, 139, 255))
    caption = font.fit(label, size, w - 16, True)
    font.draw_text(caption, x + (w - font.measure_text(caption, size, True)) // 2,
                   y + (h - size) // 2, size, DARK if (primary or over) else PALE, True)
    return over and font.clicked()


def star(x, y, radius, color=PINK):
    vertices = [rl.Vector2(x + math.cos(i * math.pi / 4) * radius * (1 if i % 2 == 0 else .30),
                           y + math.sin(i * math.pi / 4) * radius * (1 if i % 2 == 0 else .30))
                for i in range(8)]
    center = rl.Vector2(x, y)
    for i in range(8):
        rl.draw_triangle(center, vertices[(i + 1) % 8], vertices[i], color)


def map_pins(missions, project, inside, radius):
    for at in missions.pins():
        x, y = project(*at[:2])
        if inside(x, y):
            star(x, y, radius + 1.8, DARK)
            star(x, y, radius)
    if (at := missions.destination()):
        x, y = project(*at[:2])
        if inside(x, y):
            rl.draw_circle(int(x), int(y), radius + 2, DARK)
            rl.draw_ring(rl.Vector2(x, y), radius * .55, radius, 0, 360, 12, PINK)


def contact_meshes(missions, rect, time):
    """Return pose tuples for the existing pedestrian renderer and nearby quest glows."""
    import vehicles
    x0, y0, x1, y1 = rect
    world = missions.world
    px = (x0 + x1) / 2
    py = (y0 + y1) / 2
    walkers = sorted(vehicles.WALKERS)
    pulse = .5 + .5 * math.sin(time * 3.2)
    meshes = []
    centers = []
    for key, quest in missions.catalog.items():
        if not missions.offer(key):
            continue
        x, y = quest["start"][:2]
        if not (x0 < x < x1 and y0 < y < y1 and distance((px, py), (x, y)) < 135):
            continue
        h = world.ground_y(x, y)
        if not quest.get("car"):
            arch = walkers[quest["arch"] % len(walkers)]
            meshes.append((x, h, y, math.atan2(py - y, px - x), arch, 0, 0, quest["arch"] % 4))
        elif key not in missions.cars:
            continue
        centers.append((x, y, h, bool(quest.get("car"))))
    task = missions.step()
    if task and (at := missions.destination()):
        x, y = at[:2]
        kind = task["kind"]
        if x0 < x < x1 and y0 < y < y1 and kind not in ("drive", "board", "race", "tail", "park", "escape"):
            height = world.ground_y(x, y)
            if kind in ("talk", "choice") and not task.get("prop"):
                arch = walkers[(int(missions.active["id"]) + missions.active["index"] + 3) % len(walkers)]
                meshes.append((x, height, y, math.atan2(py - y, px - x), arch, 0, 0, 0))
            elif kind == "get":
                from .items import get_model, item_for_task, world_scale
                item_id = item_for_task(missions.active["id"], missions.active["index"], task)
                model = get_model(item_id)
                if model is not None:
                    sc = world_scale(item_id)
                    bob = 0.22 + 0.08 * math.sin(time * 2.8)
                    rl.draw_model_ex(model, rl.Vector3(x, height + bob, y),
                                     rl.Vector3(0, 1, 0), math.degrees(time * 1.35),
                                     rl.Vector3(sc, sc, sc), rl.WHITE)
                    centers.append((x, y, height, False))
                else:
                    rl.draw_cube(rl.Vector3(x, height + .23, y), .52, .46, .32, rl.Color(113, 90, 78, 255))
            elif kind in ("look", "tool", "crime", "target"):
                target = kind == "target"
                rl.draw_cube(rl.Vector3(x, height + (.58 if target else .23), y),
                             .82 if target else .52, 1.16 if target else .46, .32,
                             rl.Color(151, 41, 118, 255) if target else rl.Color(113, 90, 78, 255))
                if target:
                    rl.draw_cube_wires(rl.Vector3(x, height + .58, y), .84, 1.18, .34, PINK)
    for x, y, h, car in centers:
        center = rl.Vector3(x, h + .035, y)
        rl.draw_circle_3d(center, (2.1 if car else .68) + .09 * pulse, rl.Vector3(1, 0, 0), 90,
                          rl.Color(255, 58, 191, int(75 + pulse * 48)))
        rl.draw_circle_3d(center, (2.24 if car else .78) + .10 * pulse, rl.Vector3(1, 0, 0), 90,
                          rl.Color(255, 58, 191, int(25 + pulse * 32)))
    return meshes


def world_icons(missions, sim, camera, width, height, time):
    pos = sim.focus()[:2]
    for x, y, *heading in missions.pins(offers_only=True):
        if distance(pos, (x, y)) > 43:
            continue
        wz = missions.world.ground_y(x, y) + (1.85 if heading else 2.15)
        viewing = ((x - camera.position.x) * (camera.target.x - camera.position.x)
                   + (y - camera.position.z) * (camera.target.z - camera.position.z)
                   + (wz - camera.position.y) * (camera.target.y - camera.position.y))
        if viewing <= 0:
            continue
        q = rl.get_world_to_screen(rl.Vector3(x, wz, y), camera)
        if 10 < q.x < width - 10 and 10 < q.y < height - 10:
            radius = 6.5 + 1.3 * math.sin(time * 3.2)
            rl.draw_circle_gradient(q, radius * 2, rl.Color(255, 20, 183, 85), rl.BLANK)
            star(q.x, q.y, radius)


class Briefing:
    def __init__(self):
        self.images = OrderedDict()

    def texture(self, key, page):
        path = ART / key / f"{page}.jpg"
        if path not in self.images and path.is_file():
            tex = rl.load_texture(str(path))
            if rl.is_texture_valid(tex):
                rl.set_texture_filter(tex, rl.TEXTURE_FILTER_BILINEAR)
                self.images[path] = tex
                if len(self.images) > 8:
                    rl.unload_texture(self.images.popitem(last=False)[1])
        if path in self.images:
            self.images.move_to_end(path)
        return self.images.get(path)

    def unload(self):
        for texture in self.images.values():
            rl.unload_texture(texture)
        self.images.clear()

    def draw(self, missions, sim, width, height):
        mode, key, (title, intro, tasks) = missions.modal
        quest = missions.catalog[key]
        mission_page = missions.page
        text_x = max(24, width // 28)
        panel_w = min(660, int(width * .53))
        text_w = panel_w - text_x - 20
        title_size = max(26, min(58, height // 15))
        body_size = max(14, min(23, height // 31))
        row_size = max(14, min(19, height // 33))
        bottom = height - max(53, height // 12)
        rl.clear_background(DARK)
        if (image := self.texture(key, mission_page)) is not None:
            poster.draw_fit(image, 0, 0, width, height, cover=True)
        rl.draw_rectangle_gradient_h(0, 0, min(width, panel_w + width // 5), height,
                                     rl.Color(21, 6, 21, 255), rl.Color(31, 8, 29, 8))
        rl.draw_rectangle_gradient_v(0, height - 140, width, 140,
                                     rl.Color(24, 6, 21, 0), rl.Color(23, 6, 22, 250))
        rl.draw_rectangle(text_x, 27, 38, 4, PINK)
        font.draw_text(quest["hood"].upper(), text_x + 50, 20, 17, PINK, True)
        font.draw_text(font.fit(title, title_size, text_w, "cond"), text_x, 45, title_size, PALE, "cond")
        y = 55 + title_size
        for i in range(3):
            star(text_x + 9 + i * 22, y + 13, 8, PINK if i < quest["difficulty"] else MUTED)
        mult = MULTIPLIERS[quest["difficulty"] - 1]
        cash = round(quest["cash"] * missions.multiplier * mult)
        reward = f"{cash:,} ден.     ×{mult:g}"
        font.draw_text(reward, text_x + 74, y + 3, 18, PALE, True)
        y += 34
        if any(step.get("one_shot") or step["kind"] == "basket" for step in quest["tasks"]):
            line = "Една шанса по почетокот на клучната задача."
            font.draw_text(font.fit(line, 15, text_w), text_x, y, 15, MUTED)
            y += 21
        if quest.get("item"):
            from actors import WEAPONS
            font.draw_text(f"Опрема за награда  ·  {WEAPONS[quest['item']][0]}", text_x, y, 15, MUTED)
            y += 21
        if mission_page:
            head, body, _ = tasks[mission_page - 1]
            font.draw_text(font.fit(head, body_size + 3, text_w, True), text_x, y, body_size + 3, PINK, True)
            y += body_size + 11
        else:
            body = intro
        row_h = min(31, max(19, height // 23))
        list_y = bottom - (len(tasks) + 1) * row_h - 21
        available = max(2, (list_y - y - 5) // (body_size + 4))
        lines = [line for p in body.splitlines() for line in font.wrap(p, body_size, text_w)]
        for line in lines[:available]:
            font.draw_text(line, text_x, y, body_size, PALE)
            y += body_size + 4
        active_step = missions.active["index"] if missions.active and missions.active["id"] == key else None
        if mode not in ("choice", "abandon"):
            for i, label in enumerate(["Вовед", *(step[0] for step in tasks)]):
                selected = i == mission_page
                done = active_step is not None and 0 < i <= active_step
                rect = rl.Rectangle(text_x, list_y, text_w, row_h - 2)
                over = rl.check_collision_point_rec(font.pointer(), rect)
                rl.draw_rectangle_rec(rect, rl.Color(86, 27, 75, 235) if selected or over else rl.Color(34, 13, 36, 210))
                if selected:
                    rl.draw_rectangle(text_x, list_y, 3, row_h - 2, PINK)
                prefix = "✓  " if done else (f"{i}.  " if i else "")
                font.draw_text(font.fit(prefix + label, row_size, text_w - 20), text_x + 9, list_y + 2,
                               row_size, PINK if selected else PALE, selected)
                if over and font.clicked():
                    missions.page = i
                list_y += row_h
            if font.key_pressed(rl.KEY_LEFT):
                missions.page = max(0, mission_page - 1)
            if font.key_pressed(rl.KEY_RIGHT):
                missions.page = min(len(tasks), mission_page + 1)
        yes, no = font.key_pressed(rl.KEY_ENTER), font.key_pressed(rl.KEY_ESCAPE)
        rep_w = min(176, max(126, width // 6))
        rep_x = width - text_x - rep_w
        avail_w = max(200, rep_x - text_x - 16)
        first = min(255, (avail_w - 12) // 2)
        second_x = text_x + first + 12
        repeat = button("Повтори  [R]", rep_x, bottom, rep_w, 40) or font.key_pressed(rl.KEY_R)
        if mode == "offer":
            if button("Прифати", text_x, bottom, first, 40, primary=True) or yes:
                missions.accept(key)
            elif button("Одбиј", second_x, bottom, first, 40) or no:
                missions.modal = None
        elif mode == "review":
            if button("Продолжи", text_x, bottom, first, 40, primary=True) or yes or no:
                missions.modal = None
            elif button("Прекини ја мисијата", second_x, bottom, first, 40):
                missions.open("abandon", key, mission_page)
        elif mode == "abandon":
            font.draw_text("Понудата ќе се повлече." if missions.active.get("committed")
                           else "Можеш пак да ја прифатиш понудата.",
                           text_x, bottom - 38, 18, PALE, True)
            if button("Прекини", text_x, bottom, first, 40) or yes:
                missions.fail(sim)
            elif button("Назад", second_x, bottom, first, 40, primary=True) or no:
                missions.review()
        else:
            for i, label in enumerate(tasks[mission_page - 1][2]):
                w = min(500, avail_w)
                if button(f"{i + 1}. {label}", text_x, bottom - (1 - i) * 46, w, 41, primary=i == 0) or (
                        font.key_pressed((rl.KEY_ONE, rl.KEY_TWO)[i])):
                    missions.choose(sim, i)
                    break
            if missions.notice_time > 0 and missions.notice:
                font.draw_text(missions.notice, text_x, bottom - 80, 18, PINK, True)
            if no:
                missions.modal = None
        return repeat


def hud(missions, sw, sh, button_x, show_map, gps_avail=False, gps_on=False):
    if not missions.enabled or show_map:
        return False, False
    if missions.notice_time > 0:
        w = font.measure_text(missions.notice, 19, True) + 30
        rl.draw_rectangle((sw - w) // 2, sh - 105, w, 35, DARK)
        font.draw_text(missions.notice, (sw - w) // 2 + 15, sh - 98, 19, PALE, True)
    if missions.multiplier > 1.0:
        label = f"×{missions.multiplier:,.2f} ден."
        w = font.measure_text(label, 15, True)
        font.draw_text(label, max(12, button_x + (140 - w) // 2), 58, 15, PALE, True)
    if not missions.active:
        return False, False
    task = missions.step()
    run = missions.active
    if task["kind"] in ("race", "tail") and "remaining" in run:
        count = f"  {run.get('gate', 0) + 1}/{len(task['route'])}" if task["kind"] == "race" else ""
        font.draw_text(f"{math.ceil(run['remaining'])} сек.{count}", sw // 2 - 40, 90, 23, PINK, True)
    if (meter := missions.meter()):
        pos, center, score, shots = meter
        x, y, width = sw // 2 - 130, sh - 150, 260
        target = 2 if task["kind"] == "warmup" else (11 if run.get("route") else 9)
        font.draw_text(f"{score} / {target}      Space" + (f"     {shots}/6" if task["kind"] == "basket" else ""),
                       x, y - 28, 20, PALE, True)
        rl.draw_rectangle(x, y, width, 22, DARK)
        rl.draw_rectangle(int(x + width * (center - .30)), y, int(width * .60), 22, rl.Color(132, 44, 113, 255))
        rl.draw_rectangle(int(x + width * (center - .16)), y, int(width * .32), 22, PINK)
        rl.draw_rectangle(int(x + width * pos) - 2, y - 3, 4, 28, rl.WHITE)
    gps_hit = False
    if gps_avail:
        gps_lbl = "GPS: ВКЛ  [G]" if gps_on else "GPS рута  [G]"
        gps_w = max(132, font.measure_text(gps_lbl, 17, True) + 24)
        gps_hit = button(gps_lbl, max(10, button_x - gps_w - 8), 8, gps_w, 44, 17, primary=gps_on)
    return button("Мисија  [K]", max(10, button_x), 8, 140, 44, 19, primary=True), gps_hit
