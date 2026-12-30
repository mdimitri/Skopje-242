"""Stream real building meshes between the street and five-view captures."""
import math
import os
import time
from concurrent.futures import ThreadPoolExecutor

import raylib as RL

import gl3d
import surfacepack
from buildinglod import NAMES, material_spans
from .pages import visual_tier


# Three vertex streams, 24 bytes per corner. Reserve by source size so admission
# stays stable while reduced copies are being prepared.
MAX_CORNERS = 8_000_000


class SkylineMeshes:
    def __init__(self, world, textures):
        self.world, self.textures = world, textures
        self.worker = ThreadPoolExecutor(1, "skyline-mesh")
        self.sites = {}
        self.ready = {}
        self.pending = self.prefetch = self.upload = None
        self.partial = []
        self.selected = set()
        self.order = []
        self.next_selection = 0.
        self.queue = []
        self.ident = RL.MatrixIdentity()
        self.gpu = None
        if os.name == "nt" and os.getenv("SK242_INDIRECT") != "0":
            from .clusters import ClusterDraw
            try:
                self.gpu = ClusterDraw()
            except RuntimeError as err:
                print("[skyline] CPU fallback",err)
        for key, ch in world.chunks.items():
            off = ch.get("m", {}).get(17, (0,))[0]
            if off < 1 << 44 or not ch.get("lod"):
                continue
            records = ch["lod"]
            spans = material_spans(part for _,_,parts in records for part in parts
                                   if part[0] not in (6,18,19))
            boxes = [(tuple((a+b)*.5 for a,b in zip(lo,hi)), max(b-a for a,b in zip(lo,hi)))
                     for lo,hi,parts in records if any(mat == 17 for mat,_,_ in parts)]
            cost = ch["m"][17][1] + sum(n for mat,_,n in spans if mat != 17)
            if boxes:
                self.sites[key] = boxes, cost, spans

    def _read(self, key):
        # Keep the whole chunk under one owner, including ordinary neighbours
        # and plinths. Never include road and prop runs after the building spans.
        mats = self.world.chunks[key]["m"]
        off, count = mats[17]
        arrays = self.world.mesh_arrays(off, count)
        low = visual_tier(self.world._ultra, off, arrays, "low", allow_cook=False)
        bounds = None
        if self.gpu and len(low[0]) >= 48000:
            from .clusters import clusters
            low,bounds = clusters(low)
        parts = [(17, low, bounds)]
        for mat, start, n in self.sites[key][2]:
            if mat != 17:
                arrays = self.world.mesh_arrays(*mats[mat])
                parts.append((mat, tuple(a[start:start+n] for a in arrays),None))
        return parts

    def select(self, keys, near, fr, fade_start):
        px, _, pz = fr.p
        side = self.world.chunk
        candidates = []
        for key in keys:
            if key not in self.sites:
                continue
            boxes, cost, _ = self.sites[key]
            x, z = (key[0]+.5)*side, (key[1]+.5)*side
            dist = math.hypot(x-px,z-pz)
            if dist+side*.71 > fade_start or (key in near and dist < side):
                continue
            # Prioritize visible detail per upload. Near the optical axis a small
            # landmark can matter more than a large peripheral housing block.
            retained = key in self.selected
            priority = 0.
            for center, size in boxes:
                if not fr.sphere(*center,size*.87):
                    continue
                depth = fr.depth(*center)
                pixels = size*fr.lod_fpx/max(1.,depth-size*.5)
                if pixels < (14 if retained else 20):
                    continue
                delta = tuple(a-b for a,b in zip(center,fr.p))
                u = sum(a*b for a,b in zip(delta,fr.r))/(fr.th*depth)
                v = sum(a*b for a,b in zip(delta,fr.u))/(fr.tv*depth)
                priority = max(priority, pixels/(1.+8.*(u*u+v*v)))
            if priority:
                priority *= (1.15 if retained else 1.) / math.sqrt(cost+60000)
                candidates.append((key in near, -priority, key, cost))

        budget = MAX_CORNERS
        selected = set()
        self.order.clear()
        for _, _, key, cost in sorted(candidates):
            if cost <= budget:
                selected.add(key)
                budget -= cost
                self.order.append(key)
        self.selected = selected.copy()
        # Spare capacity keeps recently visible meshes warm across a camera turn.
        for key in reversed(self.ready):
            cost = self.sites[key][1]
            if key not in selected and cost <= budget:
                selected.add(key)
                budget -= cost
        for key in self.ready.keys() - selected:
            for model in self.ready.pop(key):
                self._free(model)
        if self.prefetch and self.prefetch[0] not in self.selected:
            self.prefetch[1].cancel()
            self.prefetch = None
        if self.pending and self.pending[0] not in self.selected:
            self._cancel()
            self.pending, self.prefetch = self.prefetch, None

    def advance(self):
        if not self.pending:
            first = next((key for key in self.order if key not in self.ready), None)
            if first is not None:
                self.pending = (first, self.worker.submit(self._read, first))
            return
        key, job = self.pending
        if not job.done():
            return
        parts = job.result()
        # Overlap a single read with staged uploads, within the selection budget.
        if self.prefetch is None:
            other = next((k for k in self.order if k != key and k not in self.ready), None)
            if other is not None:
                self.prefetch = (other,self.worker.submit(self._read,other))
        deadline = time.perf_counter()+.00065
        while parts:
            mat, arrays, bounds = parts[-1]
            if os.name == "nt" and len(arrays[0]) >= 16384:
                from .upload import Upload
                if self.upload is None:
                    self.upload = Upload(arrays)
                model = self.upload.advance(deadline)
                if model is None:
                    return
                self.upload = None
            else:
                model = gl3d.make_model(*arrays)
            parts.pop()
            if model is not None:
                gl3d.set_texture(model,self.textures.get(NAMES[mat]) or self.textures["A"])
                if mat != 3:
                    gl3d.apply_building_detail(model,mat)
                    surfacepack.bind(model)
                if bounds is not None and gl3d.building_detail():
                    self.gpu.add(model,bounds)
                self.partial.append(model)
            if time.perf_counter() >= deadline:
                return
        self.ready[key], self.partial = self.partial, []
        self.pending, self.prefetch = self.prefetch, None

    def _free(self, model):
        if self.gpu:
            self.gpu.forget(model)
        gl3d.free_model(model)

    def draw(self, key, fr):
        for model in self.ready[key]:
            if self.gpu and self.gpu.draw_model(model,fr):
                continue
            RL.DrawMesh(model.meshes[0],model.materials[0],self.ident)

    def _cancel(self):
        if self.pending:
            self.pending[1].cancel()
            self.pending = None
        if self.upload:
            self.upload.cancel()
            self.upload = None
        for model in self.partial:
            self._free(model)
        self.partial.clear()

    def close(self):
        self._cancel()
        if self.prefetch:
            self.prefetch[1].cancel()
            self.prefetch = None
        self.worker.shutdown(cancel_futures=True)
        for models in self.ready.values():
            for model in models:
                self._free(model)
        self.ready.clear()
        if self.gpu:
            self.gpu.close()
