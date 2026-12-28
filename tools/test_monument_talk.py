"""Run with --city to check the installed Centar models and baked placements."""
import json
import math
from pathlib import Path
import pickle
import sys
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from monument_talk import AUDIO, Encounter, LINES, PAIRS, aim


def camera(p, q):
    def vec(x, y, z):
        return NS(x=x, y=y, z=z)
    return NS(position=vec(*p), target=vec(*q), fovy=55.)


def run():
    world = NS(posts=[(287.3, 151.6, 3.3, -1, 30)], edges_near=lambda *a: ())
    talk = Encounter(world)
    point = talk.points["alex"]
    cam = camera((287, 2, 170), point)
    assert aim(world, talk.points, cam) == "alex"
    world.edges_near = lambda *a: [(280, 160, 300, 160)]
    assert aim(world, talk.points, cam) is None
    world.edges_near = lambda *a: ()
    aud = NS(ok=False, master=1., muted=False, bus={"speech": 1.}, speaking=lambda: False, set_duck=lambda value: None)

    def advance(n, view=cam, busy=False):
        for _ in range(n):
            talk.tick(.05, view, aud, busy, False)

    advance(80)
    assert math.isclose(talk.stare_progress, .5)
    away = camera((287, 2, 170), (287, 2, 190))
    advance(20, away)
    assert talk.target is None and math.isclose(talk.held, 3.5)
    advance(10)
    assert math.isclose(talk.stare_progress, .5)
    advance(161, away)
    assert talk.stare_progress == 0 and not talk.visits
    talk.points["philip"] = (300, 2, 170)
    advance(40)
    advance(1, away)
    advance(1, camera((287, 2, 170), talk.points["philip"]))
    assert talk.target == "philip" and math.isclose(talk.held, .05)
    advance(150)
    assert not talk.line and talk.duck < 1
    advance(1, None)
    assert talk.duck == 1 and talk.stare_progress == 0
    advance(159)
    assert not talk.line
    aud.speaking = lambda: True
    advance(2)
    assert talk.stare_progress == 1 and not talk.line
    aud.speaking = lambda: False
    advance(1)
    assert talk.line == ("alex", 1) and talk.stare_progress == 0
    advance(150)
    assert talk.line == ("alex", 2)
    advance(500)
    assert not talk.line and talk.duck == 1 and talk.visits["alex"] == 1
    advance(1, None)
    advance(161)
    assert talk.line == ("alex", 3)
    advance(1, busy=True)
    assert not talk.line and talk.duck == 1
    assert talk.script("philip", False) == [("philip", 3)]
    assert talk.script("alex", False) == [("alex", 4)]
    assert talk.script("philip", False) == [("philip", 4)]
    assert talk.script("justinian", True) == [("justinian", 3)]
    assert talk.script("samuil", False)[-1] == ("justinian", 2)
    talk.script("cyril", False)
    assert talk.script("methodius", False) == [("cyril", 2), ("methodius", 2), ("cyril", 3), ("methodius", 3)]
    for a, b in PAIRS:
        talk.points.update({a: point, b: point})
        assert talk.script(a, False) == [(a, 1)]
        assert talk.script(b, False) == [(a, 2), (b, 2)]
    expected = {f"{key}_{i}.ogg" for key, rows in LINES.items() for i in range(1, len(rows))}
    actual = {f.name for f in AUDIO.glob("*.ogg") if f.stat().st_size > 1000}
    assert expected == actual, expected ^ actual
    print(len(LINES), "voices,", len(expected), "lines")


def city():
    with (ROOT / "data/cache/world/props.pkl").open("rb") as f:
        posts = pickle.load(f)["posts"]
    world = NS(posts=posts, statue_sets={}, edges_near=lambda *a: ())
    base = Encounter(world).points
    assert "alex" in base and "philip" in base
    aek = ROOT / "assets/buildings/osm_229930501_AEK/manifest.json"
    world.statue_sets["aek"] = json.loads(aek.read_text(encoding="utf-8"))[0]["solids"]
    for f in (ROOT / "assets/buildings").glob("osm_square_*/manifest.json"):
        data = json.loads(f.read_text(encoding="utf-8"))[0]
        world.statue_sets[data["osm"].removeprefix("osm_square_")] = data.get("solids", [])
        for x, z, r in data.get("dropPosts", []):
            world.posts = [p for p in world.posts if math.hypot(p[0]-x, p[1]-z) >= r]
    points = Encounter(world).points
    assert set(points) == set(LINES) - ({"gjorce"} - set(base)), set(points) ^ set(LINES)
    assert len(set(points.values())) == len(points)
    for key, (x, y, z) in points.items():
        assert aim(world, points, camera((x-5, y-2, z+4), (x, y, z))) == key, key
    print(len(base), "base targets,", len(points), "with Ultra")


if __name__ == "__main__":
    if "--city" in sys.argv:
        city()
    run()
