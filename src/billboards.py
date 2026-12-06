"""Textured roadside, facade and bus-shelter ads, with breakable mounts."""
from bisect import bisect_right
from dataclasses import dataclass
import math
import os
import random
import time

import numpy as np
import pyray as rl
import raylib as RL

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
LOADS_PER_DRAW = 8
POLE_FOOTPRINT = tuple((0.23 * math.cos(i * math.tau / 8), 0.23 * math.sin(i * math.tau / 8)) for i in range(8))
QUAD_UV = ((0, 1), (1, 1), (1, 0), (0, 0))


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


def _wear_texture(variant):
    """A small shared decal for water streaks, torn edges and surface scratches."""
    rng = np.random.default_rng(103 + variant)
    y, x = np.indices((64, 128), dtype=np.float32)
    edge = np.minimum.reduce((x, 127 - x, y, 63 - y))
    grit = rng.random(edge.shape)
    flakes = np.clip((2.3 + 2.0 * grit - edge) * (grit - 0.22) * 0.36, 0, 0.55)
    streak = np.zeros_like(edge)
    for _ in range(13):
        cx, width, length = rng.uniform(0, 128), rng.uniform(0.35, 1.7), rng.uniform(12, 56)
        streak += np.exp(-((x - cx) / width) ** 2) * np.maximum(0, 1 - y / length) * 0.31
    scratches = np.zeros_like(edge)
    for _ in range(10):
        cx, cy = rng.uniform(4, 115), rng.uniform(3, 62)
        length, slope = rng.uniform(3, 14), rng.uniform(-0.65, 0.65)
        scratches += ((x >= cx) & (x <= cx + length) & (abs(y - cy - (x - cx) * slope) < 0.48)) * 0.48
    light = np.maximum(flakes, scratches) > streak
    pixels = np.empty((*edge.shape, 4), dtype=np.uint8)
    pixels[..., :3] = np.where(light[..., None], (207, 183, 142), (56, 42, 31))
    pixels[..., 3] = (255 * np.clip(np.maximum.reduce((flakes, streak, scratches)) + grit * 0.035, 0, 0.65)).astype(np.uint8)
    image = rl.Image(rl.ffi.from_buffer(pixels), 128, 64, 1, rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8)
    texture = rl.load_texture_from_image(image)
    if texture.id:
        rl.gen_texture_mipmaps(texture)
        rl.set_texture_filter(texture, rl.TEXTURE_FILTER_TRILINEAR)
        rl.set_texture_wrap(texture, rl.TEXTURE_WRAP_CLAMP)
    return texture


class Billboards:
    def __init__(self, world):
        self.items = []
        self._grid = {}
        self._mounts = {}
        self._broken = set()
        self._falling = {}
        self._shown = {}
        self._step = 0
        self._tex = {}
        self._wear = {}
        self._legacy_masks = {}
        self._ad_files = sorted(
            os.path.join(AD_DIR, name) for name in os.listdir(AD_DIR) if name.lower().endswith(".png")
        ) if os.path.isdir(AD_DIR) else []
        if self._ad_files:
            self._place(world)

    def _add(self, world, x, z, ground, nx, nz, width, height, base, mount, cycles):
        panel = Panel(x, z, ground, nx, nz, width, height, base, mount, cycles, len(self.items))
        self.items.append(panel)
        self._grid.setdefault((math.floor(x / CELL), math.floor(z / CELL)), []).append(panel)
        self._mounts[(x, z)] = panel
        cg = world.cg
        world.pgrid.setdefault((math.floor(x / cg), math.floor(z / cg)), []).append(panel.collision_point())

    def _place(self, world):
        buildings = world.buildings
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

        self._retire_legacy_in_greenery(world, outside_greenery)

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
                    road_cells.add(cell)
                    self._add(world, x, z, world.th(x, z), nx, nz, width,
                              width / 2, 3.2 if cycles else 2.2, "road", cycles)
                    break
                if len(self.items) >= ROAD_LIMIT:
                    break
            if len(self.items) >= ROAD_LIMIT:
                break

        facade_candidates = list(buildings)
        rng.shuffle(facade_candidates)
        wall_cells = set()
        wall_count = 0
        frontage_roads = {}
        for e in roads:
            if e["cls"] in ("motorway", "service", "track", "living_street"):
                continue
            for a, b in zip(e["pts"], e["pts"][1:]):
                for cell in _cells(min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])):
                    frontage_roads.setdefault(cell, []).append((a, b))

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
                x, z = (ax + bx) * 0.5 + nx * 0.20, (az + bz) * 0.5 + nz * 0.20
                cell = (math.floor(x / 16), math.floor(z / 16))
                if cell in wall_cells or not open_ground(x, z) or not road_front(x, z, nx, nz):
                    continue
                wall_cells.add(cell)
                cycles = (len(self.items) & 1) == 0
                self._add(world, x, z, world.th(x, z), nx, nz, 6.0 if cycles else 4.0,
                          3.0 if cycles else 2.0, 4.2 if cycles else 3.4, "wall", cycles)
                wall_count += 1
                break
            if wall_count >= WALL_LIMIT:
                break

        for x, z, tx, tz, kerb_x, kerb_z, _ in getattr(world, "bus_stops", ()):
            length = math.hypot(tx, tz)
            if not length:
                continue
            nx, nz = -tz / length, tx / length
            if (kerb_x - x) * nx + (kerb_z - z) * nz < 0:
                nx, nz = -nx, -nz
            # The baked back wall is 0.8 m behind the shelter centre and 0.05 m thick.
            px, pz = x - nx * 0.8, z - nz * 0.8
            if (px, pz) not in self._mounts and outside_greenery(px, pz):
                # The builder samples terrain at the shelter mesh's mean, slightly behind centre.
                floor = world.th(x - nx * (1.6 / 7), z - nz * (1.6 / 7))
                self._add(world, px, pz, floor, nx, nz, 3.4, 1.7, 0.5, "stop", False)

        self._place_street_extras(world, roads, outside_buildings, outside_greenery)

    def _retire_legacy_in_greenery(self, world, outside_greenery):
        """Find complete baked furniture.billboard meshes before excluding them from saved worlds."""
        for post in getattr(world, "posts", ()):
            if len(post) < 6 or post[2] != 0.35 or post[5] != (2.6, 3.4, 6.7):
                continue
            x, z, _, lo, _ = post[:5]
            if outside_greenery(x, z):
                continue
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
                break

    def filter_legacy_mesh(self, offset, positions):
        if ranges := self._legacy_masks.get(offset):
            positions = positions.copy()
            for vertices in ranges:
                positions[vertices] = 0
        return positions

    def _place_street_extras(self, world, roads, outside_buildings, outside_greenery):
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
            self._add(world, x, z, ground, nx, nz, width, width * 0.5, 2.8 if cycles else 2.55, "road", cycles)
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
        return (self._step + panel.seed * 7) % len(self._ad_files) if panel.cycles else panel.seed * 13 % len(self._ad_files)

    def break_at(self, x, z, direction):
        panel = self._mounts.get((x, z))
        if panel is None or panel.seed in self._broken:
            return False
        side = 1 if panel.mount == "wall" or direction[0] * panel.nx + direction[1] * panel.nz >= 0 else -1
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
        for cell in _cells(min(ax, bx) - 4, min(az, bz) - 4, max(ax, bx) + 4, max(az, bz) + 4):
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

    def _get_tex(self, index):
        if index not in self._tex:
            texture = rl.load_texture(self._ad_files[index])
            if texture.id:
                rl.set_texture_filter(texture, rl.TEXTURE_FILTER_BILINEAR)
            self._tex[index] = texture
        texture = self._tex[index]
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

        def draw_faces(tex, depth, alpha):
            RL.rlSetTexture(tex.id)
            RL.rlBegin(RL.RL_QUADS)
            RL.rlColor4ub(lit, lit, lit, alpha)
            for quad in faces(width, height, depth):
                for (u, v), vertex in zip(QUAD_UV, quad):
                    RL.rlTexCoord2f(u, v)
                    RL.rlVertex3f(*vertex)
            RL.rlEnd()

        draw_faces(texture, clearance, 255)
        if weather:
            variant = panel.seed % 4
            if variant not in self._wear:
                self._wear[variant] = _wear_texture(variant)
            wear = self._wear[variant]
            if wear.id:
                draw_faces(wear, clearance + 0.006, 160 + panel.seed * 37 % 96)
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
        RL.rlSetTexture(0)

    def draw(self, rect, mcx, mcz, t_game, dark=0.0):
        if not self._ad_files:
            return
        self._step = int(t_game // CYCLE_S)
        now = time.monotonic()
        lit = int(255 - 35 * dark)
        x0, z0, x1, z1 = rect
        x0, z0 = max(x0, mcx - VIEW), max(z0, mcz - VIEW)
        x1, z1 = min(x1, mcx + VIEW), min(z1, mcz + VIEW)
        loads = 0
        for cell in _cells(x0 - 8, z0 - 8, x1 + 8, z1 + 8):
            for panel in self._grid.get(cell, ()):
                wreck = self._falling.get(panel.seed)
                if panel.seed in self._broken and wreck is None:
                    continue
                if not (x0 - 8 <= panel.x <= x1 + 8 and z0 - 8 <= panel.z <= z1 + 8):
                    continue
                distance_sq = (panel.x - mcx) ** 2 + (panel.z - mcz) ** 2
                if distance_sq > VIEW ** 2:
                    continue
                age, side, index = (now - wreck[1], wreck[2], wreck[3]) if wreck else (0.0, 1, self._ad_index(panel))
                if age >= WRECK_S:
                    continue
                if index not in self._tex:
                    if loads < LOADS_PER_DRAW:
                        loads += 1
                    else:
                        index = self._shown.get(panel.seed)
                        if index is None:
                            continue
                texture = self._get_tex(index)
                if texture is not None:
                    if not wreck:
                        self._shown[panel.seed] = index
                    self._draw_panel(panel, texture, lit, age, side, weather=distance_sq < 95 ** 2)
        for seed, (_, start, _, _) in tuple(self._falling.items()):
            if now - start >= WRECK_S:
                del self._falling[seed]
