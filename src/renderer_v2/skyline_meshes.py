"""Stream fine building meshes above the resident exterior or compatibility tier."""
from itertools import groupby
import math
import os
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import raylib as RL

import gl3d
import surfacepack
from frame_native import bind_graphics
from buildinglod import NAMES, material_spans
from .pages import visual_tier


# Three vertex streams, 24 bytes per corner. Reserve by source size so admission
# stays stable while reduced copies are being prepared.
MAX_CORNERS = 8_000_000


class SkylineMeshes:
    def __init__(self, world, textures):
        self.world, self.textures = world, textures
        self.worker = ThreadPoolExecutor(2, "skyline-mesh")
        self.driver = bind_graphics(RL)
        self.sites = {}
        self.ultra = set()
        self.exteriors = None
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
            if not ch.get("lod"):
                continue
            records = ch["lod"]
            ultra = off >= 1 << 44
            spans = material_spans(part for _,_,parts in records for part in parts)
            boxes = [(tuple((a+b)*.5 for a,b in zip(lo,hi)), max(b-a for a,b in zip(lo,hi)))
                     for lo,hi,parts in records if not ultra or any(mat == 17 for mat,_,_ in parts)]
            if boxes and spans:
                if ultra:
                    self.ultra.add(key)
                    spans = [part for part in spans if part[0] != 17]
                cost = sum(n for mat,_,n in spans) + (ch["m"][17][1] if ultra else 0)
                self.sites[key] = boxes, cost, spans

        from . import geometry
        if geometry.ACTIVE:
            self.projection = geometry.SiteTable(self.sites,self.ultra,world.chunk)

    def _read(self, key):
        # Keep the whole chunk under one owner, including ordinary neighbours
        # and plinths. Never include road and prop runs after the building spans.
        mats = self.world.chunks[key]["m"]
        parts = []
        if key in self.ultra:
            off, count = mats[17]
            arrays = self.world.mesh_arrays(off, count)
            low = visual_tier(self.world._ultra, off, arrays, "low", allow_cook=False)
            bounds = None
            if self.gpu and len(low[0]) >= 48000:
                from .clusters import clusters
                low,bounds = clusters(low)
            parts.append((17, low, bounds))
        # Replacement holes can split the same material into many runs.
        # Gather once on a worker and never draw the intervening furniture.
        for mat, runs in groupby(self.sites[key][2],lambda p:p[0]):
            arrays = self.world.mesh_arrays(*mats[mat])
            slices = [slice(start,start+n) for _,start,n in runs][::-1]
            streams = tuple(a[slices[0]] if len(slices)==1 else np.concatenate([a[s] for s in slices])
                            for a in arrays)
            parts.append((mat,streams,None))
        return parts

    def _rank(self, keys, near, fr, fade_start):
        px, _, pz = fr.p
        side = self.world.chunk
        candidates = []
        for key in keys:
            if key not in self.sites:
                continue
            boxes, cost, _ = self.sites[key]
            regular = key not in self.ultra
            if regular and key in near:
                continue
            x, z = (key[0]+.5)*side, (key[1]+.5)*side
            dist = math.hypot(x-px,z-pz)
            if dist+side*.71 > fade_start or (key in near and dist < side):
                continue
            # Prioritize visible detail per upload. Near the optical axis a small
            # landmark can matter more than a large peripheral housing block.
            retained = key in self.selected
            priority = coverage = 0.
            for center, size in boxes:
                if not fr.sphere(*center,size*.87):
                    continue
                depth = fr.depth(*center)
                pixels = size*fr.lod_fpx/max(1.,depth-size*.5)
                threshold = (44 if retained else 64) if regular else (14 if retained else 20)
                if pixels < threshold:
                    continue
                delta = tuple(a-b for a,b in zip(center,fr.p))
                u = sum(a*b for a,b in zip(delta,fr.r))/(fr.th*depth)
                v = sum(a*b for a,b in zip(delta,fr.u))/(fr.tv*depth)
                span = pixels/(1.+8.*(u*u+v*v))
                priority = max(priority,span)
                coverage += span*span
            if priority:
                priority *= (1.15 if retained else 1.) / math.sqrt(cost+60000)
                candidates.append((regular, key in near, -priority, key, cost, coverage))

        return candidates

    def select(self, keys, near, fr, fade_start):
        if getattr(self,"exteriors",None):
            # The next missing 0.2 square metre panel contributes less than
            # 0.35 pixels beyond this depth. Include a chunk of lookahead.
            fade_start = min(fade_start,fr.lod_fpx*math.sqrt(.2/.35)+self.world.chunk*1.415)
        table = getattr(self,"projection",None)
        candidates = (table.rank(self.sites,self.ultra,keys,near,self.selected,fr,fade_start)
                      if table else self._rank(keys,near,fr,fade_start))
        budget = MAX_CORNERS
        selected = set()
        uploads = []
        # Use remaining room for the four most prominent ordinary blocks.
        # Keep the same memory limit and give installed landmarks first pick.
        ordinary = 0
        for regular, overlaps, _, key, cost, coverage in sorted(candidates):
            if regular and ordinary == 4:
                break
            if cost <= budget:
                ordinary += regular
                selected.add(key)
                budget -= cost
                uploads.append((regular,overlaps,-coverage,key))
        # Cost determines what fits. Once admitted, start the groups with
        # the most projected area first, including multipart landmarks.
        self.order = [key for *_,key in sorted(uploads)]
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
            else:
                return
        key, job = self.pending
        # Prepare the second selected chunk during the first read or upload.
        # Only the main thread touches GL, in priority order.
        if self.prefetch is None:
            other = next((k for k in self.order if k != key and k not in self.ready), None)
            if other is not None:
                self.prefetch = (other,self.worker.submit(self._read,other))
        if not job.done():
            if self.prefetch is None or not self.prefetch[1].done():
                return
            # A pending read owns no GL state yet. Publish an already prepared
            # neighbour while that worker finishes, without interrupting uploads.
            self.pending, self.prefetch = self.prefetch, self.pending
            key, job = self.pending
        parts = job.result()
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
                if mat != 3 or self.exteriors:
                    gl3d.apply_building_detail(model,mat)
                    surfacepack.bind(model)
                if bounds is None:
                    gl3d.queue_geometry(model,arrays)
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

    def visible_faces(self):
        return sum(models[-1].meshes[0].triangleCount for key in self.queue
                   if (models := self.ready[key]) and models[-1].meshes[0].vaoId in self.gpu.ranges)

    def draw(self, key, fr):
        # The Ultra stream is prepared first and uploaded last. Submit the
        # preceding regular materials together, preserving their depth order.
        models = self.ready[key]
        if not models:
            return
        last = models[-1]
        grouped = self.gpu and last.meshes[0].vaoId in self.gpu.ranges
        direct = models[:-1] if grouped else models
        if direct:
            if self.driver:
                self.driver.meshes(direct,self.ident)
            else:
                for model in direct:
                    RL.DrawMesh(model.meshes[0],model.materials[0],self.ident)
        if grouped and not self.gpu.draw_model(last,fr):
            RL.DrawMesh(last.meshes[0],last.materials[0],self.ident)

    def draw_all(self,fr,depth=None):
        tiles = depth if depth and depth[0] else None
        use_tiles = tiles and self.gpu and self.visible_faces()>=65536
        if use_tiles:
            self.gpu.begin_depth(*tiles)
        try:
            for key in self.queue:
                self.draw(key,fr)
        finally:
            if use_tiles:
                self.gpu.end_depth()
        if self.exteriors:
            self.exteriors.draw(fr,tiles)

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
        if self.exteriors:
            self.exteriors.close()
        for models in self.ready.values():
            for model in models:
                self._free(model)
        self.ready.clear()
        if self.gpu:
            self.gpu.close()
