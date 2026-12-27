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


def layout():
    b = read("buildings")["buildings"]
    blocks = sh.STRtree([sh.Polygon(i["ring"]) for i in b])
    props = read("props")
    points = sh.STRtree(sh.points([p[:2] for k in ("trees","lamps","posts") for p in props[k]]))
    cars = sh.STRtree(sh.points([p[:2] for p in props["parked"]]))
    edges = [e for e in read("edges")["edges"] if e["drive"] and not e["tunnel"]]
    roads = sh.STRtree([sh.LineString(e["pts"]) for e in edges])
    occupied = []
    for key, label, x, z, angle, bays, replace in SITES:
        p = sh.Point(x,z)
        shell = blocks.nearest(p) if replace else None
        area = blocks.geometries[shell] if replace else p.buffer(40)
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
        width = 3.6 if small else 6.6
        # Try the building axis first and favour more counters near the anchor.
        origin = area.centroid if replace else p
        r = 20 if replace else (15 if small else 22)
        offsets = np.mgrid[-r:r+1,-r:r+1].reshape(2,-1).T
        offsets = offsets[np.argsort((offsets**2).sum(1),kind="stable")]
        best = None
        for turn in (0,90,30,-30,60,-60) if not replace else (0,90):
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
                    if key == "bit" and turn == 0:
                        score += 4
                    if not best or score > best[0]:
                        best = score,centers[j],a,n,poly[j]
                    break
        if not best:
            raise ValueError(key)
        _,center,a,n,lot = best
        c,s = math.cos(a),math.sin(a)
        rows = [(*center,a,n,small)]
        occupied.append(lot)
        if replace or key == "bit":
            for side in (-1,1):
                for i in range(1,4):
                    u,v = -s*side*i*7.2,c*side*i*7.2
                    # Obstructions at one end need not cost the entire parallel aisle.
                    rotation = np.array([[c,s],[-s,c]])
                    found = False
                    for count in range(n, max(2,n//3), -1):
                        corners = np.array([[-1,-1],[1,-1],[1,1],[-1,1]]) * (count*1.3+.12,width/2)
                        offsets = sorted(range(count-n,n-count+1),key=abs)
                        targets = center+(u,v)+np.outer(offsets,(1.3*c,1.3*s))
                        lots = sh.polygons(targets[:,None,:]+corners @ rotation)
                        valid = np.flatnonzero(sh.covers(free,lots))
                        if len(valid):
                            j = valid[0]
                            rows.append((*targets[j],a,count,False))
                            occupied.append(lots[j])
                            found = True
                            break
                    if not found and key != "bit":
                        break
        print(key, len(rows), n, center.round(1).tolist(), round(math.degrees(a)), flush=True)
        yield key,label,rows, list((area if replace else lot).exterior.coords)[:-1],replace


if __name__ == "__main__":
    list(layout())
