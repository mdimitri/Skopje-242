"""Inferred dining kiosks for the installed Ultra mall plans. Run after rebuilding interiors."""
import json
import math
from pathlib import Path

import numpy as np
from istok_public import Arcade, Front, IVORY, LAMP, OAK, SLATE, STEEL, write_ultra_asset

# Floor and local centre of the dining bay, rotation in quarter turns, trim.
COURTS = {
    "gtc": (2, 20.8, 1.78, 0, (123, 66, 42)),
    "biser": (1, 4.4, 38.56, 1, (127, 46, 34)),
    "tri": (2, 10.35, 14.33, 0, (34, 86, 91)),
    "lisice": (0, 15.67, 59.17, 0, (167, 73, 43)),
    "cevahir": (1, -5.17, 121.97, 0, (41, 101, 82)),
    "karpos": (2, 42.83, 9.8, 0, (68, 87, 116)),
    "eastgate": (1, 55.67, -14.17, 0, (127, 59, 49)),
}


def build(key):
    level, u, v, rotation, trim = COURTS[key]
    folder = Path("assets/buildings") / f"osm_square_{key}_inside"
    hall = json.loads((folder / "manifest.json").read_bytes())[0]["hall"]
    y = hall["floors"][level]
    a, b, c, s = hall.get("lighting", (500, 280, .92718, .37461))[:4]
    origin = np.array([a + c*u - s*v, b + s*u + c*v])
    angle = math.atan2(s, c) + rotation*math.pi/2
    t = np.array([math.cos(angle), math.sin(angle)])
    n = np.array([-t[1], t[0]])
    small = key == "tri"
    width, back = (2.78, 1.82) if small else (4.65, 3.28)
    q = [(origin + x*t + d*n).tolist() for x,d in
         [(-width,-back),(width,-back),(width,back),(-width,back)]]
    m = Arcade(q)
    m.start = origin
    f = Front(m,0,0,(1,0),(0,1),y)
    box = f.box
    stations = [("pizza","ПИЦА",(181,52,36),47), ("kebab","СКАРА",(39,80,68),47)]
    if not small:
        stations.append(("cafe","КАФЕ",(109,68,46),63))
    pitch = 2.24 if small else 2.68
    end = pitch*len(stations)/2
    d = back-1.36
    for z in [back-.05, d]:
        m.barrier((-end,z),(end,z),y,2.7 if z>d else .98,.08 if z>d else .27)
    box(-end,end,.02,2.74,back-.1,back,SLATE)
    box(-end,end,2.7,2.79,d-.5,back,trim)
    box(-end,end,2.67,2.7,d-.39,d-.32,LAMP)
    for x in (-end,end):
        box(x-.045,x+.045,0,2.7,d-.26,back,trim)
        m.barrier((x,d),(x,back),y,2.7)
    for j,(kind,name,col,seller) in enumerate(stations):
        x = (j+.5)*pitch-end
        lo,hi = x-pitch/2+.01,x+pitch/2-.01
        box(lo,hi,2.1,2.69,d-.46,d-.35,col)
        f.words(name,x,2.24,.32,d-.48,IVORY,pitch-.25)
        box(lo,hi,0,.94,d-.26,d+.25,trim)
        box(lo,hi,.94,1,d-.32,d+.3,IVORY)
        for k in np.arange(lo+.05,hi-.03,.13):
            box(k,k+.025,.08,.91,d-.28,d-.26,OAK)
        # Worktop, tablet till, backlit menu strips, tiled splashback and service trays.
        box(x+.47,x+.79,1,1.22,d-.06,d+.05,SLATE)
        box(x+.49,x+.77,1.05,1.2,d-.07,d-.06,(79,151,154))
        box(lo,hi,.86,1.52,back-.14,back-.11,IVORY)
        box(lo+.12,hi-.12,1.57,2.47,back-.17,back-.11,(28,36,39))
        for k in range(5):
            box(lo+.23,x+.24-.13*(k%3),1.68+k*.14,1.71+k*.14,back-.18,back-.17,IVORY)
            box(hi-.44,hi-.24,1.68+k*.14,1.71+k*.14,back-.18,back-.17,(255,183,68))
        for k in range(3):
            r=x-.8+.37*k
            box(r,r+.31,1,1.04,d-.21,d+.15,STEEL)
            if kind=="cafe":
                box(r+.06,r+.21,1.04,1.23,d-.12,d+.03,IVORY)
                box(r+.06,r+.21,1.23,1.24,d-.12,d+.03,trim)
            else:
                for z in (-.13,-.04,.05):
                    box(r+.03,r+.28,1.04,1.1,d+z,d+z+.07,(202,129,56) if j==0 else (118,62,33))
        sx,sz=m.pt(x,d+.74)
        m.shops.append(dict(kind=kind,name=name,x=sx,z=sz,y=y,h=angle-math.pi/2,
                            seller=seller,at=m.pt(x,d-1),seats=[]))
    for j,x in enumerate(([-1.69,1.69] if small else [-3,0,3])):
        z=-back+.54
        box(x-.49,x+.49,.72,.78,z-.38,z+.38,OAK)
        box(x-.08,x+.08,0,.72,z-.08,z+.08,SLATE)
        box(x-.28,x+.28,0,.04,z-.24,z+.24,STEEL)
        box(x-.1,x+.1,.78,.92,z-.05,z+.05,IVORY)
        m.solid(*m.pt(x,z),.42,y,y+.78)
        for side in (-1,1):
            u=x+side*.79
            box(u-.21,u+.21,.4,.46,z-.22,z+.22,trim)
            e=u+side*.19
            box(e-.025,e+.025,.46,.88,z-.22,z+.22,trim)
            for dx in (-.17,.17):
                for dz in (-.17,.17):
                    box(u+dx-.02,u+dx+.02,0,.4,z+dz-.02,z+dz+.02,SLATE)
            m.solid(*m.pt(u,z),.21,y,y+.54)
            m.shops[j]["seats"].append([*m.pt(u,z),angle+(math.pi if side>0 else 0)])
    write_ultra_asset(m,f"osm_square_{key}_dining",m.cx,m.cz,q,freestanding=True,
                      elevation_mode="absolute",address="",district="",status="Dining",
                      night_attr="_FIXTURE_ID",extra=dict(inside=True,solids=m.solids,dining=m.shops))


if __name__ == "__main__":
    for key in COURTS:
        build(key)
