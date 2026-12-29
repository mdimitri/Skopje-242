"""Extra residential bays for already baked worlds. Keep old parking indices intact."""
import math
import random

import vehicles
from roadwidth import has_sidewalk, lane_bounds, lane_count


def footprint(q):
    x,y,h,_,kind = q
    c,s = math.cos(h),math.sin(h)
    return x,y,c,s,vehicles.HALF_L[kind],vehicles.HALF_W[kind]


def overlaps(a,b):
    x,y,c,s,l,w = a
    u,v,f,g,m,n = b
    dx,dy = u-x,v-y
    co,si = abs(c*f+s*g),abs(s*f-c*g)
    return (abs(dx*c+dy*s)<l+m*co+n*si+.42 and abs(dy*c-dx*s)<w+n*co+m*si+.32
            and abs(dx*f+dy*g)<m+l*co+w*si+.42 and abs(dy*f-dx*g)<n+w*co+l*si+.32)


def clear(world,box):
    x,y,c,s,l,w = box
    for a,b,r,*_ in world.points_near(x,y,5):
        dx,dy = a-x,b-y
        if abs(dx*c+dy*s)<l+r+.2 and abs(dy*c-dx*s)<w+r+.2:
            return False
    # Clip each wall segment against the car in car-local space.
    for a,b,u,v in world.edges_near(x,y,4):
        if max(a,u)<x-4 or min(a,u)>x+4 or max(b,v)<y-4 or min(b,v)>y+4:
            continue
        dx,dy = a-x,b-y
        lo,hi = 0.,1.
        for p,d,r in ((dx*c+dy*s,(u-a)*c+(v-b)*s,l+.42),
                      (dy*c-dx*s,(v-b)*c-(u-a)*s,w+.42)):
            if abs(d)<1e-8:
                if abs(p)>r:
                    break
                continue
            left,right = (-r-p)/d,(r-p)/d
            lo,hi = max(lo,min(left,right)),min(hi,max(left,right))
            if lo>hi:
                break
        else:
            return False
    return True


def generate(world):
    from actors import _bld_top
    # Share the flight collision index rather than treating fences as homes.
    _bld_top(world,0.,0.)
    cars,stops = {},{}
    def cell(x,y):
        return int(x//24),int(y//24)
    def around(grid,x,y):
        i,j = cell(x,y)
        for a in range(i-1,i+2):
            for b in range(j-1,j+2):
                yield from grid.get((a,b),())
    for q in world.parked:
        cars.setdefault(cell(*q[:2]),[]).append(footprint(q))
    for st in getattr(world,"bus_stops",()):
        for x,y in (st[:2],st[4:6]):
            stops.setdefault(cell(x,y),[]).append((x,y))
    result = []
    for e in world.edges:
        if (e["cls"] not in ("residential","living_street") or not e["drive"] or e["len"]<30
                or e.get("bridge") or e.get("tunnel") or e.get("lane_taper") or e.get("candidate_taper")
                or e.get("candidate_shifts") or any(e.get("taper",())) or e["w"]<5.6):
            continue
        rng = random.Random(242007+e["i"])
        sides = [d for d in (1,-1) if has_sidewalk(e,d) and (d==1 or not e["ow"])]
        rng.shuffle(sides)
        row_start = len(result)
        for side in sides:
            if e["w"]<7.5 and len(result)>row_start:
                break
            lo,hi = lane_bounds(e,side)
            lane = (hi-lo)/lane_count(e,side)
            angle = rng.uniform(.56,.85)
            distance = rng.uniform(12.,15.)
            while distance<e["len"]-12:
                at = distance
                distance += rng.uniform(4.1,5.4)
                x,y,tx,ty = world.edge_point(e,at)
                if any(tx*u+ty*v<.997 for _,_,u,v in
                       (world.edge_point(e,at-4),world.edge_point(e,at+4))):
                    continue
                tx,ty = tx*side,ty*side
                # Require a nearby facade on this side of the street.
                a,b = x-ty*hi,y+tx*hi
                if not frontage(world,a,b,tx,ty):
                    continue
                if any(math.hypot(u-a,v-b)<19 for u,v in around(stops,a,b)):
                    continue
                kind = vehicles.random_car_kind(rng,[k for k in vehicles.cars_at(x,y) if k in vehicles.PARKED_KINDS])
                partial = rng.random()<.57
                for yaw in ((angle,0.) if rng.random()<.59 else (0.,angle)):
                    reach = vehicles.HALF_L[kind]*math.sin(yaw)+vehicles.HALF_W[kind]*math.cos(yaw)
                    intrusion = .5*reach if partial else -.13
                    if lane-intrusion<2.32:
                        continue
                    px,py = a-ty*(reach-intrusion),b+tx*(reach-intrusion)
                    h = math.atan2(ty,tx)+yaw
                    q = px,py,h,vehicles.random_color(kind,rng),kind
                    box = footprint(q)
                    if any(overlaps(box,other) for other in around(cars,px,py)) or not clear(world,box):
                        continue
                    if not world.kerb(px,py) or _bld_top(world,px,py) is not None:
                        continue
                    if not all(world._asphalt(a+i*tx+.38*ty,b+i*ty-.38*tx)
                               and world.kerb(a+i*tx-.45*ty,b+i*ty+.45*tx)
                               for i in (-3.,0.,3.)):
                        continue
                    _,_,c,s,l,w = box
                    corners = [(px+c*i-s*j,py+s*i+c*j) for i in (-l,l) for j in (-w,w)]
                    if any(world.surface(u,v)==1 or world.on_zebra(u,v) or world.on_island(u,v)
                           or (world._asphalt(u,v) and ((v-b)*tx-(u-a)*ty)>0)
                           or abs(world.th(u,v)-world.th(px,py))>.48 for u,v in corners):
                        continue
                    cars.setdefault(cell(px,py),[]).append(box)
                    result.append(q)
                    break
    return result


def frontage(world,x,y,tx,ty):
    for depth in (8,20):
        cx,cy = int((x-ty*depth)//16),int((y+tx*depth)//16)
        for i in range(cx-1,cx+2):
            for j in range(cy-1,cy+2):
                for (u,v,a,b),_,height in world._heli_bg.get((i,j),()):
                    if height<2.5:
                        continue
                    dx,dy = max(u,min(x,a))-x,max(v,min(y,b))-y
                    if 2.5<dy*tx-dx*ty<25 and abs(dx*tx+dy*ty)<15:
                        return True
    return False
