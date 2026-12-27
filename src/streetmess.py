"""Short local simulation of loose waste, tyre transfers and street washing."""
from collections import deque
import math
import random

import vehicles


def push(w, pieces, truck, reach, dt):
    c, s = math.cos(truck.h), math.sin(truck.h)
    for i in range(len(pieces)-1, -1, -1):
        x, gy, y, size, angle, kind = pieces[i]
        dx, dy = x-truck.x, y-truck.y
        forward, side = dx*c+dy*s, dy*c-dx*s
        if not (3.55 <= forward <= 5.9 and -.94 <= side <= reach+.8):
            continue
        if kind%2:
            size -= dt*1.25
            if size < .055:
                pieces.pop(i)
                continue
        else:
            d = min(reach+.81-side, dt*(5.2 if kind == 2 else 9.))
            u, v = x+d*(.22*c-s), y+d*(.22*s+c)
            if w._asphalt(u,v):
                x, y, angle = u, v, angle+310*d
            else:
                continue
        pieces[i] = x, w.ground_y(x,y), y, size, angle, kind


class Mess:
    def __init__(self):
        self.loads = {}
        self.drops = deque(maxlen=84)
        self.tracks = deque(maxlen=160)
        self.rng = random.Random(217)
        self.wet = deque(maxlen=32)

    def update(self, g, dt, fx, fy):
        sim, t, w = g.sim, g.t, g.sim.w
        while self.drops and self.drops[0][0]+160 < t:
            self.drops.popleft()
        while self.tracks and self.tracks[0][0]+48 < t:
            self.tracks.popleft()
        while self.wet and self.wet[0][0]+12 < t:
            self.wet.popleft()
        if getattr(sim.peds,"raining",False):
            for piece in list(self.drops):
                piece[3] -= dt*.008
                if piece[3]<.055:
                    self.drops.remove(piece)
        for truck, (reach, _) in g.wash.active.items():
            for i in g.near(truck.x-12,truck.y-12,truck.x+12,truck.y+12):
                st = g.sites[i]
                if "_spill" not in st:
                    from garbage import spill
                    st["_spill"] = spill(w,st)
                push(w,st["_spill"],truck,reach,dt)
            c, s = math.cos(truck.h), math.sin(truck.h)
            for group in (self.drops, self.tracks):
                for piece in list(group):
                    dx, dy = piece[1]-truck.x, piece[2]-truck.y
                    if 3.55 < dx*c+dy*s < 6 and -1 < dy*c-dx*s < reach+.86:
                        group.remove(piece)
        rig = vehicles.RIGS[vehicles.TRACTOR]
        live = set()
        for b in (*sim.traffic.cars, *sim.bodies):
            if abs(b.x-fx) > 125 or abs(b.y-fy) > 125:
                continue
            if b.kind == vehicles.TRACTOR:
                key = id(b)
                live.add(key)
                h = b.trh if b.trh is not None else b.h
                x = b.x+math.cos(b.h)*rig.hitch-math.cos(h)*rig.length
                y = b.y+math.sin(b.h)*rig.hitch-math.sin(h)*rig.length
                last = self.loads.setdefault(key,[x,y,0.,self.rng.uniform(2,7),0])
                dist = math.hypot(x-last[0],y-last[1])
                last[0:2] = x,y
                last[2] += min(dist,2.)*(1+3*abs(math.sin(h-b.h))+abs(b.pitch or 0)*6)
                if last[2] >= last[3] and last[4] < 16 and w._asphalt(x,y):
                    last[2:4] = 0., self.rng.uniform(7.,19.)
                    last[4] += 1
                    size = self.rng.uniform(.13,.33)
                    offset = self.rng.uniform(-.6,.6)
                    self.drops.append([t,x-math.sin(h)*offset,y+math.cos(h)*offset,size,h])
            elif self.drops and abs(b.x-fx)+abs(b.y-fy) < 90:
                c, s = math.cos(b.h), math.sin(b.h)
                for drop in reversed(self.drops):
                    if t-drop[0] < .6 or abs(drop[1]-b.x)>4 or abs(drop[2]-b.y)>4:
                        continue
                    dx, dy = drop[1]-b.x, drop[2]-b.y
                    side = dy*c-dx*s
                    if abs(dx*c+dy*s) > 1 or abs(abs(side)-.42*vehicles.DIMS[b.kind][1]) > drop[3]+.09:
                        continue
                    if drop[3] > .085:
                        self.tracks.append([t,drop[1],drop[2],b.h])
                        drop[3] *= .64
                    break
        for key in self.loads.keys()-live:
            del self.loads[key]

    def draw(self, g, rl, V, ground, fx, fy):
        def mark(x,y,size,col,dy=.044):
            h = ground(x,y)+dy
            rl.draw_cylinder_ex(V(x,h,y),V(x,h+.014,y),size,size*.88,8,col)
        brown = rl.Color(88,53,24,255)
        for born,x,y,size,h in self.drops:
            if abs(x-fx)+abs(y-fy) > 110:
                continue
            age = g.t-born
            if age < .8:
                lift = max(0.,1.43-4.9*age*age,.16-10*(age-.67)**2)
                rl.draw_sphere(V(x,ground(x,y)+size*.53+lift,y),size*.55,brown)
            if age >= .54:
                for i in range(7):
                    a = h+i*2.39
                    d = size*i*.26*min(1.,(age-.54)*6)
                    mark(x+d*math.cos(a),y+d*math.sin(a),size*(.76-i*.1),brown)
                if age < 50 and abs(x-fx)+abs(y-fy)<22:
                    g._flies(rl,V,x,y,ground(x,y)+.14,g.t,int(born),.63)
        for born,x,y,h in self.tracks:
            for i in range(10):
                mark(x+i*.16*math.cos(h),y+i*.16*math.sin(h),.093-i*.006,brown)
        for born,x,y in self.wet:
            mark(x,y,.28,rl.Color(72,92,104,int(120*(1-(g.t-born)/12))))
