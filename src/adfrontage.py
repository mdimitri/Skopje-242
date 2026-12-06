"""Read baked facade geometry before mounting exterior signage."""
import math

import numpy as np


class FacadeGeometry:
    def __init__(self, world):
        self.world = world
        self.cells = {}
        self._pos_cache = {}
        # Building meshes are stored by building origin. Index their actual extents,
        # since a balcony or a long wall can protrude into a neighbouring chunk.
        for chunk in world.chunks.values():
            for low, high, spans in chunk.get("lod", ()):
                entry = low, high, chunk["m"], spans
                for cell in self._cells(low[0], low[2], high[0], high[2]):
                    self.cells.setdefault(cell, []).append(entry)

    def _pos(self, off, size):
        pos = self._pos_cache.get((off, size))
        if pos is None:
            if len(self._pos_cache) > 512:
                self._pos_cache.clear()
            raw, _, _ = self.world.mesh_arrays(off, size)
            pos = np.asarray(raw)
            self._pos_cache[(off, size)] = pos
        return pos

    def _cells(self, x0, z0, x1, z1):
        size = self.world.chunk
        for cx in range(math.floor(x0 / size), math.floor(x1 / size) + 1):
            for cz in range(math.floor(z0 / size), math.floor(z1 / size) + 1):
                yield cx, cz

    def _depths(self, x, z, y, nx, nz, width, height, near, far):
        half = width * .5 + .18
        bottom, top = y - .12, y + height + .12
        reach = half + max(abs(near), abs(far))
        x0, z0, x1, z1 = x - reach, z - reach, x + reach, z + reach
        visited = set()
        for cell in self._cells(x0, z0, x1, z1):
            for entry in self.cells.get(cell, ()):
                low, high, materials, spans = entry
                if (high[0] < x0 or low[0] > x1 or high[2] < z0 or low[2] > z1 or
                        high[1] < bottom or low[1] > top or id(entry) in visited):
                    continue
                visited.add(id(entry))
                corners = [(px - x, pz - z) for px in (low[0], high[0]) for pz in (low[2], high[2])]
                along = [px * nz - pz * nx for px, pz in corners]
                forward = [px * nx + pz * nz for px, pz in corners]
                if max(along) < -half or min(along) > half or max(forward) < near or min(forward) > far:
                    continue
                for material, start, count in spans:
                    if material == 6 or not count:
                        continue
                    off, size = materials[material]
                    pos = self._pos(off, size)
                    triangles = pos[start:start + count].reshape(-1, 3, 3)
                    dx, dz = triangles[..., 0] - x, triangles[..., 2] - z
                    side = dx * nz - dz * nx
                    front = dx * nx + dz * nz
                    ys = triangles[..., 1]
                    hit = ((side.min(axis=1) <= half) & (side.max(axis=1) >= -half) &
                           (ys.min(axis=1) <= top) & (ys.max(axis=1) >= bottom) &
                           (front.max(axis=1) >= near) & (front.min(axis=1) <= far))
                    if hit.any():
                        yield float(front[hit].max())

    def standoff(self, x, z, y, nx, nz, width, height):
        """Mount beyond balconies, sills and other relief in front of this wall."""
        protrusion = max(self._depths(x, z, y, nx, nz, width, height, 0., 3.), default=0.)
        return max(.34, protrusion + .22) if protrusion < 2.7 else None

    def clear(self, x, z, y, nx, nz, width, height):
        """Check both printed sides of a freestanding display for nearby building relief."""
        return next(self._depths(x, z, y, nx, nz, width, height, -.25, .25), None) is None
