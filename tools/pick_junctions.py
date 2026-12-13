"""Pick test junctions spread over a built world: signalised, unsignalised and roundabout, at least --sep m apart.
  python3 tools/pick_junctions.py <world> [--n 12] [--sep 180] [--margin 250]  -> prints one 'kind x,y' per line"""
import argparse, math, os, random, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
ap = argparse.ArgumentParser(); ap.add_argument("world"); ap.add_argument("--n", type=int, default=12)
ap.add_argument("--sep", type=float, default=180); ap.add_argument("--margin", type=float, default=250); ap.add_argument("--seed", type=int, default=1)
a = ap.parse_args()
import signals, world as W
w = W.World(a.world, lean=True)
litp = [p for p, _ in signals.Signals(w).nodes.values()]
deg, pos, round_ = {}, {}, set()
ow = {}
for e in w.edges:                                                   # a roundabout: a short closed ring of one-way edges
    if e["drive"] and e["ow"]:
        ow.setdefault(e["a"], []).append((e["b"], e["len"]))
for n0 in ow:
    if n0 in round_:
        continue
    stack = [(n0, 0.0, [n0])]
    while stack:
        n, d, path = stack.pop()
        for m, ln in ow.get(n, ()):
            if m == n0 and len(path) >= 3 and d + ln < 300.0:
                round_.update(path)
                stack = []
                break
            if m not in path and len(path) < 8 and d + ln < 300.0:
                stack.append((m, d + ln, path + [m]))
for e in w.edges:
    if not e["drive"] or e["cls"] in ("service", "track", "living_street"):
        continue
    for n, p in ((e["a"], e["pts"][0]), (e["b"], e["pts"][-1])):
        deg[n] = deg.get(n, 0) + 1
        pos[n] = p
cands = [n for n, d in deg.items() if d >= 3 and abs(pos[n][0]) < w.hx - a.margin and abs(pos[n][1]) < w.hy - a.margin]
rng = random.Random(a.seed); rng.shuffle(cands)
want = {"signal": a.n // 2, "plain": a.n - a.n // 2 - min(2, len(round_)), "round": min(2, len(round_))}
picked = []
for kind in ("signal", "round", "plain"):
    for n in cands:
        k = "signal" if any((pos[n][0] - lx) ** 2 + (pos[n][1] - ly) ** 2 < 400 for lx, ly in litp) else "round" if n in round_ else "plain"
        if k != kind or sum(1 for p in picked if p[0] == kind) >= want[kind]:
            continue
        if kind == "plain" and deg[n] < 4 and sum(1 for p in picked if p[0] == kind) < want[kind] // 2:
            continue                                                # half the plain ones are 4-way
        x, y = pos[n]
        if all(math.hypot(x - px, y - py) >= a.sep for _, px, py in picked):
            picked.append((kind, x, y))
for k, x, y in picked:
    print(f"{k} {x:.0f},{y:.0f}")
