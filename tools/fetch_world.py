"""Download the ready-made world (tools/world_pack.json -> GitHub Release asset) and unpack it to data/cache/world.

Run by the game with the loading screen's progress events.  Resumable (data/cache/world_pack.part), verified by size + sha256,
unpacked next to the target and moved into place only when complete.  Exit 0 ok, 1 failed (the game then builds from OSM).
Needs free disk space for the pack (~1.4 GB) plus the unpacked world (~12 GB).
"""
import argparse
import hashlib
import json
import os
import shutil
import sys
import urllib.request
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from progress import frac, phase  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, "data", "cache")
WORLD = os.path.join(CACHE, "world")
PART = os.path.join(CACHE, "world_pack.part")
OSM = os.path.join(ROOT, "data", "osm")


def download(d):
    size = d["size"]
    have = os.path.getsize(PART) if os.path.exists(PART) else 0
    if have > size:
        os.remove(PART)
        have = 0
    phase("downloading the world")
    while have < size:
        before = have
        req = urllib.request.Request(d["url"], headers={"User-Agent": "skopje-242", "Range": f"bytes={have}-"})
        with urllib.request.urlopen(req, timeout=30) as r:
            if have and r.status != 206:                     # server ignored Range: start again
                have = 0
            with open(PART, "ab" if have else "wb") as out:
                while True:
                    b = r.read(1 << 20)
                    if not b:
                        break
                    out.write(b)
                    have += len(b)
                    frac(0.7 * have / size, f"{have / 1e6:.0f} / {size / 1e6:.0f} MB")
        if have <= before:
            raise OSError("no progress downloading the world")
    try:
        verify(PART, d)
    except ValueError:
        os.remove(PART)
        raise


def verify(path, d):
    size = d["size"]
    if size <= 0 or os.path.getsize(path) != size:
        raise ValueError("world archive has the wrong size")
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
            frac(0.7 + 0.05 * f.tell() / size, "checking")
    if h.hexdigest() != d["sha256"]:
        raise ValueError("world archive checksum mismatch")


def unpack(d, archive, world, osm):
    tmp = world + ".tmp"
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    free = shutil.disk_usage(tmp).free
    if free < d["unpacked"] + (500 << 20):
        raise RuntimeError(f"not enough disk space: {d['unpacked'] / 1e9:.1f} GB needed, {free / 1e9:.1f} GB free")
    phase("unpacking the world")
    os.makedirs(osm, exist_ok=True)
    with zipfile.ZipFile(archive) as z:
        manifest = json.loads(z.read("world/manifest.json"))
        marker = json.loads(z.read("world/pack.json"))
        if marker.get("format") != 1 or manifest["version"] != d["world_version"] or marker["world_version"] != manifest["version"]:
            raise ValueError("world pack version mismatch")
        for name, size in manifest["sizes"].items():
            if z.getinfo("world/" + name).file_size != size:
                raise ValueError("wrong world file size: " + name)
        for name in ("transit.json", "map_pois.json", "map_poi_kinds.json"):
            z.getinfo("osm/" + name)
        infos = [i for i in z.infolist() if not i.is_dir()]
        for i in infos:
            if (i.filename.count("/") != 1 or "\\" in i.filename or ":" in i.filename
                    or ".." in i.filename.split("/") or i.filename.split("/")[0] not in ("world", "osm")):
                raise RuntimeError("unexpected file in pack: " + i.filename)
        tot, done = sum(i.file_size for i in infos), 0
        for i in infos:
            top, rel = i.filename.split("/", 1)
            dest = os.path.join(tmp if top == "world" else osm, *rel.split("/"))
            with z.open(i) as src, open(dest + ".new", "wb") as out:
                while True:
                    b = src.read(1 << 22)
                    if not b:
                        break
                    out.write(b)
                    done += len(b)
                    frac(0.75 + 0.24 * done / tot, "files")
            os.replace(dest + ".new", dest)
    if os.path.exists(world):
        raise FileExistsError("destination world already exists")
    os.replace(tmp, world)


def review(archive, data):
    """Install a verified local archive in a new directory, without touching live caches."""
    import tempfile
    with open(archive + ".json", encoding="utf-8") as f:
        descriptor = json.load(f)
    if os.path.exists(data):
        raise FileExistsError("choose a new data directory for review")
    verify(archive, descriptor)
    with tempfile.TemporaryDirectory(dir=os.path.dirname(os.path.abspath(data))) as work:
        stage = os.path.join(work, "data")
        unpack(descriptor, archive, os.path.join(stage, "cache", "world"), os.path.join(stage, "osm"))
        os.rename(stage, data)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--local", help="offline ZIP with an adjacent .json descriptor")
    parser.add_argument("--data", help="new data directory for an offline review")
    args = parser.parse_args()
    if args.local or args.data:
        if not (args.local and args.data):
            parser.error("--local and --data must be used together")
        review(args.local, args.data)
        print("[world pack] verified and extracted for local review")
        return
    d = json.load(open(os.path.join(ROOT, "tools", "world_pack.json")))
    os.makedirs(CACHE, exist_ok=True)
    for attempt in range(6):
        try:
            download(d)
            break
        except OSError as e:
            print(f"download interrupted ({e}), retry {attempt + 1}")
    else:
        raise RuntimeError("download failed")
    unpack(d, PART, WORLD, OSM)
    os.remove(PART)
    frac(1.0, "done")
    print("[world pack] installed")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # noqa: BLE001
        print(f"[world pack] failed: {e}")
        sys.exit(1)
