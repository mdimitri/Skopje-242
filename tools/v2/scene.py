"""Capture the entire OpenGL frame stream and verify replay without the game.

Windows, apitrace 14.0. Pass --bin pointing at the extracted bin directory.
Traces contain all uploaded resources and UI. Keep them local.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify(folder, binaries, record):
    trace = folder / "scene.trace"
    if digest(trace) != record["sha256"]:
        raise ValueError("scene recording changed")
    calls = ",".join(map(str, record["swaps"]))
    with (folder / "replay.log").open("w") as log:
        output = subprocess.check_output([binaries/"glretrace.exe", "--headless", "-s", "-",
                                          "--snapshot-format=MD5", "-S", calls, trace], stderr=log)
    hashes = re.findall(r"(?m)^[0-9A-Fa-f]{32}$", output.decode().replace("\r",""))
    if len(hashes) != len(record["swaps"]) or len(set(hashes)) < 2:
        raise RuntimeError("empty, stationary or incomplete replay")
    if "frames" in record and hashes != record["frames"]:
        raise ValueError("replay pixels differ on frames " + str([
            i for i,(a,b) in enumerate(zip(hashes, record["frames"])) if a != b]))
    return hashes


def capture(args, folder):
    sys.path.insert(0,str(ROOT/"src"))
    import gpu_choice
    exe = gpu_choice.game_exe()
    env = dict(os.environ, SK242_RENDERER=args.renderer)
    libs = Path(sys.prefix)/"Lib/site-packages"
    env["PATH"] = os.pathsep.join([*(str(p) for p in libs.glob("*.libs")),env["PATH"]])
    trace = folder/"scene.trace"
    scenario = ["--mode",args.mode,"--view",args.view,"--hour",str(args.hour),
                "--size",args.size,"--frames",str(args.frames),"--warm","1",
                "--windowed","--background","--tag","scene_"+folder.name,
                "--","--weather",args.weather]
    folder.mkdir(parents=True,exist_ok=False)
    tool = args.bin/"apitrace.exe"
    with (folder/"capture.log").open("w") as log:
        subprocess.run([tool,"trace","-o",trace,exe,"tools/perf.py",*scenario],cwd=ROOT,
                       env=env,check=True,stdout=log,stderr=subprocess.STDOUT)
    log = (folder/"capture.log").read_text(errors="replace")
    if "errors={} stream_errors=0" not in log:
        raise RuntimeError("check capture.log for game errors")
    dump = subprocess.check_output([tool,"dump","--calls=frame",trace])
    swaps = [int(x) for x in re.findall(rb"(?m)^(\d+) wglSwapBuffers",dump)]
    if len(swaps) < args.frames:
        raise RuntimeError("incomplete frame stream")
    return dict(schema=1,sha256=digest(trace),renderer=args.renderer,scenario=scenario,
                revision=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),
                swaps=swaps[-args.frames:])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=("record","verify"))
    parser.add_argument("name")
    parser.add_argument("--bin",required=True,type=Path)
    parser.add_argument("--renderer",choices=("v1","v2"),default="v2")
    parser.add_argument("--mode",choices=("car","foot"),default="foot")
    parser.add_argument("--view",choices=("chase","heli","top"),default="chase")
    parser.add_argument("--frames",type=int,default=15)
    parser.add_argument("--size",default="960x540")
    parser.add_argument("--weather",default="rain")
    parser.add_argument("--hour",type=float,default=22)
    args = parser.parse_args()
    args.bin = args.bin.resolve()
    if args.frames < 2 or not re.fullmatch(r"[a-zA-Z0-9_-]+",args.name):
        parser.error("use at least two frames and a simple recording name")
    folder = ROOT/"output/v2/scenes"/args.name
    manifest = folder/"manifest.json"
    if args.action == "record":
        record = capture(args,folder)
        record["frames"] = verify(folder,args.bin,record)
        manifest.write_text(json.dumps(record,indent=2),encoding="utf-8")
    else:
        record = json.loads(manifest.read_text(encoding="utf-8"))
        if record["schema"] != 1 or len(record["frames"]) != len(record["swaps"]):
            raise ValueError("invalid recording manifest")
        verify(folder,args.bin,record)
    print(args.action,folder,len(record["frames"]),"frames")


if __name__=="__main__":
    main()
