"""Textured roadside, facade and bus-shelter ads, with breakable mounts."""
from bisect import bisect_right
from dataclasses import dataclass
import math
import os
import pickle
import queue
import random
import threading
import time

import numpy as np
import pyray as rl
import raylib as RL

import carwear
from adfrontage import FacadeGeometry
from adshelters import align_shelters
from roadwidth import half_width, has_sidewalk
from crosswalks import crosses_wall

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AD_DIR = os.path.join(ROOT, "assets", "billboards")
CYCLE_S = 15.0
WRECK_S = 10.0
ROAD_LIMIT = 5600
WALL_LIMIT = 2000
CELL = 48.0
VIEW = 180.0
GLOW_ALPHA = 235                 # night: how strongly an ad adds its own light (0..255)
SHOP_LIMIT = 800
VERTICAL_LIMIT = 50
LOADS_PER_DRAW = 8
POLE_FOOTPRINT = tuple((0.23 * math.cos(i * math.tau / 8), 0.23 * math.sin(i * math.tau / 8)) for i in range(8))
QUAD_UV = ((0, 1), (1, 1), (1, 0), (0, 0))
# Rain trails, scratches, flaking paint and rust from assets/car_wear.
WEAR_TILES = (4, 11, 14, 16, 19, 21, 22, 28, 29, 30, 31, 36, 37, 42, 45)


@dataclass(frozen=True, slots=True)
class Panel:
    x: float
    z: float
    ground: float
    nx: float
    nz: float
    width: float
    height: float
    base: float
    mount: str
    cycles: bool
    seed: int
    art_seed: int = 0

    def collision_point(self):
        radius = (0.22 if self.cycles else 0.14) if self.mount == "road" else 0.12
        lo = self.ground if self.mount == "road" else self.ground + self.base
        return (self.x, self.z, radius, lo, self.ground + self.base + self.height)


def _cells(x0, z0, x1, z1):
    for cx in range(math.floor(x0 / CELL), math.floor(x1 / CELL) + 1):
        for cz in range(math.floor(z0 / CELL), math.floor(z1 / CELL) + 1):
            yield cx, cz


def _inside(x, z, ring):
    inside = False
    ax, az = ring[-1]
    for bx, bz in ring:
        if (az > z) != (bz > z) and x < ax + (bx - ax) * (z - az) / (bz - az):
            inside = not inside
        ax, az = bx, bz
    return inside


def _vertices(cx, cy, cz, nx, nz, width, height, pitch, fall_side, face, clearance):
    """CCW quad seen from its printed side. Each side has its own left and right."""
    cs, sn = math.cos(pitch), math.sin(pitch)
    rx, rz = face * nz * width * 0.5, -face * nx * width * 0.5
    ux, uy, uz = fall_side * nx * sn * height * 0.5, cs * height * 0.5, fall_side * nz * sn * height * 0.5
    cx += face * clearance * nx * cs
    cy -= face * clearance * fall_side * sn
    cz += face * clearance * nz * cs
    return (
        (cx - rx - ux, cy - uy, cz - rz - uz),
        (cx + rx - ux, cy - uy, cz + rz - uz),
        (cx + rx + ux, cy + uy, cz + rz + uz),
        (cx - rx + ux, cy + uy, cz - rz + uz),
    )


class Billboards:
    def __init__(self, world):
        self.items = []
        self._grid = {}
        self._mounts = {}
        self._broken = set()
        self._hit_margin = 0.0
        self._falling = {}
        self._shown = {}
        self._step = 0
        self._tex = {}
        self._geom = {}
        self._tex_req = queue.Queue()
        self._tex_ready = queue.Queue()
        self._tex_pending = set()
        self._tex_worker = None
        self._legacy_masks = {}
        self._shelter_meshes = {}
        self._catalogs = {}
        self._ad_files = []
        for mount, directory in (("default", AD_DIR), ("vertical", os.path.join(AD_DIR, "vertical")),
                                 ("shop", os.path.join(ROOT, "assets", "izlozi"))):
            files = sorted(os.path.join(directory, name) for name in os.listdir(directory)
                           if name.lower().endswith(".png")) if os.path.isdir(directory) else []
            if files:
                self._catalogs[mount] = (len(self._ad_files), len(files))
                self._ad_files.extend(files)
        if "default" in self._catalogs:
            if not self._load_cache(world):
                self._legacy_removed = []
                self._shelter_moves = []
                self._place(world)
                self._save_cache(world)

    _CACHE_VER = 1

    def _cache_key(self, world):
        sig = world.manifest_sig() if hasattr(world, "manifest_sig") else None
        if not sig or not getattr(world, "path", None):
            return None
        return (self._CACHE_VER, sig, tuple(os.path.basename(p) for p in self._ad_files), tuple(sorted(self._catalogs.items())))

    def _load_cache(self, world):
        key = self._cache_key(world)
        if key is None:
            return False
        path = os.path.join(world.path, "billboards_cache.pkl")
        if not os.path.exists(path):
            return False
        try:
            with open(path, "rb") as f:
                data = pickle.load(f)
            if data.get("key") != key:
                return False
            cg = world.cg
            for pt in data["legacy_removed"]:
                cell = world.pgrid.get((math.floor(pt[0] / cg), math.floor(pt[1] / cg)))
                if cell and pt in cell:
                    cell.remove(pt)
            for old_pt, new_pt in data["shelter_moves"]:
                oc = world.pgrid.get((math.floor(old_pt[0] / cg), math.floor(old_pt[1] / cg)))
                if oc and old_pt in oc:
                    oc.remove(old_pt)
                nc = (math.floor(new_pt[0] / cg), math.floor(new_pt[1] / cg))
                world.pgrid.setdefault(nc, []).append(new_pt)
            world.bus_stops = data["bus_stops"]
            self._legacy_masks = data["legacy_masks"]
            self._shelter_meshes = data["shelter_meshes"]
            for args in data["panels"]:
                self._add(world, *args)
            return True
        except Exception:  # noqa: BLE001
            return False

    def _save_cache(self, world):
        key = self._cache_key(world)
        if key is None:
            return
        path = os.path.join(world.path, "billboards_cache.pkl")
        tmp = path + ".tmp"
        try:
            data = {
                "key": key,
                "panels": [(p.x, p.z, p.ground, p.nx, p.nz, p.width, p.height, p.base, p.mount, p.cycles, p.art_seed)
                           for p in self.items],
                "legacy_masks": self._legacy_masks,
                "legacy_removed": self._legacy_removed,
                "shelter_meshes": self._shelter_meshes,
                "shelter_moves": self._shelter_moves,
                "bus_stops": world.bus_stops,
            }
            with open(tmp, "wb") as f:
                pickle.dump(data, f, protocol=pickle.HIGHEST_PROTOCOL)
            os.replace(tmp, path)
        except OSError:
            pass

    def _add(self, world, x, z, ground, nx, nz, width, height, base, mount, cycles, art_seed=0):
        panel = Panel(x, z, ground, nx, nz, width, height, base, mount, cycles, len(self.items), art_seed)
        self.items.append(panel)
        self._hit_margin = max(self._hit_margin, width * .5)
        self._grid.setdefault((math.floor(x / CELL), math.floor(z / CELL)), []).append(panel)
        self._mounts[(x, z)] = panel
        cg = world.cg
        world.pgrid.setdefault((math.floor(x / cg), math.floor(z / cg)), []).append(panel.collision_point())

    def _place(self, world):
        buildings = world.buildings
        frontage = FacadeGeometry(world)
        blocks = {}
        for building in buildings:
            for cell in _cells(*building["bb"]):
                blocks.setdefault(cell, []).append(building)
        green = {}
        for area in world.areas:
            if area["kind"] in ("park", "wood", "grass", "scrub", "playground", "pitch", "cemetery"):
                x0, z0, x1, z1 = area["bb"]
                for cell in _cells(max(x0, -world.hx), max(z0, -world.hy), min(x1, world.hx), min(z1, world.hy)):
                    green.setdefault(cell, []).append(area)

        def outside_buildings(x, z):
            if abs(x) >= world.hx - 8 or abs(z) >= world.hy - 8:
                return False
            for b in blocks.get((math.floor(x / CELL), math.floor(z / CELL)), ()):
                a, c, e, f = b["bb"]
                if a <= x <= e and c <= z <= f and _inside(x, z, b["ring"]):
                    return False
            return True

        def outside_greenery(x, z):
            for area in green.get((math.floor(x / CELL), math.floor(z / CELL)), ()):
                a, c, e, f = area["bb"]
                if a <= x <= e and c <= z <= f and _inside(x, z, area["outer"]):
                    if not any(_inside(x, z, hole) for hole in area["holes"]):
                        return False
            return True

        def open_ground(x, z):
            return world.surface(x, z) == 0 and outside_buildings(x, z) and outside_greenery(x, z)

        # Interleave the whole road network deterministically, so reaching a cap does not fill just one district.
        roads = [e for e in world.edges if e["drive"] and not e["bridge"] and not e["tunnel"] and e["len"] >= 16]
        rng = random.Random(242)
        rng.shuffle(roads)
        road_cells = set()
        for edge in roads:
            length, pts, arc = edge["len"], edge["pts"], edge["cum"]
            samples = max(1, int(length / 15))
            for i in range(samples):
                dist = length * (i + 0.5) / samples
                seg = bisect_right(arc, dist) - 1
                ax, az = pts[seg]
                bx, bz = pts[seg + 1]
                ln = arc[seg + 1] - arc[seg]
                if ln < 0.1:
                    continue
                tx, tz = (bx - ax) / ln, (bz - az) / ln
                mx, mz = ax + tx * (dist - arc[seg]), az + tz * (dist - arc[seg])
                side = 1 if (len(self.items) & 1) == 0 else -1
                cycles = (len(self.items) & 1) == 0
                width = 6.4 if cycles else 3.6
                for s in (side, -side):
                    nx, nz = -s * tz, s * tx
                    offset = edge["w"] * 0.5 + 3.8
                    x, z = mx + nx * offset, mz + nz * offset
                    cell = (math.floor(x / 11), math.floor(z / 11))
                    if cell in road_cells:
                        continue
                    if not all(open_ground(x + tx * q, z + tz * q) for q in (0, -width / 2, width / 2)):
                        continue
                    if world.on_zebra(x, z) or any(
                        world.surface(x + dx, z + dz) != 0 or world.on_zebra(x + dx, z + dz)
                        for dx, dz in POLE_FOOTPRINT
                    ):
                        continue
                    if any((p[0] - x) ** 2 + (p[1] - z) ** 2 < (p[2] + 0.4) ** 2 for p in world.points_near(x, z, 0.8)):
                        continue
                    ground, base = world.th(x, z), 3.2 if cycles else 2.2
                    if not frontage.clear(x, z, ground + base, nx, nz, width, width / 2):
                        continue
                    road_cells.add(cell)
                    self._add(world, x, z, ground, nx, nz, width, width / 2, base, "road", cycles)
                    break
                if len(self.items) >= ROAD_LIMIT:
                    break
            if len(self.items) >= ROAD_LIMIT:
                break
        self._replace_legacy(world, frontage, outside_buildings, outside_greenery)

        facade_candidates = list(buildings)
        rng.shuffle(facade_candidates)
        wall_cells = set()
        wall_count = 0
        frontage_roads = {}
        approaches = {}
        busy = ("trunk", "primary", "secondary", "tertiary")
        for e in roads:
            if e["cls"] in ("motorway", "service", "track", "living_street"):
                continue
            for a, b in zip(e["pts"], e["pts"][1:]):
                for cell in _cells(min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])):
                    frontage_roads.setdefault(cell, []).append((a, b))
        # The short links between divided carriageways still count as junction approaches.
        for e in world.edges:
            if not e["drive"] or e["bridge"] or e["tunnel"] or e["cls"] in ("service", "track", "living_street"):
                continue
            for node, other, point in ((e["a"], e["b"], e["pts"][0]), (e["b"], e["a"], e["pts"][-1])):
                approaches.setdefault(node, (point, {}))[1][other] = e["cls"] in busy and e["w"] >= 7
        major = {}
        for (x, z), links in approaches.values():
            if len(links) >= 3 and any(links.values()):
                major.setdefault((math.floor(x / CELL), math.floor(z / CELL)), []).append((x, z))

        def distance_to_junction(x, z):
            return min(((x - px) ** 2 + (z - pz) ** 2
                        for c in _cells(x - 64, z - 64, x + 64, z + 64)
                        for px, pz in major.get(c, ())), default=math.inf)

        def road_front(x, z, nx, nz):
            candidates = []
            for cell in _cells(x - 32, z - 32, x + 32, z + 32):
                for (ax, az), (bx, bz) in frontage_roads.get(cell, ()):
                    dx, dz = bx - ax, bz - az
                    t = max(0, min(1, ((x - ax) * dx + (z - az) * dz) / (dx * dx + dz * dz or 1)))
                    rx, rz = ax + dx * t - x, az + dz * t - z
                    distance_sq = rx * rx + rz * rz
                    facing = rx * nx + rz * nz
                    if distance_sq <= 32 ** 2 and facing > 2 and facing * facing >= 0.48 * distance_sq:
                        candidates.append((distance_sq, rx, rz))
            return any(not crosses_wall(world, x, z, x + rx, z + rz) and
                       all(outside_greenery(x + rx * t, z + rz * t) for t in (0.25, 0.5, 0.75))
                       for _, rx, rz in sorted(candidates))

        if "vertical" in self._catalogs:
            def junction_priority(building):
                if building["h"] < 10:
                    return math.inf
                x0, z0, x1, z1 = building["bb"]
                distance = distance_to_junction((x0 + x1) * .5, (z0 + z1) * .5)
                return distance if distance <= 64 ** 2 else math.inf

            facade_candidates.sort(key=junction_priority)

        shop_count = tall_count = 0
        for building in facade_candidates:
            ring = building["ring"]
            if len(ring) < 3 or building["h"] < 7.5:
                continue
            edges = tuple(zip(ring, ring[1:] + ring[:1]))
            winding = 1 if sum(ax * bz - bx * az for (ax, az), (bx, bz) in edges) > 0 else -1
            for (ax, az), (bx, bz) in sorted(edges, key=lambda e: -math.hypot(e[1][0] - e[0][0], e[1][1] - e[0][1])):
                dx, dz = bx - ax, bz - az
                length = math.hypot(dx, dz)
                if length < 7.5:
                    break
                nx, nz = winding * dz / length, -winding * dx / length
                mx, mz = (ax + bx) * 0.5, (az + bz) * 0.5
                x, z = mx + nx * 0.20, mz + nz * 0.20
                cell = (math.floor(x / 16), math.floor(z / 16))
                if cell in wall_cells or not open_ground(x, z) or not road_front(x, z, nx, nz):
                    continue
                ground = world.th(x, z)
                cycles = (len(self.items) & 1) == 0
                mount, width, height, base = "wall", (6.0 if cycles else 4.0), (3.0 if cycles else 2.0), (4.2 if cycles else 3.4)
                tall_height = building["h"] - 3.65
                tall_width = max(length * .25, min(length * .34, tall_height * .5))
                if ("vertical" in self._catalogs and tall_count < VERTICAL_LIMIT and tall_height >= 6.35 and
                        1.4 <= tall_height / tall_width <= 3.0 and distance_to_junction(x, z) <= 64 ** 2):
                    mount, width, height, base = "vertical", tall_width, tall_height, 3.45
                standoff = frontage.standoff(mx, mz, ground + base, nx, nz, width, height)
                if mount == "vertical" and (standoff is None or not open_ground(mx + nx * standoff, mz + nz * standoff)):
                    mount, width, height, base = "wall", 4.0, 2.0, 3.4
                    standoff = frontage.standoff(mx, mz, ground + base, nx, nz, width, height)
                if standoff is None or not open_ground(mx + nx * standoff, mz + nz * standoff):
                    continue
                wall_cells.add(cell)
                self._add(world, mx + nx * standoff, mz + nz * standoff, ground, nx, nz,
                          width, height, base, mount, cycles, tall_count)
                tall_count += mount == "vertical"
                wall_count += 1
                if "shop" in self._catalogs and shop_count < SHOP_LIMIT:
                    # The storefront stays below the upper display. Offset along the wall to keep both mounts addressable.
                    sx, sz = mx + nz * .42, mz - nx * .42
                    shop_depth = frontage.standoff(sx, sz, ground + 1.95, nx, nz, 2.4, 1.2)
                    if shop_depth is not None and open_ground(sx + nx * shop_depth, sz + nz * shop_depth):
                        self._add(world, sx + nx * shop_depth, sz + nz * shop_depth, ground,
                                  nx, nz, 2.4, 1.2, 1.95, "shop", False, shop_count)
                        shop_count += 1
                break
            if wall_count >= WALL_LIMIT:
                break

        shelters, self._shelter_meshes = align_shelters(world, outside_buildings, self._shelter_moves)
        for x, z, _, _, _, _, _, nx, nz, floor in shelters:
            # The baked back wall is 0.8 m behind the shelter centre and 0.05 m thick.
            px, pz = x - nx * 0.8, z - nz * 0.8
            if (px, pz) not in self._mounts and outside_greenery(px, pz):
                self._add(world, px, pz, floor, nx, nz, 3.4, 1.7, 0.5, "stop", False)

        self._place_street_extras(world, roads, frontage, outside_buildings, outside_greenery)

    def _replace_legacy(self, world, frontage, outside_buildings, outside_greenery):
        """Replace complete baked colour-block signs with the runtime ads."""
        shifts = ((0., 0.), (0., .6), (0., -.6), (.9, 0.), (-.9, 0.), (0., 1.4), (0., -1.4),
                  (1.8, 0.), (-1.8, 0.), (0., 2.4), (0., -2.4), (0., 3.5), (0., -3.5))
        for post in getattr(world, "posts", ()):
            if len(post) < 6 or post[2] != 0.35 or post[5] != (2.6, 3.4, 6.7):
                continue
            x, z, _, lo, _ = post[:5]
            key = (math.floor(x / world.chunk), math.floor(z / world.chunk))
            entry = world.chunks.get(key, {}).get("m", {}).get(3)
            if entry is None:
                continue
            offset, count = entry
            pos, _, _ = world.mesh_arrays(offset, count)
            first = pos[::3]
            starts = 3 * np.flatnonzero((abs(first[:, 0] - (x - 0.175)) < 0.003) &
                                        (abs(first[:, 2] - (z - 0.175)) < 0.003) &
                                        (abs(first[:, 1] - (lo + 1)) < 0.004))
            for start in starts:
                # The object emits 30 pole vertices followed by the frame, both faces and three hoods.
                end = start + 342
                mesh = pos[start:end]
                if len(mesh) != 342 or not np.all(np.hypot(mesh[:, 0] - x, mesh[:, 2] - z) < 2.19):
                    continue
                high = mesh.max(axis=0)
                pole = mesh[:30].max(axis=0)
                if not (np.allclose(pole, (x + 0.175, lo + 5.6, z + 0.175), rtol=0, atol=0.004)
                        and abs(high[1] - (lo + 8.02)) < 0.006 and abs(mesh[:, 1].min() - (lo + 1)) < 0.006):
                    continue
                self._legacy_masks.setdefault(offset, []).append(slice(start, end))
                cell = world.pgrid.get((math.floor(x / world.cg), math.floor(z / world.cg)))
                if cell and post[:5] in cell:
                    cell.remove(post[:5])
                    self._legacy_removed.append(post[:5])
                if outside_greenery(x, z):
                    rail = mesh[31] - mesh[30]
                    length = math.hypot(rail[0], rail[2])
                    nx, nz = -float(rail[2]) / length, float(rail[0]) / length
                    for along, across in shifts:
                        px, pz = x + nz * along + nx * across, z - nx * along + nz * across
                        if not outside_buildings(px, pz) or not outside_greenery(px, pz):
                            continue
                        if any(world.surface(px + dx, pz + dz) in (1, 2) or world._asphalt(px + dx, pz + dz)
                               or world.on_zebra(px + dx, pz + dz) or world.crossings.core(px + dx, pz + dz)
                               for dx, dz in ((0., 0.), *POLE_FOOTPRINT)):
                            continue
                        if any((p[0] - px) ** 2 + (p[1] - pz) ** 2 < (p[2] + .22) ** 2
                               for p in world.points_near(px, pz, .9)):
                            continue
                        ground = world.th(px, pz) if along or across else lo + 1
                        if frontage.clear(px, pz, ground + 4.6, nx, nz, 4.0, 2.0):
                            self._add(world, px, pz, ground, nx, nz, 4.0, 2.0, 4.6, "road", False)
                            break
                break

    def filter_furniture_mesh(self, offset, positions):
        ranges = self._legacy_masks.get(offset, ())
        replacements = self._shelter_meshes.get(offset, ())
        if ranges or replacements:
            positions = positions.copy()
            for vertices in ranges:
                positions[vertices] = 0
            for vertices, mesh in replacements:
                positions[vertices] = mesh
        return positions

    def _place_street_extras(self, world, roads, frontage, outside_buildings, outside_greenery):
        """Fill verified gaps in the street furniture after the original mounts are registered."""
        def clear(x, z, median):
            surface = world.surface(x, z)
            if surface in (1, 2) or (not median and surface != 0) or world.crossings.core(x, z) or world.on_zebra(x, z):
                return False
            height = world._road_surface_height(x, z) if world.road_surface_tiles else None
            if height and height <= 10:
                return False
            raised = height > 10 if height is not None else world.kerb(x, z)
            return raised if median else not raised

        def place(x, z, nx, nz, width, cycles=False, median=False):
            if not outside_buildings(x, z) or not outside_greenery(x, z) or not clear(x, z, median):
                return False
            for cell in _cells(x - 7, z - 7, x + 7, z + 7):
                if any((p.x - x) ** 2 + (p.z - z) ** 2 < 7 ** 2 for p in self._grid.get(cell, ())):
                    return False
            # Test a continuous shoulder strip conservatively, including the frame and the pole's clearance.
            span = width * 0.5 + 0.18
            steps = math.ceil(2 * span / 0.45)
            for i in range(steps + 1):
                along = -span + 2 * span * i / steps
                for across in (-0.42, 0, 0.42):
                    px, pz = x + nz * along + nx * across, z - nx * along + nz * across
                    if not outside_buildings(px, pz) or not outside_greenery(px, pz) or not clear(px, pz, median):
                        return False
            if any(world.on_zebra(x + dx * 6, z + dz * 6) for dx, dz in POLE_FOOTPRINT):
                return False
            if any((p[0] - x) ** 2 + (p[1] - z) ** 2 < (p[2] + 1.1) ** 2 for p in world.points_near(x, z, 2)):
                return False
            ground = world.ground_y(x, z) if median else world.th(x, z)
            base = 2.8 if cycles else 2.55
            if not frontage.clear(x, z, ground + base, nx, nz, width, width / 2):
                return False
            self._add(world, x, z, ground, nx, nz, width, width / 2, base, "road", cycles)
            return True

        def shoulder(edge, station, width, cycles=False):
            x, z, tx, tz = world.edge_point(edge, station)
            for side in (-1, 1):
                if not has_sidewalk(edge, side):
                    continue
                nx, nz = -side * tz, side * tx
                kerb = half_width(edge, station) + edge.get("sw", world.KERB_W)
                for setback in (0.8, 1.7, 2.8):
                    offset = kerb + setback
                    if place(x + nx * offset, z + nz * offset, nx, nz, width, cycles):
                        return True
            return False

        # A stop gets one extra freestanding board alongside the shelter, behind the pedestrian approach.
        for panel in tuple(p for p in self.items if p.mount == "stop"):
            nx, nz = panel.nx, panel.nz
            for back in (1.5, 2.5, 3.5):
                if any(place(panel.x + nz * along - nx * back, panel.z - nx * along - nz * back,
                             nx, nz, 3.2) for along in (7.5, -7.5, 9.5, -9.5)):
                    break

        # Prefer actual junctions over two-edge graph nodes that only divide a road.
        neighbours = {}
        for e in world.edges:
            if e["drive"] and not e["bridge"] and not e["tunnel"]:
                neighbours.setdefault(e["a"], set()).add(e["b"])
                neighbours.setdefault(e["b"], set()).add(e["a"])
        filled = set()
        for e in roads:
            for node, start in ((e["a"], True), (e["b"], False)):
                if node in filled or len(neighbours[node]) < 3:
                    continue
                for distance in (13, 19, 25):
                    if distance >= e["len"] - 6:
                        break
                    station = distance if start else e["len"] - distance
                    cycles = len(filled) % 3 == 0
                    if shoulder(e, station, 4.4 if cycles else 3.2, cycles):
                        filled.add(node)
                        break
            if len(filled) >= 800:
                break

        # Use the middle of dividers between one-way carriageways, with asphalt on both sides.
        medians = 0
        for e in roads:
            if not e["ow"] or e["w"] < 6 or e["cls"] not in ("trunk", "primary", "secondary", "tertiary"):
                continue
            for station in range(17, int(e["len"]) - 14, 28):
                x, z, tx, tz = world.edge_point(e, station)
                # With right-hand traffic the divider is to the left of the mapped direction.
                nx, nz = tz, -tx
                kerb = half_width(e, station)
                for gap in (0.9, 1.5, 2.3, 3.2):
                    px, pz = x + nx * (kerb + gap), z + nz * (kerb + gap)
                    if not world.kerb(px, pz) or not all(
                        any(world._asphalt(px + nx * s * d, pz + nz * s * d) for d in (2, 3.5, 5, 7))
                        for s in (-1, 1)
                    ):
                        continue
                    if place(px, pz, nx, nz, 3.2, median=True):
                        medians += 1
                        break
                if medians >= 240:
                    break
            if medians >= 240:
                break

        placed = 0
        for e in roads:
            if e["len"] >= 32 and shoulder(e, e["len"] * 0.5, 3.2):
                placed += 1
                if placed >= 600:
                    break

    def _ad_index(self, panel):
        offset, count = self._catalogs.get(panel.mount, self._catalogs["default"])
        if panel.mount in ("vertical", "shop"):
            return offset + (panel.art_seed + (self._step if panel.cycles else 0)) % count
        return offset + ((self._step + panel.seed * 7) if panel.cycles else panel.seed * 13) % count

    def break_at(self, x, z, direction):
        panel = self._mounts.get((x, z))
        if panel is None or panel.seed in self._broken:
            return False
        side = 1 if panel.mount in ("wall", "vertical", "shop") or direction[0] * panel.nx + direction[1] * panel.nz >= 0 else -1
        self._broken.add(panel.seed)
        index = self._shown.pop(panel.seed, self._ad_index(panel))
        self._falling[panel.seed] = (panel, time.monotonic(), side, index)
        return True

    def finish_fall(self, x, z):
        panel = self._mounts.get((x, z))
        if panel is not None:
            self._falling.pop(panel.seed, None)

    def projectile_hit(self, ax, az, bx, bz, y):
        """Return the closest crossed panel or pole in one projectile step."""
        dx, dz = bx - ax, bz - az
        length_squared = dx * dx + dz * dz
        if length_squared < 1e-12:
            return None
        best = 2.0
        point = None
        margin = self._hit_margin
        for cell in _cells(min(ax, bx) - margin, min(az, bz) - margin, max(ax, bx) + margin, max(az, bz) + margin):
            for panel in self._grid.get(cell, ()):
                if panel.seed in self._broken:
                    continue
                height = y - panel.ground
                if height > panel.base + panel.height or height < 0:
                    continue
                ox, oz = panel.x - ax, panel.z - az
                if height >= panel.base:
                    dot = dx * panel.nx + dz * panel.nz
                    if abs(dot) < 1e-7:
                        continue
                    t = (ox * panel.nx + oz * panel.nz) / dot
                    along = (dx * t - ox) * panel.nz - (dz * t - oz) * panel.nx
                    if abs(along) > panel.width / 2:
                        continue
                elif panel.mount == "road":
                    t = max(0.0, min(1.0, (ox * dx + oz * dz) / length_squared))
                    if (dx * t - ox) ** 2 + (dz * t - oz) ** 2 > panel.collision_point()[2] ** 2:
                        continue
                else:
                    continue
                if 0 <= t <= 1 and t < best:
                    best, point = t, panel.collision_point()
        return (best, point) if point is not None else None

    def _ensure_tex_worker(self):
        if self._tex_worker is not None:
            return
        files = self._ad_files
        req_q = self._tex_req
        ready_q = self._tex_ready

        def _run():
            while True:
                idx = req_q.get()
                if idx is None:
                    return
                try:
                    img = rl.load_image(files[idx])
                except Exception:
                    img = None
                ready_q.put((idx, img))

        t = threading.Thread(target=_run, name="billboard-tex", daemon=True)
        t.start()
        self._tex_worker = t

    def _drain_tex_uploads(self, budget=1):
        uploaded = 0
        while uploaded < budget:
            try:
                idx, img = self._tex_ready.get_nowait()
            except queue.Empty:
                break
            self._tex_pending.discard(idx)
            if img is not None and img.data != rl.ffi.NULL:
                texture = rl.load_texture_from_image(img)
                rl.unload_image(img)
                if texture.id:
                    rl.set_texture_filter(texture, rl.TEXTURE_FILTER_BILINEAR)
                self._tex[idx] = texture
                uploaded += 1
            else:
                self._tex[idx] = None

    def _request_tex(self, index):
        tex = self._tex.get(index)
        if tex is not None:
            return tex if tex.id else None
        if index in self._tex:
            return None
        if index not in self._tex_pending:
            self._ensure_tex_worker()
            self._tex_pending.add(index)
            self._tex_req.put(index)
        return None

    def _static_geom(self, panel):
        g = self._geom.get(panel.seed)
        if g is not None:
            return g
        x, y, z = panel.x, panel.ground, panel.z
        nx, nz, width, height = panel.nx, panel.nz, panel.width, panel.height
        center_h = panel.base + height * 0.5
        oxidation = panel.seed * 13 % 21
        pole = None
        if panel.mount == "road":
            radius = 0.22 if panel.cycles else 0.14
            pole = (
                rl.Vector3(x, y, z),
                rl.Vector3(x, y + panel.base, z),
                radius,
                radius - 0.02,
                rl.Color(61 + oxidation, 60, 62 - oxidation // 2, 255),
            )
        cy = y + center_h
        clearance = 0.13 if panel.mount == "stop" else 0.045
        ad_quads = (
            _vertices(x, cy, z, nx, nz, width, height, 0.0, 1, 1, clearance),
            _vertices(x, cy, z, nx, nz, width, height, 0.0, 1, -1, clearance),
        )
        rim = 0.06 if panel.mount == "stop" else 0.10
        inside = (
            _vertices(x, cy, z, nx, nz, width - 0.035, height - 0.035, 0.0, 1, 1, clearance + 0.019),
            _vertices(x, cy, z, nx, nz, width - 0.035, height - 0.035, 0.0, 1, -1, clearance + 0.019),
        )
        outside = (
            _vertices(x, cy, z, nx, nz, width + 2 * rim, height + 2 * rim, 0.0, 1, 1, clearance + 0.019),
            _vertices(x, cy, z, nx, nz, width + 2 * rim, height + 2 * rim, 0.0, 1, -1, clearance + 0.019),
        )
        # Pre-unrolled frame quads: (r, g, b, v0, v1, v2, v3) where r<0 means fixed dark side colour (43,42,43)
        frame_quads = []
        top_rgb = (64 + oxidation, 56, 49)
        side_rgb = (66, 70, 73)
        for inner, outer in zip(inside, outside):
            for i, j in ((0, 1), (1, 2), (2, 3), (3, 0)):
                rgb = top_rgb if i == 0 else side_rgb
                frame_quads.append((rgb[0], rgb[1], rgb[2], outer[i], outer[j], inner[j], inner[i]))
        front, back = outside
        mirrored = (1, 0, 3, 2)
        for i, j in ((0, 1), (1, 2), (2, 3), (3, 0)):
            frame_quads.append((-1, 0, 0, front[j], front[i], back[mirrored[i]], back[mirrored[j]]))
        wear_quads = (
            _vertices(x, cy, z, nx, nz, width + 2 * rim, height + 2 * rim, 0.0, 1, 1, clearance + 0.025),
            _vertices(x, cy, z, nx, nz, width + 2 * rim, height + 2 * rim, 0.0, 1, -1, clearance + 0.025),
        )
        row, col = divmod(WEAR_TILES[panel.seed % len(WEAR_TILES)], carwear.GRID)
        wear_uv = tuple(((col + 0.06 + u * 0.88) / carwear.GRID, (row + 0.06 + v * 0.88) / carwear.GRID)
                        for u, v in QUAD_UV)
        wear_alpha = 115 + panel.seed * 37 % 61
        rad = math.hypot(width * 0.5, height * 0.5) + 0.5
        if pole is not None:
            rad = max(rad, center_h + radius)
        g = (cy, rad, ad_quads, tuple(frame_quads), wear_quads, wear_uv, wear_alpha, pole)
        self._geom[panel.seed] = g
        return g

    def _get_tex(self, index):
        tex = self._tex.get(index)
        if tex is not None:
            return tex if tex.id else None
        if index in self._tex:
            return None
        texture = rl.load_texture(self._ad_files[index])
        if texture.id:
            rl.set_texture_filter(texture, rl.TEXTURE_FILTER_BILINEAR)
        self._tex[index] = texture
        return texture if texture.id else None

    def _draw_panel(self, panel, texture, lit, age=0.0, side=1, weather=True):
        x, y, z = panel.x, panel.ground, panel.z
        nx, nz, width, height = panel.nx, panel.nz, panel.width, panel.height
        center_h = panel.base + height / 2
        progress = min(1.0, age / 0.85)
        pitch = math.pi / 2 * progress ** 2
        oxidation = panel.seed * 13 % 21
        if panel.mount == "road":
            radius = 0.22 if panel.cycles else 0.14
            lean = side * math.sin(pitch)
            lift = 0.12 * progress
            rl.draw_cylinder_ex(rl.Vector3(x, y + lift, z),
                                rl.Vector3(x + nx * panel.base * lean, y + lift + panel.base * math.cos(pitch),
                                           z + nz * panel.base * lean),
                                radius, radius - 0.02, 6, rl.Color(61 + oxidation, 60, 62 - oxidation // 2, 255))
            x, y, z = x + nx * center_h * lean, y + lift + center_h * math.cos(pitch), z + nz * center_h * lean
        else:
            shift = side * progress * (0.9 if panel.mount == "wall" else 0.55)
            x, y, z = x + nx * shift, y + max(0.12, center_h * (1 - progress ** 2)), z + nz * shift
        clearance = 0.13 if panel.mount == "stop" and not age else 0.045
        def faces(w, h, depth):
            return [_vertices(x, y, z, nx, nz, w, h, pitch, side, face, depth) for face in (1, -1)]

        def draw_faces(tex, quads, alpha, uv=QUAD_UV):
            RL.rlSetTexture(tex.id)
            RL.rlBegin(RL.RL_QUADS)
            RL.rlColor4ub(lit, lit, lit, alpha)
            for quad in quads:
                for (u, v), vertex in zip(uv, quad):
                    RL.rlTexCoord2f(u, v)
                    RL.rlVertex3f(*vertex)
            RL.rlEnd()

        draw_faces(texture, faces(width, height, clearance), 255)
        RL.rlSetTexture(RL.rlGetTextureIdDefault())
        rim = 0.06 if panel.mount == "stop" else 0.10
        inside = faces(width - 0.035, height - 0.035, clearance + 0.019)
        outside = faces(width + 2 * rim, height + 2 * rim, clearance + 0.019)
        RL.rlBegin(RL.RL_QUADS)
        RL.rlTexCoord2f(0.5, 0.5)
        for inner, outer in zip(inside, outside):
            for i, j in ((0, 1), (1, 2), (2, 3), (3, 0)):
                red, green, blue = (64 + oxidation, 56, 49) if i == 0 else (66, 70, 73)
                RL.rlColor4ub(red * lit // 255, green * lit // 255, blue * lit // 255, 255)
                for vertex in (outer[i], outer[j], inner[j], inner[i]):
                    RL.rlVertex3f(*vertex)
        RL.rlColor4ub(43, 42, 43, 255)
        front, back = outside
        mirrored = (1, 0, 3, 2)
        for i, j in ((0, 1), (1, 2), (2, 3), (3, 0)):
            for vertex in (front[j], front[i], back[mirrored[i]], back[mirrored[j]]):
                RL.rlVertex3f(*vertex)
        RL.rlEnd()
        if weather and (wear := carwear.atlas()) is not None:
            row, col = divmod(WEAR_TILES[panel.seed % len(WEAR_TILES)], carwear.GRID)
            # Keep sampling inside the chosen tile at grazing angles and distant mip levels.
            uv = tuple(((col + 0.06 + u * 0.88) / carwear.GRID, (row + 0.06 + v * 0.88) / carwear.GRID)
                       for u, v in QUAD_UV)
            draw_faces(wear, faces(width + 2 * rim, height + 2 * rim, clearance + 0.025),
                       115 + panel.seed * 37 % 61, uv)
        RL.rlSetTexture(0)

    def draw(self, rect, mcx, mcz, t_game, dark=0.0, frustum=None):
        if not self._ad_files:
            return
        self._drain_tex_uploads(1)
        self._step = int(t_game // CYCLE_S)
        now = time.monotonic()
        lit = int(255 - 35 * dark)
        x0, z0, x1, z1 = rect
        x0, z0 = max(x0, mcx - VIEW), max(z0, mcz - VIEW)
        x1, z1 = min(x1, mcx + VIEW), min(z1, mcz + VIEW)
        x0p, z0p, x1p, z1p = x0 - 8.0, z0 - 8.0, x1 + 8.0, z1 + 8.0
        view2 = VIEW * VIEW
        wear2 = 95.0 * 95.0
        if frustum is not None:
            fpx, fpy, fpz = frustum.p
            ffx, ffy, ffz = frustum.f
            frx, _, frz = frustum.r
            fux, fuy, fuz = frustum.u
            fth, ftv, fkh, fkv, ffar = frustum.th, frustum.tv, frustum.kh, frustum.kv, frustum.far
        grid = self._grid
        broken = self._broken
        falling = self._falling
        shown = self._shown
        ad_batches = {}
        static_frames = []
        static_wear = []
        static_poles = []
        falling_draws = []
        for cell in _cells(x0p, z0p, x1p, z1p):
            panels = grid.get(cell)
            if not panels:
                continue
            for panel in panels:
                seed = panel.seed
                wreck = falling.get(seed)
                if seed in broken and wreck is None:
                    continue
                px, pz = panel.x, panel.z
                if not (x0p <= px <= x1p and z0p <= pz <= z1p):
                    continue
                dxm, dzm = px - mcx, pz - mcz
                distance_sq = dxm * dxm + dzm * dzm
                if distance_sq > view2:
                    continue
                if wreck is not None:
                    age, side, index = now - wreck[1], wreck[2], wreck[3]
                    if age >= WRECK_S:
                        continue
                    texture = self._request_tex(index)
                    if texture is None:
                        prev_idx = shown.get(seed)
                        texture = self._request_tex(prev_idx) if prev_idx is not None else None
                    if texture is not None:
                        falling_draws.append((panel, texture, age, side, distance_sq < wear2))
                    continue
                g = self._static_geom(panel)
                if frustum is not None:
                    cy, rad = g[0], g[1]
                    dx, dy, dz = px - fpx, cy - fpy, pz - fpz
                    zc = dx * ffx + dy * ffy + dz * ffz
                    if zc < -rad or zc > ffar + rad:
                        continue
                    if abs(dx * frx + dz * frz) - zc * fth > fkh * rad:
                        continue
                    if abs(dx * fux + dy * fuy + dz * fuz) - zc * ftv > fkv * rad:
                        continue
                # The support is solid even while the first ad is waiting for upload.
                static_frames.append(g[3])
                if g[7] is not None:
                    static_poles.append(g[7])
                index = self._ad_index(panel)
                texture = self._request_tex(index)
                if texture is None:
                    prev_idx = shown.get(seed)
                    if prev_idx is None:
                        continue
                    texture = self._request_tex(prev_idx)
                    if texture is None:
                        continue
                else:
                    shown[seed] = index
                tid = texture.id
                batch = ad_batches.get(tid)
                if batch is None:
                    ad_batches[tid] = [g[2]]
                else:
                    batch.append(g[2])
                if distance_sq < wear2:
                    static_wear.append((g[4], g[5], g[6]))

        rlSetTexture = RL.rlSetTexture
        rlBegin = RL.rlBegin
        rlEnd = RL.rlEnd
        rlColor4ub = RL.rlColor4ub
        rlTexCoord2f = RL.rlTexCoord2f
        rlVertex3f = RL.rlVertex3f
        RL_QUADS = RL.RL_QUADS

        # 1. Batched ad faces grouped by texture id
        from frame_native import bind_graphics
        drv = bind_graphics(RL) if getattr(RL, "__name__", "") == "raylib" else None
        if ad_batches:
            u0, v0 = QUAD_UV[0]
            u1, v1 = QUAD_UV[1]
            u2, v2 = QUAD_UV[2]
            u3, v3 = QUAD_UV[3]
            if drv and hasattr(drv, "billboard_ads"):
                for tid, quad_pairs in ad_batches.items():
                    rlSetTexture(tid)
                    rlBegin(RL_QUADS)
                    rlColor4ub(lit, lit, lit, 255)
                    drv.billboard_ads(quad_pairs, u0, v0, u1, v1, u2, v2, u3, v3)
                    rlEnd()
            else:
                for tid, quad_pairs in ad_batches.items():
                    rlSetTexture(tid)
                    rlBegin(RL_QUADS)
                    rlColor4ub(lit, lit, lit, 255)
                    for q0, q1 in quad_pairs:
                        for q in (q0, q1):
                            p0, p1, p2, p3 = q
                            rlTexCoord2f(u0, v0); rlVertex3f(p0[0], p0[1], p0[2])
                            rlTexCoord2f(u1, v1); rlVertex3f(p1[0], p1[1], p1[2])
                            rlTexCoord2f(u2, v2); rlVertex3f(p2[0], p2[1], p2[2])
                            rlTexCoord2f(u3, v3); rlVertex3f(p3[0], p3[1], p3[2])
                    rlEnd()

        # 1b. At night the ads glow: the same faces again, added on top (the night tint is multiplied over the frame afterwards, so a lit ad survives it)
        if ad_batches and dark > 0.12:
            RL.rlDrawRenderBatchActive()
            rl.begin_blend_mode(rl.BLEND_ADDITIVE)
            glow_a = int(min(1.0, dark * 1.1) * GLOW_ALPHA)
            if drv and hasattr(drv, "billboard_ads"):
                for tid, quad_pairs in ad_batches.items():
                    rlSetTexture(tid)
                    rlBegin(RL_QUADS)
                    rlColor4ub(255, 255, 255, glow_a)
                    drv.billboard_ads(quad_pairs, u0, v0, u1, v1, u2, v2, u3, v3)
                    rlEnd()
            else:
                for tid, quad_pairs in ad_batches.items():
                    rlSetTexture(tid)
                    rlBegin(RL_QUADS)
                    rlColor4ub(255, 255, 255, glow_a)
                    for q0, q1 in quad_pairs:
                        for q in (q0, q1):
                            p0, p1, p2, p3 = q
                            rlTexCoord2f(u0, v0); rlVertex3f(p0[0], p0[1], p0[2])
                            rlTexCoord2f(u1, v1); rlVertex3f(p1[0], p1[1], p1[2])
                            rlTexCoord2f(u2, v2); rlVertex3f(p2[0], p2[1], p2[2])
                            rlTexCoord2f(u3, v3); rlVertex3f(p3[0], p3[1], p3[2])
                    rlEnd()
            rlSetTexture(0)
            RL.rlDrawRenderBatchActive()
            rl.end_blend_mode()

        # 2. Single batched draw for all panel frames & edges
        if static_frames:
            rlSetTexture(RL.rlGetTextureIdDefault())
            rlBegin(RL_QUADS)
            rlTexCoord2f(0.5, 0.5)
            if drv and hasattr(drv, "billboard_frames"):
                drv.billboard_frames(static_frames, lit)
            else:
                for fquads in static_frames:
                    for r, g_, b, p0, p1, p2, p3 in fquads:
                        if r < 0:
                            rlColor4ub(43, 42, 43, 255)
                        else:
                            rlColor4ub(r * lit // 255, g_ * lit // 255, b * lit // 255, 255)
                        rlVertex3f(p0[0], p0[1], p0[2])
                        rlVertex3f(p1[0], p1[1], p1[2])
                        rlVertex3f(p2[0], p2[1], p2[2])
                        rlVertex3f(p3[0], p3[1], p3[2])
            rlEnd()

        # 3. Single batched draw for close wear overlays
        if static_wear and (wear := carwear.atlas()) is not None:
            rlSetTexture(wear.id)
            rlBegin(RL_QUADS)
            if drv and hasattr(drv, "billboard_wear"):
                drv.billboard_wear(static_wear, lit)
            else:
                for (q0, q1), uv, alpha in static_wear:
                    rlColor4ub(lit, lit, lit, alpha)
                    (u0, v0), (u1, v1), (u2, v2), (u3, v3) = uv
                    for q in (q0, q1):
                        p0, p1, p2, p3 = q
                        rlTexCoord2f(u0, v0); rlVertex3f(p0[0], p0[1], p0[2])
                        rlTexCoord2f(u1, v1); rlVertex3f(p1[0], p1[1], p1[2])
                        rlTexCoord2f(u2, v2); rlVertex3f(p2[0], p2[1], p2[2])
                        rlTexCoord2f(u3, v3); rlVertex3f(p3[0], p3[1], p3[2])
            rlEnd()

        rlSetTexture(0)

        # 4. Poles & rare falling panels
        for p0, p1, r0, r1, col in static_poles:
            rl.draw_cylinder_ex(p0, p1, r0, r1, 6, col)
        for panel, texture, age, side, do_wear in falling_draws:
            self._draw_panel(panel, texture, lit, age, side, weather=do_wear)

        if falling:
            for seed, (_, start, _, _) in tuple(falling.items()):
                if now - start >= WRECK_S:
                    del falling[seed]
