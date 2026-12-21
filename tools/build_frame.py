"""Build the optional Windows frame extension with CPython x64, Cython 3.3.2 and ziglang 0.14.1."""
from pathlib import Path
import ast
import subprocess
import sys
import sysconfig

root = Path(__file__).resolve().parents[1]
src = root / "src"
out = root / "tmp" / "_frame.c"
out.parent.mkdir(exist_ok=True)
lib = Path(sys.base_prefix) / "libs" / f"python{sys.version_info.major}{sys.version_info.minor}.lib"
binary = src / ("_frame" + sysconfig.get_config_var("EXT_SUFFIX"))
# Compile the reference motion code itself to keep the two implementations aligned.
traffic = (src / "trafficproc.py").read_text(encoding="utf-8")
types = {"_glide": "t frame_dt k cv w", "_ease_z": "k", "_settle": "frame_dt",
         "_reckon": "step_dt lag old_x old_y old_h frame_dt w cv tx ty th w_old px py ph ex ey eh k"}
code = (src / "_frame.pyx").read_text()
for node in ast.parse(traffic).body:
    if isinstance(node, ast.Assign) and ast.unparse(node.targets[0]) == "GLIDE_TAU":
        code += "\ncdef double " + ast.unparse(node) + "\n"
    if isinstance(node, ast.FunctionDef) and node.name in types:
        fields = ", ".join(f"{key}=cython.double" for key in types[node.name].split())
        code += f"\n@cython.locals({fields})\n{ast.unparse(node)}\n"
generated = out.with_suffix(".pyx")
generated.write_text(code, encoding="utf-8")
subprocess.run([sys.executable, "-m", "cython", "-3", generated, "-o", out], check=True)
subprocess.run([sys.executable, "-m", "ziglang", "cc", "-shared", "-O3", "-ffp-contract=off",
                "-I", sysconfig.get_path("include"), out, lib, "-o", out.with_suffix(".pyd"), "-s"], cwd=out.parent, check=True)
binary.write_bytes(out.with_suffix(".pyd").read_bytes())
