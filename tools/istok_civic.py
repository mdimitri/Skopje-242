"""Lisiče public facilities and three commercial sites. Footprints and specific uses from OSM.
School portal from the school's gallery. Public circulation, furniture, stock,
unobserved elevations and restricted wings are approximations, not floor plans.
"""
import numpy as np
import shapely as sh
from istok_public import Site, Front, load, LAMP, IVORY, OAK, PANE, STEEL, STONE, SLATE, RUBY, BLUE

SCHOOL, CLINIC, GYM = 879448314, 664612599, 284663557
MARKET, TECH, BAKERY = 179747895, 37977769, 285071260
NAVY = (44,62,81)
BRICK = (155,76,51)
TEAL = (46,122,125)


def room(s, height, floor, ceiling=IVORY):
    s.ceilings = [s.y+height]
    s.slab(s.outline, s.y, floor)
    s.slab(s.outline, s.y+height, ceiling, -1)
    xmin,zmin,xmax,zmax=s.outline.bounds
    for x in np.arange(xmin+2,xmax,4.6):
        for d in np.arange(zmin+2,zmax,4.4):
            if s.outline.buffer(-1.3).contains(sh.Point(x,d)):
                s.f.box(x-1.11,x+1.11,height-.09,height-.02,d-.16,d+.16,LAMP)


def path(s,x,d,u,v,h=3.12,color=IVORY):
    s.f.box(x,u,0,h,d,v,color,"b")
    s.barrier((x,d),(u,v),s.y,h,.14)


def bench(s,x,d,n=4):
    f=s.f
    for i in range(n):
        a=x+i*.65
        f.box(a-.3,a+.3,.43,.52,d-.31,d+.28,OAK)
        f.box(a-.3,a+.3,.52,1.02,d+.23,d+.31,OAK)
        for t in [-.24,.24]:
            f.box(a+t-.03,a+t+.03,0,.43,d-.21,d+.23,SLATE)
        s.solid(*s.pt(a,d),.3,s.y,s.y+1.02)


def reception(s,x,d,label,paint,kind=None):
    f=s.f
    f.box(x-2,x+2,0,1.04,d,d+.76,paint)
    f.box(x-2.08,x+2.08,1.04,1.12,d-.05,d+.81,STONE)
    f.words(label,x,.59,.27,d-.025,LAMP,3.54)
    s.barrier((x-2,d+.3),(x+2,d+.3),s.y,1.18,.32)
    for i in [-1.4,1.4]:
        f.box(x+i-.26,x+i+.26,1.12,1.54,d+.43,d+.59,SLATE)
        f.sheet(x+i-.22,x+i+.22,1.16,1.48,d+.42,PANE)
    if kind:
        a,b=s.pt(x,d+1.53)
        s.shops.append(dict(name=label,x=a,z=b,y=s.y,h=float(np.arctan2(-s.n[1],-s.n[0])),
                            seller=46 if kind=="pharmacy" else 59,at=s.pt(x,d-1.1),kind=kind,seats=[]))


def school(w,q):
    s=Site(w,q,77,18,"dimitar",7.36)
    s.facade(2,IVORY,STEEL)
    s.approach(5,7,False)
    room(s,3.29,(201,197,173))
    f=s.f
    for x in (-5.85,5.85):
        f.box(x-.28,x+.28,-.35,8.48,-1.69,.06,BRICK)
        s.solid(*s.pt(x,-1),.3,s.y,s.y+8.48)
    f.box(-6.13,6.13,7.2,8.53,-1.7,.1,SLATE)
    f.box(-5.57,5.57,3.39,3.61,-2.16,-.02,STEEL)
    f.words("ДИМИТАР МАКЕДОНСКИ",0,7.86,.51,-1.74,IVORY,10.9)
    for i in range(7):
        x=-14+i*5
        for a,b in [(x,x+1.45),(x+2.87,x+5)]:
            path(s,a,8,b,8.16,3.28)
        f.box(x+1.45,x+2.87,2.4,3.28,8,8.16,OAK)
        for u in (x+1.45,x+2.87):
            f.box(u-.08,u+.08,0,2.5,7.94,8.18,OAK)
        if i:
            path(s,x,8,x+.13,17,3.28)
        f.box(x+.46,x+4.49,1.13,2.48,16.26,16.39,(39,82,72))
        for d in [11,13,15]:
            for u in [x+1.1,x+3.84]:
                f.box(u-.57,u+.57,.71,.79,d-.3,d+.3,OAK)
                for t in [-.52,.52]:
                    f.box(u+t-.025,u+t+.025,0,.71,d-.24,d+.24,STEEL)
                s.barrier((u-.52,d),(u+.52,d),s.y,.79,.22)
    bench(s,-10,2,6)
    bench(s,6,2,6)
    s.lane([(-11,3.4),(14,3.4),(14,6),(-11,6)])
    s.write("osm_879448314_Dimitar","School entrance and teaching wing")


def clinic(w,q):
    s=Site(w,q,0,17,"clinic",4.35)
    s.facade(1,IVORY,TEAL)
    s.approach()
    room(s,3.31,(186,205,202))
    f=s.f
    f.words("АМБУЛАНТА",0,3.99,.44,-.38,TEAL,7)
    for a,b,h,g in [(-.58,.58,2.82,3.24),(-.21,.21,2.45,3.62)]:
        f.box(6+a,6+b,h,g,-.32,-.24,RUBY)
    reception(s,0,11,"ПРИЕМ",TEAL)
    for side in (-1,1):
        for d in (4,8,12,16,20):
            x=side*12
            path(s,x,d,x+.14,d+2.4,3.31)
            f.box(x-.01,x+.16,2.35,3.3,d+2.4,d+4,TEAL)
        for d in [3,6,9]:
            bench(s,side*7-1,d)
    s.lane([(-4,2),(4,2),(4,8),(-4,8)])
    s.write("osm_664612599_Clinic","Health centre")


def gym(w,q):
    s=Site(w,q,13,12,"school_gym",8.6)
    s.facade(2,(191,198,200),NAVY,False)
    s.approach(3,4)
    room(s,8.2,(208,158,105))
    for x in np.arange(-25,15,4):
        s.pipe3((x,5.4,7.69),(x,14.4,7.69),.09,STEEL)
    for z in [6,14]:
        s.line((-24,z),(12,z),.09,IVORY)
    for x in [-24,-6,12]:
        s.line((x,6),(x,14),.09,IVORY)
    for x in [-24,12]:
        side=-1 if x>0 else 1
        s.f.box(x-.06,x+.06,2.92,4.15,9.12,10.88,IVORY)
        s.pipe3((x,10,.01),(x,10,3.9),.088,NAVY)
        s.solid(*s.pt(x,10),.12,s.y,s.y+3.9)
        def hoop(k):
            a=k*np.pi/8
            return x+side*.37+.24*np.cos(a),10+.24*np.sin(a),3.05
        for i in range(16):
            s.pipe3(hoop(i),hoop(i+1),.025,RUBY)
            if not i%2:
                p=hoop(i)
                s.pipe3(p,(*p[:2],2.65),.012,IVORY,4)
    s.lane([(-17,7.5),(7,7.5),(7,12.5),(-17,12.5)])
    s.write("osm_284663557_SchoolGym","School gym")


def retail(w,q,key,edge,u,width,depth,paint,kind,sign,name):
    s=Site(w,q,edge,u,key,6.6)
    s.facade(1,(188,188,183),paint,False)
    s.approach(4,6)
    room(s,5.4,(186,182,173),SLATE if key=="tech" else IVORY)
    s.f.box(-6,6,4.05,5.66,-.42,-.19,paint)
    s.f.words(sign,0,4.79,.65,-.48,IVORY,10)
    reception(s,0,depth-2,sign,paint,kind)
    f=s.f
    rng=np.random.default_rng(edge+32)
    for x in np.arange(-width,width,4.25):
        if abs(x)<4.4:
            continue
        for d in np.arange(4,max(5,depth-6),5):
            f.box(x-.35,x+.35,0,1.9,d,d+3.94,SLATE)
            s.barrier((x,d),(x,d+3.94),s.y,2,.52)
            for h in (.28,.84,1.4):
                f.box(x-.59,x+.59,h,h+.06,d,d+3.94,STEEL)
                for j in range(6):
                    z=d+j*.65+.04
                    col=tuple(rng.integers(61,205,3))
                    if key=="tech":
                        col=(42,56+j*6,72+j*8)
                    elif key=="bread":
                        col=(182,104+j*7,53)
                    f.box(x-.52,x+.52,h+.06,h+.45,z,z+.56,col,'b')
        for d in (2,depth):
            f.box(x-.65,x+.65,3.08,3.68,d,d+.09,paint)
            f.words(str(int((x+width)/4)+1),x,3.23,.29,d-.03,IVORY,1)
    if key=="bread":
        path(s,-17.2,11.5,29.8,11.65,5.4)
    s.lane([(-2,2),(2,2),(2,depth-5),(-2,depth-5)])
    s.write(name,"Commercial hall")


if __name__=="__main__":
    w,r=load([SCHOOL,CLINIC,GYM,MARKET,TECH,BAKERY])
    school(w,r[SCHOOL])
    clinic(w,r[CLINIC])
    gym(w,r[GYM])
    retail(w,r[MARKET],"market56",1,34,27,30,RUBY,"market","МАРКЕТ","osm_179747895_Market56")
    retail(w,r[TECH],"tech",5,27,19,21,NAVY,"phones","ТЕХНИКА","osm_37977769_Tech")
    retail(w,r[BAKERY],"bread",0,18,14,10,BRICK,"bakery","ПЕКАРА","osm_285071260_Bread")
