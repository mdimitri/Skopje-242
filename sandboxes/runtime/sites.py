"""Solo interactions at garage bays and dry river or lake banks."""
import math
import pyray as rl
import font
import vehicles
import carmesh

RAYS = tuple((math.cos(i*math.pi/4),math.sin(i*math.pi/4)) for i in range(8))


def offer(sim,rain):
    if sim.wanted and sim.wanted.level:
        return None
    w = sim.w
    if sim.mode=="car":
        car = sim.car
        if not car.alive or abs(car.speed)>1.5 or car.kind not in vehicles.CAR_KINDS:
            return None
        for name,(x,z,_) in w.wash_bays.items():
            if (car.x-x)**2+(car.y-z)**2<64:
                key = vehicles.IDS[car.kind]
                if vehicles.EXTRA[car.kind]!="tow" and carmesh.has(key) and carmesh.axles(key):
                    return "vulcanizer",name
        return None
    if sim.mode!="foot" or not sim.walker:
        return None
    p = sim.walker
    if getattr(sim,"rap",None) and sim.rap.offer is not None:
        return "rap",sim.rap.offer
    if p.z <= .15 and not getattr(p, "roof", None):
        for name, (x, z, angle) in getattr(w, "wash_bays", {}).items():
            dx, dz = p.x-x, p.y-z
            if dx*dx+dz*dz > 21:
                continue
            c, s = math.cos(angle), math.sin(angle)
            if abs(dx*c+dz*s) <= 3.8 and abs(dz*c-dx*s) <= 2.45:
                if p.az is None or abs(p.az-w.ground_y(x,z)) < .8:
                    return "sprint", name
    shore = water_view(w,p)
    if shore:
        x,z = p.x,p.y
        heading,bridge = shore
        a,b = math.cos(heading),math.sin(heading)
        wide = all(w.wet(x+27*a+i*b,z+27*b-i*a,-1e6) for i in (-27,0,27))
        site = ("Мост" if bridge else "Залив" if wide else "Кеј")+f"  {round(x)}, {round(z)}"
        return "fishing",(site,wide,sim.clock.hour,rain)
    return None


def water_view(w,p):
    """Choose the stretch of open water closest to the player's gaze."""
    x,z = p.x,p.y
    floor = p.az if p.az is not None else w.ground_y(x,z)
    surface = w.surface(x,z)
    if p.z>.15 or surface==3 or w.wet(x,z,floor) or getattr(p,"roof",None):
        return None
    deck = w.deck_h(x,z) if getattr(w,"dgrid",None) else None
    bridge = deck is not None and abs(deck-floor)<.55
    if surface in (1,2) and not bridge:
        return None
    h = getattr(p,"h",0.)
    for i in (0,-1,1,-2,2,-3,3,4):
        angle = h+i*math.pi/4
        a,b = math.cos(angle),math.sin(angle)
        u,v = x+7*a,z+7*b
        if w.wet(u,v,-1e6) and w.wet(x+10*a,z+10*b,-1e6):
            if bridge and w.deck_h(u,v) is not None:
                continue
            if abs(w.ground_y(u,v)-floor)<(20 if bridge else 6):
                return angle,bridge
    return None


def prompt(key,sw,sh):
    message = "[U]  "+{"rap": "Рап дуел • Гледај или влези во кругот", "vulcanizer": "Вулканизер",
                       "sprint": "Спринт 242 • Ај на една трка, комшија!", "fishing": "Риболов"}[key]
    width = font.measure_text(message,22,True)
    y = int(sh*.69)
    rl.draw_rectangle_rounded((sw/2-width/2-18,y-7,width+36,42),.34,6,(19,35,39,230))
    font.draw_text(message,sw/2-width/2,y,22,(255,225,164,255),True)
