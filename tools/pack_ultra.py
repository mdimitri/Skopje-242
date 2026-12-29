"""Publish an isolated Git snapshot of per-building ZIPs, then update the main catalog."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "assets/ultra.json"


def pack(folder, dest, previous):
    name = folder.name
    if not re.fullmatch(r"osm_[\w-]+", name):
        raise ValueError(f"Unexpected building folder: {folder}")
    meta = (folder / "manifest.json").read_bytes()
    asset, = json.loads(meta)
    model = name + ".glb"
    glb = (folder / model).read_bytes()
    digest = hashlib.sha256(glb).hexdigest()
    if (asset["name"], asset["bytes"], asset["sha256"]) != (model, len(glb), digest):
        raise ValueError(f"Invalid manifest for {name}")
    entry = dict(glb=digest, manifest=hashlib.sha256(meta).hexdigest(), bytes=len(glb), metadata=len(meta))
    if previous and entry.items() <= previous.items():
        return previous
    path = dest / (name + ".zip")
    with zipfile.ZipFile(path, "w") as archive:
        for filename, data in ((model, glb), ("manifest.json", meta)):
            archive.writestr(zipfile.ZipInfo(filename), data, zipfile.ZIP_DEFLATED, 6)
    return dict(entry, size=path.stat().st_size, sha256=hashlib.sha256(path.read_bytes()).hexdigest())


def replaced():
    """Manifests of versions that a later publish has replaced."""
    log = subprocess.check_output(["git", "log", "-p", "--format=", "--", "assets/ultra.json"], cwd=ROOT, text=True)
    return set(re.findall(r'^-\s+"manifest": "(\w+)"', log, re.M))


def publish(source):
    catalog = json.loads(CATALOG.read_bytes()) if CATALOG.exists() else {"buildings": {}}
    entries = catalog["buildings"]
    folders = sorted({p.parent for pattern in ("*/manifest.json", "*/*.glb") for p in source.glob(pattern)})
    if not folders:
        raise ValueError(f"No buildings in {source}")
    if source.resolve() == ROOT / "assets/buildings":
        # The game folder can lag behind the catalog; packing it must not bring back old models.
        # To restore an old model on purpose, copy it to another folder and pack that.
        old = replaced() - {e["manifest"] for e in entries.values()}
        stale = {f for f in folders if hashlib.sha256((f / "manifest.json").read_bytes()).hexdigest() in old}
        print(f"{len(stale)} outdated local models skipped", flush=True)
        folders = [f for f in folders if f not in stale]
    with tempfile.TemporaryDirectory() as tmp:
        dest = Path(tmp) / "archives"
        dest.mkdir()
        with ThreadPoolExecutor(6) as pool:
            for folder, entry in zip(folders, pool.map(lambda f: pack(f, dest, entries.get(f.name)), folders)):
                entries[folder.name] = entry
        changed = len(list(dest.glob("*.zip")))
        print(f"{changed} changed, {len(entries)} total, {sum(e['size'] for e in entries.values())} bytes", flush=True)
        if not changed:
            return

        # A separate index keeps the game checkout and its staged changes untouched.
        def git(*args):
            return subprocess.check_output(["git", *args], cwd=ROOT, text=True,
                                           env=dict(os.environ, GIT_INDEX_FILE=str(Path(tmp) / "index"))).strip()

        parent = []
        if "commit" in catalog:
            old = catalog["commit"]
            git("fetch", "--no-tags", "origin", "refs/tags/ultra-" + old)
            git("read-tree", old)
            parent = ["-p", old]
        git("--work-tree=" + str(dest), "add", "--ignore-removal", "-f", "--", "*.zip")
        commit = git("commit-tree", git("write-tree"), *parent, "-m", f"Package {changed} Ultra buildings")
        git("push", "origin", commit + ":refs/tags/ultra-" + commit)
        catalog["commit"] = commit
        CATALOG.write_text(json.dumps(catalog, indent=2, sort_keys=True) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", nargs="?", type=Path, default=ROOT / "assets/buildings")
    source = parser.parse_args().source
    publish(source)
    if source.resolve() == ROOT / "assets/buildings" and (ROOT / "data/cache/world/manifest.json").exists():
        from ultra_progress import draw_map
        draw_map()
