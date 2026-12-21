"""Distance selection for the visual copies of Ultra additions in a chunk."""
from concurrent.futures import ThreadPoolExecutor
import math

import gl3d
import surfacepack

TIERS = ("ultra", "high", "medium", "low")
LIMITS = (42., 96., 168.)


def select(bounds, eye, previous):
    x, y, z = eye
    levels = []
    for i, (lo, hi) in enumerate(bounds):
        gap = math.sqrt(max(lo[0]-x, 0., x-hi[0])**2 + max(lo[1]-y, 0., y-hi[1])**2
                        + max(lo[2]-z, 0., z-hi[2])**2)
        old = previous[i] if previous else 0
        # A 12 metre dead band prevents oscillation at each boundary.
        levels.append(sum(gap >= limit + (8 if old <= j else -4) for j, limit in enumerate(LIMITS)))
    return tuple(levels)


class BuildingStream:
    def __init__(self):
        self.bounds = {}
        self.current = {}
        self.preparing = {}
        self.pending = None
        self.eye = None
        self.worker = ThreadPoolExecutor(1, "building-tiers")

    def forget(self, key):
        self.current.pop(key, None)
        self.bounds.pop(key, None)
        if self.pending and self.pending[0] == key:
            self.pending[-1].cancel()
            self.pending = None

    def levels(self, st, key, off):
        if self.eye is None or off < 1 << 44:
            return ()
        ch = st.world.chunks[key]
        if key not in self.bounds:
            orig, _, adds = st.world._ultra.entries[off]
            first = orig[1] if orig else 0
            spans = sorted((start, lo, hi) for lo, hi, parts in ch.get("lod", ())
                           for mat, start, n in parts if mat == 17 and start >= first)
            self.bounds[key] = [(lo, hi) for _, lo, hi in spans] if len(spans) == len(adds) else []
        previous = self.current.get(key, ())
        return select(self.bounds[key], self.eye, previous)

    def prepare(self, st, key, off):
        levels = self.levels(st, key, off)
        if levels:
            self.preparing[key] = levels
        return tuple(TIERS[i] for i in levels) if any(levels) else None

    def update(self, st, wanted):
        if self.eye is None:
            return
        if self.pending:
            key, levels, job = self.pending
            if not job.done():
                return
            self.pending = None
            if (key in st.meshes and key in wanted and key not in st._part
                    and levels == select(self.bounds[key], self.eye, self.current.get(key, ()))):
                data = job.result()[0]
                model = gl3d.make_model(*data[:3])
                if model is not None:
                    gl3d.set_texture(model, st.tex.get("glaz") or st.tex["A"])
                    gl3d.apply_building_detail(model, 17)
                    surfacepack.bind(model)
                    old = st.meshes[key][0][17]
                    st.meshes[key][0][17] = model
                    self.current[key] = levels
                    gl3d.free_model(old)
            return
        if st.frame % 4:
            return
        for key in wanted:
            if key not in st.meshes or key in st._part or 17 not in st.meshes[key][0]:
                continue
            ch = st.world.chunks[key]
            off, count = ch["m"][17]
            if off < 1 << 44:
                continue
            previous = self.current.get(key, ())
            levels = self.levels(st, key, off)
            if levels == previous or (not previous and not any(levels)):
                continue
            tiers = tuple(TIERS[i] for i in levels)
            job = self.worker.submit(st._mesh_data, key, 17, off, count, False, tiers)
            self.pending = (key, levels, job)
            break
