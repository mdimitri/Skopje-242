"""Apply the road candidate's signal hardware and controls across the city."""
import json
import math
import zlib
from collections import defaultdict
from pathlib import Path

import numpy as np
from shapely import STRtree
from shapely.geometry import LineString, Point

from furniture import RANK, plan_lights
from driving import turn_angle
from geo import HX, HY, project
from roadwidth import lane_bounds, lane_count
from roadvault.mesh import Mesh
from roadvault.road_candidate import PAINT, frame, stroke
from roadvault.traffic_furniture import GANTRY_CLEARANCE, cantilever_tip, draw_device, draw_gantry


def bind_turns(edges, road_ids, osm_nodes, rules=None):
    """Resolve reviewed direct restrictions only where both ways still meet at the via node."""
    if rules is None:
        path = Path(__file__).with_name("roadvault") / "skopje_turns.json"
        rules = json.loads(path.read_text(encoding="utf8"))["rules"]
    incoming, outgoing = defaultdict(list), defaultdict(list)
    for i, e in enumerate(edges):
        if not e["drive"]:
            continue
        way = road_ids[e["road"]]
        for d in ((1,) if e["ow"] else (1, -1)):
            a, b = (e["a"], e["b"]) if d == 1 else (e["b"], e["a"])
            incoming[osm_nodes.get(b), way].append((i, d))
            outgoing[osm_nodes.get(a)].append((i, d))
    for src, node, dst, kind, _ in rules:
        exits = outgoing.get(node, ())
        target = {move for move in exits if road_ids[edges[move[0]]["road"]] == dst}
        if not target:
            continue
        for i, d in incoming.get((node, src), ()):
            if src == dst and kind == "no_u_turn":
                blocked = target.intersection({(i, -d)})
            else:
                blocked = set(exits) - target if kind.startswith("only_") else target
            if blocked:
                edges[i].setdefault("forbidden", {}).setdefault(d, set()).update(blocked)


def nearby_stop(edges, inc, stops, ei, end, station):
    """Find another stop along the same directed through lane within 50 m."""
    direction = 1 if end else -1
    for downstream in (True, False):
        move = (ei, direction)
        offset = station
        remaining = 50.0
        seen = set()
        while remaining > 0 and move not in seen:
            seen.add(move)
            index, d = move
            current = edges[index]
            for at in stops.get(move, ()):
                gap = at - offset if downstream else offset - at
                if 0 <= gap < remaining:
                    return True
            node_end = int((d == 1) == downstream)
            remaining -= current["len"] - offset if downstream else offset
            options = []
            for candidate, candidate_end in inc[current["b" if node_end else "a"]]:
                road = edges[candidate]
                travel = (candidate, 1 if bool(candidate_end) != downstream else -1)
                if candidate == index or (road["ow"] and travel[1] == -1) or current["cls"].endswith("_link") != road["cls"].endswith("_link"):
                    continue
                bend = turn_angle(edges, move, travel) if downstream else turn_angle(edges, travel, move)
                if abs(bend) < 0.35:
                    options.append((abs(bend), travel))
            if not options:
                break
            move = min(options)[1]
            offset = 0.0 if downstream else edges[move[0]]["len"]
    return False


def build(edges, mapped, controls, add, chunk_of, material, terrain, clear, roads=(), ways=(), clear_raised=None):
    """Fill the gaps in the candidate plan using mapped lights and junction topology."""
    if not controls:
        return
    # Check the final asphalt underneath candidate supports, including swept
    # junctions and tapers outside the nominal lane mask.
    tiles = dict(controls.get("surface_tiles", ()))
    if tiles:
        clear_nominal = clear
        from functools import lru_cache

        @lru_cache(maxsize=32)
        def surface(key):
            return zlib.decompress(tiles[key])

        def clear(x, y, support=False):
            # The junction core can include a finished island. Only override
            # the nominal exclusion for a full pad on raised paving.
            raised = not clear_nominal(x, y)
            if raised and not (support and clear_raised and clear_raised(x, y)):
                return False
            for dx, dy in ((0, 0), (0.25, 0), (-0.25, 0), (0, 0.25), (0, -0.25)):
                tx, ix = divmod(math.floor((x + dx) * 2), 600)
                ty, iy = divmod(math.floor((y + dy) * 2), 600)
                height = surface((tx, ty))[iy * 600 + ix] if (tx, ty) in tiles else 0
                if height == 6 or (raised and height not in (20, 35)):
                    return False
            return True

    def clear_support(x, y):
        return clear(x, y, True) if tiles else clear(x, y)

    inc = defaultdict(list)
    original_lines = {}
    for way in ways:
        if way.get("type") != "way" or len(way.get("geometry", ())) < 2:
            continue
        points = [project(point["lat"], point["lon"]) for point in way["geometry"]]
        if len(set(points)) >= 2:
            original_lines[way["id"]] = LineString(points)

    def placement(line, station, original):
        point, heading, right = frame(line, station)
        if original is None:
            return point, heading, right
        at = original.project(Point(point))
        raw_point, raw_heading, _ = frame(original, at)
        if np.linalg.norm(raw_point - point) > 4 or abs(raw_heading @ heading) < 0.85:
            return point, heading, right
        if raw_heading @ heading < 0:
            raw_heading = -raw_heading
        return raw_point, raw_heading, np.array([-raw_heading[1], raw_heading[0]])
    for ei, edge in enumerate(edges):
        if edge["drive"] and not edge["bridge"] and edge["w"] > 0 and edge["cls"] in RANK:
            inc[edge["a"]].append((ei, 0))
            inc[edge["b"]].append((ei, 1))
    lit, clusters = plan_lights(edges, inc)
    locations = {node: edges[arms[0][0]]["pts"][-1 if arms[0][1] else 0]
                 for node, arms in inc.items() if len(arms) >= 3}
    nodes = list(locations)
    index = STRtree([Point(locations[node]) for node in nodes])
    mapped_clusters = set()
    for xy in mapped:
        if not isinstance(xy, (list, tuple)) or len(xy) != 2 or not nodes:
            continue
        point = Point(xy)
        near = nodes[index.nearest(point)]
        if point.distance(Point(locations[near])) <= 38:
            mapped_clusters.add(clusters.get(near, near))
    lit.update(node for node in nodes if clusters.get(node, node) in mapped_clusters)

    from furniture import slip_like
    slips = {(item[1], item[2]) for item in controls["signals"] if item[2] and slip_like(edges, inc, item[1])}
    controls["signals"] = [item for item in controls["signals"] if (item[1], item[2]) not in slips]       # a slip lane gives way: no signal on it
    controls["heads"] = [item for item in controls["heads"] if item[1] not in slips]
    original = tuple(controls["signals"])
    stops = defaultdict(list)
    for record in original:
        ei, end = record[1:3]
        stops[ei, 1 if end else -1].append(edges[ei]["len"] - record[9])
    existing = {(item[1], item[2]) for item in original}
    reviewed = [(item[6], item[7]) for item in original if item[0] == ("candidate", "glavinov")]
    node_map = {}
    for item in original:
        node, ei, end = item[:3]
        if node == ("candidate", "glavinov"):
            continue
        graph_node = edges[ei]["b" if end else "a"]
        node_map[node] = ("candidate", "city", clusters.get(graph_node, graph_node))
    controls["signals"] = [(node_map.get(item[0], item[0]), item[1], item[2],
                            item[1] * 2 + item[2] if item[0] in node_map else item[3], *item[4:])
                           for item in controls["signals"]]
    controls["heads"] = [(node_map.get(item[0], item[0]), *item[1:]) for item in controls["heads"]]
    controls["crossings"] = [(*item[:7], node_map.get(item[7], item[7]), *item[8:]) if len(item) > 7 else item
                             for item in controls["crossings"]]
    crossings = controls["crossings"]
    cross_points = [Point(c[:2]) for c in crossings]
    cross_index = STRtree(cross_points)
    zebra_areas = []
    for x, z, dx, dz, width, *_ in crossings:
        center = np.array([x, z])
        across = np.array([-dz, dx]) * (width / 2 + 0.25)
        zebra_areas.append(stroke(LineString([center - across, center + across]), 3.5))
    zebra_index = STRtree(zebra_areas)
    used_crossings = set()
    approaches = warnings = blocked = 0
    for node in sorted(lit):
        group = clusters.get(node, node)
        jx, jz = locations[node]
        if any(math.hypot(x - jx, z - jz) < 55 for x, z in reviewed):
            continue
        phase_node = ("candidate", "city", group)
        junction_width = max(edges[ei]["w"] for ei, _ in inc[node])
        near = cross_index.query(Point(jx, jz).buffer(37), predicate="intersects")
        for ei, end in inc[node]:
            edge = edges[ei]
            if edge["ow"] and not end:
                continue
            if end and slip_like(edges, inc, ei):
                continue
            other = edge["a" if end else "b"]
            if other in lit and clusters.get(other) == group and edge["len"] < 45:
                continue
            line = LineString(edge["pts"] if end else edge["pts"][::-1])
            if line.length < 4 or (ei, end) in existing:
                continue
            width = edge["w"]
            original = original_lines.get(roads[edge["road"]]["id"]) if roads else None
            direction = 1 if end else -1
            lo, hi = lane_bounds(edge, direction)
            choices = []
            for i in near:
                station = line.project(cross_points[i])
                _, heading, _ = frame(line, station)
                if (4.5 <= line.length - station <= 35 and line.distance(cross_points[i]) <= 2.0
                        and abs(heading @ crossings[i][2:4]) >= 0.85):
                    choices.append((line.length - station, int(i), station))
            cross = min(choices, default=None)
            zebra = cross[2] if cross else line.length - min(junction_width / 2 + 3.2, line.length * 0.45)
            stop = max(0.35, zebra - 3.4)
            if nearby_stop(edges, inc, stops, ei, end, stop):
                continue
            count = lane_count(edge, direction)
            cross_line, cross_original = line, original
            gantry = None
            if count >= 2:
                # A way seam can fall inside the paved junction. Continue the
                # search onto a straight, unbranched approach of equal width.
                approach = ei, end, line, original
                cantilever = None
                # Move the stop line and gantry together, always upstream of
                # the zebra. Recheck spacing along the directed through lane.
                for back in (0, 1.5, 3, 4.5, 6, 7.5, 9, 10.5, 12, 13.5, 15):
                    at = stop - back
                    arm = approach
                    if at < 0.35:
                        if cantilever or len(inc[other]) != 2 or other in lit:
                            break
                        upstream = [(i, s) for i, s in inc[other] if i != ei]
                        if len(upstream) != 1:
                            break
                        i, s = upstream[0]
                        prev = edges[i]
                        d = 1 if s else -1
                        if (prev["ow"] and not s or prev["cls"] != edge["cls"] or prev["w"] != width
                                or lane_bounds(prev, d) != (lo, hi) or lane_count(prev, d) != count
                                or abs(turn_angle(edges, (i, d), (ei, direction))) >= 0.35):
                            break
                        upstream_line = LineString(prev["pts"] if s else prev["pts"][::-1])
                        at += upstream_line.length
                        if at < 0.35:
                            break
                        if at > upstream_line.length - 0.35:
                            continue
                        arm = i, s, upstream_line, original_lines.get(roads[prev["road"]]["id"]) if roads else None
                    if back and nearby_stop(edges, inc, stops, arm[0], arm[1], at):
                        continue
                    anchor, axis, normal = placement(arm[2], at, arm[3])
                    supports = [next((pad for inset in (0.75, 1.05, 1.55, 2.05, 2.55, 3.05, 4.05, 5.05, 6.05, 7.05, 8.05, 9.05, 10.05, 11.05)
                                      if clear_support(*(pad := anchor + normal * (side * (width / 2 + inset))))), None)
                                for side in (-1, 1)]
                    if all(p is not None for p in supports):
                        approach = arm
                        stop, gantry = at, (anchor, axis, normal, supports)
                        break
                    # A slip or a second carriageway can occupy the far
                    # shoulder. Keep an overhead option with a single mast.
                    if cantilever is None and any(p is not None for p in supports):
                        mast = next(p for p in supports if p is not None)
                        inset = (hi - lo) / (2 * count)
                        far = anchor + normal * (hi - inset if supports[0] is not None else lo + inset)
                        tip = cantilever_tip(mast, far)
                        if tip is not None:
                            cantilever = at, (anchor, axis, normal, [mast]), tip, arm
                if gantry is None and cantilever:
                    stop, gantry, tip, approach = cantilever
                ei, end, line, original = approach
                direction = 1 if end else -1
            point, heading, right = placement(line, stop, original)
            # The graph extends past the collision grid at the city limits.
            # A stop outside it cannot have a support or a visible signal.
            if abs(point[0]) >= HX or abs(point[1]) >= HY:
                continue
            mesh = Mesh()
            stop_line = stroke(LineString([point + right * (lo + 0.2), point + right * (hi - 0.2)]), 0.34)
            if not len(zebra_index.query(stop_line, predicate="intersects")):
                mesh.poly(stop_line, 0.011, PAINT, lit=False)
            if gantry:
                anchor, heading, normal, supports = gantry
                heads = [anchor + normal * (lo + (hi - lo) * (lane + 0.5) / count) for lane in range(count)]
                ends = supports if len(supports) == 2 else [supports[0], tip]
                draw_gantry(mesh, dict(supports=supports, beam=ends, heads=[{"position": p} for p in heads],
                                       clearance_m=GANTRY_CLEARANCE, facing=-heading), live=True)
                height = GANTRY_CLEARANCE
                for q, other in zip(supports, reversed(ends)):
                    controls.setdefault("posts", []).append((float(q[0]), float(q[1]), 0.2, -1.0, GANTRY_CLEARANCE + 1.0,
                                                             (0.9, 4.0, GANTRY_CLEARANCE + 1.6, float(other[0] - q[0]), float(other[1] - q[1]))))
            else:
                side = None
                for station in (stop, max(0.35, stop - 3), max(0.35, stop - 6),
                                min(line.length - 0.35, stop + 3)):
                    anchor, signal_heading, normal = placement(line, station, original)
                    shoulders = (anchor + normal * (sign * (width / 2 + offset))
                                 for sign in (1, -1) for offset in (1.05, 1.55, 2.05, 2.55, 3.05, 4.05))
                    side = next((p for p in shoulders if clear_support(*p)), None)
                    if side is not None:
                        break
                heads = [] if side is None else [side]
                if side is not None:
                    heading = signal_heading
                    draw_device(mesh, "vehicle_signal", side, -heading, live=True)
                    controls.setdefault("posts", []).append((float(side[0]), float(side[1]), 0.1, -1.0, 3.5))
                else:
                    blocked += 1
                height = 2.78
            controls["signals"].append((phase_node, ei, end, ei * 2 + end, math.nan, math.nan,
                                        jx, jz, 0, line.length - stop))
            stops[ei, direction].append(stop)
            for x, z in heads:
                controls["heads"].append((phase_node, (ei, end), x, z, height, *(-heading)))
            if stop >= 12:
                p, h, r = placement(line, stop - min(18, stop - 1), original)
                sign = p + r * (width / 2 + 1.1)
                if clear(*sign):
                    draw_device(mesh, "signal_ahead", sign, -h)
                    controls.setdefault("posts", []).append((float(sign[0]), float(sign[1]), 0.1, -1.0, 2.9))
                    warnings += 1
            # The road compiler has already checked both walkable landings.
            if width >= 4.5 and cross:
                key = cross[1]
                if key not in used_crossings:
                    center, axis, right = placement(cross_line, zebra, cross_original)
                    pads = [center + right * (side * (width / 2 + 0.8)) for side in (-1, 1)]
                    if all(clear(*p) for p in pads):
                        crossings[cross[1]] = (*crossings[cross[1]][:7], phase_node)
                        for side, pad in zip((-1, 1), pads):
                            facing = -side * right
                            draw_device(mesh, "pedestrian_signal", pad, facing, live=True)
                            controls.setdefault("posts", []).append((float(pad[0]), float(pad[1]), 0.1, -1.0, 2.9))
                            controls["heads"].append((phase_node, None, *pad, 2.20, *facing))
                        used_crossings.add(key)
            _bake(mesh, terrain, add, chunk_of, material)
            approaches += 1
    print(f"[road controls] {approaches} city approaches added to {len(existing)} candidate approaches"
          f" with {warnings} warning signs and {len(used_crossings)} pedestrian signals"
          f" ({blocked} approaches with no clear pole site)")


def _bake(mesh, terrain, add, chunk_of, material):
    pos = np.asarray(mesh.P, dtype=np.float32)
    if not len(pos):
        return
    pos[:, 1] += terrain.h(pos[:, 0], pos[:, 2]) + 0.06
    color = np.asarray(mesh.C, dtype=np.uint8)
    chunks = defaultdict(list)
    for i, center in enumerate(pos.reshape(-1, 3, 3).mean(axis=1)):
        chunks[chunk_of(center[0], center[2])].extend((3 * i, 3 * i + 1, 3 * i + 2))
    for key, ids in chunks.items():
        add(key, material, pos[ids], np.zeros((len(ids), 2), np.float32), color[ids])
