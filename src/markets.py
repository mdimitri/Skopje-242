"""Market counter collision and daytime pedestrian poses for installed Ultra rows."""
import math


def counters(world):
    for x,z,a,n,small in world.market_rows:
        c,s = math.cos(a),math.sin(a)
        for side in ((1,) if small else (-1,1)):
            v = .54 if small else side*2.08
            length = n*1.3-.04
            ring = [(x+c*u-s*w,z+s*u+c*w) for u,w in
                    ((-length,v-.47),(length,v-.47),(length,v+.47),(-length,v+.47))]
            for (ax,az),(bx,bz) in zip(ring,ring[1:]+ring[:1]):
                for i in range(math.floor(min(ax,bx)/world.cg),math.floor(max(ax,bx)/world.cg)+1):
                    for j in range(math.floor(min(az,bz)/world.cg),math.floor(max(az,bz)/world.cg)+1):
                        world.cgrid.setdefault((i,j),[]).append((ax,az,bx,bz))


def crowd(renderer, rect, hour, t, peds, shadows):
    if not 7 <= hour < 19:
        return
    density = min(1., (hour-7)/2, (19-hour)/2)
    world = renderer.w
    px,_,pz = renderer.frustum.p
    for row,(x,z,a,n,small) in enumerate(world.market_rows):
        if (x-px)**2+(z-pz)**2 > (58+n*1.3)**2:
            continue
        c,s = math.cos(a),math.sin(a)

        def person(u,v,h,arch,frame,slot):
            xx,zz = x+c*u-s*v,z+s*u+c*v
            if (xx-px)**2+(zz-pz)**2 > 58**2 or not renderer._in(xx,zz,rect,1.):
                return
            y = world.ground_y(xx,zz)
            peds.append((xx,y,zz,a+h,arch,(row+slot+side)%3,frame,(row+slot)%4,0.,y,None,None,-1,None,
                         ("market",row,side,slot)))
            shadows.append((xx,zz,a+h,.14,.24,60,y,1.75))

        for side in ((1,) if small else (-1,1)):
            v = .54 if small else side*2.08
            for i in range(n):
                u = (2*i+1-n)*1.3
                seed = (row*83 + i*37 + side*17 + row*i*3) % 997
                # Reach for the scales, then turn back to the aisle.
                phase = t+seed*1.37
                person(u,v+side*.78,-side*math.pi/2+.18*math.sin(phase),
                       (0,1,16,7,8,17,24)[seed%7],4 if phase%6<1.2 else 12,2*i)
                if (seed*31%100+.5)/100 > density:
                    continue
                # Each customer browses a stretch of counter, pausing at both ends.
                arch = (1,3,7,13,2,0,16,18,19)[(seed//3)%9]
                cycle = phase%8
                direction = 1 if cycle<4 else -1
                step = min(1.6,cycle%4)
                walking = step<1.6
                h = (0 if direction>0 else math.pi) if walking else side*math.pi/2
                frame = renderer._gait(arch,step,False,True) if walking else 12
                person(u+direction*(step-.8),v-side*1.14,h,arch,frame,2*i+1)
