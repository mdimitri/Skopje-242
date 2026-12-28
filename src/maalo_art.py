"""Street equipment. Local x is parallel to the pavement, local z points inland."""
import math
from neighbourart import begin, box, rod, IRON, MILK, RED, GOLD, BLUE, STEEL, WOOD, GREEN, WATER
from pajakrig import ease, offset
import vehicles
import livery

TAU = math.tau
DARK = (39,33,30)
LEAF = (118,159,57)
ORANGE = (246,101,25)


def ball(rl,p,r,col):
    rl.draw_sphere_ex(rl.Vector3(*p),r,6,9,rl.Color(*col,255))


def local(a,q):
    dx,dz = q[0]-a.start[0],q[2]-a.start[1]
    c,s = math.cos(a.h),math.sin(a.h)
    return dx*c+dz*s,q[1]-a.start[2],dz*c-dx*s


def ground(a,q):
    return local(a,(q[0],q[2],q[1]))


def mix(p,q,u):
    return tuple(x+(y-x)*u for x,y in zip(p,q))


def chair(r,p,c):
    x,y,z = p
    for s in (-1,1):
        for j in (-1,1):
            rod(r,(x+s*.186,y+.42,z+j*.178),(x+s*.23,y,z+j*.224),.031,c)
        box(r,x+.18*s,y+.58,z,.043,.31,.043,c)
        box(r,x+.18*s,y+.72,z,.05,.05,.41,c)
    box(r,x,y+.429,z,.47,.057,.45,c)
    for i in range(-3,4):
        rod(r,(x+i*.061,y+.435,z+.207),(x+i*.061,y+.91,z+.26),.022,c)
    box(r,x,y+.92,z+.259,.47,.083,.05,c)


def crate(r,x,y,z,c=WOOD):
    box(r,x,y+.035,z,.62,.07,.45,c)
    for s in (-1,1):
        for i in range(3):
            box(r,x,y+.11+i*.079,z+s*.215,.64,.058,.032,c)
            box(r,x+s*.30,y+.11+i*.079,z,.04,.058,.41,c)


def cable(r,p,q,sag,col=DARK,thick=.014):
    last = p
    for i in range(1,13):
        u = i/12
        x,y,z = mix(p,q,u)
        tip = x,y-4*sag*u*(1-u),z
        rod(r,last,tip,thick,col)
        last = tip


def label(r,x,y,z,word,width):
    runs,n = livery._runs(word)
    for j,a,b in runs:
        box(r,x+((a+b)/n-1)*width*.5,y-j*.21/livery.ROWS,z,(b-a)*width/n,.22/livery.ROWS,.009,MILK)


def service(r,a):
    b = a.fleet[0][0]
    begin(r,(b.x,b.y,b.az),b.h)
    roof = vehicles.DIMS[b.kind][4]
    col = dict(power=RED,tree=GREEN,cable=BLUE,melon=(55,133,61))[a.kind]
    for s in (-1,1):
        box(r,-.6,1.19,.97*s,2.38,.54,.035,col)
        label(r,-.62,1.3,s*.994,dict(power="ЕВН",tree="ЗЕЛЕНИЛО",melon="ЛУБЕНИЦИ",cable="ОПТИКА")[a.kind],1.87)
        box(r,-.46,roof+.1,s*.57,2.62,.1,.064,IRON)
        if a.kind!="melon":
            box(r,.21,roof+.22,.57*s,.28,.18,.18,ORANGE if int(a.t*4+s*.6)%2 else WOOD)
    if a.kind=="melon":
        for i in range(3):
            crate(r,i*.68-1.11,roof+.14,0)
    else:
        for i in range(9):
            box(r,-1.62+i*.29,roof+.165,0,.048,.045,1.16,STEEL)
    r.rl_pop_matrix()


def reservation(r,a,hands):
    t = a.t
    b = a.fleet[0][0]
    x,y,z = ground(a,(b.x,b.y,b.az))
    origin = ground(a,a.road)
    held = hands[1][0]
    rest = (-1.52,0,-.55)
    roof = (x,y+vehicles.DIMS[b.kind][4]+.026,z)
    q = mix(origin,(held[0],held[1]-.43,held[2]),ease(t,4,.9))
    q = mix(q,rest,ease(t,7.8,.7)*(1-ease(t,20.2,.8)))
    q = mix(q,roof,ease(t,24,1.8))
    if t<6 or t>20:
        q = q[0],max(origin[1],q[1])+math.sin(math.pi*ease(t,24,1.8))*.56,q[2]
    chair(r,q,(RED,MILK,BLUE,GREEN)[a.variant%4])


def outage(r,a,hands):
    t = a.t
    box(r,0,.58,.52,.78,1.16,.43,STEEL)
    box(r,0,.64,.29,.71,.88,.04,IRON)
    for j in range(3):
        for i in range(4):
            x,y = -.25+.16*i,.44+.213*j
            box(r,x,y,.245,.113,.17,.065,MILK)
            box(r,x,y+.04*(1-2*ease(t,27+j,.7)),.204,.063,.071,.04,RED if t<27+j else GREEN)
            rod(r,(x,y-.08,.208),(x+.035,y-.151,.208),.01,(BLUE,RED,GOLD)[j])
    u = ease(t,5,1.5)-ease(t,33,1.3)
    r.rl_push_matrix()
    r.rl_translatef(-.39,.63,.183)
    r.rl_rotatef(u*102,0,1,0)
    box(r,.39,0,0,.78,.97,.046,STEEL)
    box(r,.37,.11,-.03,.31,.31,.028,GOLD)
    rod(r,(.42,.23,-.05),(.33,.1,-.05),.022,DARK)
    rod(r,(.33,.1,-.05),(.44,.12,-.05),.022,DARK)
    rod(r,(.44,.12,-.05),(.35,-.01,-.05),.022,DARK)
    r.rl_pop_matrix()
    if 7<t<31:
        for i in range(2):
            h = hands[i][0]
            rod(r,h,(.14-i*.3,.5+.13*math.sin(3*t),.2),.024,(RED,BLUE)[i])
            cable(r,h,(-.55,.18,-.21),.136)
    if t<3 or 28<t<29:
        for i in range(9):
            s = (t*3+i*.27)%1
            rod(r,(0,.85,.16),(math.sin(i*17)*.48*s,.85+.4*s-.86*s*s,.14-.23*s),.009,GOLD)
    box(r,-.55,.11,-.21,.38,.2,.26,ORANGE)
    box(r,-.55,.18,-.35,.27,.11,.015,DARK)


def fabrics(r,a,hands):
    t = a.t
    for s in (-1,1):
        rod(r,(s*1.1,0,0),(s*1.1,1.66,0),.033,STEEL)
        rod(r,(s*1.62,0,1.19),(s*1.62,2.,1.19),.021,IRON)
    rod(r,(-1.1,1.61,0),(1.1,1.61,0),.04,STEEL)
    cable(r,(-1.62,1.91,1.19),(1.62,1.91,1.19),.13)
    for i in range(20):
        wave = math.sin(7.16*t-i*.35)*a.breeze
        z = .023+.076*wave*i/20 if t<17 else .022
        y = 1.59-i*.069
        box(r,0,y,z,1.87,.072,.062,(RED,WOOD,MILK,BLUE,RED)[(i+a.variant)%5])
        for s in (-1,1):
            box(r,s*.74,y,z-.037,.069,.071,.018,GOLD)
    if t<17:
        tip = (0,1.38-.36*math.sin(t*7.16),-.27+.2*math.sin(t*7.16))
        rod(r,hands[0][0],tip,.021,WOOD)
        for j in range(9):
            rod(r,(.135*math.cos(j*TAU/9),tip[1]+.17*math.sin(j*TAU/9),tip[2]),
                (.135*math.cos((j+1)*TAU/9),tip[1]+.17*math.sin((j+1)*TAU/9),tip[2]),.014,WOOD)
        for j in range(33):
            u = (t*1.14+j*.13)%1
            box(r,.64*math.sin(j)+u,1+.66*math.cos(j*22)+u*.46,-.08-.62*u,.036,.034,.04,(213,188,144,int(164*(1-u))))
    for i,c in enumerate((BLUE,MILK,RED)):
        u = ease(t,14,4) if i==1 else 0
        x,y,z = mix(((i-1)*.84,1.56,1.2),(1.4,.08,-.63),u)
        y += .72*math.sin(math.pi*u)
        r.rl_push_matrix()
        r.rl_translatef(x,y,z)
        r.rl_rotatef(math.sin(t*4+i)*9+450*u,1,0,0)
        box(r,0,0,0,.39,.61,.039,c)
        box(r,0,.17,0,.66,.23,.05,c)
        r.rl_pop_matrix()


def melon(r,x,y,z,spin):
    ball(r,(x,y,z),.155,GREEN)
    for j in range(5):
        h = j*TAU/5+spin
        rod(r,(x+.137*math.cos(h),y+.137*math.sin(h),z-.069),(x+.137*math.cos(h),y+.137*math.sin(h),z+.069),.015,LEAF)


def fruit(r,a,hands):
    for i in range(3):
        crate(r,(i-1)*.68,0,.84)
        for s in (-1,1):
            melon(r,(i-1)*.68+s*.149,.32,.84,i)
    box(r,-.39,.46,.16,.47,.9,.42,STEEL)
    box(r,-.39,.82,-.06,.32,.12,.028,DARK)
    box(r,-.39,.941,.16,.59,.049,.46,MILK)
    if a.t<10:
        melon(r,*mix(hands[0][0],(-.39,1.1,.16),ease(a.t,5,2)),a.t)
    for x,z,y,v,w,vy,spin,split in a.fruit:
        y += a.at(x,z)[2]-a.start[2]
        if split:
            for j in range(5):
                p = (x+.27*math.sin(j*2.7),y,z+.29*math.cos(j*2.7))
                ball(r,p,.079,GREEN)
                ball(r,(p[0],p[1]+.042,p[2]),.074,RED)
        else:
            melon(r,x,y,z,spin)


def band(r,a,hands):
    p,q = hands[0]
    if p[0]>q[0]:
        p,q = q,p
    rod(r,p,q,.047,WOOD)
    ball(r,p,.193,(165,83,38))
    ball(r,mix(p,q,.19),.144,WOOD)
    ball(r,(p[0]+.033,p[1],p[2]-.16),.064,DARK)
    for i in range(4):
        rod(r,(p[0],p[1]+i*.008,p[2]-.17),(q[0]+.14,q[1]+i*.008,q[2]-.047),.003,STEEL)
    if a.t>8.3:
        p,q = hands[1]
        for j in range(12):
            x,y,z = mix(p,q,j/11)
            box(r,x,y,z,math.dist(p,q)/11+.008,.36,.175 if j%2 else .206,RED if j%2 else IRON)
        for hand in (p,q):
            box(r,*hand,.105,.43,.236,DARK)
        for i in range(10):
            box(r,p[0],p[1]-.163+.035*i,p[2]-.128,.084,.029,.03,MILK)
    rod(r,(0,.027,-.61),(0,.121,-.61),.22,WOOD)
    for j in range(min(13,int(a.t/3))):
        box(r,.15*math.cos(j*2.4),.135,-.61+.106*math.sin(j),.041,.012,.041,GOLD)


def angler(r,a,hands):
    t = a.t
    p = hands[0][0]
    u = ease(t,1.5,2.1)-ease(t,22,5)
    dip = math.sin(max(0.,min(1.,(t-21)/5))*math.pi)
    tip = p
    for i in range(1,11):
        j = i*.1
        q = p[0]+j*(.65+1.6*u),p[1]+(2.15-1.6*u)*j-.61*dip*j*j+.04*math.sin(5*t)*j,p[2]
        rod(r,tip,q,.022-.014*j,IRON)
        tip = q
    rod(r,(p[0],p[1]-.12,p[2]-.06),(p[0],p[1]-.12,p[2]+.06),.078,STEEL)
    water = ground(a,a.target)
    end = mix((.86,.75,-.4),water,u)
    end = end[0],end[1]+1.65*math.sin(math.pi*u)+.055*math.sin(t*5),end[2]+.16*math.cos(t)
    cable(r,tip,end,.12+.065*math.sin(t),STEEL,.006)
    ball(r,end,.057,RED)
    x,y,z = end
    if t>22:
        if a.cast==0:
            rod(r,end,(x,y-.38,z+.058*math.sin(t*18)),.086,STEEL)
            ball(r,(x+.061,y-.07,z),.025,DARK)
            box(r,x,y-.41,z,.034,.09,.18,BLUE)
        elif a.cast==1:
            box(r,x,y-.18,z,.13,.29,.12,BLUE)
            box(r,x+.037,y-.317,z,.23,.04,.14,MILK)
        elif a.cast==2:
            box(r,x,y-.21,z,.28,.31,.033,MILK)
            rod(r,end,(x-.1,y-.14,z),.017,MILK)
        else:
            rod(r,end,(x-.27,y-.52,z),.034,WOOD)
            rod(r,(x-.12,y-.24,z),(x+.15,y-.31,z),.025,WOOD)
    rod(r,(-.63,0,.49),(-.63,.37,.49),.177,BLUE)
    rod(r,(-.63,.361,.49),(-.63,.38,.49),.155,WATER)


def table(r,a,hands):
    t = a.t
    for side in (-1,1):
        box(r,.68*side,.426,0,.43,.068,.43,WOOD)
        for k in (-1,1):
            box(r,.68*side,.21,k*.171,.34,.42,.048,IRON)
    box(r,0,.38,0,.17,.76,.17,IRON)
    box(r,0,.732,0,.83,.074,.97,WOOD)
    def square(i,j):
        return ((i-3.5)*.084,.79,(j-3.5)*.084)
    if a.table=="шах":
        for i in range(8):
            for j in range(8):
                box(r,*square(i,j),.084,.024,.084,MILK if (i+j)%2 else WOOD)
        # A short legal opening, with pieces travelling in turn.
        moves = [((1,4),(3,4)),((6,4),(4,4)),((0,6),(2,5)),((7,1),(5,2)),
                 ((0,5),(3,2)),((7,6),(5,5)),((1,3),(2,3)),((6,3),(5,3))]
        for i in (0,1,6,7):
            for j in range(8):
                p = square(i,j)
                for n,(src,dst) in enumerate(moves):
                    if src==(i,j):
                        f = ease(t,4*n+2,1.3)
                        x,y,z = mix(p,square(*dst),f)
                        # The piece follows the moving hand, settling onto the square.
                        wrist = min(hands[n%2],key=lambda q: abs(q[0]))
                        p = mix((x,y+.09*math.sin(math.pi*f),z),wrist,math.sin(math.pi*f)*.9)
                x,y,z = p
                c = DARK if i>3 else MILK
                h = .082 if i in (1,6) else .164 if j in (3,4) else .114
                rod(r,p,(x,y+h,z),.02,c)
                ball(r,(x,y+h,z),.029,c)
    else:
        for i in range(12):
            z = (i-5.5)*.061
            for s in (-1,1):
                for j in range(4):
                    box(r,(.31-.062*j)*s,.782,z,.063,.018,.052-.012*j,MILK if (i+(s>0))%2 else RED)
                if i%3==0:
                    for m in range(3):
                        f = ease(t,2+i*2+m*4,1.1) if m==2 else 0
                        y = .808+.12*math.sin(math.pi*f)
                        rod(r,((.32-.069*m)*s,y,z+.064*f),((.32-.069*m)*s,y+.022,z+.064*f),.03,DARK if s>0 else MILK)
        for i in (-1,1):
            box(r,.048*i,.83+.14*abs(math.sin(t*9))*max(0.,1-t%4),0,.052,.052,.052,MILK)
    for s in (-1,1):
        rod(r,(.28*s,.76,.41),(.28*s,.91,.41),.047,RED)


def pruning(r,a,hands):
    t = a.t
    h = .22+2.35*a.rise
    for i in range(3):
        for s in (-1,1):
            rod(r,(.1+.36*s,.04+i*h/3,0),(.1-.36*s,.04+(i+1)*h/3,0),.043,STEEL)
    box(r,.1,h-.04,0,1.04,.08,.91,ORANGE)
    for s in (-1,1):
        for j in (-1,1):
            box(r,.1+.49*s,h+.46,.43*j,.04,.92,.04,IRON)
        box(r,.1,h+.93,.43*s,1.05,.05,.05,ORANGE)
        box(r,.1+.49*s,h+.93,0,.05,.05,.91,ORANGE)
    root = ground(a,a.target)
    for j in range(3):
        f = ease(t,13+4*j,1.1)
        lift = ease(t,24+3.6*j,.8)
        carry = ease(t,25+3.6*j,1.65)
        src = (root[0],root[1]+3.6+j*.19,root[2])
        tip = mix(src,(.1,3.8,0),.67)
        tip = tip[0],tip[1],tip[2]+(j-1)*.38
        hand = hands[1][0]
        end = mix((1.12,.15+j*.11,-.37),hand,lift)
        end = mix(end,(1.96,1.12,-.83),carry)
        p = mix(src,end,f)
        q = mix(tip,(end[0]+.68,end[1]+.28,end[2]+.12),f)
        if carry>=1:
            continue
        rod(r,p,q,.052,WOOD)
        for m in range(6):
            pos = mix(p,q,.32+.12*m)
            twig = pos[0]+.17*math.sin(m),pos[1]+.21,pos[2]+.22*math.cos(m)
            rod(r,pos,twig,.019,WOOD)
            ball(r,twig,.119,GREEN if m%2 else LEAF)
        if 10+j*4<t<13+j*4:
            rod(r,hands[0][0],tip,.041,STEEL)
    box(r,2.12,.55,-.84,.77,1.08,.72,ORANGE)
    box(r,2.12,1.1,-.84,.61,.039,.54,DARK)
    for j in range(27):
        u = (t*2+j*.158)%1
        if 25<t<35:
            box(r,2.44+.48*u,.8+.56*u-1.3*u*u,-.81+.21*math.cos(j),.036,.027,.02,WOOD)
        if t>13+j*.33:
            box(r,.35+1.2*math.cos(j),.035,.85*math.sin(j*6.71),.105,.018,.058,LEAF)


def roast(r,a,hands):
    t = a.t
    box(r,0,.416,0,.67,.82,.73,IRON)
    box(r,0,.42,-.372,.46,.36,.027,DARK)
    for j in range(6):
        box(r,-.17+j*.066,.36,-.39,.05,.15+.081*math.cos(j+t*8),.05,ORANGE if j%2 else GOLD)
    for j in range(9):
        x,z = (j%3-1)*.184,(j//3-1)*.22
        col = RED if t<10+j else (104,39,19) if t<20+j else DARK
        f = ease(t,28+j,1.7)
        p = mix((x,.884,z),(.91,.34,1.1),f)
        x,y,z = p[0],p[1]+.63*math.sin(math.pi*f),p[2]
        rod(r,(x,y,z-.079),(x,y,z+.066),.064,col)
        rod(r,(x,y,z+.075),(x,y+.026,z+.12),.016,GREEN)
    crate(r,.91,0,1.1)
    rod(r,hands[0][0],(.19*math.cos(t*4),.94,.19*math.sin(t*4)),.017,STEEL)
    for j in range(19):
        u = (t*.37+j*.17)%1
        box(r,u*a.sign+.19*math.cos(j*11),.99+u*1.93,.16*math.sin(j+t),.09+.23*u,.17+.18*u,.12+.23*u,
            (199,191,173,int(80*(1-u))))


def puddle(r,a,hands):
    x,y,z = ground(a,a.target)
    box(r,x,y+.027,z,.72,.035,.43,IRON)
    for j in range(7):
        box(r,x-.27+.09*j,y+.052,z,.056,.014,.37,DARK)
    if a.depth>.015:
        r.rl_push_matrix()
        r.rl_translatef(x,y+.059,z-.53)
        r.rl_scalef(2.21*math.sqrt(a.depth),.022,.86*a.depth)
        ball(r,(0,0,0),1.,(78,133,164,168))
        r.rl_pop_matrix()
    for i in range(23):
        u = ease(a.t,19+i*.17,2.)
        h = i*2.4+u*6
        if u<1:
            box(r,x+.31*(1-u)*math.cos(h),y+.086,z+.23*(1-u)*math.sin(h),.12,.022,.062,WOOD if i%3 else LEAF)
    if 14<a.t<25:
        rod(r,hands[0][0],(x+.23*math.sin(a.t*4),y+.11,z),.024,WOOD)
    for when,force,d in a.splashes:
        for j in range(32):
            u = min(1.,(a.t-when)*(.99+j%5*.23))
            if u<1:
                box(r,x+d*(u*1.53-.72)+.34*math.sin(j),y+.085+4*u*(1-u)*force*.48,z+u*force*(.74+.28*math.sin(j*3)),
                    .048,.144,.05,WATER)


def broadband(r,a,hands):
    x,y,z = ground(a,a.target)
    for s in (-1,1):
        rod(r,(x*.8+.23*s,0,z*.8),(x+.23*s,y+3.26,z),.037,STEEL)
    for j in range(11):
        u = j/11
        rod(r,(x*(.8+.2*u)-.23,u*3.26+y*u,z*(.8+.2*u)),(x*(.8+.2*u)+.23,u*3.26+y*u,z*(.8+.2*u)),.026,STEEL)
    box(r,x,y+2.92,z,.62,.56,.27,MILK)
    rod(r,(-.26,.36,0),(.26,.36,0),.29,IRON)
    for s in (-1,1):
        rod(r,(s*.26,.36,0),(s*.31,.36,0),.37,WOOD)
    tip = mix(hands[0][0],(x,y+2.94,z),ease(a.t,22,4))
    cable(r,(0,.46,0),tip,min(.52,tip[1]*.32),DARK,.023)
    p = hands[2][0]
    box(r,*p,.24,.062,.17,MILK)
    for s in (-1,1):
        rod(r,(p[0]+s*.08,p[1],p[2]),(p[0]+s*.12,p[1]+.17,p[2]),.009,DARK)
        box(r,p[0]+s*.035,p[1],p[2]-.091,.022,.018,.01,GREEN if a.t>25 else RED)


def stall(r,a,hands):
    for j in range(4):
        x,y,z = a.display_crate(j)
        crate(r,x,y,z,BLUE if j%2 else RED)
        for i in range(3):
            box(r,x+.185*(i-1),y+.31,z,.14,.12,.32,(IRON,MILK,WOOD)[i])
    p,q = hands[1]
    if 12<a.t<25:
        rod(r,p,q,.017,GOLD)
        box(r,*p,.1,.12,.09,DARK)
    if 25<=a.t<30:
        box(r,*p,.08,.153,.022,DARK)


def scene(r,a,grips):
    if a.kind in ("power","melon","tree","cable"):
        service(r,a)
    hands = []
    for p in a.team:
        pair = grips.get(id(p))
        if pair:
            hands.append([local(a,q) for q in (pair[0],pair[-1])])
        else:
            hands.append([ground(a,offset((p.x,p.y,p.gz),p.h,.34,z,1.05+getattr(p,"platform",0.))) for z in (-.17,.17)])
    begin(r,a.start,a.h)
    try:
        if a.kind=="bus":
            p = hands[0][0]
            if a.dropped:
                t = a.t-.55-a.sprint*.48
                u = ease(t,-.28,.28)-ease(t,a.delay-.32,.38)
                p = mix(p,(-a.run+(a.run-.5)*ease(.48,0,1)+.26,.04,0),u)
            box(r,*p,.083,.062,.012,BLUE)
            box(r,*hands[1][0],.27,.33,.15,WOOD)
        else:
            DRAW[a.kind](r,a,hands)
        for p,(x,_) in zip(a.team,hands):
            if p.pose in ("call","film") and a.kind!="inspector":
                box(r,*x,.073,.15,.024,DARK)
    finally:
        r.rl_pop_matrix()


DRAW = dict(power=outage, chair=reservation, rug=fabrics, tree=pruning, board=table, music=band,
            pepper=roast, melon=fruit, drain=puddle, fish=angler, inspector=stall, cable=broadband)
