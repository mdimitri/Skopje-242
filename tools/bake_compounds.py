"""Bake the police stations' and army barracks' layout (fences, gates, bunkers, parked vehicles) into a built world:
writes <world>/compounds.json, which the game loads instead of placing them itself, so every player has the same layout.
The world manifest fingerprints its inputs so an unchanged layout can be copied from the preceding build.

    python tools/bake_compounds.py [--world data/cache/world] [--src data/osm]
"""
import argparse
import hashlib
import json
import os
import pickle
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
WORLD_INPUTS = ("meta.pkl", "edges.pkl", "buildings.pkl", "surf.pkl", "terrain.pkl")
SOURCE_INPUTS = ("areas.json", "map_pois.json", "map_poi_kinds.json")
SOURCE_CODE = ("src/compounds.py", "src/world.py", "src/roadwidth.py", "src/crosswalks.py", "src/vehicles.py", "src/geo.py",
               "tools/bake_compounds.py")


def _cache_key(world_dir, src_dir, layout_version):
    h = hashlib.sha256()
    h.update(f"compound-layout-cache-v1:{layout_version}:242".encode("ascii"))
    files = [(f"world/{name}", os.path.join(world_dir, name)) for name in WORLD_INPUTS]
    files += [(f"osm/{name}", os.path.join(src_dir, name)) for name in SOURCE_INPUTS]
    files += [(name, os.path.join(ROOT, name)) for name in SOURCE_CODE]
    for label, path in files:
        h.update(b"\0")
        h.update(label.encode("utf-8"))
        try:
            with open(path, "rb") as f:
                while True:
                    block = f.read(1 << 20)
                    if not block:
                        break
                    h.update(block)
        except OSError:
            h.update(b"<missing>")
    props_path = os.path.join(world_dir, "props.pkl")
    h.update(b"\0world/props-layout")
    try:
        with open(props_path, "rb") as f:
            props = pickle.load(f)
        h.update(pickle.dumps((props.get("xwalks", ()), props.get("junction_cores", ())), protocol=pickle.HIGHEST_PROTOCOL))
    except OSError:
        h.update(b"<missing>")
    return h.hexdigest()


def _reuse_layout(old_dir, out, key, src_dir, layout_version):
    if not old_dir or not os.path.isfile(os.path.join(old_dir, "manifest.json")):
        return False
    try:
        with open(os.path.join(old_dir, "manifest.json"), encoding="utf-8") as f:
            cached = json.load(f)
        old_out = os.path.join(old_dir, os.path.basename(out))
        if not os.path.isfile(old_out):
            return False
        with open(old_out, encoding="utf-8") as f:
            if json.load(f).get("version") != layout_version:
                return False
        old_key = cached.get("compound_layout_key")
        if old_key != key:
            if old_key is not None or _cache_key(old_dir, src_dir, layout_version) != key:
                return False
        if os.path.abspath(old_out) != os.path.abspath(out):
            shutil.copy2(old_out, out)
        return True
    except (OSError, ValueError, TypeError):
        return False


def _write_cache(world_dir, key):
    path = os.path.join(world_dir, "manifest.json")
    tmp = path + ".tmp"
    with open(path, encoding="utf-8") as f:
        manifest = json.load(f)
    manifest["compound_layout_key"] = key
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(manifest, f)
    os.replace(tmp, path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--world", default=os.path.join(ROOT, "data", "cache", "world"))
    ap.add_argument("--src", default=os.path.join(ROOT, "data", "osm"))
    ap.add_argument("--reuse-from", default="", help="reuse compounds from this world when all layout inputs match")
    a = ap.parse_args()
    import world as world_mod, compounds
    import progress
    out = os.path.join(a.world, compounds.BAKED)
    progress.phase("baking compounds")
    key = _cache_key(a.world, a.src, compounds.LAYOUT_V)
    if _reuse_layout(a.reuse_from, out, key, a.src, compounds.LAYOUT_V):
        _write_cache(a.world, key)
        progress.frac(1.0, "reused unchanged compound layout")
        print(f"[bake] reused compounds -> {out}")
        return

    w = world_mod.World(a.world, progress=lambda f, note="": progress.frac(f * 0.35, note), lean=True)
    with open(os.path.join(a.world, "buildings.pkl"), "rb") as f:
        w.buildings = pickle.load(f)["buildings"]
    w.trees = w.lamps = w.posts = ()                     # compound placement only needs the building edge grid
    progress.frac(0.4, "building compound collision grid")
    w._build_collision(lambda *_args: None)
    pois_f = os.path.join(a.src, "map_pois.json")
    pois = json.load(open(pois_f, encoding="utf-8")) if os.path.exists(pois_f) else []
    progress.frac(0.48, "placing compounds")
    report = lambda f, note="": progress.frac(0.48 + 0.5 * f, note)
    layout = compounds.Compounds.bake_layout(w, [p for p in pois if isinstance(p, list) and len(p) == 4], a.src, progress=report)
    progress.frac(0.99, "saving compound layout")
    compounds.save(layout, out)
    _write_cache(a.world, key)
    progress.frac(1.0, "compound layout saved")
    print(f"[bake] {len(layout)} compounds -> {out}")


if __name__ == "__main__":
    main()
