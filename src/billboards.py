"""Textured roadside, facade and bus-shelter ads, with breakable mounts."""
from bisect import bisect_right
from dataclasses import dataclass
import math
import os
import random
import time

import pyray as rl
import raylib as RL

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AD_DIR = os.path.join(ROOT, "assets", "billboards")
CYCLE_S = 5.0
WRECK_S = 10.0
ROAD_LIMIT = 5600
WALL_LIMIT = 2000
CELL = 48.0
VIEW = 180.0
LOADS_PER_DRAW = 8
POLE_FOOTPRINT = tuple((0.23 * math.cos(i * math.tau / 8), 0.23 * math.sin(i * math.tau / 8)) for i in range(8))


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

        def open_ground(x, z):
            if abs(x) >= world.hx - 8 or abs(z) >= world.hy - 8 or world.surface(x, z) != 0:
                return False
            for b in blocks.get((math.floor(x / CELL), math.floor(z / CELL)), ()):
                a, c, e, f = b["bb"]
                if a <= x <= e and c <= z <= f and _inside(x, z, b["ring"]):
                    return False
            return True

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
        for building in facade_candidates:
            ring = building["ring"]
            if len(ring) < 3 or building["h"] < 7.5:
                continue
            edges = tuple(zip(ring, ring[1:] + ring[:1]))
            winding = 1 if sum(ax * bz - bx * az for (ax, az), (bx, bz) in edges) > 0 else -1
            # A long wall gives the panel room. Reject abutting buildings and carriageways.
            (ax, az), (bx, bz) = max(edges, key=lambda e: (e[1][0] - e[0][0]) ** 2 + (e[1][1] - e[0][1]) ** 2)
            dx, dz = bx - ax, bz - az
            length = math.hypot(dx, dz)
            if length < 7.5:
                continue
            nx, nz = winding * dz / length, -winding * dx / length
            x, z = (ax + bx) * 0.5 + nx * 0.20, (az + bz) * 0.5 + nz * 0.20
            cell = (math.floor(x / 16), math.floor(z / 16))
            if cell in wall_cells or not open_ground(x, z):
                continue
            wall_cells.add(cell)
            cycles = (len(self.items) & 1) == 0
            self._add(world, x, z, world.th(x, z), nx, nz, 6.0 if cycles else 4.0,
                      3.0 if cycles else 2.0, 4.2 if cycles else 3.4, "wall", cycles)
            wall_count += 1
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
            if (px, pz) not in self._mounts:
                # The builder samples terrain at the shelter mesh's mean, slightly behind centre.
                floor = world.th(x - nx * (1.6 / 7), z - nz * (1.6 / 7))
                self._add(world, px, pz, floor, nx, nz, 3.4, 1.7, 0.5, "stop", False)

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

    def _draw_panel(self, panel, texture, lit, age=0.0, side=1):
        x, y, z = panel.x, panel.ground, panel.z
        nx, nz, width, height = panel.nx, panel.nz, panel.width, panel.height
        center_h = panel.base + height / 2
        progress = min(1.0, age / 0.85)
        pitch = math.pi / 2 * progress ** 2
        if panel.mount == "road":
            radius = 0.22 if panel.cycles else 0.14
            lean = side * math.sin(pitch)
            lift = 0.12 * progress
            rl.draw_cylinder_ex(rl.Vector3(x, y + lift, z),
                                rl.Vector3(x + nx * panel.base * lean, y + lift + panel.base * math.cos(pitch),
                                           z + nz * panel.base * lean),
                                radius, radius - 0.02, 6, rl.Color(52, 56, 64, 255))
            x, y, z = x + nx * center_h * lean, y + lift + center_h * math.cos(pitch), z + nz * center_h * lean
        else:
            shift = side * progress * (0.9 if panel.mount == "wall" else 0.55)
            x, y, z = x + nx * shift, y + max(0.12, center_h * (1 - progress ** 2)), z + nz * shift
        clearance = 0.13 if panel.mount == "stop" and not age else 0.045
        RL.rlSetTexture(texture.id)
        RL.rlBegin(RL.RL_QUADS)
        RL.rlColor4ub(lit, lit, lit, 255)
        for face in (1, -1):
            for (u, v), (vx, vy, vz) in zip(((0, 1), (1, 1), (1, 0), (0, 0)),
                                            _vertices(x, y, z, nx, nz, width, height, pitch, side, face, clearance)):
                RL.rlTexCoord2f(u, v)
                RL.rlVertex3f(vx, vy, vz)
        RL.rlEnd()
        RL.rlSetTexture(0)
        if panel.mount != "stop":
            frame = rl.Color(34, 38, 44, 255)
            vertices = _vertices(x, y, z, nx, nz, width, height, pitch, side, 1, 0)
            for a, b in ((vertices[0], vertices[1]), (vertices[3], vertices[2])):
                rl.draw_cylinder_ex(rl.Vector3(*a), rl.Vector3(*b), 0.065, 0.065, 4, frame)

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
                if (panel.x - mcx) ** 2 + (panel.z - mcz) ** 2 > VIEW ** 2:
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
                    self._draw_panel(panel, texture, lit, age, side)
        for seed, (_, start, _, _) in tuple(self._falling.items()):
            if now - start >= WRECK_S:
                del self._falling[seed]
