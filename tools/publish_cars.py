"""Publish changed car models ("assets/cars from sketches") to the players, by itself.

The game starts this in the background at launch on a PC where it is turned on.  Zips whose models changed go to a new GitHub
Release, then main gets the new assets/cars_sketch.json (src/car_update.py offers players the download) and a changelog line.
Nothing in the game folder's git checkout is touched.  Needs the GitHub CLI, signed in.

    python tools/publish_cars.py              publish what changed
    python tools/publish_cars.py --check      only say what changed
    python tools/publish_cars.py --on | --off turn it on or off for this PC
"""
import base64
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import time
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
import car_update  # noqa: E402
import carsketch  # noqa: E402
from updater import PUBLISH_CARS, REPO  # noqa: E402

CATALOG, CHANGELOG = "assets/cars_sketch.json", "src/changelog_mk.txt"
CACHE = os.path.join(ROOT, "data", "cache")
STAMPS, LOCK = os.path.join(CACHE, "car-publish.json"), os.path.join(CACHE, "car-publish.lock")
OUT = os.path.join(ROOT, "dist", "car-publish")
PER_ZIP = 14
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
GH = shutil.which("gh") or r"C:\Program Files\GitHub CLI\gh.exe"


def log(text):
    print(time.strftime("%Y-%m-%d %H:%M:%S"), text, flush=True)


def read(file):
    place, name = file
    if place.endswith(".zip"):
        with zipfile.ZipFile(place) as z:
            return z.read(name)
    with open(os.path.join(place, name), "rb") as f:
        return f.read()


def digests():
    """{(stem, level): sha256} of the newest copy of every model file; a file that did not change is not read again."""
    try:
        with open(STAMPS, encoding="utf-8") as f:
            old = json.load(f)
    except (OSError, ValueError):
        old = {}
    new, out = {}, {}
    for key, (place, name) in carsketch._files().items():
        path = os.path.join(place, name)
        st = os.stat(place if place.endswith(".zip") else path)
        stamp = [st.st_size, st.st_mtime_ns]
        known = old.get(path)
        if not known or known[:2] != stamp:
            known = stamp + [hashlib.sha256(read((place, name))).hexdigest()]
        new[path], out[key] = known, known[2]
    os.makedirs(CACHE, exist_ok=True)
    with open(STAMPS, "w", encoding="utf-8") as f:
        json.dump(new, f)
    return out


def digest(stem, sha):
    """One digest for the four levels of a model, or None when one is missing."""
    levels = [sha.get((stem, level)) for level in carsketch.LEVELS]
    return hashlib.sha256("".join(levels).encode()).hexdigest()[:16] if all(levels) else None


def changed(catalog, sha):
    """{zip name: (all its models, those that differ from the published ones)}; new models get zips of their own.
    A zip with a model that is not in the folder stays as it is."""
    zips, out = catalog["zips"], {}
    for name, e in zips.items():
        mine = {stem: digest(stem, sha) for stem in e["models"]}
        differ = [stem for stem in mine if mine[stem] != e["models"][stem]]
        if differ and all(mine.values()):
            out[name] = list(mine), differ
    known = {stem for e in zips.values() for stem in e["models"]}
    new = sorted(stem for stem in set(carsketch.FILES.values()) - known if digest(stem, sha))
    for n in range(0, len(new), PER_ZIP):
        models = new[n:n + PER_ZIP]
        out[f"car-models-{len(zips) + n // PER_ZIP + 1:02d}.zip"] = models, models
    return out


def broken(stem):
    """Why the game cannot use a model (a file half copied, not a model...), or None."""
    name = next(name for name, s in carsketch.FILES.items() if s == stem)
    for level in carsketch.LEVELS:
        try:
            file = carsketch.path(name, level)
            data = read(file)
            if data[:4] != b"glTF" or struct.unpack_from("<I", data, 8)[0] != len(data):
                return f"{file[1]}: not a complete model file"
            body, wheels, _normals, _doors = carsketch.load(name, file)
            if not body or len(wheels) < 4 or not any(m == "paint" for m, _p, _c in body):
                return f"{file[1]}: no body, paint or wheels"
        except Exception as e:  # noqa: BLE001 - any reader error means that players must not get it
            return f"{stem} {level}: {e!r}"
    return None


def pack(name, models, sha):
    """Write one zip; returns its catalog entry."""
    path = os.path.join(OUT, name)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for stem in models:
            for level, suffix in zip(carsketch.LEVELS, car_update.LEVELS):
                data = read(carsketch._files()[stem, level])
                if hashlib.sha256(data).hexdigest() != sha[stem, level]:
                    raise RuntimeError(f"{stem} changed while it was packed")
                z.writestr(zipfile.ZipInfo(stem + suffix + ".glb", (2026, 1, 1, 0, 0, 0)), data, zipfile.ZIP_DEFLATED, 9)
    with open(path, "rb") as f:
        data = f.read()
    return {"size": len(data), "sha256": hashlib.sha256(data).hexdigest(), "models": {stem: digest(stem, sha) for stem in models}}


def gh(*args, body=None):
    r = subprocess.run([GH, *args, *(["--input", "-"] if body is not None else [])], capture_output=True, encoding="utf-8",
                       input=None if body is None else json.dumps(body), creationflags=NO_WINDOW,
                       env={**os.environ, "GH_PROMPT_DISABLED": "1"})
    if r.returncode:
        raise RuntimeError(f"gh {' '.join(args[:3])}: {r.stderr.strip()[:400]}")
    return r.stdout


def api(path, body=None, method=None):
    return json.loads(gh("api", f"repos/{REPO}/{path}".rstrip("/"), *(["-X", method] if method else []), body=body))


def signed_in():
    try:
        return bool(api("")["permissions"]["push"])
    except (RuntimeError, OSError, KeyError, ValueError) as e:
        log(f"GitHub: {e}")
        return False


def sign_in():
    """Ask on the screen; the GitHub CLI then opens its own window and the browser."""
    if os.name != "nt" or not os.path.exists(GH):
        return False
    import ctypes
    if ctypes.windll.user32.MessageBoxW(0, "Има изменети модели на возила за објавување, но не си најавен на GitHub.\n\nДа ја отворам најавата?",
                                        "Скопје 242", 0x4 | 0x40) != 6:                # yes / no, information
        return False
    subprocess.run([GH, "auth", "login", "--hostname", "github.com", "--git-protocol", "https", "--web", "--skip-ssh-key"],
                   creationflags=subprocess.CREATE_NEW_CONSOLE)
    return signed_in()


def published(ref="main"):
    """(catalog, changelog text) of a commit or branch on GitHub."""
    return [base64.b64decode(api(f"git/blobs/{api(f'contents/{p}?ref={ref}')['sha']}")["content"]).decode("utf-8")
            for p in (CATALOG, CHANGELOG)]


def note(text, line):
    """The changelog with `line` as a current entry and at the end of the newest version group."""
    text = text.replace("## Тековно ажурирање\n", "## Тековно ажурирање\n" + line + "\n", 1)
    group = [m.start() for m in re.finditer(r"^### ", text.split("\n## Архива")[0], re.M)][-1]
    end = text.index("\n\n", group)
    return text[:end] + "\n" + line + text[end:]


def commit(entries, release, count):
    """Put the new entries in the catalog on main, whatever else was pushed meanwhile."""
    line = f"Обновени модели на возила: {count}. Играта сама ги нуди за преземање при вклучување."
    for attempt in range(6):
        head = api("git/ref/heads/main")["object"]["sha"]
        catalog, changelog = published(head)
        catalog = json.loads(catalog)
        catalog["release"] = release
        catalog["zips"].update(entries)
        files = {CATALOG: json.dumps(catalog, ensure_ascii=False, indent=1) + "\n", CHANGELOG: note(changelog, line)}
        tree = api("git/trees", {"base_tree": api(f"git/commits/{head}")["tree"]["sha"],
                                 "tree": [{"path": p, "mode": "100644", "type": "blob", "content": t} for p, t in files.items()]})
        new = api("git/commits", {"message": f"Car models: {count} updated ({release})", "tree": tree["sha"], "parents": [head]})
        try:
            return api("git/refs/heads/main", {"sha": new["sha"], "force": False}, "PATCH")["object"]["sha"]
        except RuntimeError as e:                             # somebody pushed in between
            log(f"main moved, trying again: {e}")
            time.sleep(2 + attempt)
    raise RuntimeError("main could not be updated")


def release_zips(tag, entries, count):
    """A GitHub Release with the zips; public only once all of them arrived whole."""
    paths = [os.path.join(OUT, name) for name in entries]
    gh("release", "create", tag, "--repo", REPO, "--target", "main", "--draft", "--latest=false", "--title", "Car models",
       "--notes", f"{count} updated car models for Skopje 242. The game offers this download by itself when it starts.")
    for path in paths:
        for attempt in range(3):
            try:
                gh("release", "upload", tag, path, "--repo", REPO, "--clobber")
                break
            except RuntimeError:
                if attempt == 2:
                    raise
                time.sleep(5)
    assets = {a["name"]: a["size"] for a in json.loads(gh("release", "view", tag, "--repo", REPO, "--json", "assets"))["assets"]}
    if assets != {name: e["size"] for name, e in entries.items()}:
        raise RuntimeError(f"the release is incomplete: {assets}")
    gh("release", "edit", tag, "--repo", REPO, "--draft=false", "--latest=false")


def next_tag():
    """The next free car-models-N; an unfinished draft of that name from an interrupted run is removed."""
    found = api("releases?per_page=100")
    numbers = {int(m[1]): r for r in found if (m := re.fullmatch(r"car-models-(\d+)", r["tag_name"]))}
    tag = f"car-models-{max([n for n, r in numbers.items() if not r['draft']], default=0) + 1}"
    if any(r["draft"] and r["tag_name"] == tag for r in found):
        gh("release", "delete", tag, "--repo", REPO, "--yes")
    return tag


def main():
    with open(os.path.join(ROOT, CATALOG), encoding="utf-8") as f:
        local = json.load(f)
    sha = digests()
    if not changed(local, sha):
        log("no changed models")
        return
    if "--check" in sys.argv:
        log(f"changed: {[stem for _all, differ in changed(local, sha).values() for stem in differ]}")
        return
    if not signed_in() and not sign_in():
        log("not signed in to GitHub: nothing published")
        return
    catalog = json.loads(published()[0])                       # the checkout can be behind what is already published
    todo = changed(catalog, sha)
    for name, (_models, differ) in list(todo.items()):
        bad = [why for why in map(broken, differ) if why]
        if bad:
            log(f"{name} waits, players would get a broken model: {bad}")
            del todo[name]
    if not todo:
        log("nothing to publish")
        return
    shutil.rmtree(OUT, ignore_errors=True)
    os.makedirs(OUT)
    entries = {name: pack(name, models, sha) for name, (models, _differ) in todo.items()}
    tag = next_tag()
    for e in entries.values():
        e["release"] = tag
    count = sum(len(differ) for _models, differ in todo.values())
    log(f"publishing {tag}: {len(entries)} zips, {sum(e['size'] for e in entries.values()) / 1e6:.0f} MB")
    release_zips(tag, entries, count)
    log(f"done: {tag}, main {commit(entries, tag, count)[:10]}")
    shutil.rmtree(OUT)


if __name__ == "__main__":
    switch = os.path.join(ROOT, PUBLISH_CARS)
    if "--on" in sys.argv:
        open(switch, "w").close()
    elif "--off" in sys.argv:
        if os.path.exists(switch):
            os.remove(switch)
    else:
        os.makedirs(CACHE, exist_ok=True)
        if os.path.exists(LOCK) and time.time() - os.path.getmtime(LOCK) > 3 * 3600:      # left by a PC that was switched off
            os.remove(LOCK)
        try:
            os.close(os.open(LOCK, os.O_CREAT | os.O_EXCL))
        except FileExistsError:
            sys.exit("another run is publishing")
        try:
            main()
        finally:
            os.remove(LOCK)
