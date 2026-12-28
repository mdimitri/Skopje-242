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
        True,
        work_pose=None if pose == "free" else work,
        skin_model=groundskeeper(key) if hero is None else None,
    )


def upload_pose(models, key, data):
    if len(models) >= 64:
        gl3d.free_model(models.pop(next(iter(models)))[0])
    arrays, grip = data
    models[key] = gl3d.object_detail(gl3d.make_model(*arrays), "character"), grip


def person(models, key, x, y, z, yaw, pitch=0, roll=0):
    from render import _rigid_mat

    if key not in models:
        upload_pose(models, key, body(*key))
    model, grip = models[key]
    rl.draw_mesh(model.meshes[0], model.materials[0], _rigid_mat(x, y, z, yaw, pitch, -roll))
    return grip


def equipment(part):
    """Closed, opaque meshes using the same lighting as city vehicles."""
    if part in ("front", "rear"):
        radius = .215 if part == "front" else .32
        pos, colors = gl3d._cyl(0, 0, 0, radius, .235, np.array((25, 28, 30)), np.array((255, 195, 44)),
                                20, ("truck", 5))
        rgba = np.full((len(pos), 4), 255, np.uint8)
        rgba[:, :3] = colors.clip(0, 255)
        return gl3d.object_detail(gl3d.make_model(pos, np.zeros((len(pos), 2), np.float32), rgba), "vehicle")

    positions, normals, colors = [], [], []

    def box(a, h, b, length, height, width, color):
        for vertices, normal in gl3d.box_faces(a, h-height/2, b, length, height, width, bottom=True).values():
            positions.append(vertices)
            normals.extend([normal] * len(vertices))
            # actorLight removes the baked key before applying the live sun.
            shade = .58 + .48 * max(0, normal @ gl3d.SUN)
            rgb = np.clip(np.array((color.r, color.g, color.b))*shade, 0, 255).astype(np.uint8)
            colors.extend([(*rgb, 255)] * len(vertices))

    if part == "motor":
        box(-.27, 1.05, .29, .28, .22, .21, ORANGE)
        box(-.27, .91, .29, .22, .08, .19, rl.Color(*rl.RAYWHITE))
        for i in range(5):
            box(-.34 + .035*i, 1.06, .4, .015, .11, .015, DARK)
    else:
        box(0, .35, 0, 1.48, .21, .74, GREEN)
        # Narrow waist between the tyres. Keep the deck below the footrests.
        box(.09, .17, 0, .56, .12, 1.68, GOLD)
        box(.09, .105, 0, .58, .045, 1.7, DARK)
        box(-.48, .58, 0, .62, .33, .74, GREEN)
        box(-.49, .77, 0, .65, .065, .8, ORANGE)
        box(-.08, .72, 0, .42, .12, .58, RUBBER)
        box(-.28, .97, 0, .1, .49, .55, DARK)
        box(.62, .54, 0, .4, .21, .54, GREEN)
        for i in range(5):
            box(.827, .48+i*.03, 0, .015, .014, .4, RUBBER)
        for side in (-1, 1):
            box(.82, .61, .21*side, .034, .07, .1, rl.Color(*rl.RAYWHITE))
            box(.06, .34, .42*side, .48, .045, .18, RUBBER)
            box(-.52, .69, .47*side, .67, .056, .28, GREEN)
    pos = np.concatenate(positions)
    return gl3d.object_detail(gl3d.make_model(pos, np.zeros((len(pos), 2), np.float32), colors, normals), "vehicle")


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
    from render import _rigid_mat, _wheel_mat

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
        if not active and key not in models:
            # Keep the last working pose and its matching tool sockets while
            # a worker skins the next one. Player handoffs stay synchronous.
            previous = next((k for k in reversed(models) if k[0] == f.foot and k[3:] == key[3:]), None)
            if previous and shift.poses.want(key, ("groundskeeper", *key)):
                key = previous
        hop = 0 if f.foot else .19*math.sin(math.pi*amount)
        grip = person(models, key, f.p - offset*s, y + lift*amount + hop, f.q + offset*c, f.yaw,
                      f.pitch*amount, f.roll*amount)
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

    frame = _rigid_mat(f.p, y, f.q, f.yaw, f.pitch, -f.roll)

    def point(a, h, b):
        return rl.vector3_transform(V(a, h, b), frame)

    def rod(a, b, r, color):
        rl.draw_cylinder_ex(a, b, r, r, 10, color)

    def part(name, matrix):
        if name not in shift.parts:
            shift.parts[name] = equipment(name)
        model = shift.parts[name]
        rl.draw_mesh(model.meshes[0], model.materials[0], matrix)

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
        part("motor", frame)
        rl.draw_cylinder(head, 0.14, 0.18, 0.045, 14, ORANGE)
        rl.draw_cylinder(V(x, ground + 0.055, z), 0.084, 0.07, 0.07, 12, DARK)
        a = f.motor * 76 + f.swing * 28
        dx, dz = 0.37 * math.cos(a), 0.37 * math.sin(a)
        rod(V(x - dx, ground + 0.075, z - dz), V(x + dx, ground + 0.075, z + dz), 0.009, GOLD)
    else:
        part("chassis", frame)
        rod(point(.53, .54, 0), pivot, .043, STEEL)
        # Wheel contacts follow the ground independently of the sprung body.
        base = _rigid_mat(f.p, 0, f.q, f.yaw)
        for side in (-.49, .49):
            for name, x, r in (("rear", -.52, .32), ("front", .58, .215)):
                h = r + world.ground_y(f.p + x*c - side*s, f.q + x*s + side*c)
                steer = .42*f.steer if name == "front" else 0
                part(name, rl.Matrix(*_wheel_mat(base, f.phase/r, steer, x, h, side)))
