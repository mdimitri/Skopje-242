"""The umbrella while its owner shakes the rain off it: how it turns, folds and pops open, and the drops that fly.
The arm poses and the timelines are in actions.py."""
import math

import pyray as rl

import actions
import gl3d

_CLOSED = None
DROP = rl.Color(188, 220, 255, 235)


def closed_models():
    """The same 16 umbrellas folded: a slim cone around the upper shaft."""
    global _CLOSED
    if _CLOSED is None:
        _CLOSED = [gl3d._make_umbrella(.055, .5, design, ca, cb, rim_y=.42) for _, _, design, ca, cb in gl3d._UMB_SPECS]
    return _CLOSED


def look(name, t):
    """-> (folded, canopy width, lean forward, lean sideways, turn around the shaft, drops) at t seconds into an animation.
    drops: None or (where from: 'rim' / 'edge' / 'shaft' / 'hand', seconds since it began, throw)."""
    T = actions.UMB_SECONDS[name]
    fade = min(1., t / .15, (T - t) / .2)
    if name == 'jiggle':
        return False, 1. + .05 * math.sin(t * 38), .06 * math.sin(t * 19) * fade, .26 * math.sin(t * 25) * fade, .2 * math.sin(t * 25), ('rim', t, .9)
    if name == 'spin':
        turn = 22 * t * t / (1 + t)
        return False, 1. + .08 * fade, -.06, .08 * math.sin(t * 7) * fade, turn, ('rim', t, 1.5) if t > .3 else None
    if name == 'tip':
        k = math.sin(math.pi * min(1., t / T)) ** .6
        return False, 1., -.06 - .75 * k, .1 * math.sin(t * 17) * k * (t > T / 2), 0., ('edge', t - .35, .3) if .35 < t < T - .25 else None
    if name == 'check':
        return False, 1., -.06, .14 * math.sin(t * 3) * fade, 0., ('hand', t - 1.3, .8) if 1.3 < t < 1.9 else None
    # close: fold, three shakes, pop open with a little overshoot
    low = -1.75                                            # folded, it points out ahead and down, clear of the face
    if t < .35:
        return False, 1. - .72 * t / .35, -.06 + (low + .06) * t / .35, 0., 0., None
    if t < 2.0:
        return True, 1., low + .2 * math.sin(t * 24), .12 * math.sin(t * 19), t * 3, ('shaft', t - .5, .7) if .5 < t else None
    k = min(1., (t - 2.0) / .45)
    width = .3 + .7 * k + .28 * math.sin(math.pi * k) + .07 * math.sin((t - 2.0) * 26) * max(0., 1 - (t - 2.0) * 1.4)
    return False, width, -.06 + (low + .06) * (1 - k) ** 2, 0., 0., ('rim', t - 2.0, .8) if t < 2.5 else None


def drops(where, age, throw, base, rim, ahead, hand, pitch=0.):
    """Beads of water, placed by their age alone, so nothing has to be remembered between frames."""
    bx, by, bz = base
    for i in range(22):
        u = (age * 1.9 + i * .618) % 1.                    # each bead lives ~half a second and is born again
        if u * .53 > age:
            continue
        a, s = i * 2.4, u * .53
        ca, sa = math.cos(a), math.sin(a)
        if where == 'rim':
            r = rim + throw * s
            x, y, z = bx + ca * r, by + .96 + .5 * s - 3.4 * s * s, bz + sa * r
        elif where == 'edge':                              # pours off the low side of the tipped canopy
            reach = .9 * math.sin(-pitch) + (rim + .2 * s) * math.cos(pitch)
            x, y, z = bx + ahead[0] * reach + ca * .07, by + .72 - 3.2 * s * s - .05 * (i % 3), bz + ahead[1] * reach + sa * .07
        elif where == 'shaft':
            r, along = .07 + throw * s, .5 + .45 * (i % 5) / 5          # off the folded canopy, wherever it points
            out = along * math.sin(-pitch)
            x, y, z = bx + ahead[0] * out + ca * r, by + along * math.cos(pitch) + .7 * s - 3.6 * s * s, bz + ahead[1] * out + sa * r
        else:
            x, y, z = hand[0] + ca * throw * s, hand[1] + 1.1 * s - 3.6 * s * s, hand[2] + sa * throw * s
        rl.draw_sphere_ex(rl.Vector3(x, y, z), .021 * (1 - .5 * u), 3, 4, DROP)


def draw(renderer, ped, act, grip, rigid):
    """The umbrella (and drops) of one person in the middle of an animation."""
    x, y, z, h, arch, umb, key = ped[0], ped[1], ped[2], ped[3], ped[4], ped[12], ped[-1]
    folded, width, pitch, roll, spin, wet = look(act.name, max(0., act.age))
    models = closed_models() if folded else gl3d.umbrella_models()
    um = models[umb % len(models)]
    if um is None or grip is None or len(grip) < 3:
        return
    c, s = math.cos(h), math.sin(h)

    def world(p):
        return x + c * p[0] - s * p[2], y + p[1], z + s * p[0] + c * p[2]
    at = world(grip[2])
    M = rl.matrix_multiply(rl.matrix_multiply(rl.matrix_scale(width, 1., width), rl.matrix_rotate_y(spin)),
                           rigid(*at, h, pitch, roll))
    if getattr(renderer, "motion", None) is not None:
        renderer.motion.draw(um.meshes[0], um.materials[0], M, ("umbrella", key), umb + 100 * folded)
    else:
        rl.draw_mesh(um.meshes[0], um.materials[0], M)
    if wet:
        rim = gl3d._UMB_SPECS[umb % len(models)][0] * 1.32 * width
        drops(wet[0], wet[1], wet[2], at, rim, (c, s), world(grip[0]), pitch)      # negative pitch leans it forward
