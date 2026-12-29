"""Compile a local at-grade road graph into a mesh and a lane-movement graph."""
from dataclasses import dataclass
from itertools import combinations
import math
from pathlib import Path
import sys

import numpy as np
import shapely
from shapely import STRtree, make_valid
from shapely.geometry import LineString, Point, Polygon, mapping
from shapely.geometry.polygon import orient
from shapely.ops import substring, unary_union

ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT / "src"))
from roadwidth import lane_bounds, lane_count, lane_turns  # noqa: E402

if __package__:
    from .mesh import Mesh, merged, polys
    from .traffic_furniture import GANTRY_CLEARANCE, cantilever_tip, draw_device, draw_gantry
else:
    from mesh import Mesh, merged, polys
    from traffic_furniture import GANTRY_CLEARANCE, cantilever_tip, draw_device, draw_gantry

LANE_WIDTH = 3.25
PAINT = (236, 233, 216)
ARC = 4                          # segments per quarter circle of the buffers (round kerbs, caps and noses)
REFUGE_AREA = 420                # m², upper end of the reviewed compact slip islands


def unit(vector):
    return vector / np.linalg.norm(vector)


def frame(line, station):
    p = np.array(line.interpolate(station).coords[0])
    a = np.array(line.interpolate(max(0, station - 0.45)).coords[0])
    b = np.array(line.interpolate(min(line.length, station + 0.45)).coords[0])
    heading = unit(b - a)
    return p, heading, np.array([-heading[1], heading[0]])


def frames(line, stations):
    """frame() for many stations at once -> points, rights (n, 2).  (np.interp along the line: asking GEOS for one point
    at a time walks the line from its start every time.)"""
    n = len(stations)
    xy = shapely.get_coordinates(line)
    along = np.concatenate([[0.0], np.cumsum(np.sqrt((np.diff(xy, axis=0) ** 2).sum(axis=1)))])
    at = np.concatenate([stations, np.maximum(0, stations - 0.45), np.minimum(line.length, stations + 0.45)])
    xy = np.stack([np.interp(at, along, xy[:, 0]), np.interp(at, along, xy[:, 1])], axis=1)
    step = xy[2 * n:] - xy[n:2 * n]
    heading = step / np.sqrt((step * step).sum(axis=1))[:, None]
    return xy[:n], np.stack([-heading[:, 1], heading[:, 0]], axis=1)


def cubic(a, b, c, d):
    t = np.linspace(0, 1, max(9, math.ceil(np.linalg.norm(d - a) * 2) + 1))[:, None]
    u = 1 - t
    return u**3 * a + 3 * u**2 * t * b + 3 * u * t**2 * c + t**3 * d


def spline(points):
    """Round mapped bends without moving the endpoints or losing the control points."""
    points = np.asarray(points, dtype=float)
    segments = np.diff(points, axis=0)
    lengths = np.linalg.norm(segments, axis=1)
    directions = segments / lengths[:, None]
    tangents = [directions[0]]
    for a, b in zip(directions, directions[1:]):
        average = a + b
        tangents.append(unit(average) if np.linalg.norm(average) > 1e-6 else b)
    tangents.append(directions[-1])
    return LineString(np.concatenate([
        cubic(a, a + ta * (length / 3), b - tb * (length / 3), b)[:-1]
        for a, b, ta, tb, length in zip(points, points[1:], tangents, tangents[1:], lengths)
    ] + [points[-1:]]))


def positive_int(value):
    return int(value) if value and value.isdecimal() and int(value) > 0 else 0


@dataclass
class Edge:
    id: int
    nodes: tuple
    line: LineString
    section: dict

    def cross_section(self, station):
        """Hold the section at a split or merge, then blend it over the taper distance."""
        offsets = np.array([-0.5, 0.5]) * self.section["w"]
        for end, length, left, right, *hold in self.section.get("tapers", []):
            distance = station if end == "start" else self.line.length - station
            distance = max(0, distance - (hold[0] if hold else 0))
            t = max(0, 1 - distance / length)
            offsets += np.array([left, right]) * t * t * (3 - 2 * t)
        for end, length, shift in self.section.get("fork_shifts", []):
            distance = station if end == "start" else self.line.length - station
            t = max(0, min(1, 1 - distance / length))
            offsets += shift * t * t * (3 - 2 * t)
        if opening := self.section.get("left_lane_opening"):
            lane_width = self.section["w"] / self.section["lanes"]
            t = min(1, station / opening)
            offsets += np.array([lane_width * (1 - t * t * (3 - 2 * t)), 0]) - lane_width / 2
        return offsets

    def cross_sections(self, stations):
        """cross_section() for an array of stations -> (n, 2)."""
        offsets = np.repeat((np.array([-0.5, 0.5]) * self.section["w"])[None, :], len(stations), axis=0)
        for end, length, left, right, *hold in self.section.get("tapers", []):
            distance = stations if end == "start" else self.line.length - stations
            distance = np.maximum(0, distance - (hold[0] if hold else 0))
            t = np.maximum(0, 1 - distance / length)[:, None]
            offsets += np.array([left, right]) * t * t * (3 - 2 * t)
        for end, length, shift in self.section.get("fork_shifts", []):
            distance = stations if end == "start" else self.line.length - stations
            t = np.maximum(0, np.minimum(1, 1 - distance / length))[:, None]
            offsets += np.asarray(shift) * t * t * (3 - 2 * t)
        if opening := self.section.get("left_lane_opening"):
            lane_width = self.section["w"] / self.section["lanes"]
            t = np.minimum(1, stations / opening)
            offsets += np.stack([lane_width * (1 - t * t * (3 - 2 * t)), np.zeros(len(t))], axis=1) - lane_width / 2
        return offsets

    def trace(self, fraction, stations, extra=0.0, lane_aligned=False):
        stations = np.asarray(stations, dtype=float)
        points, right = frames(self.line, stations)
        left_edge, right_edge = self.cross_sections(stations).T
        offset = left_edge + fraction * (right_edge - left_edge)
        if lane_aligned and self.section.get("left_lane_opening"):
            lanes = self.section["lanes"]
            width = self.section["w"]
            divider = right_edge - width * (1 - 1 / lanes)
            offset = (left_edge + (divider - left_edge) * fraction * lanes if fraction < 1 / lanes
                      else right_edge - width * (1 - fraction))
        if lane_aligned and (taper := self.section.get("lane_taper")):
            _, _, side = taper
            lanes = self.section["lanes"]
            width = self.section["w"]
            if side == "both":
                nominal = width * (fraction - 0.5)
                offset = np.maximum(left_edge, np.minimum(right_edge, nominal))
            elif side == "left":
                divider = right_edge - width * (1 - 1 / lanes)
                offset = (left_edge + (divider - left_edge) * fraction * lanes if fraction < 1 / lanes
                          else right_edge - width * (1 - fraction))
            else:
                divider = left_edge + width * (1 - 1 / lanes)
                offset = (left_edge + width * fraction if fraction <= 1 - 1 / lanes
                          else right_edge - (right_edge - divider) * (1 - fraction) * lanes)
        return LineString(points + right * (offset + extra)[:, None])

    def lane_fraction(self, lane, direction):
        lo, hi = lane_bounds(self.section, direction)
        nominal = lo + (lane + 0.5) * (hi - lo) / lane_count(self.section, direction)
        return 0.5 + nominal * direction / self.section["w"]

    def port(self, station, lane, direction):
        before, p, after = self.trace(self.lane_fraction(lane, direction), [
            max(0, station - 0.25), station, min(self.line.length, station + 0.25)
        ], lane_aligned=True).coords
        return np.array(p), unit(np.subtract(after, before)) * direction


# Untagged two-way access aisles with room for opposing cars in the aerial
# survey. Retain any explicit carriageway width in newer extracts.
TWO_WAY_AISLES = {
    1464176670,  # Blagoja Stefkovski
    453939474, 453939475, 453939476,  # station forecourt
    30087011, 30087016, 42034362, 173074766, 173074790, 176338634, 360139918,  # sports grounds
    1289708440, 1461497999, 1301512235, 1301512238,  # Kiro Gligorov
    670301017, 670301018, 1447190019, 1447190020,  # Mena Spirovska
    695366706,  # Slovenija
}


def road_edge(way, points, tapers=(), left_lane=None):
    tags = way["tags"]
    reverse = tags.get("oneway") == "-1"
    oneway = reverse or tags.get("oneway") in {"yes", "1", "true"} or tags.get("junction") == "roundabout"
    forward, backward = (positive_int(tags.get("lanes:" + d)) for d in ("forward", "backward"))
    cls = tags["highway"]
    count = positive_int(tags.get("lanes"))
    if not oneway:
        count = max(2, count, forward + 1, backward + 1)
        forward = forward or (count - backward if backward else (count + 1) // 2)
        backward = backward or count - forward
        count = forward + backward
    else:
        count = (backward if reverse else forward) or count or 1
    raw_width = tags.get("width:carriageway", tags.get("width", "")).strip().lower()
    try:
        width = float(raw_width.removesuffix("m").strip().replace(",", "."))
    except ValueError:
        width = 0
    turns = tuple(tags.get("turn:lanes:" + d, "") for d in ("forward", "backward"))
    if reverse:
        points = points[::-1]
        turns = turns[::-1]
    if oneway:
        turns = (turns[0] or tags.get("turn:lanes", ""), "")
    default_width = 4.2 if cls == "service" and not tags.get("lanes") and not oneway else count * LANE_WIDTH
    if default_width == 4.2 and way.get("original", way["id"]) in TWO_WAY_AISLES:
        default_width = 5.5
    section = dict(cls=cls, ow=oneway, lanes=count, directional_lanes=None if oneway else (forward, backward),
                   w=width if math.isfinite(width) and width > 0 else default_width, turn=turns)
    if cls in {"primary_link", "secondary_link", "tertiary_link"} and oneway and count == 1:
        section["w"] *= 1.5
    cycle_sides = [side for side in ("left", "right")
                   if tags.get("cycleway:" + side, tags.get("cycleway:both", "")) in {"lane", "opposite_lane"}]
    if tags.get("cycleway") in {"lane", "opposite_lane"} and not cycle_sides:
        cycle_sides = ["right"]
    if cycle_sides:
        section["cycle_sides"] = [("right" if side == "left" else "left") if reverse else side
                                  for side in cycle_sides]
    if tapers:
        section["tapers"] = tapers
    if left_lane:
        section["left_lane_opening"] = left_lane["length"]
        section["w"] += section["w"] / section["lanes"]
        section["lanes"] += 1
        section["turn"] = (left_lane["turns"], "")
    nodes = tuple(way["nodes"][::-1] if reverse else way["nodes"])
    return Edge(way["id"], nodes, spline(points), section)


def movement_ports(edges, spec):
    source, target = (edges[spec[key]] for key in ("from", "to"))
    via = [edges[edge_id] for edge_id in spec["via"]]
    directions = (spec.get("from_direction", 1), spec.get("to_direction", 1))
    for edge, direction, lane in zip((source, target), directions, (spec["from_lane"], spec["to_lane"])):
        if direction not in (1, -1) or (direction == -1 and edge.section["ow"]):
            raise ValueError(f"Wrong-way movement {spec['id']} on OSM way {edge.id}")
        if not 0 <= lane < lane_count(edge.section, direction):
            raise ValueError(f"Invalid lane in movement {spec['id']} on OSM way {edge.id}")
    turns = lane_turns(source.section, directions[0])
    if "turn" in spec and turns and turns[spec["from_lane"]] and spec["turn"] not in turns[spec["from_lane"]]:
        raise ValueError(f"Movement {spec['id']} conflicts with OSM turn lane markings")
    src_end = directions[0] == 1
    dst_start = directions[1] == 1
    exit_node = source.nodes[-1 if src_end else 0]
    for edge in via:
        if edge.nodes[0] != exit_node:
            raise ValueError(f"Disconnected movement {spec['id']} at OSM way {edge.id}")
        exit_node = edge.nodes[-1]
    if exit_node != target.nodes[0 if dst_start else -1]:
        raise ValueError(f"Disconnected movement {spec['id']} at OSM way {target.id}")

    lead, tail = (min(spec["setback"], edge.line.length * 0.45) for edge in (source, target))
    a, da = source.port(source.line.length - lead if src_end else lead, spec["from_lane"], directions[0])
    d, dd = target.port(tail if dst_start else target.line.length - tail, spec["to_lane"], directions[1])
    return a, da, d, dd


def source_approach(source, spec):
    direction = spec.get("from_direction", 1)
    setback = min(spec["setback"], source.line.length * 0.45)
    split = source.line.length if direction == 1 else 0
    stations = np.linspace(split - direction * setback, split, math.ceil(setback * 2) + 1)
    lane = spec["from_lane"]
    points = list(source.trace(source.lane_fraction(lane, direction), stations, lane_aligned=True).coords)
    mouth, heading = source.port(split, lane, direction)
    return points, mouth, heading


def smooth_connector(line, fixed_start, passes=5, blend_length=2.5):
    """Ease local curvature changes while pinning the approach and merge anchors."""
    count = math.ceil(line.length / 0.35)
    stations = np.linspace(0, line.length, count + 1)
    points = np.array([line.interpolate(station).coords[0] for station in stations])
    # Symmetric filtering in arclength keeps the guide shape and blends across splices.
    weights = np.array([1, 6, 15, 20, 15, 6, 1]) / 64
    pad = len(weights) // 2
    t = np.clip(np.minimum(stations - fixed_start, line.length - stations) / blend_length, 0, 1)
    blend = t * t * (3 - 2 * t)
    for _ in range(passes):
        window = np.pad(points, ((pad, pad), (0, 0)), mode="edge")
        average = np.column_stack([np.convolve(column, weights, mode="valid") for column in window.T])
        points += (average - points) * blend[:, None]
    return LineString(points)


def compile_movements(edges, movements):
    groups, lines = {}, {}
    for spec in movements:
        a, da, d, dd = movement_ports(edges, spec)
        if spec.get("follow_via"):
            guide_id, = spec["via"]
            guide = edges[guide_id]
            approach, mouth, heading = source_approach(edges[spec["from"]], spec)
            points = approach[:-1]

            # Keep the slip in the approach lane up to the split, then join the
            # guide beyond the start taper so that its offset does not pull us inward.
            length = guide.line.length
            taper = max((entry[1] + sum(entry[4:]) for entry in guide.section.get("tapers", [])
                         if entry[0] == "start"), default=0)
            start, end = min(length * 0.45, max(length * 0.18, taper)), length * 0.82
            b, db = guide.port(start, 0, 1)
            c, dc = guide.port(end, 0, 1)
            lead, tail = np.linalg.norm(b - mouth) / 3, np.linalg.norm(d - c) / 3
            normal = np.array([-heading[1], heading[0]])
            lateral = (b - mouth) @ normal
            heading_change = db @ normal
            finish = min(lead, abs(lateral / heading_change)) if lateral * heading_change > 0 else lead
            points += list(cubic(mouth, mouth + heading * lead, b - db * finish, b)[:-1])
            points += list(guide.trace(0.5, np.linspace(start, end, math.ceil((end - start) * 2) + 1)).coords)
            points += list(cubic(c, c + dc * tail, d - dd * tail, d)[1:])
            lines[spec["id"]] = smooth_connector(LineString(points), LineString(approach).length)
            continue
        prefix = []
        approach_length = spec.get("approach_length", 0)
        if approach_length:
            prefix, mouth, heading = source_approach(edges[spec["from"]], spec)
            guide = edges[spec["via"][0]]
            lane = spec["from_lane"]
            join = min(3.0, approach_length / 2)
            b, db = guide.port(join, lane, 1)
            reach = np.linalg.norm(b - mouth) / 3
            prefix += list(cubic(mouth, mouth + heading * reach, b - db * reach, b)[1:-1])
            stations = np.linspace(join, approach_length, math.ceil((approach_length - join) * 2) + 1)
            prefix += list(guide.trace(guide.lane_fraction(lane, 1), stations).coords[:-1])
            a, da = guide.port(approach_length, lane, 1)

        key = (spec["from"], spec["to"], tuple(spec["via"]), spec["setback"], spec.get("handle", 0.36),
               spec.get("from_direction", 1), spec.get("to_direction", 1), approach_length)
        groups.setdefault(key, []).append((spec["id"], prefix, a, da, d, dd))

    for key, group in groups.items():
        a, da, d, dd = np.mean([entry[2:] for entry in group], axis=0)
        da, dd = unit(da), unit(dd)
        handle = np.linalg.norm(d - a) * key[4]
        points = cubic(a, a + da * handle, d - dd * handle, d)
        tangents = np.gradient(points, axis=0)
        tangents[0], tangents[-1] = da, dd
        normals = np.column_stack((-tangents[:, 1], tangents[:, 0]))
        normals /= np.linalg.norm(normals, axis=1)[:, None]
        t = np.linspace(0, 1, len(points))
        blend = t * t * (3 - 2 * t)
        for movement_id, prefix, start, _, end, _ in group:
            offset = (1 - blend) * ((start - a) @ normals[0]) + blend * ((end - d) @ normals[-1])
            lane = points + normals * offset[:, None]
            lane[0], lane[-1] = start, end
            lines[movement_id] = LineString(prefix + list(lane))
    return [(spec, lines[spec["id"]]) for spec in movements]


def footprint(edge):
    """Sweep the left and right section boundaries in the centerline's local frame."""
    line = edge.line
    stations = np.linspace(0, line.length, max(2, int(line.length * 2) + 1))
    left = list(merged(edge.trace(0, stations)).coords)
    right = list(merged(edge.trace(1, stations)).coords)
    return make_valid(Polygon(left + right[::-1]))


def dash(line, length=3, period=8):
    return [substring(line, start, min(line.length, start + length))
            for start in np.arange(0, line.length, period) if line.length - start > 0.2]


def stroke(line, width):
    return line.buffer(width / 2, cap_style="flat", quad_segs=ARC)


def approach_paint(edge, begin, end):
    section = edge.section
    if end - begin < 1 or section["cls"] in {"service", "living_street"}:
        return []
    stations = np.linspace(begin, end, math.ceil((end - begin) * 2) + 1)
    margin = 0.24 / section["w"]
    marks = [stroke(edge.trace(f, stations), 0.14) for f in (margin, 1 - margin)]
    for side in section.get("cycle_sides", ()):
        if section["w"] < 3.5:
            continue
        fraction = 1.5 / section["w"]
        offset = fraction if side == "left" else 1 - fraction
        marks.append(stroke(edge.trace(offset, stations), 0.16))
        for station in np.arange(begin + 12, end - 3, 35):
            center, heading, right = frame(edge.line, station)
            lo, hi = edge.cross_section(station)
            center += right * (lo + 0.75 if side == "left" else hi - 0.75)
            wheels = [Point(center + heading * shift).buffer(0.28, quad_segs=ARC).boundary.buffer(0.045, quad_segs=ARC)
                      for shift in (-0.55, 0.55)]
            frame_line = LineString([center - heading * 0.55, center - right * 0.2,
                                     center + heading * 0.55, center + right * 0.15,
                                     center - heading * 0.55])
            marks.extend([*wheels, stroke(frame_line, 0.09)])
    for direction in ((1,) if section["ow"] else (1, -1)):
        n = lane_count(section, direction)
        lo, hi = lane_bounds(section, direction)
        for index in range(1, n):
            offset = (lo + (hi - lo) * index / n) * direction
            paint_stations = stations
            if index == 1 and (opening := section.get("left_lane_opening")):
                paint_stations = stations[stations >= opening * 0.34]
            if taper := section.get("lane_taper"):
                end_name, length, side = taper
                fading = (index in (1, n - 1) if side == "both" else index == (1 if side == "left" else n - 1))
                if fading:
                    distance = stations if end_name == "start" else edge.line.length - stations
                    for end, span, _, _, *hold in section.get("tapers", ()):
                        if end == end_name:
                            length = span
                            distance = distance - (hold[0] if hold else 0)
                            break
                    paint_stations = stations[distance >= length * 0.33]
            if len(paint_stations) > 1:
                shifted = edge.trace(0.5 + offset / section["w"], paint_stations, lane_aligned=True)
                marks.extend(stroke(piece, 0.14) for piece in dash(shifted))
        if not section["ow"] and direction == 1:
            marks.append(stroke(edge.trace(0.5 + lo / section["w"], stations), 0.15))
    return marks


def turn_arrow(p, heading, turn):
    right = np.array([-heading[1], heading[0]])
    side = -1 if turn.endswith("left") else 1 if turn.endswith("right") else 0
    stem = p - 1.6 * heading
    elbow = p + 0.45 * heading
    tip = p + (elbow - p if side else heading * 1.65) + right * (side * 1.05)
    base = tip - unit(tip - elbow) * 0.59
    normal = right if not side else heading
    return stroke(LineString([stem, elbow, base]), 0.22).union(
        Polygon([tip, base + normal * 0.36, base - normal * 0.36]))


def approach_arrows(edge, station, movements, direction=1):
    painted = lane_turns(edge.section, direction)
    inferred = [set() for _ in range(lane_count(edge.section, direction))]
    for movement in movements:
        if "turn" not in movement or movement.get("from_direction", 1) != direction:
            continue
        if edge.id == movement["from"]:
            inferred[movement["from_lane"]].add(movement["turn"])
        elif movement["via"] and edge.id == movement["via"][0]:
            lane = 0 if movement.get("follow_via") else movement["from_lane"]
            if lane < len(inferred):
                inferred[lane].add("through" if movement.get("follow_via") else movement["turn"])
    arrows = []
    for lane, fallback in enumerate(inferred):
        kinds = (painted[lane] if painted else frozenset()) or fallback
        p, heading = edge.port(station, lane, direction)
        arrows.extend(turn_arrow(p, heading, kind) for kind in sorted(kinds))
    return arrows


def junction_mouth_zone(edges, layout, asphalt):
    """Where an approach has already entered its junction: the footprints of the other roads, the rounded corners and the
    crossings (with the stop line behind each).  A lane arrow is never drawn in here."""
    by_id = {edge.id: edge for edge in edges}
    zone = []
    for x, y, radius in layout["corner_zones"]:
        zone.append(Point(x, y).buffer(radius, quad_segs=ARC))
    for group in layout["crossings"]:
        for way, station in group:
            try:
                point, heading, right, lo, hi = crossing_span(by_id[way], station, asphalt)
            except ValueError:
                continue
            centre = point + right * ((lo + hi) / 2)
            zone.append(stroke(LineString([centre - heading * 5.5, centre + heading * 3.5]), hi - lo + 0.6))
    return dict(edges=by_id, corners=unary_union(zone) if zone else Polygon(),
                tree=STRtree([footprint(edge) for edge in edges]), ids=[edge.id for edge in edges],
                shapes=[footprint(edge) for edge in edges])


def clear_arrow_station(edge, station, direction, zone, limit=24.0):
    """Slide an approach's lane arrows back, away from the junction, until they stand clear of it (other roads' asphalt,
    the corners, the crossings): they belong before the stop line, never in the crossing or the junction."""
    start = station
    for step in np.arange(0.0, limit, 1.0):
        at = start - direction * step
        if not 2.5 <= at <= edge.line.length - 2.5:
            break
        centre, heading, right = frame(edge.line, at)
        lo, hi = edge.cross_section(at)
        probe = stroke(LineString([centre - heading * 2.2 + right * ((lo + hi) / 2),
                                   centre + heading * 2.4 + right * ((lo + hi) / 2)]), hi - lo - 1.0)
        others = [i for i in zone["tree"].query(probe, predicate="intersects") if zone["ids"][i] != edge.id]
        if not zone["corners"].intersects(probe) and not any(zone["shapes"][i].intersection(probe).area > 0.15 for i in others):
            return at
    return station


def yield_teeth(edge, station):
    p, heading, right = frame(edge.line, station)
    lo, hi = edge.cross_section(station)
    base = 0.43
    pitch = 0.66
    count = max(1, math.floor((hi - lo - 0.28 - base) / pitch) + 1)
    centers = (lo + hi) / 2 + (np.arange(count) - (count - 1) / 2) * pitch
    return [Polygon([p + right * (offset - base / 2), p + right * (offset + base / 2),
                     p + right * offset - heading * (base * 1.5)]) for offset in centers]


def edge_band(edge, side, width):
    stations = np.linspace(0, edge.line.length, math.ceil(edge.line.length * 2) + 1)
    fraction = 0 if side == "left" else 1
    inner = list(merged(edge.trace(fraction, stations)).coords)
    outer = list(merged(edge.trace(fraction, stations, -width if side == "left" else width)).coords)
    return make_valid(Polygon(inner + outer[::-1]))


def crossing_span(edge, station, asphalt):
    point, heading, right = frame(edge.line, station)
    lo, hi = edge.cross_section(station)
    probe = LineString([point + right * (lo - 3.5), point + right * (hi + 3.5)])
    surface = probe.intersection(asphalt)
    spans = [part for part in getattr(surface, "geoms", (surface,))
             if part.geom_type == "LineString" and not part.is_empty and len(part.coords) >= 2]
    if not spans:
        raise ValueError(f"No asphalt at crossing on edge {edge.id} at {station:.2f} m")
    span = min(spans, key=lambda part: part.distance(Point(point)))
    lo, hi = sorted((np.array(span.coords[i]) - point) @ right for i in (0, -1))
    return point, heading, right, lo, hi


def slip_edge_arc(surfaces, edges, join):
    source, target, before, after = join[:4]
    first, last = edges[source], edges[target]
    start_station = first.line.length - before
    a = Point(first.trace(1, [start_station, start_station + 0.1]).coords[0])
    b = Point(last.trace(1, [after, after + 0.1]).coords[0])
    index = min(range(len(surfaces)), key=lambda i: surfaces[i].exterior.distance(a) + surfaces[i].exterior.distance(b))
    surface = orient(surfaces[index], sign=1)
    ring = LineString(surface.exterior.coords)
    start, end = sorted((ring.project(a), ring.project(b)))
    between = substring(ring, start, end)
    around = LineString(list(substring(ring, end, ring.length).coords)
                        + list(substring(ring, 0, start).coords)[1:])
    arc, remainder = (between, around) if between.length <= around.length else (around, between)
    return index, arc, remainder


def blend_slip_edges(asphalt, edges, joins, report=None):
    """Blend each continuous outer asphalt edge, returning its sidewalk replacement zone."""
    surfaces = polys(asphalt)
    patches = []
    for join in joins:
        index, arc, remainder = slip_edge_arc(surfaces, edges, join)
        if report is not None and len(join) > 4 and arc.length > join[4]:
            report.append(dict(kind="sidewalk_join_needs_layout", source=join[0], target=join[1]))
            continue
        smoothed = smooth_connector(arc, 0, passes=85, blend_length=7)
        rebuilt = Polygon(list(smoothed.coords) + list(remainder.coords)[1:], surfaces[index].interiors)
        if not rebuilt.is_valid:
            if report is None:
                raise ValueError(f"Invalid outer asphalt blend for OSM ways {join[0]} and {join[1]}")
            report.append(dict(kind="sidewalk_join_needs_layout", source=join[0], target=join[1]))
            continue
        surfaces[index] = rebuilt
        patches.append(arc.buffer(-3.65, single_sided=True, quad_segs=ARC).union(smoothed.buffer(-3.65, single_sided=True, quad_segs=ARC)))
    return unary_union(surfaces), patches


def median_cut_through(a, b):
    """A level crossing link with flared, rounded mouths at the carriageways."""
    direction = unit(b - a)
    walk = LineString([a - 0.45 * direction, b + 0.45 * direction]).buffer(1.35, quad_segs=ARC)
    mouths = unary_union([Point(a).buffer(1.65, quad_segs=ARC), Point(b).buffer(1.65, quad_segs=ARC)])
    return walk.union(mouths).buffer(0.4, quad_segs=ARC).buffer(-0.4, quad_segs=ARC)


def pedestrian_geometry(edges, layout, walks, asphalt, bounds, refuges, sidewalk_patches, divider):
    """Build road-owned walking surfaces, then admit only attached OSM path spurs."""
    sidewalks, curbs, links, zebras, crossing_areas = [], [], [], [], []
    for way, sides in layout["road_edges"].items():
        for side, feature in zip(("left", "right"), sides):
            if feature == "sidewalk":
                sidewalks.append(edge_band(edges[int(way)], side, 2.4))
            elif feature == "curb":
                curbs.append(edge_band(edges[int(way)], side, 0.32))
    sidewalk = unary_union(sidewalks).buffer(0.6, quad_segs=ARC).buffer(-0.6, quad_segs=ARC).intersection(bounds).difference(asphalt)
    sidewalk_outline = asphalt.buffer(2.4, quad_segs=ARC).difference(asphalt)
    for patch in sidewalk_patches:
        sidewalk = sidewalk.difference(patch).union(sidewalk_outline.intersection(patch)).intersection(bounds)
    if layout.get("source") == "osm-topology" and not sidewalk.is_empty:
        # A turning envelope can consume most of a nominal sidewalk. Follow
        # its finished kerb around the corner, keeping the 2.4 m walk width.
        # Close short seams and round exposed ends before cutting the ramps.
        reach = sidewalk.buffer(1.6, quad_segs=ARC)
        sidewalk = sidewalk_outline.intersection(reach).intersection(bounds)
        sidewalk = sidewalk.buffer(-0.38, quad_segs=ARC).buffer(0.38, quad_segs=ARC).difference(asphalt)
    if not divider.is_empty:
        sidewalk = sidewalk.difference(divider)
    sidewalk = polygonal(sidewalk)
    # Follow the final asphalt where a road edge or a median nose calls for a curb.
    # The raw section bands only classify the edge and may be covered by the apron.
    returns = [Point(x, y).buffer(radius, quad_segs=ARC) for x, y, radius in layout.get("curb_returns", [])]
    curb_zone = unary_union([unary_union(curbs).buffer(0.9, quad_segs=ARC), refuges, *returns])
    if not divider.is_empty:
        curb_zone = curb_zone.union(divider)
    outline = asphalt.buffer(0.32, quad_segs=ARC).difference(asphalt)
    curb = outline.intersection(curb_zone).intersection(bounds).difference(sidewalk)

    terminals = {}
    cuts = []
    median_pairs = {frozenset((abs(a), abs(b))) for near, far in layout.get("median_corridors", [])
                    for a in near for b in far}
    for group in layout["crossings"]:
        last = None
        previous_way = None
        for way, station in group:
            point, heading, right, lo, hi = crossing_span(edges[way], station, asphalt)
            ends = (point + right * lo, point + right * hi)
            terminals[way] = ends
            strip = stroke(LineString(ends), 3.1)
            road = strip.intersection(asphalt)
            crossing_areas.append(road)
            for offset in np.arange(lo + 0.32, hi - 0.12, 0.82):
                p = point + right * offset
                zebras.append(stroke(LineString([p - heading * 1.55, p + heading * 1.55]), 0.44).intersection(road))
            links.append(stroke(LineString([point + right * (lo - 2.4), point + right * (hi + 2.4)]), 2.1))
            if last is not None:
                a, b = min(((a, b) for a in last for b in ends), key=lambda pair: np.linalg.norm(pair[1] - pair[0]))
                if frozenset((previous_way, way)) in median_pairs:
                    cuts.append(median_cut_through(a, b))
                else:
                    links.append(stroke(LineString([a, b]), 2.1))
            last = ends
            previous_way = way

    for a_way, a_side, b_way, b_side in layout.get("refuge_links", []):
        a = terminals[a_way][int(a_side == "right")]
        b = terminals[b_way][int(b_side == "right")]
        links.append(stroke(LineString([a, b]), 2.1))
    cut_throughs = polygonal(unary_union(cuts).intersection(bounds).difference(asphalt))
    # Close short gaps from isolated inferred ramps to an existing sidewalk.
    # Do not bridge a road or median, even where the opposite pavement is nearer.
    if layout.get("source") == "osm-topology" and not sidewalk.is_empty:
        for ends in terminals.values():
            for end in ends:
                point = Point(end)
                if sidewalk.distance(point) <= 1.35 or refuges.distance(point) < 0.4:
                    continue
                target = shapely.shortest_line(point, sidewalk)
                if target.length > 3.5:
                    continue
                a, b = map(np.asarray, target.coords)
                delta = (b - a) / target.length
                patch = stroke(LineString([a + delta * 0.4, b + delta * 0.35]), 1.8)
                if (bounds.covers(patch) and patch.disjoint(asphalt) and patch.disjoint(divider)
                        and patch.disjoint(refuges)):
                    links.append(patch)
    routes = polygonal(unary_union(links).intersection(bounds).difference(asphalt))
    curb = curb.union(cut_throughs.buffer(0.32, quad_segs=ARC).difference(asphalt).difference(sidewalk))
    curb = unary_union(polys(curb.difference(routes).difference(cut_throughs)))
    slip_edges = unary_union([edge_band(edge, "left", 0.55) for edge in edges.values()
                              if edge.section["cls"].endswith("_link") and edge.section["ow"]]) if layout.get("source") == "osm-topology" else Polygon()
    active_refuges = unary_union([refuge for refuge in polys(refuges)
                                  if refuge.intersection(routes).area > 0.1
                                  or refuge.boundary.intersection(slip_edges.buffer(0.15, quad_segs=ARC)).length >= 3])
    # A ramp loop can enclose an entire block. Keep a continuous raised rim,
    # but leave room for the original ground and any mapped paths inside.
    if layout.get("source") == "osm-topology":
        interiors = [part.buffer(-2.4, quad_segs=ARC) for part in polys(active_refuges)
                     if part.area > REFUGE_AREA]
        if interiors:
            active_refuges = active_refuges.difference(unary_union(interiors))
    sidewalk_base = polygonal(sidewalk.union(active_refuges).difference(asphalt).difference(curb))
    # On an existing sidewalk or refuge, only the curb ramp needs its own mesh.
    ramps = routes.intersection(asphalt.buffer(1.35, quad_segs=ARC))
    landings = routes.difference(sidewalk_base).union(ramps).difference(cut_throughs)
    paths = []
    for line, width, _ in walks:
        clipped = stroke(line, width).intersection(bounds).difference(asphalt)
        if not divider.is_empty:
            clipped = clipped.difference(divider)
        paths.extend(polys(clipped))
    walking_links = polygonal(landings.union(cut_throughs))
    # OSM often splits a footpath at a gate or branch. Test attachment of
    # the connected path after clipping roads, not of each way in isolation.
    usable = unary_union(paths).difference(curb)
    attached = [part for part in polys(usable) if part.intersection(sidewalk_base).area > 0.12]
    footpaths = unary_union(attached).difference(sidewalk_base).difference(walking_links)
    return (sidewalk_base.difference(walking_links), curb, landings, cut_throughs,
            footpaths, unary_union(crossing_areas), zebras)


def polygonal(shape):
    """Keep raised surfaces polygonal when an overlay also produces stray lines or points."""
    return shape if shape.geom_type in {"Polygon", "MultiPolygon"} else unary_union(polys(shape))


def _slanted_prism(mesh, shape, asphalt, y0, y1, top, side, slant=0.08, cap=0.0, cap_col=None):
    """Raised slab with a slanted curb face along asphalt-facing edges and optional stone cap."""
    shape = polygonal(shape)
    if shape.is_empty:
        return
    if not asphalt.is_empty and slant > 0:
        band = polygonal(shape.intersection(asphalt.buffer(slant, quad_segs=ARC)))
        if not band.is_empty:
            shapely.prepare(asphalt)
            rest = polygonal(shape.difference(band))
            mesh.poly(
                band,
                lambda x, y, _a=asphalt, _y1=y1, _s=slant: _y1 * np.minimum(1.0, shapely.distance(_a, shapely.points(x, y)) / _s),
                side,
            )
            if cap > 0 and cap_col is not None and not rest.is_empty:
                cap_strip = polygonal(rest.intersection(asphalt.buffer(slant + cap, quad_segs=ARC)))
                if not cap_strip.is_empty:
                    mesh.poly(cap_strip, y1, cap_col)
                    rest = polygonal(rest.difference(cap_strip))
            if not rest.is_empty:
                mesh.poly(rest, y1, top)
            road_edge = asphalt.buffer(0.02, quad_segs=ARC)
            for p in polys(merged(shape)):
                for ring in (p.exterior.coords, *(r.coords for r in p.interiors)):
                    non_road = LineString(ring).difference(road_edge)
                    for seg in getattr(non_road, "geoms", (non_road,)):
                        if seg.geom_type == "LineString" and len(seg.coords) >= 2:
                            mesh.wall_ring(seg.coords, y0, y1, side)
            return
    mesh.prism(shape, y0, y1, top, side)


def median_corridors(edges, layout):
    for near, far in layout.get("median_corridors", []):
        sides = []
        for chain in (near, far):
            points = []
            for way in chain:
                coords = list(edges[abs(way)].line.coords)
                points.extend(coords if way > 0 else coords[::-1])
            sides.append(points)
        yield make_valid(Polygon(sides[0] + sides[1][::-1]))


def median_corridor_geometry(edges, layout):
    """Join adjoining mapped carriageway pairs across their OSM way seams."""
    return unary_union([poly for corridor in median_corridors(edges, layout) for poly in polys(corridor)]).buffer(
        0.8, quad_segs=ARC).buffer(-0.8, quad_segs=ARC)


def protected_median(edges, layout, raw_pavement, bounds):
    corridor = median_corridor_geometry(edges, layout).intersection(bounds)
    # Round out slivers at the caps of adjacent OSM ways. Keep the lengthwise divider
    # while allowing explicitly mapped transverse carriageways through it.
    return corridor.difference(raw_pavement.buffer(0.12, quad_segs=ARC).buffer(-0.12, quad_segs=ARC)).buffer(-0.26, quad_segs=ARC).buffer(0.26, quad_segs=ARC)


def median_landscape(edges, layout, greens, asphalt, bounds, reserved):
    """Use mapped grass to select planted medians; the carriageways set their shape."""
    mapped = polygonal(unary_union(greens).intersection(bounds))
    planted = []
    corridors = (polys(median_corridor_geometry(edges, layout)) if layout.get("source") == "osm-topology"
                 else median_corridors(edges, layout))
    for corridor in corridors:
        median = unary_union(polys(corridor.intersection(bounds).difference(asphalt)))
        if mapped.intersection(median).area > 5:
            planted.append(median)
    return polygonal(mapped.union(unary_union(planted))).difference(polygonal(reserved))


def place_traffic_furniture(edges, layout, asphalt, landings, report=None, on_asphalt=None):
    """Set poles beside the traffic lane or crosswalk, clear of the pedestrian entries."""
    stations = dict(item for group in layout["crossings"] for item in group)
    blocked = asphalt.buffer(0.22, quad_segs=ARC).union(landings.buffer(0.24, quad_segs=ARC))
    devices = []
    occupied = []

    def clear(position):
        if on_asphalt and on_asphalt(position):
            return False
        return not blocked.covers(Point(position)) and all(
            np.linalg.norm(position - other) >= 0.62 for other in occupied
        )

    def roadside(kind, way, station, side):
        edge = edges[way]
        for shift in (0, -0.6, 0.6, -1.3, 1.3):
            try:
                p, heading, right, lo, hi = crossing_span(edge, station + shift, asphalt)
            except ValueError:
                continue
            for offset in (0.58, 0.9, 1.25, 1.7, 2.1):
                position = p + right * ((lo if side < 0 else hi) + side * offset)
                if not clear(position):
                    continue
                facing = right * -side if kind == "pedestrian_signal" else -heading
                devices.append(dict(kind=kind, way=way, station=round(station + shift, 2),
                                    side="left" if side < 0 else "right",
                                    position=position.tolist(), facing=facing.tolist()))
                occupied.append(position)
                return
        if report is not None:
            report.append(dict(kind="pole_location_needs_layout", device=kind, edge=way))
        else:
            raise ValueError(f"No clear pole location for {kind} on OSM way {way} at {station:.1f} m")

    def gantry(way, stop):
        edge = edges[way]
        try:
            p, heading, right, lo, hi = crossing_span(edge, stop, asphalt)
        except ValueError:
            supports = [None]
        else:
            supports = [next((position for inset in (0.75, 1.05, 1.4, 1.85, 2.55, 3.05, 4.05, 5.05, 6.05)
                              if clear(position := p + right * (lateral + side * inset))), None)
                        for lateral, side in ((lo, -1), (hi, 1))]
        pads = [point for point in supports if point is not None]
        if pads:
            heads = []
            for i in range(lane_count(edge.section)):
                lane_point, _ = edge.port(stop, i, 1)
                heads.append(dict(lane=i, position=(p + right * ((lane_point - p) @ right)).tolist()))
            beam = pads
            if len(pads) == 1:
                far = heads[-1 if supports[0] is not None else 0]["position"]
                tip = cantilever_tip(pads[0], far)
                if tip is not None:
                    beam = [pads[0], tip]
            if len(beam) == 2:
                devices.append(dict(kind="vehicle_gantry", way=way, station=stop, facing=(-heading).tolist(),
                                    supports=[point.tolist() for point in pads], heads=heads,
                                    beam=[point.tolist() for point in beam], clearance_m=GANTRY_CLEARANCE))
                occupied.extend(pads)
                return
        if report is not None:
            report.append(dict(kind="gantry_location_needs_layout", edge=way))
            roadside("vehicle_signal", way, stop, 1)
        else:
            raise ValueError(f"No clear gantry supports for OSM way {way}")

    for way in layout["stop_lines"]:
        stop = stations[way] - 3.4
        if lane_count(edges[way].section) >= 2:
            gantry(way, stop)
        else:
            roadside("vehicle_signal", way, stop, 1)
        roadside("vehicle_signal", way, stations[way] + 3.3, -1)
    for way in layout.get("pedestrian_signals", []):
        for side in (-1, 1):
            roadside("pedestrian_signal", way, stations[way] + 2.45, side)
    for kind, way, at, side in layout.get("signs", []):
        station = edges[way].line.length + at if at < 0 else at
        roadside(kind, way, station, -1 if side == "left" else 1)
    return devices


def compile_scene(edges, layout, walks, greens, bounds, report=None, *, mesh=None, preview=True, furniture_sink=None):
    """Return mesh plus the compiled movements, their conflicts and the paved footprint."""
    by_id = {edge.id: edge for edge in edges}
    movements = layout["movements"]
    if len({spec["id"] for spec in movements}) != len(movements):
        raise ValueError("Movement IDs must be unique")
    routes = compile_movements(by_id, movements)
    road_footprints = [poly for edge in edges for poly in polys(footprint(edge))]
    asphalt = unary_union(road_footprints)
    inferred = layout.get("source") == "osm-topology"
    divider = (protected_median(by_id, layout, asphalt, bounds)
               if inferred else Polygon())
    # A routing mistake should fail review before it can pave an unmapped lot.
    safe_area = asphalt.buffer(3.5, quad_segs=ARC)
    for spec, line in routes:
        if not line.is_simple or not safe_area.covers(line) or not bounds.covers(line):
            raise ValueError(f"Invalid or off-road movement {spec['id']}")
    # Sweep the vehicle envelope through the actual lane connectors to form the
    # apron. This leaves unmapped gaps and medians outside the sweep intact.
    envelopes = {spec["id"]: line.buffer(spec.get("sweep_width", 2.94) / 2, cap_style="flat", quad_segs=ARC)
                 for spec, line in routes}
    swept = unary_union(list(envelopes.values()))
    divider = divider.difference(swept)
    asphalt = asphalt.union(swept)
    added = []                       # the rounded corners, joined to the asphalt in one go (one big union, not one per corner)
    for x, y, radius in layout["corner_zones"]:
        zone = Point(x, y).buffer(radius, quad_segs=ARC)
        window = zone.buffer(4, quad_segs=ARC)
        local = asphalt.intersection(window)
        if near := [patch.intersection(window) for patch in added if patch.intersects(window)]:
            local = unary_union([local, *near])
        added.append(local.buffer(1.45, quad_segs=ARC).buffer(-1.45, quad_segs=ARC).intersection(zone))
    if added:
        asphalt = unary_union([asphalt, *added])
    asphalt = asphalt.intersection(bounds).difference(divider) if inferred else asphalt.intersection(bounds)
    holes = [Polygon(ring) for poly in polys(asphalt) for ring in poly.interiors]
    fill = [hole for hole in holes if hole.area < 15 and hole.buffer(-0.65, quad_segs=ARC).area < 1]
    refuges = [hole for hole in holes if 15 <= hole.area < 190
               and (not inferred or hole.intersection(divider).area < hole.area * 0.2)]
    rounding = list(layout.get("refuge_rounding", []))
    rounded_tips = []
    if inferred:
        slip_inside = unary_union([edge_band(edge, "left", 0.55) for edge in edges
                                  if edge.section["cls"] in {"primary_link", "secondary_link", "tertiary_link"}
                                  and edge.section["ow"]])
        for hole in holes:
            if (hole.area >= 15 and hole.intersection(divider).area < hole.area * 0.2
                    and hole.boundary.intersection(slip_inside.buffer(0.12, quad_segs=ARC)).length >= 5):
                seed = hole.representative_point()
                rounding.append([seed.x, seed.y, 1])
    for x, y, radius in rounding:
        seed = Point(x, y)
        hole = next((hole for hole in holes if hole.contains(seed)), None)
        if hole is None:
            raise ValueError(f"No enclosed refuge at ({x}, {y})")
        rounded = hole.buffer(-radius, quad_segs=ARC).buffer(radius, quad_segs=ARC).intersection(hole)
        refuges = [refuge for refuge in refuges if refuge is not hole] + [rounded]
        removed = hole.difference(rounded)
        fill.append(removed)
        if inferred:
            rounded_tips.append(removed)
    asphalt = asphalt.union(unary_union(fill))
    if inferred:
        asphalt = asphalt.difference(divider)
    blended, sidewalk_patches = blend_slip_edges(asphalt, by_id, layout.get("sidewalk_curves", []), report)
    if report is not None and sidewalk_patches and any(env.difference(blended).area > 0.01 for env in envelopes.values()):
        report.append(dict(kind="sidewalk_join_would_reduce_lane_clearance"))
        sidewalk_patches = []
    else:
        asphalt = blended
    refuges = unary_union(refuges)
    if inferred:
        layout = dict(layout)
        valid_groups = []
        for group in layout["crossings"]:
            try:
                for way, station in group:
                    crossing_span(by_id[way], station, asphalt)
            except ValueError:
                if report is not None:
                    report.append(dict(kind="crossing_without_asphalt", ways=[way for way, _ in group]))
            else:
                valid_groups.append(group)
        layout["crossings"] = valid_groups
    crossing_retries = set()
    while True:
        pavement, curb, landings, cut_throughs, paths, crossings, zebras = pedestrian_geometry(
            by_id, layout, walks, asphalt, bounds, refuges, sidewalk_patches, divider)
        if not inferred:
            break
        walkable = unary_union([pavement, cut_throughs, paths])
        invalid = []
        shifted = False
        for group in layout["crossings"]:
            gap = 0.0
            for way, station in group:
                point, _, right, lo, hi = crossing_span(by_id[way], station, asphalt)
                gap = max(gap, *(walkable.distance(Point(point + right * lateral))
                                 for lateral in (lo - 0.3, hi + 0.3)))
            if gap <= 2:
                continue
            if len(group) == 1 and group[0][0] not in crossing_retries:
                way, station = group[0]
                crossing_retries.add(way)
                edge = by_id[way]
                for shift in (2, -2, 4, -4, 6, -6):
                    at = station + shift
                    if not 3 <= at <= edge.line.length - 3:
                        continue
                    try:
                        point, _, right, lo, hi = crossing_span(edge, at, asphalt)
                    except ValueError:
                        continue
                    if (bounds.buffer(-2, quad_segs=ARC).covers(Point(point)) and
                            all(walkable.distance(Point(point + right * lateral)) <= 2
                                for lateral in (lo - 0.3, hi + 0.3))):
                        group[0][1] = round(at, 3)
                        shifted = True
                        break
                else:
                    invalid.append((gap, group))
            else:
                invalid.append((gap, group))
        if shifted:
            continue
        if not invalid:
            break
        _, remove = max(invalid, key=lambda item: item[0])
        if report is not None:
            report.append(dict(kind="crossing_without_final_landing", ways=[way for way, _ in remove]))
        layout["crossings"] = [group for group in layout["crossings"] if group is not remove]
    if inferred:
        visible_ways = {way for group in layout["crossings"] for way, _ in group}
        layout["stop_lines"] = [way for way in layout["stop_lines"] if way in visible_ways]
        layout["pedestrian_signals"] = [way for way in layout.get("pedestrian_signals", []) if way in visible_ways]
        layout["signs"] = [item for item in layout.get("signs", []) if item[0] != "crossing" or item[1] in visible_ways]
    reserved = unary_union([asphalt, pavement, curb, landings, cut_throughs, paths])
    grass = median_landscape(by_id, layout, greens, asphalt, bounds, reserved)
    if inferred and not preview:
        grass = grass.intersection(divider.union(refuges))
    # Keep pedestrian refuges at sidewalk height. Only the longitudinal
    # divider rises twice as high. Never cover a crossing or its ramp.
    median = divider if inferred else protected_median(by_id, layout, asphalt, bounds)
    planted = Polygon()
    if not median.is_empty:
        # Tile edges can contribute isolated lines and points. Only area
        # features cut a hole in the raised divider.
        mask = polygonal(unary_union([asphalt, pavement, landings, cut_throughs, paths]))
        median = polygonal(median.difference(mask))
        grass = polygonal(grass)
        planted = polygonal(median.intersection(grass))
        if layout.get("planted_ways"):
            bands = unary_union([edge_band(by_id[way], "left", 12) for way in layout["planted_ways"]])
            planted = polygonal(planted.union(median.intersection(bands)))
        grass = grass.difference(median)
    marks = []
    junction_zone = junction_mouth_zone(edges, layout, asphalt)
    clear = {}
    for way, start, end in layout["unmarked"]:
        edge = by_id[way]
        clear[way] = [start, end if end is not None else edge.line.length]
    for edge in edges:
        begin, end = clear.get(edge.id, [0.0, edge.line.length])
        marks.extend(approach_paint(edge, begin, end))
    if layout.get("source") == "osm-topology" and road_footprints:
        footprint_array = np.asarray(road_footprints, dtype=object)
        neighbors = STRtree(footprint_array).query(footprint_array, predicate="intersects")
        overlaps = [road_footprints[i].intersection(road_footprints[j])
                    for i, j in neighbors.T if i < j]
        shared_pavement = unary_union([overlap for overlap in overlaps if overlap.area > 0.35])
        painted = unary_union(marks).difference(shared_pavement.buffer(0.6, quad_segs=ARC))
        if rounded_tips:
            painted = painted.difference(unary_union(rounded_tips).buffer(0.5, quad_segs=ARC))
        marks = [painted]
    crossing_stations = dict(item for group in layout["crossings"] for item in group)
    for way in layout["stop_lines"]:
        edge = by_id[way]
        station = crossing_stations[way] - 3.4
        p, _, right = frame(edge.line, station)
        left_edge, right_edge = edge.cross_section(station)
        marks.append(stroke(LineString([p + right * (left_edge + 0.28), p + right * (right_edge - 0.28)]), 0.34))
        marks.extend(approach_arrows(edge, clear_arrow_station(edge, max(0, station - 4.5), 1, junction_zone), movements))
    for item in layout.get("approach_arrows", []):
        way, station = item[:2]
        direction = item[2] if len(item) > 2 else 1
        edge = by_id[way]
        at = edge.line.length + station if station < 0 else station
        marks.extend(approach_arrows(edge, clear_arrow_station(edge, at, direction, junction_zone), movements, direction))
    for way, station in layout.get("yield_lines", []):
        marks.extend(yield_teeth(by_id[way], station))

    mesh = Mesh() if mesh is None else mesh
    if preview:
        mesh.poly(bounds, -0.075, (108, 123, 94))
    mesh.poly(asphalt, 0, (57, 61, 66))
    mesh.prism(grass, -0.065, 0.125, (111, 137, 82), (155, 150, 129))
    _slanted_prism(mesh, pavement, asphalt, -0.065, 0.145, (181, 175, 161), (154, 148, 136),
                   slant=0.08, cap=0.12, cap_col=(203, 197, 181))
    _slanted_prism(mesh, curb.difference(median) if not median.is_empty else curb, asphalt, -0.065, 0.155,
                   (203, 197, 181), (154, 148, 136), slant=0.08)
    if not median.is_empty:
        _slanted_prism(mesh, median.difference(planted), asphalt, -0.065, 0.290,
                       (203, 197, 181), (154, 148, 136), slant=0.10)
        _slanted_prism(mesh, planted, asphalt, -0.065, 0.290,
                       (111, 137, 82), (155, 150, 129), slant=0.10)
    mesh.prism(paths, -0.065, 0.145, (164, 157, 143), (136, 131, 121))
    # Backside sloped grass verge hugging the upper sidewalk lip down into the terrain.
    occupied = unary_union([asphalt, pavement, curb, landings, cut_throughs, paths, median, grass])
    verge = polygonal(pavement.buffer(0.80, quad_segs=ARC).difference(occupied).intersection(bounds))
    if not verge.is_empty:
        shapely.prepare(pavement)
        mesh.poly(
            verge,
            lambda x, y, _p=pavement: 0.133 - 0.198 * np.minimum(1.0, shapely.distance(_p, shapely.points(x, y)) / 0.80),
            (111, 137, 82),
            surface=False,
        )
    mesh.poly(landings, lambda x, y: 0.145 * np.minimum(1, shapely.distance(asphalt, shapely.points(x, y)) / 1.35),
              (181, 175, 161))
    # A flush pedestrian link through a median has a small lip above
    # the carriageway. Keep it distinct from the 6 cm drivable surface.
    mesh.poly(cut_throughs, 0.01, (181, 175, 161))
    paint = unary_union(marks).difference(crossings.buffer(0.25, quad_segs=ARC))
    mesh.poly(paint.union(unary_union(zebras)).intersection(asphalt.buffer(-0.08, quad_segs=ARC)), 0.011, PAINT, lit=False)
    if not preview:
        if furniture_sink is not None:
            furniture = place_traffic_furniture(by_id, layout, asphalt, landings.union(cut_throughs), report,
                                                getattr(mesh, "on_asphalt", None))
            furniture_sink(furniture, by_id, layout, asphalt)
        return mesh
    furniture = place_traffic_furniture(by_id, layout, asphalt, landings.union(cut_throughs), report)
    for device in furniture:
        if device["kind"] == "vehicle_gantry":
            draw_gantry(mesh, device)
        else:
            draw_device(mesh, device["kind"], device["position"], device["facing"])

    conflicts = []
    for (a, _), (b, _) in combinations(routes, 2):
        ae, be = envelopes[a["id"]], envelopes[b["id"]]
        if ae.intersection(be).area > 0.5:
            conflicts.append([a["id"], b["id"]])
    pedestrian = {"sidewalks": mapping(pavement), "footpath_links": mapping(paths),
                  "crossing_landings": mapping(landings.union(cut_throughs)), "crosswalks": mapping(crossings),
                  "medians": mapping(median), "median_cut_throughs": mapping(cut_throughs),
                  "non_walkable_curbs": mapping(curb)}
    return mesh, routes, conflicts, asphalt, furniture, pedestrian
