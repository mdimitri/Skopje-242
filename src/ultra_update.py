"""Optional per-building downloads. The installed game catalog pins an isolated Git snapshot."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
import json
from pathlib import Path
import re
import tempfile
import time
import urllib.parse
import urllib.request
import zipfile

import update_files


def _matches(path, size, digest, stamps):
    try:
        st = path.stat()
        if st.st_size != size:
            return False
        stamp = [st.st_size, st.st_mtime_ns, digest]
        if stamps.get(digest) != stamp:
            if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
                return False
            stamps[digest] = stamp
        return True
    except OSError:
        return False


def pending(root, progress=None):
    catalog = json.loads((root / "assets/ultra.json").read_bytes())
    cache = root / "data/cache/ultra-files.json"
    try:
        stamps = json.loads(cache.read_bytes())
        if not isinstance(stamps, dict):
            stamps = {}
    except (OSError, ValueError):
        stamps = {}
    todo = []
    buildings = catalog["buildings"]
    for i, (name, entry) in enumerate(buildings.items(), 1):
        if not re.fullmatch(r"osm_[\w-]+", name):
            raise ValueError("Invalid Ultra folder")
        folder = root / "assets/buildings" / name
        if not (_matches(folder / "manifest.json", entry["metadata"], entry["manifest"], stamps)
                and _matches(folder / (name + ".glb"), entry["bytes"], entry["glb"], stamps)):
            todo.append((name, entry))
        if progress:
            progress(i, len(buildings))
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(stamps))
    return catalog["commit"], todo


def _fetch(url, entry):
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=20) as response:
                data = response.read(entry["size"] + 1)
            if len(data) != entry["size"] or hashlib.sha256(data).hexdigest() != entry["sha256"]:
                raise ValueError("Ultra ZIP checksum mismatch")
            return data
        except (OSError, ValueError):
            if attempt == 2:
                raise
            time.sleep(1 + attempt)


def _install(root, name, entry, data):
    rel = Path("assets/buildings") / name
    if (root / rel).resolve() != root / rel:
        raise ValueError("Unexpected Ultra destination")
    files = [str(rel / (name + ".glb")), str(rel / "manifest.json")]
    with zipfile.ZipFile(io.BytesIO(data)) as archive, tempfile.TemporaryDirectory(dir=root) as stage:
        (Path(stage) / rel).mkdir(parents=True)
        for path, key, size in zip(files, ("glb", "manifest"), ("bytes", "metadata")):
            info = archive.getinfo(Path(path).name)
            if info.file_size != entry[size]:
                raise ValueError("Ultra file size mismatch")
            raw = archive.read(info)
            if hashlib.sha256(raw).hexdigest() != entry[key]:
                raise ValueError("Ultra file checksum mismatch")
            (Path(stage) / path).write_bytes(raw)
        update_files.apply_staged(str(root), stage, files)


def download(root, repo, commit, todo, progress):
    base = f"https://raw.githubusercontent.com/{repo}/{commit}/"
    # Bound in-flight ZIP memory and serialize commits to the shared rollback journal.
    with ThreadPoolExecutor(6) as pool:
        for i in range(0, len(todo), 6):
            batch = todo[i:i + 6]
            jobs = [pool.submit(_fetch, base + urllib.parse.quote(n) + ".zip", e) for n, e in batch]
            for (name, entry), job in zip(batch, jobs):
                _install(root, name, entry, job.result())
                progress["done"] += entry["size"]
                progress["count"] += 1
