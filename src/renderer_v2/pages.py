"""Indexed visual pages. Keep source geometry separate from game collision."""
from dataclasses import dataclass
import json
import os
import struct
from pathlib import Path
import numpy as np


TIERS = {"ultra": 0, "high": .06, "medium": .18, "low": .54}


def corner_file(root, stamp, level):
    # The low grid now nests exactly three medium cells. Ignore earlier .45 m tables.
    label = "low54" if level == "low" else level
    return root / "data/cache/v2/corners" / f"{stamp}-{label}.npy"


def visual_tier(virtual, off, arrays, tier):
    """Reindex only the streamed visual copy. Collision, stair and capture spans stay intact."""
    if isinstance(tier, str) and tier not in ("high", "medium", "low"):
        return arrays
    original, _, additions = virtual.entries[off]
    cursor = original[1] if original else 0
    chunks = [np.arange(cursor, dtype=np.uint32)]
    for index, item in enumerate(additions):
        if item[0] != "bin":
            return arrays
        _, path, _, count, _ = item
        level = tier if isinstance(tier, str) else tier[index]
        if level == "ultra":
            chunks.append(np.arange(cursor, cursor+count, dtype=np.uint32))
            cursor += count
            continue
        lookup = corner_file(Path(__file__).resolve().parents[2], Path(path).stem, level)
        try:
            source = getattr(virtual, "sources", {}).get(path)
            if source and not lookup.exists():
                _, corners = reduce_page(read_source(source), TIERS[level], with_corners=True)
                lookup.parent.mkdir(parents=True, exist_ok=True)
                tmp = lookup.with_suffix(f".{os.getpid()}.partial")
                with tmp.open("wb") as stream:
                    np.save(stream, corners, allow_pickle=False)
                tmp.replace(lookup)
            ids = np.load(lookup, allow_pickle=False)
            if (ids.ndim != 1 or ids.dtype != np.uint32 or not ids.size or ids.size % 3 or
                    ids.size > count or ids.max() >= count):
                raise ValueError("invalid corner references")
        except (OSError, EOFError, ValueError, KeyError, IndexError):
            ids = np.arange(count, dtype=np.uint32)
        chunks.append(ids + cursor)
        cursor += count
    if cursor != len(arrays[0]):
        return arrays
    indices = np.concatenate(chunks)
    return tuple(a[indices] for a in arrays)


@dataclass(frozen=True)
class Page:
    position: np.ndarray
    normal: np.ndarray
    uv: np.ndarray
    color: np.ndarray
    feature: np.ndarray
    material: np.ndarray
    indices: np.ndarray
    surfaces: np.ndarray

    def validate(self):
        n = len(self.position)
        for values, width in ((self.position, 3), (self.normal, 3), (self.uv, 2), (self.color, 3)):
            if values.shape != (n, width) or not np.isfinite(values).all():
                raise ValueError("invalid attribute")
        if self.indices.ndim != 2 or self.indices.shape[1] != 3 or not len(self.indices):
            raise ValueError("invalid topology")
        if self.indices.dtype.kind != "u" or self.indices.max() >= n:
            raise ValueError("index outside page")
        if self.feature.shape != (n,) or self.material.shape != (n,) or self.material.max() >= len(self.surfaces):
            raise ValueError("invalid surface table")
        for field in (self.feature, self.material):
            if np.any(np.ptp(field[self.indices], axis=1)):
                raise ValueError("mixed triangle identity")
        return self

    def save(self, path, digest):
        self.validate()
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_suffix(".partial")
        with temp.open("wb") as stream:
            np.savez_compressed(stream, schema=1, digest=digest, **vars(self))
        temp.replace(path)

    @classmethod
    def load(cls, path, digest):
        with np.load(path, allow_pickle=False) as data:
            if data["schema"] != 1 or data["digest"] != digest:
                raise ValueError("obsolete page")
            return cls(**{name: data[name] for name in cls.__annotations__}).validate()


def read_source(path):
    import ultrabld
    asset, = json.loads(path.with_name("manifest.json").read_text(encoding="utf-8"))
    raw = path.read_bytes()
    # Existing validator checks manifest digest, node transforms, indices and lighting.
    *_, channel = ultrabld._geometry(raw, asset)
    size, = struct.unpack_from("<I", raw, 12)
    doc = json.loads(raw[20:20 + size])
    payload = memoryview(raw)[28 + size:]

    def read(index, width):
        a = doc["accessors"][index]
        view = doc["bufferViews"][a["bufferView"]]
        dtype = np.dtype({5126: "<f4", 5125: "<u4", 5123: "<u2"}[a["componentType"]])
        stride = width * dtype.itemsize
        offset = a.get("byteOffset", 0)
        if (a["type"] != {1: "SCALAR", 2: "VEC2", 3: "VEC3"}[width] or
                offset + a["count"] * stride > view["byteLength"] or "sparse" in a or
                view.get("byteStride", stride) != stride or view["buffer"] != 0):
            raise ValueError("unsupported vertex layout")
        return np.frombuffer(payload, dtype, a["count"] * width,
                             view.get("byteOffset", 0) + offset).reshape(-1, width)

    rows, faces, base = [], [], 0
    for prim in doc["meshes"][0]["primitives"]:
        attributes = prim["attributes"]
        used, local = np.unique(read(prim["indices"], 1).ravel(), return_inverse=True)
        values = [read(attributes[k], w)[used] for k, w in
                  (("POSITION", 3), ("NORMAL", 3), ("TEXCOORD_0", 2), ("COLOR_0", 3))]
        ids = read(attributes[channel], 1)[used, 0].astype(np.uint32) if channel else np.zeros(len(used), np.uint32)
        rows.append((*values, ids, np.full(len(used), prim["material"], np.uint16)))
        faces.append(local.reshape(-1, 3) + base)
        base += len(used)
    surfaces = []
    for m in doc["materials"]:
        p = m.get("pbrMetallicRoughness", {})
        surfaces.append((p.get("roughnessFactor", 1), p.get("metallicFactor", 1),
                         float(channel == "_FIXTURE_ID"), *p.get("baseColorFactor", [1]*4)[:3]))
    return Page(*(np.concatenate(x) for x in zip(*rows)), np.concatenate(faces).astype(np.uint32),
                np.array(surfaces, np.float32)).validate()


def reduce_page(page, spacing, *, with_corners=False):
    """Conservative grid clustering. Keep all openings, extreme planes and surface seams."""
    if spacing == 0:
        return (page, np.arange(page.indices.size, dtype=np.uint32)) if with_corners else page
    p = page.position
    fixed = (page.feature > 0) | np.any((p == p.min(0)) | (p == p.max(0)), axis=1)
    keys = np.column_stack((np.rint(p / spacing), np.rint(page.normal * 8),
                            np.rint(page.color * 64), page.material, fixed * (np.arange(len(p)) + 1)))
    _, first, remap = np.unique(keys.astype(np.int32), axis=0, return_index=True, return_inverse=True)
    tri = remap.ravel()[page.indices]
    a, b, c = tri.T
    tri = tri[(a != b) & (b != c) & (a != c)]
    used, idx = np.unique(tri.ravel(), return_inverse=True)
    keep = first[used]
    reduced = Page(*(x[keep] for x in (p, page.normal, page.uv, page.color, page.feature, page.material)),
                   idx.reshape(-1, 3).astype(np.uint32), page.surfaces).validate()
    if not with_corners:
        return reduced
    corners = np.empty(len(p), np.uint32)
    corners[page.indices.ravel()] = np.arange(page.indices.size, dtype=np.uint32)
    return reduced, corners[keep][reduced.indices.ravel()]
