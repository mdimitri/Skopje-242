"""Bake local Novo Lisice GLBs for the world chunk streamer. Manifests supply placement."""
import hashlib
import struct
from pathlib import Path
import glob
import json
import math
import os

import numpy as np

from geo import project

ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
DIR = os.path.join(ROOT, "assets", "buildings")
MAT_SOLID, MAT_CONCW, MAT_GLAZ = 3, 13, 17
PAINT_BASE = 0.88                                           # tools/build_world.py: kit colours are divided by it
SUN = np.array([-0.45, 0.80, -0.40])
SUN = SUN / np.linalg.norm(SUN)
VIRTUAL = 1 << 44                                           # mesh offsets at and above this are World._ultra (_Virtual) entries


RETIRED = {"osm_square_perimeter_greenery", "osm_square_vardar_quays", "osm_square_centar_signs"}      # still installed on players' PCs, no longer placed


def enabled():
    return os.environ.get("SK242_ULTRA_BLD", "1") != "0"


def _shade(nx, ny, nz):
    return np.clip(0.52 + 0.55 * np.maximum(0.0, nx * SUN[0] + ny * SUN[1] + nz * SUN[2]), 0.45, 1.12)


CODE_VERSION = 17
BRONZE = .875                                          # finish of cast bronze, see facade.glsl
CACHE = os.path.join(ROOT, "data", "cache", "ultra")


def _key(path):
    stamps = [CODE_VERSION, os.path.realpath(path)]
    for f in (Path(path), Path(path).with_name("manifest.json")):
        if f.exists():
            st = f.stat()
            stamps.extend((st.st_size, st.st_mtime_ns))
    return hashlib.sha256(repr(stamps).encode()).hexdigest()[:20]


def _geometry(raw, asset, finishes=None):
    """Merge indexed triangle primitives, keeping shared vertex streams together."""
    if len(raw) != asset["bytes"] or hashlib.sha256(raw).hexdigest() != asset["sha256"]:
        raise ValueError("GLB size or hash differs from manifest")
    magic, version, size, length, kind = struct.unpack_from("<4sIII4s", raw)
    if (magic, version, size, kind) != (b"glTF", 2, len(raw), b"JSON"):
        raise ValueError("expected glTF 2 binary")
    doc = json.loads(raw[20:20+length])
    size, kind = struct.unpack_from("<I4s", raw, 20+length)
    data = memoryview(raw)[28+length:]
    if kind != b"BIN\0" or size != len(data):
        raise ValueError("invalid binary chunk")
    node, = doc["nodes"]
    mesh, = doc["meshes"]
    if any(k in node for k in ("matrix", "translation", "scale", "rotation")):
        raise ValueError("expected local triangles at grade")

    def read(i, width=1, types=(5126,)):
        a = doc["accessors"][i]
        v = doc["bufferViews"][a["bufferView"]]
        if a["type"] != {1:"SCALAR", 3:"VEC3"}[width] or a["componentType"] not in types or "sparse" in a or v["buffer"] != 0:
            raise ValueError("unsupported accessor")
        dtype = np.dtype({5126:"<f4", 5125:"<u4", 5123:"<u2"}[a["componentType"]])
        stride = width * dtype.itemsize
        offset = a.get("byteOffset", 0)
        if v.get("byteStride", stride) != stride or offset < 0 or offset + a["count"] * stride > v["byteLength"]:
            raise ValueError("expected packed accessor")
        arr = np.frombuffer(data, dtype, a["count"] * width, v.get("byteOffset", 0) + offset)
        if not np.isfinite(arr).all():
            raise ValueError("nonfinite geometry")
        return arr.reshape(-1, width) if width > 1 else arr

    info = mesh.get("extras", {}).get("nightLighting")
    channel = info["attribute"] if info is not None else None
    streams, indices = {}, []
    total = 0
    for prim in mesh["primitives"]:
        if prim.get("mode", 4) != 4:
            raise ValueError("expected triangle primitives")
        key = tuple(prim["attributes"][k] for k in ("POSITION", "NORMAL", "COLOR_0"))
        if channel is not None:
            key += (prim["attributes"][channel],)
        if key not in streams:
            arrays = tuple(read(i, width) for i, width in zip(key, (3, 3, 3, 1)))
            if channel is None:
                arrays += (np.zeros(len(arrays[0]), np.float32),)
            if len(set(map(len, arrays))) != 1:
                raise ValueError("inconsistent vertex counts")
            streams[key] = (total, arrays)
            total += len(arrays[0])
        base, arrays = streams[key]
        part = read(prim["indices"], 1, (5123, 5125))
        if not len(part) or len(part) % 3 or part.max() >= len(arrays[0]):
            raise ValueError("invalid primitive indices")
        if finishes is not None:
            # Keep per-corner finishes even where two primitives share vertices.
            name = doc["materials"][prim["material"]].get("name", "").lower() if "material" in prim else ""
            finish = .25 if "glass" in name or "glazing" in name else .75 if "aluminium" in name else BRONZE if "bronze" in name else .5
            finishes.append((len(part), finish))
        indices.append(part.astype(np.int64) + base if base else part)
    if not indices or sum(map(len, indices)) != 3 * asset["triangles"]:
        raise ValueError("inconsistent mesh counts")
    idx = indices[0] if len(indices) == 1 else np.concatenate(indices)
    if len(streams) == 1:
        pos, normals, rgb, lights = arrays
    else:
        groups = [a for _, a in streams.values()]
        pos, normals, rgb, lights = map(np.concatenate, zip(*groups))
    if info is not None and (info["version"] != 1 or lights.min() < 0 or lights.max() > info["count"] or (lights != np.floor(lights)).any()):
        raise ValueError("invalid lighting IDs")
    return pos, normals, rgb, idx, lights, channel


def _place(asset, pos, normals):
    site, proj = asset["site"], asset["projection"]
    lat, lon, radius = proj["originLat"], proj["originLon"], proj["radius"]

    def world(e, n):
        return project(lat + np.degrees(n / radius), lon + np.degrees(e / (radius * math.cos(math.radians(lat)))))

    east, north, yaw = site.get("mapped") or (site["x"], site["north"], site["angle"])
    c, s = math.cos(yaw), math.sin(yaw)
    x, y, z = pos.astype(np.float64).T
    X, Z = world(east + c*x + s*z, north + s*x - c*z)
    ring = np.column_stack(world(*np.asarray(site["ring"], np.float64).T))
    if np.allclose(ring[0], ring[-1]):
        ring = ring[:-1]
    if np.sum(ring[:, 0]*np.roll(ring[:, 1], -1) - ring[:, 1]*np.roll(ring[:, 0], -1)) < 0:
        ring = ring[::-1]
    nx, ny, nz = normals.T
    return np.column_stack((X, y, Z)).astype(np.float32), ring, _shade(c*nx + s*nz, ny, c*nz - s*nx)


def _bake_file(path, out_bin):
    try:
        path = Path(path)
        asset, = json.loads(path.with_name("manifest.json").read_text(encoding="utf-8"))
        if asset["name"] != path.name:
            raise ValueError("manifest names a different GLB")
        finishes = []
        pos, normals, rgb, idx, lights, channel = _geometry(path.read_bytes(), asset, finishes)
        pos, ring, shade = _place(asset, pos, normals)
        # Convert linear colours once for the game's display-space paint atlas.
        rgb = np.where(rgb <= 0.0031308, 12.92*rgb, 1.055*np.maximum(rgb, 0)**(1/2.4) - 0.055)
        col = np.full((len(pos), 4), 255, np.uint8)
        col[:, :3] = np.clip(rgb * shade[:, None] * (255 / PAINT_BASE), 0, 255)
        # No texture maps. Keep U on paint and encode light ID in a reserved V range.
        uv = np.empty((len(idx), 2), np.float32)
        uv[:, 0] = (0.85 if channel == "_FIXTURE_ID" else 0.65) + (int(asset["site"]["id"]) % 997) / 10000
        # The integer part still identifies the opening for night lights and distant captures.
        uv[:, 1] = -lights[idx] - 4096.
        offset = 0
        for count, finish in finishes:
            uv[offset:offset+count, 1] -= finish
            if finish == BRONZE:                          # smooth normal as colour, tone as alpha, verdigris as U: the shader casts the metal
                use = idx[offset:offset+count]
                n = normals[use] / np.maximum(np.linalg.norm(normals[use], axis=1, keepdims=True), 1e-6)
                col[use, :3] = np.rint(n * 127.5 + 127.5)
                col[use, 3] = np.clip(rgb[use].max(1) * 255, 0, 255)
                uv[offset:offset+count, 0] = np.clip((rgb[use, 1] / np.maximum(rgb[use, 0], .01) - .75) / .4, 0, 1) * .6
            offset += count
        if "pave" in asset:                               # laid stone (src/paving.py): no paint, the slabs' bearing in the alpha
            uv[:] = -1., 55.
            col[:, :3] = np.clip(rgb * 255, 0, 255)
            col[:, 3] = np.rint(lights * (255 / 180))
        item = {"id": asset["osm"], "ring": ring.tolist(), "h": float(pos[:, 1].max()),
                "mats": {MAT_SOLID if "pave" in asset else MAT_GLAZ: (0, len(idx))}, "lo": pos.min(0).tolist(), "hi": pos.max(0).tolist()}
        if asset.get("noStairs"):
            item["noStairs"], item["solids"] = True, asset.get("solids") or []      # solids: heights above the building's base
        if asset.get("noSkirt"):
            item["noSkirt"] = True
        if asset.get("porch"):
            item["porch"] = asset["porch"]
        if asset.get("walls"):
            item["walls"] = asset["walls"]
        if asset.get("gates"):
            item["gates"] = asset["gates"]
        if asset.get("flags"):
            item["flags"] = asset["flags"]
        if asset.get("freestanding"):
            item["freestanding"] = {
                "elevationMode": asset.get("elevationMode", "terrain_mean"),
                "skirt": bool(asset.get("skirt", False)),
                "hideBoxes": asset.get("hideBoxes") or [],
                "lamps": asset.get("lamps") or [],
                "hide": asset.get("hide") or [],
                "solids": asset.get("solids") or [],
                "dropPosts": asset.get("dropPosts") or [],
                "afloat": asset.get("afloat") or [],
                "flags": asset.get("flags") or [],
                "jets": asset.get("jets") or [],
                "floods": asset.get("floods") or [],
                "wishes": asset.get("wishes") or [],
                "terraces": asset.get("terraces") or [],
                "piers": asset.get("piers") or [],
            }
        with open(out_bin + ".tmp", "wb") as f:
            pos[idx].tofile(f)
            uv.tofile(f)
            col[idx].tofile(f)
            if "pave" not in asset and not asset.get("noShape"):                         # collision and footing of its small parts
                item["shape"] = _shape(asset, pos[idx], ring)
                item["shape"]["all"] = bool(asset.get("inside"))      # floors that hang in a building: nothing is out of reach
                for name in ("posts", "tops"):
                    rows = np.array(item["shape"][name], np.float32).reshape(-1, 5)
                    item["shape"][name] = f.tell(), len(rows)
                    rows.tofile(f)
        os.replace(out_bin + ".tmp", out_bin)
        return {"items": [item]}
    except Exception as exc:
        return {"error": str(exc), "items": []}


def _shape(asset, corners, ring):
    """assetshape.shape of a model; the outline of a building already stops everybody (without its open porch)."""
    import shapely as sh
    import assetshape
    walls = None
    if not asset.get("freestanding"):
        walls = sh.Polygon(asset.get("walls") or ring).buffer(0)
        if asset.get("porch"):
            walls = walls.difference(sh.Polygon(asset["porch"]).buffer(0))
    return assetshape.shape(corners.reshape(-1, 3, 3), walls, asset.get("solids") or ())


def _folder_inventory(folder):
    """Fast single-pass scan of assets/buildings/<dir>/<name>.glb + manifest.json (10x faster than recursive glob)."""
    folder = os.path.realpath(folder)
    out = []
    try:
        entries = sorted(os.scandir(folder), key=lambda e: e.name)
    except OSError:
        return out
    for e in entries:
        if e.is_dir():
            try:
                sub = sorted(os.scandir(e.path), key=lambda s: s.name)
            except OSError:
                continue
            man_st = None
            glbs = []
            for s in sub:
                if s.name == "manifest.json" and s.is_file():
                    man_st = s.stat()
                elif s.name.endswith(".glb") and s.is_file():
                    glbs.append((s.path, s.stat()))
            for gp, gst in glbs:
                out.append((gp, gst.st_size, gst.st_mtime_ns,
                            man_st.st_size if man_st else 0, man_st.st_mtime_ns if man_st else 0))
        elif e.name.endswith(".glb") and e.is_file():
            gst = e.stat()
            mp = os.path.join(folder, "manifest.json")
            try:
                mst = os.stat(mp)
                ms, mm = mst.st_size, mst.st_mtime_ns
            except OSError:
                ms, mm = 0, 0
            out.append((e.path, gst.st_size, gst.st_mtime_ns, ms, mm))
    return out


def _key_from_inv(fn, gs, gm, ms, mm):
    stamps = [CODE_VERSION, os.path.realpath(fn), gs, gm]
    if ms or mm:
        stamps.extend((ms, mm))
    return hashlib.sha256(repr(stamps).encode()).hexdigest()[:20]


def bake(folder=DIR, cache=CACHE, workers=None, progress=None, on_points=None):
    """Bring the binary cache up to date with the asset folder -> [(bin path, index)] in file order.  Only new or changed
    files are meshed, in parallel worker processes; cache files of assets that are gone are deleted."""
    import time
    inv = _folder_inventory(folder)
    os.makedirs(cache, exist_ok=True)
    cache = os.path.realpath(cache)
    want, todo = [], []
    total_f = max(1, len(inv))
    for i, (fn, gs, gm, ms, mm) in enumerate(inv):
        if progress and i % 16 == 0:
            progress(.1 * i / total_f, f"Проверка на згради „Ултра“ {i}/{len(inv)}")
            time.sleep(0)
        k = _key_from_inv(fn, gs, gm, ms, mm)
        bin_, idx = os.path.join(cache, k + ".bin"), os.path.join(cache, k + ".json")
        want.append((fn, bin_, idx))
        if not (os.path.isfile(bin_) and os.path.isfile(idx)):
            todo.append((fn, bin_, idx))
    read_start = .1
    if todo:
        t0 = time.perf_counter()
        read_start = .45
        results = {}
        if progress:
            progress(.1, f"Подготовка на згради „Ултра“ 0/{len(todo)}")

        def finished(job, result):
            results[job] = result
            if on_points and result and not result.get("error"):
                pts = []
                for it in result.get("items") or ():
                    lo, hi = it.get("lo"), it.get("hi")
                    if lo and hi:
                        pts.append(((lo[0] + hi[0]) * 0.5, (lo[2] + hi[2]) * 0.5))
                if pts:
                    on_points(pts)
            if progress:
                progress(.1 + .35 * len(results) / len(todo), f"Подготовка на згради „Ултра“ {len(results)}/{len(todo)}")
                time.sleep(0)

        n = workers or max(1, min(10, len(todo), (os.cpu_count() or 2) - 1))
        if n > 1:
            import multiprocessing as mp
            from concurrent.futures import ProcessPoolExecutor, as_completed
            import sys
            main = sys.modules.get("__main__")
            mf = getattr(main, "__file__", None)
            try:
                if mf is not None:
                    del main.__file__                       # spawned workers must not re-run main.py (as modelpool.start)
                with ProcessPoolExecutor(n, mp_context=mp.get_context("spawn")) as ex:
                    jobs = {ex.submit(_bake_file, t[0], t[1]): t for t in todo}
                    for future in as_completed(jobs):
                        finished(jobs[future], future.result())
            except Exception as e:  # noqa: BLE001 - no worker processes here: bake on this one
                print(f"[ultra] worker processes failed ({e}); baking in this process")
                n = 1
            finally:
                if mf is not None:
                    main.__file__ = mf
        for job in todo:
            fn, bin_, idx = job
            if job not in results:
                finished(job, _bake_file(fn, bin_))
            r = results[job]
            if r.get("error"):
                print(f"[ultra] skipped {os.path.basename(fn)}: {r['error']}")
                continue
            with open(idx, "w", encoding="utf-8") as f:
                json.dump(r, f)
        print(f"[ultra] baked {len(todo)} asset file(s) in {time.perf_counter() - t0:.1f}s on {n} process(es)")
    keep = {os.path.basename(p) for _f, b_, i_ in want for p in (b_, i_)}
    for old in os.listdir(cache):
        if old not in keep and not old.endswith(".tmp"):
            try:
                os.remove(os.path.join(cache, old))
            except OSError:
                pass
    out = []
    for i, (_fn, bin_, idx) in enumerate(want):
        if progress and i % 16 == 0:
            progress(read_start + (.6 - read_start) * i / total_f, f"Вчитување на згради „Ултра“ {i}/{len(want)}")
            time.sleep(0)
        if not os.path.isfile(bin_):
            continue
        try:
            with open(idx, encoding="utf-8") as f:
                items = json.load(f).get("items") or []
                for item in items:
                    item["source"] = _fn
                    if str(item.get("id")).startswith("osm_market_"):
                        asset, = json.loads(Path(_fn).with_name("manifest.json").read_bytes())
                        item["market"] = asset["market"]
                out.append((bin_, items))
        except Exception as e:  # noqa: BLE001
            print(f"[ultra] cache index unreadable ({e}): {idx}")
    return out


class _Virtual:
    """World.mesh_arrays for (chunk, material) arrays that hold Ultra buildings: the original arrays with the replaced
    buildings collapsed, then the cached Ultra meshes, read from their memory-mapped cache file and lifted onto the terrain
    only when something asks (the streamer bakes the chunk, LOD captures ...).  A few assembled chunks are kept."""

    def __init__(self, world):
        import threading
        from collections import OrderedDict
        self.w, self.entries, self.maps, self.lru, self.lock = world, {}, {}, OrderedDict(), threading.Lock()

    def add(self, orig, hides, adds, hide_boxes=()):
        off = VIRTUAL + len(self.entries)
        self.entries[off] = (orig, hides, adds, tuple(hide_boxes))
        return off

    def _map(self, path):
        with self.lock:
            m = self.maps.get(path)
            if m is not None:
                return m
        m = np.memmap(path, dtype=np.uint8, mode="r")
        with self.lock:
            if len(self.maps) >= 64:
                self.maps.pop(next(iter(self.maps)))
            self.maps[path] = m
        return m

    def evict(self, offs):
        with self.lock:
            for off in offs:
                self.lru.pop(off, None)

    def _binary(self, item, target=None):
        _k, path, o, n, offset = item
        mm = self._map(path)
        dx, base, dz = offset
        local = np.frombuffer(mm,np.float32,n*3,o).reshape(n,3)
        pos = np.add(local, np.array((dx,base or 0,dz),np.float32),out=target)
        if base is None:                                    # paving: heights over the terrain of this very world
            pos[:, 1] += self.w.th_v(pos[:, 0], pos[:, 2])
        uv = np.frombuffer(mm,np.float32,n*2,o+n*12).reshape(n,2)
        col = np.frombuffer(mm,np.uint8,n*4,o+n*20).reshape(n,4)
        return pos, uv, col

    def _mask_boxes(self, pos, hide_boxes):
        """Collapse the built-in triangles centred in a box (x0, y0, z0, x1, y1, z1), or over a map outline
        ((x, z) ring) more than `above` metres over the terrain, so the ground and roads under it stay."""
        if not hide_boxes or len(pos) < 3:
            return
        n_tris = len(pos) // 3
        tris = pos[:n_tris * 3].reshape(n_tris, 3, 3)
        ctr = tris.mean(axis=1)
        mask = np.zeros(n_tris, dtype=bool)
        for box in hide_boxes:
            if isinstance(box, dict):
                import shapely as sh
                inside = np.flatnonzero(sh.contains_xy(sh.Polygon(box["ring"]), ctr[:, 0], ctr[:, 2]))
                mask[inside[ctr[inside, 1] > self.w.th_v(ctr[inside, 0], ctr[inside, 2]) + box["above"]]] = True
                continue
            x0, y0, z0, x1, y1, z1 = box
            mask |= (
                (ctr[:, 0] >= x0) & (ctr[:, 0] <= x1) &
                (ctr[:, 1] >= y0) & (ctr[:, 1] <= y1) &
                (ctr[:, 2] >= z0) & (ctr[:, 2] <= z1)
            )
        if mask.any():
            tris[mask] = 0

    def capture(self, off, start, count):
        """Read one LOD span without assembling or evicting whole streamed chunks."""
        orig, hides, adds, hide_boxes = self.entries[off]
        cursor = orig[1] if orig else 0
        if start+count <= cursor:
            arrays = self.w.mesh_arrays(*orig)
            pos, uv, col = (a[start:start+count].copy() for a in arrays)
            for i, n in hides:
                if i < start+count and i+n > start:
                    pos[max(0,i-start):i+n-start] = 0
            if hide_boxes:
                self._mask_boxes(pos, hide_boxes)
            return pos, uv, col
        for item in adds:
            n = item[3] if item[0] == "bin" else len(item[1][0])
            if cursor == start and count == n:
                if item[0] == "bin":
                    pos, uv, col = self._binary(item)
                    return pos, uv.copy(), col.copy()
                return item[1]
            cursor += n
        # A combined span (e.g. facade and skirt) can cross source boundaries.
        return tuple(a[start:start+count].copy() for a in self.get(off))

    def get(self, off):
        with self.lock:
            hit = self.lru.get(off)
            if hit is not None:
                self.lru.move_to_end(off)
                return hit
        orig, hides, adds, hide_boxes = self.entries[off]
        # Write translated vertices straight into the final contiguous streams.
        # A large hall no longer needs a second full set of temporary positions.
        cursor = orig[1] if orig is not None else 0
        counts = [a[3] if a[0] == "bin" else len(a[1][0]) for a in adds]
        total = cursor + sum(counts)
        pos = np.empty((total,3),np.float32)
        uv = np.empty((total,2),np.float32)
        col = np.empty((total,4),np.uint8)
        out = pos,uv,col
        if orig is not None:
            pos[:cursor],uv[:cursor],col[:cursor] = self.w.mesh_arrays(*orig)
            for start, count in hides:
                pos[start:min(cursor,start + count)] = 0
            if hide_boxes:
                self._mask_boxes(pos[:cursor], hide_boxes)
        for item, n in zip(adds,counts):
            dst = slice(cursor,cursor+n)
            if item[0] == "mem":
                pos[dst],uv[dst],col[dst] = item[1]
            else:
                _,uv[dst],col[dst] = self._binary(item,pos[dst])
            cursor += n
        with self.lock:
            self.lru[off] = out
            while len(self.lru) > 8:
                self.lru.popitem(last=False)
        return out


def edge_ground(world, a, b):
    """Sample each wall at metre intervals, including both ends and dips between corners."""
    delta = b - a
    steps = np.maximum(1, np.ceil(np.linalg.norm(delta, axis=1)).astype(int))
    starts = np.cumsum(steps + 1) - steps - 1
    edge = np.repeat(np.arange(len(a)), steps + 1)
    t = (np.arange(len(edge)) - starts[edge]) / steps[edge]
    x, z = (a[edge] + delta[edge] * t[:, None]).T
    h = world.th_v(x, z)
    return np.minimum.reduceat(h, starts), np.maximum.reduceat(h, starts)


def ground_walls(world, pos, uv):
    """Standard baked facade quads (build_world.walls). Keep rooflines and party walls in place."""
    if not len(pos) or len(pos) % 6:
        return pos, uv
    q = pos.reshape(-1, 6, 3)
    v = uv.reshape(-1, 6, 2)[:, :, 1]
    wall = (v[:, 0] > 0) & (v[:, 2] == 0) & (q[:, 0, 1] == q[:, 1, 1]) & (q[:, 2, 1] > q[:, 0, 1])
    ids = np.flatnonzero(wall)
    if not len(ids):
        return pos, uv
    low, high = edge_ground(world, q[ids, 0, ::2], q[ids, 1, ::2])
    foot, top = q[ids, 0, 1], q[ids, 2, 1]
    # Do not fill intentionally open spans over carriageways or adjoining roofs.
    mask = (foot <= high + .35) & (high < top - .5)
    ids = ids[mask]
    if not len(ids):
        return pos, uv
    pos, uv = pos.copy(), uv.copy()
    bottom = np.minimum(foot[mask], low[mask] - .2)
    at = ids[:, None] * 6 + (0, 1, 3)
    pos[at, 1] = bottom[:, None]
    # End the lowest full tile at the uphill ground line, continuing below as a foundation.
    floors = v[ids, 0]
    uv[at, 1] = (floors * (top[mask] - bottom) / np.maximum(top[mask] - high[mask], 1.))[:, None]
    return pos, uv


def _skirt(ring, base, bottom):
    """Plinth from the walls' foot (base) down to the lowest ground under the footprint."""
    a, b = ring, np.roll(ring, -1, 0)
    n = len(a)
    A0 = np.column_stack([a[:, 0], np.full(n, bottom), a[:, 1]])
    B0 = np.column_stack([b[:, 0], np.full(n, bottom), b[:, 1]])
    B1 = np.column_stack([b[:, 0], np.full(n, base), b[:, 1]])
    A1 = np.column_stack([a[:, 0], np.full(n, base), a[:, 1]])
    pos = np.stack([A0, B0, B1, A0, B1, A1], 1).reshape(-1, 3).astype(np.float32)
    col = np.empty((len(pos), 4), np.uint8)
    col[:] = (88, 86, 83, 255)
    return pos, np.zeros((len(pos), 2), np.float32), col


def _open_porch(world, i, path):
    """Lead the walls of building i round an open porch: `path` runs from one point of an outline edge to another."""
    b = world.buildings[i]
    ring = [tuple(p) for p in b["ring"]]
    # Open halls use an enclosing cutout. As in _shape, the mesh supplies
    # their solid counters and piers. Splicing the cutout creates a phantom wall.
    if len(path) >= 3:
        import shapely as sh
        if sh.Polygon(path).contains_properly(sh.Polygon(ring)):
            world.open_shells = getattr(world,"open_shells",set()) | {i}
            return

    def off(k):
        p, e = np.array(ring[k]), np.subtract(ring[(k+1) % len(ring)], ring[k])
        return sum(abs(e[0]*(z-p[1])-e[1]*(x-p[0]))/(math.hypot(*e) or 1) + math.dist((x, z), p+e/2) for x, z in (path[0], path[-1]))
    k = min(range(len(ring)), key=off)
    if math.dist(ring[k], path[0]) > math.dist(ring[k], path[-1]):
        path = path[::-1]
    b["ring"] = ring[:k+1]+path+ring[k+1:]
    world.porches = {**getattr(world, "porches", {}), i: tuple(path)}


def _matches(world, assets, progress=None):
    """Match the map footprint first, then require mutual best overlap with a single baked shell."""
    import shapely as sh

    buildings = world.buildings
    bounds = np.asarray([b["bb"] for b in buildings])
    shells = [(ck, ri, spans, (lo[0], lo[2], hi[0], hi[2]))
              for ck, ch in world.chunks.items() for ri, (lo, hi, spans) in enumerate(ch.get("lod", ()))]
    if not buildings or not shells:
        return
    footprints = sh.STRtree(sh.box(*bounds.T))
    meshes = sh.STRtree(sh.box(*np.asarray([s[3] for s in shells]).T))

    def best(box, tree):
        ids = tree.query(box)
        if not len(ids):
            return None
        boxes = tree.geometries[ids]
        overlap = sh.area(sh.intersection(box, boxes))
        scores = overlap / (box.area + sh.area(boxes) - overlap)
        top = scores.max()
        if top >= 0.35 and np.count_nonzero(scores >= top - 0.05) == 1:
            return int(ids[scores.argmax()])

    for k, (path, item) in enumerate(assets):
        if progress and k % 4 == 0:
            progress(.7 + .3 * k / len(assets), f"Поставување згради „Ултра“ {k}/{len(assets)}")
        source = sh.Polygon(item["ring"])
        box = np.array(source.bounds)
        candidates = []
        for i in footprints.query(sh.box(*box)):
            # building_move translates the whole ring by at most half its projected
            # length, or clips the original polygon when no move fits.
            target = sh.Polygon(buildings[i]["ring"])
            delta = bounds[i] - box
            dx, dz = delta[:2]
            distance = math.hypot(dx, dz)
            if np.max(abs(delta[:2] - delta[2:])) < 0.01 and distance <= math.hypot(*(box[2:] - box[:2])) / 2:
                shifted = sh.Polygon(np.asarray(item["ring"]) + (dx, dz))
                if shifted.hausdorff_distance(target) < 0.01:
                    candidates.append((distance, int(i), dx, dz))
                    continue
            if target.area >= source.area / 10 and source.buffer(0.01).covers(target) and (
                    target.area >= source.area / 2 or
                    target.boundary.intersection(source.boundary.buffer(0.01)).length > target.length / 3):
                candidates.append((math.inf, int(i), 0., 0.))
        candidates.sort()
        if not candidates or (len(candidates) > 1 and candidates[0][0] == candidates[1][0]):
            continue
        _, i, dx, dz = candidates[0]
        j = best(footprints.geometries[i], meshes)
        if j is not None and best(meshes.geometries[j], footprints) == i:
            yield path, item, i, dx, dz, shells[j][:3]


def _replace_posts(world, meta):
    """Take away the colliders and lamps of the built-in structures a freestanding asset replaces, and add its own."""
    import shapely as sh
    rings = [sh.Polygon(area["ring"]) for area in meta.get("hide") or ()]
    drop = meta.get("dropPosts") or ()

    if (rings or drop) and hasattr(world, "posts"):
        bounds = [r.bounds for r in rings] + [(x-r, z-r, x+r, z+r) for x, z, r in drop]
        left, top, right, bottom = zip(*bounds)
        x0, z0, x1, z1 = min(left), min(top), max(right), max(bottom)

        def gone(p):
            px, pz = p[:2]
            if not (x0 <= px <= x1 and z0 <= pz <= z1):
                return False
            return (any(math.hypot(px - x, pz - z) < r for x, z, r in drop) or
                    any(sh.contains_xy(r, px, pz) for r in rings))

        world.posts = [p for p in world.posts if not gone(p)]
        world.lamps = [p for p in world.lamps if not gone(p)]
    if meta.get("solids"):
        if not isinstance(world.posts, list):
            world.posts = list(world.posts)
        world.posts.extend((*p, "solid") for p in meta["solids"])


def bridge_decks(folder=DIR):
    """Walkable decks [{"ring", "deck": [[x, z, height, half width], ...]}] of the installed Ultra bridges.
    The traffic workers need them too, so they are read from the manifests and not from the applied records."""
    out = []
    podium = None
    paving = None
    for path in sorted(glob.glob(os.path.join(folder, "osm_square_*", "manifest.json"))) if enabled() else ():
        with open(path, encoding="utf-8") as f:
            asset, = json.load(f)
        if asset.get("osm") == "osm_square_skenderbeg_paving":
            # This mesh is all walking surface, including the sloped western approach.
            # The podium also contains furniture and vertical walls, so don't use it.
            try:
                raw = Path(path).with_name(asset["name"]).read_bytes()
                pos, normals, _, idx, _, _ = _geometry(raw, asset)
                paving = _place(asset, pos, normals)[0][idx].tobytes()
            except (OSError, ValueError) as exc:
                print(f"[ultra] Skenderbeg paving unavailable: {exc}")
        if asset.get("osm") == "osm_square_skenderbeg_podium":
            podium = asset
            continue
        if asset.get("deck"):
            out.append({"ring": asset["hide"][0]["ring"] if asset.get("hide") else (), "deck": asset["deck"]})
        out += [{"ring": (), "deck": deck} for deck in asset.get("decks", ())]       # of a moored ship
    if podium:
        spans = [podium["deck"], *podium["decks"]]
        if paving:
            # Only keep the actual stair flights. Wide horizontal path strips cut across the stairwells.
            spans = [[a, b] for span in spans for a, b in zip(span, span[1:]) if a[2] != b[2]]
        out += [{"ring": (), "deck": span} for span in spans]
        if paving:
            out.append({"ring": podium["hide"][0]["ring"], "deck": (), "paving": paving})
    return out


def paved(folder=DIR):
    """Manifests of the squares laid with Ultra paving (src/paving.py): the traffic workers need their heights too."""
    out = []
    for path in sorted(glob.glob(os.path.join(folder, "osm_square_*", "manifest.json"))) if enabled() else ():
        with open(path, encoding="utf-8") as f:
            out += [a for a in json.load(f) if {"pave", "stairs", "bank", "dig", "open", "trees"} & a.keys()]
    return out


def _apply_records(world, records, sources, shapes, on_points=None):
    """Apply pre-matched Ultra building records into world chunks/LODs/roofs."""
    S = world.chunk
    hide, hide_boxes, extra, new_lods, gone = {}, {}, {}, {}, {}
    world.statue_sets = {}
    roofs = {}
    world.no_stairs = set()
    world.flags, world.jets, world.floods, world.terraces, world.wishes = [], [], [], [], []
    world.ultra_shapes, world.ultra_lamps = [], set()
    pts = []
    import istrail
    station_parts = istrail.HALLS | {istrail.DECK} | istrail.APPROACHES
    installed = {Path(sources[r[0]]).stem: Path(sources[r[0]]) for r in records if r[0] in sources}
    complete = station_parts <= installed.keys()
    stops = installed.keys() & istrail.STOPS.keys()
    if complete:
        stops.add(istrail.DECK)
    if stops:
        istrail.install(world, stops, installed, hide)
    n_done = 0
    for rec in records:
        name = Path(sources[rec[0]]).stem if rec[0] in sources else None
        if not complete and name in station_parts:
            continue
        bin_, mats, lo_it, hi_it, h_it, ring_list, i, dx, dz, ck, ri, spans, *tail = rec
        meta = tail[0] if tail else None
        is_market = isinstance(meta, dict) and "rows" in meta
        is_free = isinstance(meta, dict) and "elevationMode" in meta
        if i is not None and (i in roofs or i in getattr(world, "market_shells", ())):
            continue
        ring = np.asarray(ring_list, np.float64) + (dx, dz)
        x0, z0 = ring.min(0)
        x1, z1 = ring.max(0)
        pts.append(((x0 + x1) * 0.5, (z0 + z1) * 0.5))
        key = (math.floor((x0 + x1) / 2 / S), math.floor((z0 + z1) / 2 / S))
        tz = world.th_v(ring[:, 0], ring[:, 1])
        if name in istrail.HALLS:
            base = 0.
            world.rail_rings = getattr(world, "rail_rings", []) + [world.buildings[i]["ring"]]
        elif is_free:
            emode = meta["elevationMode"]
            if emode == "absolute":
                base = 0.0
            elif emode == "terrain_max":
                base = float(tz.max())
            elif emode == "terrain_min":
                base = float(tz.min())
            else:
                base = float(np.mean(tz))
        else:
            base = float(np.mean(tz))
        if i is not None and not is_market and not is_free and not (meta or {}).get("noSkirt"):
            low, high = edge_ground(world, ring, np.roll(ring, -1, 0))
            base = float(high.max())
            bottom = float(low.min()) - .3
        else:
            bottom = float(min(tz.min(), base)) - .3
        if bin_ in shapes:
            world.ultra_shapes.append((bin_, shapes[bin_], (dx, base, dz)))
        if meta:
            world.flags += [(x+dx, z+dz, y+base, h) for x, z, y, h in meta.get("flags") or ()]
            world.floods += [(x+dx, y+base, z+dz, r) for x, y, z, r in meta.get("floods") or ()]
            world.terraces += meta.get("terraces") or ()
            world.wishes += [(x+dx, z+dz, r0, r1, y+base) for x, z, r0, r1, y in meta.get("wishes") or ()]
            if meta.get("jets"):
                world.jets.append([(x+dx, y+base, z+dz, *rest) for x, y, z, *rest in meta["jets"]])
        if i is not None:
            gone.setdefault(ck, set()).add(ri)
        for mat, start, count in spans:
            hide.setdefault((ck, mat), []).append((start, count))
        if is_free:
            for hb in meta.get("hideBoxes") or ():
                bx0, by0, bz0, bx1, by1, bz1 = hb
                for cx in range(math.floor(bx0 / S), math.floor(bx1 / S) + 1):
                    for cz in range(math.floor(bz0 / S), math.floor(bz1 / S) + 1):
                        hide_boxes.setdefault(((cx, cz), MAT_SOLID), []).append(tuple(hb))
            for area in meta.get("hide") or ():
                xs, zs = zip(*area["ring"])
                for cx in range(math.floor(min(xs) / S), math.floor(max(xs) / S) + 1):
                    for cz in range(math.floor(min(zs) / S), math.floor(max(zs) / S) + 1):
                        hide_boxes.setdefault(((cx, cz), MAT_SOLID), []).append(area)
            _replace_posts(world, meta)
            for pier in meta.get("piers") or ():             # the nearest building becomes the wall of this part of the model
                c = np.mean(pier, 0)
                i = min(range(len(world.buildings)), key=lambda k: math.dist(np.mean(world.buildings[k]["ring"], 0), c))
                world.buildings[i]["ring"] = pier = [tuple(p) for p in pier]
                world.porches = {**getattr(world, "porches", {}), i: tuple(pier)}
                world.no_stairs.add(i)
            if meta.get("afloat"):
                world.flood(meta["afloat"])
            if meta.get("lamps") and hasattr(world, "lamps"):
                w_lamps = world.lamps
                for lp in meta["lamps"]:
                    lx, lz = float(lp[0]) + dx, float(lp[1]) + dz
                    world.ultra_lamps.add((lx, lz))          # (their posts are part of the model: assetshape.py)
                    if len(lp) >= 3:
                        w_lamps.append((lx, lz, float(lp[2]) + base))
                    else:
                        w_lamps.append((lx, lz))
        spans_ = {}
        for mat, (o, n) in mats.items():
            mat = int(mat)
            conform = is_free and meta["elevationMode"] == "conform"
            extra.setdefault((key, mat), []).append(("bin", bin_, o, n, (dx, None if conform else base, dz)))
            spans_[mat] = n
        want_skirt = (i is not None and not is_market and not (meta or {}).get("noSkirt")) or (is_free and meta.get("skirt"))
        if want_skirt and bottom < base - 0.05:
            sk = _skirt(ring, base, bottom)
            extra.setdefault((key, MAT_CONCW), []).append(("mem", sk))
            spans_[MAT_CONCW] = spans_.get(MAT_CONCW, 0) + len(sk[0])
        lo = (np.asarray(lo_it) + (dx, base, dz)).tolist()
        hi = (np.asarray(hi_it) + (dx, base, dz)).tolist()
        if want_skirt:
            lo[1] = min(lo[1], bottom)
        new_lods.setdefault(key, []).append((lo, hi, spans_))
        if is_market:
            if i is not None:
                world.market_shells.add(i)
                world.buildings[i]["h"] = h_it
            for x, z, angle, bays, small in meta["rows"]:
                world.market_rows.append((x+dx, z+dz, angle, bays, small))
                world.market_types.append(Path(sources[bin_]).stem.removeprefix("osm_market_"))
            for ring in meta.get("supplies", ()):
                world.market_supplies.append([(x+dx,z+dz) for x,z in ring])
        elif i is None:
            if not is_free:
                world.ultra_bays.add(ck)
        else:
            world.buildings[i]["h"] = h_it
            if meta and meta.get("porch") and not meta.get("walls"):
                _open_porch(world, i, [(x+dx, z+dz) for x, z in meta["porch"]])
            if meta and meta.get("walls"):                   # a whole new line of walls, e.g. behind a colonnade
                world.buildings[i]["ring"] = ring = [(x+dx, z+dz) for x, z in meta["walls"]]
                world.porches = {**getattr(world, "porches", {}), i: tuple(ring)}
            if meta and meta.get("gates"):
                world.gates = {**world.gates, i: [[(x+dx, z+dz) for x, z in g] for g in meta["gates"]]}
            if meta and meta.get("noStairs"):
                world.no_stairs.add(i)
                _replace_posts(world, {"solids": [(x, z, r, y0+base, y1+base) for x, z, r, y0, y1 in meta["solids"]]})
            roofs[i] = (bin_, mats[str(MAT_GLAZ)], base, hi[1], dx, dz)
        if is_free and ck.startswith("osm_square_") and meta.get("solids"):
            world.statue_sets[ck.removeprefix("osm_square_")] = meta["solids"]
        elif meta and meta.get("aek"):
            world.statue_sets["aek"] = [(x, z, r, y0+base, y1+base) for x, z, r, y0, y1 in meta["solids"]]
        n_done += 1
    if on_points and pts:
        on_points(pts)
    if not n_done:
        return 0
    virt = getattr(world, "_ultra", None)
    if virt is None:
        virt = world._ultra = _Virtual(world)
    virt.sources = {b: Path(src) for b, src in sources.items()}
    virt.fronts = {}
    ends = {}
    for ck_mat in set(hide) | set(hide_boxes) | set(extra):
        ck, mat = ck_mat
        ch = world.chunks.get(ck)
        if ch is None:
            ch = world.chunks[ck] = {"b": [], "a": [], "r": [], "wl": [], "rail": [], "t": [], "x": [], "m": {}, "bb": None}
        orig = ch["m"].get(mat)
        n0 = orig[1] if orig else 0
        adds = extra.get(ck_mat, [])
        n_add = sum(a[3] if a[0] == "bin" else len(a[1][0]) for a in adds)
        ends[ck_mat] = n0
        ch["m"][mat] = (virt.add(orig, hide.get(ck_mat, []), adds, hide_boxes.get(ck_mat, ())), n0 + n_add)
    for ck, recs in gone.items():                            # the replaced buildings' LOD records go ...
        ch = world.chunks[ck]
        ch["lod"] = [r for i, r in enumerate(ch.get("lod", ())) if i not in recs]
    for ck, items in new_lods.items():                       # ... the Ultra ones come in, spans in the appended part
        ch = world.chunks[ck]
        cursor = {}
        for lo, hi, counts in items:
            spans = []
            for mat, n in counts.items():
                st = ends[(ck, mat)] + cursor.get(mat, 0)
                spans.append((mat, st, n))
                cursor[mat] = cursor.get(mat, 0) + n
            ch.setdefault("lod", []).append((lo, hi, spans))
            if MAT_GLAZ in counts:
                virt.fronts.setdefault(ck,[]).append((lo[0]-12,lo[2]-12,hi[0]+12,hi[2]+12))
        bb = ch.get("bb")
        lo = np.min([r[0] for r in items], 0)
        hi = np.max([r[1] for r in items], 0)
        ch["bb"] = (float(lo[0]), float(lo[2]), float(hi[0]), float(hi[2]), float(hi[1])) if bb is None else (
            min(bb[0], float(lo[0])), min(bb[1], float(lo[2])), max(bb[2], float(hi[0])), max(bb[3], float(hi[2])), max(bb[4], float(hi[1])))
    world.ultra_roofs = roofs
    return n_done


def apply(world, folder=DIR, cache=CACHE, progress=None, on_points=None):
    """Replace the world's matching buildings with the cached Ultra models.  Only indexes are read here; vertex data
    streams in per chunk through World.mesh_arrays.  Returns the number replaced."""
    if not os.path.isdir(folder) or not getattr(world, "chunks", None):
        return 0
    for old in glob.glob(os.path.join(getattr(world, "path", "") or "", "start_ultra*.pkl")):
        try:                                                 # the earlier per-model meshes kept next to the world (eda36e5d)
            os.remove(old)
        except OSError:
            pass
    import startcache
    import threading
    inv = _folder_inventory(folder)
    if not inv:
        return 0
    # Fast cache hit: skip 646 JSON reads + Shapely STRtree polygon matching when assets & world are unchanged.
    cache_key = None
    if hasattr(world, "manifest_sig") and os.path.realpath(folder) == os.path.realpath(DIR) and os.path.realpath(cache) == os.path.realpath(CACHE):
        sig = world.manifest_sig()
        if sig:
            inv_sig = hashlib.sha1(repr((CODE_VERSION, inv)).encode()).hexdigest()
            cache_key = (hashlib.sha1(sig).hexdigest(), inv_sig, startcache.code_key(apply, bake, _matches, _skirt, _apply_records, _replace_posts))
            # Each world keeps its own file: a test world must not make the city match its models again.
            slot = "ultra_match" if os.path.basename(world.path) == "world" else "ultra_match_" + os.path.basename(world.path)
            cached = startcache.load_arrays(slot, cache_key)
            if isinstance(cached, tuple) and len(cached) == 4:
                records, sources, shapes, total_assets = cached
                if all(os.path.isfile(b) for b in sources):
                    if progress:
                        progress(.5, f"Вчитување згради „Ултра“ {len(records)}/{total_assets}")
                    n_done = _apply_records(world, records, sources, shapes, on_points=on_points)
                    world.ultra_key = cache_key
                    if progress:
                        progress(1., f"Обработени згради „Ултра“ {total_assets}/{total_assets}")
                    print(f"[ultra] {n_done} of {total_assets} asset buildings replaced (cached)")
                    return n_done

    files = bake(folder, cache, progress=progress, on_points=on_points)
    by_id = {}
    for bin_, items in files:                                # the same building in several files: the later file wins
        for it in items:
            by_id[it.get("id") or (bin_, len(by_id))] = (bin_, it)
    if not by_id:
        return 0
    if progress:
        progress(.6, "Споредба на зградите „Ултра“ со мапата")
    records = []
    batch_pts = []
    # Open bays and market aisles need no plinth across the entrance.
    shells = []
    for bin_, it in by_id.values():
        name = it["id"]
        if name in RETIRED:
            continue
        if "market" in it:
            if (max(abs(it["lo"][0]), abs(it["hi"][0])) > world.hx or
                    max(abs(it["lo"][2]), abs(it["hi"][2])) > world.hy):
                continue
            if it["market"]["replace"]:
                shells.insert(0, (bin_, it))
            else:
                records.append((bin_, it["mats"], it["lo"], it["hi"], it["h"], it["ring"],
                                None, 0, 0, name, None, (), it["market"]))
        elif "freestanding" in it:
            if (max(abs(it["lo"][0]), abs(it["hi"][0])) > world.hx or
                    max(abs(it["lo"][2]), abs(it["hi"][2])) > world.hy):
                continue
            records.append((bin_, it["mats"], it["lo"], it["hi"], it["h"], it["ring"],
                            None, 0, 0, name, None, (), it["freestanding"]))
        elif name in getattr(world, "wash_bays", {}):
            records.append((bin_, it["mats"], it["lo"], it["hi"], it["h"], it["ring"], None, 0, 0, name, None, ()))
        elif not str(name).startswith("osm_wash_"):
            shells.append((bin_, it))
    for bin_, it, i, dx, dz, (ck, ri, spans) in _matches(world, shells, progress):
        record = (bin_, it["mats"], it["lo"], it["hi"], it["h"], it["ring"], i, dx, dz, ck, ri, spans)
        tail = it.get("market") or {k: it[k] for k in ("noStairs", "noSkirt", "porch", "walls", "gates", "solids", "flags") if k in it}
        if it["id"] == "osm_229930501_AEK" and it.get("solids"):
            tail["aek"] = True
        records.append(record + (tail,) if tail else record)
        if on_points:
            r = it["ring"]
            xs = [p[0] for p in r]
            ys = [p[1] for p in r]
            batch_pts.append(((min(xs) + max(xs)) * 0.5 + dx, (min(ys) + max(ys)) * 0.5 + dz))
            if len(batch_pts) >= 12:
                on_points(batch_pts)
                batch_pts = []
    if on_points and batch_pts:
        on_points(batch_pts)
    sources = {bin_: it["source"] for bin_, it in by_id.values() if "source" in it}
    shapes = {bin_: it["shape"] for bin_, it in by_id.values() if "shape" in it}
    n_done = _apply_records(world, records, sources, shapes, on_points=None)
    if progress:
        progress(1., f"Обработени згради „Ултра“ {len(by_id)}/{len(by_id)}")
    if cache_key is not None and n_done:
        world.ultra_key = cache_key
        threading.Thread(target=startcache.save_arrays, args=(slot, cache_key, (records, sources, shapes, len(by_id))), daemon=True).start()
    print(f"[ultra] {n_done} of {len(by_id)} asset buildings replaced")
    return n_done
