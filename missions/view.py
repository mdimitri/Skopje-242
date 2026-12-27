"""Mission screens, 3D search/parking cues, puzzle modal, and interactive micro-game HUD."""

import math
from collections import OrderedDict

import font
import poster
import pyray as rl

from .challenges import quest_challenge
from .logic import ART, distance
from . import cases, caseview

PINK = rl.Color(255, 91, 211, 255)
PALE = rl.Color(255, 233, 248, 255)
MUTED = rl.Color(215, 187, 209, 255)
DARK = rl.Color(33, 12, 31, 255)
GOLD = rl.Color(255, 212, 74, 255)
GREEN = rl.Color(82, 232, 134, 255)
RED = rl.Color(255, 86, 86, 255)
AMBER = rl.Color(255, 176, 62, 255)


def button(label, x, y, w, h, size=18, primary=False, dimmed=False):
    over = rl.check_collision_point_rec(font.pointer(), rl.Rectangle(x, y, w, h))
    if dimmed:
        bg = rl.Color(42, 24, 38, 220)
        fg = MUTED
    else:
        bg = PINK if (primary or over) else DARK
        fg = DARK if (primary or over) else PALE
    rl.draw_rectangle(x, y, w, h, bg)
    if bg != PINK:
        rl.draw_rectangle_lines(x, y, w, h, rl.Color(169, 69, 139, 170 if dimmed else 255))
    caption = font.fit(label, size, w - 16, True)
    font.draw_text(caption, x + (w - font.measure_text(caption, size, True)) // 2,
                   y + (h - size) // 2, size, fg, True)
    return over and font.clicked()


def star(x, y, radius, color=PINK):
    vertices = [rl.Vector2(x + math.cos(i * math.pi / 4) * radius * (1 if i % 2 == 0 else .30),
                           y + math.sin(i * math.pi / 4) * radius * (1 if i % 2 == 0 else .30))
                for i in range(8)]
    center = rl.Vector2(x, y)
    for i in range(8):
        rl.draw_triangle(center, vertices[(i + 1) % 8], vertices[i], color)


def map_pins(missions, project, inside, radius, offers=True):
    for at in missions.pins() if offers else ():
        x, y = project(*at[:2])
        if inside(x, y):
            star(x, y, radius + 1.8, DARK)
            star(x, y, radius)
    if (sz := missions.search_zone()) is not None:
        x, y = project(sz["cx"], sz["cy"])
        ex, ey = project(sz["cx"] + sz["radius"], sz["cy"])
        r_px = max(radius * 2.1, min(42.0, math.hypot(ex - x, ey - y)))
        if inside(x, y):
            rl.draw_circle(int(x), int(y), r_px, rl.Color(255, 91, 211, 48))
            rl.draw_ring(rl.Vector2(x, y), max(1.0, r_px - 2.2), r_px, 0, 360, 24, PINK)
    elif (at := missions.destination()):
        x, y = project(*at[:2])
        if inside(x, y):
            rl.draw_circle(int(x), int(y), radius + 2, DARK)
            rl.draw_ring(rl.Vector2(x, y), radius * .55, radius, 0, 360, 12, PINK)


def contact_meshes(missions, rect, time):
    """Return pose tuples for the existing pedestrian renderer and draw nearby 3D quest props/zones."""
    import vehicles
    x0, y0, x1, y1 = rect
    world = missions.world
    case = missions.active and missions.active.get("case")
    if case and case.get("flying"):
        from . import pigeon
        return pigeon.scene(case, world)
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
    sz = missions.search_zone()
    if task and sz is not None:
        # Draw search zone perimeter ring on ground
        cx, cy, rad = sz["cx"], sz["cy"], sz["radius"]
        if x0 - rad < cx < x1 + rad and y0 - rad < cy < y1 + rad:
            ch = world.ground_y(cx, cy)
            rl.draw_circle_3d(rl.Vector3(cx, ch + 0.06, cy), rad, rl.Vector3(1, 0, 0), 90,
                              rl.Color(255, 76, 200, int(110 + pulse * 60)))
            rl.draw_circle_3d(rl.Vector3(cx, ch + 0.06, cy), max(1.0, rad - 0.35), rl.Vector3(1, 0, 0), 90,
                              rl.Color(255, 160, 232, int(60 + pulse * 45)))
        # Draw all search candidates (real + decoys)
        kind = task["kind"]
        from .items import get_model, item_for_task, world_scale
        item_id = item_for_task(missions.active["id"], missions.active["index"], task)
        if not item_id:
            item_id = "tape" if kind == "hold" else "car_part"
        model = get_model(item_id)
        sc = world_scale(item_id)
        for ci, cand in enumerate(sz["candidates"]):
            ux, uy = cand["x"], cand["y"]
            if not (x0 < ux < x1 and y0 < uy < y1):
                continue
            uh = world.ground_y(ux, uy)
            checked = cand["checked"]
            if model is not None:
                bob = 0.14 if checked else (0.22 + 0.08 * math.sin(time * 2.8 + ci))
                tint = rl.Color(120, 110, 120, 160) if checked else rl.WHITE
                ang = 0.0 if checked else math.degrees(time * 1.35 + ci * 1.1)
                rl.draw_model_ex(model, rl.Vector3(ux, uh + bob, uy),
                                 rl.Vector3(0, 1, 0), ang, rl.Vector3(sc, sc, sc), tint)
            else:
                col = rl.Color(85, 72, 78, 175) if checked else rl.Color(156, 98, 128, 255)
                rl.draw_cube(rl.Vector3(ux, uh + 0.25, uy), 0.52, 0.46, 0.36, col)
            if not checked:
                centers.append((ux, uy, uh, False))
    elif task and (at := missions.real_destination()):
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
                from .items import get_model
                prop = {"48": "bumper", "33": "panel", "11": "panel",
                        "14": "sapling", "47": "sapling", "24": "crate"}.get(
                            missions.active["id"], "panel" if target else "desk")
                rl.draw_model(get_model(prop), rl.Vector3(x,height,y), 1.0, rl.WHITE)
                if target:
                    rl.draw_cube_wires(rl.Vector3(x, height + .58, y), .84, 1.18, .34, PINK)
                    centers.append((x, y, height, False))

    # Draw 3D precision parking bay rings when active
    if (bay := missions.precision_bay()) is not None:
        bx, by, tight_r, _ = bay
        if x0 - 20 < bx < x1 + 20 and y0 - 20 < by < y1 + 20:
            bh = world.ground_y(bx, by)
            c = rl.Vector3(bx, bh + 0.055, by)
            rl.draw_circle_3d(c, tight_r, rl.Vector3(1, 0, 0), 90,
                              rl.Color(82, 232, 134, int(155 + pulse * 80)))
            rl.draw_circle_3d(c, tight_r * 0.62, rl.Vector3(1, 0, 0), 90,
                              rl.Color(255, 212, 74, int(115 + pulse * 65)))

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

    # Floating inspection labels above search-zone candidates when nearby
    if (sz := missions.search_zone()) is not None:
        for cand in sz["candidates"]:
            if cand["checked"]:
                continue
            cx, cy = cand["x"], cand["y"]
            d = distance(pos, (cx, cy))
            if d > 18.0:
                continue
            wz = missions.world.ground_y(cx, cy) + 1.15
            viewing = ((cx - camera.position.x) * (camera.target.x - camera.position.x)
                       + (cy - camera.position.z) * (camera.target.z - camera.position.z)
                       + (wz - camera.position.y) * (camera.target.y - camera.position.y))
            if viewing <= 0:
                continue
            q = rl.get_world_to_screen(rl.Vector3(cx, wz, cy), camera)
            if 20 < q.x < width - 20 and 20 < q.y < height - 20:
                lbl = cand["label"]
                tw = font.measure_text(lbl, 15, True)
                bx, by = int(q.x - tw / 2 - 8), int(q.y - 16)
                rl.draw_rectangle(bx, by, tw + 16, 24, rl.Color(28, 10, 28, 210))
                rl.draw_rectangle_lines(bx, by, tw + 16, 24, GOLD if d <= 4.6 else PINK)
                font.draw_text(lbl, bx + 8, by + 4, 15, GOLD if d <= 4.6 else PALE, True)


class Briefing:
    def __init__(self):
        self.images = OrderedDict()

    def texture(self, key, page=None):
        path = ART / key / f"{page}.jpg" if page is not None else ART / f"{key}.png"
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

    def _draw_puzzle(self, missions, sim, width, height, text_x, text_w, y, bottom):
        puz = missions.active["puzzle"]
        # Clues box
        font.draw_text(font.fit(puz["title"], 26, text_w, True), text_x, y, 26, GOLD, True)
        y += 34
        clue_lines = []
        for c in puz["clues"]:
            wrapped = font.wrap("• " + c, 17, text_w - 20)
            clue_lines.extend(wrapped)
        box_h = min(195, max(54, len(clue_lines) * 21 + 18))
        rl.draw_rectangle(text_x, y, text_w, box_h, rl.Color(26, 10, 28, 225))
        rl.draw_rectangle_lines(text_x, y, text_w, box_h, rl.Color(196, 86, 165, 220))
        cy = y + 9
        for line in clue_lines[: max(2, (box_h - 14) // 21)]:
            font.draw_text(line, text_x + 10, cy, 17, PALE)
            cy += 21
        y += box_h + 14
        # Question
        for qline in font.wrap(puz["question"], 20, text_w):
            font.draw_text(qline, text_x, y, 20, PINK, True)
            y += 24
        y += 8
        # Feedback on wrong attempt
        if puz.get("feedback"):
            for fline in font.wrap(puz["feedback"], 16, text_w):
                font.draw_text(fline, text_x, y, 16, AMBER, True)
                y += 20
        # 3 Answer buttons
        rep_w = min(176, max(126, width // 6))
        avail_w = max(240, min(620, width - text_x * 2 - rep_w - 18))
        keys = (rl.KEY_ONE, rl.KEY_TWO, rl.KEY_THREE)
        n = len(puz["options"])
        start_y = max(y + 8, bottom - (n - 1) * 48)
        for i, opt in enumerate(puz["options"]):
            tried = i in puz["tried"]
            by = start_y + i * 48
            lbl = f"{i + 1}. {opt}"
            if button(lbl, text_x, by, avail_w, 42, size=16, primary=False, dimmed=tried) or (
                    i < len(keys) and font.key_pressed(keys[i])):
                missions.answer_puzzle(sim, i)
                break
        if font.key_pressed(rl.KEY_ESCAPE):
            missions.modal = None

    def draw(self, missions, sim, width, height):
        mode, key, (title, intro, tasks) = missions.modal
        if mode == "case":
            caseview.draw(self, missions, width, height)
            return False
        quest = missions.catalog[key]
        mission_page = missions.page
        text_x = max(24, width // 28)
        panel_w = min(680, int(width * .56))
        text_w = panel_w - text_x - 20
        title_size = max(26, min(58, height // 15))
        body_size = max(14, min(23, height // 31))
        row_size = max(14, min(19, height // 33))
        bottom = height - max(53, height // 12)
        rl.clear_background(DARK)
        if (image := self.texture(key, mission_page)) is not None:
            poster.draw_fit(image, 0, 0, width, height, cover=True)
        rl.draw_rectangle_gradient_h(0, 0, min(width, panel_w + width // 5), height,
                                     rl.Color(21, 6, 21, 255), rl.Color(31, 8, 29, 12))
        rl.draw_rectangle_gradient_v(0, height - 150, width, 150,
                                     rl.Color(24, 6, 21, 0), rl.Color(23, 6, 22, 250))
        rl.draw_rectangle(text_x, 27, 38, 4, PINK)
        font.draw_text(quest["hood"].upper(), text_x + 50, 20, 17, PINK, True)
        font.draw_text(font.fit(title, title_size, text_w, "cond"), text_x, 45, title_size, PALE, "cond")
        y = 55 + title_size
        for i in range(3):
            star(text_x + 9 + i * 22, y + 13, 8, PINK if i < quest["difficulty"] else MUTED)
        mult = missions.next_multiplier(quest)
        cash = round(quest["cash"] * mult)
        reward = f"Основа {cash:,} ден.     ×{mult:g}"
        font.draw_text(reward, text_x + 74, y + 3, 18, PALE, True)
        y += 32

        rep_w = min(176, max(126, width // 6))
        rep_x = width - text_x - rep_w
        repeat = button("Повтори  [R]", rep_x, bottom, rep_w, 40) or font.key_pressed(rl.KEY_R)

        if mode == "puzzle" and missions.active and missions.active.get("puzzle"):
            self._draw_puzzle(missions, sim, width, height, text_x, text_w, y, bottom)
            return repeat

        if (mhint := quest_challenge(key).get("mastery_hint")):
            font.draw_text(font.fit(f"★ Мајсторство (+25%): {mhint}", 15, text_w), text_x, y, 15, GOLD)
            y += 21
        if any(step.get("one_shot") or step["kind"] == "basket" for step in quest["tasks"]):
            line = "Една шанса по почетокот на клучната задача."
            font.draw_text(font.fit(line, 15, text_w), text_x, y, 15, MUTED)
            y += 20
        if quest.get("item"):
            from actors import WEAPONS
            font.draw_text(f"Опрема за награда  ·  {WEAPONS[quest['item']][0]}", text_x, y, 15, MUTED)
            y += 20
        if mission_page:
            head, body, _ = tasks[mission_page - 1]
            font.draw_text(font.fit(head, body_size + 3, text_w, True), text_x, y, body_size + 3, PINK, True)
            y += body_size + 10
        else:
            body = intro
            scene = cases.CASES[key][0]
            sx = panel_w + 12
            sw = width - sx - text_x
            side = min(sw//3, height//6)
            sy = bottom-side-24
            rl.draw_rectangle(sx,sy,sw,side,DARK)
            caseview.tile(self.texture("stories"), list(cases.SCENES).index(scene),sx,sy,side)
            caseview.label(cases.THREADS[scene][0],sx+side+10,sy,sw-side-16,side//2,20,GOLD,True)
            caseview.label(f"Решени: {missions.case_count(scene)}   /   Избор по 3, расплет по 6",
                           sx+side+10,sy+side//2,sw-side-16,side//2,16,PALE)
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
        avail_w = max(200, rep_x - text_x - 16)
        first = min(255, (avail_w - 12) // 2)
        second_x = text_x + first + 12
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
            badges = missions.choice_badges() or ["", ""]
            for i, label in enumerate(tasks[mission_page - 1][2]):
                w = min(560, avail_w)
                badge = f"  [{badges[i]}]" if i < len(badges) and badges[i] else ""
                if button(f"{i + 1}. {label}{badge}", text_x, bottom - (1 - i) * 48, w, 42, size=16, primary=i == 0) or (
                        font.key_pressed((rl.KEY_ONE, rl.KEY_TWO)[i])):
                    missions.choose(sim, i)
                    break
            if missions.notice_time > 0 and missions.notice:
                font.draw_text(missions.notice, text_x, bottom - 84, 18, PINK, True)
            if no:
                missions.modal = None
        return repeat


def _draw_debrief_card(debrief, sw):
    cw, ch = min(520, sw - 40), 174 if debrief.get("ending") else 118
    cx, cy = (sw - cw) // 2, 74
    rl.draw_rectangle(cx, cy, cw, ch, rl.Color(26, 9, 28, 240))
    rank = debrief["rank"]
    rcol = GOLD if rank == "S" else (PINK if rank == "A" else MUTED)
    rl.draw_rectangle_lines(cx, cy, cw, ch, rcol)
    # Rank emblem on left
    rl.draw_rectangle(cx + 12, cy + 14, 74, 90, rl.Color(48, 16, 46, 240))
    rl.draw_rectangle_lines(cx + 12, cy + 14, 74, 90, rcol)
    font.draw_text(rank, cx + 34, cy + 24, 48, rcol, True)
    font.draw_text("РАНГ", cx + 27, cy + 78, 14, PALE, True)
    tx = cx + 102
    font.draw_text(font.fit(f"{debrief['title']}  —  {debrief['rank_line']}", 19, cw - 116, True),
                   tx, cy + 14, 19, PALE, True)
    bonus_str = f"  (+{debrief['mastery_pct']}% мајсторство)" if debrief["mastery_pct"] else ""
    rep_str = f"  (+{debrief['rep_pct']}% углед)" if debrief["rep_pct"] else ""
    font.draw_text(font.fit(f"+{debrief['cash']:,} ден.{bonus_str}{rep_str}   ×{debrief['multiplier']:,.2f}",
                            17, cw - 116, True), tx, cy + 44, 17, GOLD, True)
    rep_line = (f"Образ: {debrief['honor']}   ·   Врски: {debrief['hustle']}"
                f"   ·   Завршени: {debrief['done_count']}/50 (S: {debrief['s_count']})")
    font.draw_text(font.fit(rep_line, 15, cw - 116), tx, cy + 74, 15, MUTED)
    if debrief.get("ending"):
        caseview.label(debrief["ending"],cx+12,cy+105,cw-24,60,17,GOLD,True)


def _draw_minigame_hud(mg, sw, sh):
    kind = mg["kind"]
    bw = min(460, sw - 40)
    bx = (sw - bw) // 2
    by = sh - 210
    if kind == "steady":
        rl.draw_rectangle(bx, by, bw, 92, rl.Color(26, 9, 28, 232))
        rl.draw_rectangle_lines(bx, by, bw, 92, PINK)
        font.draw_text(font.fit(mg["prompt"], 16, bw - 20, True), bx + 10, by + 8, 16, PALE, True)
        gx, gy, gw, gh = bx + 16, by + 36, bw - 32, 22
        rl.draw_rectangle(gx, gy, gw, gh, DARK)
        lo, hi = mg["band"]
        rl.draw_rectangle(int(gx + gw * lo), gy, int(gw * (hi - lo)), gh, rl.Color(48, 168, 92, 210))
        nx = int(gx + gw * mg["val"])
        rl.draw_rectangle(nx - 3, gy - 3, 6, gh + 6, rl.WHITE)
        pf = min(1.0, mg["prog"] / max(0.1, mg["duration"]))
        rl.draw_rectangle(gx, by + 68, gw, 12, DARK)
        rl.draw_rectangle(gx, by + 68, int(gw * pf), 12, GREEN if lo <= mg["val"] <= hi else GOLD)
    elif kind == "spotter":
        rl.draw_rectangle(bx, by, bw, 102, rl.Color(26, 9, 28, 235))
        rl.draw_rectangle_lines(bx, by, bw, 102, GOLD)
        font.draw_text(font.fit(mg["prompt"], 16, bw - 20, True), bx + 10, by + 8, 16, GOLD, True)
        cur = mg["passers"][mg["idx"]]
        is_t = cur == mg["target"]
        rl.draw_rectangle(bx + 14, by + 34, bw - 28, 36, rl.Color(74, 24, 68, 235))
        rl.draw_rectangle_lines(bx + 14, by + 34, bw - 28, 36, PINK)
        font.draw_text(font.fit(f"Пред тебе:  {cur}", 18, bw - 44, True), bx + 22, by + 42, 18, PALE, True)
        frac = (mg["t"] % mg["step_s"]) / max(0.1, mg["step_s"])
        rl.draw_rectangle(bx + 14, by + 78, bw - 28, 10, DARK)
        rl.draw_rectangle(bx + 14, by + 78, int((bw - 28) * (1.0 - frac)), 10, GREEN if is_t else PINK)
    elif kind == "wires":
        rl.draw_rectangle(bx, by - 24, bw, 128, rl.Color(26, 9, 28, 238))
        rl.draw_rectangle_lines(bx, by - 24, bw, 128, PINK)
        font.draw_text(font.fit(mg["prompt"], 15, bw - 20, True), bx + 10, by - 16, 15, GOLD, True)
        cw = (bw - 36) // 3
        for i in range(3):
            sx = bx + 12 + i * (cw + 6)
            sy = by + 12
            on = mg["state"][i]
            col = rl.Color(34, 128, 72, 235) if on else rl.Color(44, 20, 42, 235)
            rl.draw_rectangle(sx, sy, cw, 44, col)
            rl.draw_rectangle_lines(sx, sy, cw, 44, GREEN if on else MUTED)
            font.draw_text(font.fit(mg["labels"][i], 13, cw - 10, True), sx + 6, sy + 5, 13, PALE, True)
            font.draw_text("ВКЛ" if on else "ИСКЛ", sx + 6, sy + 24, 13, GOLD if on else MUTED, True)
            if rl.check_collision_point_rec(font.pointer(), rl.Rectangle(sx, sy, cw, 44)) and font.clicked():
                mg["state"][i] = not mg["state"][i]
        font.draw_text(font.fit(mg["status"], 14, bw - 20), bx + 10, by + 64, 14, PALE)
        font.draw_text("[1][2][3] Префрли  ·  [Space] Тестирај коло", bx + 10, by + 84, 14, PINK, True)
    elif kind == "tension":
        watching = bool(mg.get("watching"))
        rl.draw_rectangle(bx, by, bw, 96, rl.Color(26, 9, 28, 235))
        rl.draw_rectangle_lines(bx, by, bw, 96, RED if watching else GREEN)
        font.draw_text(font.fit(mg["prompt"], 15, bw - 20, True), bx + 10, by + 8, 15, PALE, True)
        st_lbl = "ГЛЕДААТ! ПУШТИ [Space]!" if watching else "ЧИСТО — Држи [Space]!"
        font.draw_text(st_lbl, bx + 14, by + 34, 19, RED if watching else GREEN, True)
        pf = min(1.0, mg["prog"] / max(0.1, mg["duration"]))
        rl.draw_rectangle(bx + 14, by + 64, bw - 28, 16, DARK)
        rl.draw_rectangle(bx + 14, by + 64, int((bw - 28) * pf), 16, RED if watching else GREEN)


def hud(missions, sw, sh, button_x, show_map, gps_avail=False, gps_on=False, sim=None):
    if not missions.enabled or show_map:
        return False, False
    if missions.debrief is not None and missions.debrief_time > 0:
        _draw_debrief_card(missions.debrief, sw)
    if missions.notice_time > 0:
        w = font.measure_text(missions.notice, 18, True) + 30
        rl.draw_rectangle((sw - w) // 2, sh - 108, w, 35, DARK)
        rl.draw_rectangle_lines((sw - w) // 2, sh - 108, w, 35, PINK)
        font.draw_text(missions.notice, (sw - w) // 2 + 15, sh - 100, 18, PALE, True)
    if missions.multiplier > 1.0 or missions.honor != 0 or missions.hustle != 0:
        parts = []
        if missions.multiplier > 1.0:
            parts.append(f"×{missions.multiplier:,.2f} ден.")
        if missions.honor or missions.hustle:
            parts.append(f"Образ {missions.honor} · Врски {missions.hustle}")
        label = "   ".join(parts)
        w = font.measure_text(label, 14, True)
        font.draw_text(label, max(12, min(sw - w - 12, button_x + (140 - w) // 2)), 58, 14, PALE, True)
    if not missions.active:
        return False, False

    task = missions.step()
    run = missions.active
    spec = missions.step_challenge()

    if task["kind"] in ("race", "tail") and "remaining" in run:
        count = f"  {run.get('gate', 0) + 1}/{len(task['route'])}" if task["kind"] == "race" else ""
        font.draw_text(f"{math.ceil(run['remaining'])} сек.{count}", sw // 2 - 48, 90, 23, PINK, True)

    # Search zone HUD banner & acoustic/signal homing meter
    if (sz := missions.search_zone()) is not None and sim is not None:
        pos = sim.focus()[:2]
        if missions.in_search_zone(pos):
            lbl = f"ЗОНА ЗА ПРЕБАРУВАЊЕ:  {sz['prompt']}"
            lw = min(sw - 40, font.measure_text(lbl, 16, True) + 28)
            lx = (sw - lw) // 2
            rl.draw_rectangle(lx, 86, lw, 30, rl.Color(30, 10, 30, 225))
            rl.draw_rectangle_lines(lx, 86, lw, 30, GOLD)
            font.draw_text(font.fit(lbl, 16, lw - 16, True), lx + 12, 92, 16, GOLD, True)
        if (hs := missions.homing_signal(pos)) is not None:
            _hk, strength, caption = hs
            hw = 280
            hx, hy = (sw - hw) // 2, 122
            rl.draw_rectangle(hx, hy, hw, 42, rl.Color(26, 9, 28, 225))
            rl.draw_rectangle_lines(hx, hy, hw, 42, PINK)
            font.draw_text(font.fit(caption, 14, hw - 16, True), hx + 8, hy + 5, 14, PALE, True)
            rl.draw_rectangle(hx + 8, hy + 25, hw - 16, 10, DARK)
            scol = GREEN if strength > 0.72 else (GOLD if strength > 0.4 else PINK)
            rl.draw_rectangle(hx + 8, hy + 25, int((hw - 16) * strength), 10, scol)

    # Driving telemetry HUD (cargo stability, engine temp, diagnostic checklist, precision bay)
    ty = 122
    if "cargo" in run and spec and (spec["kind"] in ("fragile", "fragile_park", "taxi_mood") or spec.get("fragile")):
        cval = max(0.0, min(100.0, float(run["cargo"])))
        lbl = "Удобност" if spec["kind"] == "taxi_mood" else "Товар"
        bw = 240
        bx = (sw - bw) // 2
        rl.draw_rectangle(bx, ty, bw, 36, rl.Color(26, 9, 28, 225))
        ccol = GREEN if cval >= 80 else (AMBER if cval >= 50 else RED)
        rl.draw_rectangle_lines(bx, ty, bw, 36, ccol)
        font.draw_text(f"{lbl}: {int(round(cval))}%", bx + 10, ty + 4, 15, PALE, True)
        rl.draw_rectangle(bx + 10, ty + 22, bw - 20, 8, DARK)
        rl.draw_rectangle(bx + 10, ty + 22, int((bw - 20) * (cval / 100.0)), 8, ccol)
        ty += 42

    if "heat" in run and spec and spec["kind"] == "overheat" and run.get("chased"):
        heat = float(run["heat"])
        sput = run.get("sputter", 0.0) > 0.0
        bw = 250
        bx = (sw - bw) // 2
        rl.draw_rectangle(bx, ty, bw, 36, rl.Color(26, 9, 28, 230))
        hcol = RED if (sput or heat >= 88) else (AMBER if heat >= 70 else GREEN)
        rl.draw_rectangle_lines(bx, ty, bw, 36, hcol)
        txt = "МОТОРОТ ТРОКИРА! Пушти гас!" if sput else f"Мотор: {int(round(heat))}°C"
        font.draw_text(txt, bx + 10, ty + 4, 15, hcol if sput else PALE, True)
        rl.draw_rectangle(bx + 10, ty + 22, bw - 20, 8, DARK)
        rl.draw_rectangle(bx + 10, ty + 22, int((bw - 20) * min(1.0, max(0.0, (heat - 35.0) / 65.0))), 8, hcol)
        ty += 42

    if "diag" in run and spec and spec["kind"] == "diag_test":
        d = run["diag"]
        line = (f"{'✓' if d['speed'] else '○'} Брзина >40   "
                f"{'✓' if d['brake'] else '○'} Остро кочење   "
                f"{'✓' if d['turn'] else '○'} Кривина")
        dw = font.measure_text(line, 16, True) + 24
        dx = (sw - dw) // 2
        rl.draw_rectangle(dx, ty, dw, 32, rl.Color(26, 9, 28, 230))
        rl.draw_rectangle_lines(dx, ty, dw, 32, GREEN if all(d.values()) else GOLD)
        font.draw_text(line, dx + 12, ty + 7, 16, GREEN if all(d.values()) else PALE, True)
        ty += 38

    if (bay := missions.precision_bay()) is not None and sim is not None:
        if distance(sim.focus()[:2], (bay[0], bay[1])) <= 42.0:
            blbl = f"★ {bay[3]}  (зелен круг = +250 ден.)"
            bw = font.measure_text(blbl, 15, True) + 22
            bx = (sw - bw) // 2
            rl.draw_rectangle(bx, ty, bw, 28, rl.Color(26, 9, 28, 215))
            rl.draw_rectangle_lines(bx, ty, bw, 28, GREEN)
            font.draw_text(blbl, bx + 11, ty + 6, 15, GREEN, True)

    # Active micro-game panel
    if (mg := missions.active_minigame()) is not None:
        _draw_minigame_hud(mg, sw, sh)

    # Upgraded Basketball HUD
    if (meter := missions.meter()):
        pos, center, score, shots = meter
        x, y, width = sw // 2 - 135, sh - 155, 270
        target = 2 if task["kind"] == "warmup" else (11 if run.get("route") else 9)
        font.draw_text(f"{score} / {target}      Space" + (f"     {shots}/6" if task["kind"] == "basket" else ""),
                       x, y - 28, 20, PALE, True)
        rl.draw_rectangle(x, y, width, 22, DARK)
        w3, w2 = (0.22, 0.38) if (task["kind"] == "basket" and run.get("route") and run.get("passed")) else (0.16, 0.30)
        rl.draw_rectangle(int(x + width * max(0.0, center - w2)), y, int(width * min(1.0, w2 * 2)), 22, rl.Color(132, 44, 113, 255))
        rl.draw_rectangle(int(x + width * max(0.0, center - w3)), y, int(width * min(1.0, w3 * 2)), 22, GREEN if run.get("passed") else PINK)
        rl.draw_rectangle(int(x + width * pos) - 2, y - 3, 4, 28, rl.WHITE)
        if task["kind"] == "basket":
            if not run.get("route"):
                susp = float(run.get("suspicion", 0.0))
                font.draw_text(f"Сомнеж од осми: {int(susp)}%", x, y + 28, 14, AMBER if susp >= 40 else MUTED, True)
                rl.draw_rectangle(x, y + 46, width, 8, DARK)
                rl.draw_rectangle(x, y + 46, int(width * min(1.0, susp / 100.0)), 8, RED if susp >= 70 else AMBER)
            else:
                hint = "Чист шут — ШУТИРАЈ!" if run.get("passed") else "[E] Додај му на соиграч за поширока зона"
                font.draw_text(hint, x, y + 28, 14, GREEN if run.get("passed") else GOLD, True)

    gps_hit = False
    if gps_avail:
        gps_lbl = "GPS: ВКЛ  [G]" if gps_on else "GPS рута  [G]"
        gps_w = max(132, font.measure_text(gps_lbl, 17, True) + 24)
        gps_hit = button(gps_lbl, max(10, button_x - gps_w - 8), 8, gps_w, 44, 17, primary=gps_on)
    return button("Мисија  [K]", max(10, button_x), 8, 140, 44, 19, primary=True), gps_hit
