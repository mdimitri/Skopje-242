"""One stove. Distances use the 800 x 500 work surface. Time is in seconds."""
import math
import random

import numpy as np
from scipy.ndimage import map_coordinates, gaussian_filter

STAGES = ("Печење", "Лупење", "Мелење", "Пржење", "Полнење", "Етикета", "Остава")
COUNT = 5
TURNS = 6
BITES = 5
POT = (-207.,57.)
JAR = (164.,256.)
TARGET = .70
PEEL = .50
COOK_TIME = 42.


class Pepper:
    """One physical pepper from griddle through grinder. Skin coordinates wrap the long axis."""
    def __init__(self, rng, i):
        self.slot = i
        self.length = rng.uniform(182, 214)
        self.width = rng.uniform(34, 41)
        self.bend = rng.uniform(-.15, .15) if i else .125
        self.red = rng.randrange(26, 65)
        self.phase = rng.random()*math.tau
        self.patches = []
        # Stagger unequal lengths on four lanes. Surface cells and pick targets share the same centres.
        for lane in range(4):
            cuts = [0.] + [j/5 + rng.uniform(-.075,.075) for j in range(1,5)] + [1.]
            for a,b in zip(cuts,cuts[1:]):
                self.patches.append(((a+b)*.5, (lane-.5)*math.pi/2+rng.uniform(-.17,.17), b-a))
        self.seeds = [(.215+.088*(j//2)+rng.uniform(-.012,.012),
                       (-1)**j*rng.uniform(.14,.21)) for j in range(rng.randint(4,6))]
        self.picked = set()
        self.removed = set()
        self.core = False
        self.rotation = 0.
        self.angle = 0.
        self.fed = False
        self.heat = [0.,0.]
        self.side = 0
        self.off = False
        self.fall = 0.
        self.lift = 0.
        self.turn = 0.

    def curve(self, t):
        return self.length*self.bend*4*t*(1-t)

    @property
    def clean(self):
        weights = [span*(1-.64*t)*min(1.,.2+self.heat[int(math.cos(a)>0)])
                   for t,a,span in self.patches]
        return sum(weights[i] for i in self.removed)/sum(weights)

    @property
    def ready(self):
        return self.clean >= PEEL and self.core


N = 56
Z,X = np.mgrid[:N,:N].astype('f')
R = (N-1)/2
INSIDE = (X-R)**2+(Z-R)**2 <= R**2
COVERAGE = INSIDE.astype("f")


class Pot:
    """Viscous flow on a disc. Advect oil and surface displacement by a damped spoon wake."""
    def __init__(self):
        self.oil = np.zeros_like(X)
        self.level = np.zeros_like(X)
        self.speed = np.zeros((2,N,N), 'f')
        self.tip = None
        self.uniformity = 0.
        self.amount = 0.
        self.liquid = 1.65
        self.drops = np.empty((0,2))

    def add(self, x, z, amount):
        spot = np.exp(-((X-R-x*R)**2+(Z-R-z*R)**2)/15.) * INSIDE
        self.oil += amount * INSIDE.sum()*spot/spot.sum()
        before = int(self.amount*95)
        self.amount += amount
        for i in range(before,int(self.amount*95)):
            a = i*2.4
            r = .035+.18*((i*.618)%1)
            spot = np.array([x+r*math.cos(a),z+r*math.sin(a)])
            self.drops = np.vstack((self.drops,spot/max(1.,np.linalg.norm(spot)/.94)))

    def move(self, dt, point, thickness=0.):
        if not dt:
            return 0.
        travel = 0.
        self.speed *= math.exp(-dt*3.1)
        if point is not None and self.tip is not None:
            x,z = point
            dx,dz = (np.array(point)-self.tip).clip(-4*dt,4*dt)
            travel = math.hypot(dx,dz)
            r2 = (X-R-x*R)**2+(Z-R-z*R)**2
            k = np.exp(-r2/150.)*min(1.,dt*24)
            self.speed[0] += k*(dz*R/dt-self.speed[0])
            self.speed[1] += k*(dx*R/dt-self.speed[1])
            self.level += travel*(1.+thickness)*(.92*np.exp(-r2/153.)-5.*np.exp(-r2/33.))
        self.tip = point
        if travel or np.max(np.abs(self.speed))>.06:
            coords = (Z-self.speed[0]*dt,X-self.speed[1]*dt)
            self.level = map_coordinates(self.level,coords,order=1,mode="nearest")
            if self.amount:
                if len(self.drops):
                    # Float oil beads in the same velocity field as the surface.
                    samples = R*(1+self.drops[:,::-1].T)
                    for axis in (0,1):
                        self.drops[:,axis] += dt/R*map_coordinates(self.speed[1-axis],samples,order=1)
                    self.drops /= np.maximum(1.,np.linalg.norm(self.drops,axis=1)[:,None]/.96)
                # Normalize the kernel against the wetted area. The rim cannot suck in dry cells.
                def advect(field):
                    moved = map_coordinates(field,coords,order=1,mode="nearest")
                    return gaussian_filter(moved,math.sqrt(dt*20),mode="nearest")
                weight = advect(COVERAGE)
                self.oil = np.divide(advect(self.oil),weight,out=self.oil,where=weight>.001)
                self.oil[~INSIDE] = 0
                self.oil *= self.amount * INSIDE.sum()/max(.0001,self.oil.sum())
                # Folding below the surface also mixes the volume below the visible top.
                self.oil[INSIDE] += (self.amount-self.oil[INSIDE])*min(.4,travel*.08)
                self.uniformity = float(1/(1+self.oil[INSIDE].std()/self.amount))
        self.level *= math.exp(-dt*(2.85-2.17*thickness))
        np.clip(self.level,-1.55,1.15,out=self.level)
        return travel


class Batch:
    def __init__(self, seed):
        self.seed = seed
        rng = random.Random(seed)
        self.rates = [rng.uniform(.075,.115)/15 for _ in range(COUNT)]
        self.rates[2] = max(self.rates)*1.22
        self.peppers = [Pepper(rng,i) for i in range(COUNT)]
        self.pepper = 0
        self.fed = 0
        self.turns = self.angle = 0.
        self.temp, self.fuel = 43., 0.
        self.cooked = self.stir = self.burn = self.fill = self.spill = 0.
        self.ruined = ""
        self.pot = Pot()
        self.ladle = self.tilt = self.wave = self.jar_wave = 0.
        self.velocity = np.zeros(2)
        self.centre = np.array(POT)
        self.pouring = False
        self.prev = np.zeros(2)
        self.drips = []
        self.overflow = 0.

    @property
    def roasted(self):
        # A burnt face cannot compensate for a raw one.
        return sum(min(h,TARGET) for p in self.peppers for h in p.heat)/(2*COUNT*TARGET)

    def roast(self, dt, lifted=-1, fire=None):
        speed = 1. if fire is None else 1.24*math.sqrt(fire)
        for i,p in enumerate(self.peppers):
            p.lift += (float(i==lifted)-p.lift)*min(1.,dt*10)
            p.turn = max(0.,p.turn-dt*7)
            if not p.off and lifted!=i:
                p.heat[p.side] += self.rates[p.slot]*dt*speed

    def take(self, i):
        p = self.peppers[i]
        p.off |= min(p.heat) >= TARGET
        return p.off

    def advance_pepper(self):
        if not self.peppers[self.pepper].ready:
            return False
        if self.pepper == COUNT-1:
            return True
        self.pepper += 1
        return False

    def sweep(self, radians):
        self.turns = min(self.fed, self.turns + abs(radians) / (math.tau*TURNS))
        if self.fed-self.turns<1e-8:
            self.turns = self.fed

    @property
    def consistency(self):
        return self.pot.amount + .12 * self.cooked

    def cook(self, dt, spoon=None, oil=None):
        if self.ruined:
            return
        if oil is not None and dt:
            self.pot.add(*oil,.072*dt)
        travel = self.pot.move(dt,spoon,self.cooked)
        self.stir = min(3.,max(0.,self.stir-dt)+travel*1.7)
        self.temp = max(20., self.temp + (min(1., self.fuel/3) * 7 - 2.4) * dt/3)
        self.fuel = max(0., self.fuel - dt)
        if self.temp > 88 or (self.temp > 60 and self.stir == 0):
            self.burn = min(5.,self.burn+dt*(2 if self.temp>88 else 1)/3)
        if self.consistency > .82:
            self.ruined = "Премногу масло"
        elif self.stir and 58 <= self.temp <= 82 and self.pot.uniformity>=.78:
            if self.consistency > .73:
                self.pot.oil *= 1.-.012*dt/self.pot.amount
                self.pot.amount -= .012 * dt
            elif self.consistency >= .39:
                self.cooked = min(1., self.cooked + dt/COOK_TIME)

    @property
    def in_pot(self):
        return math.dist(self.centre,POT)<138

    @property
    def on_jar(self):
        return math.dist(self.centre,JAR)<60

    def transfer(self, dt, target, holding, t):
        """Track the wrist in world XZ. A released ladle finishes pouring at the indicated point."""
        if dt <= 0:
            return
        self.pouring = bool(self.ladle and (self.pouring or not holding))
        if self.pouring:
            self.velocity[:] = 0
            self.prev[:] = 0
            holding = False
        else:
            x,z = target
            target = np.array([x+5*math.sin(5.1*t), z+4*math.sin(6.7*t)])
            if self.ladle and math.dist(target,JAR)<68:
                target = .38*target+.62*np.array(JAR)
            follow = 1.-math.exp(-dt*13)
            self.velocity += ((target-self.centre)*10-self.velocity)*follow
            self.centre += self.velocity*dt
        accel = (self.velocity[0]-self.prev[0])/dt
        self.prev = self.velocity.copy()
        self.wave += (-55*self.tilt-7*self.wave-accel*.003)*dt
        self.tilt = max(-1.,min(1.,self.tilt+self.wave*dt))
        x,z = self.centre
        in_pot = self.in_pot
        on_jar = self.on_jar
        self.jar_wave *= math.exp(-dt*4)
        self.pot.move(dt,((x-POT[0])/149,(z-POT[1])/149) if in_pot else None)
        if holding and in_pot:
            take = min(.29-self.ladle,dt*.41,self.pot.liquid)
            self.ladle += take
            self.pot.liquid -= take
        elif self.ladle:
            excess = max(0.,math.hypot(*self.velocity)/540+abs(self.tilt)*.7-1.)
            lost = min(self.ladle,dt*(excess*.30 if holding else .48))
            self.ladle -= lost
            if lost:
                if not holding and on_jar:
                    self.jar_wave = min(.7,self.jar_wave+lost*9)
                    extra = max(0.,self.fill+lost-1.)
                    self.spill += extra
                    self.overflow += extra
                    if extra:
                        a = 1.21*math.sin(t*7.)
                        self.drips.append((JAR[0]+82*math.sin(a),JAR[1]+82*math.cos(a),t,extra))
                    self.fill = min(1.,self.fill+lost)
                elif in_pot:
                    self.pot.liquid += lost
                else:
                    self.spill += lost
                    self.drips.append((x,z,t,lost))
        if not self.ladle:
            self.pouring = False
        if self.fill+self.ladle+self.pot.liquid < .90:
            self.ruined = "Премногу истури"

    @property
    def flakes(self):
        return round(100*sum(1-p.clean for p in self.peppers)/COUNT)

    @property
    def pits(self):
        return sum(len(p.seeds)-len(p.picked) for p in self.peppers)

    @property
    def brown(self):
        excess=sum(min(1.,max(0.,(h-1.04)/.44)) for p in self.peppers for h in p.heat)
        return min(100,round(100*excess/(2*COUNT)+20*self.burn))

    @property
    def quality(self):
        error = sum(min(1., max(0., abs(h-.92)-.12)) for p in self.peppers for h in p.heat)
        return max(1, round(100 - 6*error - self.flakes - self.pits - 4*self.burn - 40*self.spill
                            - 35*abs(self.consistency-.56) - 100*abs(self.fill-.95)))

    @classmethod
    def fixture(cls, seed, stage):
        b = cls(seed)
        for i,p in enumerate(b.peppers):
            if stage:
                p.off = True
                p.heat = [.87,.98]
            if stage>=2:
                p.removed = set(range(20))
                if i%2:
                    p.removed.remove(4)
                p.picked = set(range(len(p.seeds)))
                p.core = True
            if stage>=3:
                p.fed = True
        if stage>=3:
            b.fed = b.turns = COUNT
        if stage>=4:
            b.pot.oil[INSIDE] = b.pot.amount = .44
            b.pot.uniformity = 1.
            b.cooked = 1.
        if stage>=5:
            b.fill = .95
        return b


class Spread:
    """Coverage and thickness along uninterrupted strokes of the knife, in slice coordinates."""
    z,x = np.mgrid[-120:120:2,-180:180:2].astype("f")
    crumb = (np.abs(x/163)**3 + np.abs(z/106)**2.63) <= 1

    def __init__(self):
        self.mask = np.zeros_like(self.x,dtype=np.uint8)
        self.previous = None
        self.coverage = 0.

    def stroke(self,point):
        if point is not None:
            x,z = self.previous or point
            dx,dz = point[0]-x,point[1]-z
            t = np.clip(((self.x-x)*dx+(self.z-z)*dz)/max(1.,dx*dx+dz*dz),0,1)
            distance = np.hypot(self.x-x-t*dx,self.z-z-t*dz)
            deposit = np.clip((37.-distance)*23,0,255).astype(np.uint8)
            np.maximum(self.mask,deposit,out=self.mask)
            self.coverage = float(np.mean(self.mask[self.crumb]>128))
        self.previous = point
