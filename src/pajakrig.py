"""Crane and cargo share one trajectory. Points are (east, south, height)."""
import math

DECK = 1.20
WHEELS = (1, 0, 2, 3)


def ease(t, start, duration):
    f = min(1., max(0., (t-start)/duration))
    return f*f*(3-2*f)


def mix(a, b, u):
    return tuple(x+(y-x)*u for x, y in zip(a, b))


def offset(pos, h, x, z, y=0.):
    c, s = math.cos(h), math.sin(h)
    return pos[0]+x*c-z*s, pos[1]+x*s+z*c, pos[2]+y


def origin(b):
    return b.x, b.y, b.az


def mounted(truck, x, z, y):
    # Same roll/pitch order as render._rigid_mat, including the loaded drive away.
    cr, sr = math.cos(truck.roll), math.sin(truck.roll)
    cp, sp = math.cos(truck.pitch), math.sin(truck.pitch)
    y, z = y*cr-z*sr, y*sr+z*cr
    return offset(origin(truck), truck.h, x*cp-y*sp, z, x*sp+y*cp)


def cargo(start, truck, t):
    deck = mounted(truck, -1.12, 0., DECK)
    u = ease(t, 24, 5)
    x, z, floor = mix(start, deck, u)
    rise = ease(t, 20, 1)*.12 + ease(t, 21.5, 2.5)*.88 - ease(t, 29, 3)
    sway = math.sin(u*math.pi)*.065*math.sin(5*math.pi*u)
    # Approach from the side until the nose has cleared the cab and the upright mast.
    ahead = (start[0]-truck.x)*math.cos(truck.h)+(start[1]-truck.y)*math.sin(truck.h)
    if ahead > 4:
        x,z,_ = mix(start,deck,ease(u,.15,.65))
        sway += 1.42*math.sin(math.pi*u)
    return offset((x, z, floor+(max(start[2], deck[2])+2.25-floor)*rise), truck.h, 0, sway)


def points(pos, h, axles, half):
    return [offset(pos, h, axle, side*(half+.07)) for side in (-1, 1) for axle in axles]


def draw(rl, truck, start, axles, half, t, clock, roll=0.):
    steel, blue, gold = (56, 64, 71), (20, 73, 158), (245, 169, 23)
    rubber, chrome, red = (28, 29, 32), (192, 202, 205), (214, 45, 28)
    h, base = truck.h, origin(truck)
    def at(x, z, y):
        return mounted(truck, x, z, y)
    def v(p):
        return rl.Vector3(p[0], p[2], p[1])
    def rod(a, b, r, col):
        if math.dist(a, b) > .001:
            rl.draw_cylinder_ex(v(a), v(b), r, r, 8, rl.Color(*col, int(255*truck.fade)))
    def beam(a, b, size, col):
        length = math.hypot(a[0]-b[0], a[1]-b[1])
        rl.rl_push_matrix()
        rl.rl_translatef(*[mix(a, b, .5)[i] for i in (0, 2, 1)])
        rl.rl_rotatef(-math.degrees(h), 0, 1, 0)
        rl.draw_cube(rl.Vector3(0, 0, 0), length, size, .12, rl.Color(*col, int(255*truck.fade)))
        rl.rl_pop_matrix()
    legs = ease(t, 0, 2)-ease(t, 40, 2)
    feet = ease(t, 2, 1)-ease(t, 39, 1)
    for side in (-1, 1):
        for i in range(19):
            beam(at(-3.55+i*.24, side*1.14, 1.11), at(-3.31+i*.24, side*1.14, 1.11),
                 .15, gold if i%2 else blue)
        for x in (-3.05, 1.24):
            z = side*(.95+.51*legs)
            rod(at(x, 0, .66), at(x, z, .66), .11, steel)
            rod(at(x, z, .7), at(x, z, .33-.25*feet), .08, chrome)
            rod(at(x, z, .36-.25*feet), at(x, z, .28-.25*feet), .17, rubber)
        lamp = (55, 144, 255) if side < 0 else (255, 202, 30)
        rod(at(2.6, side*.53, 2.8), at(2.6, side*.53, 3.04), .15,
            lamp if (int(clock*5)%2 == 0) == (side < 0) else steel)
    for i in range(18):
        z = (i-8.5)*.125
        beam(at(-3.65, z, DECK-.09), at(1.16, z, DECK-.09), .18, steel)
    mast = at(1.38, 0, 1.25)
    rod(at(1.38, 0, .65), mast, .29, blue)
    load = cargo(start, truck, t)
    extend = ease(t, 3, 5)-ease(t, 35, 4)
    stow = at(-.7, 0, 3.19 if t >= 32 else 1.62)
    frame = mix(stow, offset(load, h, 0, 0, 2.22), extend)
    frame = offset(frame, h, 0, 0, 1.4*math.sin(math.pi*extend))
    tip = offset(frame, h, 0, 0, .42+extend*.7)
    elbow = offset(base, h, 1.38-.63*extend, 0, tip[2]-base[2]+.32)
    rod(mast, elbow, .18, gold)
    rod(offset(elbow,h,0,-.24), offset(elbow,h,0,.24),.176,blue)
    for sign in (-1,1):
        rod(offset(elbow,h,0,.235*sign),offset(elbow,h,0,.265*sign),.082,chrome)
    rod(elbow, mix(elbow, tip, .63), .16, gold)
    rod(mix(elbow, tip, .61), tip, .11, chrome)
    for side in (-1, 1):
        a, b = at(1.38, side*.2, 1.3), offset(elbow, h, 0, side*.2, -.1)
        rod(a, b, .035, chrome)
        rod(a, mix(a, b, .52), .06, blue)
        rod(offset(elbow, h, 0, side*.17), offset(tip, h, 0, side*.09), .018, rubber)
    rod(tip, frame, .03, steel)
    rod(frame, offset(frame, h, 0, 0, .21), .14, red)
    for i, wheel in enumerate(points(load, h, axles, half)):
        side = -1 if i < 2 else 1
        wheel = offset(wheel, h, 0, 0, -side*half*math.sin(roll*(1-ease(t,20,1))))
        arm = offset(frame, h, axles[i%2]*(.36+.64*extend), side*(half+.07)*(.48+.52*extend))
        rod(frame, arm, .065, gold)
        attach = ease(t, 9+WHEELS.index(i)*2.65, 1)-ease(t, 32+i*.48, .8)
        drop = ease(t, 7, 2)-ease(t, 34, 1)
        loose = offset(arm, h, .065*math.sin(clock*3+i)*drop, side*.16*drop, -.28-1.42*drop)
        hook = mix(loose, offset(wheel, h, 0, 0, .075), attach)
        mid = offset(mix(arm, hook, .5), h, 0, side*.095*drop*(1-ease(t, 19, 1)), 0)
        rod(arm, mid, .018, steel)
        rod(mid, hook, .018, steel)
        pad = offset(hook, h, 0, -side*.29, 0)
        rod(hook, pad, .042, gold)
        rod(pad, offset(pad, h, 0, 0, .09), .032, gold)
        rod(offset(hook, h, -.21, -side*.17), offset(hook, h, .21, -side*.17), .055, rubber)
