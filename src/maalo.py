"""Outdoor neighbourhood encounters. One prepared pavement and one bus stop at a time."""
import math
import random

import actors
import vehicles
from maalo_lines import DIALOGUE, STORIES, KIN, NAMES, CATCH, SPLASH
from neighbourhood import Scene, VAN, person, say, site, wall
from pajak import clear, empty, near
from pajakrig import ease, offset
from streetreactions import blocked

HALF = math.pi/2
DURATION = dict(chair=36, power=43, rug=34, melon=36, music=49, fish=48, board=46,
                tree=44, pepper=45, drain=33, cable=42, inspector=38)
VANS = {"tree","melon","power","cable"}
PENSION = vehicles.PED_IDS.index("Penzioner")
WORKER = vehicles.PED_IDS.index("Rabotnik")
CIVIL = (0,1,3,7,13,16,58,74)
# Contacts are recurring neighbours, not volatile Ped ids.
def contacts(i):
    return ((i+1)%len(NAMES),(i-1)%len(NAMES),(i+9)%len(NAMES))


class Grapevine:
    def __init__(self):
        self.knows = {}
        self.meetings = {}
        self.timer = 8.

    def save(self):
        return [[i,self.meetings.get(i,0),*self.knows.get(i,("",0,i))] for i in range(len(NAMES))]

    def load(self,rows):
        self.knows.clear()
        self.meetings.clear()
        if not isinstance(rows,list):
            return
        for row in rows[:len(NAMES)]:
            if not isinstance(row,list) or len(row)!=5:
                continue
            i,n,key,step,source = row
            if (not all(type(v) is int for v in (i,n,step,source)) or not isinstance(key,str)
                    or not 0<=i<len(NAMES) or not 0<=source<len(NAMES) or not 0<=step<3):
                continue
            self.meetings[i] = max(0,n)
            if key in STORIES:
                self.knows[i] = key,step,source

    def witness(self,key,i):
        self.knows[i] = key,0,i

    def pass_on(self,i,j):
        key,step,source = self.knows[i]
        self.knows[j] = key,min(step+1,2),i
        self.meetings[j] = self.meetings.get(j,0)+1
        return f"{NAMES[source]} вели, {STORIES[key][step]}!" if source!=i else f"Видов со свои очи, {STORIES[key][0]}!"

    def update(self,sim,dt,rng):
        self.timer -= dt
        if self.timer>0 or not self.knows:
            return
        self.timer = 3.
        # A nearby pair can be the next link in the story, even in a different district.
        people = [p for p in walkers(sim,sim.focus(),23) if not hasattr(p,"local_id")]
        for a in people:
            b = next((p for p in people if p is not a and .85<near(p,(a.x,a.y))<3.8),None)
            if b is None:
                continue
            choices = [(i,j) for i in self.knows for j in contacts(i)
                       if self.knows.get(j,("",))[0]!=self.knows[i][0]]
            if not choices:
                return
            i,j = rng.choice(choices)
            for p,q in ((a,b),(b,a)):
                sim.reactions.borrow(p,"gossip",(q.x,q.y),6.2)
            line = self.pass_on(i,j)
            say(sim,a,line)
            sim.reactions.say(sim,b,f"И {NAMES[j]} ми кажа, {KIN[(i+j)%len(KIN)]}. Ама ова?!",3.)
            self.timer = rng.uniform(27,52)
            return


def walkers(sim,pos,r):
    for p in sim.peds.list:
        if (p.mode=="walk" and not p.remote and p.arch not in vehicles.RIDERS and
                0<=p.arch<len(vehicles.PED_IDS) and vehicles.PED_IDS[p.arch] not in vehicles.CHILDREN
                and getattr(p,"react_after",0.)<=sim.reactions.now and near(p,pos)<r):
            yield p


def free(w,q):
    return w.pedestrian_ground(*q[:2]) and clear(w,q,.32) and not blocked(w,*q[:2])


def visible(sim,x,y):
    fwd = getattr(sim,"cam_fwd",None)
    if fwd:
        fx,fy = sim.focus()[:2]
        return (x-fx)*fwd[0]+(y-fy)*fwd[1]>-8.
    return actors.on_camera(sim,x,y)


def pitch(sim,kind,loc):
    """Output pavement centre and heading. Reject crossings and the wrong side of a wall."""
    start,h,curb = loc[:3]
    w = sim.w
    centre = offset(start,h,0,curb+1.94)
    x,y = centre[:2]
    base = x,y,w.ground_y(x,y)
    target = None
    if kind=="cable":
        face = wall(w,base,12,h-HALF)
        if not face:
            return
        target = face[0]
        if not all(free(w,tuple(a+(b-a)*u/10 for a,b in zip(base,target))) for u in range(1,10)):
            return
    if kind=="tree":
        target = next(((a,b,w.ground_y(a,b)) for a,b,*_ in w.points_near(x,y,5)
                       if 1.7<math.hypot(a-x,b-y)<4.4 and (a,b) not in w.tree_state and w.has_tree(a,b)),None)
        if not target:
            return
    if kind=="drain":
        target = offset(start,h,0,curb-.35)
        target = *target[:2],w.ground_y(*target[:2])
    for i in range(-3,4):
        for z in (-1.25,0,1.25):
            q = offset(base,h,i,z)
            if not free(w,q) or abs(w.ground_y(*q[:2])-base[2])>.25:
                return
    if not empty(sim,base,h,3.2,1.46):
        return
    if kind=="power" and not any(abs(a-x)<54 and math.hypot(a-x,b-y)<54 for a,b,*_ in w.lamps):
        return
    return base,h,target


def bank(w,x,y,h):
    """Look from water toward land, then face back across the water."""
    wet = lambda a,b: w.surface(a,b)==1 and w.wet(a,b,w.ground_y(a,b))
    if not wet(x,y):
        return
    for i in range(1,17):
        a,b = x+math.cos(h)*i,y+math.sin(h)*i
        if wet(a,b):
            continue
        base = offset((a,b,0),h,1.8,0)
        base = *base[:2],w.ground_y(*base[:2])
        if all(free(w,offset(base,h,j,k)) for j in (-.7,0,.7) for k in (-1.55,0,1.55)):
            return base,h+math.pi,(x,y,w.th(x,y))
        return


class Act(Scene):
    """Use the same locked bodies and pedestrian ownership as neighbourhood services."""
    def __init__(self,life,sim,kind,spot,loc=None,bus=None):
        self.life,self.sim,self.kind = life,sim,kind
        self.start,self.h,self.target = spot
        self.bus = bus
        if bus:
            self.run,self.sprint,self.bus = bus
        self.rng = rng = life.rng
        self.t,self.previous = 0.,-1.
        self.waiting = 0.
        self.variant = rng.randrange(12)
        self.sign = rng.choice((-1,1))
        self.tempo = rng.uniform(.91,1.08)
        self.duration = DURATION.get(kind,17)
        if kind=="inspector" and self.variant%3==1:
            self.duration = 46.
        self.team,self.fleet,self.cones = [],[],[]
        self.ready = False
        self.distance,self.speed = 0.,0.
        self.splashes,self.fruit = [],[]
        self.splash_cd = self.horn_cd = 0.
        self.depth = rng.uniform(.44,.8)
        self.hits = set()
        self.guests = []
        self.dropped = kind=="bus" and self.variant%3==0
        self.delay = self.rng.uniform(1.,2.) if self.dropped else 0.
        self.table = rng.choice(("табла","шах"))
        self.local = rng.randrange(len(NAMES))
        self.partner = rng.choice(contacts(self.local))
        self.cast = rng.choice((0,0,1,2,3))
        self.breeze = rng.uniform(.84,1.3)
        self.roll = rng.uniform(.68,1.24)
        self.beat = rng.choice((.62,.73,.85))
        self.events = []
        for t,idx in ((1,rng.randrange(2)),(self.duration*.32,rng.randrange(2,5)),(self.duration*.74,rng.randrange(5,7))):
            a,b = DIALOGUE[kind][idx]
            self.events.extend(((t,0,a),(t+2.55,1,b)))
        if kind=="board":
            self.events.append((24,2,rng.choice(("Шах е, кај тргна со кралот?","Коњот оди на Г, Гоце!")) if self.table=="шах"
                                else rng.choice(("Дупли шески, сега те стигнав!","Треси ги коцките, не масата!"))))
        if kind=="fish":
            self.events.append((29,0,CATCH[self.cast]))
        if kind in VANS or kind=="chair":
            road,self.h,self.curb,_,self.ei,self.d,self.s,self.lane = loc
            self.road = road
            self.start = road
            self.vehicle(rng.choice((0,1,4)) if kind=="chair" else VAN,-4. if kind=="chair" else 4.65)
            self.start = spot[0]
            if kind in VANS and getattr(sim,"crews",None):
                for i,z in ((.7,0),(1.6,-.93),(2.4,-1.15)):
                    q = offset(road,self.h,i,z)
                    cone = actors.Body(*q[:2],self.h,vehicles.CONE,0)
                    sim.crews.cone_bodies.append(cone)
                    self.cones.append(cone)
        roles = [rng.choice(CIVIL),rng.choice(CIVIL),rng.choice(CIVIL)]
        if kind in ("tree","cable","power","drain"):
            roles[:2] = [WORKER,27]
        if kind=="board":
            roles[:2] = [PENSION,PENSION]
        if kind=="inspector":
            roles[1] = vehicles.PED_IDS.index("Komunalec")
            self.routes = sorted((at,span,j) for j in range(4) for at,span in self.crate_times(j))
        if kind=="bus":
            roles.pop()
        for i,k in enumerate(roles):
            p = person(rng,k)
            if i==2:
                p.local_id = self.local
                p.arch = (0,7,16,58)[self.local%4]
                p.skin,p.shirt = self.local%4,self.local%3
            self.team.append(p)
            sim.peds.list.append(p)
        if len(roles)>2:
            friends = life.news
            index = getattr(getattr(sim,"npc_life",None),"index",None)
            if index:
                hood = index.hood_at(*self.start[:2])
                if hood:
                    self.events.append((self.duration*.19,2,rng.choice((
                        f"Само во {hood} можеш ова да го видиш!",
                        f"Еј, {NAMES[self.partner]}! Дојди во {hood}, има што да видиш!",
                        f"Денес цело Скопје во {hood} се собра!"))))
            if self.local in friends.knows:
                key,step,source = friends.knows[self.local]
                self.events.append((self.duration*.58,2,f"Пред ова {STORIES[key][step]}. Кажи му на {NAMES[self.partner]}!"))
            elif friends.meetings.get(self.local):
                self.events.append((self.duration*.58,0,f"Еј, {NAMES[self.local]} пак е тука! Ај на кафе!"))
            friends.meetings[self.local] = friends.meetings.get(self.local,0)+1
        self.events.sort()
        self.animate()

    def sound(self,name,vol=.48):
        self.sim.ev("gsfx",name=name,x=self.start[0],y=self.start[1],vol=vol)

    def crossed(self,t):
        return self.previous<t<=self.t

    def pose(self,i,x,z,angle,clip,rate=.54,phase=0.):
        self.place(i,self.at(x,z),self.h+angle,clip,(self.t*rate+phase)%1)

    def walk(self,i,a,b,start,seconds,before,after,face,carrying=False):
        u = ease(self.t,start,seconds)
        moving = 0<u<1
        direction = math.atan2(b[1]-a[1],b[0]-a[0])
        clip = ("carry" if carrying else None) if moving else before if u==0 else after
        self.pose(i,a[0]+u*(b[0]-a[0]),a[1]+u*(b[1]-a[1]),direction if moving else face,clip,1.5 if moving else .59)

    def animate(self):
        t,k = self.t,self.kind
        if k!="bus":
            self.walk(2,(-2.9,1.1),(-1.57,.96),5+self.variant*.4,2,"stand","gossip",-.5)
        if k=="chair":
            self.walk(0,(2.6,.6),(1.,-.6),14,2.1,"call","argue",math.pi)
            z = -self.curb-1.94
            if t<9:
                self.walk(1,(-1.,z+.2),(-1.,-.6),5,3,"reach","stand",0,True)
            else:
                self.walk(1,(-1.,-.6),(-1.,z+1.3),21,3,"argue","throw",-HALF,True)
            b = self.fleet[0][0]
            if t>9:
                u = ease(t,9,4.6)
                q = offset(self.road,self.h,-4+4*u,0)
                if empty(self.sim,q,self.h,vehicles.HALF_L[b.kind],1.05,[b]):
                    b.x,b.y = q[:2]
                    b.az = self.sim.w.ground_y(b.x,b.y)
                    self.distance = 4*u
        elif k=="rug":
            self.pose(0,0,-.8,HALF,"beat" if t<17 else "nose",1.14)
            self.walk(1,(2.55,1.),(1.33,-.87),17,2,"stand","reach",math.pi)
        elif k=="melon":
            self.walk(0,(1.6,.2),(.63,.25),4,2,"carry","pour" if t<11 else "argue",math.pi,True)
            self.walk(1,(-1.6,-.55),(-2.82,-.7),12,1.5,"gossip","reach",0)
        elif k=="power":
            self.walk(0,(2.8,-1.),(.62,.42),4,3,"call","wrench" if t<31 else "stand",math.pi)
            self.walk(1,(2.2,-1.),(-.58,.35),1,2.8,"stand","valve" if t<30 else "clear",0)
            self.sim.w.maalo_outage = (*self.start[:2],int(t*4) if t<3 or t>=29 else 12) if t<36 else None
        elif k=="tree":
            self.rise = ease(t,4,6)-ease(t,25,6)
            a,b,y = self.target
            x,z,g = self.at(.1,0)
            self.place(0,(x,z),math.atan2(b-z,a-x),"saw" if 10<t<24 else "stand",t*1.3%1)
            self.team[0].platform = .22+self.rise*2.35
            feed = (t-24)%3.6
            if 24<t<34.8:
                v = ease(feed,.8,1.5)-ease(feed,2.7,.9)
                self.pose(1,.95+.52*v,-.84+.23*v,HALF*(1-v),"reach" if feed<.8 else "carry",1.3)
            else:
                self.walk(1,(1.32,-.87),(.95,-.84),22,1.5,"flag","operate" if t>24 else "stand",HALF)
        elif k=="pepper":
            self.pose(0,-.58,0,0,"turn" if t<32 else "pour",.62)
            self.walk(1,(2.6,.2),(.73,0),14,2.5,"nose","reach" if t>31 else "gossip",math.pi)
        elif k=="music":
            self.pose(0,-.73,.1,-HALF,"strum",1/self.beat)
            self.walk(1,(2.72,.34),(.78,.1),6,2.5,"stand","squeeze",-HALF)
            if t>12:
                self.pose(2,-1.7+.53*math.sin(t*2),-.79,HALF,"oro",1/self.beat)
        elif k=="fish":
            self.pose(0,0,0,0,"cast" if t<5 or 21<t<29 else "reel",.25 if t<5 else .7)
            self.walk(1,(-.57,-1.48),(-.25,-.82),17,1.7,"stand","film",.57)
            self.pose(2,-.53,1.44,-HALF,"gossip")
        elif k=="board":
            for i in (0,1):
                self.pose(i,1.36*i-.68,0,i*math.pi,"token",.125,.5*i)
        elif k=="inspector":
            self.merchant()
            if t<30:
                self.walk(1,(2.84,-.9),(1.36,-.46),11,2.7,"stand","measure" if t<25 else "film",math.pi)
            else:
                self.walk(1,(1.36,-.46),(2.84,-.93),30,2.2,"film","call",0)
        elif k=="drain":
            self.walk(0,(2.6,-.9),(0,-1.24),12,2.7,"stand","dig" if t<25 else "stand",-HALF)
            self.pose(1,1.5,.4,-2,"flag")
        elif k=="cable":
            a,b,y = self.target
            u = ease(t,3,7)-ease(t,32,7)
            x,z,g = self.start
            climb = ease(t,10,3)-ease(t,29,3)
            reach = u*(.8+.2*climb*1.72/3.26)
            pose = "saw" if 13<t<29 else "climb" if climb else "carry"
            self.place(0,(x+(a-x)*reach,z+(b-z)*reach),math.atan2(b-z,a-x),pose,t%1)
            self.team[0].platform = 1.72*climb
            self.pose(1,.82,-.34,math.pi,"turn")
        elif k=="bus":
            start = .55+self.sprint*.48
            pause = min(self.delay,max(0.,t-start))
            self.walk(0,(-self.run,0),(-.5,0),.55+pause,self.sprint,"flag","flag" if t<8 else "call",HALF)
            p = self.team[0]
            p.traffic_run = .55<t<.55+self.sprint+self.delay
            if 0<pause<self.delay:
                p.pose,p.phase = "reach",pause/self.delay
                p.traffic_run = False
            self.pose(1,.58,.12,math.pi,"gossip" if t<6 else "argue")

    def merchant(self):
        x,z,last = -.91,1.19,0.
        for at,span,j in self.routes:
            if self.t<at:
                tx,_,tz = self.display_crate(j)
                u = ease(self.t,max(last,at-1.42),min(at-last,1.42))
                self.pose(0,x+(tx+.49-x)*u,z+(tz-z)*u,
                          math.atan2(tz-z,tx+.49-x) if u else 0,None if u else "argue")
                return
            x,y,z = self.display_crate(j)
            x += .49
            if self.t<at+span:
                self.pose(0,x,z,math.pi,"carry" if y>.17 else "reach",1.7)
                return
            last = at+span
        self.pose(0,x,z,0,"call")

    def crate_times(self,j):
        periods = [(j*3.,1.58),(18+(3-j)*3.2,1.73)]
        if self.variant%3==1:
            periods.append((33+j*3.,1.58))
        return periods

    def display_crate(self,j):
        u = sum((-1)**i*ease(self.t,at,span) for i,(at,span) in enumerate(self.crate_times(j)))
        return (-1.4+j*.65)*(1-u)-.47*u,.72*math.sin(math.pi*u),1.19-(.19+j*.68)*u

    def avoid(self,p):
        if near(p,self.start)>5 or abs(p.az-self.start[2])>1.5:
            return
        # Walkers pass either end of long obstacles, with no rectangular wall
        # around the whole encounter. Dimensions follow the individual props.
        shapes = {"board":[(0,0,.42,.49),(-.68,0,.21,.21),(.68,0,.21,.21)],
                  "tree":[(.1,0,.52,.45),(2.12,-.84,.39,.36)],
                  "power":[(0,.52,.39,.23)],"rug":[(0,0,1.1,.07)],
                  "melon":[(0,.84,1.,.23),(-.39,.16,.24,.21)],
                  "pepper":[(0,0,.34,.37),(.91,1.1,.32,.23)],"cable":[(0,0,.31,.36)]}
        boxes = shapes.get(self.kind,[])
        if self.kind=="inspector":
            boxes = [(x,z,.32,.23) for x,_,z in map(self.display_crate,range(4))]
        c,s = math.cos(self.h),math.sin(self.h)
        old = p.x,p.y
        for x,z,w,d in boxes:
            a,b,_ = offset(self.start,self.h,x,z)
            dx,dy = p.x-a,p.y-b
            u,v = dx*c+dy*s,dy*c-dx*s
            wu,wv = w+.28-abs(u),d+.28-abs(v)
            if min(wu,wv)<=0:
                continue
            if wu<wv:
                p.x += math.copysign(wu,u)*c
                p.y += math.copysign(wu,u)*s
            else:
                p.x -= math.copysign(wv,v)*s
                p.y += math.copysign(wv,v)*c
        if old!=(p.x,p.y):
            p.push_out(self.sim.w)

    def react(self,role,radius=7,n=1):
        for p in walkers(self.sim,self.start,radius):
            if near(p,self.start)<1.9 or not self.sim.w.pedestrian_ground(p.x,p.y):
                continue
            self.sim.reactions.borrow(p,role,self.start,6.8)
            self.guests.append(p)
            if role in ("oro","nose","gossip"):
                p.phase = 0.
            n -= 1
            if not n:
                break

    def runoff(self,dt):
        sim = self.sim
        self.depth = min(1.,self.depth+dt*(.036 if getattr(sim.peds,"raining",False) else -.011)) if self.t<21 else max(0.,self.depth-dt*.17)
        self.splashes = [s for s in self.splashes if self.t-s[0]<.95]
        if self.depth<.08 or self.t<self.splash_cd:
            return
        for c in (*sim.bodies,*sim.traffic.cars):
            speed = abs(c.speed if hasattr(c,"speed") else c.v)
            if speed<3 or near(c,self.target)>2.7:
                continue
            side = abs(math.sin(self.h)*(c.x-self.target[0])-math.cos(self.h)*(c.y-self.target[1]))
            if side>vehicles.DIMS[c.kind][1]*.5+.89*self.depth:
                continue
            force = min(4.,speed*.23+.45)*math.sqrt(self.depth)
            self.depth *= .79
            self.splashes.append((self.t,force,1 if math.cos(c.h-self.h)>0 else -1))
            self.sound("splash",.65)
            self.splash_cd = self.t+.72
            for p in walkers(sim,self.target,force+1.):
                sim.reactions.borrow(p,"shower",self.target,4.)
                say(sim,p,self.rng.choice(SPLASH))
            break

    def spill(self,dt):
        for i in range(3+self.variant%4):
            if self.crossed(10+i*.42):
                self.fruit.append([.12,-.11,.88,-self.rng.uniform(.8,2.1)*self.roll,
                                   self.rng.uniform(-.48,.33),.23,0.,False])
        for f in self.fruit:
            x,z,y,v,w,vy,spin,split = f
            if split:
                continue
            pos = self.at(x,z)
            ground = pos[2]
            vy -= 9.81*dt
            y += vy*dt
            if y<.15:
                if vy< -3 and (self.variant%3==0 or f is self.fruit[0]):
                    f[7],f[2] = True,.07
                    self.sound("splash",.24)
                    self.react("checksole",5)
                    continue
                y,vy = .15,-.34*vy
            if y<=.17:
                for axis in (0,1):
                    delta = (self.at(x+.16*(1-axis),z+.16*axis)[2]-ground)/.16
                    acceleration = min(2.,max(-2.,-6*delta))
                    if axis:
                        w += acceleration*dt
                    else:
                        v += acceleration*dt
                v,w = v*.58**dt,w*.58**dt
            dest = self.at(x+v*dt,z+w*dt)
            if (abs(x)>5 or not clear(self.sim.w,dest,.14) or abs(dest[2]-ground)>.18
                    or not empty(self.sim,dest,self.h,.16,.16)):
                v,w = -.28*v,-.28*w
            else:
                x,z = x+v*dt,z+w*dt
            for p in self.team+list(walkers(self.sim,pos,.46)):
                if near(p,pos)<.39 and p not in self.hits:
                    self.hits.add(p)
                    v,w = -.51*v,.29
                    if p not in self.team:
                        self.sim.reactions.borrow(p,"slip",pos,4.)
            f[:7] = x,z,y,v,w,vy,spin+v*dt/.15

    def end(self,drive=False):
        if self.kind=="power":
            self.sim.w.maalo_outage = None
        for p in self.team:
            p.platform = 0.
            if drive and p.mode=="svc" and p in self.sim.peds.list:
                p.pose = None
                p.traffic_run = False
                if self.sim.peds.adopt(p):
                    p.react_after = self.sim.reactions.now+10.
        super().end(drive)

    def update(self,dt):
        sim,k = self.sim,self.kind
        self.previous,self.t = self.t,self.t+dt*self.tempo
        if (math.dist(self.start[:2],sim.focus()[:2])>155 or
            any(b.health<=0 or b.player_car or b not in sim.bodies for b,_ in self.fleet)
            or any(p.mode!="svc" or p not in sim.peds.list for p in self.team)
            or (k=="tree" and sim.w.tree_state.get(self.target[:2],(0,))[0]==2)):
            self.end()
            return True
        if self.t>=self.duration:
            if k=="bus" or not getattr(sim,"view_rect",None) or not visible(sim,*self.start[:2]):
                self.end(True)
                return True
            # Do not pop the props out of existence while the player is watching.
            for i,p in enumerate(self.team):
                p.pose = "gossip" if i==2 else "stand"
                p.phase = (self.t*.45+i*.3)%1.
            return False
        for b,_ in self.fleet:
            b.fade = ease(self.t,0,1.)
        self.animate()
        while self.events and self.events[0][0]<=self.t:
            _,i,line = self.events.pop(0)
            say(sim,self.team[i],line)
        if self.crossed(self.duration*.31):
            self.life.news.witness(k,self.local)
            self.react("film" if self.variant%2 else "expert")
        if self.crossed(self.duration*.52):
            self.life.news.pass_on(self.local,self.partner)
            if self.guests:
                self.sim.reactions.say(sim,self.guests[0],f"{NAMES[self.partner]} знае за ова?")
        if (sim.mode=="car" and sim.car.honk_t>1 and self.t>self.horn_cd and near(sim.car,self.start)<17):
            self.horn_cd = self.t+9
            self.react("film")
            say(sim,self.team[-1],self.rng.choice(("Ај уште еднаш, не те чу Гази Баба!",
                 "Свири, свири, свадбата е зад ќош!", "Не е семафор ова, жити сѐ!")))
        if k=="drain":
            self.runoff(dt)
        if k=="melon":
            self.spill(dt)
        if k=="bus" and self.crossed(.55+self.sprint+self.delay):
            p = self.team[0]
            tr = sim.transit
            if self.bus in tr.buses and self.bus.wait>1.25 and near(p,tr.door(self.bus.body))<6:
                say(sim,p,"Фала мајсторе, ти должам кафе!")
                p.mode,p.bus,p.goal,p.bus_obj,p.pose = "board",self.bus.body,None,self.bus,None
                tr.movers.append(p)
                self.end(True)
                return True
            say(sim,p,"Таман стигнав да му видам број!")
            self.react("gossip")
        if k=="tree" and self.crossed(18):
            self.sound("construction")
            self.life.leaves = self.start
            self.react("flinch",6,2)
        if k=="tree" and self.crossed(24):
            self.life.debris = (self.at(0,-self.curb-1.6),self.h,90.)
        if k=="melon" and self.crossed(17):
            fruit = next((f for f in self.fruit if f[-1]),None)
            if fruit:
                x,y,_ = self.at(*fruit[:2])
                self.life.snack = (x,y,16.)
        if k=="rug" and self.crossed(15):
            # A second gust provokes the person who caught the dust.
            for p in self.guests:
                if p in sim.peds.list:
                    say(sim,p,"Пред малку ја перев јакнава!")
                    break
        if k=="rug" and self.crossed(14):
            self.react("nose",6,3)
        if k=="pepper" and self.crossed(9):
            self.react("nose",8,3)
        if k=="music" and self.crossed(14):
            self.react("oro",12,5)
        if k=="music" and self.crossed(23):
            self.react("film",13,2)
            self.react("oro",10,3)
        if k in ("board","fish","inspector") and self.crossed(21):
            self.react("expert",9,2)
        if k=="power" and self.crossed(2):
            self.sound("defib_zap",.39)
            self.react("call",12,3)
        if k=="power" and self.crossed(32):
            self.react("clear",15,3)
        if k=="cable" and self.crossed(15):
            self.sound("drill")
            self.react("call",10,2)
        if k=="chair" and self.crossed(26):
            self.sound("bin_clang")
            self.react("film",13,3)
        if k=="fish" and self.crossed(23):
            self.sound("splash")
        if k=="rug" and self.t<16 and int(self.t*1.14)!=int(self.previous*1.14):
            self.sound("construction",.12)
        return False


class Life:
    def __init__(self):
        self.rng = random.Random()
        self.news = Grapevine()
        self.active = self.runner = self.leaves = None
        self.cats = []
        self.pending = [k for k in DURATION if k not in ("fish","drain")]
        self.rng.shuffle(self.pending)
        self.scan,self.cat_at,self.bus_at = 1.,2.,0.
        self.last = []
        self.heard = {}
        self.debris = self.snack = None
        self.check_at = 0.
        self.heat_at = 0.
        self.arrivals = {}

    def choose(self,sim,fx,fy):
        rng,w = self.rng,sim.w
        raining = getattr(sim.peds,"raining",False)
        if self.leaves and math.dist(self.leaves[:2],(fx,fy))>170:
            self.leaves = None
        if self.leaves and self.debris:
            target,h,_ = self.debris
            base = offset(target,h,0,2.29)
            base = *base[:2],w.ground_y(*base[:2])
            self.leaves = self.debris = None
            return Act(self,sim,"drain",(base,h,target))
        # A nearby riverbank or a recently pruned tree can override the shuffle.
        if "fish" not in self.last:
            for i in range(22):
                h = rng.random()*math.tau
                x,y,_ = offset((fx,fy,0),h,rng.uniform(40,100),0)
                if w.surface(x,y)==1:
                    for side in (0,HALF,math.pi,-HALF):
                        spot = bank(w,x,y,h+side)
                        if spot and not visible(sim,*spot[0][:2]):
                            return Act(self,sim,"fish",spot)
        if raining and "drain" not in self.last:
            kind = "drain"
        else:
            kind = self.pending.pop(0)
            self.pending.append(kind)
        for attempt in range(16):
            q = offset((fx,fy,0),rng.uniform(0,math.tau),rng.uniform(40,100),0)
            edges = w.drive_cells.get((int(q[0]//w.sg),int(q[1]//w.sg)),())
            if not edges:
                continue
            ei = rng.choice(edges)
            e = w.edges[ei]
            if e["len"]<39:
                continue
            d = 1 if e["ow"] else rng.choice((-1,1))
            s = e["len"]*.5 if attempt%3==0 else rng.uniform(16,e["len"]-16)
            x,y = w.edge_point(e,s if d==1 else e["len"]-s)[:2]
            if not 37<math.hypot(x-fx,y-fy)<108 or visible(sim,x,y):
                continue
            if any(cv.ei==ei for cv in getattr(getattr(sim,"crews",None),"convoys",())):
                continue
            loc = site(sim,kind,ei,d,s)
            if not loc:
                continue
            spot = pitch(sim,kind,loc)
            if not spot or visible(sim,*spot[0][:2]):
                continue
            if kind=="inspector" and (life:=getattr(sim,"npc_life",None)):
                q = spot[0][:2]
                shops = (life.index.nearest_poi(cat,*q,max_d=85) for cat in ("shop","market"))
                if not any(shop and math.dist(q,shop[:2])<=85 for shop in shops):
                    continue
            other = sim.neighbourhood.scene
            if other and math.dist(spot[0][:2],other.start[:2])<25:
                continue
            if kind=="drain":
                self.leaves = None
            return Act(self,sim,kind,spot,loc)

    def bus_arrival(self,sim,bus,k):
        if k is None or sim.mp_view is not None:
            return
        st = sim.transit.stops[k]
        if near(bus.body,sim.focus())>80:
            return
        number = getattr(getattr(bus,"line",None),"ref","")
        if number:
            previous,when = self.arrivals.get(k,(None,-100.))
            self.arrivals[k] = (number,sim.sim_t)
            if previous==number and sim.sim_t-when<45:
                speaker = next(walkers(sim,st,10),None)
                if speaker:
                    say(sim,speaker,self.rng.choice((f"Пак {number}! Се плашат сами да идат.",
                           "Пола саат ниеден, сега фамилијарно!","Овој го брка оној пред него!")))
                    self.news.witness("bus",speaker.pid%len(NAMES))
        if self.runner or self.bus_at>0:
            return
        h = math.atan2(st[3],st[2])
        # A shelter sits across the middle of the platform. Try both ends and
        # the strip in front of it, following the curb instead of cutting through it.
        dx,dy = st[4]-st[0],st[5]-st[1]
        d = math.hypot(dx,dy) or 1.
        for side in self.rng.sample((0.,math.pi),2):
            ang = h+side
            for shift in (1.3,.8,-1.2,0.):
                base = offset((st[0]+shift*dx/d,st[1]+shift*dy/d,0.),ang,-1.94,0)
                run = self.rng.uniform(5.5,9.)
                if not all(free(sim.w,offset(base,ang,-run*i/18,0)) for i in range(-2,19)):
                    continue
                sprint = self.rng.uniform(2.9,5.7)
                self.runner = Act(self,sim,"bus",(base,ang,None),bus=(run,sprint,bus))
                if number:
                    self.runner.events[0] = 1,0,f"Чекај бе, {number}! Еве ме!"
                self.bus_at = 39.
                return

    def update(self,sim,dt,fx,fy):
        from maalo_cats import cats
        if self.debris:
            pos,h,left = self.debris
            self.debris = (pos,h,left-dt) if left>dt and math.dist(pos[:2],(fx,fy))<150 else None
            if not self.debris:
                self.leaves = None
        if self.snack:
            x,y,left = self.snack
            self.snack = (x,y,left-dt) if left>dt else None
        self.check_at -= dt
        if self.check_at<=0:
            self.check_at = .75
            self.witness(sim)
        self.news.update(sim,dt,self.rng)
        self.bus_at -= dt
        if self.runner and self.runner.update(dt):
            self.runner = None
        if self.active:
            if sim.mode=="foot" and sim.walker:
                self.active.avoid(sim.walker)
            act = self.active
            if (1.3<act.t<1.6 and act.waiting<22. and 45.<math.dist(act.start[:2],(fx,fy))<145
                    and not visible(sim,*act.start[:2])):
                act.waiting += dt
            elif act.update(dt):
                self.last = (self.last+[self.active.kind])[-3:]
                self.active = None
                self.scan = self.rng.uniform(4.,9.)
        else:
            self.scan -= dt
            if self.scan<=0:
                self.scan = .87
                self.active = self.choose(sim,fx,fy)
        cats(self,sim,dt,fx,fy)

    def witness(self,sim):
        job = getattr(getattr(sim,"pajak",None),"job",None)
        other = sim.neighbourhood.scene
        for key,event in (("tow",job),("street",other)):
            if event is None:
                self.heard.pop(key,None)
            elif self.heard.get(key)!=id(event):
                if key=="tow" and not event.working or key=="street" and event.t<10:
                    continue
                point = event.spot if key=="tow" else event.start
                witness = next(walkers(sim,point,13),None)
                if witness:
                    self.heard[key] = id(event)
                    self.news.witness("tow" if key=="tow" else event.kind,witness.pid%len(NAMES))

    def draw(self,rl,grips):
        import maalo_art
        from maalo_cats import draw
        for act in (self.active,self.runner):
            if act:
                maalo_art.scene(rl,act,grips)
        for cat in self.cats:
            draw(rl,cat)
