"""Market counter collision and daytime pedestrian poses for installed Ultra rows."""
import math
import sys
from frame_native import install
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
    if getattr(sim,"mode",None)=="foot":
        avoid_people(sim)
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
    types = getattr(world,"market_types",())
    for row,(x,z,a,n,small) in enumerate(world.market_rows):
        c,s = math.cos(a),math.sin(a)
        for side in ((1,) if small else (-1,1)):
            v = .54 if small else side*2.08
            def box(u,v,du,dv):
                rings.append([(x+c*r-s*q,z+s*r+c*q) for r,q in
                              ((u-du,v-dv),(u+du,v-dv),(u+du,v+dv),(u-du,v+dv))])
            # 2.53 x .95 m metal lips at 2.60 m pitch. Gaps are narrower than a foot.
            box(0,v-.0125*side,n*1.3-.035,.4875)
            if not types or types[row].startswith("street"):
                continue
            for i in range(n):
                u = (2*i+1-n)*1.3
                for post in ((u-1.26,u+1.26) if i==n-1 else (u-1.26,)):
                    box(post,1.73 if small else side*3.23,.038,.038)
                    if not small:
                        box(post,side*1.58,.038,.038)
            if not small and types[row] in ("bunjakovec","cair") and types.index(types[row])==row:
                for end in (-1,1):
                    box(end*n*1.3,side*1.52,.115,.115)
                    box(end*n*1.3,side*2.4,.03,.77)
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
    from marketart import row_bays
    cache = getattr(renderer, "market_rows", {})
    near = []
    for row,(x,z,a,n,small) in enumerate(world.market_rows):
        if (x-px)**2+(z-pz)**2 > (82+n*1.3)**2:
            continue
        c,s = math.cos(a),math.sin(a)

        def person(u,v,h,arch,frame,slot):
            xx,zz = x+c*u-s*v,z+s*u+c*v
            if (xx-px)**2+(zz-pz)**2 > 82**2:
                return
            y = world.ground_y(xx,zz)
            if not renderer._in(xx,zz,rect,1.,y):
                return
            if bays is not None:
                blend = min(1.,abs(step-.9)/.75) if slot%2 else 0.
                y = (board_base+(.1 if slot%2 else .3))*(1-blend)+y*blend
            if distance < 10**2 and not walking:
                pair.append((len(peds),choice+(slot%2)*len(marketmoves.SELL),a+h))
            # Eyes follow passing customers between transactions.
            look = .16*math.sin(phase*1.1+slot)*math.sin(math.pi*(phase%6)/6)
            peds.append((xx,y,zz,a+h+(0 if walking else look),arch,(row+slot+side)%3,frame,(row+slot)%4,0.,y,None,None,-1,None,
                         ("market",row,side,slot)))
            shadows.append((xx,zz,a+h,.14,.24,60,y,1.75))

        types = getattr(world,"market_types",())
        # Stagger aisle visitors between rows. They turn around before reaching the gates.
        for slot,u,v,h,arch,speed in browsers(row,n,small,hour,t):
            xx,zz = x+c*u-s*v,z+s*u+c*v
            if (xx-px)**2+(zz-pz)**2<82**2:
                gy = world.ground_y(xx,zz)
                if not renderer._in(xx,zz,rect,1.,gy):
                    continue
                frame = renderer._gait(arch,t*speed,False,True) if speed else 12
                peds.append((xx,gy,zz,a+h,arch,row%3,frame,slot%4,0.,gy,None,None,-1,None,
                             ("aisle",row,0,slot)))
                shadows.append((xx,zz,a+h,.14,.24,60,gy,1.75))
        produce = not types or types[row] not in ("flowers","carsija")
        bays = row_bays(world,row,cache) if types else None
        for side in range(1 if small else -1,2,2):
            v = .54 if small else side*2.08
            for i in range(n):
                u = (2*i+1-n)*1.3
                if bays is not None:
                    bay = bays[i if small or side < 0 else n+i]
                    cx,cz,board_base = bay[1],bay[3],bay[2]-.1
                else:
                    cx,cz = x+c*u-s*v,z+s*u+c*v
                distance = (cx-px)**2+(cz-pz)**2
                if distance > 84**2:
                    continue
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
        if hasattr(renderer,"market_tick"):
            tick = renderer.market_tick(peds,pair,tick)
            if tick is None:
                continue
        for index,clip,heading in pair:
            ped = peds[index]
            frame = marketmoves.BASE+clip*marketmoves.STEPS+tick
            peds[index] = ped[:3]+(heading,)+ped[4:6]+(frame,)+ped[7:]

def browsers(row,n,small,hour,t):
    """One shopper per section of the aisle with a short look towards each end stall."""
    if not 7.25<=hour<18.75 or n<3:
        return
    sections = max(1,n//5)
    width = n*2.6/sections
    for i in range(sections):
        length = width-1.6
        speed = .78+.11*((row+3*i)%5)
        walk = length/speed
        phase = (t+17.9*row+6.6*i)%(2*(walk+2.6))
        direction = 1 if phase<walk+2.6 else -1
        phase %= walk+2.6
        u = (i+.5)*width-n*1.3+direction*(min(walk,phase)*speed-length*.5)
        turn = max(0.,(phase-walk)/2.6)
        angle = math.pi*(0 if direction>0 else 1)+math.pi*turn*turn*(3-2*turn)
        yield i,u,(-1.32 if small else 0.),angle,(0,3,7,16,19,45,58)[(row+i)%7],speed if phase<walk else 0.


def avoid_people(sim):
    """Use the same time and row coordinates as the rendered actors."""
    p = sim.walker
    initial = p.x,p.y
    for row,(x,z,a,n,small) in enumerate(sim.w.market_rows):
        if math.hypot(p.x-x,p.y-z)>n*1.3+5:
            continue
        c,s = math.cos(a),math.sin(a)
        def avoid(u,v):
            dx,dy = p.x-x-c*u+s*v,p.y-z-s*u-c*v
            d = math.hypot(dx,dy)
            if d<.55 and abs(p.az-sim.w.ground_y(p.x-dx,p.y-dy))<1.6:
                if d<.001:
                    dx,dy,d = c*.001,s*.001,.001
                p.x += dx*(.55-d)/d
                p.y += dy*(.55-d)/d
        for _,u,v,*_ in browsers(row,n,small,sim.clock.hour,sim.sim_t):
            avoid(u,v)
        for side in ((1,) if small else (-1,1)):
            v = .54 if small else side*2.08
            for i in range(n):
                u = (2*i+1-n)*1.3
                if abs((p.x-x)*c+(p.y-z)*s-u)>1.6:
                    continue
                avoid(u,v+side*marketmoves.DISTANCE)
                _,buyer,_,direction,step = stall(row,side,i,sim.clock.hour,sim.sim_t)
                if buyer is not None:
                    du,offset = approach(direction,step)
                    avoid(u+du,v-side*offset)
    if initial != (p.x,p.y):
        p.push_out(sim.w)


install(sys.modules[__name__])
