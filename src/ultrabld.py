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

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR = os.path.join(ROOT, "assets", "buildings")
MAT_CONCW, MAT_GLAZ = 13, 17
PAINT_BASE = 0.88                                           # tools/build_world.py: kit colours are divided by it
SUN = np.array([-0.45, 0.80, -0.40])
SUN = SUN / np.linalg.norm(SUN)
VIRTUAL = 1 << 44                                           # mesh offsets at and above this are World._ultra (_Virtual) entries


def enabled():
    return os.environ.get("SK242_ULTRA_BLD", "1") != "0"


def _shade(nx, ny, nz):
    return np.clip(0.52 + 0.55 * np.maximum(0.0, nx * SUN[0] + ny * SUN[1] + nz * SUN[2]), 0.45, 1.12)


def _pip(x, z, ring):
    inside = False
    n = len(ring)
    for i in range(n):
        x0, z0 = ring[i]
        x1, z1 = ring[(i + 1) % n]
        if (z0 > z) != (z1 > z) and x < x0 + (z - z0) * (x1 - x0) / (z1 - z0):
            inside = not inside
    return inside


CODE_VERSION = 4
CACHE = os.path.join(ROOT, "data", "cache", "ultra")


def _key(path):
    stamps = [CODE_VERSION, os.path.abspath(path)]
    for f in (Path(path), Path(path).with_name("manifest.json")):
        if f.exists():
            st = f.stat()
            stamps.extend((st.st_size, st.st_mtime_ns))
    return hashlib.sha256(repr(stamps).encode()).hexdigest()[:20]


def _geometry(raw, asset):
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

    info = mesh["extras"]["nightLighting"]
    streams, indices = {}, []
    total = 0
    for prim in mesh["primitives"]:
        if prim.get("mode", 4) != 4:
            raise ValueError("expected triangle primitives")
        key = tuple(prim["attributes"][k] for k in ("POSITION", "NORMAL", "COLOR_0", info["attribute"]))
        if key not in streams:
            arrays = tuple(read(i, width) for i, width in zip(key, (3, 3, 3, 1)))
            if len(set(map(len, arrays))) != 1:
                raise ValueError("inconsistent vertex counts")
            streams[key] = (total, arrays)
            total += len(arrays[0])
        base, arrays = streams[key]
        part = read(prim["indices"], 1, (5123, 5125))
        if not len(part) or len(part) % 3 or part.max() >= len(arrays[0]):
            raise ValueError("invalid primitive indices")
        indices.append(part.astype(np.int64) + base if base else part)
    if not indices or sum(map(len, indices)) != 3 * asset["triangles"]:
        raise ValueError("inconsistent mesh counts")
    idx = indices[0] if len(indices) == 1 else np.concatenate(indices)
    if len(streams) == 1:
        pos, normals, rgb, lights = arrays
    else:
        groups = [a for _, a in streams.values()]
        pos, normals, rgb, lights = map(np.concatenate, zip(*groups))
    if info["version"] != 1 or lights.min() < 0 or lights.max() > info["count"] or (lights != np.floor(lights)).any():
        raise ValueError("invalid lighting IDs")
    return pos, normals, rgb, idx, lights, info["attribute"]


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
        pos, normals, rgb, idx, lights, channel = _geometry(path.read_bytes(), asset)
        pos, ring, shade = _place(asset, pos, normals)
        # Convert linear colours once for the game's display-space paint atlas.
        rgb = np.where(rgb <= 0.0031308, 12.92*rgb, 1.055*np.maximum(rgb, 0)**(1/2.4) - 0.055)
        col = np.full((len(pos), 4), 255, np.uint8)
        col[:, :3] = np.clip(rgb * shade[:, None] * (255 / PAINT_BASE), 0, 255)
        # No texture maps. Keep U on paint and encode light ID in a reserved V range.
        uv = np.empty((len(pos), 2), np.float32)
        uv[:, 0] = (0.85 if channel == "_FIXTURE_ID" else 0.65) + (int(asset["site"]["id"]) % 997) / 10000
        uv[:, 1] = -lights - 4096.5
        item = {"id": asset["osm"], "ring": ring.tolist(), "h": float(pos[:, 1].max()),
                "mats": {MAT_GLAZ: (0, len(idx))}, "lo": pos.min(0).tolist(), "hi": pos.max(0).tolist()}
        with open(out_bin + ".tmp", "wb") as f:
            for stream in (pos, uv, col):
                stream[idx].tofile(f)
        os.replace(out_bin + ".tmp", out_bin)
        return {"items": [item]}
    except Exception as exc:
        return {"error": str(exc), "items": []}


def bake(folder=DIR, cache=CACHE, workers=None):
    """Bring the binary cache up to date with the asset folder -> [(bin path, index)] in file order.  Only new or changed
    files are meshed, in parallel worker processes; cache files of assets that are gone are deleted."""
    files = sorted(glob.glob(os.path.join(folder, "**", "*.glb"), recursive=True))
    os.makedirs(cache, exist_ok=True)
    want, todo = [], []
    for fn in files:
        k = _key(fn)
        bin_, idx = os.path.join(cache, k + ".bin"), os.path.join(cache, k + ".json")
        want.append((fn, bin_, idx))
        if not (os.path.isfile(bin_) and os.path.isfile(idx)):
            todo.append((fn, bin_, idx))
    if todo:
        import time
        t0 = time.perf_counter()
        n = workers or max(1, min(6, len(todo), (os.cpu_count() or 2) - 1))
        if n > 1:
            import multiprocessing as mp
            from concurrent.futures import ProcessPoolExecutor
            import sys
            main = sys.modules.get("__main__")
            mf = getattr(main, "__file__", None)
            try:
                if mf is not None:
                    del main.__file__                       # spawned workers must not re-run main.py (as modelpool.start)
                with ProcessPoolExecutor(n, mp_context=mp.get_context("spawn")) as ex:
                    res = list(ex.map(_bake_file, [t[0] for t in todo], [t[1] for t in todo]))
            except Exception as e:  # noqa: BLE001 - no worker processes here: bake on this one
                print(f"[ultra] worker processes failed ({e}); baking in this process")
                n, res = 1, [_bake_file(t[0], t[1]) for t in todo]
            finally:
                if mf is not None:
                    main.__file__ = mf
        else:
            res = [_bake_file(t[0], t[1]) for t in todo]
        for (fn, _b, idx), r in zip(todo, res):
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
    for _fn, bin_, idx in want:
        if not os.path.isfile(bin_):
            continue
        try:
            with open(idx, encoding="utf-8") as f:
                out.append((bin_, json.load(f).get("items") or []))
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

    def add(self, orig, hides, adds):
        off = VIRTUAL + len(self.entries)
        self.entries[off] = (orig, hides, adds)
        return off

    def _map(self, path):
        m = self.maps.get(path)
        if m is None:
            m = self.maps[path] = np.memmap(path, dtype=np.uint8, mode="r")
        return m

    def get(self, off):
        with self.lock:
            hit = self.lru.get(off)
            if hit is not None:
                self.lru.move_to_end(off)
                return hit
        orig, hides, adds = self.entries[off]
        parts = []
        if orig is not None:
            pos, uv, col = (np.array(a) for a in self.w.mesh_arrays(*orig))
            for start, count in hides:
                pos[start:start + count] = 0                # degenerate triangles, as billboards.filter_furniture_mesh does
            parts.append((pos, uv, col))
        for item in adds:
            if item[0] == "mem":
                parts.append(item[1])
                continue
            _k, path, o, n, base = item
            mm = self._map(path)
            pos = np.frombuffer(mm[o:o + n * 12], np.float32).reshape(n, 3) + np.array([0.0, base, 0.0], np.float32)
            uv = np.frombuffer(mm[o + n * 12:o + n * 20], np.float32).reshape(n, 2)
            col = np.frombuffer(mm[o + n * 20:o + n * 24], np.uint8).reshape(n, 4)
            parts.append((pos, uv, col))
        out = tuple(np.concatenate([p[i] for p in parts]) for i in range(3))
        with self.lock:
            self.lru[off] = out
            while len(self.lru) > 24:
                self.lru.popitem(last=False)
        return out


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


def apply(world, folder=DIR, cache=CACHE):
    """Replace the world's matching buildings with the cached Ultra models.  Only indexes are read here; vertex data
    streams in per chunk through World.mesh_arrays.  Returns the number replaced."""
    if not os.path.isdir(folder) or not getattr(world, "chunks", None):
        return 0
    for old in glob.glob(os.path.join(getattr(world, "path", "") or "", "start_ultra*.pkl")):
        try:                                                 # the earlier per-model meshes kept next to the world (eda36e5d)
            os.remove(old)
        except OSError:
            pass
    files = bake(folder, cache)
    by_id = {}
    for bin_, items in files:                                # the same building in several files: the later file wins
        for it in items:
            by_id[it.get("id") or (bin_, len(by_id))] = (bin_, it)
    if not by_id:
        return 0
    S = world.chunk
    buildings = getattr(world, "buildings", ())
    mid = np.array([(sum(p[0] for p in r) / len(r), sum(p[1] for p in r) / len(r)) for r in (bd["ring"] for bd in buildings)],
                   np.float64).reshape(-1, 2)                # ring centres, once: only those inside an asset's box are tested
    hide, extra, new_lods, gone = {}, {}, {}, {}
    roofs = {}
    n_done = 0
    for bin_, it in by_id.values():
        ring = np.asarray(it["ring"], np.float64)
        x0, z0 = ring.min(0)
        x1, z1 = ring.max(0)
        key = (math.floor((x0 + x1) / 2 / S), math.floor((z0 + z1) / 2 / S))
        hit = []
        for cx in range(int(x0 // S) - 1, int(x1 // S) + 2):
            for cz in range(int(z0 // S) - 1, int(z1 // S) + 2):
                ch = world.chunks.get((cx, cz))
                for ri, (lo, hi, spans) in enumerate((ch or {}).get("lod", ())):
                    if ri in gone.get((cx, cz), ()):
                        continue
                    mx, mz = (lo[0] + hi[0]) / 2, (lo[2] + hi[2]) / 2
                    # A concave shell's centre can fall in its courtyard. Allow one
                    # metre on all four bounds for the baked facade and eaves.
                    same_box = max(abs(lo[0]-x0), abs(lo[2]-z0), abs(hi[0]-x1), abs(hi[2]-z1)) < 1.0
                    if same_box or (x0 <= mx <= x1 and z0 <= mz <= z1 and _pip(mx, mz, ring)):
                        hit.append(((cx, cz), ri, spans))
        if not hit:
            continue
        tz = world.th_v(ring[:, 0], ring[:, 1])
        base = float(np.mean(tz))
        bottom = float(min(tz.min(), base)) - 0.3
        for ck, ri, spans in hit:
            gone.setdefault(ck, set()).add(ri)
            for mat, start, count in spans:
                hide.setdefault((ck, mat), []).append((start, count))
        spans_ = {}
        for mat, (o, n) in it["mats"].items():
            mat = int(mat)
            extra.setdefault((key, mat), []).append(("bin", bin_, o, n, base))
            spans_[mat] = n
        if bottom < base - 0.05:
            sk = _skirt(ring, base, bottom)
            extra.setdefault((key, MAT_CONCW), []).append(("mem", sk))
            spans_[MAT_CONCW] = spans_.get(MAT_CONCW, 0) + len(sk[0])
        lo = [it["lo"][0], it["lo"][1] + base, it["lo"][2]]
        hi = [it["hi"][0], it["hi"][1] + base, it["hi"][2]]
        new_lods.setdefault(key, []).append((lo, hi, spans_))
        for i in np.flatnonzero((mid[:, 0] >= x0) & (mid[:, 0] <= x1) & (mid[:, 1] >= z0) & (mid[:, 1] <= z1)).tolist():
            footprint = np.asarray(buildings[i]["ring"])
            same_box = (np.allclose(footprint.min(0), (x0, z0), atol=0.1, rtol=0) and
                        np.allclose(footprint.max(0), (x1, z1), atol=0.1, rtol=0))
            if same_box or _pip(mid[i, 0], mid[i, 1], ring):             # collision / roof landing: the Ultra height
                buildings[i]["h"] = it["h"]
                roofs[i] = (bin_, it["mats"][str(MAT_GLAZ)], base, hi[1])
        n_done += 1
    if not n_done:
        return 0
    virt = getattr(world, "_ultra", None)
    if virt is None:
        virt = world._ultra = _Virtual(world)
    ends = {}
    for ck_mat in set(hide) | set(extra):
        ck, mat = ck_mat
        ch = world.chunks.get(ck)
        if ch is None:
            ch = world.chunks[ck] = {"b": [], "a": [], "r": [], "wl": [], "rail": [], "t": [], "x": [], "m": {}, "bb": None}
        orig = ch["m"].get(mat)
        n0 = orig[1] if orig else 0
        adds = extra.get(ck_mat, [])
        n_add = sum(a[3] if a[0] == "bin" else len(a[1][0]) for a in adds)
        ends[ck_mat] = n0
        ch["m"][mat] = (virt.add(orig, hide.get(ck_mat, []), adds), n0 + n_add)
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
        bb = ch.get("bb")
        lo = np.min([r[0] for r in items], 0)
        hi = np.max([r[1] for r in items], 0)
        ch["bb"] = (float(lo[0]), float(lo[2]), float(hi[0]), float(hi[2]), float(hi[1])) if bb is None else (
            min(bb[0], float(lo[0])), min(bb[1], float(lo[2])), max(bb[2], float(hi[0])), max(bb[3], float(hi[2])), max(bb[4], float(hi[1])))
    world.ultra_roofs = roofs
    print(f"[ultra] {n_done} of {len(by_id)} asset buildings replaced")
    return n_done
