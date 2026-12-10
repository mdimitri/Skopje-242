"""The reel scripts.  Shots are measured in beats of the reel's song, texts too (from beat, to beat)."""
import json
import math
import os
import random

import animals
import characters
import dogs
import mall
import mapfx
import rig
from shots import R, Shot, action, holo, car, common, drone, fly, garage, hero_orbit, lineup, ramp, rooftop, span, timed

HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, "music.json"), encoding="utf-8") as f:
    MUSIC = json.load(f)


class Reel:
    def __init__(self, name, track, shots, texts, end_line, look="day", seed=1, take=0, game_lufs=-25.0,
                 music_gain=1.0, punch=True):
        self.name, self.shots, self.end_line, self.look, self.seed = name, shots, end_line, look, seed
        self.game_lufs, self.music_gain, self.punch = game_lufs, music_gain, punch
        files = sorted(k for k in MUSIC if k.split("/")[-1].startswith(track + " ("))
        self.music = files[take % len(files)]
        info = MUSIC[self.music]
        self.music_start, beat = info["start"], 60.0 / info["bpm"]
        done = 0.0
        for s in shots:
            a, done = done, done + s.beats * beat
            s.dur = (round(done * 30) - round(a * 30)) / 30.0
        self.texts = [(b0 * beat, None if b1 is None else b1 * beat, text, style) for b0, b1, text, style in texts]
        self.seconds = done


# places (world metres, +x east, +y south)
STATUE, PORTA, BRIDGE, CROSS = (287, 153), (365, 315), (433, 20), (-2779, 3570)
QUAY, ART_BRIDGE, KALE, BAZAAR, MOTHER = (400, 100), (656, 174), (486, -394), (786, -376), (636, 31)
SQUARE, KARPOS, BOULEVARD = (321, 202), (-2142, 153), (-1500, 100)

REELS = {}


def reel(fn):
    REELS[fn.__name__] = fn
    return fn


@reel
def r01():
    return Reel("Ова_е_Скопје", "Мојот град, мој ритам", [
        drone(4, STATUE, a=(75, 100), dist=(48, 28), height=(5, 13), look=(14, 13), fov=58, hour=18.3),
        drone(4, BRIDGE, a=(156, 142), dist=(95, 66), height=(32, 18), look=2, hour=18.3),
        drone(4, PORTA, a=(105, 82), dist=(52, 40), height=(2, 5), look=(9, 11), fov=62, hour=18.3, env=dict(traffic=0.0), cars=0,
              tick=lambda d, t, dt: rig.empty_road(d, *PORTA)),
        car(4, 0, STATUE, 180, 13, "chase", color=0, hour=18.0),
        car(4, 87, SQUARE, 90, 9, "front", hour=18.1),
        drone(4, SQUARE, a=(40, 75), dist=(95, 75), height=(120, 95), look=0, hour=18.2),
        drone(4, CROSS, a=(55, 85), dist=(80, 62), height=(8, 20), look=(34, 36), fov=62, hour=18.3),
        car(4, 4, KARPOS, 0, 15, "front", color=2, hour=18.1),
        hero_orbit(4, 0, (300, 215), face=100, a=(-50, 0), dist=(3.6, 2.4), hour=18.2),
        drone(8, STATUE, a=(110, 60), dist=(45, 70), height=(18, 50), look=(10, 4), hour=18.4),
    ], [
        (0, 4, "Ова не е *Лондон*.", "hook"),
        (4, 8, "Ни *Лос Анџелес*.", "hook"),
        (8, 12, "Ова е *СКОПЈЕ*.", "hook"),
        (12, 20, "Отворен свет", "cap"),
        (20, 28, "19.000 згради", "cap"),
        (28, 36, "Твојот град.\n*Твоја игра.*", "low"),
    ], "Целото Скопје. Во 3Д.", look="warm", seed=1)


@reel
def r02():
    return Reel("Изгрејсонце_на_Вардар", "Чил без причина", [
        fly(8, (300, 38, 130), (345, 26, 105), (520, 4, -20), (520, 6, -20), hour=lambda t: 5.55 + t * 0.012, stand=QUAY, peds=40),
        drone(8, BRIDGE, a=(135, 118), dist=(85, 55), height=(9, 5), look=3, hour=lambda t: 6.1 + t * 0.05),
        drone(6, BRIDGE, a=(250, 285), dist=(150, 115), height=(70, 50), look=0, hour=6.45),
        hero_orbit(6, 5, (418, 36), face=-40, a=(20, -35), dist=(4.5, 3.0), height=1.7, hour=6.6, z="deck", cars=4, peds=6),
        drone(6, STATUE, a=(20, 50), dist=(34, 26), height=(3, 8), look=(12, 13), hour=6.8),
        drone(6, STATUE, a=(60, 95), dist=(90, 160), height=(60, 105), look=6, hour=7.1),
    ], [
        (0.5, 8, "05:30.\nСкопје уште *спие*.", "hook"),
        (9, 16, "Камениот мост", "cap"),
        (22, 28, "Вардар во *злато*", "cap"),
        (28, 34, "Кога последен пат\nвиде *изгрејсонце*?", "top"),
    ], "Прошетај низ вистинско Скопје.", look="warm", seed=2, punch=False, game_lufs=-22.0)


@reel
def r03():
    env = dict(wet=0.0)
    return Reel("Ноќно_возење", "Нема спиење до сабајле", [
        car(6, 25, BOULEVARD, 180, 20, "wheel", color=9, hour=23.2, env=env),
        car(6, 25, (-900, 60), 180, 19, "chase", color=9, hour=23.2, env=env),
        car(4, 25, SQUARE, 90, 15, "front", color=9, hour=23.3, env=env),
        car(6, 25, KARPOS, 0, 18, "low", color=9, hour=23.4, env=env),
        car(4, 25, (-1000, 80), 0, 22, "pass", color=9, hour=23.4, env=env),
        car(6, 25, (-600, 200), 180, 18, "high", color=9, hour=23.5, env=env),
        car(4, 25, (200, 330), 0, 14, "orbit", color=9, hour=23.5, env=env),
        car(8, 25, (1500, 300), 0, 20, "chase", color=9, hour=23.6, env=env),
    ], [
        (0, 6, "23:00.\nКлучот е *твој*.", "hook"),
        (12, 20, "Баварка. Булевар. Бас.", "cap"),
        (22, 30, "Секоја улица\nе *вистинска*", "top"),
        (32, 40, "Каде ќе возиш *прво*?", "low"),
    ], "Ноќно Скопје те чека.", look="night", seed=3, game_lufs=-23.0)


# the game spells a few hero names the Serbian way or clumsily; the reels use the Macedonian words (the game itself is not changed)
NAME_FIX = {"Певаљка Маца": "Пејачка Маца", "Фит-женска Теа": "Фитнес Теа", "Билдер Дарко": "Бодибилдер Дарко",
            "Административка Славица": "Секретарка Славица", "Мали": "Малиот"}


@reel
def r04():
    liks = list(range(24))
    names = [NAME_FIX.get(characters.LIKOVI[i][1], characters.LIKOVI[i][1]) for i in liks]
    return Reel("24_лика", "Маало, држи ме", [
        hero_orbit(4, 7, (300, 215), face=100, a=(35, -5), dist=(3.4, 2.2), hour=17.8),
        lineup(24, liks, (300, 215), face=100, hour=17.8),
        hero_orbit(6, 2, (300, 215), face=100, a=(-60, 30), dist=(3.0, 4.2), hour=18.2),
    ], [
        (0, 4, "Кој си *ти*\nво Скопје?", "hook"),
        *[(4 + i, 5 + i, n, "cap") for i, n in enumerate(names)],
        (28, 34, "*24* лика.\nИзбери го твојот.", "top"),
    ], "24 лика. Еден град.", look="warm", seed=4)


@reel
def r05():
    kinds = [(7, 1), (0, 0), (1, 2), (93, 1), (3, 3), (4, 2), (5, 1), (25, 9), (42, 1), (43, 2), (2, 1), (53, 1),
             (58, 1), (55, 1), (56, 1), (47, 1), (48, 1), (49, 1), (50, 1), (51, 1), (94, 1), (96, 1), (101, 1),
             (90, 1), (91, 1), (89, 1), (87, 1), (6, 1)]
    return Reel("Возен_парк", "Брза лента", [
        car(8, 7, BOULEVARD, 180, 10, "front", color=1, hour=17.6),
        garage(28, kinds, (-900, 60), toward=0, dist=2.0, height=1.3, fov=50, hour=17.8),
        car(10, 25, KARPOS, 0, 20, "low", color=9, hour=19.2),
    ], [
        (0, 8, "Од *Фиќо*...", "hook"),
        (8, 22, "...до *сѐ што вози*", "top"),
        (22, 36, "*100+* возила", "top"),
        (36, 44, "Која е *твојата*?", "low"),
    ], "Седни и вози.", look="warm", seed=5)


@reel
def r06():
    police = ((47, 13.0, 1, True), (47, 24.0, 1, True))
    kw = dict(color=0, follow=police, siren=False, env=dict(traffic=0.6))
    return Reel("Полициска_потера", "Случаен миг", [
        car(8, 0, BOULEVARD, 180, 21, "front", hour=21.0, **kw),
        car(6, 0, SQUARE, 90, 19, "high", hour=21.0, **kw),
        car(6, 0, KARPOS, 0, 22, "wheel", hour=21.1, **kw),
        car(6, 0, (-900, 60), 180, 20, "pass", hour=21.1, **kw),
        car(6, 0, (-600, 200), 180, 22, "chase", hour=21.2, **kw),
        car(6, 0, (1500, 300), 0, 21, "top", hour=21.2, **kw),
        car(8, 0, (-1000, 80), 0, 18, "front", hour=21.3, **kw),
    ], [
        (0, 8, "Имаш *Југо*.\nТие имаат сирени.", "hook"),
        (8, 20, "*Бегај!*", "big"),
        (20, 32, "Булеварот е твој", "cap"),
        (32, 40, "Ќе те *фатат* ли?", "low"),
    ], "Потери низ вистинско Скопје.", look="night", seed=6, game_lufs=-20.0)


@reel
def r07():
    kw = dict(env=dict(traffic=0.7))
    return Reel("Брза_помош", "Не знам кај терам", [
        car(5, 48, BOULEVARD, 180, 17, "front", siren=True, hour=16.5, **kw),
        car(4, 48, SQUARE, 90, 15, "front", siren=True, hour=16.5, **kw),
        car(4, 48, (-900, 60), 180, 18, "chase", siren=True, hour=16.6, **kw),
        car(6, 49, KARPOS, 0, 16, "chase", siren=True, hour=17.0, **kw),
        car(6, 49, (-600, 200), 180, 16, "high", siren=True, follow=((48, 14.0, 1, True), (47, 27.0, 1, True)), hour=17.2, **kw),
        car(8, 47, (1500, 300), 0, 18, "chase", siren=True, follow=((48, 14.0, 1, True),), hour=19.4, **kw),
    ], [
        (0, 5, "Некој вика\n*помош*.", "hook"),
        (5, 13, "194 тргнува", "cap"),
        (13, 19, "Пожарникари", "cap"),
        (19, 25, "Цела екипа.\n*Пат!*", "top"),
        (25, 33, "Дали би стигнал\n*навреме*?", "low"),
    ], "Град што реагира.", look="cold", seed=7, game_lufs=-19.0)


def pack(d, n=5, ahead=2.2):
    """Street dogs round a spot just in front of the hero."""
    wk = d.sim.walker
    fx, fy = math.cos(wk.h), math.sin(wk.h)
    cx, cy = wk.x + fx * ahead, wk.y + fy * ahead
    rng = random.Random(7 + n)
    d.sim.dogs.live.clear()
    out = []
    for i in range(n):
        x, y = cx + fx * (i % 2) * 1.2 - fy * (i - n / 2) * 0.9, cy + fy * (i % 2) * 1.2 + fx * (i - n / 2) * 0.9
        dog = dogs.Dog(x, y, rng, (cx, cy), ("promo", cx, cy))
        dog.coat, dog.friend, dog.chaser, dog.gz = i % 4, True, False, d.world.level(x, y, 1e9)
        dog.h = math.atan2(wk.y - y, wk.x - x)
        d.sim.dogs.live.append(dog)
        out.append(dog)
    d.vars["pack"] = out


def dog_shot(beats, at, face, a, dist, height=0.7, n=5, pet=False, walk=False, hour=17.3, lik=11, fov=48):
    def setup(d):
        pack(d, n)

    def drive(d, t, inp):
        wk = d.sim.walker
        if walk:
            inp["move"] = (0.0, 0.6)
        else:
            wk.x, wk.y = d.vars["origin"]
        wk.h = R(face)
        if pet:
            for i, dog in enumerate(d.vars["pack"]):
                if i % 2 == 0 and dog.state != "pet":
                    d.sim.dogs.pet(dog)

    def view(d, u, turn=0.0, scale=1.0):
        wk = d.sim.walker
        x, y = wk.x + math.cos(wk.h) * 1.4, wk.y + math.sin(wk.h) * 1.4
        return rig.around(d, x, y, rig.top(d, wk), R(face + span(a, u) + turn), span(dist, u) * scale, height, 0.45, fov)

    def cam(d, t, u):
        key = ("free", d.i)
        if key not in d.vars:
            d.vars[key] = rig.free_view(d, lambda u_, t_, s_: view(d, u_, t_, s_), scales=(1.0, 0.85, 1.15))
        return view(d, u, *d.vars[key])
    return action(beats, at, setup=setup, drive=drive, cam=cam, hour=hour, hero=lik, cars=10, peds=15, snap=True,
                  face=face, warm=1.2, clear=7.0)


@reel
def r08():
    return Reel("Кучињата_од_маалото", "Под дрвото, на клупата", [
        dog_shot(6, (300, 215), 100, (10, -20), (3.0, 2.2), n=5),
        dog_shot(6, (300, 215), 100, (-110, -70), (4.2, 3.4), n=5, pet=True),
        dog_shot(6, (400, 100), 0, (150, 200), (4.5, 3.5), height=1.0, n=4, walk=True),
        dog_shot(6, (-2142, 153), 180, (30, -30), (2.6, 2.2), height=0.5, n=3, pet=True, hour=17.8, lik=7),
        dog_shot(9, (365, 315), 90, (-20, 40), (3.2, 5.0), height=1.4, n=6, pet=True, hour=18.4),
    ], [
        (0, 6, "Те избраа.\n*Немаш избор.*", "hook"),
        (6, 12, "Помилуј ги", "cap"),
        (12, 18, "Нова *раја*", "cap"),
        (18, 24, "Кое е доброто куче?", "top"),
        (24, 33, "Означи некого што\nги *сака*", "low"),
    ], "Во Скопје никогаш не си сам.", look="warm", seed=8, punch=False, game_lufs=-20.0)


@reel
def r09():
    return Reel("Црвен_двокатец", "Мала победа", [
        car(8, 87, BOULEVARD, 180, 11, "front", hour=10.5),
        car(6, 87, SQUARE, 90, 9, "low", hour=10.5),
        car(6, 87, (-900, 60), 180, 12, "pass", hour=10.6),
        car(6, 88, KARPOS, 0, 11, "high", hour=11.0),
        car(6, 6, (-600, 200), 180, 11, "side", hour=11.2),
        car(6, 87, (1500, 300), 0, 11, "orbit", hour=17.8),
        car(8, 87, (-1000, 80), 0, 12, "chase", hour=18.2),
    ], [
        (0, 8, "Дали го чекаш\n*автобусот*?", "hook"),
        (8, 20, "Земи го *ти* воланот", "cap"),
        (20, 26, "Зглобен", "cap"),
        (26, 32, "Класичен ЈСП", "cap"),
        (32, 46, "Следна станица:\n*твојата*", "low"),
    ], "Вози автобус низ Скопје.", look="day", seed=9)


def roof(beats, near, a=(0, 50), dist=(5.0, 3.5), height=(2.6, 2.0), look=0.6, far=14.0, fov=62, hour=18.5, lik=19, walk=False, env=None):
    """The hero on a roof, the camera behind looking over the city.  a = compass bearing the hero faces (deg)."""
    def setup(d):
        rig.hero(d, lik)
        x, y, z = rooftop(d, near)
        d.vars[("roof", d.i)] = (x, y, z)
        rig.foot(d, x, y, R(a[0]), z=z)
        common(d, env, None, 40, 40)

    def drive(d, t, inp):
        wk = d.sim.walker
        x, y, z = d.vars[("roof", d.i)]
        wk.x, wk.y, wk.az, wk.health = x, y, z, 100.0
        wk.h = R(a[0])

    def cam(d, t, u):
        x, y, z = d.vars[("roof", d.i)]
        h = R(span(a, u))
        k = rig.ease(u)
        back, up = span(dist, k), span(height, k)
        return ((x - math.cos(h) * back, z + up, y - math.sin(h) * back),
                (x + math.cos(h) * far, z + look, y + math.sin(h) * far), fov)
    return Shot(beats, setup=setup, drive=drive, cam=cam, hour=hour, warm=3.0)


@reel
def r10():
    return Reel("Покриви", "Клупа, маало", [
        roof(5, SQUARE, a=(-100, -70), hour=18.4),
        roof(5, SQUARE, a=(30, 100), dist=(12, 22), height=(5, 14), far=30, hour=18.5),
        roof(5, KARPOS, a=(10, 60), hour=18.7, lik=11),
        roof(5, PORTA, a=(150, 210), dist=(3.0, 9.0), height=(2.0, 6.0), hour=19.0, lik=3),
        roof(5, MOTHER, a=(190, 150), hour=19.5, lik=5),
        roof(6, SQUARE, a=(60, 120), dist=(6, 18), height=(3, 10), far=25, hour=20.3),
    ], [
        (0, 5, "Скопје *одозгора*", "hook"),
        (5, 15, "Качи се.\nПогледни.", "cap"),
        (15, 20, "Секој покрив", "cap"),
        (20, 26, "Залез", "cap"),
        (26, 31, "Кој покрив е *твој*?", "low"),
    ], "Целиот град пред тебе.", look="warm", seed=10, punch=False, game_lufs=-23.0)


def range_shot(beats, at, toward, view, shots_at=(0.2,), targets=((22, 1, 0.6), (31, 5, -0.8), (40, 6, 0.4)), hour=19.6,
               weapon="zolja", lik=20):
    """The hero on an empty street firing at parked wrecks.  shots_at: seconds into the shot; targets: (metres, kind, side)."""
    def setup(d):
        path = rig.route(d, at[0], at[1], R(toward), 80.0, lane=False)
        x, y, h = path.at(8.0)
        wk = rig.foot(d, x, y, h)
        d.vars["origin"] = (wk.x, wk.y)
        rig.clear_around(d, x, y, 90.0)
        for m, kind, side in targets:
            tx, ty, th = path.at(8.0 + m)
            rig.body(d, kind, tx - math.sin(th) * side * 2, ty + math.cos(th) * side * 2, th + 1.3 * side, 2)
        d.vars["aim"] = h

    def drive(d, t, inp):
        wk = d.sim.walker
        wk.x, wk.y = d.vars["origin"]
        wk.health, wk.weapon, wk.ammo = 100.0, weapon, 99
        i = sum(1 for s in shots_at if t >= s)
        mx, ky, side = targets[max(0, i - 1) % len(targets)]
        wk.h = d.vars["aim"] + math.atan2(side * 2, mx)
        if any(0 <= t - s < 1 / 60 for s in shots_at):
            wk.atk_cd = 0.0
            inp["attack"] = True

    def cam(d, t, u):
        wk = d.sim.walker
        h = d.vars["aim"]
        if view == "shoulder":
            return rig.rel(d, wk, back=span((3.2, 2.4), u), side=1.2, up=1.9, ahead=14.0, look=1.0, fov=58, h=h)
        if view == "face":
            return rig.around(d, wk.x, wk.y, rig.top(d, wk), h + R(span((25, -15), u)), span((3.4, 2.6), u), 1.0, 1.3, 52)
        x, y = wk.x + math.cos(h) * 28, wk.y + math.sin(h) * 28
        def side(u_, turn=0.0, scale=1.0):
            return rig.around(d, x, y, rig.gy(d, x, y), h + R(span((100, 60), u_) + turn), 24 * scale, span((3, 7), u_), 1.5, 55)
        key = ("side", d.i)                                 # either side of the street, whichever has no tree or wall
        if key not in d.vars:
            d.vars[key] = rig.free_view(d, side, turns=(0, -160, 12, -148, -12, -172, 25, -135), scales=(1.0, 0.75, 0.55, 0.4))
        return side(u, *d.vars[key])
    return action(beats, at, setup=setup, drive=drive, cam=cam, hour=hour, hero=lik, cars=0, peds=0,
                  env=dict(traffic=0.0, peds=0.0), warm=2.0)


@reel
def r11():
    return Reel("Зоља", "Не клекнавме тогаш", [
        range_shot(5, KARPOS, 0, "face", shots_at=(2.4,)),
        range_shot(5, KARPOS, 0, "shoulder", shots_at=(0.3, 2.2)),
        range_shot(5, KARPOS, 0, "side", shots_at=(0.4, 2.1)),
        range_shot(5, BOULEVARD, 180, "shoulder", shots_at=(0.2, 1.1, 2.0, 2.9), weapon="kalash", hour=20.2),
        range_shot(5, KARPOS, 0, "side", shots_at=(0.3, 1.9), hour=20.6),
        range_shot(6, (-900, 60), 180, "shoulder", shots_at=(0.4, 2.1), hour=20.8),
    ], [
        (0, 5, "*Не* паркирај\nна погрешно место.", "hook"),
        (5, 15, "*Зоља.*", "big"),
        (15, 20, "Калаш", "cap"),
        (26, 31, "Што би гаѓал *прво*?", "low"),
    ], "Хаос по желба.", look="warm", seed=11, game_lufs=-19.0)


def heli(beats, p0, p1, height, view, hour=18.3, kind=97, env=None):
    """The hero flies from p0 to p1 `height` metres above the ground."""
    def setup(d):
        h = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
        c = rig.board(d, kind, p0[0], p0[1], h, 1)
        c.rpm = 1.0
        d.vars["base"] = rig.gy(d, *p0)
        common(d, env, None, 40, 40)

    def tick(d, t, dt):
        c = d.sim.car
        k = (t + d.shot.warm) / (d.shot.dur + d.shot.warm)
        x, y = rig.lerp(p0[0], p1[0], k), rig.lerp(p0[1], p1[1], k)
        h = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
        speed = math.hypot(p1[0] - p0[0], p1[1] - p0[1]) / (d.shot.dur + d.shot.warm)
        c.x = c.lx = x
        c.y = c.ly = y
        c.h, c.vx, c.vy, c.vz = h, math.cos(h) * speed, math.sin(h) * speed, 0.0
        c.az, c.rpm, c.air, c.pitch, c.roll, c.health, c.fuel = d.vars["base"] + height, 1.0, True, -0.09, 0.0, 100.0, 100.0

    def cam(d, t, u):
        c = d.sim.car
        if view == "chase":
            return rig.rel(d, c, back=span((17, 14), u), side=span((-5, 4), u), up=5.0, ahead=14.0, look=-2.0, fov=60)
        if view == "orbit":
            return rig.around(d, c.x, c.y, c.az, c.h + R(span((-30, 80), u)), 16, 3.0, 1.0, 52)
        if view == "down":
            return rig.rel(d, c, back=6.0, up=12.0, ahead=22.0, look=-height * 0.6, fov=65)
        return rig.rel(d, c, back=-span((26, 12), u), side=7.0, up=0.5, ahead=0.0, look=1.2, fov=46)   # nose on
    return Shot(beats, setup=setup, tick=tick, cam=cam, hour=hour, warm=3.0)


@reel
def r12():
    return Reel("Хеликоптер", "Ова лето е наше", [
        heli(8, (100, 330), (420, 120), 55, "chase"),
        heli(7, (700, 250), (350, -60), 45, "orbit"),
        heli(7, (-300, 120), (300, 120), 90, "down"),
        heli(7, (900, 80), (450, 60), 40, "front"),
        heli(7, (-1600, 120), (-2300, 160), 80, "chase", hour=19.0),
        heli(8, (100, 0), (600, -250), 70, "orbit", hour=19.5),
    ], [
        (0, 8, "Гужва долу?\n*Оди горе.*", "hook"),
        (8, 22, "Прелет над центарот", "cap"),
        (22, 29, "Хеликоптер", "big"),
        (29, 36, "Каде би слетал?", "cap"),
        (36, 44, "*Целиот град* е твој", "low"),
    ], "Летај над Скопје.", look="warm", seed=12)


@reel
def r13():
    k = dict(cars=0, peds=25)
    return Reel("Милениумски_крст", "Водно ме гледа", [
        drone(8, CROSS, a=(80, 100), dist=(30, 70), height=(2, 14), look=(30, 34), fov=62, hour=17.5, **k),
        drone(8, CROSS, a=(150, 210), dist=(95, 80), height=(55, 45), look=30, hour=17.8, **k),
        drone(8, CROSS, a=(250, 285), dist=(75, 60), height=(70, 75), look=20, hour=18.2, **k),
        hero_orbit(8, 8, (-2755, 3590), face=225, a=(170, 140), dist=(4.5, 3.4), height=1.7, look=2.0, fov=60, hour=18.6,
                   snap=True, cars=0, peds=10),
        drone(8, CROSS, a=(60, 40), dist=(110, 130), height=(30, 60), look=25, hour=19.2, **k),
        drone(8, CROSS, a=(100, 70), dist=(70, 85), height=(10, 25), look=34, fov=62, hour=lambda t: 19.8 + t * 0.025, **k),
    ], [
        (0, 8, "Водно.\n*1066* метри.", "hook"),
        (8, 24, "Милениумскиот крст", "cap"),
        (24, 32, "Дедо Димче\nсе искачи пешки", "top"),
        (32, 48, "Кога ќе се качиш\n*и ти*?", "low"),
    ], "Видиковец над цело Скопје.", look="warm", seed=13, punch=False, game_lufs=-23.0)


@reel
def r14():
    env = dict(weather=2)
    return Reel("Дождливо_Скопје", "Светло од прозорец", [
        car(6, 5, SQUARE, 90, 11, "wheel", hour=19.8, env=env),
        drone(6, STATUE, a=(80, 100), dist=(45, 32), height=(4, 8), look=(12, 13), hour=19.9, env=env, peds=50),
        car(5, 5, BOULEVARD, 180, 13, "low", hour=20.2, env=env),
        hero_orbit(5, 1, (300, 215), face=100, a=(-40, 25), dist=(3.4, 2.4), hour=20.2, env=env),
        car(5, 5, KARPOS, 0, 13, "pass", hour=21.0, env=env),
        car(6, 5, (-900, 60), 180, 12, "chase", hour=21.5, env=env),
    ], [
        (0, 6, "Пушти дожд.\n*Пушти музика.*", "hook"),
        (6, 17, "Мокар асфалт, неонски светла", "cap"),
        (17, 27, "Такси по дожд", "cap"),
        (27, 33, "Каде *одиме*, шефе?", "low"),
    ], "Скопје и кога врне.", look="cold", seed=14, game_lufs=-21.0)


@reel
def r15():
    def clock(a, b, secs):
        return lambda t: a + (b - a) * max(0.0, min(1.0, t / secs))
    return Reel("Од_изгрев_до_полноќ", "Изгубени во Wi-Fi", [
        drone(10, SQUARE, a=(60, 80), dist=(130, 105), height=(55, 42), look=2, hour=clock(5.4, 9.0, 37.0)),
        drone(10, STATUE, a=(80, 105), dist=(50, 34), height=(6, 10), look=13, hour=clock(9.0, 15.0, 37.0)),
        drone(10, BRIDGE, a=(140, 120), dist=(90, 62), height=(26, 14), look=3, hour=clock(15.0, 19.4, 37.0)),
        drone(12, PORTA, a=(105, 80), dist=(46, 32), height=(4, 8), look=(9, 11), fov=62, hour=clock(19.4, 23.8, 45.0)),
    ], [
        (0, 10, "Цел ден\nза *20 секунди*", "hook"),
        (10, 20, "Пладне", "cap"),
        (20, 30, "Залез", "cap"),
        (30, 42, "Кога *ти* излегуваш?", "low"),
    ], "Ден и ноќ, во живо.", look="day", seed=15, punch=False)


@reel
def r16():
    return Reel("Старата_чаршија", "Тивка чаршија", [
        drone(5, BAZAAR, a=(120, 90), dist=(70, 45), height=(45, 24), look=2, hour=9.5, peds=120),
        hero_orbit(5, 13, BAZAAR, face=180, a=(15, -25), dist=(3.2, 2.4), hour=9.6, snap=True, peds=90, cars=5),
        hero_orbit(5, 14, BAZAAR, face=180, a=(180, 180), dist=(3.6, 3.0), height=1.8, look=1.3, hour=9.8, snap=True,
                   walk=True, peds=90, cars=5),
        drone(5, KALE, a=(110, 80), dist=(80, 60), height=(22, 14), look=6, hour=17.6),
        drone(5, BAZAAR, a=(300, 330), dist=(60, 45), height=(22, 16), look=3, hour=18.2, peds=120),
        drone(6, KALE, a=(40, 70), dist=(120, 90), height=(40, 30), look=4, hour=19.2),
    ], [
        (0, 5, "Мириса на *бурек*?", "hook"),
        (5, 15, "Старата чаршија", "cap"),
        (15, 20, "Кале", "cap"),
        (25, 31, "Од бурек до боза:\n*сѐ е тука*", "low"),
    ], "Прошетај низ Чаршија.", look="warm", seed=16, punch=False, game_lufs=-21.0)


def selfie_shot(beats, at, face, lik, hour=17.5, extra=None, snap=False, z=None, peds=40):
    def setup(d):
        if extra:
            extra(d)

    def drive(d, t, inp):
        wk = d.sim.walker
        wk.x, wk.y = d.vars["origin"]
        wk.h = R(face)
        if t >= -0.6 and not d.selfie.active:
            d.selfie.start(d.sim, characters.LIKOVI[lik][0], lambda *a_: None)
    return action(beats, at, setup=setup, drive=drive, hour=hour, hero=lik, face=face, snap=snap, z=z, peds=peds, cars=20,
                  warm=2.0, hud=True, clear=3.0)


@reel
def r17():
    return Reel("Селфи_тура", "Стори во три", [
        selfie_shot(7, (300, 205), -100, 4, hour=17.8),
        selfie_shot(7, (365, 335), 90, 5, hour=18.0),
        selfie_shot(7, (418, 36), 135, 17, hour=18.3, z="deck"),
        selfie_shot(7, BAZAAR, 0, 7, hour=10.0, snap=True),
        selfie_shot(7, (-2755, 3590), 45, 11, hour=18.6, snap=True, peds=5),
        selfie_shot(7, (300, 215), 100, 22, hour=21.0),
    ], [
        (0, 7, "Селфи *или*\nне се случило", "hook"),
        (7, 14, "Порта Македонија", "cap"),
        (14, 21, "Камениот мост", "cap"),
        (21, 28, "Чаршија", "cap"),
        (28, 35, "Водно", "cap"),
        (35, 42, "Каде е *твоето*?", "low"),
    ], "Сликај се низ цело Скопје.", look="day", seed=17)


def mall_shot(beats, a0, a1, camera, lik=17):
    """The hero walks the length of the mall hall from a0 to a1 (metres along its long axis), lane n = 6."""
    heading = mall.ANG + (0.0 if a1 > a0 else math.pi)

    def setup(d):
        pass

    def drive(d, t, inp):
        wk = d.sim.walker
        wk.h, wk.health = heading, 100.0
        inp["move"] = (0.0, 0.55)

    def cam(d, t, u):
        wk = d.sim.walker
        if camera == "behind":
            return rig.rel(d, wk, back=3.2, side=0.4, up=1.9, ahead=6.0, look=1.2, fov=68, h=heading)
        if camera == "front":
            return rig.rel(d, wk, back=-span((3.6, 2.6), u), side=0.6, up=1.4, ahead=0.0, look=1.2, fov=55, h=heading)
        return rig.rel(d, wk, back=1.0, side=-2.2, up=span((2.6, 3.4), u), ahead=5.0, look=1.0, fov=70, h=heading)
    x, y = mall.to_world(a0, 6.0)
    return action(beats, (x, y), setup=setup, drive=drive, cam=cam, hour=12.0, hero=lik, face=math.degrees(heading),
                  cars=0, peds=30, warm=2.0)


@reel
def r18():
    return Reel("ГТЦ_шопинг", "Не ми глуми фаца", [
        mall_shot(6, -100, -60, "front"),
        mall_shot(6, -60, -20, "behind"),
        mall_shot(6, 10, 50, "high"),
        mall_shot(6, 90, 40, "front", lik=4),
        mall_shot(6, 60, 20, "behind", lik=4),
        mall_shot(8, -20, -70, "high", lik=5),
    ], [
        (0, 6, "„Само ќе\n*погледнам*.“", "hook"),
        (6, 18, "ГТЦ", "big"),
        (18, 30, "30 продавници", "cap"),
        (30, 38, "Кого ќе поведеш?", "low"),
    ], "Влези во ГТЦ.", look="day", seed=18, game_lufs=-21.0)


@reel
def r19():
    env = dict(traffic=2.5, peds=1.6)
    k = dict(cars=140, peds=150, env=env)
    return Reel("Шпиц", "Кафе и анксиозност", [
        car(8, 0, BOULEVARD, 180, 7, "high", hour=8.0, **k),
        drone(8, SQUARE, a=(30, 60), dist=(130, 100), height=(75, 55), look=0, hour=8.1, **k),
        car(8, 1, KARPOS, 0, 9, "wheel", hour=8.2, **k),
        drone(8, (-1500, 100), a=(160, 200), dist=(55, 40), height=(18, 10), look=1, hour=8.3, **k),
        car(8, 90, (-900, 60), 180, 12, "chase", hour=8.4, **k),
        car(10, 90, (-600, 200), 180, 13, "front", hour=8.5, **k),
    ], [
        (0, 8, "07:59.\nВо *8* си на работа.", "hook"),
        (8, 24, "Шпиц", "big"),
        (24, 32, "Колона до небо", "cap"),
        (32, 40, "Мопед. *Решено.*", "top"),
        (40, 50, "Ти како одиш\nна работа?", "low"),
    ], "Сообраќај како вистински.", look="day", seed=19, game_lufs=-20.0)


def fire_shot(beats, view, hour=20.0, truck=True):
    """A car burns on the street, the fire truck rolls up."""
    def setup(d):
        path = rig.route(d, KARPOS[0], KARPOS[1], R(0), 140.0, lane=False)
        d.vars["path"] = path
        x, y, h = path.at(70.0)
        wk = rig.foot(d, x - math.sin(h) * 9, y + math.cos(h) * 9, h - math.pi / 2)
        d.vars["origin"] = (wk.x, wk.y)
        rig.clear_around(d, x, y, 45.0)
        wreck = rig.body(d, 1, x, y, h + 0.5, 2)
        wreck.set_health(0)
        wreck.burn = 1.0
        d.vars["wreck"] = wreck
        d.vars["truck"] = rig.body(d, 49, *path.at(20.0), 1, empty=False, siren=True, service=True) if truck else None

    def tick(d, t, dt):
        d.vars["wreck"].burn = 1.0
        if d.vars["truck"] is not None:
            s = min(58.0, 20.0 + max(0.0, t + 1.0) * 11.0)
            rig.drive_along(d, d.vars["path"], s, 11.0 if s < 58.0 else 0.0, d.vars["truck"])
            d.vars["truck"].siren = True

    def cam(d, t, u):
        w = d.vars["wreck"]
        z = rig.top(d, w)
        if view == "close":
            return rig.around(d, w.x, w.y, z, w.h + R(span((60, 120), u)), span((9, 7), u), 1.2, 1.4, 52)
        if view == "arrive":
            return rig.around(d, w.x, w.y, z, d.vars["path"].at(70.0)[2] + R(span((18, 30), u)), 15, span((2.0, 3.5), u), 1.2, 55)
        return rig.around(d, w.x, w.y, z, w.h + R(span((150, 260), u)), 22, span((8, 14), u), 1.0, 55)
    return action(beats, KARPOS, setup=setup, tick=tick, cam=cam, hour=hour, cars=0, peds=25, warm=2.5)


@reel
def r20():
    return Reel("Пожарна", "Крвави улици", [
        fire_shot(5, "close", truck=False),
        fire_shot(6, "arrive"),
        car(5, 49, BOULEVARD, 180, 18, "front", siren=True, hour=20.1),
        car(5, 49, SQUARE, 90, 16, "wheel", siren=True, hour=20.2),
        fire_shot(5, "high", hour=20.4),
        fire_shot(6, "close", hour=20.6),
    ], [
        (0, 5, "Нешто *гори*\nво Карпош", "hook"),
        (5, 11, "193!", "big"),
        (11, 21, "Пожарникарите доаѓаат", "cap"),
        (26, 32, "Ќе стигнат ли?", "low"),
    ], "Град со вистинска хитна служба.", look="cold", seed=20, game_lufs=-19.0)


@reel
def r21():
    return Reel("Две_тркала", "Ти и Таа", [
        car(6, 90, SQUARE, 90, 11, "front", hour=17.4),
        car(6, 90, BOULEVARD, 180, 12, "low", hour=17.5),
        car(6, 91, KARPOS, 0, 12, "side", hour=17.8),
        car(6, 89, (-900, 60), 180, 6, "orbit", hour=18.1),
        car(6, 92, (-600, 200), 180, 7, "chase", hour=18.4),
        car(8, 90, (-1000, 80), 0, 12, "pass", hour=18.8),
    ], [
        (0, 6, "Нема паркинг?\n*Нема проблем.*", "hook"),
        (6, 12, "Томос", "big"),
        (12, 18, "Скутер", "cap"),
        (18, 24, "Велосипед", "cap"),
        (24, 30, "Тротинет", "cap"),
        (30, 38, "Што возиш *ти*?", "low"),
    ], "Две тркала, цел град.", look="warm", seed=21)


@reel
def r22():
    k = dict(hero=12)
    return Reel("Тракторот", "Од утре се смирувам", [
        car(5, 55, SQUARE, 90, 8, "front", hour=11.0, **k),
        car(5, 55, BOULEVARD, 180, 8, "wheel", hour=11.0, **k),
        car(5, 55, KARPOS, 0, 8, "side", hour=11.2, **k),
        car(5, 55, (-900, 60), 180, 8, "high", follow=((4, 9.0, 2, False), (5, 17.0, 1, False), (6, 28.0, 1, False)), hour=11.4, **k),
        car(5, 55, (-600, 200), 180, 8, "pass", follow=((42, 9.0, 1, False),), hour=11.6, **k),
        car(7, 55, (1500, 300), 0, 8, "orbit", hour=18.0, **k),
    ], [
        (0, 5, "Кога навигацијата\nвели „*само право*“", "hook"),
        (5, 10, "IMT. 35 коњи.", "cap"),
        (10, 20, "Без жалење", "cap"),
        (15, 20, "Свири колку сакаш", "top"),
        (25, 32, "Означи го\n*возачот*", "low"),
    ], "Да, може и со трактор.", look="day", seed=22, game_lufs=-21.0)


@reel
def r23():
    convoy = ((4, 10.0, 1, False), (25, 19.0, 9, False), (1, 28.0, 2, False), (0, 36.0, 0, False))
    k = dict(follow=convoy, horn=0.9, env=dict(traffic=0.6))
    return Reel("Свадба", "Една сме маса", [
        car(8, 56, SQUARE, 90, 9, "front", hour=17.0, **k),
        car(8, 56, BOULEVARD, 180, 10, "high", hour=17.2, **k),
        car(8, 56, KARPOS, 0, 10, "side", hour=17.4, **k),
        car(8, 56, (-900, 60), 180, 10, "top", hour=17.6, **k),
        car(8, 56, (-600, 200), 180, 10, "pass", hour=17.9, **k),
        car(8, 56, (1500, 300), 0, 10, "chase", hour=18.5, **k),
    ], [
        (0, 8, "*Бип бип!*\nНекој се жени", "hook"),
        (8, 24, "Колона низ град", "cap"),
        (24, 40, "Свирежот е задолжителен", "cap"),
        (40, 48, "Кого ќе го *поканиш*?", "low"),
    ], "Свадбарска колона, без кумови што доцнат.", look="warm", seed=23, game_lufs=-19.0)


@reel
def r24():
    def top(beats, at, turn=(0, 25), h=(110, 80), hour=12.0, **kw):
        return drone(beats, at, a=(90 + turn[0], 90 + turn[1]), dist=(14, 10), height=h, look=0, fov=55, hour=hour,
                     cars=100, peds=60, **kw)
    return Reel("Одозгора", "Сѐ е океј", [
        top(6, SQUARE, h=(50, 150)),
        top(6, PORTA, turn=(20, -15)),
        top(6, BRIDGE, turn=(-30, 10), h=(130, 90)),
        top(6, BAZAAR, h=(100, 70)),
        top(5, KARPOS, turn=(10, 50), hour=17.5),
        top(8, STATUE, turn=(-10, 40), h=(60, 190), hour=18.5),
    ], [
        (0, 6, "Како *мапа*,\nама живее", "hook"),
        (6, 18, "Секоја зграда на место", "cap"),
        (18, 29, "Река, мостови, улици", "cap"),
        (29, 37, "Најди го *твојот покрив*", "low"),
    ], "Скопје: 11 на 7 километри.", look="day", seed=24, punch=False)


@reel
def r25():
    k = dict(cars=25, peds=50)
    return Reel("Го_препознаваш_ли", "Град на врски", [
        drone(5, PORTA, a=(100, 90), dist=(30, 26), height=(10, 11), look=14, fov=32, hour=17.0, **k),
        drone(3, PORTA, a=(105, 90), dist=(55, 62), height=(6, 12), look=9, fov=62, hour=17.0, **k),
        drone(5, STATUE, a=(80, 95), dist=(30, 28), height=(20, 21), look=22, fov=28, hour=17.3, **k),
        drone(3, STATUE, a=(90, 80), dist=(55, 65), height=(9, 18), look=10, hour=17.3, **k),
        drone(5, CROSS, a=(70, 85), dist=(40, 38), height=(25, 27), look=36, fov=30, hour=17.6, **k),
        drone(3, CROSS, a=(80, 70), dist=(90, 100), height=(15, 30), look=28, hour=17.6, **k),
        drone(5, BRIDGE, a=(130, 120), dist=(30, 26), height=(7, 6), look=2, fov=28, hour=18.2, **k),
        drone(7, BRIDGE, a=(140, 120), dist=(80, 100), height=(20, 36), look=2, hour=18.4, **k),
    ], [
        (0, 5, "Прво:\n*што е ова?*", "hook"),
        (5, 8, "Порта Македонија", "top"),
        (8, 13, "А *ова*?", "hook"),
        (13, 16, "Воинот на коњ", "top"),
        (16, 21, "Полесно...", "hook"),
        (21, 24, "Милениумски крст", "top"),
        (24, 29, "Последно!", "hook"),
        (29, 36, "Колку погоди?\n*Напиши долу.*", "low"),
    ], "Целото Скопје те чека.", look="warm", seed=25, game_lufs=-24.0)


@reel
def r26():
    def race(a, b, secs):
        return lambda t: a + (b - a) * max(-0.3, min(1.0, t / secs))

    def duel(beats, at, toward, view, gap, hour):
        return car(beats, 7, at, toward, 14, view, color=1, hour=hour, env=dict(traffic=0.0),
                   follow=((4, gap, 2, False, -3.2),))
    return Reel("Фиќо_против_Мерцедес", "Seen во два и седумнаесет", [
        duel(7, BOULEVARD, 180, "front", 3.0, 17.5),
        duel(7, KARPOS, 0, "high", race(9.0, 2.0, 3.0), 17.7),
        duel(7, (-900, 60), 180, "side", race(5.0, -2.0, 3.0), 17.9),
        duel(7, (-600, 200), 180, "wheel", race(1.0, -7.0, 3.0), 18.1),
        duel(7, (-1000, 80), 0, "chase", race(-8.0, -1.0, 3.0), 18.3),
        duel(10, (1500, 300), 0, "front", race(0.0, 1.5, 4.0), 18.6),
    ], [
        (0, 7, "*Фиќо* или\n*Мерцедес*?", "hook"),
        (7, 14, "Мерцедесот напаѓа", "cap"),
        (14, 21, "Претекнува!", "big"),
        (21, 28, "Фиќото не се дава", "cap"),
        (28, 35, "Ова е тесно...", "cap"),
        (35, 45, "За кого *навиваш*?", "low"),
    ], "Трка по твоите правила.", look="warm", seed=26, game_lufs=-21.0)


@reel
def r27():
    def jog(beats, at, face, a, dist, hour, lik=15, height=1.5):
        return hero_orbit(beats, lik, at, face=face, a=(a, a), dist=dist, height=height, look=1.1, fov=55, hour=hour,
                          walk=True, run=True, cars=15, peds=40, snap=True, warm=1.0)
    return Reel("Утринско_трчање", "Нека се олади кафето", [
        jog(6, QUAY, 0, 0, (3.0, 3.6), 6.4),
        jog(6, QUAY, 0, 90, (4.5, 4.0), 6.5),
        jog(6, (520, 40), 180, 180, (3.5, 3.0), 6.7, height=1.8),
        jog(5, SQUARE, 90, -35, (3.2, 2.6), 6.9, lik=16),
        drone(5, ART_BRIDGE, a=(190, 170), dist=(70, 55), height=(14, 9), look=4, hour=7.1),
        drone(6, BRIDGE, a=(125, 105), dist=(70, 100), height=(14, 34), look=2, hour=7.4),
    ], [
        (0, 6, "06:30.\nПатики. *Кеј.*", "hook"),
        (6, 18, "Прв круг пред кафе", "cap"),
        (18, 23, "Бодибилдерот Дарко\nсе загрева", "top"),
        (23, 34, "Кој ќе трча *со тебе*?", "low"),
    ], "Утро во Скопје.", look="warm", seed=27, punch=False, game_lufs=-21.0)


@reel
def r28():
    return Reel("Тешкаши", "Јас сум зградата", [
        car(5, 95, BOULEVARD, 180, 12, "front", hour=19.2),
        car(5, 95, KARPOS, 0, 13, "side", hour=19.3),
        car(5, 96, (-900, 60), 180, 12, "low", hour=19.5),
        car(5, 51, (-600, 200), 180, 10, "orbit", hour=19.7),
        car(5, 50, SQUARE, 90, 8, "front", hour=20.0),
        car(7, 101, (-1000, 80), 0, 12, "pass", follow=((101, 13.0, 1, False),), hour=20.2),
    ], [
        (0, 5, "*Тргни се.*\nДоаѓа тешко.", "hook"),
        (5, 10, "Шлепер", "big"),
        (10, 15, "Цистерна", "cap"),
        (15, 20, "Мешалка", "cap"),
        (20, 25, "Ѓубретарец", "cap"),
        (25, 32, "А ова е *оклопно*", "low"),
    ], "Секое возило можеш да го возиш.", look="warm", seed=28, game_lufs=-20.0)


@reel
def r29():
    convoy = ((1, 8.0, 2, False), (4, 16.0, 1, False), (25, 24.0, 9, False))
    k = dict(follow=convoy, env=dict(traffic=0.6))
    return Reel("Со_рајата", "Брат, тамам си", [
        car(8, 0, SQUARE, 90, 11, "front", color=0, hour=18.0, **k),
        car(8, 0, BOULEVARD, 180, 14, "high", color=0, hour=18.2, **k),
        lineup(8, [3, 11, 4, 5], (300, 215), face=100, hour=18.4, per=2.0),
        car(8, 0, KARPOS, 0, 14, "side", color=0, hour=19.0, **k),
        car(8, 0, (-600, 200), 180, 15, "top", color=0, hour=21.0, **k),
        car(10, 0, (1500, 300), 0, 14, "chase", color=0, hour=22.0, **k),
    ], [
        (0, 8, "Каде е\n*рајата*?", "hook"),
        (8, 16, "Мултиплеер до *4*", "top"),
        (16, 24, "Собери ја екипата", "cap"),
        (24, 40, "Возете заедно", "cap"),
        (40, 50, "Означи ги *тројцата*", "low"),
    ], "Играј со друштвото.", look="warm", seed=29, game_lufs=-23.0)


@reel
def r30():
    return Reel("Се_во_20_секунди", "Петок, пет до дванаесет", [
        drone(2, STATUE, a=(80, 92), dist=(55, 42), height=(8, 12), look=13, hour=18.3),
        car(2, 25, BOULEVARD, 180, 22, "wheel", color=9, hour=23.0),
        heli(2, (100, 330), (250, 230), 55, "chase"),
        car(2, 87, SQUARE, 90, 11, "front", hour=10.5),
        range_shot(4, KARPOS, 0, "side", shots_at=(0.1, 1.7)),
        car(2, 0, BOULEVARD, 180, 21, "front", color=0, follow=((47, 13.0, 1, True),), hour=21.0),
        dog_shot(2, (300, 215), 100, (10, 0), (2.8, 2.5)),
        car(2, 55, KARPOS, 0, 8, "side", hour=11.2, hero=12),
        roof(2, SQUARE, a=(-100, -85)),
        car(2, 56, SQUARE, 90, 9, "front", hour=17.0, follow=((4, 10.0, 1, False),), horn=0.5),
        selfie_shot(4, (300, 205), -100, 4),
        car(2, 49, SQUARE, 90, 16, "wheel", siren=True, hour=20.2),
        hero_orbit(2, 7, (300, 215), face=100, a=(20, -5), dist=(2.8, 2.3), hour=17.8),
        car(2, 90, (-1000, 80), 0, 12, "pass", hour=18.8),
        drone(2, CROSS, a=(70, 80), dist=(80, 70), height=(10, 18), look=34, fov=62, hour=18.7),
        car(2, 5, SQUARE, 90, 11, "low", hour=20.0, env=dict(weather=2)),
        drone(8, SQUARE, a=(40, 75), dist=(110, 170), height=(45, 90), look=0, hour=19.3),
    ], [
        (0, 4, "Што можеш\n*во Скопје*?", "hook"),
        (4, 8, "Леташ", "big"),
        (8, 12, "Гаѓаш", "big"),
        (12, 14, "Бегаш", "big"),
        (14, 18, "Милуваш", "big"),
        (18, 22, "Се качуваш", "big"),
        (22, 26, "Сликаш", "big"),
        (26, 36, "Возиш. Шеташ.\n*Живееш.*", "low"),
    ], "Една игра. Цел град.", look="warm", seed=30, game_lufs=-23.0)


@reel
def r31():
    return Reel("Гулабово_гледиште", "Остани уште малку", [
        animals.pigeon(6, [(300, 1.5, 232), (296, 7, 205), (290, 15, 180)], hour=17.6),
        animals.pigeon(7, [(335, 24, 185), (312, 22, 118), (252, 24, 135), (255, 23, 195)], hour=17.7, side=(1.6, 0.4)),
        animals.pigeon(7, [(540, 20, -75), (480, 12, -22), (420, 9, 32), (370, 12, 78)], hour=17.9, side=(-1.0, -1.0)),
        animals.pigeon(6, [(366, 38, 400), (365, 34, 355), (365, 34, 315), (366, 37, 265)], hour=18.1, up=1.8, side=(-1.2, -0.4), flock=4),
        animals.pigeon(8, [(420, 45, 260), (330, 55, 200), (230, 65, 120), (150, 75, 40)], hour=18.4, back=3.8, up=1.8),
    ], [
        (0, 6, "Ти си *гулаб*.", "hook"),
        (6, 13, "Прв круг околу воинот", "cap"),
        (13, 20, "Над Камениот мост", "cap"),
        (20, 26, "Над *Портата*", "cap"),
        (26, 34, "Каде би слетал?", "low"),
    ], "Скопје од птичја перспектива.", look="warm", seed=31, punch=False, game_lufs=-22.0)


@reel
def r32():
    return Reel("Животот_на_уличарот", "Малку сум тапа денес", [
        animals.dog(5, SQUARE, 90, speed=0.0, pose="sleep", orbit=(50, 15), back=2.4, up=1.1, hour=8.0),
        animals.dog(6, SQUARE, 90, speed=1.4, side=(1.6, 0.9), hour=8.1),
        animals.dog(6, PORTA, 270, speed=2.2, orbit=(35, 10), back=3.0, up=0.9, hour=9.0),
        animals.dog(7, (355, 245), 180, speed=5.0, flock_at=11.0, back=3.0, up=1.2, side=(1.2, 0.8), hour=17.0),
        animals.dog(5, BAZAAR, 0, speed=2.0, orbit=(150, 120), back=2.8, up=0.8, hour=17.6),
        animals.dog(7, SQUARE, 90, speed=0.0, pose="sit", orbit=(25, -25), back=2.2, up=0.8, hour=18.2),
    ], [
        (0, 5, "Ти си *скитник*.\nИ имаш план.", "hook"),
        (5, 11, "Чекор 1: стани", "cap"),
        (11, 17, "Чекор 2: патрола", "cap"),
        (17, 24, "Чекор 3: *ГУЛАБИ!*", "top"),
        (24, 29, "Без жалење", "cap"),
        (29, 36, "Би го *вдомил*?", "low"),
    ], "Во Скопје и кучето има приказна.", look="warm", seed=32, game_lufs=-20.0)


@reel
def r33():
    return Reel("Од_мапа_до_град", "Јазик на сенки", [
        mapfx.shot(4, SQUARE, ppm=(1.5, 1.1), roads=(220, 1100), build=(0, 0)),
        mapfx.shot(3, SQUARE, ppm=(1.1, 1.3), build=(0, 800)),
        mapfx.shot(5, SQUARE, ppm=(1.6, 2.2), el=(90, 32), yaw=(0, 35), build=(250, 900), origin=SQUARE),
        drone(3, SQUARE, a=(40, 70), dist=(95, 80), height=(120, 90), look=0, hour=17.8),
        drone(3, STATUE, a=(80, 100), dist=(45, 32), height=(5, 10), look=13, hour=17.8),
        mapfx.shot(5, (-600, 300), ppm=(0.28, 0.22), lines=(0.0, 1.0), labels=True, trees=False),
        car(3, 87, SQUARE, 90, 9, "front", hour=17.9),
        mapfx.shot(6, SQUARE, ppm=(1.5, 0.55), el=(35, 45), yaw=(35, -20)),
    ], [
        (0, 4, "Прво: *улиците*", "hook"),
        (4, 7, "Потоа: *зградите*", "hook"),
        (7, 12, "Па ги кренавме", "hook"),
        (12, 18, "*Од мапа до игра*", "low"),
        (18, 23, "ЈСП линии", "top"),
        (23, 26, "И ги *возиш*", "low"),
        (26, 32, "Најди ја\n*твојата улица*", "top"),
    ], "Вистинско Скопје, зграда по зграда.", look="day", seed=33, game_lufs=-27.0)


# time effects: reel -> {shot number from 0: rate or (rate, freeze)}
SNAP = ramp((0.0, 3.0), (0.3, 0.5), (0.7, 0.5), (1.0, 2.5))      # rush in, slow motion, rush out
SLOW, LAPSE = 0.5, 8.0
TIME = {
    "r01": {3: SNAP, 5: 6.0},
    "r02": {0: 6.0, 2: 6.0},
    "r03": {1: SNAP, 4: SNAP, 5: 4.0},
    "r05": {0: SNAP},
    "r06": {0: SNAP, 2: SNAP},
    "r07": {0: SNAP, 2: 2.5},
    "r09": {0: SNAP},
    "r11": {1: SLOW, 2: (1.0, (0.42, 0.75)), 4: SLOW},
    "r12": {2: 3.0},
    "r13": {1: 6.0, 5: 8.0},
    "r14": {2: SLOW},
    "r15": {0: LAPSE, 1: LAPSE, 2: LAPSE, 3: LAPSE},
    "r19": {1: LAPSE, 3: LAPSE},
    "r20": {0: SLOW, 4: 3.0},
    "r21": {1: SNAP},
    "r22": {3: 4.0},
    "r23": {3: 3.0},
    "r24": {0: 6.0, 1: 6.0, 2: 6.0},
    "r26": {2: SNAP},
    "r31": {2: ramp((0.0, 1.6), (0.4, 0.5), (0.8, 0.5), (1.0, 1.6))},
    "r32": {3: ramp((0.0, 1.5), (0.35, 1.5), (0.45, 0.5), (1.0, 0.5))},
    "r33": {3: 6.0},
}


def get(name):
    if name.startswith("v"):
        import v2
        return v2.get(name)
    if name not in REELS:
        raise SystemExit(f"unknown reel {name}")
    r = REELS[name]()
    for i, fx_ in TIME.get(name, {}).items():
        timed(r.shots[i], *(fx_ if isinstance(fx_, tuple) else (fx_,)))
    see_through(name, r.shots)
    return r


# Hand-picked per reel: (shot, look, how, from, to, turns back into the look at the end?).  shot: 0 first, "mid" middle, -1 last (2D map shots are skipped).
# u0 > 1 keeps the look for the whole shot (a thermal camera, an x-ray) and the shot still ends in the game picture when `to` is < 1 + ...
SEE = {
    "r01": [(0, "heat", "scan", 0.0, 0.55), ("mid", "blue", "dissolve", 0.0, 0.5), (-1, "blue", "sweep", 0.4, 0.95, True)],
    "r02": [(-1, "ghost", "dissolve", 0.4, 0.95, True)],
    "r03": [(0, "neon", "scan", 0.0, 0.6), (-1, "neon", "iris", 0.4, 0.95, True)],
    "r04": [(0, "neon", "iris", 0.0, 0.5)],
    "r05": [(0, "blue", "scan", 0.0, 0.6), ("mid", "heat", "sweep", 0.0, 0.5)],
    "r06": [("mid", "heat", "dissolve", 0.0, 0.45), (-1, "heat", "iris", 0.45, 0.95, True)],
    "r08": [(0, "ghost", "iris", 0.0, 0.5)],
    "r09": [(0, "blue", "scan", 0.0, 0.6)],
    "r10": [(0, "ghost", "sweep", 0.0, 0.5), (-1, "neon", "dissolve", 0.4, 0.95, True)],
    "r12": [(0, "heat", "scan", 0.0, 0.5), ("mid", "heat", "dissolve", 0.0, 0.45)],
    "r13": [(0, "blue", "scan", 0.0, 0.6)],
    "r16": [(0, "ghost", "dissolve", 0.0, 0.5)],
    "r18": [(0, "neon", "iris", 0.0, 0.5)],
    "r19": [("mid", "heat", "dissolve", 0.0, 0.5)],
    "r20": [("mid", "heat", "scan", 0.0, 0.45)],
    "r21": [(0, "blue", "sweep", 0.0, 0.5)],
    "r24": [(0, "blue", "scan", 0.0, 0.6), ("mid", "heat", "sweep", 0.0, 0.5), (-1, "neon", "scan", 0.4, 0.95, True)],
    "r25": [("mid", "ghost", "dissolve", 0.0, 0.5)],
    "r27": [(0, "neon", "scan", 0.0, 0.55)],
    "r28": [(0, "blue", "scan", 0.0, 0.6), ("mid", "blue", "dissolve", 0.0, 0.5)],
    "r30": [("mid", "heat", "sweep", 0.0, 0.5), (-1, "ghost", "scan", 0.4, 0.95, True)],
}


def see_through(name, shots):
    """Some reels turn between the game picture and a see-through look of the same frame (shots.holo); 2D map shots are skipped."""
    idx = [i for i, s in enumerate(shots) if s.paint is None]
    for spec in SEE.get(name, ()):
        at, look, how, u0, u1 = spec[:5]
        k = idx[0] if at == 0 else idx[-1] if at == -1 else idx[len(idx) // 2]
        holo(shots[k], look, how, u0, u1, back=len(spec) > 5)
