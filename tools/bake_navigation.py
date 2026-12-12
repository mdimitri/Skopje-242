"""Compile crossing landings, legal lane curves and worker collision tiles for a freshly written world."""
import json
import math
import os
import pickle
import random
import sys
import zlib
from collections import defaultdict

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from types import SimpleNamespace
import vehicles
from actors import Traffic, parts, tow
from crosswalks import segment_clear
from driving import movement_lanes, turn_angle
from world import World


def landings(w):
    links = {}
    for x, y, dx, dy, span, *_ in w.xwalks:
        ends = []
        for sign in (-1, 1):
            # Prefer the nearest raised waiting area. A footpath may meet the paint at grade.
            best = None
            for extra in (1.25, 1.5, 1.75, 2.0, 2.25, 2.5):
                d = sign * (span * 0.5 + extra)
                p = x - dy * d, y + dx * d
                if w.on_zebra(*p) or not w.pedestrian_ground(*p):
                    continue
                if not segment_clear(w, p, (x, y)) or not segment_clear(w, (x, y), p):
                    continue
                if w.kerb(*p):
                    best = p
                    break
                if best is None and w.surface(*p) == 0:
                    best = p
            if best is None:
                break
            ends.append(best)
        if len(ends) == 2:
            links[x, y] = tuple(ends)
    return links


def curve(tr, incoming, lane, outgoing, dest):
    """Quadratic turn guided by the intersection of the two lane tangents."""
    w = tr.w
    a, b = w.edges[incoming[0]], w.edges[outgoing[0]]
    r = min(9.0, a["len"] * 0.8, b["len"] * 0.8)
    if r < 3.0 or a["bridge"] or b["bridge"]:
        return
    x, y, h = tr._ref(a, incoming[1], a["len"] - r, tr.lanes_of(a, incoming[1])[lane])
    u, v, k = tr._ref(b, outgoing[1], r, tr.lanes_of(b, outgoing[1])[dest])
    den = math.sin(k - h)
    if abs(den) < 0.3:
        return
    d = ((u - x) * math.sin(k) - (v - y) * math.cos(k)) / den
    cx, cy = x + d * math.cos(h), y + d * math.sin(h)
    if not 0 < d < 2 * r or (u - cx) * math.cos(k) + (v - cy) * math.sin(k) <= 0:
        return
    pts = []
    for i in range(13):
        t = i / 12
        px = x * (1-t)**2 + 2*t*(1-t)*cx + t*t*u
        py = y * (1-t)**2 + 2*t*(1-t)*cy + t*t*v
        hx, hy = (cx-x)*(1-t) + (u-cx)*t, (cy-y)*(1-t) + (v-cy)*t
        length = math.hypot(hx, hy)
        if length < 0.01:
            return
        hx, hy = hx / length, hy / length
        # Reject a curve if the passenger-car envelope leaves asphalt, even at a corner.
        for along in (-2.4, 0, 2.4):
            for side in (-1.0, 1.0):
                z = w._road_surface_height(px + hx*along - hy*side, py + hy*along + hx*side)
                if z != 6:
                    return
        pts.append((px, py))
    return tuple(pts)


def fits_bus(w, line, kind):
    """Sweep both rigid sections and continue until the rear leaves the turn."""
    body = SimpleNamespace(kind=kind, trh=None, tra=None)
    dx, dy = line[-1][0] - line[-2][0], line[-1][1] - line[-2][1]
    length = math.hypot(dx, dy)
    if length < 1e-5:
        return False
    tail = tuple((line[-1][0] + dx*i/length, line[-1][1] + dy*i/length)
                 for i in range(1, math.ceil(vehicles.HALF_L[kind]) + 2))
    for (x, y), (nx, ny) in zip(line + tail, line[1:] + tail):
        body.x, body.y, body.h = x, y, math.atan2(ny-y, nx-x)
        if kind in vehicles.ARTICULATED:
            tow(body)
        for cx, cy, h, hl, hw in parts(body):
            co, si = math.cos(h), math.sin(h)
            for along in (-hl, -hl/2, 0, hl/2, hl):
                for side in (-hw, hw):
                    if w._road_surface_height(cx+co*along-si*side, cy+si*along+co*side) != 6:
                        return False
    return True


def movements(w):
    tr = Traffic(w, random.Random(0), target=0)
    paths, conflicts = {}, defaultdict(set)
    for node in tr.junctions:
        local = []
        for ei in tr._node_edges[node]:
            e = w.edges[ei]
            if e["ow"] and node != e["b"]:
                continue
            incoming = ei, 1 if node == e["b"] else -1
            for move in w.out.get(node, ()):
                if move[0] == ei:
                    continue
                angle = turn_angle(w.edges, incoming, move)
                if not 0.45 <= abs(angle) < tr.UTURN:
                    continue
                allowed = movement_lanes(w, incoming, move, angle)
                for lane in range(len(tr.lanes_of(e, incoming[1]))):
                    if allowed is not None and lane not in allowed:
                        continue
                    dest = tr._mapped_lane(incoming, lane, move, angle)
                    pts = curve(tr, incoming, lane, move, dest)
                    if not pts:
                        continue
                    key = incoming, lane, move, dest
                    for other, line in local:
                        if any((x-u)**2 + (y-v)**2 < 2.6**2 for x, y in pts for u, v in line):
                            conflicts[key].add(other)
                            conflicts[other].add(key)
                    buses = tuple(kind for kind in (vehicles.BUS, vehicles.ARTIC_BUS)
                                  if fits_bus(w, pts, kind))
                    paths[key] = pts, buses
                    local.append((key, pts))
    return paths, dict(conflicts)


def bake(path):
    w = World(path, lean=True, navigation=False)
    links = landings(w)
    paths, conflicts = movements(w)
    pages = defaultdict(dict)
    for cell, segments in w.cgrid.items():
        pages[cell[0] // 16, cell[1] // 16][cell] = segments
    tiles = {key: zlib.compress(pickle.dumps(page, protocol=5), 1) for key, page in pages.items()}
    fn = os.path.join(path, "navigation.pkl")
    with open(fn, "wb") as f:
        pickle.dump((links, paths, conflicts), f, protocol=5)
        pickle.dump((w.median_cells, tiles), f, protocol=5)
    manifest = os.path.join(path, "manifest.json")
    with open(manifest) as f:
        info = json.load(f)
    info["sizes"]["navigation.pkl"] = os.path.getsize(fn)
    with open(manifest, "w") as f:
        json.dump(info, f)
    print(f"[navigation] {len(links)} crossing links, {len(paths)} lane curves, {len(tiles)} wall tiles")


if __name__ == "__main__":
    bake(sys.argv[1])
