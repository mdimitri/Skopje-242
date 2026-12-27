"""Water and foam transport on the car, in flight and across the sloped concrete."""
import math
import numpy as np
import pyray as rl

V = rl.Vector3


class Floor:
    # 7.2 cm per cell, x along the car, z across the two drainage channels.
    def __init__(self):
        self.depth = np.zeros((224,224,2),np.float32)
        self.pixels = np.zeros((224,224,4),np.uint8)
        self.drain = 0.
        self.damp = np.zeros((224,224),np.float32)
        self.rows = np.arange(224)
        self.down = self.rows + np.sign(np.where(self.rows<112,89,134)-self.rows)

    def land(self, points, payload):
        if len(points):
            x,z = ((np.asarray(points)[:,[0,2]]*14)+112).astype(int).T
            np.add.at(self.depth,(z.clip(0,223),x.clip(0,223)),payload)

    def step(self, dt):
        a = self.depth
        # The detergent spreads more slowly than clear water. Both run towards the grates.
        left = min(.1,dt)
        while left > 0:
            t = min(1/30,left)
            left -= t
            q = a*(t*np.array([6.,2.],np.float32))
            a[:-1] += q[1:]-q[:-1]
            a[1:] += q[:-1]-q[1:]
            a[:,:-1] += q[:,1:]-q[:,:-1]
            a[:,1:] += q[:,:-1]-q[:,1:]
            q = a*(t*8)
            a -= q
            # Adjacent rows converge at the drains.
            for lo,hi in ((0,89),(90,112),(112,134),(135,224)):
                a[self.down[lo:hi]] += q[lo:hi]
            # Each drain row gets its own flow as well as both neighbours.
            for row in (89,134):
                a[row] += q[row]
                channel = a[row,70:154]
                self.drain = self.drain*math.exp(-t*1.6)+float(channel.sum())*t*.34
                channel *= 1-t*17
                # The grate ends at x = ±3 m. Spills beyond it run along the slope.
                for strip in (a[row,:71],a[row,153:][::-1]):
                    flux = strip[:-1]*t*10
                    strip[:-1] -= flux
                    strip[1:] += flux
            self.damp *= 1-t*.065
            np.maximum(self.damp,np.minimum(1,a[:,:,0]*2.8),out=self.damp)
            a *= 1-t*.115
            a[:,:,1] *= np.maximum(0,1-t*(.11+a[:,:,0]*.42))
        self.pixels[:,:,2] = self.damp*255
        self.pixels[:,:,:2] = np.minimum(255,a*255)


class Spray:
    def __init__(self):
        self.floor = Floor()
        self.rng = np.random.default_rng()
        self.pos = self.vel = np.empty((0,3))
        self.soap = self.life = np.empty(0)
        self.clock = self.fraction = self.dislodged = 0.

    def emit(self, points, velocity, foam):
        self.pos = np.vstack((self.pos,points))
        self.vel = np.vstack((self.vel,velocity))
        self.soap = np.append(self.soap,foam)
        self.life = np.append(self.life,np.zeros(len(points)))

    def step(self, dt, aim, normal, firing, soap, runoff, stripped=0.):
        dt = min(.1,dt)
        self.clock += dt
        rng = self.rng
        if firing:
            self.fraction += dt*(215 if soap else 370)
            count = int(self.fraction)
            self.fraction -= count
            n = np.array([normal.x,normal.y,normal.z])
            hit = np.array([aim.x,aim.y,aim.z])
            v = rng.normal(size=(count,3))
            v -= (v@n)[:,None]*n
            speed = rng.uniform(.25,1.8,(count,1))
            self.emit(hit+n*.035+v*.046,(v+n*speed)*(.75 if soap else 1.45),np.full(count,float(soap)))
            # The jet removes a measured amount of the actual foam at contact.
            self.dislodged += min(300*dt,stripped*3)
            count = int(self.dislodged)
            if count:
                self.dislodged -= count
                tangent = rng.normal(0,1.35,(count,3))
                tangent -= (tangent@n)[:,None]*n
                kick = tangent+n*rng.uniform(1.3,3.8,(count,1))
                self.emit(hit+n*.045+tangent*.049,kick,rng.uniform(.56,1.,count))
        if runoff is not None:
            pts, suds = runoff
            self.emit(pts,rng.normal(0,.085,pts.shape),suds)
        self.life += dt
        # Air drag keeps shed suds hanging longer than water droplets.
        self.vel *= np.exp(-dt*(1.7+3.1*self.soap[:,None]))
        self.vel[:,1] -= 9.81*dt
        self.pos += self.vel*dt
        landed = self.pos[:,1]<=.012
        bounce = landed & (self.vel[:,1]<-2.9) & (self.soap<.23)
        self.pos[bounce,1] = .014
        self.vel[bounce,1] *= -.19
        self.vel[bounce,::2] *= .57
        landed &= ~bounce
        f = self.soap[landed]
        self.floor.land(self.pos[landed],np.column_stack((.44-.3*f,.63*f)))
        keep = ~landed & (self.life<5.)
        self.pos,self.vel = self.pos[keep],self.vel[keep]
        self.life,self.soap = self.life[keep],self.soap[keep]
        self.floor.step(dt)

    def draw(self, tip, aim, firing, soap):
        if firing:
            # Fine filaments at the nozzle fan out into individually travelling beads.
            axis = rl.vector3_subtract(aim,tip)
            side = rl.vector3_normalize(rl.vector3_cross_product(axis,V(0,1,0)))
            up = rl.vector3_normalize(rl.vector3_cross_product(side,axis))
            for i in range(46):
                t = (self.clock*(4+i%4)+i*.618)%1
                a = i*2.4+self.clock*3
                r = (.014+t*(.13 if soap else .083))*(.2+.8*(i%9)/8)
                delta = rl.vector3_add(rl.vector3_scale(side,r*math.sin(a)),rl.vector3_scale(up,r*.48*math.cos(a)))
                end = rl.vector3_add(rl.vector3_lerp(tip,aim,t),delta)
                start = rl.vector3_lerp(end,tip,.18 if soap else .49)
                rl.draw_line_3d(start,end,(233,249,255,177 if soap else 115))
                if soap:
                    rl.draw_sphere_ex(end,.009+.019*t,3,4,(242,248,255,183))
            rl.draw_cylinder_ex(tip,aim,.007,.034 if soap else .015,7,(218,242,255,150))
        for i,(p,v,f) in enumerate(zip(self.pos,self.vel,self.soap)):
            if f>.23:
                rl.draw_sphere_ex(V(*p),.012+.006*(i%4),3,4,(241,248,255,195))
            else:
                rl.draw_line_3d(V(*p),V(*(p-v*.019)),(199,231,255,185))
