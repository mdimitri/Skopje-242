"""Market counter collision and daytime pedestrian poses for installed Ultra rows."""
import math
from texts import TXT
import vehicles
import marketmoves


def stall(row, side, i, hour, t):
    seed = (row*83 + i*37 + side*17 + row*i*3) % 997
    phase = t+seed*1.37
    seller = (0,1,16,7,8,17,24,47,51,58,60,63,67,69,74)[(seed ^ (seed>>3))%15]
    density = min(1., (hour-7)/2, (19-hour)/2)
    buyer = (1,3,7,13,2,0,16,18,19,45,49,53,56,58,64,69,75)[(seed//3)%17] if (seed*31%100+.5)/100 <= density else None
    direction = 1 if phase%8<4 else -1
    step = min(1.6,phase%4)
    return seller,buyer,phase,direction,step


def update(sim, fx, fz):
    """Keep one audible exchange at a time, even where several markets overlap."""
    hour, now = sim.clock.hour, sim.sim_t
    if not 7 <= hour < 19:
        sim.market_reply = None
        return
    if now < getattr(sim, "market_next", 0):
        return
    sim.market_next = now + .75
    frequency = getattr(sim, 'speech_freq', 1.)
    reply = getattr(sim, "market_reply", None)
    sim.market_reply = None
    if reply:
        row, side, i, line = reply
    else:
        nearby = []
        for row,(x,z,a,n,small) in enumerate(sim.w.market_rows):
            u = (fx-x)*math.cos(a)+(fz-z)*math.sin(a)
            i = max(0,min(n-1,round((u/1.3+n-1)/2)))
            u = (2*i+1-n)*1.3
            if math.hypot(x+u*math.cos(a)-fx,z+u*math.sin(a)-fz)<19:
                nearby.append((row,i))
        if not nearby:
            return
        row,i = sim.rng.choice(nearby)
        side = 1 if sim.w.market_rows[row][4] else sim.rng.choice((-1,1))
    x,z,a,n,small = sim.w.market_rows[row]
    seller,buyer,phase,direction,step = stall(row,side,i,hour,now)
    u = (2*i+1-n)*1.3
    v = .54 if small else side*2.08
    x,z = x+u*math.cos(a)-v*math.sin(a),z+u*math.sin(a)+v*math.cos(a)
    if math.hypot(x-fx,z-fz)>22:
        return
    if not reply:
        # A nearby passer-by can heckle the stall instead of starting another exchange.
        walkers = [p for p in sim.peds.list if p.mode=="walk" and math.hypot(p.x-x,p.y-z)<8
                   and math.hypot(p.x-fx,p.y-fz)<22 and vehicles.PED_IDS[p.arch] not in vehicles.CHILDREN]
        if walkers and sim.rng.random()<.22:
            p = sim.rng.choice(walkers)
            sim.ev("shout",text=sim.rng.choice(ASIDES),x=p.x,y=p.y,who=vehicles.ped_who(p))
            sim.market_next = now + max(3.6,5/frequency)
            return
        if buyer is not None and sim.rng.random()<.65:
            line,answer = sim.rng.choice(BARGAINS)
            sim.market_reply = row,side,i,answer
        else:
            line = sim.rng.choice(CALLS)
    shopping = bool(sim.market_reply)
    arch = buyer if shopping else seller
    du = direction*(step-.8) if shopping else 0
    dv = side*(-1.14 if shopping else .78)
    who = vehicles.PED_NAMES[arch]+"#"+str(800000+row*1000+100*side+2*i+shopping)
    sim.ev("shout",text=line,x=x+du*math.cos(a)-dv*math.sin(a),
           y=z+du*math.sin(a)+dv*math.cos(a),who=who)
    sim.market_next = now + (3.4 if shopping else max(3.6,sim.rng.uniform(5,8)/frequency))


CALLS = (TXT("markets.0001"), TXT("markets.0002"), TXT("markets.0003"), TXT("markets.0004"),
         TXT("markets.0005"), TXT("markets.0006"), TXT("markets.0007"), TXT("markets.0008"))
BARGAINS = ((TXT("markets.0009"),TXT("markets.0010")), (TXT("markets.0011"),TXT("markets.0012")),
            (TXT("markets.0013"),TXT("markets.0014")), (TXT("markets.0015"),TXT("markets.0016")),
            (TXT("markets.0017"),TXT("markets.0018")), (TXT("markets.0019"),TXT("markets.0020")),
            (TXT("markets.0021"),TXT("markets.0022")), (TXT("markets.0023"),TXT("markets.0024")))
ASIDES = (TXT("markets.0025"), TXT("markets.0026"), TXT("markets.0027"), TXT("markets.0028"),
          TXT("markets.0029"), TXT("markets.0030"))


def counters(world):
    rings = list(getattr(world, "market_supplies", ()))
    for x,z,a,n,small in world.market_rows:
        c,s = math.cos(a),math.sin(a)
        for side in ((1,) if small else (-1,1)):
            v = .54 if small else side*2.08
            length = n*1.3-.04
            ring = [(x+c*u-s*w,z+s*u+c*w) for u,w in
                    ((-length,v-.47),(length,v-.47),(length,v+.47),(-length,v+.47))]
            rings.append(ring)
    for ring in rings:
        for (ax,az),(bx,bz) in zip(ring,ring[1:]+ring[:1]):
            for i in range(math.floor(min(ax,bx)/world.cg),math.floor(max(ax,bx)/world.cg)+1):
                for j in range(math.floor(min(az,bz)/world.cg),math.floor(max(az,bz)/world.cg)+1):
                    world.cgrid.setdefault((i,j),[]).append((ax,az,bx,bz))


def crowd(renderer, rect, hour, t, peds, shadows):
    if not 7 <= hour < 19:
        return
    world = renderer.w
    px,_,pz = renderer.frustum.p
    near = []
    for row,(x,z,a,n,small) in enumerate(world.market_rows):
        if (x-px)**2+(z-pz)**2 > (58+n*1.3)**2:
            continue
        c,s = math.cos(a),math.sin(a)

        def person(u,v,h,arch,frame,slot):
            xx,zz = x+c*u-s*v,z+s*u+c*v
            if (xx-px)**2+(zz-pz)**2 > 58**2 or not renderer._in(xx,zz,rect,1.):
                return
            y = world.ground_y(xx,zz)
            distance = (xx-px)**2+(zz-pz)**2
            types = getattr(world,"market_types",())
            produce = not types or types[row] not in ("flowers","carsija")
            if produce and not slot%2 and types:
                cx,cz = xx+s*side*.78,zz-c*side*.78
                if (cx-px)**2+(cz-pz)**2 <= 17**2:
                    y = world.th(cx,cz)+.30
            if distance < 10**2 and frame==12:
                choice = (row*7+side*3+i+5*int(phase//4))%len(marketmoves.SELL)
                if not produce:
                    choice = (4,5,6,7,8,9,10,11,12,13)[choice%10]
                progress = phase%4/4
                if slot%2:
                    choice += len(marketmoves.SELL)
                    progress = (phase%4-1.6)/2.4
                pose = marketmoves.BASE+choice*marketmoves.STEPS+int(progress*marketmoves.STEPS)
                near.append((distance,len(peds),pose))
            peds.append((xx,y,zz,a+h,arch,(row+slot+side)%3,frame,(row+slot)%4,0.,y,None,None,-1,None,
                         ("market",row,side,slot)))
            shadows.append((xx,zz,a+h,.14,.24,60,y,1.75))

        for side in ((1,) if small else (-1,1)):
            v = .54 if small else side*2.08
            for i in range(n):
                u = (2*i+1-n)*1.3
                seller,arch,phase,direction,step = stall(row,side,i,hour,t)
                # Reach for the scales, then turn back to the aisle.
                person(u,v+side*.78,-side*math.pi/2+.18*math.sin(phase),
                       seller,12,2*i)
                if arch is None:
                    continue
                # Each customer browses a stretch of counter, pausing at both ends.
                walking = step<1.6
                h = (0 if direction>0 else math.pi) if walking else side*math.pi/2
                frame = renderer._gait(arch,step,False,True) if walking else 12
                person(u+direction*(step-.8),v-side*1.14,h,arch,frame,2*i+1)
    # Limit dynamic skinning to the six closest stationary performers.
    for _,index,pose in sorted(near)[:6]:
        ped = peds[index]
        peds[index] = ped[:6]+(pose,)+ped[7:]
