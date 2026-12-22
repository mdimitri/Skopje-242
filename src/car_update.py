"""Optional download of the detailed car models (carsketch.py) from GitHub.  assets/cars_sketch.json, made by
tools/publish_cars.py, lists the zips, the commit (or the first GitHub Release) that holds each and the models in it.

Only files that are missing, or that came from an earlier download, are written: models put in the folder by hand stay."""
import hashlib
import json
from pathlib import Path
import time
import urllib.request
import zipfile
import io

import carsketch

LEVELS = ("", ".ultra", ".high", ".medium")
RECORD = "data/cache/car-models.json"                 # {file name: sha256 of the zip it came from}


def _record(root):
    try:
        return json.loads((root / RECORD).read_bytes())
    except (OSError, ValueError):
        return {}


def pending(root, progress=None):
    """(name of the newest release, [(zip name, its entry)] to download)"""
    path = root / "assets/cars_sketch.json"
    if not path.exists():
        return "", []
    catalog = json.loads(path.read_bytes())
    record = _record(root)
    here = {name for _place, name in carsketch._files().values()}
    carsketch._files.cache_clear()                    # the game looks again after the download
    todo = [(name, entry) for name, entry in catalog["zips"].items()
            if any(f not in here or record.get(f, entry["sha256"]) != entry["sha256"] for f in _names(entry))]
    return catalog["release"], todo


def _names(entry):
    return [stem + level + ".glb" for stem in entry["models"] for level in LEVELS]


def _fetch(url, entry, progress):
    before = progress["done"]
    for attempt in range(3):
        data = bytearray()
        try:
            with urllib.request.urlopen(url, timeout=20) as response:
                while len(data) <= entry["size"]:
                    block = response.read(1 << 18)
                    if not block:
                        break
                    data += block
                    progress["done"] = before + len(data)
            if hashlib.sha256(data).hexdigest() != entry["sha256"]:
                raise ValueError("Car model ZIP checksum mismatch")
            return bytes(data)
        except (OSError, ValueError):
            progress["done"] = before
            if attempt == 2:
                raise
            time.sleep(1 + attempt)


def _install(root, entry, data):
    folder = Path(root) / "assets/cars from sketches"
    folder.mkdir(parents=True, exist_ok=True)
    record = _record(root)
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        for name in _names(entry):
            path = folder / name
            if path.exists() and name not in record:  # put there by hand
                continue
            raw = archive.read(name)
            new = path.with_name(name + ".new")
            new.write_bytes(raw)
            new.replace(path)
            record[name] = entry["sha256"]
    out = root / RECORD
    out.parent.mkdir(parents=True, exist_ok=True)
    out.with_suffix(".new").write_text(json.dumps(record))
    out.with_suffix(".new").replace(out)


def download(root, repo, release, todo, progress):
    for name, entry in todo:
        url = (f"https://raw.githubusercontent.com/{repo}/{entry['commit']}/{name}" if "commit" in entry else
               f"https://github.com/{repo}/releases/download/{entry['release']}/{name}")
        _install(root, entry, _fetch(url, entry, progress))
        progress["count"] += 1
