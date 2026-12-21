"""Compile original Ultra buildings into independently readable visual tiers."""
import argparse
import hashlib
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from renderer_v2.pages import Page, read_source, reduce_page, TIERS, corner_file
import ultrabld
import numpy as np


def cook(path, tiers):
    digest = hashlib.sha256(path.read_bytes() + path.with_name("manifest.json").read_bytes()).hexdigest()
    source = None
    for tier in tiers:
        target = ROOT / "data/cache/v2" / path.stem / (tier + ".npz")
        # Use the same placement-independent stamp as the installed Ultra cache.
        lookup = corner_file(ROOT, ultrabld._key(path), tier)
        if tier == "low":
            target = target.with_name("low54.npz")
        if not target.exists() or (tier != "ultra" and not lookup.exists()):
            page = None
        else:
            try:
                page = Page.load(target, digest)
            except ValueError:
                page = None
        if page is None:
            source = source or read_source(path)
            page, corners = reduce_page(source, TIERS[tier], with_corners=True)
            page.save(target, digest)
            page = Page.load(target, digest)
            if tier != "ultra":
                lookup.parent.mkdir(parents=True, exist_ok=True)
                temp = lookup.with_suffix(".partial")
                with temp.open("wb") as stream:
                    np.save(stream, corners, allow_pickle=False)
                temp.replace(lookup)
        yield tier, page


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="backslashreplace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site", default="osm_1001530936*", help="directory glob, * for all")
    args = parser.parse_args()
    files = sorted((ROOT / "assets/buildings").glob(args.site + "/*.glb"))
    if not files:
        parser.error("no installed building matches")
    for path in files:
        print(path.stem, {k: len(v.indices) for k, v in cook(path, TIERS)})
