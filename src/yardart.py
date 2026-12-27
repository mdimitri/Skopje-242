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


def activity(b, style, dogs, colors):
    """The second half of a play court, or the agility strip inside a dog run."""
    a, c, d = colors
    x = 6.26 if not dogs else 3.08
    def tube(p, q, color=c, size=.08):
        bar(b, (x+p[0],p[1],p[2]), (x+q[0],q[1],q[2]), size, 15, color)
    def post(u, z, h, color=c):
        tube((u,0,z), (u,h,z), color, .11)
    if dogs:
        if style == 0:  # weave poles
            for i in range(6):
                post(.31*(-1)**i,1.9+i*.79,.94,(a,c)[i%2])
        elif style == 1:  # pause table
            b.box(x-.68,3.3,1.36,1.36,.06,.55,6)
            for z in (2.96,4.66):
                b.box(x-.54,z,1.08,.34,.06,.27,6)
        elif style == 2:  # triple hurdles
            for z,h in ((2,.3),(3.8,.52),(5.6,.41)):
                for u in (-.68,.68):
                    post(u,z,.85)
                tube((-.68,h,z),(.68,h,z),a)
        elif style == 3:  # crawl tunnel
            for i in range(10):
                u,v = math.cos(i*math.tau/10),math.sin(i*math.tau/10)
                U,V = math.cos((i+1)*math.tau/10),math.sin((i+1)*math.tau/10)
                side = [b.point(x+.56*q,.60+.56*r,z) for q,r,z in
                        ((u,v,2),(U,V,2),(U,V,5.7),(u,v,5.7))]
                b.mesh.face(side,15,c)
                b.mesh.face(side[::-1],15,a)
        elif style == 4:  # elevated dog walk
            for z in (3,5):
                post(0,z,.71)
            b.box(x-.25,3,.5,2,.7,.8,6)
            for z,h,H in ((1.5,.1,.8),(5,.8,.1)):
                b.slope(x-.25,z,.5,1.5,h,H,6,(255,)*3)
        elif style == 5:  # tyre jump
            for u in (-.65,.65):
                post(u,4,1.55)
            for j in range(12):
                tube(*[(.6*math.cos(t),.86+.6*math.sin(t),4) for t in (j*math.pi/6,(j+1)*math.pi/6)],a,.13)
        elif style == 6:  # long jump
            for j in range(4):
                b.box(x-.66,3+j*.52,1.32,.19,0,.2+.055*j,15,(a,c)[j%2])
        elif style == 7:  # stepping stumps
            for i in range(5):
                lathe(b,x+.39*(-1)**i,2+i*.9,[(.34,0),(.34,.32+.1*(i%3))],6)
        elif style == 8:  # wall with castellations
            b.box(x-.8,3.7,1.6,.32,0,.62,1)
            for u in (-.96,.68):
                b.box(x+u,3.58,.28,.56,0,1.24,1)
        else:
            post(0,4,.51)
            b.slope(x-.25,2,.5,4,.08,1.02,6,(255,)*3)
        return
    if style == 0:  # seesaw
        post(0,3.4,.62)
        tube((-1.58,.29,3.4),(1.58,.95,3.4),a,.16)
        for u,h in ((-1.42,.34),(1.42,.96)):
            b.box(x+u-.2,3.19,.4,.42,h,h+.09,15,d)
            tube((u*.77,h,3.4),(u*.77,h+.33,3.4))
    elif style == 1:  # carousel
        lathe(b,x,3.6,[(.28,0),(.28,.2),(1.3,.24),(1.3,.34)],15,a,sides=12)
        post(0,3.6,1.17)
        for u in (-1,1):
            for z in (3.08,4.12):
                post(u,z,.91)
                tube((u,.91,z),(0,1.17,3.6),d)
    elif style == 2:  # climbing dome
        for j in range(8):
            t,T = j*math.pi/4,(j+1)*math.pi/4
            knee = (math.cos(t),1.04,3.6+math.sin(t))
            tube((1.5*math.cos(t),0,3.6+1.5*math.sin(t)),knee)
            tube(knee,(0,1.65,3.6),a)
            tube(knee,(math.cos(T),1.04,3.6+math.sin(T)),d)
    elif style == 3:  # monkey bars
        for u in (-1.48,1.48):
            for z in (3,3.97):
                post(u,z,2.1)
                if u < 0:
                    tube((u,2.1,z),(-u,2.1,z),a)
            for j in range(5):
                tube((u,.35+j*.34,3),(u,.35+j*.34,3.97),d)
        for i in range(8):
            u = -1.4+i*.4
            tube((u,2.1,3),(u,2.1,3.97),d)
    elif style == 4:  # timber playhouse
        for u in (-1,1):
            for z in (2.7,4.6):
                post(u,z,1.63)
            b.box(x+u-.05,2.7,.1,1.9,0,.85,6)
        roof(b,0,x-1.21,2.49,2.42,2.32,1.63,7)
        b.box(x-1,2.64,2,.13,0,1.61,6)
    elif style == 5:  # climbing wall
        for u in (-1.3,1.3):
            post(u,3.46,2)
            tube((u,0,4.45),(u,1.86,3.46))
        b.box(x-1.25,3.4,2.5,.12,0,2,6)
        for i in range(12):
            b.box(x-1.08+i%4*.57,3.51,.19,.12,.28+i//4*.5+.14*(i%2),.4+i//4*.5+.14*(i%2),15,(a,c,d)[i%3])
    elif style == 6:  # three balance beams
        for i in range(3):
            z = 2.48+i*.96
            for u in (-1.15,1.15):
                post(u,z,.24+i*.16)
            tube((-1.39,.24+i*.16,z),(1.39,.24+i*.16,z),a,.16)
    elif style == 7:  # sprung scooters
        for u in (-.85,.85):
            lathe(b,x+u,3.5,[(.21,0),(.12,.45)],15,c)
            b.box(x+u-.43,3.33,.86,.34,.44,.62,15,a)
            tube((u+.32,.53,3.5),(u+.4,.94,3.5),d,.12)
            tube((u+.4,.94,3.28),(u+.4,.94,3.72))
    elif style == 8:  # zip track
        for u in (-1.5,1.5):
            for z in (2.72,4.28):
                tube((u,0,z),(u,2.27,3.5))
        tube((-1.5,2.27,3.5),(1.5,2.27,3.5),a)
        tube((.5,2.27,3.5),(.5,.53,3.5),c,.035)
        lathe(b,x+.5,3.5,[(.28,.44),(.28,.54)],15,d)
    else:  # crawl train
        for i in range(3):
            u = x-1.6+i*1.1
            b.box(u,3,.96,.96,.22,.46,15,c)
            for z in (3,3.86):
                b.box(u,z,.96,.1,.46,.88,15,a)
        b.box(x+.69,3.06,.7,.84,.88,1.45,15,d)
        lathe(b,x+1.08,3.5,[(.13,1.45),(.19,1.83)],15,c)


def hoop_frame(b, style):
    iron = (66, 75, 72)
    def tube(a, end, size=.13):
        bar(b,a,end,size,15,iron)
    head = (5,3.35,1.39)
    if style == 0:  # hockey stick
        tube((5,0,.51),(5,2.38,.51),.18)
        tube((5,2.38,.51),head,.18)
    elif style == 1:  # twin cantilevers
        for x in (4.39,5.61):
            tube((x,0,.65),(x,3.5,.65))
            tube((x,3.36,.65),(x,3.36,1.38))
    elif style == 2:  # splayed tripod
        for foot in ((4.31,0,1.1),(5.69,0,1.1),(5,0,.18)):
            tube(foot,head)
    elif style == 3:  # forked support
        tube((5,0,.56),(5,2.72,.56),.21)
        for x in (4.3,5.7):
            tube((5,2.67,.56),(x,3.5,1.39))
    elif style == 4:  # weighted portable frame
        b.box(4.44,.15,1.12,.96,.04,.32,7)
        tube((5,.25,.26),head)
        tube((5,.28,1.03),(5,1.78,.82))
    elif style == 5:  # attached to backstop wall
        b.box(3.12,.25,3.76,.26,0,3.85,1)
        for x in (4.44,5.56):
            tube((x,3.44,.5),(x,3.44,1.37))
    elif style == 6:  # goal frame
        for x in (3.5,6.5):
            tube((x,0,.9),(x,2.2,.9))
            tube((x,2.2,.9),head)
        tube((3.5,2.2,.9),(6.5,2.2,.9))
    elif style == 7:  # overhead suspension
        for x in (3.91,6.09):
            tube((x,0,.75),(x,4.34,.75))
        tube((3.91,4.34,.75),(6.09,4.34,.75))
        for x in (4.59,5.41):
            tube((x,4.34,.75),(x,3.84,1.4))
    elif style == 8:  # stepped concrete pier
        b.box(4.68,.22,.64,.76,0,.94,1)
        b.box(4.79,.44,.42,.49,.94,3.65,0)
        b.box(4.79,.9,.42,.5,3.12,3.61,1)
    else:
        for x in (4.6,5.4):
            tube((x,0,.56),(x,3.51,.56))
            tube((x,3.51,.56),(x,3.51,1.4))
        for j in range(5):
            tube((4.6,.68*j,.56),(5.4,.68*(j+1),.56),.06)
            tube((5.4,.68*j,.56),(4.6,.68*(j+1),.56),.06)


# Layouts use 5 x 5 cells. Digits are seat levels, or contiguous raised
# beds when the plan is used for flowers and boxwood.
PLANS = (
    ('33333','22222','11111','00000','00000'),
    ('33033','22022','11011','00000','00000'),
    ('03330','32223','21112','10001','00000'),
    ('30003','32023','21012','10001','00000'),
    ('33300','22200','11100','00022','00011'),
    ('03330','02120','01010','00000','00000'),
    ('30000','32000','32100','32110','32221'),
    ('00100','01210','12321','01210','00100'),
    ('22200','11100','00000','00111','00222'),
    ('03030','12121','01010','00000','10101'),
)


def landscape(b, style, garden):
    for j,row in enumerate(PLANS[style]):
        for i,cell in enumerate(row):
            if cell == '0':
                continue
            x, z = 1.25+i*1.5, 1.38+j*.96
            if garden:
                b.box(x,z,1.48,.93,0,.27,b.mesh.amenity(6),lid=3)
                plant(b,x+.73,z+.46,.43,.72+int(cell)*.21,4+int(cell)%2,(style+int(cell))%5)
            else:
                h = .07+.37*int(cell)
                b.box(x,z,1.49,.95,0,h,1,lid=0)
                b.box(x+.06,z+.29,1.37,.54,h,h+.044,6)


def sandbox(b, style):
    # Contiguous cells share a sand surface. Rim boards only on outside edges.
    plan = (('1111','1111','1111'),('0110','1111','0110'),('1111','1100','1100'),
            ('1001','1111','1001'),('1110','0111','0011'),('1100','1111','0011'),
            ('1111','0110','0110'),('1101','1111','1101'),('1111','1001','1111'),
            ('1010','1111','0101'))[style]
    for j,row in enumerate(plan):
        for i,cell in enumerate(row):
            if cell == '0':
                continue
            x, z = 1+i, .43+j*.84
            b.box(x,z,1,.84,.05,.18,45)
            for u,v in ((0,-1),(0,1),(-1,0),(1,0)):
                if 0 <= i+u < 4 and 0 <= j+v < 3 and plan[j+v][i+u] == '1':
                    continue
                b.box(x+.89*(u==1),z+.73*(v==1),.11 if u else 1,.11 if v else .84,0,.32,6)
            if (i+j)%3 == 1:
                lathe(b,x+.5,z+.45,[(.087,.18),(.126,.38)],15,(202, 92, 48),6)


def laundry(b, style, iron):
    # Freestanding clothes horses and anchored yard lines.
    def rail(a, end, size=.048):
        bar(b,a,end,size,15,iron)
    if style < 3:
        for x in (1.24,4.72):
            for d in (.43,1.86):
                rail((x,0,d),(x,1.38,2.29-d if style == 0 else d))
            rail((x,1.38,.43),(x,1.38,1.86))
            if style == 1:
                rail((x,0,.43),(x,1.38,1.86))
            if style == 2:
                for z in (.43,1.86):
                    rail((x,1.38,z),(x+(-.46 if x<3 else .46),1.69,z))
        lines = [(1.24,4.72,d,1.38) for d in (.43,1.12,1.86)]
    elif style in (3,4):
        # Radial drying racks with four or six arms.
        n = 4 if style == 3 else 6
        rail((3,0,1.5),(3,2.21,1.5),.09)
        points = [(3+1.36*math.cos(i*math.tau/n),1.85,1.5+1.36*math.sin(i*math.tau/n)) for i in range(n)]
        for i,q in enumerate(points):
            rail((3,1.35,1.5),q)
            rail((3,2.21,1.5),q,.018)
            rail(points[i-1],q,.02)
            front = [b.point(*points[i-1]),b.point(*q),b.point(q[0],.95,q[2]),
                     b.point(points[i-1][0],.95,points[i-1][2])]
            b.mesh.face(front,b.mesh.amenity(0))
            b.mesh.face(front[::-1],b.mesh.amenity(0))
        return
    else:
        for x in (.7,5.3):
            if style in (5,7):
                rail((x,0,1.16),(x,2.1,1.16),.09)
            else:
                for z in (.42,1.9):
                    rail((x,0,z),(x,2.1,1.16 if style == 6 else z),.074)
            rail((x,2.1,.42),(x,2.1,1.9))
            if style == 7:
                for z in (.42,1.9):
                    rail((x,1.41,1.16),(x,2.1,z))
            if style == 9:
                for h in (.53,1.02,1.51):
                    rail((x,h,.42),(x,h,1.9))
        lines = [(.7,5.3,d,2.1) for d in (.42,1.9)]
    for a,end,z,h in lines:
        rail((a,h,z),(end,h,z),.02)
        for j in range(5):
            w = (end-a)/5
            b.box(a+.06+w*j,z,w-.13,.018,h-(.62 if j%2 else .89),h,b.mesh.amenity(0) if j%2 else 11)


# Each tuple gives the position, width, depth and height of a service bay.
KIOSKS = (
    ((0,0,3.2,2.2,2.34),),
    ((0,0,2,2.2,2.45),(2,.4,1.2,1.4,1.6)),
    ((0,0,1.5,2.2,2.18),(1.7,0,1.5,2.2,2.18)),
    ((0,0,3.2,1.5,2.4),(.75,1.5,1.7,.7,2.1)),
    ((0,0,.8,2.2,1.5),(.8,0,1.6,2.2,2.66),(2.4,0,.8,2.2,1.5)),
    ((0,0,1.1,2.2,2.6),(1.1,0,2.1,2,2.05)),
    ((0,0,3.2,1.2,2.38),(0,1.2,1.05,1,1.4),(2.15,1.2,1.05,1,1.4)),
    ((0,0,.7,2.2,2.5),(.7,0,1.8,1.6,2.3),(2.5,0,.7,2.2,2.5)),
    ((0,.45,1.6,1.75,2.24),(1.6,0,1.6,1.75,2.24)),
    ((0,0,1,1.6,1.7),(1,0,1,1.9,2.1),(2,0,1.2,2.2,2.55)),
)


def transformer(b, style, sheet):
    b.box(.02,.02,3.36,2.37,-.08,.14,1)
    for x,z,w,d,h in KIOSKS[style]:
        x, z = x+.1, z+.1
        b.box(x,z,w,d,.14,h,1)
        b.box(x+.08,z+d,w-.16,.045,.24,h-.13,14)
        if w > 1.4:
            b.box(x+w/2-.025,z+d,.05,.07,.22,h-.11,7)
        b.box(x+w,z+d*.22,.032,d*.56,h*.31,h*.8,b.mesh.amenity(7))
        roof(b,style,x-.045,z-.045,w+.09,d+.09,h,sheet,.24)


# Nest banks use separate legs, landing boards and per-cell entrances.
LOFTS = (
    ((0,0,6,2),), ((0,0,2,3),(3,0,3,2)), ((0,0,6,1),(1,1,4,1),(2,2,2,1)),
    ((0,0,2,3),(2,0,2,1),(4,0,2,3)), ((0,0,3,2),(3,1,3,2)),
    ((0,0,1,2),(1,0,4,3),(5,0,1,2)), ((0,0,6,2),(0,2,2,1)),
    ((0,0,2,1),(2,0,2,2),(4,0,2,3)), ((0,0,2,2),(4,0,2,2)),
    ((1,0,4,1),(0,1,6,1),(1,2,4,1)),
)


def loft(b, style, sheet):
    for col,row,n,levels in LOFTS[style]:
        x, y, w = .21+col*.43, .87+row*.53, n*.43
        if not row or style == 4:
            for u in (x+.055,x+w-.15):
                b.box(u,.85,.095,.15,0,y,6)
        top = y+levels*.53
        b.box(x,.33,w,1.12,y,top,6)
        for k in range(levels):
            h = y+k*.53
            b.box(x,1.45,w,.28,h,h+.045,6)
            for j in range(n):
                b.box(x+.43*j+.01,1.45,.41,.026,h+.055,h+.51,b.mesh.amenity(5))
        if not any(r == row+levels and c < col+n and c+m > col for c,r,m,_ in LOFTS[style]):
            roof(b,style,x-.035,.17,w+.07,1.42,top,sheet,.3)
        else:
            b.box(x,.29,w,1.21,top-.05,top,sheet)


def pergola(b, style):
    for x in (1,4.8):
        def beam(z,h,Z,H):
            bar(b,(x,h,z),(x,H,Z),.13,6)
        if style == 0:  # cantilever
            beam(.45,0,.45,2.48)
            beam(.45,1.56,1.8,2.46)
        elif style == 1:  # forked column
            beam(1.54,0,1.54,1.65)
            for z in (.3,2.85):
                beam(1.54,1.6,z,2.48)
        elif style == 2:
            for z in (.22,2.94):
                beam(z,0,1.22 if z < 1 else 1.94,2.46)
        elif style == 3:
            for z in (.3,2.82):
                lathe(b,x,z,[(.24,0),(.24,.32),(.12,.42),(.12,2.19),(.23,2.4)],1)
        elif style == 4:
            for z in (.28,2.84):
                beam(z,0,3.12-z,2.46)
        else:
            for z in (.28,2.84):
                beam(z,0,z,2.46)
            if style == 5:
                for j in range(6):
                    beam(.3,.4+j*.34,2.82,.4+j*.34)
            elif style == 6:
                for j in range(6):
                    beam(.6+j*.38,0,.6+j*.38,2.44)
            elif style == 7:
                for z in (.28,2.84):
                    beam(z,1.79,1.56,2.45)
        beam(.1,2.45,3.05,2.45)
    if style == 8:
        for j in range(5):
            bar(b,(1+j*.76,0,.27),(1.76+j*.76,2.45,.27),.075,6)
            bar(b,(1.76+j*.76,0,.27),(1+j*.76,2.45,.27),.075,6)
    if style in (0,3,6,9):
        roof(b,style,.72,.08,4.5,3.12,2.51,11)
    else:
        for j in range(9):
            b.box(.73,.1+j*.36,4.5,.15,2.51,2.62,6)


def planters(b, style):
    tile = b.mesh.amenity(6)
    for x in (.9,4.96):
        if style < 4:
            for j in range(3):
                profile = (
                    [(.22,0),(.38,.41),(.4,.45)],
                    [(.32,0),(.26,.12),(.39,.28),(.31,.44),(.33,.51)],
                    [(.36,0),(.36,.14),(.14,.21),(.14,.34),(.4,.54)],
                    [(.38,0),(.38,.29),(.33,.32),(.33,.38),(.4,.4)],
                )[style]
                lathe(b,x,.66+j*.86,profile,tile,sides=(6,10,8,4)[style])
        elif style == 4:
            b.box(x-.4,.3,.8,2.52,0,.28,tile,lid=3)
        elif style == 5:
            for j in range(4):
                b.box(x-.38,.3+.63*j,.76,.61,0,.22+j*.1,tile,lid=3)
        elif style == 6:
            for z in (.46,2.36):
                b.box(x-.29,z,.58,.32,0,.22,1)
            b.box(x-.41,.3,.82,2.52,.22,.53,tile,lid=3)
        elif style == 7:
            for z in (.3,1.6):
                b.box(x-.37,z,.74,1.2,0,.34,tile,lid=3)
                for side in (-.41,.34):
                    b.box(x+side,z,.07,1.2,.3,.43,6)
        elif style == 8:
            for j in range(4):
                b.box(x-.44+.2*(j%2),.3+.63*j,.67,.63,0,.35,tile,lid=3)
        else:
            b.box(x-.4,.3,.8,2.52,0,.22,tile,lid=3)
            for z in (.3,2.13):
                b.box(x-.4,z,.8,.69,.22,.52,tile,lid=3)


# The street furniture of Novo Lisiche and Aerodrom.
GREEN, RAW, RIM = (44, 78, 56), (255, 253, 247), (255, 255, 255)


def keep_bench(b, x, z):
    """Thin by world position without advancing the garden layout's random stream."""
    a, _, c = b.point(x, 0, z)
    return hash((round(a*100), round(c*100))) % 2 == 0


def park_bench(b, x, z, length=1.85):
    """Green slats on cast iron sides with curled arm rests."""
    if not keep_bench(b, x, z):
        return
    for u in (.12, length-.17):
        for (d,h),(D,H) in zip(((.52,0),(.46,.4),(.1,.42),(.02,.88)), ((.46,.4),(.1,.42),(.02,.88),(-.03,.93))):
            bar(b,(x+u,h,z+d),(x+u,H,z+D),.055,15,GREEN)
        bar(b,(x+u,.42,z+.12),(x+u,0,z+.04),.055,15,GREEN)
        for (d,h),(D,H) in zip(((.05,.64),(.3,.7),(.5,.63),(.53,.52)), ((.3,.7),(.5,.63),(.53,.52),(.45,.45))):
            bar(b,(x+u,h,z+d),(x+u,H,z+D),.045,15,GREEN)
    for j in range(4):
        b.box(x,z+.1+j*.105,length,.085,.42,.46,15,GREEN)
    for j in range(3):
        b.box(x,z+.055-.025*j,length,.035,.53+j*.13,.63+j*.13,15,GREEN)


def u_seat(b, x, z, rng):
    """Three raw concrete blocks around a small square, some with timber on top."""
    timber = rng.random() < .45
    if not keep_bench(b, x, z):
        return
    for u,v,w,d in ((0,0,2.1,.46),(0,.46,.46,1.1),(1.64,.46,.46,1.1)):
        b.box(x+u,z+v,w,d,0,.43,1,RAW)
        if timber:
            b.box(x+u+.05,z+v+.05,w-.1,d-.1,.43,.48,6)


def raised_planter(b, x, z, r, rng, sides=8):
    """Polygonal concrete planter with a white rim and full of shrubs."""
    lathe(b,x,z,[(r*.94,0),(r*.94,.4),(r,.4),(r,.52),(r*.8,.52)],1,RIM,sides)
    lathe(b,x,z,[(r*.8,.525),(r*.79,.53)],3,sides=sides)
    for j in range(5 if r > .9 else 3):
        a = j*2.4+rng.random()
        q = r*(.18 if j == 0 else .5)
        shrub(b,x+q*math.cos(a),z+q*math.sin(a),r*rng.uniform(.26,.36),.45,rng.uniform(.95,1.5),rng.choice((2,2,4,5)))


def shrub(b, x, z, r, low, top, tile):
    h = top-low
    lathe(b,x,z,[(r*.55,low),(r,low+h*.35),(r*.86,low+h*.75),(r*.35,top)],tile,(205,222,198),7)


def cypress(b, x, z, h):
    lathe(b,x,z,[(.07,0),(.07,.2)],6,sides=5)
    lathe(b,x,z,[(.2,.16),(.4,.24*h),(.33,.62*h),(.05,h)],2,(172,196,168),9)


def promenade(b, kind, length, depth, rng):
    if kind == 'bench':
        park_bench(b,.02,.06)
    elif kind == 'bench pair':
        for x in (0,2.35):
            park_bench(b,x,.06)
    elif kind == 'hedge wall':
        b.box(0,0,length,.14,0,.46,1,RAW)
        b.box(0,depth-.14,length,.14,0,.46,1,RAW)
        for x in (0,length-.14):
            b.box(x,.14,.14,depth-.28,0,.46,1,RAW)
        b.box(.14,.1,length-.28,depth-.2,.4,rng.uniform(.78,1.05),2,(190,212,180))
    elif kind == 'planter':
        raised_planter(b,length/2,depth/2,.72,rng,rng.choice((4,6,8)))
    elif kind == 'bin':
        pass                                    # litterbins.py stands it, and the one between two benches
    elif kind == 'cypresses':
        b.box(0,0,length,depth,0,.16,1,RAW,lid=3)
        for j in range(4):
            cypress(b,.55+j*1.1,depth/2,rng.uniform(2.1,2.9))
    else:
        for j in range(3):
            b.box(.05+j*.95,.02,.5,.5,0,.44,1,RAW)


def seating(b, rng):
    """A 6 by 4.5 m stop on the lawn: concrete seats facing each other, or benches back to back."""
    b.box(.4,.5,5.2,4,.045,.045,0)
    if rng.random() < .62:
        u_seat(b,.65,.6,rng)
        u_seat(b,3.25,.6,rng)
        b.box(2.86,1.0,.3,.3,.045,.5,1,RAW)
    else:
        for x in (.8,3.35):
            park_bench(b,x,.75)
        for j in range(4):
            shrub(b,.95+j*1.35,.33,.33,0,rng.uniform(.6,.95),2)


def garden(b, rng):
    """One large planter with a bench on both sides."""
    b.box(.3,.4,5.4,4.1,.045,.045,0)
    raised_planter(b,3,1.75,1.15,rng,rng.choice((6,8)))
    for x in (.35,4.4):
        for j in range(2):
            b.box(x,.75+j*1.05,.5,.5,0,.44,1,RAW)


def folding_barrier(b, x, z):
    """The hinged hoop that keeps a parking space free."""
    paint = (232,112,36)
    for u in (0,.86):
        bar(b,(x+u,.02,z),(x+u+(.18 if u == 0 else -.18),.62,z),.05,15,paint)
    bar(b,(x+.18,.62,z),(x+.68,.62,z),.05,15,paint)
    b.box(x+.36,z-.05,.14,.1,0,.6,15,paint)
