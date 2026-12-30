"""Build the optional Windows frame extension with CPython 3.12 x64, Cython 3.3.2 and ziglang 0.14.1.

build_frame.py                  build for this Python
build_frame.py --windows DIR    build the Windows extension on Linux; DIR is an unpacked Windows Python (its NuGet package's tools folder)
build_frame.py --check          exit 1 when the committed Windows extension does not match its sources; needs neither compiler"""
import argparse
from pathlib import Path
import ast
import builtins
import hashlib
import json
import os
import subprocess
import symtable
import sys
import sysconfig

root = Path(__file__).resolve().parents[1]
src = root / "src"
sys.path.insert(0, str(src))
os.environ["SK242_NATIVE"] = "0"      # a loaded extension cannot be overwritten on Windows
import frame_native  # noqa: E402
import frame_calls  # noqa: E402

parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument("--windows", type=Path)
parser.add_argument("--check", action="store_true")
args = parser.parse_args()
windows = args.windows or args.check or sys.platform == "win32"
out = root / "tmp" / "_frame.c"
out.parent.mkdir(exist_ok=True)
python = args.windows or Path(sys.base_prefix)
include = python / "include" if args.windows else sysconfig.get_path("include")
binary = src / ("_frame" + (".cp312-win_amd64.pyd" if windows else sysconfig.get_config_var("EXT_SUFFIX")))
functions = {"trafficproc": {}}      # digest of every compiled function: frame_native.install() compares them at startup


def stamp(module, text, node):
    functions.setdefault(module, {})[node.name] = frame_native.digest("\n".join(text.split("\n")[node.lineno-1:node.end_lineno]))


def used_globals(table):
    names = {s.get_name() for s in table.get_symbols() if s.is_global()}
    return names.union(*(used_globals(c) for c in table.get_children()))


# Compile the reference motion code itself to keep the two implementations aligned.
traffic = (src / "trafficproc.py").read_text(encoding="utf-8")
types = {"_glide": "t frame_dt k cv w", "_ease_z": "k", "_settle": "frame_dt",
         "_reckon": "step_dt lag old_x old_y old_h frame_dt w cv tx ty th w_old px py ph ex ey eh k"}
code = (src / "_frame.pyx").read_text()
for node in ast.parse(traffic).body:
    if isinstance(node, ast.Assign) and ast.unparse(node.targets[0]) == "GLIDE_TAU":
        code += "\ncdef double " + ast.unparse(node) + "\n"
    if isinstance(node, ast.FunctionDef) and node.name in types:
        stamp("trafficproc", traffic, node)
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
        self.module, self.names = module, names

    def visit_Name(self, node):
        if node.id in self.names:
            return ast.Attribute(ast.Name(self.module, ast.Load()), node.id, node.ctx)
        return node


def compile_methods(module, cls, methods, globals_, helpers=None, *, group=None):
    text = (src / (module+".py")).read_text(encoding="utf-8")
    module = Path(module).name
    if group:
        module += "_" + group
    ref = module + "_module"
    tree = ast.parse(text)
    scopes = {c.get_name(): c for c in symtable.symtable(text, module, "exec").get_children()}
    owners = {}
    groups = []
    for name in (cls,) if isinstance(cls,str) else cls:
        owner = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == name)
        for c in scopes[name].get_children():
            if c.get_name() in methods:
                owners[c.get_name()] = name
                scopes[c.get_name()] = c
        groups.append((owner.body,methods))
    result = f"\ncdef object {ref}\n"
    helpers = helpers or {}
    # Leave variables captured by a generator or nested function boxed.
    # Cython warns about uninitialized reads when assigning C types to them.
    known = {*globals_.split(), *methods, *helpers, *dir(builtins), "math"}
    missing = set().union(*(used_globals(scopes[name]) for name in (*methods, *helpers))) - known
    if missing:
        raise SystemExit(f"{module}.py: add {' '.join(sorted(missing))} to the globals passed to compile_methods")
    for nodes, selected in groups + [(tree.body,helpers)]:
        for f in nodes:
            if isinstance(f, ast.FunctionDef) and f.name in selected:
                stamp(module, text, f)
                references = used_globals(scopes[f.name]).intersection(globals_.split())
                fields = ", ".join(f"{key}=cython.double" for key in selected[f.name].split())
                if fields:
                    result += f"@cython.locals({fields})\n"
                if selected is methods:
                    f.name = module+"_"+f.name
                result += ast.unparse(ModuleNames(ref, references).visit(f)) + "\n"
    result += f"def install_{module}(module):\n    global {ref}\n    {ref} = module\n"
    for name in methods:
        result += f"    module.{owners[name]}.{name} = {module}_{name}\n"
    for name in helpers:
        result += f"    module.{name} = {name}\n"
    return result


code += compile_methods("places", "Places", {"where": "x y a nx ny d bd"}, "SMALL_AREA",
                        {"_inside": "x y xi yi xj yj"})
code += compile_methods("npclife", "WorldIndex",
                        {"poi_pools": "x y max_d max_d2 dx dy d2", "hood_at": "x y hx hy d bd"}, "")
code += compile_methods("hud", (), {}, "RL _mm_quad", {
    "_mm_traffic": "cx cy wr ox oy scale x y w h mx my rr bx by qx qy"})
code += compile_methods("hud", "Hud", {"draw":""},
                        "DEATH_REASONS RL TXT _MM_RING _draw_network _mm_disc _mm_traffic font hk maplegend rl time vehicles wantedhud",
                        group="Hud")
code += compile_methods("actors", "Sim", {"update":"dt", "_traffic_crashes":"", "_parked":""},
                        "CIRC FUEL_KM KO_RECOVER_S LOD_FAR2 LOD_NEAR2 WEAPONS WRECK_FADE _At _RAD _apart actions "
                        "body_pairs body_physics bump characterart clear_secs clock collide_bodies collide_static drive "
                        "escride fly kernels push_from_box settle suspension trains vehicles _cells_flat _near_flat door_point slang Body",
                        group="Sim")
code += compile_methods("actors", "Traffic", {
                        "update":"dt fx fy",
                        "scan":"rng_ahead ox oy back ch_ hx hy rx ry cx cy ex ey bx_ by_ hwc hlc dx dy fwd lat angle ca sa hl width gap",
                        "_ped_gap":"hx hy hl hw cvx cvy horizon radius dx dy rvx rvy fwd lat d",
                        "_route_gap":"reach along offset forward x y h lateral ahead",
                        "_cross":"horizon v hx hy hwc hlc R dx dy ch ovx ovy ospeed rvx rvy vv t px py sa hw hl g"},
                        "Walker _corners corridor_entry Body Car TRAFFIC_PED_MODES TRAFFIC_SPEED_FACTOR _PED_R _lod_far _rank articulated_steer_limit "
                        "brake_speed follow_speed garbage lane_bounds movement_lanes parts pivot_x ride tow turn_indicator "
                        "turn_radius_factor vehicles", group="Traffic")
code += compile_methods("trains", "Line", {"at":"s t"}, "")
code += compile_methods("pedsmooth", (), {}, "C HOLD MAX_SPEED MAX_TURN SNAP TAU _gait _state _swept time",
                        {"_gait":"", "smooth":"x z h dt ease dx dz step turn"})
code += compile_methods("gl3d", (), {}, "_sun_state _wet_state _lamp_state _put ffi rl BEAM_RAYS _uniform_driver",
                        {"_sun_push":"", "_lamp_push":"", "_wet_push":"", "_put":""})
code += compile_methods("trafficproc", "TrafficProc", {"step": "dt fx fy frame_dt", "peds_post": "fx fy d2",
                        "_partition": "x ax margin hysteresis"},
                        "DISPATCH_MIN_S MAX_CATCHUP PEDS_ON REPLY_TIMEOUT _SETTERS _assign1 _set _state "
                        "actors np pickle shards time _glide _reckon _settle PED_BACK2 PED_OUT2")
code += "".join(f"    module.{name} = {name}\n" for name in types)
code += compile_methods("actors", "Peds",
                        {"update":"dt fx fy dt0 px_ py_ d2_", "_build_crowd_grid":"fx fy",
                         "_crowd_steer":"ux uy rp sx sy px py pvx pvy rx ry d2 rvx rvy rv2 t_cpa mx my md2 min_sep md w_u side_sign nx ny nl",
                         "_step_walk":"dt prog_t round_r wx wy dx dy distance vv move ux uy nx ny th",
                         "_separate":"dt fx fy k ra rb ex ey d2 r d push wa nx ny ax2 ay2 bx2 by2 ov vn"},
                        "Car HERO LOD_FAR2 LOD_NEAR2 TXT Traffic _CELL _PED_R _cells_flat _near_flat "
                        "begin_frame bible_lines bump_lines clear_secs convo crosses_wall lines peds_lines "
                        "push_from_box talk vehicles _PED_R_LEN _PED_R_TAB over_budget")
code += compile_methods("world", "World",
                        {"th":"x y st fx fy tx ty a b", "ground_y":"", "_ground_y_uncached":"x y st dx dy fx fy mx my tx ty gi gin a b t inv_cell",
                         "level":"", "on_island":"", "surface":"", "quay_cut":"",
                         "_road_surface_height":"x y", "pedestrian_ground":"x y",
                         "_between_carriageways":"x y ax ay dx dy half l2 t px py d l g ux uy vx vy g2 ux2 uy2 vx2 vy2"},
                        "_GROUND_MISS zlib")
code += compile_methods("gtchall", "Hall", {"in_hall":"x z x0 x1 z0 z1"}, "",
                        {"_in":"x z ax az bx bz"})
code += compile_methods("maplayers", "Layers", {"clusters":"", "minimap":""},
                        "defaultdict ICONS chain live_points rl vehicles", {"live_points":""})

code += compile_methods("markets", (), {}, "marketmoves", {
    "stall":"hour t phase density step", "approach":"step u",
    "crowd":"hour t u v cx cz turn h", "browsers":"t hour width length speed walk phase u turn angle"})
code += compile_methods("renderer_v2/motion","Motion",{"draw":""},"LIVE TOPOLOGY rl RL driver")
code += compile_methods("night", "Night", lighting,
                        "clock _col rl vehicles LIGHT_CARS_STREET LIGHT_CARS time FAR_LIGHT2 BEAM_MAX2 "
                        "gl3d carbody LightMap CELL MAX_SPOTS BEAM_LONG BEAM_WIDE carmesh GPU_BEAMS")
code += compile_methods("render", ("Renderer","Frustum"),
                        {"draw":"", "_submit_models":"", "_visible_meshes":"", "_collect_models":"",
                         "_actors":"rx0 ry0 rx1 ry1 mcx mcz far2",
                         "_draw_vehicle_models":"", "_draw_ped_models":"fpx height_px", "_moving_part":"", "shadow_actors":"x z",
                         "_in":"x z pad", "_cached_ped":"", "ped_model":"", "_ped_visual":"", "market_tick":"",
                         "depth":"x y z px py pz fx fy fz", "sphere":"x y z r px py pz dx dy dz zc xc yc"},
                        "DETAIL_MATS Frustum LOD_PPM WIND_SWAY _gl actor_view bake bind_graphics farview fieldart grass os np carsketch "
                        "heromesh WHITE ZERO ONE UP V3 AUDIT3D RL rl Batch _keep actors birdart characterart gait_cycle "
                        "carmesh gl3d modelpool time vehicles weaponart character_tier "
                        "civicmoves rescueart streetreactions _tumble_mat",
                        {"_rigid_mat":"x y z h pitch roll ch sh cp sp cr sr",
                         "_wheel_mat":"spin steer tx ty tz cs ss ca sa l00 l01 l02 l10 l11 l12 l20 l21 l22 "
                                      "m0 m4 m8 m12 m1 m5 m9 m13 m2 m6 m10 m14"})
pyx = frame_native.digest((src / "_frame.pyx").read_text(encoding="utf-8"))
bindings = frame_calls.generate()
code += bindings
binding_hash = frame_native.digest(bindings)
if args.check:
    built = frame_native.read_manifest()
    current = built.get("bindings") == binding_hash and built.get("functions") == functions and frame_native.matches(built, binary)
    print("_frame is up to date" if current else "_frame is out of date: run tools/build_frame.py")
    sys.exit(not current)
code += f"\nFUNCTIONS = { {module: list(names) for module, names in functions.items()} !r}\n"
generated = out.with_suffix(".pyx")
generated.write_text(code, encoding="utf-8")
subprocess.run([sys.executable, "-m", "cython", "-3", "-Werror", generated, "-o", out], check=True)
command = [sys.executable, "-m", "ziglang", "cc", "-shared", "-O3", "-ffp-contract=off", "-I", include, out]
if windows:
    command += [python / "libs" / "python312.lib", "-target", "x86_64-windows-gnu"]
else:
    command.append("-fPIC")
built = out.with_suffix(binary.suffix)
subprocess.run([*command, "-o", built, "-s"], cwd=out.parent, check=True)
binary.write_bytes(built.read_bytes())
(src / "_frame.json").write_text(json.dumps({"binary": hashlib.sha1(binary.read_bytes()).hexdigest(), "pyx": pyx,
                                             "bindings": binding_hash, "functions": functions}, indent=1) + "\n", encoding="utf-8")
