"""Move a road-overlapping footprint intact when nearby space allows it."""
import math

import numpy as np
from PIL import Image, ImageDraw
import shapely
from shapely.geometry import LineString, Polygon
from shapely.ops import unary_union
from shapely.strtree import STRtree


class BuildingMoves:
    def __init__(self, buildings, road_grid, water, hx, hy, cell):
        self.buildings, self.road_grid, self.water = buildings, road_grid, water
        self.hx, self.hy, self.cell = hx, hy, cell
        self.shapes = [Polygon(b["ring"]) for b in buildings]
        self.tree = STRtree(self.shapes)
        self.moved = {}
        self.bounds = [s.bounds for s in self.shapes]          # of every shape where it stands now
        self.moved_cells = {}                                  # 40 m grid cell -> indices of moved shapes reaching into it

    def _over_water(self, shape):
        x0, y0, x1, y1 = shape.bounds
        ix0, iy0 = int((x0 + self.hx) / self.cell), int((y0 + self.hy) / self.cell)
        ix1, iy1 = int((x1 + self.hx) / self.cell) + 1, int((y1 + self.hy) / self.cell) + 1
        water = self.water[iy0:iy1, ix0:ix1]
        if not water.any():
            return False
        mask = Image.new("1", (water.shape[1], water.shape[0]))
        draw = ImageDraw.Draw(mask)
        def pixels(coords):
            return [((x + self.hx) / self.cell - ix0, (y + self.hy) / self.cell - iy0) for x, y in coords]
        draw.polygon(pixels(shape.exterior.coords), fill=1)
        for hole in shape.interiors:
            draw.polygon(pixels(hole.coords), fill=0)
        return bool(np.any(np.asarray(mask) & water))

    def clip(self, ring, holes):
        """Cut the footprint against all adjacent corridors at once. Pushing
        each vertex separately can pull an edge back across a second road."""
        shape = Polygon(ring, holes)
        if not shape.is_valid:
            shape = shape.buffer(0)
        x0, y0, x1, y1 = shape.bounds
        segments = set()
        for gx in range(math.floor(x0 / 30), math.floor(x1 / 30) + 1):
            for gy in range(math.floor(y0 / 30), math.floor(y1 / 30) + 1):
                segments.update(self.road_grid.get((gx, gy), ()))
        cuts = [LineString([(a, b), (c, d)]).buffer(r + 0.05) for a, b, c, d, r in sorted(segments)
                if LineString([(a, b), (c, d)]).distance(shape) <= r]
        if not cuts:
            return ring, holes
        remaining = shape.difference(unary_union(cuts))
        parts = [p for p in shapely.get_parts(remaining) if p.geom_type == "Polygon" and not p.is_empty]
        if not parts:
            return [], []
        part = max(parts, key=lambda p: p.area)
        return list(part.exterior.coords)[:-1], [list(h.coords)[:-1] for h in part.interiors]

    def move(self, index, along=None):
        original = self.shapes[index]
        if not original.is_valid or original.is_empty:
            return None
        x0, y0, x1, y1 = original.bounds
        reach = max(x1 - x0, y1 - y0) * 0.5
        if along:
            reach = along[1]
        if reach < 0.5:
            return None
        segments = set()
        for gx in range(math.floor((x0 - reach) / 30), math.floor((x1 + reach) / 30) + 1):
            for gy in range(math.floor((y0 - reach) / 30), math.floor((y1 + reach) / 30) + 1):
                segments.update(self.road_grid.get((gx, gy), ()))
        if not segments:
            return None
        corridor = unary_union([LineString([(a, b), (c, d)]).buffer(r, cap_style="round")
                                for a, b, c, d, r in segments])
        shapely.prepare(corridor)
        if not corridor.intersects(original):
            return None
        dirs = [(math.cos(i * math.pi / 8), math.sin(i * math.pi / 8)) for i in range(16)]
        coords = list(original.exterior.coords)
        limits = [(max(x * dx + y * dy for x, y in coords) - min(x * dx + y * dy for x, y in coords)) / 2
                  for dx, dy in dirs]
        if along:
            # A generated minaret can slide along the side of its hall.
            dirs, limits = [along[0]], [reach]
        for step in range(1, math.ceil(max(limits) * 2) + 1):
            distance = step * 0.5
            for (dx, dy), limit in zip(dirs, limits):
                if distance > limit + 1e-9:
                    continue
                ox, oy = dx * distance, dy * distance
                if x0 + ox < -self.hx or x1 + ox > self.hx or y0 + oy < -self.hy or y1 + oy > self.hy:
                    continue
                candidate = shapely.transform(original, lambda c: c + (ox, oy))
                if corridor.intersects(candidate):
                    continue
                if self._over_water(candidate):
                    continue
                a, b, c, d = candidate.bounds
                cells = [(gx, gy) for gx in range(int(a // 40), int(c // 40) + 1) for gy in range(int(b // 40), int(d // 40) + 1)]
                nearby = set(self.tree.query(candidate)).union(*(self.moved_cells.get(k, ()) for k in cells))
                if any(i != index and self.bounds[i][0] < c and self.bounds[i][2] > a and self.bounds[i][1] < d and self.bounds[i][3] > b
                       and candidate.intersection(self.moved.get(i, self.shapes[i])).area > 0.05 for i in nearby):
                    continue
                self.moved[index] = candidate
                self.bounds[index] = (a, b, c, d)
                for k in cells:
                    self.moved_cells.setdefault(k, set()).add(index)
                return dx * distance, dy * distance
        return None
