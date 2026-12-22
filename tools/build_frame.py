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
# Use the same lighting rules in both paths. Resolve module constants through
# night so runtime changes (including the beam mode) remain visible.
lighting = {
    "draw": "px py pz fx_ fy_ fz_ rx ry rz ux uy uz fpx",
    "prepare": "", "_shader_lamps": "", "_spot_flush": "", "_spot_add": "",
    "_vis": "x y px pz fx_ fz_ dx dz",
    "_proj": "x gy z px py pz fx_ fy_ fz_ rx ry rz ux uy uz fpx hsw hsh dx dy dz zc inv_z sx sy",
    "_glow": "x y z gy rad_px a sx sy zc px py pz dx dy dz d fpx r_world min_r bias inv_d",
    "_lights": "x y h ppm dark ca sa bgy a tx ty rc rs",
}


class ModuleNames(ast.NodeTransformer):
    """Keep live references to game globals without importing the game at build time."""
    def __init__(self, module, names):
        self.module, self.names = module, set(names.split())

    def visit_Name(self, node):
        if node.id in self.names:
            return ast.Attribute(ast.Name(self.module, ast.Load()), node.id, node.ctx)
        return node


def compile_methods(module, cls, methods, globals_, functions=None):
    ref = module + "_module"
    tree = ast.parse((src / (module+".py")).read_text(encoding="utf-8"))
    owner = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == cls)
    result = f"\ncdef object {ref}\n"
    functions = functions or {}
    for nodes, selected in ((owner.body, methods), (tree.body, functions)):
        for f in nodes:
            if isinstance(f, ast.FunctionDef) and f.name in selected:
                fields = ", ".join(f"{key}=cython.double" for key in selected[f.name].split())
                if fields:
                    result += f"@cython.locals({fields})\n"
                result += ast.unparse(ModuleNames(ref, globals_).visit(f)) + "\n"
    result += f"def install_{module}(module):\n    global {ref}\n    {ref} = module\n"
    for name in methods:
        result += f"    module.{cls}.{name} = {name}\n"
    for name in functions:
        result += f"    module.{name} = {name}\n"
    return result


code += compile_methods("night", "Night", lighting,
                        "clock _col rl vehicles LIGHT_CARS_STREET LIGHT_CARS time FAR_LIGHT2 BEAM_MAX2 "
                        "gl3d carbody LightMap renderer_v2 CELL MAX_SPOTS BEAM_LONG BEAM_WIDE carmesh GPU_BEAMS")
code += compile_methods("render", "Renderer",
                        {"_actors":"", "_draw_vehicle_models":"", "_draw_ped_models":"", "_moving_part":""},
                        "WHITE ZERO ONE UP V3 AUDIT3D RL rl Batch _keep actors birdart characterart gait_cycle "
                        "carmesh gl3d modelpool renderer_v2 time vehicles weaponart character_tier",
                        {"_rigid_mat":"x y z h pitch roll ch sh cp sp cr sr",
                         "_wheel_mat":"spin steer tx ty tz cs ss ca sa l00 l01 l02 l10 l11 l12 l20 l21 l22 "
                                      "m0 m4 m8 m12 m1 m5 m9 m13 m2 m6 m10 m14"})
generated = out.with_suffix(".pyx")
generated.write_text(code, encoding="utf-8")
subprocess.run([sys.executable, "-m", "cython", "-3", generated, "-o", out], check=True)
subprocess.run([sys.executable, "-m", "ziglang", "cc", "-shared", "-O3", "-ffp-contract=off",
                "-I", sysconfig.get_path("include"), out, lib, "-o", out.with_suffix(".pyd"), "-s"], cwd=out.parent, check=True)
binary.write_bytes(out.with_suffix(".pyd").read_bytes())
