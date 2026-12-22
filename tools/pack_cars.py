"""Pack the detailed car models ("assets/cars from sketches", the newest copy of each) for players.

    python tools/pack_cars.py <release tag> [output folder, default dist/car-models]

Writes zips of a few models each, to attach to the GitHub Release with that tag, and catalog.json, which goes to
assets/cars_sketch.json once the release is public (src/car_update.py then offers the download).
"""
import hashlib
import json
import os
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
import car_update  # noqa: E402
import carsketch  # noqa: E402

PER_ZIP = 14


def main():
    tag = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "dist", "car-models")
    os.makedirs(out, exist_ok=True)
    files = carsketch._files()
    stems = sorted({stem for stem, _level in files} & set(carsketch.FILES.values()))
    zips = {}
    for n in range(0, len(stems), PER_ZIP):
        models = stems[n:n + PER_ZIP]
        name = f"car-models-{n // PER_ZIP + 1:02d}.zip"
        path = os.path.join(out, name)
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            for stem in models:
                for level, suffix in zip(carsketch.LEVELS, car_update.LEVELS):
                    place, file = files[stem, level]
                    if place.endswith(".zip"):
                        with zipfile.ZipFile(place) as source:
                            data = source.read(file)
                    else:
                        with open(os.path.join(place, file), "rb") as f:
                            data = f.read()
                    z.writestr(zipfile.ZipInfo(stem + suffix + ".glb", (2026, 1, 1, 0, 0, 0)), data, zipfile.ZIP_DEFLATED, 9)
        with open(path, "rb") as f:
            data = f.read()
        zips[name] = {"size": len(data), "sha256": hashlib.sha256(data).hexdigest(), "models": models}
    with open(os.path.join(out, "catalog.json"), "w", encoding="utf-8") as f:
        json.dump({"release": tag, "zips": zips}, f, ensure_ascii=False, indent=1)
    print(f"{len(stems)} models, {len(zips)} zips, {sum(z['size'] for z in zips.values()) / 1e6:.0f} MB in {out}")


if __name__ == "__main__":
    main()
