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
    direction = 1 if phase%12<6 else -1
    step = min(.9,phase%6)+max(0.,phase%6-5.1)
    return seller,buyer,phase,direction,step


def approach(direction,step):
    # Step diagonally out of the aisle and turn towards the packing board.
    u = step-.9
    return direction*u, marketmoves.DISTANCE+.38*abs(u)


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
    du,offset = approach(direction,step) if shopping else (0,-marketmoves.DISTANCE)
    dv = -side*offset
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
            if close and (slot%2==0 or not walking):
                y = board_base + (.1 if slot%2 else .3)
            if distance < 10**2 and not walking:
                pair.append((len(peds),choice+(slot%2)*len(marketmoves.SELL)))
            peds.append((xx,y,zz,a+h,arch,(row+slot+side)%3,frame,(row+slot)%4,0.,y,None,None,-1,None,
                         ("market",row,side,slot)))
            shadows.append((xx,zz,a+h,.14,.24,60,y,1.75))

        types = getattr(world,"market_types",())
        produce = not types or types[row] not in ("flowers","carsija")
        for side in ((1,) if small else (-1,1)):
            v = .54 if small else side*2.08
            for i in range(n):
                u = (2*i+1-n)*1.3
                cx,cz = x+c*u-s*v,z+s*u+c*v
                distance = (cx-px)**2+(cz-pz)**2
                if distance > 60**2:
                    continue
                close = distance <= 17**2 and bool(types)
                if close:
                    board_base = world.th(cx,cz)
                seller,arch,phase,direction,step = stall(row,side,i,hour,t)
                walking = step!=.9
                choice = (row*7+side*3+i+5*int(phase//6))%len(marketmoves.SELL)
                if not produce:
                    choice = (4,5,6,7,8,9,10,11,12,13)[choice%10]
                if arch is None and choice in (7,8,9):
                    choice = 6
                pair = []
                person(u,v+side*marketmoves.DISTANCE,-side*math.pi/2,seller,12,2*i)
                if arch is not None:
                    du,offset = approach(direction,step)
                    turn = min(1.,abs(step-.9)/.34)
                    h = side*math.pi/2*(1-direction*turn)
                    frame = renderer._gait(arch,step,False,True) if walking else 12
                    person(u+du,v-side*offset,h,arch,frame,2*i+1)
                if pair:
                    tick = round((phase%6-.9)/4.2*(marketmoves.STEPS-1))
                    near.append((distance,pair,tick))
    # Keep both ends of a transaction on the same tick and detail level.
    for _,pair,tick in sorted(near)[:3]:
        for index,clip in pair:
            ped = peds[index]
            frame = marketmoves.BASE+clip*marketmoves.STEPS+tick
            peds[index] = ped[:6]+(frame,)+ped[7:]
