"""Fit walkable market aisles to the full city. Coordinates in local metres."""
import math
import numpy as np
import shapely as sh
from wash_sites import read


# Key, sign, survey anchor, bearing in degrees, max bays per side, replace shell.
SITES = (
    ("zelen", "ЗЕЛЕН ПАЗАР", 453, 679, -31, 12, True),
    ("bit", "БИТ ПАЗАР", 956, -682, 89, 14, False),
    ("bunjakovec", "ПАЗАР БУЊАКОВЕЦ", -588, -226, -6, 8, False),
    ("taftalidze", "ТАФТАЛИЏЕ", -3086, -420, 100, 12, True),
    ("biser", "ПАЗАР БИСЕР", 3061, 1466, -20, 10, False),
    ("avtokomanda", "АВТОКОМАНДА", 3261, -721, -15, 10, True),
    ("gjorce", "ЃОРЧЕ ПЕТРОВ", -5235, -1298, 0, 12, True),
    ("cair", "ЗЕЛЕН ПАЗАР ЧАИР", 1244, -2045, -3, 10, True),
    ("butel", "ПАЗАР БУТЕЛ", 1374, -3769, 8, 10, True),
    ("flowers", "ЦВЕТЕН ПАЗАР", -532, 430, 14, 6, False),
    ("sp", "ЗЕЛЕН ПАЗАР", 1289, 2207, -21, 6, False),
    ("rasadnik", "РАСАДНИК", 1280, 2597, -21, 7, False),
    ("carsija", "ЧАРШИЈА", 705, -448, -30, 3, False),
    ("street_zelen", "", 402, 688, 58, 2, False),
    ("street_cair", "", 1248, -2014, -3, 2, False),
    ("street_bit", "", 906, -648, 89, 3, False),
)


# Outlines in local metres. The west stalls are distinct from the main Bit Pazar.
FOOTPRINT = {
 "bit": [(918,-796),(999,-766),(984,-729),(966,-675),(955,-614),(930,-613)],
 "bunjakovec": [(-634,-248),(-639,-231),(-518,-198),(-514,-211),(-527,-219)],
 "biser": [(3062,1444),(3088,1464),(3067,1492),(3040,1472)],
 "street_bit": [(886,-698),(910,-700),(918,-601),(909,-610),(899,-657),(892,-657)],
 "flowers":[(-541,416),(-516,423),(-521,442),(-545,436)],
}
BEARING={"zelen":109,"bit":87,"bunjakovec":15.2,"taftalidze":100,"biser":-52,
         "avtokomanda":-14,"gjorce":0,"cair":-2,"butel":8,"flowers":14,"street_bit":86}

def fit_rows(free,angle,small):
    # Intersect bands with the usable polygon, keeping open transverse passages.
    a=math.radians(angle)
    c,s=math.cos(a),math.sin(a)
    rot=np.array([[c,s],[-s,c]])
    origin=np.array([free.centroid.x,free.centroid.y])
    area=sh.transform(free,lambda points:(points-origin) @ rot.T)
    left,bottom,right,top=area.bounds
    width=3.6 if small else 6.6
    best=(-1,[])
    for phase in np.arange(0,width+.4,.4):
        rows=[]
        for v in np.arange(bottom+width/2+phase,top-width/2+.01,width+.4):
            strip=sh.box(left-1,v-width/2,right+1,v+width/2)
            obstacles=strip.difference(area)
            runs=sh.LineString([(left,v),(right,v)])
            for piece in sh.get_parts(obstacles):
                l,_,r,_=piece.bounds
                runs=runs.difference(sh.box(l-.03,v-1,r+.03,v+1))
            for line in sh.get_parts(runs):
                if line.length<8.05:continue
                l,_,r,_=line.bounds
                splits=math.ceil((r-l)/42)
                for i in range(splits):
                    u=l+(i+.5)*(r-l)/splits
                    n=int(((r-l)/splits-(2.5 if splits>1 else .27))/2.6)
                    if n<3:continue
                    corners=np.array([[-1,-1],[1,-1],[1,1],[-1,1]])*(n*1.3+.12,width/2)
                    lot=sh.Polygon(origin+((u,v)+corners)@rot)
                    if free.buffer(.001).covers(lot):
                        rows.append(((*(origin+(u,v)@rot),a,n,small),lot))
        score=sum(r[0][3] for r in rows)
        if score>best[0]:best=(score,rows)
    return sorted(best[1],key=lambda r:-r[0][3])


def layout():
    b = read("buildings")["buildings"]
    blocks = sh.STRtree([sh.Polygon(i["ring"]) for i in b])
    props = read("props")
    points = sh.STRtree(sh.points([p[:2] for k in ("trees","lamps","posts") for p in props[k]]))
    cars = sh.STRtree(sh.points([p[:2] for p in props["parked"]]))
    edges = [e for e in read("edges")["edges"] if e["drive"] and not e["tunnel"]]
    roads = sh.STRtree([sh.LineString(e["pts"]) for e in edges])
    occupied, sites = [], []
    for key, label, x, z, angle, bays, replace in SITES:
        p = sh.Point(x,z)
        shell = blocks.nearest(p) if replace else None
        area = blocks.geometries[shell] if replace else p.buffer(40)
        if key in FOOTPRINT:
            area = sh.Polygon(FOOTPRINT[key])
        assert area.covers(p)
        obstacles = [blocks.geometries[j] for j in blocks.query(area) if j != shell]
        obstacles.extend(roads.geometries[j].buffer(edges[j]["w"]/2+.25)
                         for j in roads.query(area.buffer(25)))
        for tree, radius in ((points,.55), (cars,2.9)):
            obstacles.extend(g.buffer(radius) if radius else g for g in tree.geometries[tree.query(area.buffer(radius))])
        obstacles.extend(g for g in occupied if area.intersects(g))
        free = area.buffer(-.15).difference(sh.union_all(obstacles))
        sh.prepare(free)
        small = key.startswith("street") or key == "carsija"
        if key in BEARING:
            fitted = fit_rows(free,BEARING[key],small)
            if not fitted:
                raise ValueError(key)
            rows = [r for r,l in fitted]
            occupied.extend(l for r,l in fitted)
            sites.append((key,label,rows,list(area.exterior.coords)[:-1],shell))
            continue
        width = 3.6 if small else 6.6
        # Try the building axis first and favour more counters near the anchor.
        origin = p
        r = 15 if small else 22
        offsets = np.mgrid[-r:r+1,-r:r+1].reshape(2,-1).T
        offsets = offsets[np.argsort((offsets**2).sum(1),kind="stable")]
        best = None
        for turn in (0,90,30,-30,60,-60) :
            a = math.radians(angle+turn)
            c,s = math.cos(a),math.sin(a)
            rot = np.array([[c,s],[-s,c]])
            centers = offsets @ rot + (origin.x,origin.y)
            for n in range(bays,0,-1):
                if best and n <= best[0]:
                    break
                corners = np.array([[-1,-1],[1,-1],[1,1],[-1,1]]) * (n*1.3+.12,width/2)
                poly = sh.polygons(centers[:,None,:] + corners @ rot)
                ids = np.flatnonzero(sh.covers(free,poly))
                if len(ids):
                    j = ids[0]
                    score = n - np.linalg.norm(offsets[j])*.34 - abs(turn)*.004
                    if not best or score > best[0]:
                        best = score,centers[j],a,n,poly[j]
                    break
        if not best:
            raise ValueError(key)
        _,center,a,n,lot = best
        rows = [(*center,a,n,small)]
        occupied.append(lot)
        sites.append((key,label,rows,list(lot.exterior.coords)[:-1],shell))

    # Keep both ends of all original aisles open before occupying the surrounding pavement.
    def approach(x,z,a,n,small):
        c,s = math.cos(a),math.sin(a)
        v = -.7 if small else 0
        return sh.LineString([(x+c*u-s*v,z+s*u+c*v) for u in (-n*1.3-3,n*1.3+3)]).buffer(1.05)

    occupied.extend(approach(*r) for _,_,rows,_,_ in sites for r in rows)
    for key,label,rows,ring,shell in sites:
        x,z,a,n,small = rows[0]
        c,s = math.cos(a),math.sin(a)
        rotation = np.array([[c,s],[-s,c]])
        zone = sh.union_all([approach(*r) for r in rows]).buffer(8 if small else 11)
        obstacles = [blocks.geometries[j] for j in blocks.query(zone.buffer(1)) if j != shell]
        obstacles.extend(roads.geometries[j].buffer(edges[j]["w"]/2+.4)
                         for j in roads.query(zone.buffer(22)))
        for tree,radius in ((points,.6),(cars,3.)):
            obstacles.extend(g.buffer(radius) for g in tree.geometries[tree.query(zone.buffer(radius))])
        obstacles.extend(g for g in occupied if zone.intersects(g))
        free = zone.difference(sh.union_all(obstacles)).buffer(-.18)
        if key in FOOTPRINT or shell is not None:
            outline = sh.Polygon(ring)
            free = free.intersection(outline.buffer(3.2))
        cargo = []
        targets = []
        for u,v,_,count,_ in rows:
            for side in (-1,1):
                for d in (1.1,2.4,4.,6.,8.):
                    for j in (2.1,-2.1,3.7,-3.7,5.6,-5.6):
                        targets.append((u,v)+np.array([side*(1.3*count+d),j]) @ rotation)
                for j in np.arange(-count*1.3,count*1.3,.85):
                    for d in (4.25,5.3,6.6,8.):
                        targets.append((u,v)+np.array([j,side*d]) @ rotation)
        targets = np.asarray(targets)
        for kind in (["pickup"] if key!="carsija" else []) + ["stall"]*(1 if small else 3) + ["pile","cart","sacks"]*(2 if small else min(10,4+len(rows))):
            length,width = {"pickup":(5.5,2.25),"stall":(8.04,3.6),"pile":(1.6,1.3),
                            "cart":(1.55,.88),"sacks":(1.4,1.1)}[kind]
            sh.prepare(free)
            targets = targets[sh.contains_xy(free,*targets.T)]
            for yaw in (a,a+math.pi/2):
                co,si = math.cos(yaw),math.sin(yaw)
                corners = np.array([[-1,-1],[1,-1],[1,1],[-1,1]])*(length/2,width/2)
                lots = sh.polygons(targets[:,None,:]+corners @ [[co,si],[-si,co]])
                choices = np.flatnonzero(sh.covers(free,lots))
                if not len(choices):
                    continue
                j = choices[0]
                u,v = targets[j]
                reserved = lots[j]
                if kind=="stall":
                    rows.append((u,v,yaw,3,True))
                    reserved = reserved.union(approach(*rows[-1]))
                else:
                    cargo.append((kind,u,v,yaw,list(reserved.exterior.coords)[:-1]))
                occupied.append(reserved)
                free = free.difference(reserved.buffer(.18))
                break
        # Leave the corner by the retained central block clear at Zelen Pazar.
        if key == "zelen":
            for j,(u,v,yaw,count,one) in enumerate(rows):
                if math.hypot(u-476.28,v-697.165)<.2 and count==11:
                    rows[j] = (u+1.3*math.cos(yaw),v+1.3*math.sin(yaw),yaw,count-1,one)
        yield key,label,rows,ring,shell is not None,cargo


if __name__ == "__main__":
    list(layout())
