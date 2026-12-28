"""Local strays with independent paws, spine, tail, leap and nap cycles."""
import math
from maalo import free, near, offset, ease, walkers, say, DIALOGUE, visible
from neighbourart import begin, box, rod, MILK, IRON

COATS = ((202,128,55),(69,68,71),(143,129,114),(228,219,192),(103,78,62))


class Cat:
    def __init__(self,pos,rng):
        self.x,self.y,self.gz = pos
        self.h = rng.uniform(-math.pi,math.pi)
        self.coat = rng.choice(COATS)
        self.spotted = rng.random()<.54
        self.stride = self.age = self.u = 0.
        self.state,self.wait = "sit",1.
        self.home = pos
        self.car = None
        self.target = None
        self.jumped = False

    def change(self,key,length):
        self.state,self.wait,self.u = key,length,0.

    def step(self,life,sim,dt):
        rng,w = life.rng,sim.w
        self.wait -= dt
        self.age += dt
        self.u += dt
        if self.state in ("leap","nap","down"):
            if self.state=="nap":
                if self.car not in sim.bodies or self.car.speed>.1 or self.wait<=0 or sim.car and sim.car.honk_t>1 and near(sim.car,(self.x,self.y))<12:
                    self.origin,self.target = self.target,self.origin
                    self.h += math.pi
                    self.change("down",.53)
                return
            u = min(1.,self.u/.53)
            self.x,self.y,self.gz = (a+(b-a)*u for a,b in zip(self.origin,self.target))
            self.gz += .43*4*u*(1-u)
            if u>=1:
                if self.state=="leap":
                    life.news.witness("cat",rng.randrange(18))
                    self.change("nap",rng.uniform(9,24))
                    self.jumped = True
                    p = next(walkers(sim,(self.x,self.y),7),None)
                    if p:
                        say(sim,p,rng.choice(DIALOGUE["cat"])[0])
                else:
                    self.car = None
                    self.change("wash",2.3)
            return
        if self.wait<=0:
            act = life.active
            at = self.x,self.y,self.gz
            food = act and act.kind in ("fish","pepper","melon") and math.dist(at[:2],act.start[:2])<19
            if self.state=="approach" and self.car in sim.bodies and self.car.speed<.1:
                b = self.car
                q = offset((b.x,b.y,w.ground_y(b.x,b.y)),b.h,1.21,0,.91)
                if math.dist(q[:2],at[:2])<2.1:
                    self.h = math.atan2(q[1]-self.y,q[0]-self.x)
                    self.origin,self.target = at,q
                    self.change("leap",.53)
                    sim.ev("gsfx",name="cat_meow",x=self.x,y=self.y,vol=.45)
                    return
            self.car = None
            if not self.jumped:
                for b in sorted((b for b in sim.bodies if near(b,at)<7),
                                key=lambda b: -getattr(b,"hood_heat",0.)):
                    if b.kind not in (0,1,4) or b.speed>.1 or b.player_car or near(b,at)>7:
                        continue
                    q = offset((b.x,b.y,0),b.h,1.28,1.53*math.copysign(1,(self.y-b.y)*math.cos(b.h)-(self.x-b.x)*math.sin(b.h)))
                    if free(w,q):
                        self.car,self.target = b,q
                        self.change("approach",6.5)
                        return
            if life.snack and near(self,life.snack)<13:
                self.target = life.snack
                self.change("prowl",5.)
            elif food:
                self.target = act.at(-1.12,-.62)
                self.change("prowl",5.)
            elif rng.random()<.46:
                self.change(rng.choice(("wash","sit","stretch")),rng.uniform(1.9,5.))
            else:
                self.target = offset(self.home,rng.uniform(0,math.tau),rng.uniform(1.,5.),0.)
                self.change("prowl",rng.uniform(2,6))
            return
        if self.state not in ("prowl","approach"):
            return
        dx,dy = self.target[0]-self.x,self.target[1]-self.y
        angle = math.remainder(math.atan2(dy,dx)-self.h,math.tau)
        self.h += max(-5*dt,min(5*dt,angle))
        step = min(math.hypot(dx,dy),dt*(1.38 if self.state=="approach" else .85)*max(.12,math.cos(angle)))
        q = offset((self.x,self.y,self.gz),self.h,step,0.)
        if math.hypot(dx,dy)<.26:
            self.wait = 0.
        elif not free(w,q) or abs(w.ground_y(*q[:2])-self.gz)>.28 or any(near(b,q)<1.36 for b in sim.bodies):
            self.change("sit",1.3)
            self.h += 1.9
        else:
            self.x,self.y,self.gz = *q[:2],w.ground_y(*q[:2])
            self.stride += step*17


def cats(life,sim,dt,fx,fy):
    life.cat_at -= dt
    life.heat_at -= dt
    if life.heat_at<=0:
        life.heat_at = 1.
        for b in sim.bodies:
            if b.kind in (0,1,4):
                b.hood_heat = 90. if b.speed>2.5 else max(0.,getattr(b,"hood_heat",0.)-1.)
    life.cats[:] = [c for c in life.cats if near(c,(fx,fy))<116]
    if life.cat_at<=0 and len(life.cats)<4:
        life.cat_at = life.rng.uniform(3.,7.)
        for i in range(12):
            if life.active and i<4:
                q = life.active.at(-3.3,i*.4-.7)
            else:
                q = offset((fx,fy,0),life.rng.uniform(0,math.tau),life.rng.uniform(32,68),0)
            if (not visible(sim,*q[:2]) and free(sim.w,q) and
                    all(near(c,q)>4. for c in life.cats)):
                life.cats.append(Cat((*q[:2],sim.w.ground_y(*q[:2])),life.rng))
                break
    for cat in life.cats:
        cat.step(life,sim,dt)


def draw(rl,c):
    begin(rl,(c.x,c.y,c.gz),c.h)
    t,k = c.age,c.state
    walking = k in ("prowl","approach")
    beat = math.sin(c.stride) if walking else 0
    rest = ease(c.u,0,.45) if k=="nap" else 0.
    seated = ease(c.u,0,.35) if k in ("sit","wash") else rest
    stretch = math.sin(math.pi*min(1.,c.u/2)) if k=="stretch" else 0.
    rear = .24-.14*seated+.015*beat
    front = .25-.14*rest-.14*stretch+.009*math.sin(4*t)
    fur = c.coat
    def ball(x,y,z,r,col):
        rl.draw_sphere_ex(rl.Vector3(x,y,z),r,5,8,rl.Color(*col,255))
    rod(rl,(-.155,rear,0),(.16,front,0),.098,fur)
    ball(-.15,rear,0,.103,fur)
    ball(.14,front,0,.102,MILK if c.spotted else fur)
    head = front+.105-.095*rest-(.055+.039*math.cos(10*t) if k=="wash" else 0)
    ball(.237,head,0,.097,fur)
    for s in (-1,1):
        for j in (-1,1):
            x = .14*j
            z = .062*s
            paw = x+.077*beat*s*j+.072*stretch+.055*seated
            height = .025+(.041*max(0.,math.cos(c.stride)*s*j) if walking else 0)
            if k=="wash" and j==s==1:
                paw,height = .29,.21
            knee = x-.035*j,(front if j>0 else rear)*.58+.04,z
            rod(rl,(x,front if j>0 else rear,z),knee,.034,fur)
            rod(rl,knee,(paw,height,z),.023,fur)
            ball(paw,height,z,.028,MILK)
        z = s*.054
        rl.draw_cylinder_ex(rl.Vector3(.222,head+.05,z),rl.Vector3(.205,head+.148,z*1.31),.043,.003,5,rl.Color(*fur,255))
        ball(.318,head+.017,z*.8,.014,(179,205,77) if not rest else IRON)
        for i in range(3):
            rod(rl,(.319,head-.019,z*.4),(.346,head-.036+.014*i,z*2.3),.002,MILK)
    ball(.332,head-.009,0,.014,(206,122,126))
    p = (-.19,rear,0)
    for i in range(1,9):
        u = i/8
        q = (-.19-.26*u+.19*seated*u*u,rear+.29*math.sin(u*2.)*(1-seated),.08*u*math.sin(t*2+u)+.18*seated*u)
        rod(rl,p,q,.024-.009*u,fur if i%3 else IRON)
        p = q
    rl.rl_pop_matrix()
