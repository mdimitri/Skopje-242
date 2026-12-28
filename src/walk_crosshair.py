"""Screen-centred marker for the on-foot chase camera."""
import math

import pyray as rl

import escride
import mall
import trains
import vehicles


def aimed(cam, x, z, floor, length=1.2, width=1.2, height=2., heading=0.):
    """Intersect the centre ray with a standing person or oriented object."""
    p, q = cam.position, cam.target
    c, s = math.cos(heading), math.sin(heading)
    a, b = p.x-x, p.z-z
    dx, dz = q.x-p.x, q.z-p.z
    near, far = 0., math.inf
    for pos, delta, half in ((a*c+b*s, dx*c+dz*s, length/2),
                             (b*c-a*s, dz*c-dx*s, width/2),
                             (p.y-floor-height/2, q.y-p.y, height/2)):
        if abs(delta) < 1e-8:
            if abs(pos) > half:
                return False
            continue
        t0, t1 = (-half-pos)/delta, (half-pos)/delta
        near, far = max(near, min(t0, t1)), min(far, max(t0, t1))
        if near > far:
            return False
    return near > 0


def interactive(sim, cam, pois, gtc, prompt):
    wk = sim.walker

    def at(x, z, size=1.2, floor=None):
        return aimed(cam, x, z, sim.w.ground_y(x, z) if floor is None else floor, size, size)

    shop = sim.near_kiosk(wk.x, wk.y) or pois.cur
    if shop and at(*shop[:2], 2.4):
        return True
    if sim.ajvar and sim.ajvar.offer and at(*map(int, sim.ajvar.offer.split(",")), 3.):
        return True
    if sim.mowing and sim.mowing.offer and not sim.missions.active:
        f = sim.mowing.offer
        return at(f.p, f.q)
    if gtc.enabled and not gtc.walk_in:
        a, n = mall.to_local(wk.x, wk.y)
        for _, axis, wall, _, centre, half in mall.DOORS:
            u, v = (a, n) if axis == "a" else (n, a)
            if abs(u-wall) < 4 and abs(v-centre) < half+1:
                pt = (wall, centre) if axis == "a" else (centre, wall)
                return at(*mall.to_world(*pt), 2*half, gtc.floor)
    if sim.esc_prompt:
        ride = escride._find(sim)
        if ride:
            _, stair, direction = ride
            x, z, h = stair["path"][0 if direction == 1 else -1]
            return at(x, z, 2., h)
    if sim.missions.enabled and prompt.startswith("[F]"):
        offer = sim.missions.nearby_offer(sim)
        if offer is not None:
            return at(*sim.missions.catalog[offer]["start"][:2], 2.)
        if sim.missions.active and sim.missions.prompt(sim).startswith("[F]"):
            candidate = sim.missions._near_search_candidate(sim)
            dest = (candidate["x"], candidate["y"]) if candidate else sim.missions.real_destination()
            return bool(dest and at(*dest[:2], 2.))
    train = sim.boardable_train()
    if not prompt and not train:
        return False
    nearby = [] if sim.client else [p for p in sim.peds.list if math.hypot(p.x-wk.x, p.y-wk.y) < 3.5]

    def closest(people):
        return min(people, key=lambda p: (p.x-wk.x)**2 + (p.y-wk.y)**2, default=None)

    ped = closest(p for p in nearby if p.mode == "walk" and p.encounter > 0 and p.encounter_spoke)
    if ped is None:
        if train:
            _, x, z, h, angle = train
            return aimed(cam, x, z, h, trains.CAR_L, 3., 4., angle)
        obj, kind = sim.entry_target()
        if kind == "rider":
            ped = obj
        elif obj is not None:
            length, width, _, _, roof = vehicles.DIMS[obj.kind]
            h = getattr(obj, "az", getattr(obj, "gz", None))
            return aimed(cam, obj.x, obj.y, sim.w.ground_y(obj.x, obj.y) if h is None else h,
                         length, width, roof, obj.h)
        elif getattr(sim, "npc_life", None):
            ped = closest(p for p in nearby if p.mode in ("walk", "queue") and p.work_role is None)
    return ped is not None and at(ped.x, ped.y, floor=getattr(ped, "az", None))


def draw(style, w, h, active, progress=0.):
    x, y = w/2, h/2
    scale = max(.85, h/1080)
    yellow = rl.Color(255, 213, 41, 255)
    if progress > 0:
        radius = (10, 12, 13, 17)[style-1]
        rl.draw_ring((x, y), (radius-2)*scale, (radius+2)*scale, 0, 360, 64, rl.Color(10, 15, 23, 180))
        rl.draw_ring((x, y), (radius-1)*scale, (radius+1)*scale, -90, -90+360*progress, 64, yellow)
    for pad, colour in ((1., rl.Color(10, 15, 23, 210)),
                        (0., yellow if active else rl.Color(255, 255, 255, 238))):
        if style == 1:
            rl.draw_circle_v((x, y), (2.5+pad)*scale, colour)
        elif style == 2:
            rl.draw_ring((x, y), (4-pad)*scale, (6+pad)*scale, 0, 360, 32, colour)
        else:
            if style == 4:
                rl.draw_circle_v((x, y), (1.5+pad)*scale, colour)
            for dx, dy in ((1, 0), (0, 1), (-1, 0), (0, -1)):
                for offset in ((0,) if style == 3 else (-8, 8)):
                    a, b = x-dy*offset*scale, y+dx*offset*scale
                    start, end = (3, 7) if style == 3 else (4, 8)
                    rl.draw_line_ex((a+dx*(start-pad)*scale, b+dy*(start-pad)*scale),
                                    (a+dx*(end+pad)*scale, b+dy*(end+pad)*scale), (2+2*pad)*scale, colour)
