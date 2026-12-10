"""make.py r01 r02 ... : capture + post each reel, one after another; finished .mp4 goes to promoReels/."""
import os
import shutil
import subprocess
import sys
import tempfile

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.path.insert(0, HERE)

import reels  # noqa: E402

keep = "--keep" in sys.argv
failed = []
for name in [a for a in sys.argv[1:] if not a.startswith("-")]:
    work = os.path.join(tempfile.gettempdir(), "sk242_promo", name)
    out_dir = os.path.join(ROOT, "promoReels", "v2") if name.startswith("v") else os.path.join(ROOT, "promoReels")
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, f"{name[1:]}_{reels.get(name).name}.mp4")
    sheet = os.path.join(tempfile.gettempdir(), "sk242_promo", f"{name}.jpg")
    ok = True
    for cmd in ([os.path.join(HERE, "capture.py"), name, "--out", work],
                [os.path.join(HERE, "post.py"), name, work, out, "--sheet", sheet]):
        p = subprocess.Popen([sys.executable] + cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             text=True, encoding="utf-8", errors="replace",
                             env=dict(os.environ, PYTHONIOENCODING="utf-8"))
        lines = []
        for line in p.stdout:
            line = line.rstrip()
            lines = (lines + [line])[-25:]
            if line.startswith(("[promo]", "[post]")):
                print(line, flush=True)
        if p.wait():
            print(f"{name} FAILED\n" + "\n".join(lines[-25:]), flush=True)
            ok = False
            failed.append(name)
            break
    if ok and not keep:
        shutil.rmtree(work, ignore_errors=True)
if failed:
    raise SystemExit(1)
