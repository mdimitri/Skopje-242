"""Infer a road-candidate layout from local OSM topology and mapped controls."""
from collections import defaultdict
from dataclasses import dataclass
import math

import numpy as np
from shapely.errors import GEOSException
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union

if __package__:
    from .road_candidate import REFUGE_AREA, compile_movements, crossing_span, edge_band, footprint, frame, lane_count, lane_turns, protected_median, polys, yield_teeth
else:
    from road_candidate import REFUGE_AREA, compile_movements, crossing_span, edge_band, footprint, frame, lane_count, lane_turns, protected_median, polys, yield_teeth

SIDEWALKS = {"primary", "secondary", "tertiary", "residential", "unclassified", "living_street", "trunk"}

# At Estakada even the straight carriageways are tagged as links. Each
# right turn uses the outside branch before the splitter, never a second
# turn across the nose. The east approach already has left|through arrows.
ESTAKADA_SLIPS = {41281282, 173057388, 41281287, 41281332}
PAST_SLIP = {1356142215, 190131813, 1318546204, 670094065}

# Skopje Dron2026, checked against the satellite mosaic. Do not invent
# crossings at these ramp mouths. Explicit OSM crossings still take priority.
MAPPED_CROSSINGS_ONLY = {
    # Bit Pazar, Nikola Karev below Krste Misirkov and the connecting loops.
    16670414, 16670717, 604657688, 1455821772, 670004546, 29468213,
    53205261, 53205262, 53205263, 53205265, 53205266, 911616874,
    16669688, 670081906, 34965561, 34965562, 34965563, 256848510, 173074758,
    16669663, 16669670, 1341964910, 670069960, 467474166, 378130487, 32813308, 35630374,
    # Estakada, both ramp junctions on Kiro Gligorov.
    22949402, 41281282, 173057375, 173057388, 190131813, 316762188,
    1325284182, 1325284183, 1325284185, 1325284187, 1356142215, 1356142216,
    41281287, 41281332, 190131811, 316762996, 670094065, 670094072,
    1325284186, 1325284188, 1325284189, 1325284191, 1318546204, 173057357,
    1303944661, 1318546206,
    # Partizanski Odredi between Pariska and 8 Septemvri. The planted
    # divider is continuous between the two junction crossings.
    671386086, 670277947, 670277946,
    # Through traffic under Estakada and beside the East Gate ramps.
    189980795, 1263252938, 1325538807, 465617661, 820362260, 229723332,
    190344884, 1325536641, 670297289, 1325536642, 173074795, 180068587,
    # Vladimir Komarov at the bus station. One crossing before the
    # splitter, no second zebra and gantry on the short through segment.
    1318547376, 1302557406, 1302557407, 1318547378, 174122653, 174122645,
    # Franjo Kluz. Crossings surround the fountain islands, not the
    # short approach between the two forks to their south.
    1302557408, 179806612, 174467371, 16671107, 174467381, 671864741,
    # Ilinden west of Manapo, Slovenija east of the industrial access
    # and Aleksandar Makedonski east of 16 Makedonska Brigada.
    670819549, 464926628, 895894833, 1051028772, 670032407, 190238168,
    # Jane Sandanski, northeast approach. The signal node is on the
    # approach, not a second intersection before the boulevard.
    173694072, 991342995,
}


def at_grade(tags):
    return tags.get("layer", "0") == "0" and all(tags.get(k, "no") == "no" for k in ("bridge", "tunnel"))


def normalize_ways(ways, shared_nodes):
    """Split shared interior nodes, keeping turn tags at the original travel ends."""
    normalized, originals = [], {}
    for way in sorted(ways, key=lambda way: way["id"]):
        nodes, geometry = way["nodes"], way["geometry"]
        start, last = 0, len(nodes) - 1
        # A service aisle can loop back to its own stem without sharing a
        # node with a second OSM way. Keep the closing bend as a separate
        # arm so the spline doesn't round straight through the junction.
        cuts = {i for i in range(1, last) if nodes[i] in shared_nodes}
        if nodes[-1] in nodes[1:-1]:
            cuts.update((nodes.index(nodes[-1], 1), last-1))
        if nodes[0] in nodes[1:-1]:
            cuts.update((1, nodes.index(nodes[0], 1)))
        shared = sorted(cuts)
        for end in [*shared, last]:
            tags = dict(way["tags"])
            if tags["highway"] == "motorway" and "oneway" not in tags:
                tags["oneway"] = "yes"
            if tags.get("junction") == "roundabout" and tags.get("oneway") in {"no", "0", "false"}:
                tags.pop("junction")
            if end != last:
                tags.pop("turn:lanes:forward", None)
                if tags.get("oneway") != "-1":
                    tags.pop("turn:lanes", None)
            if start != 0:
                tags.pop("turn:lanes:backward", None)
                if tags.get("oneway") == "-1":
                    tags.pop("turn:lanes", None)
            # Keep a stable segment identifier when the preview moves or is tiled.
            segment_id = way["id"] if not shared else 10_000_000_000_000 + way["id"] * 4096 + start
            normalized.append({**way, "id": segment_id, "original": way["id"], "nodes": nodes[start:end + 1],
                               "geometry": geometry[start:end + 1], "tags": tags})
            originals[segment_id] = way["id"]
            start = end
    return normalized, originals


@dataclass
class Arm:
    edge: object
    at_end: bool
    outward: np.ndarray

    @property
    def arrival(self):
        return 1 if self.at_end else -1

    @property
    def departure(self):
        return -self.arrival


def road_arms(edges):
    nodes = defaultdict(list)
    for edge in edges:
        for at_end in (False, True):
            station = edge.line.length if at_end else 0
            p, heading, _ = frame(edge.line, station)
            node = edge.nodes[-1 if at_end else 0]
            nodes[node].append((p, Arm(edge, at_end, -heading if at_end else heading)))
    return nodes


def restriction_rules(relations, originals_at_node, local_ways, report):
    """Apply direct via-node relations and withhold affected approaches for complex ones."""
    denied, allowed, withheld = defaultdict(set), defaultdict(set), set()
    for relation in relations:
        tags = relation.get("tags", {})
        if tags.get("type") not in {"restriction", "connectivity"}:
            continue
        roles = defaultdict(list)
        for member in relation.get("members", ()):
            roles[member["role"]].append((member["type"], member["ref"]))
        incoming = {ref for kind, ref in roles["from"] if kind == "way"} & local_ways
        if not incoming:
            continue
        restriction = tags.get("restriction", "")
        single = all(len(roles[k]) == 1 for k in ("from", "via", "to"))
        if single and restriction == "no_u_turn" and roles["from"] == roles["to"]:
            continue
        if (single and roles["via"][0][0] == "node" and roles["to"][0][0] == "way"
                and restriction.startswith(("no_", "only_"))
                and not any(key.startswith("restriction:") for key in tags)
                and not tags.get("except")):
            key = (roles["via"][0][1], next(iter(incoming)))
            rules = denied if restriction.startswith("no_") else allowed
            rules[key].add(roles["to"][0][1])
            continue
        report.append(dict(kind="unsupported_relation", relation=relation["id"], relation_type=tags["type"]))
        via_nodes = {ref for kind, ref in roles["via"] if kind == "node"}
        via_ways = {ref for kind, ref in roles["via"] if kind == "way"}
        for node, ways in originals_at_node.items():
            if node in via_nodes or ways & via_ways or not roles["via"]:
                withheld.update((node, way) for way in incoming & ways)
    return denied, allowed, withheld


def turn_kind(angle):
    if abs(angle) <= 35:
        return "through"
    return "right" if angle > 0 else "left"


def mapped_kind(turn):
    return "left" if turn.endswith("left") else "right" if turn.endswith("right") else turn


def lane_pairs(source, target, turn, continuation, fork_lanes=None):
    incoming = lane_count(source.edge.section, source.arrival)
    outgoing = lane_count(target.edge.section, target.departure)
    tags = lane_turns(source.edge.section, source.arrival)
    default = range(incoming) if turn == "through" or continuation else (0,) if turn == "left" else (incoming - 1,)
    if fork_lanes is not None:
        default = fork_lanes
    choices = []
    for i in range(incoming):
        marked = tags[i] if tags else ()
        match = sorted(tag for tag in marked if mapped_kind(tag) == turn)
        if match or (not marked and i in default):
            choices.append((i, match[0] if match else turn))
    # Preserve lane order. Use the inside lane for a left turn and the outside lane
    # for a right turn when the receiving section has spare lanes.
    base = max(0, outgoing - len(choices)) if turn == "right" else 0
    taper = target.edge.section.get("lane_taper")
    if (turn == "through" and taper and taper[0] == "start" and taper[2] == "left"
            and target.departure == 1 and outgoing == incoming + 1):
        base = 1
    for rank, (i, indication) in enumerate(choices):
        j = min(outgoing - 1, base + rank * min(len(choices), outgoing) // len(choices))
        yield i, j, indication


def sidewalk_sides(tags):
    sidewalk = tags.get("sidewalk", "")
    sides = {
        "both": ("sidewalk", "sidewalk"), "yes": ("sidewalk", "sidewalk"),
        "left": ("sidewalk", "curb"), "right": ("curb", "sidewalk"),
        "no": ("curb", "curb"), "none": ("curb", "curb"),
    }
    result = list(sides.get(sidewalk, ("sidewalk", "sidewalk") if tags["highway"] in SIDEWALKS else (None, None)))
    for i, side in enumerate(("left", "right")):
        flag = tags.get("sidewalk:" + side, tags.get("sidewalk:both"))
        if flag in {"yes", "separate", "no", "none"}:
            result[i] = "sidewalk" if flag in {"yes", "separate"} else "curb"
    return result[::-1] if tags.get("oneway") == "-1" else result


def paired_medians(edges, tags_by_edge, road_edges):
    """Recognize opposite, same-corridor one-ways with room for a median between them."""
    corridors = defaultdict(list)
    for edge in edges:
        tags = tags_by_edge[edge.id]
        identity = (tags.get("ref") or tags.get("name") or "").strip().casefold()
        if identity and edge.section["ow"] and edge.line.length >= 20:
            corridors[identity].append(edge)
    pairs = []
    for group in corridors.values():
        for i, a in enumerate(group):
            for b in group[i + 1:]:
                short, long = sorted((a, b), key=lambda edge: edge.line.length)
                good = 0
                for fraction in (0.2, 0.5, 0.8):
                    point, heading, right = frame(short.line, short.line.length * fraction)
                    s = long.line.project(Point(point))
                    if not 1 < s < long.line.length - 1:
                        continue
                    opposite, other_heading, other_right = frame(long.line, s)
                    delta = opposite - point
                    separation = np.linalg.norm(delta)
                    median = separation - (short.section["w"] + long.section["w"]) / 2
                    if (heading @ other_heading < -0.9 and delta @ right < -0.85 * separation
                            and delta @ other_right > 0.85 * separation and 1.1 <= median <= 16):
                        good += 1
                if good >= 2:
                    pairs.append([[a.id], [-b.id]])
                    road_edges[str(a.id)][0] = road_edges[str(b.id)][0] = "curb"
    return pairs


def fork_allocations(source, targets):
    """Reserve a separate lane for a mapped link when the lane counts balance."""
    if len(targets) != 2 or not source.edge.section["ow"]:
        return {}
    links = [(angle, arm) for angle, arm in targets if arm.edge.section["cls"].endswith("_link")]
    if len(links) != 1:
        return {}
    angle, slip = links[0]
    main_angle, main = next(item for item in targets if item[1] is not slip)
    slip_count = lane_count(slip.edge.section, slip.departure)
    main_count = lane_count(main.edge.section, main.departure)
    if slip_count + main_count != lane_count(source.edge.section, source.arrival):
        return {}
    if angle < main_angle:
        return {slip.edge.id: range(slip_count), main.edge.id: range(slip_count, slip_count + main_count)}
    return {main.edge.id: range(main_count), slip.edge.id: range(main_count, main_count + slip_count)}


def slip_sidewalk_curves(edges, node_arms, road_edges):
    """Apply the shared outer-edge blend to unambiguous right-hand slip lanes."""
    curves = []
    for edge in edges:
        if not edge.section["ow"] or not edge.section["cls"].endswith("_link") or edge.line.length < 15:
            continue
        split = [arm for _, arm in node_arms[edge.nodes[0]] if arm.edge is not edge]
        merge = [arm for _, arm in node_arms[edge.nodes[-1]] if arm.edge is not edge]
        incoming = [arm for arm in split if arm.at_end and arm.edge.section["ow"]]
        continuing = [arm for arm in split if not arm.at_end and arm.edge.section["ow"]]
        feeding = [arm for arm in merge if arm.at_end and arm.edge.section["ow"]]
        receiving = [arm for arm in merge if not arm.at_end and arm.edge.section["ow"]]
        if any(len(arms) != 1 for arms in (incoming, continuing, feeding, receiving)):
            continue
        source, main, feed, target = (arms[0].edge for arms in (incoming, continuing, feeding, receiving))
        _, _, right = frame(source.line, source.line.length)
        if (np.array(edge.line.interpolate(6).coords[0]) - np.array(main.line.interpolate(6).coords[0])) @ right <= 0:
            continue
        _, _, right = frame(target.line, 0)
        if (np.array(edge.line.interpolate(edge.line.length - 6).coords[0])
                - np.array(feed.line.interpolate(feed.line.length - 6).coords[0])) @ right <= 0:
            continue
        if any(road_edges[str(way.id)][1] != "sidewalk" for way in (source, target)):
            continue
        before, after = min(12, source.line.length / 4), min(16, target.line.length / 4)
        if min(before, after) < 5:
            continue
        road_edges[str(edge.id)] = ["curb", "sidewalk"]
        curves.append([source.id, target.id, before, after, 1.35 * (edge.line.length + before + after)])
    return curves


def lane_transition_profiles(node_arms, tags_by_edge, bounds, layout):
    """Blend lane changes along a continuous 25–50 m road corridor."""
    profiles = {}
    for hits in node_arms.values():
        if not 2 <= len(hits) <= 3 or not bounds.covers(Point(hits[0][0])):
            continue
        main = [arm for _, arm in hits if not arm.edge.section["cls"].endswith("_link")]
        if len(main) != 2:
            continue
        narrow, wide = sorted(main, key=lambda arm: arm.edge.section["lanes"])
        branch_lanes = 0
        if len(hits) == 3:
            branch = next(arm for _, arm in hits if arm.edge.section["cls"].endswith("_link"))
            if branch.at_end != wide.at_end:
                branch_lanes = lane_count(branch.edge.section, branch.arrival if branch.at_end else branch.departure)
                if wide.edge.section["lanes"] - narrow.edge.section["lanes"] == branch_lanes:
                    continue
        a, b = narrow.edge, wide.edge
        ta, tb = tags_by_edge[a.id], tags_by_edge[b.id]
        same_name = bool(ta.get("name")) and ta.get("name") == tb.get("name")
        same_ref = bool(ta.get("ref")) and ta.get("ref") == tb.get("ref")
        bridge_pair = bool(ta.get("_candidate_bridge")) != bool(tb.get("_candidate_bridge"))
        same_class = a.section["cls"].replace("_link", "") == b.section["cls"].replace("_link", "")
        oneway_pair = bool(a.section["ow"]) and bool(b.section["ow"])
        unnamed_pair = same_class and len(hits) == 2 and not (ta.get("name") or tb.get("name"))
        if (not (same_name or same_ref or unnamed_pair or (bridge_pair and same_class))
                or bool(a.section["ow"]) != bool(b.section["ow"])
                or (oneway_pair and narrow.at_end == wide.at_end) or narrow.outward @ wide.outward > -0.94
                or b.section["lanes"] - a.section["lanes"] not in (1, 2) or b.id in profiles
                or b.section.get("lane_taper") or b.section.get("tapers")):
            continue
        extra = b.section["w"] - a.section["w"] - branch_lanes * b.section["w"] / b.section["lanes"]
        if not 2 <= extra <= 7:
            continue
        # Walk forward across adjacent straight wide segments so short segments still achieve a 25–50 m taper.
        chain = [(b, "end" if wide.at_end else "start")]
        avail = b.line.length
        cur_edge, cur_at_end = b, wide.at_end
        seen_ids = {a.id, b.id}
        while avail < 50.0:
            far_node = cur_edge.nodes[0 if cur_at_end else -1]
            far_hits = node_arms.get(far_node, ())
            if len(far_hits) != 2:
                break
            cur_far = next((arm for _, arm in far_hits if arm.edge.id == cur_edge.id), None)
            nxt_arm = next((arm for _, arm in far_hits if arm.edge.id != cur_edge.id), None)
            if cur_far is None or nxt_arm is None or nxt_arm.edge.id in seen_ids:
                break
            ne = nxt_arm.edge
            if (ne.id in profiles or ne.section.get("lane_taper") or ne.section.get("tapers")
                    or bool(ne.section["ow"]) != bool(b.section["ow"])
                    or ne.section["lanes"] != b.section["lanes"]
                    or abs(ne.section["w"] - b.section["w"]) > 0.15
                    or cur_far.outward @ nxt_arm.outward > -0.94
                    or (oneway_pair and cur_far.at_end == nxt_arm.at_end)):
                break
            chain.append((ne, "end" if nxt_arm.at_end else "start"))
            avail += ne.line.length
            seen_ids.add(ne.id)
            cur_edge, cur_at_end = ne, nxt_arm.at_end
        # A short wide approach can share the same smoothstep with its
        # receiving road. Do not extend through a fork or a second transition.
        total_len = min(50.0, max(25.0, avail - 1.0))
        borrowed = max(0.0, total_len - avail)
        if borrowed:
            if (len(hits) != 2 or bridge_pair or a.line.length < borrowed
                    or a.section.get("tapers") or a.section.get("lane_taper")):
                layout.setdefault("short_transitions", []).append([a.id, b.id, avail])
                continue
            end = "end" if narrow.at_end else "start"
            entry = [end, total_len, -extra / 2, extra / 2, -avail]
            a.section.setdefault("tapers", []).append(entry)
            layout.setdefault("tapers", {}).setdefault(str(a.id), []).append(entry)
        turns = lane_turns(b.section)
        side = "right" if turns and any(t.endswith("right") for t in turns[-1]) and not (
            turns[0] and any(t.endswith("left") for t in turns[0])) else "left"
        if not oneway_pair or b.section["lanes"] - a.section["lanes"] - branch_lanes == 2:
            side = "both"
        elapsed = borrowed
        for seg, seg_end in chain:
            if elapsed >= total_len:
                break
            entry = [seg_end, total_len, extra / 2, -extra / 2] if elapsed == 0.0 else [seg_end, total_len, extra / 2, -extra / 2, -elapsed]
            seg.section.setdefault("tapers", []).append(entry)
            rem = min(seg.line.length, total_len - elapsed)
            seg.section["lane_taper"] = [seg_end, rem, side]
            profiles[seg.id] = [seg_end, rem, side]
            layout.setdefault("tapers", {}).setdefault(str(seg.id), []).append(entry)
            elapsed += seg.line.length
    layout["lane_tapers"] = {str(edge): profile for edge, profile in profiles.items()}
    return profiles


def align_slip_forks(node_arms):
    """Align right-hand slip lanes at their shared OSM nodes."""
    for hits in node_arms.values():
        if len(hits) != 3:
            continue
        arms = [arm for _, arm in hits]
        links = [arm for arm in arms if arm.edge.section["cls"].endswith("_link")]
        if len(links) != 1 or any(not arm.edge.section["ow"] for arm in arms):
            continue
        link = links[0]
        main = [arm for arm in arms if arm is not link and arm.at_end == link.at_end]
        receiving = [arm for arm in arms if arm is not link and arm.at_end != link.at_end]
        if len(main) != 1 or len(receiving) != 1:
            continue
        narrow, wide = main[0], receiving[0]
        if narrow.outward @ wide.outward > -0.94:
            continue
        narrow_lanes = lane_count(narrow.edge.section, 1)
        wide_lanes = lane_count(wide.edge.section, 1)
        if wide_lanes < narrow_lanes:
            continue
        wide_edge, narrow_edge, slip = wide.edge, narrow.edge, link.edge
        _, _, wide_right = frame(wide_edge.line, wide_edge.line.length if wide.at_end else 0)
        _, _, main_right = frame(narrow_edge.line, narrow_edge.line.length if narrow.at_end else 0)
        _, _, slip_right = frame(slip.line, slip.line.length if link.at_end else 0)
        near = min(6, slip.line.length / 2)
        branch_point = np.array(slip.line.interpolate(slip.line.length - near if link.at_end else near).coords[0])
        node_point = np.array(slip.line.interpolate(slip.line.length if link.at_end else 0).coords[0])
        if (branch_point - node_point) @ wide_right <= 0:
            continue
        left, right = wide_edge.cross_section(wide_edge.line.length if wide.at_end else 0)
        half_narrow = narrow_edge.section["w"] / 2
        main_shift = float((left * wide_right + half_narrow * main_right) @ main_right)
        # Match the outer lane centres even if the branch has a second lane.
        outside = right - wide_edge.section["w"] / (2 * wide_lanes)
        slip_lanes = lane_count(slip.section, 1)
        slip_shift = float(outside * (wide_right @ slip_right) - slip.section["w"] * (slip_lanes - 1) / (2 * slip_lanes))
        shifts = [(link, slip_shift)]
        if wide_lanes > narrow_lanes:
            shifts.append((narrow, main_shift))
        for arm, shift in shifts:
            length = min(25, arm.edge.line.length - 1)
            if length >= 8:
                arm.edge.section.setdefault("fork_shifts", []).append(("end" if arm.at_end else "start", length, shift))


def align_paired_zebras(layout, by_id):
    pairs = {frozenset((abs(a), abs(b))) for near, far in layout["median_corridors"] for a in near for b in far}
    for group in layout["crossings"]:
        for first, second in zip(group, group[1:]):
            if frozenset((first[0], second[0])) not in pairs:
                continue
            a, b = by_id[first[0]], by_id[second[0]]
            p, da, _ = frame(a.line, first[1])
            q, db, _ = frame(b.line, second[1])
            if da @ db > -0.85:
                continue
            center = Point((p + q) / 2)
            new = (a.line.project(center), b.line.project(center))
            if all(3 <= station <= edge.line.length - 3 and abs(station - old[1]) <= 6
                   for edge, station, old in zip((a, b), new, (first, second))):
                first[1], second[1] = (round(station, 3) for station in new)


def append_crossings(layout, edges, node_tags, crossing_guides, bounds, report):
    """Use mapped crossing nodes/ways with enough road run on both sides for a zebra."""
    used = set()
    mapped = set()
    for node, tags in node_tags.items():
        crossing = tags.get("crossing")
        if (tags.get("highway") == "crossing" and crossing not in {"unmarked", "no"}
                and tags.get("crossing:markings") != "no"):
            mapped.add(node)
    for guide in (*crossing_guides, *sorted(mapped)):
        touches = []
        for edge in edges:
            if isinstance(guide, int):
                if guide not in edge.nodes[1:-1]:
                    continue
                points = [node_tags[guide]["point"]]
            else:
                hit = edge.line.intersection(guide)
                points = [point for point in getattr(hit, "geoms", (hit,)) if point.geom_type == "Point"]
            for point in points:
                at = edge.line.project(point)
                if (3 <= at <= edge.line.length - 3 and edge.id not in used
                        and bounds.buffer(-2).covers(edge.line.interpolate(at))):
                    touches.append((edge.id, at, guide.project(point) if not isinstance(guide, int) else 0))
        group = []
        for edge, at, _ in sorted(touches, key=lambda item: item[2]):
            if edge not in used:
                used.add(edge)
                group.append([edge, round(at, 3)])
        if group:
            layout["crossings"].append(group)
        else:
            report.append(dict(kind="crossing_needs_review", node=guide if isinstance(guide, int) else None))


def infer_layout(layout, edges, ways, originals, node_tags, relations, crossing_guides, bounds, report):
    """Compile local topology into the same layout consumed by the authored junction."""
    by_id = {edge.id: edge for edge in edges}
    tags_by_edge = {way["id"]: way["tags"] for way in ways if way["id"] in by_id}
    layout.update(source="osm-topology", road_edges={str(edge): sidewalk_sides(tags) for edge, tags in tags_by_edge.items()},
                  corner_zones=[], unmarked=[], crossings=[], stop_lines=[], movements=[])
    relevant_nodes = road_arms(edges)
    profiles = lane_transition_profiles(relevant_nodes, tags_by_edge, bounds, layout)
    align_slip_forks(relevant_nodes)
    layout["median_corridors"] = paired_medians(edges, tags_by_edge, layout["road_edges"])
    layout["planted_ways"] = [edge.id for edge in edges if originals[edge.id] in {
        16670414, 16670717, 604657688, 1455821772, 670004546, 29468213, 16669663, 16669670,
        189980795, 1263252938, 1325538807, 465617661,
        820362260, 229723332, 173074807, 1325536641, 190344884,
        190304153, 190304154, 671386086, 670277947, 316864137, 670277946, 371244487,
        229723339, 223260246, 229723319, 229723322, 201081690, 229974152, 465650149,
        182821491, 1570422423,
        545121302, 545121304, 669165200, 670819549, 215568019, 428453457,
        464926628, 545121303, 670819550, 464926626,
        670568524, 670568525, 670584797, 671351588, 895894833, 172165395,
        174459591, 1051028772, 1051028773, 256947994, 16661485, 671690288,
        670564790, 375365719, 411008021, 172009779, 189980798, 1051019533,
        173057377, 229723336, 670032407, 670032408, 190238168,
    }]
    for edge, tags in tags_by_edge.items():
        if tags["highway"] in {"primary_link", "secondary_link", "tertiary_link"} and by_id[edge].section["ow"]:
            if tags.get("sidewalk", "") not in {"no", "none"}:
                # The Bit Pazar market crossing continues across the inner
                # sidewalk of the slip to the two boulevard carriageways.
                inside = "sidewalk" if originals[edge] == 34965563 else "curb"
                layout["road_edges"][str(edge)] = [inside, "sidewalk"]
    layout["sidewalk_curves"] = slip_sidewalk_curves(edges, relevant_nodes, layout["road_edges"])
    ways_at_node = {node: {originals[arm.edge.id] for _, arm in hits} for node, hits in relevant_nodes.items()}
    denied, allowed, withheld = restriction_rules(relations, ways_at_node, set(originals.values()), report)
    restricted_edges = set()
    for edge, tags in tags_by_edge.items():
        access = tags.get("motor_vehicle", tags.get("vehicle", tags.get("access")))
        if (tags.get("lanes:both_ways") or tags.get("oneway") in {"reversible", "alternating"}
                or (tags.get("lanes") == "1" and not by_id[edge].section["ow"])
                or access in {"no", "private"}):
            restricted_edges.add(edge)
            report.append(dict(kind="unmodeled_lane_or_access", way=originals[edge]))
    raw_pavement = unary_union([poly for edge in edges for poly in polys(footprint(edge))])
    frontage = raw_pavement.buffer(3.5)
    divider = protected_median(by_id, layout, raw_pavement, bounds)
    trim = defaultdict(lambda: [0.0, 0.0])
    control_nodes = []
    for node, hits in sorted(relevant_nodes.items()):
        center = Point(hits[0][0])
        if not bounds.covers(center):
            continue
        arms = [arm for _, arm in hits if arm.edge.id not in restricted_edges]
        if len(arms) < 2:
            continue
        if node_tags.get(node, {}).get("highway") in {"traffic_signals", "stop", "give_way"}:
            control_nodes.append((node, node_tags[node]["highway"], arms))
        setback = max(4.5, max(arm.edge.section["w"] for arm in arms) * 0.65)
        if len(arms) >= 3:
            layout["corner_zones"].append([center.x, center.y, setback * 1.4])
            for arm in arms:
                trim[arm.edge.id][int(arm.at_end)] = min(setback, arm.edge.line.length * 0.45)
        for source in arms:
            if source.arrival == -1 and source.edge.section["ow"]:
                continue
            key = node, originals[source.edge.id]
            if key in withheld:
                continue
            targets = []
            for target in arms:
                if target is source or (target.departure == -1 and target.edge.section["ow"]):
                    continue
                target_way = originals[target.edge.id]
                if target_way in denied[key] or (key in allowed and target_way not in allowed[key]):
                    continue
                incoming = -source.outward
                outgoing = target.outward
                angle = math.degrees(math.atan2(incoming[0] * outgoing[1] - incoming[1] * outgoing[0],
                                                incoming @ outgoing))
                if key[1] in PAST_SLIP and angle > 35:
                    continue
                if abs(angle) < 155:
                    targets.append((angle, target))
            straight = min(targets, default=None, key=lambda target: abs(target[0]))
            allocations = fork_allocations(source, targets)
            for angle, target in targets:
                same_way = originals[source.edge.id] == originals[target.edge.id]
                continuation = len(arms) == 2 and not lane_turns(source.edge.section, source.arrival)
                turn = "through" if continuation or same_way else turn_kind(angle)
                if not same_way and originals[target.edge.id] in ESTAKADA_SLIPS and len(targets) > 1:
                    turn = "right"
                elif not same_way and turn == "through" and target is not straight[1]:
                    turn = "right" if angle > 0 else "left"
                pairs = list(lane_pairs(source, target, turn, continuation, allocations.get(target.edge.id)))
                # Match Traffic._mapped_lane even when a shallow slip joins
                # straight ahead or the receiving road is itself a ramp.
                section = source.edge.section
                if (section["ow"] and section["lanes"] == 1 and section["cls"].endswith("_link")
                        and (key[1] in ESTAKADA_SLIPS or not target.edge.section["cls"].endswith("_link"))):
                    outer = lane_count(target.edge.section, target.departure) - 1
                    pairs = [(i, outer, indication) for i, _, indication in pairs]
                if (continuation and lane_count(source.edge.section, source.arrival)
                        != lane_count(target.edge.section, target.departure)
                        and source.edge.id not in profiles and target.edge.id not in profiles):
                    report.append(dict(kind="lane_transition_needs_review", node=node, source=source.edge.id,
                                       target=target.edge.id))
                lane_width = min(source.edge.section["w"] / source.edge.section["lanes"],
                                 target.edge.section["w"] / target.edge.section["lanes"])
                specs = [dict(id=f"{node}/{source.edge.id}/{source.arrival}/{i}/{target.edge.id}/{target.departure}/{j}",
                              node=node, **{"from": source.edge.id, "to": target.edge.id},
                              from_direction=source.arrival, to_direction=target.departure,
                              from_lane=i, to_lane=j, via=[], turn=indication, setback=setback,
                              sweep_width=max(0.5, min(2.94, lane_width - 0.2)), control="inferred")
                         for i, j, indication in pairs]
                if not specs:
                    continue
                for handle in (0.36, 0.26, 0.46):
                    candidate = [{**spec, "handle": handle} for spec in specs]
                    try:
                        paths = compile_movements(by_id, candidate)
                        fits = all(line.is_simple and bounds.covers(line) and frontage.covers(line)
                                   and line.buffer(spec["sweep_width"] / 2, cap_style="flat").intersection(divider).area < 0.01
                                   for spec, line in paths)
                    except (ValueError, GEOSException):
                        fits = False
                    if fits:
                        layout["movements"].extend(candidate)
                        break
                else:
                    report.append(dict(kind="connector_needs_review", node=node, source=source.edge.id, target=target.edge.id))
    layout["unmarked"] = [[edge, start, by_id[edge].line.length - end] for edge, (start, end) in trim.items()]
    append_crossings(layout, edges, node_tags, crossing_guides, bounds, report)
    # Bit Pazar market crossing 670810168 ends exactly on the way seam.
    # Keep its last stripe group on the approach, clear of the seam.
    for group in layout["crossings"]:
        if originals[group[-1][0]] == 172009780 and len(group) == 2 and originals[group[0][0]] == 34965563:
            for edge in edges:
                if originals[edge.id] == 670081906 and edge.nodes[-1] == 172293481 and edge.line.length >= 7:
                    group.append([edge.id, round(edge.line.length - 3.2, 3)])
                    break
    # At substantial junctions, connect the road-owned sidewalks even where OSM
    # contains no explicitly mapped crossing node or crossing footway.
    used = {way for group in layout["crossings"] for way, _ in group}
    mapped_ways = set(used)
    no_inference = {edge.id for edge in edges if originals[edge.id] in MAPPED_CROSSINGS_ONLY}
    # Keep the crossing on the approach, never between the two stop lines.
    no_inference.update(edge.id for edge in edges if originals[edge.id] == 1303178457
                        and edge.nodes[-1] == 1844645431)
    crossing_points = [frame(by_id[way].line, station)[:2]
                       for group in layout["crossings"] for way, station in group]
    holes = [Polygon(ring) for polygon in polys(raw_pavement) for ring in polygon.interiors
             if Polygon(ring).area >= 15]
    slip_islands = []
    for island in holes:
        if island.area > REFUGE_AREA:
            continue
        candidates = []
        for edge in edges:
            if (not edge.section["ow"] or edge.section["cls"] not in {"primary_link", "secondary_link", "tertiary_link"}
                    or layout["road_edges"].get(str(edge.id), (None, None))[1] != "sidewalk"):
                continue
            boundary = island.boundary.intersection(edge_band(edge, "left", 0.55).buffer(1))
            segments = [part for part in getattr(boundary, "geoms", (boundary,))
                        if part.geom_type == "LineString" and part.length >= 3]
            if segments:
                segment = max(segments, key=lambda part: part.length)
                at = edge.line.project(segment.interpolate(0.5, normalized=True))
                if 3 <= at <= edge.line.length - 3:
                    candidates.append((segment.length, edge, at))
        if not candidates:
            continue
        slip_islands.append(island)
        if any(edge.id in used and any(way == edge.id and island.distance(edge.line.interpolate(at)) <= edge.section["w"]
                                      for group in layout["crossings"] for way, at in group)
               for _, edge, _ in candidates):
            continue
        for _, edge, station in sorted(candidates, key=lambda item: -item[0]):
            if edge.id not in used and edge.id not in no_inference and bounds.buffer(-2).covers(edge.line.interpolate(station)):
                layout["crossings"].append([[edge.id, round(station, 3)]])
                used.add(edge.id)
                crossing_points.append(frame(edge.line, station)[:2])
                break
    for node, hits in sorted(relevant_nodes.items()):
        arms = [arm for _, arm in hits if arm.edge.id not in restricted_edges]
        if len(arms) < 3 or not bounds.buffer(-8).covers(Point(hits[0][0])):
            continue
        if sum(arm.edge.section["cls"].removesuffix("_link") in SIDEWALKS for arm in arms) < 2:
            continue
        for arm in arms:
            edge = arm.edge
            tags = tags_by_edge[edge.id]
            if (edge.id in used or edge.id in no_inference or edge.line.length < 16
                    or tags.get("crossing") in {"no", "unmarked"}
                    or tags.get("foot") in {"no", "private"}
                    or edge.section["cls"].removesuffix("_link") not in SIDEWALKS):
                continue
            distance = max(12, edge.section["w"] * 0.9)
            station = edge.line.length - distance if arm.at_end else distance
            point, heading, _ = frame(edge.line, station)
            junction = hits[0][0]
            def clear_crossing(other, direction):
                delta = point - other
                distance = np.linalg.norm(delta)
                opposite_sides = (point - junction) @ (other - junction) < 0
                return distance >= 8 and (distance >= 25 or opposite_sides or abs(heading @ direction) < 0.85
                                           or abs(delta @ heading) < 4)
            if (3 <= station <= edge.line.length - 3 and bounds.buffer(-2).covers(Point(point))
                    and all(clear_crossing(other, direction) for other, direction in crossing_points)):
                layout["crossings"].append([[edge.id, round(station, 3)]])
                used.add(edge.id)
                crossing_points.append((point, heading))
    # A crossing of a divided boulevard should continue across the opposing
    # carriageway and cut through the median as one pedestrian route.
    removed_groups = set()
    for group_index, group in enumerate(layout["crossings"]):
        if group_index in removed_groups:
            continue
        if len(group) != 1:
            continue
        way, station = group[0]
        partner_ids = []
        for near, far in layout["median_corridors"]:
            if way in map(abs, near):
                partner_ids.extend(map(abs, far))
            elif way in map(abs, far):
                partner_ids.extend(map(abs, near))
        edge = by_id[way]
        point, heading, _ = frame(edge.line, station)
        for partner_id in partner_ids:
            if partner_id in no_inference and partner_id not in mapped_ways:
                continue
            partner = by_id[partner_id]
            at = partner.line.project(Point(point))
            other, direction, _ = frame(partner.line, at)
            if (3 <= at <= partner.line.length - 3 and heading @ direction < -0.85
                    and np.linalg.norm(other - point) < 35
                    and bounds.buffer(-2).covers(Point(other))):
                if partner_id in used:
                    match = next((i for i, other_group in enumerate(layout["crossings"])
                                  if i != group_index and i not in removed_groups and len(other_group) == 1
                                  and other_group[0][0] == partner_id and abs(other_group[0][1] - at) <= 8), None)
                    if match is None:
                        continue
                    removed_groups.add(match)
                group.append([partner_id, round(at, 3)])
                used.add(partner_id)
                break
    layout["crossings"] = [group for i, group in enumerate(layout["crossings"]) if i not in removed_groups]
    sidewalk_bands = [edge_band(by_id[int(way)], side, 2.4)
                      for way, sides in layout["road_edges"].items()
                      for side, feature in zip(("left", "right"), sides) if feature == "sidewalk"]
    walkable = unary_union([*sidewalk_bands, *[hole for hole in holes if hole.area < 190],
                            *slip_islands]).difference(raw_pavement)
    connected = []
    for group in layout["crossings"]:
        valid = True
        for item in group:
            way, station = item
            edge = by_id[way]
            direction = 1 if station < edge.line.length / 2 else -1
            shifts = (0,) if len(group) > 1 else (0, 2, -2, 4, -4) if way in mapped_ways else (0, 3, -3, 6, -6, 9, -9, 12, 15)
            if edge.section["cls"].endswith("_link"):
                shifts = (0, 1, -1, 2, -2, 3, -3, 4, -4)
            found = None
            for shift in shifts:
                at = station + direction * shift
                if not 3 <= at <= edge.line.length - 3 or not bounds.buffer(-2).covers(edge.line.interpolate(at)):
                    continue
                try:
                    point, _, right, lo, hi = crossing_span(edge, at, raw_pavement)
                except ValueError:
                    continue
                landings = [Point(point + right * lateral) for lateral in (lo - 0.25, hi + 0.25)]
                if all(walkable.distance(landing) <= 1.5 or
                       (len(group) > 1 and divider.distance(landing) <= 2) for landing in landings):
                    found = round(at, 3)
                    break
            if found is None:
                valid = False
                break
            item[1] = found
        if valid:
            connected.append(group)
        else:
            report.append(dict(kind="crossing_without_walkable_landing", ways=[way for way, _ in group]))
    layout["crossings"] = connected
    align_paired_zebras(layout, by_id)
    stations = dict(item for group in layout["crossings"] for item in group)
    layout["pedestrian_signals"] = []
    for node, control, arms in control_nodes:
        approaches = [arm for arm in arms if arm.arrival == 1 or not arm.edge.section["ow"]]
        covered = []
        if control == "traffic_signals":
            for arm in approaches:
                edge = arm.edge
                if (edge.section["ow"] and arm.at_end and edge.id in stations
                        and 7 <= stations[edge.id] <= edge.line.length - 4
                        and edge.line.length - stations[edge.id] <= 35):
                    layout["stop_lines"].append(edge.id)
                    layout["pedestrian_signals"].append(edge.id)
                    covered.append(edge.id)
        if len(covered) != len(approaches) or not covered:
            report.append(dict(kind="control_needs_layout", node=node, control=control))
    layout["approach_arrows"] = []
    layout["yield_lines"] = []
    layout["signs"] = []
    seen = set()
    for node, hits in sorted(relevant_nodes.items()):
        arms = [arm for _, arm in hits if arm.edge.id not in restricted_edges]
        if len(arms) < 3 or not bounds.buffer(-8).covers(Point(hits[0][0])):
            continue
        for arm in arms:
            edge, direction = arm.edge, arm.arrival
            if (edge.section["ow"] and direction != 1) or edge.line.length < 12:
                continue
            key = edge.id, direction
            if key in seen:
                continue
            seen.add(key)
            crossing = stations.get(edge.id)
            setback = max(7, edge.section["w"] * 0.65)
            station = (crossing - 8 if direction == 1 else crossing + 8) if crossing is not None else (
                edge.line.length - setback - 5 if direction == 1 else setback + 5)
            if 2.5 <= station <= edge.line.length - 2.5 and edge.id not in layout["stop_lines"]:
                layout["approach_arrows"].append([edge.id, round(station, 3), direction])
            if edge.section["cls"].endswith("_link") and edge.section["ow"] and arm.at_end:
                # Through links are not slip merges. Only draw teeth where
                # another approach actually feeds the receiving roadway.
                if originals[edge.id] in PAST_SLIP or not any(
                        other.edge is not edge and (other.at_end or not other.edge.section["ow"]) for other in arms):
                    continue
                # A lane gain has no conflicting lane to yield across, e.g.
                # the two lanes of Nikola Karev plus slip 53205257.
                if len(arms) == 3 and all(other.edge.section["ow"] for other in arms):
                    exits = [other for other in arms if not other.at_end]
                    if len(exits) == 1 and exits[0].edge.section["lanes"] == sum(
                            other.edge.section["lanes"] for other in arms if other.at_end):
                        continue
                main_asphalt = unary_union([footprint(other.edge) for other in arms
                                            if not other.edge.section["cls"].endswith("_link")])
                for back in range(3, 26, 2):
                    at = edge.line.length - back
                    if at < 2 or (crossing is not None and abs(at - crossing) < 2.5):
                        continue
                    if any(main_asphalt.intersects(tooth) for tooth in yield_teeth(edge, at)):
                        continue
                    layout["yield_lines"].append([edge.id, round(at, 3)])
                    layout["signs"].append(["give_way", edge.id, round(at, 3), "right"])
                    break
                else:
                    report.append(dict(kind="yield_location_needs_layout", edge=edge.id))
        for arm in arms:
            if arm.edge.id in stations and arm.edge.section["ow"] and arm.at_end:
                layout["signs"].append(["crossing", arm.edge.id, round(max(1, stations[arm.edge.id] - 4), 3), "right"])
    for edge in edges:
        if edge.line.length >= 16:
            for side in edge.section.get("cycle_sides", ()):
                layout["signs"].append(["cycleway", edge.id, 5, side])
    return layout
