"""K Plaza, Kiro Gligorov 4A. Dron2026 roof arrays, paths and parking edges.
KAM opening photos inform the entry, lighting and till finishes. Store boundaries
follow baked rings. Heights, glazing, interior circulation and racks inferred.
"""
import numpy as np
from istok_public import Site, load, SLATE, RUBY, STEEL, OAK, IVORY, LAMP
from istok_civic import reception, bench

OUTLET, GROCERY = 38093363, 1273549904
DARK = (39, 39, 41)
MODULE = (45, 59, 77)


def roof(s, width, depth):
    f = s.f
    h = s.height
    f.box(-width, width, h+.02, h+.075, .32, depth, (156, 74, 62))
    for x in np.arange(-width+.42, width-1.6, 1.76):
        for d in np.arange(.95, depth-1.08, 1.12):
            if abs(x+.88) < .75 or abs(d+.56-depth/2) < .54:
                continue
            f.box(x, x+1.73, h+.08, h+.19, d, d+1.08, STEEL, "b")
            f.box(x+.02, x+1.71, h+.19, h+.21, d+.02, d+1.06, MODULE, "b")


def display(s, x, a, end, sport):
    f = s.f
    s.barrier((x,a),(x,end),s.y,1.82,.48)
    f.box(x-.08,x+.08,0,1.85,a,end,DARK)
    colors = [(184,43,38), (194,154,66), (39,76,156), IVORY, (46,115,76)]
    for k in range(4):
        h = .12+.44*k
        f.box(x-.52,x+.52,h,h+.055,a,end,STEEL)
        for j,d in enumerate(np.arange(a+.09,end-.34,.42)):
            for sign in (-1,1):
                u = x+sign*.29
                color = colors[(j//3+k+int(abs(x))) % len(colors)]
                if sport:
                    f.box(u-.17,u+.17,h+.06,h+.1,d,d+.17,IVORY)
                    f.box(u-.15,u+.15,h+.1,h+.17,d,d+.17,color)
                    f.box(u-.15,u-.02,h+.17,h+.235,d,d+.17,color)
                else:
                    f.box(u-.17,u+.17,h+.055,h+.34,d,d+.35,color)
                    f.box(u-.175,u+.175,h+.14,h+.2,d,d+.35,IVORY)


def build(w, q, sport):
    length = np.linalg.norm(np.subtract(q[3 if sport else 2], q[2 if sport else 1]))
    key = "kpsport" if sport else "kpgrocery"
    s = Site(w, q, 2 if sport else 1, length/2, key, 8.6 if sport else 7.8)
    width, depth = (20, 23) if sport else (9, 16.8)
    s.facade(2, SLATE, DARK, False)
    f = s.f
    roof(s, width, depth)
    s.approach(3, width, False)
    # Continuous strip of sheltered frontage, leaving the mapped paths open.
    f.box(-width,width,3.55,3.73,-2.62,-.09,STEEL)
    for x in range(-width+1,width,3):
        f.box(x-.045,x+.045,3.43,3.55,-2.57,-.1,DARK)
        f.box(x+.1,x+.94,3.47,3.55,-1.89,-1.62,LAMP)
    bench(s,-width+1,-.93,4)
    s.barrier((-width+1,-.93),(-width+3,-.93),s.y,1,.32)
    color = (201,78,27) if sport else RUBY
    f.box(-4,4,3.74,5.22,-.32,-.06,DARK)
    f.words("СПОРТ" if sport else "МАРКЕТ",0,4.14,.65,-.35,LAMP,6)
    f.box(-4,4,3.75,3.89,-.34,-.32,color)
    s.ceilings = [s.y+3.89]
    s.slab(s.outline,s.y,(184,178,171))
    s.slab(s.outline,s.y+3.89,SLATE if sport else IVORY,-1)
    for x in np.arange(-width+1,width-1,2.25):
        for d in range(1,int(depth)-2,4):
            f.box(x,x+.14,3.77,3.88,d,d+2.94,LAMP)
    for x in ([-17,-14,-11,-8,-5,5,8,11,14,17] if sport else [-6.6,-3.6,3.6,6.6]):
        for a,b in ([(5,10),(12,17)] if sport else [(4,9)]):
            display(s,x,a,b,sport)
    # Low checkout conveyors and price boards, clear of the main aisle.
    r = depth-3
    reception(s,0,r,"КАСА",color,"shoes" if sport else "market")
    for x in (-3.65,3.65):
        f.box(x-.6,x+.6,0,.92,r-1.7,r+.67,color)
        f.box(x-.61,x+.61,.92,.99,r-1.72,r+.69,STEEL)
        f.box(x-.53,x+.53,.99,1,r-1.68,r+.18,DARK)
        f.box(x-.48,x+.48,1,1.54,r+.19,r+.32,SLATE)
        f.box(x-.41,x+.41,1.08,1.47,r+.17,r+.19,(115,157,166))
        s.barrier((x,r-1.38),(x,r+.35),s.y,1.54,.59)
        f.box(x-.59,x+.59,2.69,3.28,r-.11,r+.1,color)
        f.words("1" if x<0 else "2", x,2.82,.3,r-.13,LAMP,.88)
    f.box(-width+.2,width-.2,0,3.88,depth-.5,depth-.38,DARK)
    s.barrier((-width+.2,depth-.45),(width-.2,depth-.45),s.y,3.88)
    f.words("ВИ БЛАГОДАРИМЕ",0,2.43,.5,depth-.52,IVORY,7.8)
    s.lane([(-2,2),(2,2),(2,r-2.2),(-2,r-2.2)])
    s.write("osm_38093363_KPSport" if sport else "osm_1273549904_KPGrocery",
            "K Plaza retail",district="Гази Баба",address="Киро Глигоров 4А",
            strip_origin=(-width+1.07, 2.47))


if __name__ == "__main__":
    w, rings = load([OUTLET, GROCERY])
    for osm in (OUTLET, GROCERY):
        build(w, rings[osm], osm == OUTLET)
