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


# Local roof section from back to front. The raised portions are closed with
# cheeks on both ends so the little utility buildings have a solid silhouette.
ROOFS = (
    ((0,0),(.5,1),(1,0)),                          # gable
    ((0,0),(.23,.82),(.5,1),(.77,.82),(1,0)),    # gambrel
    ((0,.84),(1,0)),                              # lean-to
    ((0,.68),(.5,0),(1,.68)),                    # butterfly
    ((0,0),(.45,.86),(.45,0),(1,.86)),           # sawtooth
    ((0,0),(.3,.72),(.7,.72),(1,0)),             # mansard
    ((0,.32),(.34,.32),(.34,.9),(.66,.9),(.66,.32),(1,.32)),
    ((0,0),(.18,.65),(.35,.91),(.5,1),(.65,.91),(.82,.65),(1,0)),
    ((0,0),(.63,.97),(.63,.54),(1,0)),           # clerestory
    ((0,.72),(.12,.72),(.12,.2),(.88,.2),(.88,.72),(1,.72)),
)


def roof(b, style, x, z, width, run, h, tile, lift=.55):
    section = [(z+d*run, h+.06+a*lift) for d,a in ROOFS[style]]
    for (d,y),(D,Y) in zip(section, section[1:]):
        b.slope(x, d, width, D-d, y, Y, tile, (255,)*3)
        if D == d:
            continue
        for u in (x, x+width):
            side = [b.point(u, H, v) for H,v in ((h,d),(h,D),(Y,D),(y,d))]
            b.mesh.face(side if u == x else side[::-1], 6)
    for d,y in (section[0],section[-1]):
        side = [b.point(u,H,d) for u,H in ((x,h),(x+width,h),(x+width,y),(x,y))]
        b.mesh.face(side if d == z else side[::-1], 6)


def awning(b, style, width, reach, color):
    # Profiles specify distance from the anchors and absolute clearance.
    sections = (
        ((0,2.9),(.45,2.88),(.75,2.73),(.93,2.54),(1,2.28)),
        ((0,2.87),(.58,2.47),(1,2.47)),
        ((0,2.7),(.35,2.49),(.7,2.44),(1,2.6)),
        ((0,2.87),(.32,2.65),(.32,2.73),(.65,2.51),(.65,2.59),(1,2.37)),
        ((0,2.76),(.16,2.88),(.52,2.59),(1,2.43)),
        ((0,2.6),(.48,2.88),(1,2.36)),
        ((0,2.87),(.25,2.56),(.56,2.4),(1,2.34)),
        ((0,2.85),(.8,2.85),(1,2.32)),
        ((0,2.75),(.3,2.6),(.6,2.75),(1,2.4)),
        ((0,2.88),(.11,2.61),(.91,2.61),(1,2.29)),
    )
    section = [(-1.08+d*(reach+1.08),h) for d,h in sections[style]]
    for (d,h),(D,H) in zip(section,section[1:]):
        b.slope(.14,d,width-.28,D-d,h,H,11,color)
    for x in (.16,width-.16):
        bar(b,(x,2.12,-1.06),(x,section[-1][1],reach),.044,15,(58,66,61))
    if style in (0, 3, 5, 7):
        b.box(.14,reach,width-.28,.035,section[-1][1]-.14,section[-1][1],11,color)


def display(b, style, length, kind):
    """Produce barrows, racks and shop counters fit a 65 cm deep strip."""
    w = length-.24
    iron = (66, 75, 69)
    def bin_at(x, z, width, depth, h, j):
        lid = 8+j%3 if kind == 'market' else (5 if kind == 'cafe' else 6)
        b.box(.12+x,z,width,depth,h,h+.2,6,lid=lid)
        if kind == 'shop':
            b.box(.15+x,z+.03,width-.06,depth-.06,h+.2,h+.49,7)
    if style == 0:  # terraced stand
        for j in range(3):
            b.box(.12,.04+j*.2,w,.2,0,.92-j*.21,6)
            bin_at(0,.04+j*.2,w,.2,.92-j*.21,j)
    elif style == 1:  # two end barrels and a plank
        for x in (.46,length-.46):
            lathe(b,x,.34,[(.21,0),(.29,.37),(.22,.74)],6)
        b.box(.1,.04,w+.04,.6,.74,.8,6)
    elif style == 2:  # A-frame with two shelves
        for x in (.22,length-.22):
            for d in (.05,.61):
                bar(b,(x,.04,d),(x,1.44,.32),.072,6)
        for h in (.47,1.04):
            bin_at(0,.08,w,.5,h,round(h*3))
    elif style == 3:  # triangular stack
        for j in range(3):
            for i in range(3-j):
                bin_at(w*(i+.5*j)/3,.06,w/3-.01,.55,.05+j*.2,i+j)
    elif style == 4:  # shelving with a deep header
        for x in (.1,length-.15):
            b.box(x,.02,.05,.6,.04,1.78,7)
        b.box(.1,.02,w+.04,.57,1.7,1.8,11)
        for j in range(3):
            bin_at(.03,.04,w-.06,.5,.1+j*.54,j)
    elif style == 5:  # hanging produce tubs
        for x in (.14,length-.19):
            b.box(x,.28,.05,.06,0,1.74,7)
        b.box(.14,.28,w,.06,1.7,1.78,6)
        for j in range(3):
            x = .12+w*(j+.5)/3
            b.box(x,.29,.02,.02,.72,1.73,15,iron)
            lathe(b,x,.32,[(.12,.51),(.24,.74)],8+j if kind == 'market' else 6)
    elif style == 6:  # slatted trestle
        for x in (.28,length-.28):
            for z in (.08,.58):
                bar(b,(x,.03,z),(x,.74,.66-z),.06,15,iron)
        b.box(.1,.02,w+.04,.61,.7,.76,6)
    elif style == 7:  # pallet stall
        for j in range(4):
            for x in (.12,length/2,length-.23):
                b.box(x,.05,.11,.5,.04+j*.17,.14+j*.17,6)
            b.box(.12,.04,w,.59,.14+j*.17,.21+j*.17,6)
    elif style == 8:  # short and tall display islands
        for j in range(3):
            h = (.36,.84,.54)[j]
            b.box(.12+j*w/3,.04,w/3-.04,.57,.04,h,1)
            bin_at(j*w/3,.04,w/3-.04,.57,h,j)
    else:  # glass-fronted counter
        b.box(.12,.06,w,.55,.04,.68,7)
        for x in (.12,length-.16):
            b.box(x,.08,.04,.04,.68,1.23,15,iron)
        b.slope(.12,.06,w,.58,1.24,1.07,15,(149,185,186))
    if style in (1,6,7,9):
        for j in range(3):
            bin_at(j*w/3,.07,w/3-.02,.53,{1:.8,6:.76,7:.72,9:.68}[style],j)


# Half sections from the buried toe to the crown. Each profile is swept
# continuously through the same mitres, including the end returns.
WALLS = (
    ((.10,-.06),(.10,.60),(.14,.60),(.14,.70)),
    ((.14,-.06),(.14,.18),(.09,.18),(.09,.70)),
    ((.13,-.06),(.08,.57),(.12,.70)),
    ((.10,-.06),(.10,.28),(.065,.34),(.10,.40),(.10,.70)),
    ((.13,-.06),(.13,.12),(.08,.59),(.08,.70)),
    ((.09,-.06),(.09,.53),(.13,.62),(.09,.70)),
    ((.10,-.06),(.10,.52),(.14,.52),(.14,.61),(.08,.70)),
    ((.10,-.06),(.10,.24),(.13,.24),(.13,.39),(.10,.39),(.10,.70)),
    ((.12,-.06),(.07,.18),(.07,.56),(.12,.70)),
    ((.10,-.06),(.10,.57),(.08,.57),(.08,.63),(.12,.63),(.12,.70)),
)
HEDGES = (
    ((.18,0),(.21,.6),(.15,.91),(.07,1)),
    ((.19,0),(.19,.62),(.025,1)),
    ((.21,0),(.12,1)),
    ((.13,0),(.21,.34),(.16,.53),(.16,1)),
    ((.16,0),(.16,.4),(.21,.4),(.21,.8),(.11,1)),
    ((.20,0),(.20,.55),(.12,.55),(.12,1)),
    ((.12,0),(.21,.62),(.21,1)),
    ((.18,0),(.21,.24),(.11,.53),(.185,.81),(.10,1)),
    ((.21,0),(.21,.8),(.15,1)),
    ((.18,0),(.12,.35),(.21,.68),(.08,1)),
)


def railing(b, style, span, paint):
    def rod(x, y, X, Y):
        bar(b, (x*span,y,0), (X*span,Y,0), .039, 15, paint)
    b.box(-.034,-.04,.068,.08,.68,1.26,15,paint)
    b.box(0,-.031,span,.062,1.18,1.24,15,paint)
    if span < .36:
        return
    if style == 0:
        rod(0,.71,1,1.18)
        rod(1,.71,0,1.18)
    elif style == 1:
        for i in range(1,6):
            b.box(i*span/6-.035,-.028,.07,.056,.7,1.30,6)
    elif style == 2:
        for x in (0,1):
            rod(x,.94,.5,1.18)
            rod(x,.94,.5,.71)
    elif style == 3:
        for i in range(6):
            rod(i/6,.71+(i%2)*.47,(i+1)/6,1.18-(i%2)*.47)
    elif style == 4:
        b.box(0,-.03,span,.06,.7,.94,7)
        rod(.5,.94,.5,1.18)
    elif style == 5:
        for i in range(1,5):
            rod(.5,.71,i/5,1.18)
    elif style == 6:
        for x in (.12,.44,.76):
            rod(x,.71,x,1.06)
            rod(x,1.06,x+.12,1.06)
            rod(x+.12,1.06,x+.12,.71)
    elif style == 7:
        for i in range(4):
            rod(i/4,.71,(i+1)/4,1.18)
        rod(0,.8,1,.8)
    elif style == 8:
        for x in (.1,.45,.8):
            b.box(x*span,-.03,.12*span,.06,.7,1.18,6)
        rod(0,.93,1,.93)
    else:
        for h in (.78,.97):
            b.box(0,-.04,span,.08,h,h+.085,6)
