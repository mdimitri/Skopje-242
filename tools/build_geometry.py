"""Rebuild the meshlet cooker with Python's ziglang 0.14.1 package."""
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
src = root / "src/renderer_v2"
repo = root / "tmp/meshopt-1.3"
commit = "9e1f07b159d3cb777f1c67ed31fc11fd117986f4"
if not repo.exists():
    subprocess.run(["git","clone","--depth","1","--branch","v1.3",
                    "https://github.com/zeux/meshoptimizer.git",repo],check=True)
head = subprocess.check_output(["git","rev-parse","HEAD"],cwd=repo,text=True).strip()
if head != commit or subprocess.check_output(["git","status","--porcelain"],cwd=repo):
    raise SystemExit("Expected an unmodified meshoptimizer 1.3 checkout in tmp/meshopt-1.3")
out = root / "tmp/geometry.dll"
units = ["clusterizer","indexgenerator","meshletutils","partition","simplifier","spatialorder"]
subprocess.run([sys.executable,"-m","ziglang","c++","-target","x86_64-windows-gnu",
                "-std=c++17","-O3","-DNDEBUG","-shared","-s","-I",repo/"src","-I",repo/"demo",
                src/"geometry.cpp",*[repo/"src"/(unit+".cpp") for unit in units],"-o",out],
               cwd=out.parent,check=True)
(src/"geometry.dll").write_bytes(out.read_bytes())
(src/"meshoptimizer-LICENSE.txt").write_bytes((repo/"LICENSE.md").read_bytes())
