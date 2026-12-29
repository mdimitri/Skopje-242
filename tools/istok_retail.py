"""Retail arcades at Lisiče and Cevahir.

MARH's Lisiče drawings show a pavilion grid, a pair of courts and hipped
roofs. The Cevahir opening photographs show a slatted ceiling, curved planters
and an overhead glass strip. Leases and interior circulation are inferred.
"""
import math
import random
import numpy as np
import shapely as sh
from istok_public import (Site, load, Front, SLATE, IVORY, OAK, PANE, STEEL, LAMP,
                          STONE, RUBY, write_ultra_asset)
from ultra_biser import shop_kit
from ultra_tri import Arcade
from centar_ministries import walls
from istok_sky import mall

LIS, CEV = 284468236, 1289766262


class ArcadeShops(Site):
    def begin(self):
        self.k = k = shop_kit()
        k.plan.C, k.plan.CA, k.plan.SA, k.plan.to_world = tuple(self.start), *self.t, self.pt
        k.FLOORS = (*self.levels, self.levels[-1]+4.45, self.levels[-1]+9)
        k.CEILS = [y+4.1 for y in self.levels]
        self.goods = [k.Room(0) for y in self.levels]
        self.stores = [[] for y in self.levels]

    def store(self, x, d, a, n, width, depth, lv=0):
        k, i = self.k, len(self.shops)
        kind = ("books","clothes","shoes","market","phones","pharmacy","jewels","bakery","sport","flowers","cafe")[i%11]
        names = k.KINDS[kind][0]
        name = names[(i//11)%len(names)]
        row = lv,x,d,a,n,width,depth,kind,name
        y = self.levels[lv]
        f = Front(self,x,d,a,n,y)
        ring = [f.at(u,0,v)[::2] for u,v in [(0,0),(0,depth),(width,depth),(width,0)]]
        poly = sh.Polygon(ring)
        if not self.outline.buffer(-.32).contains(poly):
            return
        self.stores[lv].append(poly)
        for p,q in zip(ring,ring[1:]):
            self.barrier(p,q,y,4.1)
        k.store(self,row)
        k.furnish(self.goods[lv],row,random.Random(329+i))
        x,z,h,at,seats = k.stand(row,0)
        if kind in ("flowers","pharmacy","optics"):
            at = list(np.subtract(at,.68*(a[0]*self.t+a[1]*self.n)))
            h=math.atan2(at[1]-z,at[0]-x)
        self.shops.append(dict(x=x,z=z,y=y,h=h,at=at,seats=seats,kind=kind,name=name,seller=k.KINDS[kind][4]))
        if len(self.levels)>1:
            f.box(0,width,4.1,4.94,-.07,.06,IVORY)
            f.box(.1,width-.1,4.23,4.32,-.11,-.07,LAMP)

    def publish(self, name, desc):
        self.write(name,desc)
        for i,m in enumerate(self.goods):
            write_ultra_asset(m,f"osm_square_{self.key}_goods_{i}",m.cx,m.cz,self.q,freestanding=True,
                              elevation_mode="absolute",address="",district="Аеродром",status=desc,
                              night_attr="_FIXTURE_ID",extra={"inside":True})
        print(name,len(self.shops),"shops")

    def planter(self,x,d,y):
        f=Front(self,x,d,(1,0),(0,1),y)
        f.box(-.86,.86,0,.57,-.86,.86,STONE)
        f.box(-.9,.9,.57,.68,-.9,.9,IVORY)
        f.box(-.78,.78,.68,.71,-.78,.78,(73,55,43))
        for t in np.arange(0,6.27,.45):
            v=np.array([np.cos(t),np.sin(t)])
            n=np.array([-v[1],v[0]])
            top=1.38+.48*np.sin(t*7)
            self.pane([f.at(0,.7,0), f.at(*[v[0]*.5-.16*n[0],top,v[1]*.5-.16*n[1]]),
                       f.at(v[0],top+.28,v[1]), f.at(v[0]*.5+.16*n[0],top,v[1]*.5+.16*n[1])],
                      (56,113+int(25*np.sin(t)),66),(0,1,0))
        for u in (-.6,0,.6):
            self.barrier((x+u,d-.68),(x+u,d+.68),y,.7,.25)


def lisice(w, q):
    s=ArcadeShops(w,q,2,40,"lisice",6.4)
    s.begin()
    s.approach(4,5,False)
    s.lights=[[-36,3,-28,113],[28,3,36,113],[-29,3,29,12],[-29,42,29,74],[-29,104,29,113]]
    # Two outdoor market courts with independent rows of shop modules.
    for d in [3,65]:
        for side in (-1,1):
            for i in range(6):
                s.store(side*28,d+8*i,(0,1),(side,0),7.92,8)
            for x in [5,13,21]:
                for z,sign in [(d+9,-1),(d+39,1)]:
                    s.store(x*side,z,(side,0),(0,sign),7.92,7.88)
            for z in [d+15,d+32]:
                s.planter(16*side,z,s.y)
                for offset in [-1,1]:
                    x=16*side+offset*2.7
                    s.f.box(x-1,x+1,0,.4,z-.28,z+.28,STONE)
                    for a in [-.24,0,.24]:
                        s.f.box(x-1.08,x+1.08,.4,.47,z+a-.09,z+a+.09,OAK)
                    s.barrier((x-1,z),(x+1,z),s.y,.47)
        s.lane([(-24,d+12),(24,d+12),(24,d+36),(-24,d+36)])
    floor = s.outline-sh.union_all(s.stores[0])
    s.slab(floor,s.y,(181,174,157))
    # Separate hips and ventilated caps above each module, with brick side reveals.
    m=s.shell
    for i,poly in enumerate(s.stores[0]):
        x,z=poly.centroid.coords[0]
        y=s.y-s.base
        ring=list(poly.exterior.coords)[:-1]
        for j,(a,b) in enumerate(zip(ring,ring[1:]+ring[:1])):
            A,B=[s.loc(u,y+4.22,v) for u,v in (a,b)]
            m.face([A,B,s.loc(x,y+5.88,z)],(129,94,77) if i%3 else (143,105,86),(0,1,0))
            m.pipe(A,B,.105,.105,SLATE,n=6)
            if j<3:
                for v0,v1,c in [(0,.46,STONE),(.46,3.98,(161,105,76)),(3.98,4.22,IVORY)]:
                    pts=[s.loc(*[u,y+h,v]) for (u,v),h in [(a,v0),(b,v0),(b,v1),(a,v1)]]
                    nx,nz=s.t*((a[0]+b[0])/2-x)+s.n*((a[1]+b[1])/2-z)
                    m.face(pts,c,(nx,0,nz))
            else:
                side=np.subtract(a,b);side/=np.linalg.norm(side)
                front=np.subtract(np.mean([a,b],0),(x,z));front/=np.linalg.norm(front)
                f=Front(s,*b,side,front,s.y)
                f.box(0,7.92,3.97,4.17,0,1.95,IVORY)
                f.box(0,7.92,3.76,4.18,1.87,2.0,SLATE)
                f.box(3,5,3.9,3.96,.6,1.16,LAMP)
                f.box(.12,.29,0,3.97,1.46,1.63,IVORY)
                s.solid(*s.pt(*f.at(.2,0,1.55)[::2]),.11,s.y,s.y+3.98)
        m.pipe(s.loc(x,y+5.71,z),s.loc(x,y+6.06,z),.51,.51,IVORY,n=4)
        m.pipe(s.loc(x,y+6.06,z),s.loc(x,y+6.38,z),.68,.04,SLATE,n=4)
    # The OSM way is the market envelope. Its perimeter is open between pavilions.
    s.gates=[list(sh.Polygon(q).buffer(1.3).exterior.coords)[:-1]]
    s.publish("osm_284468236_Lisice","Pavilion market")


def cevahir(w,q):
    s=ArcadeShops(w,q,4,3.8,"cevahir",18.6)
    mall(s.shell,q,door=s.u)
    s.approach(4,5,False)
    s.lining()
    s.n=np.subtract(q[13],q[0])
    s.n/=np.linalg.norm(s.n)
    s.t=np.array([s.n[1],-s.n[0]])
    s.outline=sh.Polygon(np.subtract(q,s.start)@np.column_stack([s.t,s.n]))
    s.levels=[s.y,s.y+5.4]
    s.ceilings=[h+4.93 for h in s.levels]
    s.begin()
    for k in range(2):
        for i in range(15):
            s.store(-17,4+8*i,(0,1),(-1,0),7.92,8,k)
        for i in range(11):
            s.store(3,17+8*i,(0,1),(1,0),7.92,8,k)
        s.lane([(-11.5,17),(-2,17),(-2,99),(-11.5,99)],k)
    court=sh.box(-10,36,-4,68)
    wells=[sh.box(-15.9,d,-13.1,d+12) for d in (20,76)]
    gaps=sh.union_all([court,*wells])
    s.rooms=[s.loops(s.outline),s.loops(s.outline-gaps)]
    s.voids=[[s.loops(p)[0] for p in (court,*wells)]]
    s.lights=[[-29,0,3,140],[3,12,17,92],[3,92,9,119],[-29,-11,-16,0],[17,25,24,49]]
    for k,y in enumerate(s.levels):
        areas=sh.union_all(s.stores[k])
        s.slab((s.outline-areas) if not k else (s.outline-areas-gaps),y,(201,194,182))
        s.slab((s.outline-areas)-(court if k else gaps),y+4.93,SLATE,-1)
        f=Front(s,0,0,(1,0),(0,1),y)
        for d in range(4,121,4):
            for x in [-12,-7,-2]:
                if not s.outline.contains(sh.Point(x,d)) or (x==-7 and 36<=d<=68):
                    continue
                f.box(x-.88,x+.88,4.78,4.91,d-.19,d+.19,LAMP)
            if d%12==0:
                for x in [-16,2]:
                    if not s.outline.contains(sh.Point(x,d)):
                        continue
                    s.pipe(s.loc(x,y,d),s.loc(x,y+4.93,d),.42,.42,OAK,n=16)
                    s.solid(*s.pt(x,d),.42,y,y+4.92)
        for d in (14,72,101):
            s.planter(-7,d,y)
        for x in np.arange(-9.8,-4.1,.35):
            for a,b in [(6,36),(68,106)]:
                f.box(x,x+.12,4.69,4.89,a,b,(42,40,36))
    for a,b in zip(court.exterior.coords,court.exterior.coords[1:]):
        s.banister(a,b,s.levels[1])
    s.steps=Arcade(q)
    s.steps.t,s.steps.n,s.steps.start=s.t,s.n,s.start
    f=Front(s.steps,0,0,(1,0),(0,1),s.y)
    for d in (20,76):
        for i in range(30):
            h=(i+1)*.18
            f.box(-15.9,-13.1,h-.19,h,d+.4*i,d+.4*(i+1),STONE)
            s.treads.append([*s.pt(-14.5,d+.4*i+.2),*s.n,.2001,1.4,s.y+h])
        for x in [-15.84,-13.16]:
            s.banister((x,d),(x,d+12),s.y,s.y+5.4)
            s.banister((x,d),(x,d+12),s.y+5.4)
        s.banister((-15.9,d),(-13.1,d),s.y+5.4)
        s.barrier((-15.9,d+12),(-13.1,d+12),s.y,5.1)
    # Daylit overhead grid, with deep fascias around the upper gallery.
    f=s.f
    for d in range(36,68,2):
        f.box(-10,-4,10.06,10.19,d,d+2,(166,202,220))
        f.box(-10,-4,9.98,10.06,d,d+.1,STEEL)
    for x in [-10,-8,-6,-4]:
        f.box(x-.08,x+.08,9.9,10.06,36,68,IVORY)
    s.publish("osm_1289766262_Sky","Cevahir gallery")


if __name__=="__main__":
    w,rings=load([LIS,CEV])
    lisice(w,rings[LIS])
    cevahir(w,rings[CEV])
