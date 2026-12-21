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


def cook(path, tiers, bounds=None):
    digest = hashlib.sha256(path.read_bytes() + path.with_name("manifest.json").read_bytes()).hexdigest()
    source = None
    requested = set(tiers)
    best = None
    for tier in TIERS:
        if TIERS[tier]>max(TIERS[k] for k in requested):
            break
        if tier=="ultra" and tier not in requested:
            continue
        target = ROOT / "data/cache/v2" / path.stem / (tier + ".npz")
        # Use the same placement-independent stamp as the installed Ultra cache.
        lookup = corner_file(ROOT, ultrabld._key(path), tier)
        if tier != "ultra":
            target = target.with_name(tier + "-bounded1.npz")
        if not target.exists() or (tier != "ultra" and not lookup.exists()):
            page = None
        else:
            try:
                page = Page.load(target, digest)
            except ValueError:
                page = None
        if page is None or bounds is not None:
            source = source or read_source(path)
            metrics = {} if bounds is not None else None
            reduced, corners = reduce_page(source, TIERS[tier], with_corners=True,metrics=metrics)
            if bounds is not None:
                bounds[tier] = metrics["surface_bound_m"]
                if page is not None:
                    np.testing.assert_array_equal(reduced.indices,page.indices)
                    np.testing.assert_array_equal(reduced.position,page.position)
        if page is None:
            page = reduced
            page.save(target, digest)
            page = Page.load(target, digest)
            if tier != "ultra":
                lookup.parent.mkdir(parents=True, exist_ok=True)
                temp = lookup.with_suffix(".partial")
                with temp.open("wb") as stream:
                    np.save(stream, corners, allow_pickle=False)
                temp.replace(lookup)
        if tier=="ultra":
            yield tier,page
            continue
        if best is None or len(page.indices)<len(best.indices):
            best = page
            if bounds is not None:
                error = bounds[tier]
        if tier in requested:
            if bounds is not None:
                bounds[tier] = error
            yield tier,best


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="backslashreplace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site", default="osm_1001530936*", help="directory glob, * for all")
    parser.add_argument("--bounds",action="store_true",help="verify cached geometry and report conservative surface error in metres")
    args = parser.parse_args()
    files = sorted((ROOT / "assets/buildings").glob(args.site + "/*.glb"))
    if not files:
        parser.error("no installed building matches")
    for path in files:
        bounds = {} if args.bounds else None
        print(path.stem, {k: len(v.indices) for k, v in cook(path, TIERS, bounds)})
        if args.bounds:
            print("surface bound (m)",bounds)
