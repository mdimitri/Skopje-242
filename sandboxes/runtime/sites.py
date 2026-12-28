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
    x,z = p.x,p.y
    if p.z>.4 or w.surface(x,z) in (1,2,3) or w.wet(x,z,p.az or 0.):
        return None
    for a,b in RAYS:
        if w.wet(x+7*a,z+7*b,-1e6) and w.wet(x+10*a,z+10*b,-1e6):
            if abs(w.ground_y(x+7*a,z+7*b)-(p.az or 0.))>6:
                continue
            # Open water on both sides of the cast distinguishes a bay from a narrow channel.
            wide = all(w.wet(x+27*a+i*b,z+27*b-i*a,-1e6) for i in (-27,0,27))
            site = ("Залив" if wide else "Кеј")+f"  {round(x)}, {round(z)}"
            return "fishing",(site,wide,sim.clock.hour,rain)
    return None


def prompt(key,sw,sh):
    message = "[U]  "+("Вулканизер" if key=="vulcanizer" else "Риболов")
    width = font.measure_text(message,22,True)
    y = int(sh*.69)
    rl.draw_rectangle_rounded((sw/2-width/2-18,y-7,width+36,42),.34,6,(19,35,39,230))
    font.draw_text(message,sw/2-width/2,y,22,(255,225,164,255),True)
