"""Fails if any text the loading screen can show contains Latin letters.  Run: python tools/check_splash.py"""
import os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "src"), os.path.join(ROOT, "tools")]
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
LAT = re.compile(r"[A-Za-z]")
try:
    import pyray  # noqa: F401
except ImportError:                      # headless box: only the text matters
    from unittest.mock import MagicMock
    for _m in ("pyray", "font", "poster"):
        sys.modules.setdefault(_m, MagicMock())
import strings as T, slang, ui   # noqa: E402

bad = []
def chk(where, s):
    s = re.sub(r"\{\w+\}", "", s)         # format placeholders are filled before drawing
    if isinstance(s, str) and LAT.search(s):
        bad.append((where, s))

for name in ("STAGE", "BUILD", "LAYER", "WARN", "NOTE"):
    for k, v in getattr(T, name).items():
        chk(f"strings.{name}[{k}]", v)
for name in dir(T):
    if name.isupper() or name.startswith("L_") or name in ("KB", "MB"):
        v = getattr(T, name)
        if isinstance(v, str) and name not in ("TITLE_",):
            chk(f"strings.{name}", v)
for name in ("MK_LEG", "MK_PART", "MK_NOTE", "MK_SUB"):
    for k, v in getattr(ui, name).items():
        chk(f"ui.{name}[{k}]", v)
for q in slang.LOADING_QUIPS:
    chk("slang.LOADING_QUIPS", q)
# every loading-screen label must have a real translation (mk() is only a safety net, never a translator)
import ast, glob   # noqa: E402
all_labels = set(T.BUILD) | set(ui.MK_NOTE) | set(ui.MK_SUB)
for f in glob.glob(os.path.join(ROOT, "tools", "*.py")):
    tree = ast.parse(open(f, encoding="utf-8-sig").read())
    uses_progress = any((isinstance(n, ast.ImportFrom) and n.module == "progress") or
                        (isinstance(n, ast.Import) and any(a.name == "progress" for a in n.names)) for n in ast.walk(tree))
    name = os.path.basename(f)

    def label_arg(call, pos, keyword=None):
        if len(call.args) > pos and isinstance(call.args[pos], ast.Constant) and isinstance(call.args[pos].value, str):
            return call.args[pos].value
        for kw in call.keywords:
            if kw.arg == keyword and isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str):
                return kw.value.value
        return None

    road_labels = {}
    if name == "roads3d.py":
        for n in ast.walk(tree):
            if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "label" for t in n.targets):
                road_labels["label"] = [x.value for x in ast.walk(n.value) if isinstance(x, ast.Constant) and isinstance(x.value, str)]

    for n in ast.walk(tree):
        if not isinstance(n, ast.Call):
            continue
        nm = getattr(n.func, "id", getattr(n.func, "attr", ""))
        if uses_progress and nm in ("phase", "Bar", "each"):
            value = label_arg(n, 1 if nm == "each" else 0, "label")
            if value and value not in T.BUILD:
                bad.append((name, f"no translation in strings.BUILD: {value!r}"))
        elif uses_progress and nm in ("span", "frac"):
            value = label_arg(n, 3 if nm == "span" else 1, "sub")
            if value and value not in ui.MK_SUB:
                bad.append((name, f"no translation in ui.MK_SUB: {value!r}"))
        elif uses_progress and nm in ("tile_plan", "tile_items"):
            value = label_arg(n, 0 if nm == "tile_plan" else 1, "label")
            if value and value not in all_labels:
                bad.append((name, f"no translation for tile label: {value!r}"))
        elif name == "roads3d.py" and nm == "prog":
            value = label_arg(n, 1, "sub")
            values = [value] if value else road_labels.get(ast.unparse(n.args[1]), []) if len(n.args) > 1 else []
            for value in values:
                if value not in ui.MK_SUB:
                    bad.append((name, f"no translation in ui.MK_SUB: {value!r}"))

# Cached stage names are sent as sub-labels while the loading screen reuses them.
import stages   # noqa: E402
for stage, _, _ in stages.layout()[3][:-1]:
    if stage not in ui.MK_SUB:
        bad.append(("stages.py", f"no translation in ui.MK_SUB: {stage!r}"))
# every English label/sub the build tools emit must come out Cyrillic through the loader's own translation
srcs = open(os.path.join(ROOT, "src", "main.py"), encoding="utf-8").read()
for f in os.listdir(os.path.join(ROOT, "tools")):
    if f.endswith(".py"):
        t = open(os.path.join(ROOT, "tools", f), encoding="utf-8").read()
        for m in re.finditer(r'(?:span\([^"\n]*?,\s*[\d.]+,\s*[\d.]+,\s*|Bar\()"([^"]+)"', t):
            chk(f"tools/{f} sub/label {m[1]!r}", ui.mk(ui.MK_SUB.get(m[1], T.BUILD.get(m[1], m[1]))))
for m in re.finditer(r'loader\.(?:tick\([^,]+,\s*|say\()f?"([^"{]+)', srcs):
    if LAT.search(m[1]) and m[1] not in all_labels and not any(r.pattern.startswith('^' + m[1]) or r.match(m[1]) for r, _ in ui.MK_RE):
        bad.append(("main.py", f"note has no translation in ui.MK_NOTE: {m[1]!r}"))
for note, expected in (("chunk 3/40", "Вчитани делови 3/40"), ("12 / 90 MB", "12 од 90 МБ"),
                       ("unknown step", "Обработка на податоците")):
    if ui.Loader._tr(note) != expected:
        bad.append((note, ui.Loader._tr(note)))
for label in re.findall(r'progress\([^\n]*?, "([^"]+)"\)', open(os.path.join(ROOT, "src", "compounds.py"), encoding="utf-8").read()):
    if label not in ui.MK_SUB:
        bad.append(("compounds.py", label))
if bad:
    for w, s in bad:
        print("LATIN:", w, "->", s)
    sys.exit(1)
print("splash strings: all Cyrillic")
