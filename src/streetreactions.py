"""Short outdoor reactions. Only borrow ordinary local walkers, then return them to their routes."""
import math
import random
from collections import deque

import vehicles
from pajakrig import ease
from street_lines import LINES


def dist(p, point):
    return math.hypot(p.x-point[0],p.y-point[1])


def blocked(w,x,y):
    if any(math.hypot(x-a,y-b)<r+.33 for a,b,r,*_ in w.points_near(x,y,1.)):
        return True
    if hasattr(w,"edges_near"):
        for a,b,c,d in w.edges_near(x,y,.4):
            dx,dy = c-a,d-b
            u = min(1.,max(0.,((x-a)*dx+(y-b)*dy)/(dx*dx+dy*dy or 1.)))
            if math.hypot(x-a-u*dx,y-b-u*dy)<.34:
                return True
    return False


def wet_paint(cr, p):
    x, y = p.x, p.y
    for ax,ay,bx,by,half,kind,born in reversed(cr.paint.get((int(x//48),int(y//48)), ())):
        if cr.now-born > 18:
            break
        if not kind or abs(ax-x)+abs(ay-y)>4:
            continue
        dx,dy = bx-ax,by-ay
        u = min(1.,max(0.,((x-ax)*dx+(y-ay)*dy)/(dx*dx+dy*dy or 1.)))
        if math.hypot(ax+u*dx-x,ay+u*dy-y) < half+.15:
            return True
    return False


def spray_angle(p):
    return p.h + getattr(p, "whip_angle", 0.)


def nozzle(p, hand):
    angle = spray_angle(p)
    u = getattr(p, "whip", 0.)
    return (hand[0]+u*.62*math.cos(angle), hand[1]-.59*u,
            hand[2]+u*.62*math.sin(angle))


class Reactions:
    def __init__(self):
        self.rng = random.Random()
        self.now = self.scan = 0.
        self.roles = {}
        self.approach = {}
        self.replies = []
        self.soles = {}
        self.prints = deque(maxlen=80)
        self.last = {}

    def say(self, sim, p, text, delay=0.):
        if delay:
            self.replies.append((self.now+delay,p,text))
        elif getattr(sim,"speech_freq",1.) and p in sim.peds.list:
            sim.ev("shout", x=p.x, y=p.y, who=vehicles.ped_who(p), text=text)

    def exchange(self, sim, key, a, b):
        line, answer = self.rng.choice(LINES[key])
        self.say(sim,a,line)
        if b:
            self.say(sim,b,answer,self.rng.uniform(2.3,3.05))

    def borrow(self, p, kind, point, duration):
        self.roles[p] = (kind,self.now,duration,point,p.h)
        p.mode = "svc"
        if kind in ("film","expert","bucket"):
            angle = math.atan2(point[1]-p.y,point[0]-p.x)
            path = [(p.x,p.y)]
            stop = 1.1 if kind=="bucket" else self.rng.uniform(3.2,4.6)
            for i in range(1,1+min(15,int((dist(p,point)-stop)/.2))):
                x,y = p.x+.2*i*math.cos(angle),p.y+.2*i*math.sin(angle)
                w = self.world
                if not w.pedestrian_ground(x,y) or blocked(w,x,y):
                    break
                if any(math.hypot(x-a,y-b)<.8 for _,_,_,(a,b) in self.approach.values()):
                    break
                path.append((x,y))
            if len(path)>1:
                self.approach[p] = p.x,p.y,(len(path)-1)*.14,path[-1]
        p.vx = p.vy = 0.
        p.react_after = self.now+duration+self.rng.uniform(9,24)

    def pose(self, sim, p, role):
        kind,start,duration,point,old = role
        t = self.now-start
        if p.mode != "svc" or p not in sim.peds.list or t >= duration:
            if p.mode == "svc":
                p.mode,p.h = "walk",old
            p.pose = None
            route = self.approach.pop(p,None)
            if route and p.mode=="walk":
                p.x,p.y = route[:2]
            del self.roles[p]
            return
        angle = math.atan2(point[1]-p.y,point[0]-p.x)
        p.h = old + math.remainder(angle-old, math.tau)*min(ease(t,0,.4),ease(duration-t,0,.45))
        route = self.approach.get(p)
        if route:
            x,y,travel,(tx,ty) = route
            u = min(ease(t,0,travel),ease(duration-t,0,travel))
            ox,oy = p.x,p.y
            p.x,p.y = x+(tx-x)*u,y+(ty-y)*u
            if u<1:
                p.pose = None
                p.anim += math.hypot(p.x-ox,p.y-oy)
                p.h = math.atan2(ty-y,tx-x)+(math.pi if t>travel else 0)
                return
            t -= travel
        p.phase = t%1
        if kind == "shower":
            if t < .85:
                p.pose,p.phase = "drench",t/.85
            elif t < 2.45:
                p.pose,p.phase = "shake",(t*2.35)%1
            else:
                p.pose = "argue"
        elif kind == "slip":
            if t < 1.1:
                p.pose,p.phase = "skid",t/1.1
            else:
                p.pose = "checksole" if t < 3.2 else "argue"
        elif kind == "bucket":
            p.pose,p.phase = "pour",min(1.,t/2.6)
            if t > 1.55:
                mess = sim.garbage.mess
                for q in list(mess.drops):
                    if math.hypot(q[1]-point[0],q[2]-point[1]) < .8:
                        mess.drops.remove(q)
                        mess.wet.append((sim.garbage.t,q[1],q[2]))
        else:
            p.pose = "argue" if kind=="expert" else kind
        if kind in ("film","gossip","oro","nose","call","clear","flinch"):
            p.phase = t*.48%1

    def audience(self, sim, job, walkers):
        if not job or job.stage != "lift" or not 1 < job.t < 36:
            return
        if not hasattr(job,"audience"):
            job.audience = 0
            job.next_witness = self.rng.uniform(1,4)
        if job.t < job.next_witness or job.audience >= 4:
            return
        for p in walkers:
            if not 3 < dist(p,job.spot) < 10 or not sim.w.pedestrian_ground(p.x,p.y):
                continue
            if any(dist(p,(a.x,a.y)) < .95 for a in self.roles):
                continue
            key = ("film","expert","film","expert")[job.audience]
            self.borrow(p,key,job.spot,min(41-job.t,self.rng.uniform(11,24)))
            job.next_witness = job.t+self.rng.uniform(4.5,7.)
            job.audience += 1
            reply = job.owner if dist(job.owner,job.spot)<6 and job.t>job.return_at+7 else None
            self.exchange(sim,key,p,reply)
            break

    def stains(self, sim, walkers):
        mess = sim.garbage.mess
        if not mess.drops:
            return
        for p in walkers:
            if p.mode != "walk":
                continue
            closest = min(mess.drops,key=lambda q: dist(p,q[1:]))
            target = closest[1:3]
            d = dist(p,target)
            if d > 4 or sim.garbage.t-closest[0] < .6:
                continue
            if d < closest[3]+.19:
                self.borrow(p,"slip",target,4.7)
                self.soles[p] = (p.x,p.y,7,False,self.now+17)
                other = next((q for q in walkers if q is not p and dist(q,target)<6),None)
                self.exchange(sim,"slip",p,other)
                closest[3] *= .57
            elif (p.x-target[0])*p.vx+(p.y-target[1])*p.vy < -.25:
                continue
            elif self.now > self.last.get("smell",0):
                self.borrow(p,"nose",target,self.rng.uniform(2.,3.8))
                self.say(sim,p,self.rng.choice(LINES["smell"]))
                self.last["smell"] = self.now+6
            else:
                continue
            break
        if self.now < self.last.get("bucket",0):
            return
        # A shopkeeper steps out from an outdoor shop frontage after the tractor has passed.
        idx = getattr(getattr(sim,"npc_life",None),"index",None)
        if not idx:
            return
        for drop in reversed(mess.drops):
            x,y = drop[1:3]
            if sim.garbage.t-drop[0] < 6:
                continue
            for p in walkers:
                if p.mode != "walk" or not .9 < dist(p,(x,y)) < 3.4 or not sim.w.pedestrian_ground(p.x,p.y):
                    continue
                if any(idx.nearest_poi(cat,p.x,p.y,max_d=13) for cat in idx.by_cat if cat in ("shop","food","cafe","market")):
                    self.borrow(p,"bucket",(x,y),6.)
                    self.say(sim,p,self.rng.choice(LINES["bucket"]))
                    self.last["bucket"] = self.now+18
                    return

    def paint(self, sim, walkers):
        cr = getattr(sim,"crews",None)
        if not cr or not cr.paint:
            return
        for p in walkers:
            if p.mode!="walk" or p in self.soles or not wet_paint(cr,p):
                continue
            self.soles[p] = (p.x,p.y,10,True,self.now+18)
            crew = [q[0] for cv in cr.convoys for q in cv.workers]
            if crew and self.now > self.last.get("paint",0):
                worker = min(crew,key=lambda a:dist(a,(p.x,p.y)))
                if dist(worker,(p.x,p.y)) < 32:
                    self.exchange(sim,"paint",worker,p)
                    worker.protest = self.now+2.6
                    worker.offender = p
                    self.borrow(p,"checksole",(worker.x,worker.y),1.8)
                    self.last["paint"] = self.now+7

    def splash(self, sim, walkers):
        if self.now < self.last.get("splash",0):
            return
        for c,(reach,_) in sim.garbage.wash.active.items():
            co,si = math.cos(c.h),math.sin(c.h)
            ahead = 4.93+.45*(3.2-reach)
            edge = (c.x+ahead*co-(reach+.74)*si,c.y+ahead*si+(reach+.74)*co)
            for p in walkers:
                if p.mode!="walk" or dist(p,edge)>1.65 or abs((p.gz or 0)-c.gz)>.55:
                    continue
                self.borrow(p,"shower",edge,self.rng.uniform(4.,5.6))
                other = next((a for a in walkers if a is not p and dist(a,edge)<7),None)
                self.exchange(sim,"shower",p,other)
                self.last["splash"] = self.now+9
                return

    def hose(self, sim, j):
        if j.kind != "fire" or not j.crew:
            return
        if not hasattr(j,"mishap"):
            j.mishap = (self.rng.choice(j.crew),self.rng.uniform(1.3,4.1),
                        self.rng.choice((-1,1))*self.rng.uniform(1.,1.62)) if self.rng.random()<.42 else None
        if not j.mishap:
            return
        p,start,amp = j.mishap
        t = j.spray_t-start
        if t < 0:
            return
        if t > 2.45 or p.pose != "spray":
            p.whip = p.whip_angle = 0.
            j.mishap = None
            return
        if not getattr(p,"whip",0) and t>0:
            self.exchange(sim,"hose",next((a for a in j.crew if a!=p),p),p)
        p.whip = ease(t,0,.4)-ease(t,1.67,.78)
        p.whip_angle = amp*p.whip*math.sin(9*t)
        p.phase = p.whip

    def update(self, sim, dt):
        self.now += dt
        self.world = sim.w
        if sim.mp_view is not None:
            return
        for j in sim.services.jobs:
            self.hose(sim,j)
        for p,role in list(self.roles.items()):
            self.pose(sim,p,role)
        if self.now < self.scan:
            return
        self.scan = self.now+.09
        for q in list(self.replies):
            when,p,line = q
            if self.now >= when:
                self.say(sim,p,line)
                self.replies.remove(q)
        while self.prints and self.now-self.prints[0][0]>23:
            self.prints.popleft()
        for p,(x,y,count,white,end) in list(self.soles.items()):
            if self.now>end or p not in sim.peds.list or not count:
                del self.soles[p]
            elif p.mode=="walk" and dist(p,(x,y))>.44:
                side = .105 if count%2 else -.105
                self.prints.append((self.now,p.x-side*math.sin(p.h),p.y+side*math.cos(p.h),p.h,count,white))
                self.soles[p] = p.x,p.y,count-1,white,end
        focus = sim.focus()
        walkers = [p for p in sim.peds.list if p.mode=="walk" and not p.remote and p.arch<len(vehicles.PED_IDS)
                   and p.arch not in vehicles.RIDERS and vehicles.PED_IDS[p.arch] not in vehicles.CHILDREN
                   and getattr(p,"react_after",0.)<=self.now and dist(p,focus)<50]
        if not walkers:
            return
        self.audience(sim,sim.pajak.job,walkers)
        self.paint(sim,walkers)
        if getattr(sim,"garbage",None):
            self.splash(sim,walkers)
            self.stains(sim,walkers)

    def draw(self, rl, sim, grips):
        v = rl.Vector3
        water = rl.Color(146,218,250,195)
        for p,(kind,start,duration,point,old) in self.roles.items():
            t = self.now-start
            x,y,z = (grips.get(id(p)) or [(p.x,(p.gz or 0.)+1.,p.y)])[0]
            if p.pose is None:
                continue
            if kind=="film":
                rl.rl_push_matrix()
                rl.rl_translatef(x,y,z)
                rl.rl_rotatef(-math.degrees(p.h),0,1,0)
                rl.draw_cube(v(0,0,0),.026,.17,.086,rl.BLACK)
                rl.draw_cube(v(-.015,0,0),.005,.148,.073,rl.SKYBLUE)
                if int(t*3)%2:
                    rl.draw_sphere(v(.018,.056,0),.012,rl.RED)
                rl.rl_pop_matrix()
            elif kind=="bucket":
                tip = math.sin(math.pi*p.phase)
                base = v(x-.24*tip*math.cos(p.h),y-.31+.35*tip,z-.24*tip*math.sin(p.h))
                rl.draw_cylinder_ex(base,v(x,y,z),.14,.18,12,rl.BLUE)
                if .85<t<2.1:
                    for i in range(24):
                        u = (i/24+t*1.7)%1
                        dx,dz = point
                        rl.draw_sphere(v(x+(dx-x)*u+.08*math.sin(i),
                                         y+(sim.w.ground_y(dx,dz)-y)*u*u,
                                         z+(dz-z)*u+.09*math.cos(i)),.037,water)
            elif kind=="shower":
                for i in range(38):
                    a = i*2.39
                    u = (t*1.55-i*.011) if t<1.1 else (t*2+i*.13)%1
                    if 0<u<1 and t<2.4:
                        r = .23+.49*u
                        dx,dz = point if t<1.1 else (p.x,p.y)
                        h = 1.72*4*u*(1-u) if t<1.1 else 1.25*(1-u*u)
                        rl.draw_sphere(v(dx+(p.x-dx)*u+r*math.cos(a),(p.gz or 0.)+h,
                                         dz+(p.y-dz)*u+r*math.sin(a)),.026,water)
        for born,x,y,h,n,white in self.prints:
            col = (252,250,235) if white else (86,49,21)
            color = rl.Color(*col,int(min(1.,(23-self.now+born)/4)*(66+17*n)))
            for d,r in ((-.08,.046),(.032,.058),(.093,.048)):
                a,b = x+d*math.cos(h),y+d*math.sin(h)
                gy = sim.w.ground_y(a,b)+.059
                rl.draw_cylinder_ex(v(a,gy,b),v(a,gy+.008,b),r,r,7,color)
