"""Third-person flight along the Macedonia Square to Stone Bridge centreline."""

import math

# Stone Bridge south abutment and deck tangent, in world metres.
X, Z = 352.63, 93.58
YAW = math.atan2(-146.37, 161.86)
C, S = math.cos(YAW), math.sin(YAW)


def point(s, side):
    # Skirt the rectangular reflecting pool on the east side of the square.
    bend = max(0.0, min(1.0, (-s - 12) / 18))
    side += 10 * bend * bend * (3 - 2 * bend)
    return X + C * s - S * side, Z + S * s + C * side


def floor(world, s, side):
    x, z = point(s, side)
    deck = world.deck_h(x, z)
    return max(world.ground_y(x, z), deck if deck is not None else -math.inf)


def runner(t):
    # The thief doubles back when the far exit is blocked. No miss can lock out either objective.
    phase = (4.8 * t + 12) % 264
    s = 80 - abs(phase - 132)
    side = math.sin(s * 0.19) * (1.0 + min(2.0, max(0.0, -s * 0.1)))
    return s, side, 1 if phase < 132 else -1


def start(wind):
    return {
        "s": -43.0,
        "side": 0.0,
        "height": 6.0,
        "speed": 4.8,
        "drift": 0.0,
        "time": 0.0,
        "wind": wind,
        "yaw": YAW,
        "hits": 0,
        "shot": None,
        "splat": None,
        "wiggle": 0.0,
        "finish": 0.0,
    }


def update(c, world, dt, forward, strafe, lift, drop, follow):
    dt = min(dt, 0.06)
    c["time"] += dt
    t = c["time"]
    s, side, direction = runner(t)
    turn = math.remainder(YAW + (math.pi if direction < 0 else 0) - c["yaw"], math.tau)
    c["yaw"] += turn * (1 - math.exp(-4 * dt))
    speed = direction * (4.8 + forward * 7)
    drift = direction * strafe * 6
    if follow:
        speed = direction * 4.8 + max(-6, min(6, (s - c["s"]) * 2))
        drift = max(-5, min(5, (side - c["side"]) * 3))
    blend = 1 - math.exp(-5 * dt)
    c["speed"] += (speed - c["speed"]) * blend
    c["drift"] += (drift - c["drift"]) * blend
    c["s"] = (
        max(s - 8, min(s + 1.5, c["s"] + c["speed"] * dt))
        if direction > 0
        else max(s - 1.5, min(s + 8, c["s"] + c["speed"] * dt))
    )
    c["side"] = max(-5, min(5, c["side"] + c["drift"] * dt))
    c["height"] = max(3.6, min(12, c["height"] + lift * dt * 5))
    if drop and not c["shot"] and c["wiggle"] <= 0 and c["hits"] < 2:
        c["wiggle"] = 0.58
    if c["wiggle"] > 0:
        before = c["wiggle"]
        c["wiggle"] = max(0, before - dt)
        if before > 0.34 >= c["wiggle"]:
            y = floor(world, c["s"], 0) + c["height"] - 0.15
            c["shot"] = [c["s"] - 0.25 * direction, c["side"], y, c["speed"], c["drift"] + c["wind"], 0.0]
    shot = c["shot"]
    if shot:
        shot[0] += shot[3] * dt
        shot[1] += shot[4] * dt
        shot[2] += shot[5] * dt - 4.905 * dt * dt
        shot[5] -= 9.81 * dt
        ground = floor(world, shot[0], shot[1])
        hit = (
            math.hypot(s - shot[0], side - shot[1]) < 1.12
            and shot[2] <= floor(world, s, side) + 1.78
            and (s < 0) == (c["hits"] == 0)
        )
        if hit or shot[2] <= ground:
            c["shot"] = None
            c["splat"] = [shot[0], shot[1], t, hit]
            if hit:
                c["hits"] += 1
                c["message"] = (
                    "Гу-гу! Сега на Камен мост!" if c["hits"] == 1 else "Два од два! Полицијата го стигна."
                )
            else:
                c["message"] = "Пробај пак. Внимавај на ветерот и на целната зона."
    if c["hits"] == 2:
        c["finish"] += dt
    return c["finish"] > 1.3


def camera(c, world):
    import pyray as rl

    x, z = point(c["s"], c["side"])
    y = floor(world, c["s"], 0) + c["height"]
    dx, dz = math.cos(c["yaw"]), math.sin(c["yaw"])
    eye = rl.Vector3(x - 2.55 * dx, y + 1.85, z - 2.55 * dz)
    cam = rl.Camera3D(eye, rl.Vector3(x + dx, y - 2.96, z + dz), rl.Vector3(0, 1, 0), 78, rl.CAMERA_PERSPECTIVE)
    return cam, (x - 170, z - 170, x + 170, z + 170)


_plumage = None


def plumage():
    """One smooth, softly shaded unit ellipsoid reused for every joint and feather."""
    global _plumage
    if _plumage is None:
        import numpy as np

        import gl3d

        lat, lon = np.mgrid[-math.pi / 2 : math.pi / 2 : 13j, 0 : math.tau : 21j]
        p = np.stack((np.cos(lat) * np.cos(lon), np.sin(lat), np.cos(lat) * np.sin(lon)), axis=-1)
        a, b, d, e = p[:-1, :-1], p[1:, :-1], p[1:, 1:], p[:-1, 1:]
        pos = np.stack((a, b, d, a, d, e), axis=2).reshape(-1, 3)
        light = np.clip(0.76 + pos @ [-0.13, 0.32, 0.16], 0.48, 1.0)
        colors = np.full((len(pos), 4), 255, np.uint8)
        colors[:, :3] = light[:, None] * 255
        _plumage = gl3d.make_model(pos, np.zeros((len(pos), 2)), colors)
    return _plumage


def draw_bird(c, world):
    import pyray as rl

    def oval(x, y, z, a, b, d, color):
        rl.rl_push_matrix()
        rl.rl_translatef(x, y, z)
        rl.rl_scalef(a, b, d)
        rl.draw_model(plumage(), rl.Vector3(0, 0, 0), 1.0, rl.Color(*color, 255))
        rl.rl_pop_matrix()

    t = c["time"]
    x, z = point(c["s"], c["side"])
    wave = math.sin(t * 21)
    bounce = math.sin(math.pi * c["wiggle"] / 0.58)
    wiggle = bounce * math.sin(32 * c["wiggle"])
    ash, pearl, ink = (157, 172, 196), (240, 244, 255), (39, 45, 73)
    rose, teal = (255, 139, 145), (45, 164, 151)
    rl.rl_push_matrix()
    rl.rl_translatef(x, floor(world, c["s"], 0) + c["height"] + 0.023 * wave + 0.09 * bounce, z)
    rl.rl_scalef(1.32, 1.32, 1.32)
    rl.rl_rotatef(-math.degrees(c["yaw"]) + wiggle * 14, 0, 1, 0)
    rl.rl_rotatef(-c["drift"] * 3 + wiggle * 8, 1, 0, 0)
    rl.rl_rotatef(-bounce * 20, 0, 0, 1)
    oval(0, 0, 0, 0.24, 0.17, 0.165, ash)
    oval(0.07, -0.04, 0, 0.18, 0.145, 0.154, pearl)
    for i in range(-3, 4):
        oval(
            -0.26,
            0.025 + bounce * 0.05,
            i * 0.035,
            0.155 - 0.012 * abs(i),
            0.024,
            0.033,
            ink if abs(i) == 3 else ash,
        )
    for sign in (-1, 1):
        oval(-0.15, -0.115, sign * 0.066, 0.078, 0.024, 0.024, rose)
        for toe in (-1, 0, 1):
            oval(-0.22, -0.11, sign * 0.066 + toe * 0.017, 0.033, 0.011, 0.009, rose)
        rl.rl_push_matrix()
        rl.rl_translatef(0, 0.045, sign * 0.115)
        rl.rl_rotatef(sign * (16 + wave * 38), 1, 0, 0)
        oval(0, 0, sign * 0.115, 0.15, 0.051, 0.165, ash)
        rl.rl_translatef(0, 0, sign * 0.197)
        rl.rl_rotatef(sign * math.sin(t * 21 - 0.8) * 24, 1, 0, 0)
        for i in range(7):
            oval(
                0.10 - 0.044 * i,
                0,
                sign * (0.119 - 0.012 * i),
                0.039,
                0.021,
                0.185 - 0.012 * i,
                pearl if i < 2 else ink,
            )
            oval(0.10 - 0.044 * i, 0.012, sign * 0.038, 0.04, 0.021, 0.096, ash)
        rl.rl_pop_matrix()
    oval(0.13, 0.105, 0, 0.147, 0.122, 0.136, teal)
    oval(0.13, 0.143, 0, 0.137, 0.103, 0.139, (126, 103, 181))
    rl.rl_translatef(0.165 + 0.023 * wave, 0.222, 0.0)
    rl.rl_rotatef(44 * math.sin(t * 2.7) + bounce * 105, 0, 1, 0)
    oval(0, 0, 0, 0.146, 0.14, 0.15, (91, 114, 151))
    oval(0.135, -0.026, 0, 0.082, 0.038, 0.046, (255, 181, 70))
    for sign in (-1, 1):
        eye = 0.006 if t % 3.8 < 0.12 else 0.047
        oval(0.022, 0.02, sign * 0.14, 0.043, eye, 0.021, ink)
        oval(0.013, 0.034, sign * 0.16, 0.011, eye * 0.27, 0.006, pearl)
        oval(0.007, -0.039, sign * 0.136, 0.035, 0.017, 0.007, rose)
    rl.rl_pop_matrix()


def scene(c, world):
    import pyray as rl

    import characterart
    import vehicles

    draw_bird(c, world)
    t = c["time"]
    peds = []
    for i in range(3):
        gap = (0, 0.42, 0.68)[i] * max(0.22, 1 - c["finish"])
        s, side, _ = runner(t - gap)
        side += (0, 0.58, -0.58)[i]
        x, z = point(s, side)
        h = floor(world, s, side)
        arch = vehicles.COP if i else vehicles.PED_IDS.index("Jogger")
        frame = (
            characterart.RUN_BASE + int((t * 1.7 + i * 0.25) * characterart.GAIT_STEPS) % characterart.GAIT_STEPS
        )
        ahead, across, _ = runner(t - gap + 0.05)
        ax, az = point(ahead, across + (0, 0.58, -0.58)[i])
        peds.append((x, h, z, math.atan2(az - z, ax - x), arch, 0, frame, 0))
        if i == 0:
            rl.draw_circle_3d(rl.Vector3(x, h + 0.07, z), 1.12, rl.Vector3(1, 0, 0), 90, rl.GOLD)
            rl.draw_sphere(rl.Vector3(x, h + 2.17, z), 0.13, rl.GOLD)
    if c["shot"]:
        s, side, h = c["shot"][:3]
        x, z = point(s, side)
        rl.draw_sphere(rl.Vector3(x, h, z), 0.108, rl.RAYWHITE)
        rl.draw_sphere(rl.Vector3(x, h + 0.095, z), 0.071, rl.WHITE)
    if c["splat"]:
        s, side, at, hit = c["splat"]
        age = t - at
        if age < 1.5:
            if hit:
                s, side, _ = runner(t)
            x, z = point(s, side)
            h = floor(world, s, side) + (1.73 if hit else 0.04)
            for i in range(11):
                a = i * 2.4
                r = min(0.43, age * 2) * (i % 4) / 3
                rl.draw_sphere(
                    rl.Vector3(x + math.cos(a) * r, h + max(0, age * (1.9 - age * 5)), z + math.sin(a) * r),
                    (0.15 if not i else 0.055) * (1 - age / 1.5),
                    rl.WHITE,
                )
    return peds


def frame(sim, c, w, h, dt, renderer, streamer, ring_want, present, particles, t, aud, night):
    import pyray as rl

    import font

    from .caseview import GOLD, INK, PAPER, label

    world = sim.missions.world
    down = rl.is_key_down
    hits = c["hits"]
    dropping = rl.is_key_pressed(rl.KEY_SPACE) or font.clicked()
    back = font.key_pressed(rl.KEY_ESCAPE)
    won = update(
        c,
        world,
        dt,
        down(rl.KEY_W) - down(rl.KEY_S),
        down(rl.KEY_D) - down(rl.KEY_A),
        down(rl.KEY_E) - down(rl.KEY_Q),
        dropping,
        down(rl.KEY_R),
    )
    if hits != c["hits"] or (dropping and c["wiggle"] == 0.58):
        aud.play("bird_pigeon", 0.75, 1.35 if hits != c["hits"] else 1.1)
    aud.update(paused=True)
    aud.reap()
    cam, rect = camera(c, world)
    x, z = point(c["s"], c["side"])
    if streamer.building_stream:
        streamer.building_stream.camera(cam, h)
    streamer.focus = (x, z)
    streamer.update(ring_want(x, z, 170, 125, cam_=cam)[0], True, 3.0)
    renderer.heli_view = False
    renderer.view_far, renderer.far_keys, renderer.far_sprite = 850.0, (x, z), 420.0
    renderer.prepare_far(cam, 0.0)
    night.prepare(cam, rect, 26.0, sim, sim.clock.dark, h, True)
    rl.begin_drawing()
    present.begin()
    try:
        rl.clear_background(rl.Color(86, 122, 158, 255))
        renderer.draw(cam, 0.0, rect, 26.0, sim, particles, t + c["time"], True, 0.13, True)
        night.footprints = getattr(renderer, "footprints", ())
        night.draw(cam, rect, 26.0, sim, sim.clock.dark, t + c["time"], w, h, True, renderer.frustum)
        s, side, direction = runner(c["time"])
        gap = (s - c["s"]) * direction
        wind = "→" if c["wind"] * direction > 0 else "←"
        zone = "Плоштад Македонија" if not c["hits"] else "Камен мост"
        goal = f"{c['hits']}/2   ·   {zone}    /    Ветер {wind}    /    Висина {c['height']:.1f} м"
        rl.draw_rectangle(0, 0, w, 44, INK)
        label(goal, 18, 0, w - 36, 44, 19, GOLD, True)
        rl.draw_rectangle(0, h - 82, w, 82, INK)
        status = (
            "Целта е под тебе"
            if abs(gap) < 1
            else f"Целта е {abs(gap):.1f} м " + ("напред" if gap > 0 else "назад")
        )
        sideways = (side - c["side"]) * direction
        if abs(sideways) >= 1:
            lateral = f"{abs(sideways):.1f} м " + ("десно" if sideways > 0 else "лево")
            status = "Целта е " + lateral if abs(gap) < 1 else status + "   /   " + lateral
        if (s < 0) != (c["hits"] == 0):
            status = "Почекај да се врати во зоната. Држи R за да го следиш."
        if c["splat"] and c["time"] - c["splat"][2] < 1.9:
            status = c["message"]
        label(status, 18, h - 80, w - 36, 36, 19, GOLD, True)
        label(
            "W/S  темпо    A/D  настрана    Q/E  висина    R  следи    Space  измет    Esc  назад",
            18,
            h - 44,
            w - 36,
            42,
            16,
            PAPER,
        )
    finally:
        present.end(False, False)
        rl.end_drawing()
    if won or back:
        c.pop("flying")
        if won:
            sim.missions.submit_case()
