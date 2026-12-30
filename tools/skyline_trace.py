"""Opt-in benchmark instrumentation. All callbacks except read() run on the GL thread."""
import json
from pathlib import Path
import time


def source(scene, key):
    record = dict(corners=scene.sites[key][1], assets=[])
    if key in scene.ultra:
        virtual = scene.world._ultra
        off = scene.world.chunks[key]["m"][17][0]
        for item in virtual.entries[off][2]:
            if item[0] == "bin":
                _, path, start, count, xyz = item
                record["assets"].append([Path(virtual.sources.get(path, path)).stem,
                                         Path(path).stem, start, count, list(xyz)])
    return record


def name(key):
    return f"{key[0]},{key[1]}"


def payload(parts):
    return sum(sum(a.nbytes for a in arrays) + (0 if bounds is None else bounds.nbytes)
               for _,arrays,bounds in parts)


class SkylineTrace:
    def __init__(self, view, current, preload=None):
        self.view, self.current = view, current
        self.expected = {}
        if preload:
            with open(preload, encoding="utf-8") as file:
                log = json.load(file)
            if log["errors"] or not log["skyline_trace"]["jobs"]:
                raise ValueError("need a successful skyline reference")
            ids = {j["id"] for j in log["skyline_trace"]["jobs"] if j.get("tick") is not None}
            self.expected = {i: log["skyline_trace"]["sources"][i] for i in ids}
        self.data = dict(sources={}, jobs=[], preload=preload, preload_bytes=0)
        self.active = {}

    def install(self):
        from renderer_v2.skyline_meshes import SkylineMeshes
        init = SkylineMeshes.__init__

        def traced_init(scene, *args, **kwargs):
            init(scene, *args, **kwargs)
            self.attach(scene)
        SkylineMeshes.__init__ = traced_init

    def attach(self, scene):
        cache = {}
        start = time.perf_counter()
        for i,record in self.expected.items():
            key = tuple(map(int, i.split(",")))
            if source(scene,key) != record:
                raise ValueError(f"changed skyline source {i}")
            parts = scene._read(key)
            self.data["preload_bytes"] += payload(parts)
            if self.data["preload_bytes"] > 1024**3:
                raise ValueError("skyline control exceeds 1 GiB of array payload")
            # advance() pops parts. No mutable upload state belongs in this cache.
            cache[key] = tuple(parts)
        self.data["preload_s"] = time.perf_counter()-start

        submit = scene.worker.submit
        select, advance, draw = scene.select, scene.advance, scene.draw_all

        def request(fn,key):
            i = name(key)
            if i not in self.data["sources"]:
                self.data["sources"][i] = source(scene,key)
            job = dict(id=i, tick=self.current().get("clock",{}).get("ticks"),
                       request=time.perf_counter(), cached=key in cache)
            self.active[key] = job
            self.data["jobs"].append(job)

            def read():
                job["start"] = time.perf_counter()
                parts = list(cache[key]) if key in cache else fn(key)
                job.update(prepared=time.perf_counter(), bytes=payload(parts))
                return parts
            return submit(read)

        def selection(*args, **kwargs):
            select(*args, **kwargs)
            for key in self.active.keys() - scene.selected - scene.ready.keys():
                job = self.active.pop(key)
                job["evict" if "publish" in job else "cancel"] = time.perf_counter()

        def upload():
            before = scene.ready.keys() & self.active.keys()
            advance()
            for key in scene.ready.keys() - before:
                self.active[key]["publish"] = time.perf_counter()

        def submit_view(*args, **kwargs):
            draw(*args, **kwargs)
            view = self.view()
            if view is None or view._mirror:
                return
            now = time.perf_counter()
            for key in scene.queue:
                self.active[key].setdefault("first_submit",now)
            exterior = scene.exteriors
            visible = set(scene.queue)
            omit = exterior.omit if exterior else set()
            self.current()["skyline_view"] = dict(
                selected=sorted(map(name,scene.selected)), fine=sorted(map(name,visible)),
                near=sorted(map(name,omit-visible)), exterior=bool(exterior),
                missing=sorted(name(k) for k in scene.selected - visible - omit
                               if not exterior or k not in exterior.ids))

        scene.worker.submit = request
        scene.select, scene.advance, scene.draw_all = selection, upload, submit_view
