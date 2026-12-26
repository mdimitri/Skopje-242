"""Groundskeepers use the city skin weights, with two-hand IK and live tool sockets."""

from copy import copy
from functools import lru_cache
import math
import numpy as np
import pyray as rl
import characterart as art
import heromesh
import vehicles
import gl3d
from mowing import MOUNT

V = rl.Vector3
STEEL = rl.Color(177, 190, 192, 255)
DARK = rl.Color(34, 40, 44, 255)
RUBBER = rl.Color(22, 25, 30, 255)
ORANGE = rl.Color(244, 101, 24, 255)
GREEN = rl.Color(34, 128, 88, 255)
GOLD = rl.Color(255, 195, 44, 255)


@lru_cache(maxsize=2)
def groundskeeper(key):
    """Build two new weighted uniform variants without changing the street models."""
    base = heromesh.model(key, 2)
    m = copy(base)
    m.rgb = base.rgb.copy()
    foot = key == "Rabotnik"
    palette = {
        "Top": (177, 217, 43) if foot else (38, 95, 89),
        "Vest": (242, 104, 33),
        "Legs": (32, 57, 65),
        "Reflect": (230, 245, 225),
        "Hat": (248, 112, 29) if foot else (246, 200, 30),
    }
    for material, color in palette.items():
        m.rgb[base.of(material)] = color
    # Ear defenders, visor, reflective piping and belt radio in bind space.
    positions, normals, colors, joints = [], [], [], []

    def part(bone, origin, extent, color):
        for axis in range(3):
            for sign in (-1, 1):
                for a, b in ((-1, -1), (1, -1), (1, 1), (-1, -1), (1, 1), (-1, 1)):
                    normal = np.roll([sign, 0, 0], axis)
                    p = np.roll([sign, a, b * sign], axis)
                    positions.append(origin + p * np.array(extent) * 0.5)
                    normals.append(normal)
                    colors.append(color)
                    joints.append(heromesh.BONE_ID[bone])

    for side in (-1, 1):
        part("head", (0.188 * side, 1.396, 0.019), (0.092, 0.18, 0.15), (30, 37, 43))
        part("head", (0.237 * side, 1.397, 0.019), (0.025, 0.128, 0.116), (244, 125, 24))
        part("head", (0.188 * side, 1.496, 0.018), (0.033, 0.13, 0.033), (38, 42, 45))
        part("head", (0.152 * side, 1.435, 0.154), (0.032, 0.026, 0.186), (29, 36, 39))
        part("head", (0.086 * side, 1.433, 0.255), (0.161, 0.078, 0.026), (34, 57, 65))
        part("head", (0.086 * side, 1.455, 0.27), (0.126, 0.012, 0.008), (118, 166, 174))
        part("torso", (side * 0.105, 0.93, -0.161), (0.039, 0.35, 0.024), (226, 242, 219))
    part("head", (0, 1.445, 0.26), (0.055, 0.029, 0.03), (26, 35, 38))
    part("pelvis", (0.215, 0.704, -0.075), (0.083, 0.16, 0.098), (34, 38, 39))
    part("pelvis", (0.227, 0.816, -0.09), (0.014, 0.099, 0.014), (27, 31, 34))
    part("pelvis", (0.259, 0.731, -0.075), (0.012, 0.036, 0.068), (121, 179, 156))
    m.pos = np.vstack((base.pos, positions)).astype(np.float32)
    m.nrm = np.vstack((base.nrm, normals)).astype(np.float32)
    m.weight = np.vstack((base.weight, np.eye(base.weight.shape[1], dtype=np.float32)[joints]))
    m.rgb = np.vstack((m.rgb, colors)).astype(np.float32)
    m.faces = {True: np.r_[base.faces[True], np.arange(len(base.pos), len(m.pos))]}
    m.uv = {True: np.vstack((base.uv[True], np.zeros((len(joints), 2), np.float32)))}
    return m


def body(foot, step, swing, hero, pose="work", amount=8):
    key = "Rabotnik" if foot else "Parkingar"
    arch = vehicles.PED_IDS.index(key) if hero is None else 100 + hero
    index = art.DESIGNS[arch]
    key = art._CAST[index][0]
    walking = step >= 0 and (foot or pose == "free")
    frame = art.WALK_BASE + step if walking else 13 if pose == "beer" or (pose == "work" and not foot) else 12
    bones = art._pose(index, 2, frame)
    angle = swing / 6

    def work(g, W):
        u = amount / 8
        if pose == "beer":
            # Raise the can from the knee to the mouth and tip the head back.
            r, p = W["head"]
            W["head"] = r @ heromesh._rot(-16 * u), p
            g.arm(W, "-1", (-.19 + .15*u, .69 + (p[1] - .64)*u, .37 - .05*u))
            if swing:
                g.arm(W, "1", (-.13, .77, .36))
            return
        if not foot:
            # The stock seated hero reaches far forward for motorcycle handlebars.
            shift = (0, .23 * (1-u), -W["thigh1"][1][2])
            for name, (r, p) in W.items():
                W[name] = r, p + shift
        # Rotate the upper body about the spine, preserving the leg cycle.
        pivot = W["torso"][1]
        rot = heromesh._rot(7 if foot else 10, -angle * 22, -angle * 4)
        if not foot:
            rot = rot @ W["torso"][0].T
        for name in ("torso", "head", "arm1", "arm-1"):
            r, p = W[name]
            W[name] = rot @ r, pivot + rot @ (p - pivot)
        r, p = W["head"]
        W["head"] = (r @ heromesh._rot(9, -angle * 12) if foot else heromesh._rot(2, -angle * 12)), p
        for s in (-1, 1):
            if foot:
                target = (s * 0.19 - angle * 0.20, 0.84 + 0.045 * s, 0.27 + 0.07 * s + 0.04 * angle * s)
            else:
                target = (s * 0.23, 0.99 + angle * s * 0.08, 0.37)
                step_up = min(1, u * 2) if s == 1 else max(0, 2*u - 1)
                g.leg(W, str(s), (s * 0.21, .09 + .25*step_up, .33*step_up))
            g.arm(W, str(s), u*np.array(target) + (1-u)*np.array((s*.25, .65, .07)))

    return heromesh.mesh(
        key,
        bones,
        frame,
        2,
        0.88 * art.scale(arch),
        1,
        walking,
        False,
        False,
        work_pose=None if pose == "free" else work,
        skin_model=groundskeeper(key) if hero is None else None,
    )


def person(models, key, x, y, z, yaw):
    if key not in models:
        if len(models) >= 64:
            gl3d.free_model(models.pop(next(iter(models)))[0])
        arrays, grip = body(*key)
        models[key] = gl3d.make_model(*arrays), grip
    model, grip = models[key]
    rl.draw_model_ex(model, V(x, y, z), V(0, 1, 0), -math.degrees(yaw), V(1, 1, 1), rl.WHITE)
    return grip


def smooth(u):
    u = min(1, max(0, u))
    return u*u*(3 - 2*u)


def bench(f, world, models):
    x, z, yaw = f.bench
    y = world.ground_y(x, z)
    rl.rl_push_matrix()
    rl.rl_translatef(x, y, z)
    rl.rl_rotatef(-math.degrees(yaw), 0, 1, 0)
    for i in range(4):
        rl.draw_cube(V(-.15 + .12*i, .43, 0), .106, .052, 1.86, GREEN)
    for i in range(3):
        rl.draw_cube(V(-.23 - .02*i, .57 + .13*i, 0), .05, .106, 1.86, GREEN)
    for side in (-.72, .72):
        for a in (-.18, .18):
            rl.draw_cube(V(a, .19, side), .06, .48, .06, DARK)
        rl.draw_cube(V(-.3, .64, side), .05, .53, .05, DARK)
        rl.draw_cube(V(0, .39, side), .52, .06, .066, DARK)
    rl.rl_pop_matrix()
    if f.state != "rest":
        return
    t = f.elapsed
    sip = smooth(min((t - 1) % 9, 3 - (t - 1) % 9)) if t > 1 else 0
    x, y, z = x + .12*math.cos(yaw), y - .15, z + .12*math.sin(yaw)
    grip = person(models, (f.foot, -1, .34 < t < .92, None, "beer", round(sip*8)), x, y, z, yaw)[0]
    rl.rl_push_matrix()
    rl.rl_translatef(x, y, z)
    rl.rl_rotatef(-math.degrees(yaw), 0, 1, 0)
    rl.rl_translatef(*grip)
    rl.rl_rotatef(76*sip, 0, 0, 1)
    rl.draw_cylinder(V(0, -.09, 0), .048, .048, .19, 12, STEEL)
    rl.draw_cylinder(V(0, -.08, 0), .05, .05, .17, 12, GOLD)
    rl.draw_cylinder(V(0, -.03, 0), .051, .051, .06, 12, GREEN)
    rl.draw_cube(V(0, .103, 0), .038, .01 if t < .65 else .034, .016, DARK)
    rl.rl_pop_matrix()


def border(f, world, t):
    pulse = .5 + .5*math.sin(4*t)
    # Short segments follow the terrain. A translucent skirt blooms around the core.
    rl.rl_draw_render_batch_active()
    rl.rl_disable_depth_mask()
    rl.rl_disable_backface_culling()
    rl.rl_begin(rl.RL_QUADS)
    for x, z, dx, dz, n in ((f.x, f.z, 1, 0, f.w), (f.x, f.z+f.h, 1, 0, f.w),
                             (f.x, f.z, 0, 1, f.h), (f.x+f.w, f.z, 0, 1, f.h)):
        y = world.ground_y(x, z)
        for _ in range(n):
            a, b = x + dx, z + dz
            h = world.ground_y(a, b)
            for low, high, alpha, top in ((.05, .13, 210, 255), (.13, .48 + .22*pulse, 105, 0)):
                for u, v, w, strength in ((x, y+low, z, alpha), (a, h+low, b, alpha),
                                          (a, h+high, b, top), (x, y+high, z, top)):
                    rl.rl_color4ub(160, 255, 66, int(strength*(.65 + .35*pulse)))
                    rl.rl_vertex3f(u, v, w)
            x, z, y = a, b, h
    rl.rl_end()
    rl.rl_draw_render_batch_active()
    rl.rl_enable_backface_culling()
    rl.rl_enable_depth_mask()


def fragments(f, world):
    for x, z, k in f.debris:
        p = V(x, world.ground_y(x, z) + .045, z)
        rl.draw_cube(p, .13 if k == 1 else .36, .085, .12 if k == 1 else .05, rl.GRAY if k == 1 else rl.BROWN)
    for x, z, u, v, up, k, t in f.flying:
        p = V(x + u*t, world.ground_y(x, z) + .09 + t*(up - 4.905*t), z + v*t)
        if k == 1:
            rl.draw_sphere_ex(p, .075, 4, 5, rl.GRAY)
        else:
            r = .18 if k else .085
            dx, dy = r*math.cos(19*t + u), r*math.sin(19*t + u)
            rl.draw_cylinder_ex(V(p.x-dx, p.y-dy, p.z), V(p.x+dx, p.y+dy, p.z+.04),
                                .034 if k else .018, .016 if k else .002, 5, rl.BROWN if k else rl.LIME)


def draw(f, world, models, shift, hero):
    bench(f, world, models)
    if f.state in ("gone", "off"):
        return
    fragments(f, world)
    active = shift.active is f
    y = world.ground_y(f.p, f.q)
    c, s = math.cos(f.yaw), math.sin(f.yaw)
    buzz = .012*math.sin(104*f.motor)
    y += buzz + (0 if f.foot else f.bounce)
    lift = 0 if f.foot else .12
    grip = None
    carry = 0

    def mount(who, amount, side):
        nonlocal grip, carry
        offset = (1-amount)*side
        step = int(f.phase * 12) % 16 if abs(f.speed) > .08 and f.foot and amount == 1 else -1
        key = f.foot, step, round(6 * (f.swing if f.foot else f.steer)), who, "work", round(8*amount)
        hop = 0 if f.foot else .19*math.sin(math.pi*amount)
        grip = person(models, key, f.p - offset*s, y + lift*amount + hop, f.q + offset*c, f.yaw)
        carry = amount

    if active and shift.entry < MOUNT:
        mount(None, 1 - smooth(shift.entry/MOUNT), -shift.side)
    elif not active and f.working:
        mount(None, 1, 0)
    elif f.state != "rest":
        x, z, yaw = f.worker
        step = -1 if f.state == "watch" and f.watching else int(f.stride * 10) % 16
        person(models, (f.foot, step, 0, None, "free"), x, world.ground_y(x, z), z, yaw)
    if active:
        walk = shift.duration - MOUNT
        if shift.entry < walk:
            x, z, yaw = shift.origin
            a, b = shift.beside(f)
            u = smooth(shift.entry / walk) * (1 - smooth((shift.exit or 0) / MOUNT))
            yaw += math.remainder(math.atan2(b-z, a-x) - yaw, math.tau) * min(1, u*5)
            step = int(math.hypot(a-x, b-z)*u*10) % 16
            x, z = x+(a-x)*u, z+(b-z)*u
            person(models, (f.foot, step, 0, hero, "free"), x, world.ground_y(x, z), z, yaw)
        else:
            mount(hero, smooth((shift.entry - walk - (shift.exit or 0))/MOUNT), shift.side)
    if f.foot:
        y -= .78*(1-carry)

    def point(a, h, b):
        return V(f.p + a * c - b * s, y + h + a*f.pitch + b*f.roll, f.q + a * s + b * c)

    def rod(a, b, r, color):
        rl.draw_cylinder_ex(a, b, r, r, 10, color)

    def box(a, h, b, l, t, w, col):
        rl.rl_push_matrix()
        rl.rl_translatef(f.p, y, f.q)
        rl.rl_rotatef(-math.degrees(f.yaw), 0, 1, 0)
        rl.rl_rotatef(math.degrees(f.pitch), 0, 0, 1)
        rl.rl_rotatef(-math.degrees(f.roll), 1, 0, 0)
        rl.draw_cube(V(a, h, b), l, t, w, col)
        rl.rl_pop_matrix()

    hands = [point(.32, .88 + lift, side*.21) for side in (-1, 1)]
    if grip and carry > .8:
        hands = [point(x, h + lift, z) for x, h, z in (grip[0], grip[2])]
    for hand in hands:
        rl.draw_sphere_ex(hand, 0.063, 5, 8, DARK)
    rod(*hands, 0.023, RUBBER)
    pivot = rl.vector3_lerp(*hands, .5)
    if f.foot:
        x, z = f.head()
        ground = world.ground_y(x, z) + 1.5*buzz
        head = V(x, ground + 0.125, z)
        rear = point(-0.24, 1.02, 0.29)
        rod(rear, pivot, 0.037, DARK)
        rod(pivot, head, 0.023, STEEL)
        box(-0.27, 1.05, 0.29, 0.28, 0.22, 0.21, ORANGE)
        box(-0.27, 0.91, 0.29, 0.22, 0.08, 0.19, rl.RAYWHITE)
        for i in range(5):
            box(-0.34 + 0.035 * i, 1.06, 0.40, 0.015, 0.11, 0.015, DARK)
        rl.draw_cylinder(head, 0.14, 0.18, 0.045, 14, ORANGE)
        rl.draw_cylinder(V(x, ground + 0.055, z), 0.084, 0.07, 0.07, 12, DARK)
        a = f.motor * 76 + f.swing * 28
        dx, dz = 0.37 * math.cos(a), 0.37 * math.sin(a)
        rod(V(x - dx, ground + 0.075, z - dz), V(x + dx, ground + 0.075, z + dz), 0.009, GOLD)
    else:
        box(0, 0.35, 0, 1.48, 0.21, 0.78, GREEN)
        box(0.12, 0.17, 0, 1.14, 0.12, 1.68, GOLD)
        box(0.12, 0.105, 0, 1.16, 0.045, 1.7, DARK)
        box(-0.48, 0.58, 0, 0.62, 0.33, 0.79, GREEN)
        box(-0.49, 0.77, 0, 0.65, 0.065, 0.8, ORANGE)
        box(-0.08, 0.72, 0, 0.42, 0.12, 0.58, RUBBER)
        box(-0.28, 0.97, 0, 0.1, 0.49, 0.55, DARK)
        box(0.62, 0.54, 0, 0.4, 0.21, 0.54, GREEN)
        for i in range(5):
            box(0.827, 0.48 + i * 0.03, 0, 0.015, 0.014, 0.4, RUBBER)
        rod(point(0.53, 0.54, 0), pivot, 0.043, STEEL)
        for side in (-1, 1):
            box(0.82, 0.61, 0.21 * side, 0.034, 0.07, 0.1, rl.RAYWHITE)
            for x, r in ((-0.52, 0.32), (0.58, 0.215)):
                z = side * 0.49
                hub = point(x, 0, z)
                h = r + world.ground_y(hub.x, hub.z) - hub.y
                rod(point(x, h, z - 0.118), point(x, h, z + 0.118), r, RUBBER)
                z += side * 0.12
                rod(point(x, h, z), point(x, h, z + 0.022 * side), r * 0.62, GOLD)
                for k in range(3):
                    a = f.phase / r + k * math.tau / 3
                    rl.draw_sphere_ex(
                        point(x + r * 0.36 * math.cos(a), h + r * 0.36 * math.sin(a), z + 0.025 * side),
                        0.024,
                        5,
                        6,
                        DARK,
                    )
