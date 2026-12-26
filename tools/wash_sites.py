"""Lay out drive-in wash bays from the full city's OSM service anchors."""
import math
import pickle
from pathlib import Path

import numpy as np
import shapely as sh


def read(name):
    with open(f"data/cache/world/{name}.pkl", "rb") as f:
        return pickle.load(f)


def sites():
    props = read("props")
    meta = read("meta")
    t = read("terrain")["terrain"]
    grid = np.frombuffer(t["grid"], np.float32).reshape(t["ny"], t["nx"])
    edges = read("edges")["edges"]
    roads = [sh.LineString(e["pts"]) for e in edges]
    tree = sh.STRtree(roads)
    blocks = [sh.Polygon(b["ring"]) for b in read("buildings")["buildings"]]
    blocks += [sh.Polygon(a["outer"]) for a in read("areas")["areas"] if a["kind"] in ("water", "river")]
    walls = sh.STRtree(blocks)
    pts = sh.STRtree(sh.points([p[:2] for k in ("trees", "posts", "lamps") for p in props[k]]))
    parked = sh.STRtree(sh.points([p[:2] for p in props["parked"]]))
    result = []
    anchors = sorted(props["fuelsites"], key=lambda a: -a[2])
    for ax, az, kind, _, _, _, name, ox, oz in anchors:
        anchor = sh.Point(ox, oz)
        radius = 145 if kind else 85
        candidates = []
        for i in tree.query(anchor, "dwithin", radius):
            e = edges[i]
            if not e["drive"] or e["bridge"] or e["tunnel"] or e["cls"] in ("motorway", "trunk"):
                continue
            line = roads[i]
            for d in np.arange(2, line.length, 3):
                p = line.interpolate(d)
                if p.distance(anchor) > radius:
                    continue
                q = line.interpolate(d-1)
                a = math.atan2(p.y-q.y, p.x-q.x)
                for yaw in (a-math.pi/2, a+math.pi/2):
                    r = e["w"]/2 + 5.8
                    x, z = p.x+r*math.cos(yaw), p.y+r*math.sin(yaw)
                    dist = math.hypot(x-ox, z-oz)
                    if dist < radius and all(math.hypot(x-u, z-v) > 15 for u,v,*_ in props["fuelsites"]):
                        candidates.append((dist, x, z, yaw, r))
        for dist, x, z, a, r in sorted(candidates):
            if any(math.hypot(x-u, z-v) < 38 for u,v,*_ in result):
                continue
            c, s = math.cos(a), math.sin(a)

            def rect(start, width):
                return sh.Polygon([(x+c*u-s*v, z+s*u+c*v) for u,v in
                                   ((start,-width),(4.5,-width),(4.5,width),(start,width))])

            lot = rect(-4.5, 3.5)
            entry = rect(-r, 3.1)
            if (len(walls.query(entry, "intersects")) or len(pts.query(entry, "dwithin", .6))
                    or len(parked.query(entry, "dwithin", 3))):
                continue
            if any(roads[j].distance(lot) < edges[j]["w"]/2+.2 for j in tree.query(lot, "dwithin", 18)):
                continue
            ix, iz = round((x+meta["hx"])/t["step"]), round((z+meta["hy"])/t["step"])
            patch = grid[iz-1:iz+2, ix-1:ix+2]
            if patch.size != 9 or np.ptp(patch) > 1.65:
                continue
            result.append((round(x,3), round(z,3), round(a,6), ax, az))
            print(len(result), kind, name, round(dist))
            break
    return result


if __name__ == "__main__":
    rows = sites()
    assert len(rows) >= 50, len(rows)
    Path("src/washlots.py").write_text("# Bay centre, heading and OSM station stop (tools/wash_sites.py).\nLOTS = (\n" +
                                      "".join(f"    {row},\n" for row in rows) + ")\n")
