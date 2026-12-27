"""Shared real-world terrain & bridge-deck sampler for Centar Ultra freestanding assets.

Loads the built game world (data/cache/world, lean=True) once so every freestanding bridge,
quay, staircase, plaza, park, fountain, statue, tree, lamp, and Vardar galleon bakes its
vertices directly onto the exact runtime ground_y(x, z) / deck_h(x, z) / th_v(x, z) using
elevationMode="absolute" — eliminating floating, underground burial, and collision mismatch.
"""
import hashlib
import json
import math
from pathlib import Path
import struct
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

import world as world_mod  # noqa: E402
import ultrabld  # noqa: E402

WORLD_DIR = ROOT / "data" / "cache" / "world"
_CACHE = {}


class SquareTerrain:
    """Thin cached wrapper around World(lean=True) for exact runtime terrain & bridge queries."""

    def __init__(self, world_dir=WORLD_DIR):
        self.w = world_mod.World(str(world_dir), lean=True)

    def gy(self, x, z):
        """Exact walkable ground surface height (terrain + asphalt/pavement build-up)."""
        return float(self.w.ground_y(float(x), float(z)))

    def th(self, x, z):
        """Raw terrain / riverbed height."""
        return float(self.w.th_v(np.array([float(x)]), np.array([float(z)]))[0])

    def deck(self, x, z):
        """Exact bridge deck collision height, falling back cleanly to ground_y."""
        dh = self.w.deck_h(float(x), float(z))
        if dh is not None:
            return float(dh)
        return self.gy(x, z)

    def surf(self, x, z):
        """Surface mask: 0=ground, 1=water, 2=bridge, 3=road."""
        return int(self.w.surface(float(x), float(z)))

    def gy_batch(self, xs, zs):
        """Vectorized ground_y lookup (fast enough for 50k+ vertices)."""
        out = np.empty(len(xs), np.float32)
        fn = self.w.ground_y
        for i in range(len(xs)):
            out[i] = fn(float(xs[i]), float(zs[i]))
        return out

    def surf_batch(self, xs, zs):
        out = np.empty(len(xs), np.int8)
        fn = self.w.surface
        for i in range(len(xs)):
            out[i] = fn(float(xs[i]), float(zs[i]))
        return out


def get_terrain() -> SquareTerrain:
    if "t" not in _CACHE:
        _CACHE["t"] = SquareTerrain()
    return _CACHE["t"]


def _en_to_world(east, north):
    """Inverse of square_kit.world_to_en (exact match to ultrabld._place)."""
    import geo
    PROJ_LAT = 42.0
    PROJ_LON = 21.43
    PROJ_RAD = 6378137.0
    COS_PROJ = math.cos(math.radians(PROJ_LAT))
    lat = PROJ_LAT + math.degrees(north / PROJ_RAD)
    lon = PROJ_LON + math.degrees(east / (PROJ_RAD * COS_PROJ))
    wx = (lon - geo.LON0) * geo.M_LON
    wz = (geo.LAT0 - lat) * geo.M_LAT
    return float(wx), float(wz)


def conform_freestanding_glb(folder_name: str, mode: str = "vertex", lift: float = 0.03,
                             skip_water: bool = True, skip_roads: bool = False):
    """Conform an existing freestanding Ultra GLB + manifest to exact runtime terrain height.

    mode:
      - "vertex": shifts every vertex Y by ground_y(wx, wz) + lift (ideal for plazas, paving, parks, greenery)
      - "center": shifts entire mesh by ground_y(cx, cz) + lift (ideal for level fountains/monuments with skirts)
    """
    t = get_terrain()
    folder = ROOT / "assets" / "buildings" / folder_name
    mpath = folder / "manifest.json"
    if not mpath.exists():
        print(f"[conform] SKIP missing {folder_name}")
        return
    assets = json.loads(mpath.read_text(encoding="utf-8"))
    asset = assets[0]
    if not asset.get("freestanding"):
        print(f"[conform] SKIP non-freestanding {folder_name}")
        return

    glb_path = folder / asset["name"]
    raw = glb_path.read_bytes()
    # Parse GLB JSON + BIN chunks
    magic, ver, total_len = struct.unpack_from("<III", raw, 0)
    assert magic == 0x46546C67
    jlen, jtype = struct.unpack_from("<II", raw, 12)
    gltf = json.loads(raw[20:20 + jlen].decode("utf-8"))
    bin_off = 20 + jlen
    blen, btype = struct.unpack_from("<II", raw, bin_off)
    bin_data = bytearray(raw[bin_off + 8:bin_off + 8 + blen])

    cx, cz = _en_to_world(asset["site"]["x"], asset["site"]["north"])
    was_abs = (asset.get("elevationMode") == "absolute")
    # If already conformed once to absolute, undo would require original; skip double-shifting!
    if was_abs and asset.get("terrainConformed"):
        print(f"[conform] already conformed: {folder_name}")
        return

    center_gy = t.gy(cx, cz)
    # Process every primitive's POSITION accessor in-place
    for mesh in gltf.get("meshes", []):
        for prim in mesh.get("primitives", []):
            pos_idx = prim["attributes"]["POSITION"]
            acc = gltf["accessors"][pos_idx]
            bv = gltf["bufferViews"][acc["bufferView"]]
            off = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
            cnt = acc["count"]
            verts = np.frombuffer(bin_data, dtype=np.float32, count=cnt * 3, offset=off).reshape(cnt, 3).copy()
            if mode == "center":
                verts[:, 1] += (center_gy + lift)
            else:
                wx = cx + verts[:, 0]
                wz = cz + verts[:, 2]
                gys = t.gy_batch(wx, wz)
                if skip_water or skip_roads:
                    surfs = t.surf_batch(wx, wz)
                    # Collapse any flat paving triangle that falls into river water (surf==1) or roads (if requested)
                    bad = np.zeros(cnt, dtype=bool)
                    if skip_water:
                        bad |= (surfs == 1)
                    if skip_roads:
                        bad |= (surfs == 3)
                    if bad.any() and "indices" in prim:
                        iacc = gltf["accessors"][prim["indices"]]
                        ibv = gltf["bufferViews"][iacc["bufferView"]]
                        ioff = ibv.get("byteOffset", 0) + iacc.get("byteOffset", 0)
                        idtype = np.uint32 if iacc["componentType"] == 5125 else np.uint16
                        idxs = np.frombuffer(bin_data, dtype=idtype, count=iacc["count"], offset=ioff).reshape(-1, 3).copy()
                        tri_bad = bad[idxs].any(axis=1)
                        if tri_bad.any():
                            # Collapse bad triangles cleanly to zero area
                            idxs[tri_bad, 1] = idxs[tri_bad, 0]
                            idxs[tri_bad, 2] = idxs[tri_bad, 0]
                            bin_data[ioff:ioff + idxs.nbytes] = idxs.tobytes()
                verts[:, 1] += (gys + lift)
            # Write updated positions & min/max back
            bin_data[off:off + verts.nbytes] = verts.tobytes()
            acc["min"] = verts.min(axis=0).tolist()
            acc["max"] = verts.max(axis=0).tolist()

    # Re-pack GLB
    jb = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    while len(jb) % 4:
        jb += b" "
    while len(bin_data) % 4:
        bin_data += b"\x00"
    new_len = 12 + 8 + len(jb) + 8 + len(bin_data)
    out = bytearray()
    out += struct.pack("<III", 0x46546C67, 2, new_len)
    out += struct.pack("<II", len(jb), 0x4E4F534A)
    out += jb
    out += struct.pack("<II", len(bin_data), 0x004E4942)
    out += bin_data
    raw_new = bytes(out)
    glb_path.write_bytes(raw_new)

    # Update manifest: elevationMode="absolute", adjust lamps to exact world ground Y
    asset["elevationMode"] = "absolute"
    asset["terrainConformed"] = True
    asset["bytes"] = len(raw_new)
    asset["sha256"] = hashlib.sha256(raw_new).hexdigest()
    if asset.get("lamps"):
        new_lamps = []
        for lp in asset["lamps"]:
            lx, lz = float(lp[0]), float(lp[1])
            new_lamps.append([lx, lz, round(t.gy(lx, lz), 2)])
        asset["lamps"] = new_lamps
    mpath.write_text(json.dumps(assets, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[conform] {folder_name}: mode={mode}, elevationMode=absolute, center_gy={center_gy:.2f}m")


def conform_all_plazas():
    """Conform all existing freestanding plazas, promenades, parks, fountains & statues to real game terrain."""
    targets = [
        ("osm_square_warrior_fountain", "center", 0.0, False, False),
        ("osm_square_floor_fountain", "center", 0.02, False, False),
        ("osm_square_plaza_paving", "vertex", 0.04, True, False),
        ("osm_square_promenades_ext", "vertex", 0.04, True, True),
        ("osm_square_statues_north", "vertex", 0.0, True, False),
        ("osm_square_statues_south", "vertex", 0.0, True, False),
        ("osm_square_philip_ii_plaza", "vertex", 0.04, True, True),
        ("osm_square_zena_borec_park", "vertex", 0.04, True, True),
        ("osm_square_perimeter_greenery", "vertex", 0.0, True, True),
    ]
    for name, mode, lift, sw, sr in targets:
        conform_freestanding_glb(name, mode=mode, lift=lift, skip_water=sw, skip_roads=sr)


if __name__ == "__main__":
    conform_all_plazas()
