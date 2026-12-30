"""Distance selection for the visual copies of Ultra additions in a chunk."""
from concurrent.futures import ThreadPoolExecutor
import math
import os
import time

import gl3d
import surfacepack

TIERS = ("ultra", "high", "medium", "low")
LIMITS = (42., 96., 168.)


def prioritize(ordered, fronts, x, z):
    """Keep the original order within each group. A hall can span several chunks."""
    first, rest = [], []
    for key in ordered:
        for x0,z0,x1,z1 in fronts.get(key,()):
            if x0 <= x <= x1 and z0 <= z <= z1:
                first.append(key)
                break
        else:
            rest.append(key)
    return first+rest


def select(bounds, eye, previous, scale=1.):
    x, y, z = eye
    levels = []
    for i, (lo, hi) in enumerate(bounds):
        gap = math.sqrt(max(lo[0]-x, 0., x-hi[0])**2 + max(lo[1]-y, 0., y-hi[1])**2
                        + max(lo[2]-z, 0., z-hi[2])**2)
        old = previous[i] if previous else 0
        # A 12 metre dead band prevents oscillation at each boundary.
        levels.append(sum(gap >= limit*scale + (8 if old <= j else -4) for j, limit in enumerate(LIMITS)))
    return tuple(levels)


SWEEP_SECONDS = .65


def sweep(bounds, eye, closer, width, vertical=1.):
    """Sweep the changed bounds near-to-far on upgrade, far-to-near on downgrade."""
    near, far = math.inf, 0.
    for lo, hi in bounds:
        near = min(near, math.dist(eye, [min(b, max(a, p)) for a,b,p in zip(lo,hi,eye)]))
        far = max(far, math.hypot(*(max(abs(a-p),abs(b-p)) for a,b,p in zip(lo,hi,eye))))
    return eye, near-width*.5, far+width*.5, width, vertical, closer


def sweep_band(params, progress):
    eye, start, end, width, vertical, closer = params
    t = min(1., max(0., progress))
    return (eye, start+(end-start)*(t if closer else 1.-t), width, vertical), (1. if closer else -1.)


class BuildingStream:
    def __init__(self):
        self.bounds = {}
        self.current = {}
        self.fades = {}
        self.preparing = {}
        self.pending = None
        self.upload = None
        self.eye = None
        self.scale = 1.
        self.worker = ThreadPoolExecutor(1, "building-tiers")

    def camera(self, cam, height):
        self.eye = (cam.position.x,cam.position.y,cam.position.z)
        # Match the character and capture projection at a 1080p ceiling.
        # Keep a close inspection radius on very wide lenses.
        focal = min(height,1080)*.5/math.tan(math.radians(cam.fovy)*.5) if cam.projection==0 else 935.
        self.scale = min(1.7,max(.65,focal/935.))

    def end_fade(self, key):
        fade = self.fades.pop(key, None)
        if fade:
            gl3d.free_model(fade[1])

    def forget(self, key):
        self.end_fade(key)
        self.current.pop(key, None)
        self.bounds.pop(key, None)
        if self.pending and self.pending[0] == key:
            if self.upload:
                self.upload.cancel()
                self.upload = None
            self.pending[-1].cancel()
            self.pending = None

    def levels(self, st, key, off):
        if self.eye is None or off < 1 << 44:
            return ()
        ch = st.world.chunks[key]
        if key not in self.bounds:
            orig, _, adds, *_ = st.world._ultra.entries[off]
            first = orig[1] if orig else 0
            spans = sorted((start, lo, hi) for lo, hi, parts in ch.get("lod", ())
                           for mat, start, n in parts if mat == 17 and start >= first)
            rooms = getattr(st.world._ultra, "walkable_bounds", {})
            bounds = []
            if len(spans) == len(adds):
                for (_, lo, hi), item in zip(spans, adds):
                    if item[0] == "bin" and item[1] in rooms:
                        lower, upper = rooms[item[1]]
                        lo = tuple(map(min, lo, lower))
                        hi = tuple(map(max, hi, upper))
                    bounds.append((lo, hi))
            self.bounds[key] = bounds
        previous = self.current.get(key, ())
        return select(self.bounds[key], self.eye, previous, self.scale)

    def prepare(self, st, key, off):
        levels = self.levels(st, key, off)
        if not any(levels):
            return None
        request = [TIERS[i] for i in levels]
        self.preparing[key] = request
        return request

    def published(self, key):
        self.forget(key)
        request = self.preparing.pop(key, ())
        if request:
            self.current[key] = tuple(TIERS.index(t) for t in request)

    def update(self, st, wanted, deadline=None):
        if self.eye is None:
            return
        if self.pending:
            key, levels, job = self.pending
            if not job.done():
                return
            if (key in st.meshes and key in wanted and key not in st._part
                    and levels == select(self.bounds[key], self.eye, self.current.get(key, ()), self.scale)):
                data = job.result()[0]
                if os.name == "nt" and len(data[0]) >= 65536:
                    from .upload import Upload
                    if self.upload is None:
                        self.upload = Upload(data[:3])
                    model = self.upload.advance(deadline)
                    if model is None:
                        return
                    self.upload = None
                else:
                    model = gl3d.make_model(*data[:3])
                if model is not None:
                    gl3d.set_texture(model, st.tex.get("glaz") or st.tex["A"])
                    gl3d.apply_building_detail(model, 17)
                    surfacepack.bind(model)
                    gl3d.queue_geometry(model,data[:3])
                    if data[5] is not None and gl3d.building_detail():
                        st.hierarchy.add(model,data[5])
                    old = st.meshes[key][0][17]
                    st.meshes[key][0][17] = model
                    st.caster_changed(key)
                    previous = self.current.get(key, ()) or (0,)*len(levels)
                    changed = [box for box,a,b in zip(self.bounds[key],previous,levels) if a != b]
                    if changed and gl3d.building_detail():
                        params = sweep(changed, self.eye, sum(levels) < sum(previous), 14.)
                        self.fades[key] = time.perf_counter(), old, params
                    else:
                        gl3d.free_model(old)
                    self.current[key] = levels
            elif self.upload:
                self.upload.cancel()
                self.upload = None
            self.pending = None
            return
        if st.frame % 4:
            return
        for key in wanted:
            if key in self.fades or key not in st.meshes or key in st._part or 17 not in st.meshes[key][0]:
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
            job = self.worker.submit(st._mesh_data, key, 17, off, count, False, tiers, True)
            self.pending = (key, levels, job)
            break
