"""Fast A/B suite over tools/fleet_bench.py: repeatable runs (--fast), all cores, cached results.

Each case is one junction + seed.  A run's result is cached under data/cache/fleet_suite/ keyed by a hash of the
checkout's src/*.py, the bench script and the case, so an unchanged baseline is never simulated twice: an A/B
after an edit only runs the edited tree.  Runs are repeatable (same code + case -> same numbers), so one seed per
junction replaces the 4-8 noisy repeats the old harness needed.

  python3 tools/fleet_suite.py --world data/cache/world_t2k --osm data/osm                      # this checkout
  python3 tools/fleet_suite.py --world ... --osm ... --base origin/main                        # A/B against a git rev
  python3 tools/fleet_suite.py --world ... --osm ... --set jams                                # short replays of known jams
Sets: quick (6 junctions, 90 s), full (12 junctions, 120 s), jams (traced jam sites, 90 s each)."""
import argparse
import concurrent.futures as cf
import hashlib
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
SIGNAL = ["-673,346", "-221,-437", "-282,446", "5,-1", "-216,-103", "-67,-339"]
PLAIN = ["-440,-470", "-378,-229", "-30,236", "-473,635", "432,-98", "-703,-561"]
SETS = {
    "quick": [(at, 4, 90) for at in SIGNAL[:3] + PLAIN[:3]],
    "full": [(at, 4, 120) for at in SIGNAL + PLAIN],
    # jams traced with fleet_bench --why: box standoffs and the car-only circle
    "jams": [("-282,446", 7, 90), ("9,241", 4, 90), ("-4,118", 4, 90), ("-296,439", 7, 90)],
}
KEYS = ("stuck20", "overlap", "overlap_body", "box_s", "stand", "car_box_s", "car_stuck60")


def tree_hash(root):
    h = hashlib.sha1()
    for p in (os.path.join(root, "src"), os.path.join(HERE, "fleet_bench.py")):
        files = [p] if os.path.isfile(p) else sorted(os.path.join(p, f) for f in os.listdir(p) if f.endswith(".py"))
        for f in files:
            h.update(os.path.basename(f).encode())
            with open(f, "rb") as fh:
                h.update(fh.read())
    return h.hexdigest()[:12]


def checkout(rev):
    """A detached worktree of rev under /tmp (runs import its src/; never touches this checkout).  The bench script
    itself always comes from this checkout, so a base older than the bench's --fast support is not repeatable."""
    sha = subprocess.check_output(["git", "-C", REPO, "rev-parse", rev], text=True).strip()
    path = os.path.join(tempfile.gettempdir(), "fleet_suite_" + sha[:10])
    if not os.path.isdir(path):
        subprocess.check_call(["git", "-C", REPO, "worktree", "add", "--detach", path, sha], stdout=subprocess.DEVNULL)
    return path


def run(root, th, case, a):
    at, seed, secs = case
    key = f"{th}_{at}_{seed}_{secs}_{int(a.small)}"
    cache = os.path.join(REPO, "data", "cache", "fleet_suite", key + ".json")
    if os.path.exists(cache) and not a.fresh:
        with open(cache) as f:
            return json.load(f), True
    cmd = [sys.executable, os.path.join(HERE, "fleet_bench.py"), "--root", root, "--world", a.world, "--osm", a.osm,
           f"--at={at}", "--seed", str(seed), "--secs", str(secs), "--warm", str(a.warm), "--fast"] + (["--small"] if a.small else [])
    out = subprocess.run(cmd, capture_output=True, text=True, cwd=REPO, timeout=3600).stdout
    res = json.loads([ln for ln in out.splitlines() if ln.startswith("{")][-1])
    os.makedirs(os.path.dirname(cache), exist_ok=True)
    with open(cache, "w") as f:
        json.dump(res, f)
    return res, False


def totals(results):
    t = dict.fromkeys(KEYS, 0.0)
    for r in results:
        t["car_box_s"] += r.get("cars", {}).get("box_s", 0.0)
        t["car_stuck60"] += r.get("cars", {}).get("stuck60", 0)
        for cls, v in r.items():
            if isinstance(v, dict) and "stuck20" in v:
                for k in KEYS[:5]:
                    t[k] += v[k] * (v["seen_s"] if k == "stand" else 1)
    return t


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--world", required=True)
    ap.add_argument("--osm", required=True)
    ap.add_argument("--root", default=REPO, help="checkout to test (default: this one)")
    ap.add_argument("--base", default=None, help="git rev or checkout folder to compare against (cached after its first run)")
    ap.add_argument("--set", default="quick", choices=sorted(SETS))
    ap.add_argument("--warm", type=float, default=10)
    ap.add_argument("--small", action="store_true")
    ap.add_argument("--fresh", action="store_true", help="ignore cached results")
    ap.add_argument("-j", type=int, default=os.cpu_count())
    a = ap.parse_args()
    a.world, a.osm = os.path.abspath(a.world), os.path.abspath(a.osm)
    base = (os.path.abspath(a.base) if os.path.isdir(a.base) else checkout(a.base)) if a.base else None
    trees = [("new", os.path.abspath(a.root))] + ([("base", base)] if base else [])
    cases = SETS[a.set]
    jobs = {}
    with cf.ProcessPoolExecutor(a.j) as ex:
        for tag, root in trees:
            th = tree_hash(root)
            for case in cases:
                jobs[(tag, case)] = ex.submit(run, root, th, case, a)
        res = {k: f.result() for k, f in jobs.items()}
    ran = sum(1 for r, hit in res.values() if not hit)
    print(f"{len(res)} runs, {ran} simulated, {len(res) - ran} from cache")
    for tag, _ in trees:
        print(f"\n[{tag}] " + "  ".join(f"{k:>12}" for k in KEYS) + "   case")
        for case in cases:
            r = res[(tag, case)][0]
            t = totals([r])
            print(" " * (len(tag) + 3) + "  ".join(f"{t[k]:12.1f}" for k in KEYS) + f"   {case[0]} seed {case[1]} wall {r['wall']} s")
    if a.base:
        tn = totals(res[("new", c)][0] for c in cases)
        tb = totals(res[("base", c)][0] for c in cases)
        print("\ntotal  " + "  ".join(f"{k}: {tb[k]:.1f} -> {tn[k]:.1f}" for k in KEYS))


if __name__ == "__main__":
    main()
