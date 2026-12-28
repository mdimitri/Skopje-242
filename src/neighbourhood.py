"""Ambient solo street events. Coordinates are road tangent, kerb normal and elevation."""
import math
import random

import actors
import vehicles
from neighbour_lines import ABOVE, HONK, PAIRS
from pajak import clear, empty, near
from pajakrig import ease, offset
from roadwidth import lane_count, lane_bounds
from streetreactions import blocked

TAU = math.tau
VAN = vehicles.IDS.index("Kombi")
LIMO = vehicles.IDS.index("Svadbarska Limuzina")
BRIDE = vehicles.PED_IDS.index("Nevesta")
LENGTH = {"water": 45., "move": 42., "wedding": 31.}


def wall(w, origin, radius, heading=None):
    """Project onto a long, outward-facing residential wall, clear of the corners."""
    x,y = origin[:2]
    best = None
    for ax,ay,bx,by in w.edges_near(x,y,radius):
        dx,dy = bx-ax,by-ay
        length = math.hypot(dx,dy)
        if length < 4.8:
            continue
        u = max(2.2,min(length-2.2,((x-ax)*dx+(y-ay)*dy)/length))
        px,py = ax+dx*u/length,ay+dy*u/length
        d = math.hypot(px-x,py-y)
        if not 4.8 < d < radius:
            continue
        h = math.atan2(dy,dx)+math.pi/2
        if (x-px)*math.cos(h)+(y-py)*math.sin(h)<0:
            h += math.pi
        if heading is not None and abs(math.remainder(h-heading,TAU))>.58:
            continue
        if abs((x-px)*math.sin(h)-(y-py)*math.cos(h))>2.3:
            continue
        base = w.ground_y(px,py)
        roof = actors._bld_top(w,px-.25*math.cos(h),py-.25*math.sin(h))
        if roof is None or roof-base< (2.6 if heading is not None else 6.1):
            continue
        if not all(clear(w,offset((px,py,base),h,1.1,z),.31) for z in (-1.35,0,1.35)):
            continue
        radius = d
        best = (px,py,base),h,roof
    return best


def site(sim,kind,ei,d,s):
    w,tr = sim.w,sim.traffic
    e = w.edges[ei]
    if (e.get("bridge") or e.get("tunnel") or e.get("lane_taper") or
            e["cls"] not in ("residential","unclassified","primary","secondary","tertiary","living_street")
            or ei in tr.internal_links or (ei,d) in tr.dead_moves or (d<0 and e["ow"])):
        return
    lo,hi = lane_bounds(e,d)
    n = lane_count(e,d)
    if (hi-lo)/n < 2.85 or (n==1 and e["ow"]):
        return
    lane = tr.lanes_of(e,d)[-1]
    wedding = kind=="wedding"
    back,front = (17,22) if wedding else (6,9)
    if s < back+9 or s+front+9>e["len"]:
        return
    x,y,h = tr._ref(e,d,s,lane)
    start = x,y,w.ground_y(x,y)
    if any(math.hypot(x-a,y-b)<18 for a,b,*_ in (getattr(w,"bus_stops",None) or ())):
        return
    if not empty(sim,offset(start,h,(front-back)/2,0),h,(front+back)/2,1.29):
        return
    for i in range(-back,front+1):
        a,b,turn = tr._ref(e,d,s+i,lane)
        if abs(math.remainder(turn-h,TAU))>.075 or math.dist((a,b),offset(start,h,i,0)[:2])>.25:
            return
        for z in (-1.12,0,1.12):
            q = offset(start,h,i,z)
            if not w._asphalt(*q[:2]) or abs(w.ground_y(*q[:2])-start[2])>.48 or not clear(w,q,.32):
                return
    curb = hi-lane
    facade = None
    if kind=="move":
        facade = wall(w,start,17,h-math.pi/2)
        if not facade:
            return
        target = offset(facade[0],facade[1],1.7,0)
        if math.dist(target[:2],start[:2])<3.6:
            return
        angle = math.atan2(target[1]-y,target[0]-x)
        steps = math.ceil(math.dist(target[:2],start[:2])/.45)
        for i in range(steps+1):
            for side in (-1.6,-.8,0,.8,1.6):
                q = offset(start,angle,i*.45,side)
                if (not clear(w,q,.29) or blocked(w,*q[:2]) or abs(w.ground_y(*q[:2])-start[2])>.58
                        or (i*.45>curb+.8 and w._asphalt(*q[:2]))):
                    return
    elif wedding:
        for i in range(-4,5):
            for z in (.64,1.32):
                q = offset(start,h,i,curb+z)
                if not w.pedestrian_ground(*q[:2]) or blocked(w,*q[:2]) or not clear(w,q,.3):
                    return
    return start,h,curb,facade,ei,d,s,lane


def person(rng,arch):
    p = actors.Ped()
    p.mode,p.t,p.arch,p.shirt,p.skin = "svc",999.,arch,rng.randrange(3),rng.randrange(4)
    p.v = 0.
    return p


def say(sim,p,line,up=0.):
    if getattr(sim,"speech_freq",1.) and near(p,sim.focus())<46:
        sim.ev("shout",text=line,x=p.x,y=p.y,who=vehicles.ped_who(p),height=2.4+up)


class Scene:
    def __init__(self,sim,kind,location,rng):
        self.sim,self.kind,self.rng = sim,kind,rng
        self.start,self.h,self.curb,self.facade,self.ei,self.d,self.s,self.lane = location
        self.t = self.distance = self.speed = 0.
        self.variant = rng.randrange(6)
        self.sign = rng.choice((-1,1))
        self.tempo = rng.choice((.94,1.,1.07))
        self.furniture = rng.choice(("fridge","sofa"))
        self.team,self.fleet,self.cones = [],[],[]
        self.events = []
        self.ready = False
        self.returning = None
        self.spectator_at = 4.
        self.horn_at = 0.
        if kind=="water":
            roles = [27,6,27]
            self.vehicle(VAN,5.1)
            self.pair(2,"pipe",0,1)
            self.pair(13,"valve",1,0)
            self.pair(32,"fixed",0,1)
            self.events.extend([(5,"construction",.36),(16,"splash",.65),(25,"bin_clang",.4),(36,"construction",.28)])
        elif kind=="move":
            roles = [6,vehicles.PED_IDS.index("Dostavuvach"),rng.choice((1,16,58,74))]
            self.vehicle(VAN,4.7)
            self.pair(2,"lift",0,1)
            self.pair(14,self.furniture,1,0)
            self.pair(32,"move_done",0,2)
            self.events.extend([(5,"bin_clang",.22),(20,"crash_metal",.18),(30,"bin_clang",.23)])
        else:
            roles = [BRIDE,2,7,0,rng.choice((1,16,58)),rng.choice((13,19,45)),18]
            for gap,k in ((4,LIMO),(-4,rng.choice((0,1,4))),(-11,rng.choice((1,3,4)))):
                self.vehicle(k,gap)
            self.pair(1,"wedding",2,0)
            self.pair(10,"oro",4,3)
            self.pair(22,"leave",1,0)
            self.events.extend([(1,"horn_jingle",.35),(10,"horn_jingle",.27)])
            for i,beat in enumerate(rng.choice(((0,.35,.72,1.5),(0,.55,1.1,1.36,2.1),(0,.23,.47,1.3)))):
                self.events.append((28+beat,"horn",i%3))
        if kind!="wedding" and getattr(sim,"crews",None):
            for i,z in ((-5,0),(-4,-.78),(-2,-1.14),(0,-1.14),(2,-1.14)):
                x,y,_ = self.at(i,z)
                b = actors.Body(x,y,self.h,vehicles.CONE,0)
                b.az = None
                sim.crews.cone_bodies.append(b)
                self.cones.append(b)
        for arch in roles:
            p = person(rng,arch)
            self.team.append(p)
            sim.peds.list.append(p)
        self.events.sort(key=lambda e:e[0])
        self.animate()

    def pair(self,t,key,a,b):
        x,y = self.rng.choice(PAIRS[key])
        self.events.extend(((t,a,x),(t+3.1,b,y)))

    def at(self,x,z):
        a,b,_ = offset(self.start,self.h,x,z)
        return a,b,self.sim.w.ground_y(a,b)

    def vehicle(self,kind,gap):
        b = actors.Body(*self.at(gap,0)[:2],self.h,kind,vehicles.random_color(kind,self.rng))
        b.az = self.at(gap,0)[2]
        b.civic,b.locked,b.indicator = True,True,2
        b.ctl = (0.,0.,True)
        b.fade = 0.
        self.fleet.append((b,gap))
        self.sim.bodies.append(b)

    def place(self,i,pos,h,pose,phase=0.):
        p = self.team[i]
        p.x,p.y = pos[:2]
        p.gz = self.sim.w.ground_y(p.x,p.y)
        p.h,p.pose,p.phase = h,pose,phase
        p.v = 1.5 if pose is None else 0.
        p.anim = self.t*2.2

    def animate(self):
        t = self.t
        if self.kind=="water":
            self.pressure = max(0.,1-.68*ease(t,11,2)+.9*ease(t,15,.8)-1.22*ease(t,19,3))
            self.dig = ease(t,4,6)-ease(t,32,5)
            self.patch = ease(t,35,5)
            self.place(0,self.at(-1.36,.1),self.h,
                       "dig" if 3<t<11 or 31<t<38 else "flinch" if 15<t<18 else "wrench" if 21<t<31 else "argue",
                       (t*1.14)%1)
            self.place(1,self.at(1.38,.22),self.h+math.pi,
                       "valve" if 7<t<22 else "wrench" if 22<=t<31 else "argue",(t*.87)%1)
            self.place(2,self.at(-3.55,.72),self.h+math.pi,"flag" if t<15 or t>19 else "shake",(t*.79)%1)
        elif self.kind=="move":
            target,h,_ = self.facade
            dest = offset(target,h,1.34,0)
            u = ease(t,6,11)-.13*ease(t,18,2)+.13*ease(t,21,5)
            lift = ease(t,2,3)-ease(t,27,3)
            twist = self.sign*(.68*ease(t,14,4)-.91*ease(t,20,5)+.23*ease(t,26,2))
            self.angle = self.h+twist+math.remainder(h+math.pi/2-self.h,TAU)*u
            self.tilt = self.sign*math.sin(math.pi*ease(t,15,7))*(.12 if self.furniture=="fridge" else .28)
            fridge = self.furniture=="fridge"
            x,y,_ = [a+(b-a)*u for a,b in zip(self.start,dest)]
            self.load = x,y,self.sim.w.ground_y(x,y)+(.28+.45*abs(math.sin(self.tilt)) if fridge else .06+.62*lift+.025*lift*math.sin(t*7))
            self.span = .49 if fridge else 1.07
            for i,side in enumerate((-1,1)):
                pos = offset(self.load,self.angle,side*(self.span+.43),0)
                self.place(i,pos,self.angle+(math.pi if i else 0),
                           "carry" if 5<t<27 else "reach" if 1<t<=5 or 27<=t<31 else "argue",
                           (t*1.25+i*.5)%1 if 5<t<27 else max(0.,1-abs(t-(3 if t<5 else 29))/2))
            self.place(2,offset(target,h,1.,-1.97),h,"film" if 10<t<22 else "argue",t%1)
        else:
            phase = t*(1.24+self.variant*.035)
            for i,p in enumerate(self.team):
                if i==6:
                    u = ease(t,22,6.6)
                    self.place(i,self.at(-3.77-8.98*u,self.curb+.47),self.h+math.pi*min(1,u*7),"film" if u==0 else None,t*.6%1)
                    continue
                beat = phase-i*.095
                wave = math.sin(TAU*beat)
                side = .42*math.sin(math.pi*phase*.5)
                u = ease(t,22,7.8)
                x = (2.5-i)*1.01+side
                z = self.curb+1+.21*wave
                stop = (4,2.3,-3.3,-4.7,-10.4,-11.6)[i]
                self.place(i,self.at(x+(stop-x)*u,z+(1.24-z)*u),
                           self.h-math.pi/2+.24*wave if u==0 else self.h+(math.pi if stop<x else 0),
                           "oro" if u==0 else None,beat%1)
                if not u:
                    if i==0 and 16<t<17:
                        p.pose,p.phase = "throw",t-16
                    elif i==2 and 17<t<18:
                        p.pose,p.phase = "throw",18-t
        if self.kind!="wedding" and t> LENGTH[self.kind]-7:
            if self.returning is None:
                self.returning = [(p.x,p.y) for p in self.team]
            for i,(x,y) in enumerate(self.returning):
                tx,ty,_ = self.at(self.fleet[0][1]+.94-i*.69,1.32)
                # Round the van's rear corner before walking beside it.
                mx,my,_ = self.at(1.95-i*.52,1.32)
                u = ease(t,LENGTH[self.kind]-7+i*.16,4.55)
                v = ease(t,LENGTH[self.kind]-2.45+i*.16,2.1)
                if self.kind=="move" and i<2:
                    mx,my,_ = self.at(1.65-i*2.7,1.31)
                xx,yy = x+(mx-x)*u+(tx-mx)*v,y+(my-y)*u+(ty-my)*v
                h = math.atan2(my-y,mx-x) if u<1 else self.h
                self.place(i,(xx,yy),h,None)

    def interact(self):
        sim = self.sim
        # The player can answer a wedding salute or get an earful at the worksite.
        if self.t>=self.horn_at and sim.mode=="car" and sim.car.honk_t>1.0 and near(sim.car,self.start)<23:
            self.horn_at = self.t+8.
            say(sim,self.team[1],self.rng.choice(HONK[self.kind]))
            if self.kind=="wedding":
                sim.ev("gsfx",name="horn_jingle",x=self.start[0],y=self.start[1],vol=.46)
        if self.t<self.spectator_at or self.t>LENGTH[self.kind]-9:
            return
        self.spectator_at = self.t+self.rng.uniform(6.,10.)
        r = sim.reactions
        r.world = sim.w
        for p in sim.peds.list:
            if (p.mode!="walk" or p.remote or p.arch in vehicles.RIDERS or
                    p.arch>=len(vehicles.PED_IDS) or vehicles.PED_IDS[p.arch] in vehicles.CHILDREN or
                    getattr(p,"react_after",0.)>r.now or not 2.4<near(p,self.start)<9
                    or not sim.w.pedestrian_ground(p.x,p.y)):
                continue
            if self.kind=="water" and self.pressure>.7 and near(p,self.start)<4:
                r.borrow(p,"shower",self.start,4.7)
                r.exchange(sim,"shower",p,self.team[0])
            elif self.kind=="wedding":
                r.borrow(p,self.rng.choice(("film","oro")),self.start,6.)
            else:
                r.borrow(p,"expert",self.start,5.)
                line,answer = self.rng.choice(PAIRS["balcony"])
                r.say(sim,p,line)
                r.say(sim,self.team[1],answer,3.)
            break

    def release(self):
        for p in self.team:
            if p.mode=="svc" and p in self.sim.peds.list:
                self.sim.peds.list.remove(p)
        for b in self.cones:
            if b in self.sim.crews.cone_bodies:
                self.sim.crews.cone_bodies.remove(b)
        self.cones.clear()
        self.ready = True

    def end(self,drive=False):
        self.release()
        for b,gap in self.fleet:
            if b.player_car or b.health<=0:
                b.civic,b.locked,b.ctl = False,False,None
                continue
            if b in self.sim.bodies:
                self.sim.bodies.remove(b)
            if b.model is not None:
                self.sim.ev("free_model",model=b.model)
            if drive:
                c = actors.Car()
                c.kind,c.color,c.e,c.d,c.s = b.kind,b.color,self.ei,self.d,self.s+gap+self.distance
                c.lidx = lane_count(self.sim.w.edges[c.e],c.d)-1
                c.lane,c.x,c.y,c.gz,c.h,c.v = self.lane,b.x,b.y,b.az,b.h,self.speed
                c.pace = .92*vehicles.SPEED[c.kind]
                self.sim.traffic.cars.append(c)

    def update(self,dt):
        sim = self.sim
        self.t += dt*self.tempo
        if (near(self.fleet[0][0],sim.focus())>180 or any(b.health<=0 or b.player_car or b not in sim.bodies for b,_ in self.fleet)
                or (not self.ready and any(p.mode!="svc" or p not in sim.peds.list for p in self.team))):
            self.end()
            return True
        while self.events and self.events[0][0]<=self.t:
            _,actor,line = self.events.pop(0)
            if isinstance(actor,int):
                say(sim,self.team[actor],line)
            elif actor=="horn":
                sim.ev("horn",body=self.fleet[line][0])
            else:
                sim.ev("gsfx",name=actor,x=self.start[0],y=self.start[1],vol=line)
        for b,_ in self.fleet:
            b.fade = ease(self.t,0,1.1)
        if self.t<LENGTH[self.kind]:
            self.interact()
            self.animate()
            return False
        if not self.ready:
            self.release()
        limit = 12. if self.kind=="wedding" else 1.5
        if self.distance>=limit or self.t>LENGTH[self.kind]+12:
            self.end(True)
            return True
        bodies = [b for b,_ in self.fleet]
        if all(empty(sim,offset((b.x,b.y,b.az),b.h,1.,0),b.h,vehicles.HALF_L[b.kind]+.25,1.14,bodies)
               and not any(near(p,(b.x,b.y))<vehicles.HALF_L[b.kind]+1.4 for p in sim.peds.list)
               for b in bodies):
            self.speed = min(5.,self.speed+dt*1.8)
        else:
            self.speed = 0.
        self.distance = min(limit,self.distance+self.speed*dt)
        for b,gap in self.fleet:
            b.x,b.y,b.h = sim.traffic._ref(sim.w.edges[self.ei],self.d,self.s+gap+self.distance,self.lane)
            b.az = sim.w.ground_y(b.x,b.y)
            b.vx,b.vy = math.cos(b.h)*self.speed,math.sin(b.h)*self.speed
            b.indicator = 0
        return False


class Balcony:
    """An exterior platform anchored to a wall. Upstairs actors never enter the street collision list."""
    def __init__(self,sim,facade,rng):
        self.sim,self.rng = sim,rng
        foot,self.h,roof = facade
        self.floor = rng.randint(1,min(4,int((roof-foot[2]-2.35)/3.1)))
        self.base = offset(foot,self.h,0,0,self.floor*3.1)
        self.people = [person(rng,rng.choice((1,16,58,64,69,74)))]
        if rng.random()<.54:
            self.people.append(person(rng,rng.choice((0,2,7,16,60))))
        self.pattern = rng.randrange(4)
        self.t,self.next = 0.,rng.uniform(1,5)
        self.focus = None
        self.reply = None
        self.pose()

    def pose(self):
        for i,p in enumerate(self.people):
            t = self.t+i*5.7
            p.x,p.y,p.gz = offset(self.base,self.h,1.02,(-.65+1.32*i) if len(self.people)>1 else -.25)
            p.h = self.h+.18*math.sin(t*.65)
            if self.focus:
                angle = math.atan2(self.focus[1]-p.y,self.focus[0]-p.x)
                p.h = self.h+max(-.62,min(.62,math.remainder(angle-self.h,TAU)))
            p.pose = ("lean","gossip","film","lean")[(int(t/4)+i)%4] if self.focus else ("lean","pour","gossip","call")[(int(t/5)+i)%4]
            p.phase = (.51*t)%1 if p.pose!="pour" else t%5/5

    def update(self,dt,scene):
        self.t += dt
        sim = self.sim
        self.pose()
        if self.reply and self.t>=self.reply[0]:
            _,p,text = self.reply
            if p in sim.peds.list:
                say(sim,p,text)
            self.reply = None
        if self.t<self.next:
            return
        self.next = self.t+self.rng.uniform(8,15)
        job = sim.pajak.job
        key,target,other = "quiet",None,None
        if job and job.working and near(self.people[0],job.spot)<40:
            key,target,other = "tow",job.spot,job.owner
        elif (local:=getattr(getattr(sim,"neighbourhood",None),"life",None)) and local.active and near(self.people[0],local.active.start)<40:
            from maalo_lines import DIALOGUE
            act = local.active
            self.focus = act.start
            line,answer = self.rng.choice(DIALOGUE[act.kind][2:5])
            self.reply = self.t+3.,act.team[0],answer
            p = self.rng.choice(self.people)
            say(sim,p,line,p.gz-sim.w.ground_y(p.x,p.y))
            return
        elif scene and not scene.ready and near(self.people[0],scene.start)<40:
            key,target,other = scene.kind,scene.start,self.rng.choice(scene.team)
        elif self.rng.random()<.6:
            walkers = [p for p in sim.peds.list if p.mode=="walk" and not p.remote and
                       near(p,self.base)<12 and p.arch<len(vehicles.PED_IDS) and vehicles.PED_IDS[p.arch] not in vehicles.CHILDREN]
            if walkers:
                other = self.rng.choice(walkers)
                target = other.x,other.y
        self.focus = target
        if other and (key=="quiet" or self.rng.random()<.32):
            line,answer = self.rng.choice(PAIRS["balcony"])
            self.reply = self.t+3.,other,answer
        else:
            line = self.rng.choice(ABOVE[key])
        p = self.rng.choice(self.people)
        say(sim,p,line,p.gz-sim.w.ground_y(p.x,p.y))

    def actors(self,peds):
        import civicmoves
        for p in self.people:
            peds.append((p.x,p.gz,p.y,p.h,p.arch,p.shirt,civicmoves.frame(p.pose,p.phase),p.skin,
                         0.,p.gz,None,None,-1,None,id(p)))


class Neighbourhood:
    def __init__(self):
        import maalo
        self.life = maalo.Life()
        self.rng = random.Random()
        self.scene = self.balcony = self.after = None
        self.wait,self.check,self.failed = 3.,1.,0
        self.queue = list(LENGTH)
        self.rng.shuffle(self.queue)

    def update(self,sim,dt):
        if sim.mp_view is not None or not hasattr(sim.w,"drive_cells"):
            return
        fx,fy = sim.focus()[:2]
        w,rng = sim.w,self.rng
        self.life.update(sim,dt,fx,fy)
        if self.after and math.dist(self.after.start[:2],(fx,fy))>95:
            self.after = None
        if self.scene:
            if self.scene.update(dt):
                if self.scene.ready and self.scene.t>=LENGTH[self.scene.kind] and self.scene.kind!="wedding":
                    self.after = self.scene
                self.scene = None
                self.wait = rng.uniform(11,28)
        else:
            self.wait -= dt
            if self.wait<=0:
                self.wait = .7
                self.find(sim,fx,fy)
        if self.balcony:
            if near(self.balcony.people[0],(fx,fy))>93:
                self.balcony = None
            else:
                self.balcony.update(dt,self.scene)
        else:
            self.check -= dt
            if self.check<=0:
                self.check = 2.
                if self.scene and self.scene.facade and self.scene.facade[2]-self.scene.facade[0][2]>6.1:
                    face = self.scene.facade
                else:
                    target = self.scene.start if self.scene and near(self.scene.fleet[0][0],(fx,fy))<65 else (fx,fy)
                    face = wall(w,target,32)
                if face:
                    self.balcony = Balcony(sim,face,rng)

    def find(self,sim,fx,fy):
        w,rng = sim.w,self.rng
        kind = self.queue[0]
        self.failed += 1
        if self.failed>14:
            self.queue.append(self.queue.pop(0))
            self.failed = 0
        for _ in range(10):
            a,radius = rng.uniform(0,TAU),rng.uniform(39,110)
            x,y = fx+radius*math.cos(a),fy+radius*math.sin(a)
            edges = w.drive_cells.get((int(x//w.sg),int(y//w.sg)),())
            if not edges:
                continue
            ei = rng.choice(edges)
            e = w.edges[ei]
            pad = 32 if kind=="wedding" else 18
            if e["len"]<2*pad:
                continue
            d = 1 if e["ow"] else rng.choice((-1,1))
            s = rng.uniform(pad,e["len"]-pad)
            x,y = w.edge_point(e,s if d==1 else e["len"]-s)[:2]
            if not 36 < math.hypot(x-fx,y-fy)<112:
                continue
            if any(cv.ei==ei for cv in getattr(getattr(sim,"crews",None),"convoys",())):
                continue
            probes = (s,) if kind=="water" else (s, e["len"]*.5, s-6, s+6)
            loc = next((p for at in probes if (p:=site(sim,kind,ei,d,at))),None)
            if loc and (not 32<math.dist((fx,fy),loc[0][:2])<118 or near(sim.car,loc[0])<24):
                continue
            if loc and self.life.active and math.dist(self.life.active.start[:2],loc[0][:2])<24:
                continue
            if loc:
                self.scene = Scene(sim,kind,loc,rng)
                self.queue.remove(kind)
                self.queue.append(kind)
                self.failed = 0
                return

    def draw(self,rl,grips):
        import neighbourart
        self.life.draw(rl,grips)
        if self.after:
            if self.after.kind=="move":
                neighbourart.moving(rl,self.after)
            else:
                neighbourart.waterworks(rl,self.after,{})
        if self.scene:
            neighbourart.draw_scene(rl,self.scene,grips)
        if self.balcony:
            neighbourart.balcony(rl,self.balcony,grips)
