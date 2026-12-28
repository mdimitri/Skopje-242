"""Outdoor equipment in metres. X runs along the road, Z points to the kerb."""
import math

import livery
import vehicles
from pajakrig import ease, offset

TAU = math.tau
IRON = (53,62,69)
MILK = (244,237,210)
RED = (202,38,31)
GOLD = (246,173,29)
BLUE = (31,108,181)
STEEL = (167,180,185)
WOOD = (151,91,49)
GREEN = (57,120,54)
WATER = (101,198,239,197)



def begin(rl,pos,h):
    rl.rl_push_matrix()
    rl.rl_translatef(pos[0],pos[2],pos[1])
    rl.rl_rotatef(-math.degrees(h),0,1,0)


def box(rl,x,y,z,w,h,d,col):
    rl.draw_cube(rl.Vector3(x,y,z),w,h,d,rl.Color(*col) if len(col)==4 else rl.Color(*col,255))


def rod(rl,a,b,r,col):
    if math.dist(a,b)>.001:
        rl.draw_cylinder_ex(rl.Vector3(*a),rl.Vector3(*b),r,r,8,rl.Color(*col) if len(col)==4 else rl.Color(*col,255))


def grip(p,grips):
    return (grips.get(id(p)) or [(p.x,p.gz+1.,p.y)])[0]


def balcony(rl,b,grips):
    begin(rl,b.base,b.h)
    trim = (GREEN,IRON,BLUE,WOOD)[b.pattern]
    box(rl,.73,-.095,0,1.79,.19,3.98,(189,180,161))
    for side in (-1,1):
        z = side*1.88
        rod(rl,(0,-.96,z),(1.32,-.16,z),.075,IRON)
        box(rl,.78,.97,z,1.56,.075,.075,trim)
        for i in range(8):
            box(rl,i*.2,.48,z,.03,.96,.04,trim)
        box(rl,.025,1.06,side*.6,.08,2.1,1.12,(77,100,111))
        box(rl,.09,1.06,side*1.17,.09,2.16,.085,MILK)
    box(rl,.09,1.06,0,.09,2.16,.1,MILK)
    box(rl,.09,2.1,0,.09,.08,2.43,MILK)
    box(rl,1.51,.97,0,.095,.075,3.85,trim)
    box(rl,1.51,.13,0,.07,.07,3.85,trim)
    for i in range(23):
        box(rl,1.51,.48,(i-11)*.17,.04,.96,.035,trim)
    # A striped kilim and a trough of geraniums.
    for i in range(16):
        box(rl,1.59,.98-.053*i,-1.19,.047,.055,1.04,
            (RED,GOLD,RED,trim,MILK,trim)[(i+b.pattern)%6])
    box(rl,1.68,.82,1.23,.29,.26,1.06,WOOD)
    for i in range(9):
        z = .8+i*.104
        x = 1.68+.086*math.sin(b.t*2+i)
        rod(rl,(1.68,.92,z),(x,1.18,z),.025,GREEN)
        box(rl,x,1.18,z,.12,.10,.12,RED if i%2 else (245,137,156))
    rl.rl_pop_matrix()
    for p in b.people:
        x,y,z = grip(p,grips)
        if p.pose in ("call","film"):
            box(rl,x,y,z,.073,.15,.025,IRON)
        elif p.pose=="pour":
            box(rl,x,y-.09,z,.19,.22,.21,GREEN)
            tip = offset((p.x,p.y,y),b.h,.67,0)
            rod(rl,(x,y-.13,z),(tip[0],y,tip[1]),.033,GREEN)
            if .28<p.phase<.74:
                for i in range(11):
                    u = (b.t*2.7+i/11)%1
                    box(rl,tip[0],y-1.6*u*u,tip[1],.023,.053,.023,WATER)


def van(rl,j):
    b = j.fleet[0][0]
    begin(rl,(b.x,b.y,b.az),b.h)
    water = j.kind=="water"
    color = BLUE if water else (155,61,34)
    roof = vehicles.DIMS[b.kind][4]
    for side in (-1,1):
        for x in (-1.42,.61):
            box(rl,x,roof+.05,side*.6,.08,.23,.09,IRON)
        box(rl,-.4,roof+.17,side*.6,2.32,.08,.065,STEEL)
        box(rl,-.65,1.19,side*.966,2.33,.54,.04,color)
        runs,cols = livery._runs("ВОДОВОД" if water else "СЕЛИДБИ")
        for r,a,c in runs:
            box(rl,-.65+side*((a+c)/cols-1),1.35-r*.32/livery.ROWS,side*.994,
                (c-a)*2/cols,.33/livery.ROWS,.013,MILK)
    if water:
        for i in range(4):
            z = (i-1.5)*.24
            rod(rl,(-1.95,roof+.28,z),(1.01,roof+.28,z),.116,BLUE)
            rod(rl,(-1.96,roof+.28,z),(-1.95,roof+.28,z),.088,IRON)
        for s in (-1,1):
            box(rl,1.11,roof+.14,s*.39,.27,.25,.23,GOLD if int(j.t*4)%2 else WOOD)
    else:
        for i in range(3):
            box(rl,-1.12+i*.66,roof+.47,0,.63,.54,.97,(188,134,79))
            box(rl,-1.12+i*.66,roof+.48,0,.09,.56,.98,IRON)
    rl.rl_pop_matrix()


def waterworks(rl,j,grips):
    t = j.t
    begin(rl,j.start,j.h)
    if t<39:
        box(rl,0,.068,0,1.94,.035,1.56,(66,75,77))
        box(rl,0,.09,0,1.77,.025,1.42,(44,35,28))
        for i in range(19):
            a = i*2.4
            box(rl,math.cos(a)*.96,.14+.086*math.sin(i),math.sin(a)*.72,
                .28,.21,.23,WOOD if i%3 else IRON)
        rod(rl,(-.85,.19,0),(.85,.19,0),.132,BLUE)
        for x in (-.68,.68):
            rod(rl,(x-.065,.19,0),(x+.065,.19,0),.16,STEEL)
        for s in (-1,1):
            box(rl,s*(.52+.44*j.dig),.36,.1,.76*(1-j.dig)+.02,.08,.94,(85,82,73))
        # Two gate valves. The wrong one raises the pressure before the isolation valve closes.
        for i in range(2):
            x,z = .84,i*.41
            rod(rl,(x,.2,z),(x,.45,z),.039,STEEL)
            angle = TAU*t*.87 if (7<t<15 if i else 15<t<22) else 0
            color = RED if i else GOLD
            for k in range(10):
                a = angle+k*TAU/10
                def rim(u):
                    return x+.166*math.cos(u),.45,z+.166*math.sin(u)
                rod(rl,rim(a),rim(a+TAU/10),.018,color)
                if k%2==0:
                    rod(rl,(x,.45,z),rim(a),.012,color)
        if t>22:
            box(rl,0,.24+.35*(1-ease(t,22,4)),0,.46,.23,.37,STEEL)
            for s in (-1,1):
                for i in (-1,1):
                    box(rl,.15*s,.39,.11*i,.06,.05,.06,IRON)
    if j.patch:
        box(rl,0,.115,0,2.42,.06,1.92,(48,49,48))
        for i in range(15):
            box(rl,.96*math.sin(i),.15,.84*math.cos(3*i),.08,.009,.05,(68,67,65))
    if t<37:
        for s in (-1,1):
            x = 2.43*s
            for z in (-.91,.91):
                box(rl,x,.48,z,.073,.92,.07,IRON)
                box(rl,x,.12,z,.5,.13,.22,IRON)
            for i in range(10):
                box(rl,x,.84,(i-4.5)*.215,.072,.237,.215,MILK if i%2 else RED)
    # Ballistic jets, a crown of spray, and an expanding wet patch.
    if j.pressure>.01:
        for i in range(8):
            a = i*2.397+t*.57
            height = (.76+.23*math.sin(i*3+t*4))*j.pressure*(3.25+j.variant*.31)
            r = (.52+.44*math.sin(4*i+t))*j.pressure
            prev = (0,.4,0)
            for k in range(1,13):
                u = k/12
                pt = r*u*math.cos(a),.4-.26*u+4*u*(1-u)*height,r*u*math.sin(a)
                rod(rl,prev,pt,.054-.029*u,WATER)
                prev = pt
            for k in range(6):
                u = (t*.93+i*.33+k/6)%1
                box(rl,r*u*math.cos(a)*1.3,.42+4*u*(1-u)*height*1.08,
                    r*u*math.sin(a)*1.3,.042,.098,.042,MILK)
    rl.rl_pop_matrix()
    if j.ready:
        return
    for i in range(14):
        x,z,y = j.at(1.86*math.sin(i*3.1),.91*math.cos(i*5.3))
        size = (.22+.19*ease(t,0,8))*(1-ease(t,31,13))
        if size>.01:
            rod(rl,(x,y+.048,z),(x,y+.058,z),size,(71,134,163,113))
    for i,p in enumerate(j.team):
        x,y,z = grip(p,grips)
        if p.pose=="dig":
            f = math.sin(TAU*p.phase)
            a,b,c = j.at(-.66+.23*f,.08)
            blade = a,c+.18+.33*(1-f),b
            rod(rl,(x,y,z),blade,.03,WOOD)
            box(rl,*blade,.18,.23,.085,STEEL)
            for k in range(5):
                u = (p.phase+.017*k)%1
                box(rl,a+.16*u,c+.22+1.65*u*(1-u),b+(k*.21-.45)*u,.061,.063,.071,WOOD)
        if p.pose=="wrench":
            a,b,c = j.at((1 if i else -1)*.18,0)
            rod(rl,(x,y,z),(a,c+.36,b),.029,STEEL)
            box(rl,a,c+.36,b,.095,.07,.16,IRON)
        if p.pose=="flag":
            rod(rl,(x,y,z),(x,y+.37,z),.026,IRON)
            box(rl,x,y+.31,z,.24,.25,.06,RED)


def moving(rl,j):
    t = j.t
    door,h,_ = j.facade
    begin(rl,door,h)
    box(rl,.045,1.22,0,.115,2.44,1.54,IRON)
    for s in (-1,1):
        box(rl,.12,1.16,.36*s,.075,2.3,.695,WOOD)
        box(rl,.16,1.51,.36*s,.024,1.16,.55,(74,101,108))
        box(rl,.21,1.03,.095*s,.08,.23,.038,GOLD)
    box(rl,.15,2.46,0,.64,.14,1.88,STEEL)
    for i in range(6):
        box(rl,.12,1.26-.056*i,.91,.08,.04,.16,STEEL)
    rl.rl_pop_matrix()
    begin(rl,j.load,j.angle)
    rl.rl_rotatef(math.degrees(j.tilt),0,0,1)
    if j.furniture=="sofa":
        col = ((97,117,73),(142,76,52),(74,111,125),(123,66,79),(195,144,72),(92,77,129))[j.variant]
        box(rl,0,.22,0,2.08,.24,.84,col)
        box(rl,0,.57,.33,2.08,.66,.23,col)
        for i in (-1,0,1):
            box(rl,.57*i,.383,-.1,.55,.16,.66,col)
            box(rl,.57*i,.66,.18,.55,.41,.19,col)
            for s in (-1,1):
                box(rl,.57*i+s*.13,.68,.076,.035,.035,.03,GOLD)
        for s in (-1,1):
            box(rl,.965*s,.46,0,.223,.43,.85,col)
            for i in (-1,1):
                box(rl,s*.91,.06,.33*i,.093,.13,.09,WOOD)
        box(rl,-.53,.62,-.13,.37,.31,.16,(215,176,112))
        for i in range(7):
            box(rl,-.53,.51+i*.037,-.22,.37,.014,.025,RED)
    else:
        box(rl,0,.87,0,.86,1.74,.72,MILK)
        for h,hh in ((.33,.62),(1.2,1.035)):
            box(rl,0,h,-.402,.863,hh,.093,(206,218,215))
            box(rl,.333,h,-.494,.041,.37,.062,IRON)
        for i,col in enumerate((RED,GOLD,GREEN,BLUE)):
            box(rl,.16*math.cos(i*4),1.51-i*.112,-.46,.103,.071,.02,col)
        box(rl,0,-.045,0,1.04,.08,.93,RED)
        for s in (-1,1):
            box(rl,.31*s,.82,.39,.048,1.78,.045,RED)
            for i in (-1,1):
                a = t*6
                x,z = s*.34,i*.41
                rod(rl,(x,-.15,z-.045),(x,-.15,z+.045),.129,IRON)
                rod(rl,(x,-.15,z+.05),(x+.11*math.cos(a),-.15+.11*math.sin(a),z+.05),.012,STEEL)
        box(rl,0,1.68,.39,.65,.056,.055,IRON)
        box(rl,0,.89,0,.077,1.81,.94,(211,103,30))
    rl.rl_pop_matrix()


def wedding(rl,j,grips):
    t = j.t
    ribbon = ((210,48,53),(240,213,128),(220,107,148),(152,102,168),(240,239,214),(84,145,176))[j.variant]
    for index,(b,_) in enumerate(j.fleet):
        begin(rl,(b.x,b.y,b.az),b.h)
        length,width,_,belt,roof = vehicles.DIMS[b.kind]
        front,rear = {0:(.89,1.),1:(.83,.96),3:(1.1,1.16),4:(.87,.93)}.get(b.kind,(.84,.97))
        for s in (-1,1):
            rod(rl,(length*.46,front,0),(length*.28,rear,s*width*.4),.031,ribbon)
            for k in range(5):
                a = TAU*k/5
                box(rl,.04*math.sin(a),belt+.07+.075*math.cos(a),s*(width*.5+.03),.105,.077,.089,ribbon if k%2 else MILK)
        for k in range(11):
            a = k*2.39
            box(rl,length*.43+.12*math.cos(a),front+.06+.035*math.cos(k),.18*math.sin(a),.12,.107,.116,RED if k%2 else MILK)
        side = (-1)**index
        rod(rl,(0,roof-.4,side*width*.42),(0,roof+.64,side*width*.5),.016,STEEL)
        for i in range(12):
            z = side*width*.5+.074*math.sin(i*.72-t*7)*i/12
            for k in range(7):
                sun = (i-5.5)**2+(k-3)**2<3.4 or k==3 or i==6 or abs(abs(i-6)-2*abs(k-3))<1
                box(rl,-.032-i*.056,roof+.59-k*.057+.016*math.sin(i-t*6),z,.061,.061,.022,GOLD if sun else RED)
        if index==2:
            for i in range(5):
                z = (i-2)*.24
                end = -length*.5-.85-.17*math.sin(i*17),.16+.11*abs(math.sin(i+t*13))*j.speed/5,z+.1*math.sin(t*5+i)
                rod(rl,(-length*.5,.41,z),end,.008,MILK)
                rod(rl,end,(end[0]-.2,end[1],end[2]),.062,STEEL if i%2 else RED)
        rl.rl_pop_matrix()
    if j.ready:
        return
    u = ease(t,16.63,.93)
    start,end = [grip(p,grips) for p in (j.team[0],j.team[2])]
    x,y,z = (a+(b-a)*u for a,b in zip(start,end))
    begin(rl,(x,z,y+6.6*u*(1-u)),j.h)
    rl.rl_rotatef(360*u,0,0,1)
    for i in range(9):
        a = i*2.39
        rod(rl,(0.,0.,0),(.02,.31+.07*math.sin(i),.134*math.cos(a)),.015,GREEN)
        box(rl,.02,.31+.07*math.sin(i),.134*math.cos(a),.085,.087,.089,MILK if i%2 else ribbon)
    rl.rl_pop_matrix()
    for burst in (4,13,21):
        u = (t-burst)/2.6
        if 0<u<1:
            for i in range(72):
                a = i*2.39
                x,z,y = j.at(3.1*math.cos(a)*u,j.curb+1+1.35*u*math.sin(a))
                box(rl,x,y+(1-u)*(1.56+(5+i%6)*u),z,.05,.024,.059,(GOLD,RED,MILK,ribbon)[i%4])


def draw_scene(rl,j,grips):
    if j.kind=="wedding":
        wedding(rl,j,grips)
    else:
        van(rl,j)
        if j.kind=="water":
            waterworks(rl,j,grips)
        else:
            moving(rl,j)
    for p in j.team:
        if not j.ready and p.pose=="film":
            x,y,z = grip(p,grips)
            box(rl,x,y,z,.082,.158,.028,IRON)
            box(rl,x,y+.05,z,.02,.02,.034,RED)
