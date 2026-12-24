"""Small constructed models for courtyard bays. Positions are local (x, height, depth)."""
import math
import numpy as np


def bar(b, a, end, size, tile, color=(255, 255, 255)):
    """Square tube between arbitrary points, including inclined braces."""
    a, end = np.array(a), np.array(end)
    d = end-a
    u = np.array([-d[1], d[0], 0.]) if d[0] or d[1] else np.array([1., 0., 0.])
    v = np.cross(d, u)
    u *= size/(2*math.sqrt(u@u))
    v *= size/(2*math.sqrt(v@v))
    ring = (u+v, u-v, -u-v, v-u)
    start, stop = [[b.point(*(p+q)) for q in ring] for p in (a, end)]
    b.mesh.face(start[::-1], tile, color)
    b.mesh.face(stop, tile, color)
    for i in range(4):
        b.mesh.face((start[i-1], start[i], stop[i], stop[i-1]), tile, color)


def lathe(b, x, z, profile, tile, color=(255, 255, 255), sides=8):
    """Turn a radius/height profile, with a solid lid."""
    points = [(math.cos(j*math.tau/sides), math.sin(j*math.tau/sides)) for j in range(sides)]
    layers = [[b.point(x+r*u, h, z+r*v) for u, v in points] for r, h in profile]
    for a, end in zip(layers, layers[1:]):
        for i in range(sides):
            b.mesh.face((a[i-1], a[i], end[i], end[i-1]), tile, color)
    cap = layers[-1]
    for j in range(1, sides-1, 2):
        b.mesh.face([cap[0], cap[j], cap[j+1], cap[min(j+2, sides-1)]], tile, color)


def gate(b, style, paint):
    for x in (.035, .945):
        b.box(x-.035, -.06, .07, .12, 0, 1.14, 15, paint)
    def rod(x, h, X, H, size=.04):
        bar(b, (x, h, -.016), (X, H, -.016), size, 15, paint)
    rod(.07,.17,.91,.17)
    rod(.07,.87,.91,.87)
    if style == 0:  # rising sun
        for x in (.1,.28,.49,.70,.88):
            rod(.49,.17,x,.87)
    elif style == 1:  # double barn doors
        for x in (.08,.5):
            b.box(x, .005, .4, .05, .08, .98, 6)
        rod(.08,.87,.48,.17)
        rod(.5,.17,.9,.87)
    elif style == 2:  # iron diamond
        for x in (.09,.89):
            rod(x,.52,.49,.17)
            rod(x,.52,.49,.87)
        rod(.49,.17,.49,1.08)
    elif style == 3:  # picket gate with pointed heads
        for j in range(6):
            x = .15+j*.136
            b.box(x-.05,.01,.1,.047,.07,1,6)
            lathe(b,x,.033,[(.073,1),(.005,1.14)],6,sides=4)
    elif style == 4:  # corrugated kick panel and arched grille
        b.box(.07,.01,.84,.05,.06,.58,7)
        for j in range(7):
            x = .1+j*.13
            rod(x,.55,x,.92+.21*math.sin(math.pi*j/6),.028)
    elif style == 5:  # woven diagonal lattice
        for h in (.18,.52):
            for x in (.08,.48):
                rod(x,h,x+.4,h+.34,.027)
                rod(x,h+.34,x+.4,h,.027)
    elif style == 6:  # stepped privacy boards
        for j,h in enumerate((.92,1.02,1.14,1.02,.92)):
            b.box(.078+j*.166,.01,.15,.07,.07,h,6)
    elif style == 7:  # inset mail panel
        b.box(.07,.01,.84,.055,.05,.99,7)
        b.box(.32,-.14,.36,.15,.5,.8,15,paint)
        b.box(.37,-.15,.26,.02,.72,.75,15,(31,32,28))
    elif style == 8:  # chevron
        for h in (.28,.46,.64,.82):
            for x in (.09,.89):
                rod(x,h,.49,h-.15,.063)
    else:  # Greek key grille
        for x in (.1,.36,.62):
            rod(x,.17,x,.69)
            rod(x,.69,x+.14,.69)
            rod(x+.14,.69,x+.14,.43)
            rod(x+.14,.43,x+.08,.43)
    b.box(.11,-.085,.14,.17,.78,.825,15,paint)


def seat(b, x, z, style):
    iron = (51, 72, 66)
    def plank(dx, dz, w, d, h, H, tile=6):
        b.box(x+dx,z+dz,w,d,h,H,tile)
    if style == 0:  # carved U concrete
        for u in (0,1.61):
            plank(u,0,.19,.55,0,.62,1)
        plank(.18,0,1.44,.55,.35,.47,0)
    elif style == 1:  # cantilever
        plank(.2,.05,1.4,.16,0,.44,1)
        plank(0,0,1.8,.58,.36,.46)
        plank(.2,0,1.4,.08,.46,.82)
    elif style == 2:  # trestle
        for u in (.24,1.56):
            for a,d in ((0,.45),(.45,0)):
                bar(b,(x+u,0,z+a),(x+u,.45,z+d),.09,6)
        plank(0,0,1.8,.51,.42,.49)
        plank(.24,.18,1.32,.13,.14,.23)
    elif style == 3:  # twin round concrete plinths
        for u in (.31,1.49):
            lathe(b,x+u,z+.26,[(.26,0),(.18,.36),(.24,.4)],1)
        plank(0,0,1.8,.52,.4,.47,0)
    elif style == 4:  # connected bucket seats
        plank(.07,.17,1.66,.14,.3,.38,7)
        for u in (.04,.64,1.24):
            plank(u,0,.51,.51,.38,.45)
            plank(u,0,.51,.085,.45,.82)
        for u in (.28,1.4):
            plank(u,.13,.12,.23,0,.32,1)
    elif style == 5:  # planter ends
        for u in (0,1.4):
            plank(u,0,.4,.49,0,.56,1)
            plank(u+.02,.02,.36,.45,.56,.78,4)
        plank(.38,0,1.04,.5,.38,.47)
    elif style == 6:  # folded sled frame
        for u in (.15,1.65):
            pts = [(0,.87),(.11,.42),(.47,.42),(.54,.04),(.02,.04),(.11,.42)]
            for (d,h),(D,H) in zip(pts,pts[1:]):
                bar(b,(x+u,h,z+d),(x+u,H,z+D),.054,15,iron)
        plank(0,.1,1.8,.42,.42,.49)
        plank(0,.028,1.8,.07,.63,.88)
    elif style == 7:  # monolithic stepped block
        plank(.1,.05,1.6,.41,0,.22,1)
        plank(0,0,1.8,.56,.22,.46,0)
        plank(0,0,1.8,.14,.46,.63,1)
    elif style == 8:  # split seats with shared table
        for u in (0,1.17):
            plank(u+.18,.13,.27,.25,0,.4,1)
            plank(u,0,.63,.51,.39,.45)
        plank(.78,.15,.24,.21,0,.61,1)
        plank(.65,0,.5,.5,.61,.68)
    else:  # longitudinal beam on flared legs
        for u in (.22,1.58):
            for delta in (-.12,.12):
                bar(b,(x+u+delta,.03,z+.25),(x+u,.4,z+.25),.11,6)
        for j in range(4):
            plank(0,j*.14,1.8,.12,.39,.48)



def plant(b, x, z, r, h, tile, style):
    def crown(u, v, profile, surface=tile):
        lathe(b, x+r*u, z+r*v, [(r*w, h*y) for w,y in profile], surface, sides=6)
    if style == 0:  # columnar juniper
        crown(0,0,[(.34,0),(.71,.34),(.47,.92),(.12,1.58)],2)
    elif style == 1:  # formal standard rose
        crown(0,0,[(.11,0),(.08,.7)],6)
        crown(0,0,[(.38,.55),(.8,.87),(.58,1.18),(.19,1.27)])
    elif style == 2:  # clipped double ball
        crown(0,0,[(.47,0),(.98,.34),(.4,.68),(.73,1),(.34,1.32)],2)
    elif style == 3:  # spreading lobes
        for u,v in ((-.36,-.31),(.36,-.26),(0,.44)):
            crown(u,v,[(.25,0),(.57,.41),(.31,.68+v*.45)])
    elif style == 4:  # trough with trailing blooms
        b.box(x-r,z-r*.53,2*r,1.06*r,0,h*.45,1)
        b.box(x-r*.95,z-r*.62,1.9*r,1.24*r,h*.44,h*.71,tile)
    elif style == 5:  # terracotta urn
        crown(0,0,[(.4,0),(.68,.42),(.47,.61),(.59,.7)],12)
        crown(0,0,[(.5,.7),(.87,.86),(.38,1.2)])
    elif style == 6:  # tiered conifer
        for j in range(3):
            crown(0,0,[(1-j*.21,.13+.38*j),(.08,.86+.38*j)],2)
    elif style == 7:  # spiky yucca rosette
        for i in range(9):
            a = math.tau*i/9
            y = h*(.63+.34*(i%2))
            leaf = [b.point(x+r*w*math.cos(a+t),H,z+r*w*math.sin(a+t))
                    for w,H,t in ((0,0,0),(.56,y*.62,-.3),(1,y,0),(.56,y*.62,.3))]
            b.mesh.face(leaf,2)
            b.mesh.face(leaf[::-1],2)
    elif style == 8:  # clipped box with flowering cap
        b.box(x-r*.7,z-r*.7,1.4*r,1.4*r,0,h*.69,2)
        crown(0,0,[(.8,.66),(.69,.85),(.3,1)])
    else:  # rosette bed with raised center
        crown(0,0,[(.68,0),(.99,.31),(.84,.5)],2)
        crown(0,0,[(.39,.49),(.65,.68),(.22,.91)])
