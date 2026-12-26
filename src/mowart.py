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


def body(foot, step, swing, hero):
    key = "Rabotnik" if foot else "Parkingar"
    arch = vehicles.PED_IDS.index(key) if hero is None else 100 + hero
    index = art.DESIGNS[arch]
    key = art._CAST[index][0]
    walking = foot and step >= 0
    frame = art.WALK_BASE + step if walking else 12 if foot else 13
    bones = art._pose(index, 2, frame)
    angle = swing / 6

    def work(g, W):
        # Rotate the upper body about the spine, preserving the leg cycle.
        pivot = W["torso"][1]
        rot = heromesh._rot(7 if foot else 10, -angle * 22, -angle * 4)
        for name in ("torso", "head", "arm1", "arm-1"):
            r, p = W[name]
            W[name] = rot @ r, pivot + rot @ (p - pivot)
        r, p = W["head"]
        W["head"] = r @ heromesh._rot(9 if foot else -8, -angle * 12), p
        for s in (-1, 1):
            if foot:
                target = (s * 0.19 - angle * 0.20, 0.84 + 0.045 * s, 0.27 + 0.07 * s + 0.04 * angle * s)
            else:
                target = (s * 0.23, 0.99 + angle * s * 0.08, 0.37)
                g.leg(W, str(s), (s * 0.21, 0.34, 0.33))
            g.arm(W, str(s), target)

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
        work_pose=work,
        skin_model=groundskeeper(key) if hero is None else None,
    )


def draw(f, world, models, hero):
    step = int(f.phase * 12) % 16 if abs(f.speed) > 0.08 and f.foot else -1
    key = f.foot, step, round(6 * (f.swing if f.foot else f.steer)), hero
    if key not in models:
        if len(models) >= 64:
            gl3d.free_model(models.pop(next(iter(models)))[0])
        arrays, grip = body(*key)
        models[key] = gl3d.make_model(*arrays), grip
    model, grip = models[key]
    y = world.ground_y(f.p, f.q)
    c, s = math.cos(f.yaw), math.sin(f.yaw)

    def point(a, h, b):
        return V(f.p + a * c - b * s, y + h, f.q + a * s + b * c)

    def rod(a, b, r, color):
        rl.draw_cylinder_ex(a, b, r, r, 10, color)

    def box(a, h, b, l, t, w, col):
        rl.rl_push_matrix()
        rl.rl_translatef(f.p, y, f.q)
        rl.rl_rotatef(-math.degrees(f.yaw), 0, 1, 0)
        rl.draw_cube(V(a, h, b), l, t, w, col)
        rl.rl_pop_matrix()

    lift = 0 if f.foot else 0.12 + 0.009 * math.sin(11 * f.phase)
    rl.draw_model_ex(model, point(0, lift, 0), V(0, 1, 0), -math.degrees(f.yaw), V(1, 1, 1), rl.WHITE)
    hands = [point(x, h + lift, z) for x, h, z in (grip[0], grip[2])]
    for hand in hands:
        rl.draw_sphere_ex(hand, 0.063, 5, 8, DARK)
    rod(*hands, 0.023, RUBBER)
    mid = V(*((np.array(tuple(grip[0])) + np.array(tuple(grip[2]))) * 0.5))
    pivot = point(mid.x, mid.y + lift, mid.z)
    if f.foot:
        x, z = f.head()
        ground = world.ground_y(x, z)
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
        a = f.phase * 37 + f.swing * 28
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
                rod(point(x, r, z - 0.118), point(x, r, z + 0.118), r, RUBBER)
                z += side * 0.12
                rod(point(x, r, z), point(x, r, z + 0.022 * side), r * 0.62, GOLD)
                for k in range(3):
                    a = f.phase / r + k * math.tau / 3
                    rl.draw_sphere_ex(
                        point(x + r * 0.36 * math.cos(a), r + r * 0.36 * math.sin(a), z + 0.025 * side),
                        0.024,
                        5,
                        6,
                        DARK,
                    )
