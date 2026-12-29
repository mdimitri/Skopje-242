"""Pero Nakov 25. Dron2026 for roof and forecourt, Fila Group showroom
photographs for folded blue glass, lighting and shelving. Allocation of the
shared address, facade dimensions and public floor plan remain inferred.
https://filagrupa.com.mk/elektroelement/
https://filagrupa.com.mk/elektrometal/
"""
import numpy as np
from istok_public import Site, load, SLATE, LAMP, STEEL, IVORY
from istok_civic import reception

STORE = 228748573
BLUE = (31, 65, 135)


def build(w, ring):
    half = np.linalg.norm(np.subtract(ring[5], ring[4])) / 2
    s = Site(w, ring, 4, half, "peroelectro", 11.4)
    s.facade(3, (183, 184, 181), SLATE, False)
    f = s.f
    s.approach(4, 6, False)
    # Inclined curtain wall above the entrance and its metal return cheeks.
    f.box(-half, half, 3.28, 3.99, -1.02, .2, IVORY)
    f.words("ЕЛЕКТРОТАЛЕНТ", 0, 3.41, .47, -1.05, BLUE, 10.1)
    f.box(-half, half, 11.35, 11.56, -2.04, .2, SLATE)
    for k in range(5):
        h = 3.99 + k*1.48
        y = s.y+h
        a, b = -.96-k*.184, -.96-(k+1)*.184
        for j in range(9):
            x = -half+j*half/4.5
            u = x+half/4.5
            s.pane([(x,y,a),(u,y,a),(u,y+1.48,b),(x,y+1.48,b)],
                   (35+k*5,54+k*6,84+k*7+j%3*3),(0,0,-1),mat=2)
            s.pipe3((x,a,h),(x,b,h+1.48),.023,SLATE)
        s.pipe3((-half,a,h),(half,a,h),.025,STEEL)
        for side in (-1,1):
            x = side*half
            s.pane([(x,y,a),(x,y,.02),(x,y+1.48,.02),(x,y+1.48,b)],
                   (52,68,95),(side,0,0),mat=2)
    # Narrow red warehouse roof extending north behind the showroom.
    for sign in (-1,1):
        for d in range(0,95,5):
            end = min(95,d+5)
            s.pane([(0,s.y+12.7,d),(sign*6.59,s.y+11.82,d),
                    (sign*6.59,s.y+11.82,end),(0,s.y+12.7,end)],
                   (134+d%3*3,63,45),(0,1,0))
            s.pipe3((0,d,12.71),(sign*6.59,d,11.83),.055,(105,55,43))
        s.pipe3((sign*6.6,0,11.85),(sign*6.6,95,11.85),.11,STEEL)
    for end, normal in ((0,-1), (95,1)):
        s.pane([(-6.59,s.y+11.82,end),(0,s.y+12.7,end),(6.59,s.y+11.82,end)],
               (119,65,52),(0,0,normal))
        f.box(-6.59,6.59,11.38,11.82,end-.06,end+.06,SLATE)
    s.ceilings = [s.y+3.68]
    s.slab(s.outline,s.y,(184,179,171))
    s.slab(s.outline,s.y+3.68,SLATE,-1)
    for x in (-5,-2,2,5):
        for d in range(1,24,4):
            f.box(x-.08,x+.08,3.54,3.64,d,d+3.8,LAMP)
    for x in (-5,-2.8,2.8,5):
        for start in (4,11,18):
            end = start+4.8
            f.box(x-.06,x+.06,0,2.12,start,end,SLATE)
            s.barrier((x,start),(x,end),s.y,2.14,.47)
            for k in range(5):
                h = .12+.42*k
                f.box(x-.46,x+.46,h,h+.045,start,end,STEEL)
                for j in range(10):
                    d = start+.06+j*.47
                    color = [IVORY,(174,62,38),BLUE,(186,146,69)][(k+j//4)%4]
                    f.box(x-.4,x+.4,h+.05,h+.36,d,d+.39,color)
                    f.box(x-.406,x+.406,h+.16,h+.24,d+.09,d+.3,IVORY)
    reception(s,0,25,"ЕЛЕКТРОТАЛЕНТ",BLUE,"equipment")
    f.box(-6.66,6.66,0,3.68,28,28.14,IVORY)
    s.barrier((-6.66,28),(6.66,28),s.y,3.68,.09)
    s.lane([(-1.35,2),(1.35,2),(1.35,23),(-1.35,23)])
    s.write("osm_228748573_PeroElectro","Electrical showroom",district="Гази Баба",
            address="Перо Наков 25",strip_origin=(-4.4,2.8))


if __name__ == "__main__":
    world, rings = load([STORE])
    build(world, rings[STORE])
