"""Separate-process, no-readback V1/V2 frame timing. Run with the managed Python."""
import argparse
import json
import math
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--size", default="3840x2160")
    parser.add_argument("--frames", type=int, default=300)
    parser.add_argument("--warm", type=int, default=120)
    parser.add_argument("--hour", type=float, default=13)
    parser.add_argument("--weather", choices=("clear", "rain"), default="clear")
    parser.add_argument("--views", nargs="+", choices=("top", "chase", "cockpit", "heli", "foot"),
                        default=["top", "chase", "cockpit", "heli"])
    parser.add_argument("--repeat", type=int, default=1)
    args = parser.parse_args()
    out = ROOT / "output/v2"
    out.mkdir(exist_ok=True, parents=True)
    records = []
    prefix = f"compare_{args.size}_{args.hour:g}_{args.weather}"
    for i in range(args.repeat):
        for j, view in enumerate(args.views):
            for version in (("v1", "v2") if (i+j)%2 == 0 else ("v2", "v1")):
                tag = f"{prefix}_{view}_{version}_{i}"
                env = dict(os.environ, SK242_RENDERER=version,
                           SK242_TEST_COCKPIT="front" if view == "cockpit" else "")
                cmd = [sys.executable, "tools/perf.py", "--background", "--windowed", "--trace",
                       "--view", "chase" if view in ("cockpit", "foot") else view,
                       "--mode", "foot" if view == "foot" else "car", "--size", args.size,
                       "--frames", str(args.frames), "--warm", str(args.warm), "--hour", str(args.hour),
                       "--tag", tag, "--", "--weather", args.weather]
                print(tag, flush=True)
                with (out / (tag+".log")).open("w") as log:
                    subprocess.run(cmd, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
                record = json.loads((ROOT / "logs" / ("perf_"+tag+".json")).read_text(encoding="utf-8"))
                if not record["complete"] or record["errors"]:
                    raise RuntimeError((tag, record["errors"]))
                samples = sorted(s["frame"] for s in record.pop("samples"))
                record["frame_ms"]["p99"] = round(samples[math.ceil(.99*len(samples))-1], 2)
                record["misses"] = sum(x > 1000/60 for x in samples)
                record.update(variant=version, camera=view, weather=args.weather, repetition=i)
                records.append(record)
                print(record["frame_ms"], flush=True)
                (out / (prefix+".json")).write_text(json.dumps(records, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
