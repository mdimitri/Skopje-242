"""Ликови што можеш да ги избереш на почеток (од likovi.txt).  Сликите (карикатури) се во assets/likovi/<id>.jpg;
ако некоја недостасува, се црта привремена картичка.  Статистиките се текст; во играта влијае само почетниот паричник."""
from texts import TXT
import os
import hero_profiles
import hero_names

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR = os.path.join(ROOT, "assets", "likovi")

# id, име, статистики (според likovi.txt), почетни пари
LIKOVI = [
    ("kumplung", TXT("characters.0001"), TXT("characters.0002"), 250),
    ("maca", TXT("characters.0003"), TXT("characters.0004"), 400),
    ("mile", TXT("characters.0005"), TXT("characters.0006"), 300),
    ("stojan", TXT("characters.0007"), TXT("characters.0008"), 30),
    ("influenser", TXT("characters.0009"), TXT("characters.0010"), 200),
    ("influenserka", TXT("characters.0011"), TXT("characters.0012"), 200),
    ("tetkica", TXT("characters.0013"), TXT("characters.0014"), 150),
    ("baba", TXT("characters.0015"), TXT("characters.0016"), 900),
    ("dedo", TXT("characters.0017"), TXT("characters.0018"), 0),
    ("pandur", TXT("characters.0019"), TXT("characters.0020"), 250),
    ("doktor", TXT("characters.0021"), TXT("characters.0022"), 1500),
    ("mali", TXT("characters.0023"), TXT("characters.0024"), 100),
    ("radnik", TXT("characters.0025"), TXT("characters.0026"), 50),
    ("burek", TXT("characters.0027"), TXT("characters.0028"), 120),
    ("boza", TXT("characters.0029"), TXT("characters.0030"), 180),
    ("fitka", TXT("characters.0031"), TXT("characters.0032"), 220),
    ("bilder", TXT("characters.0033"), TXT("characters.0034"), 350),
    ("shmizla", TXT("characters.0035"), TXT("characters.0036"), 300),
    ("palavko", TXT("characters.0037"), TXT("characters.0038"), 20),
    ("srednoskolec", TXT("characters.0039"), TXT("characters.0040"), 40),
    ("vojnik", TXT("characters.0041"), TXT("characters.0042"), 150),
    ("navivac", TXT("characters.0043"), TXT("characters.0044"), 80),
    ("administratorka", TXT("characters.0045"), TXT("characters.0046"), 280),
    ("nastavnica", TXT("characters.0047"), TXT("characters.0048"), 260),
]


LIKOVI = [(h, hero_names.NAMES.get(h, n), st, m) for h, n, st, m in LIKOVI]      # full names (Инфлуенсер Давид ...)


def image_path(i, variant=""):
    name = LIKOVI[i][0]
    if variant:
        name += "_" + variant
    p = os.path.join(DIR, name + ".jpg")
    return p if os.path.exists(p) else None


def set_hero(i):
    """Stats -> gameplay multipliers (actors.HERO): speed, fight damage dealt/taken, car steering response."""
    import actors
    import characterart
    actors.HERO["height"] = characterart.scale(100 + i % len(LIKOVI))
    hid = LIKOVI[i % len(LIKOVI)][0]
    st = lambda k: hero_profiles.stat(hid, k)
    actors.HERO["spd"] = 0.7 + 0.6 * st("brzina") / 100           # 10 -> 0.76, 50 -> 1.0, 100 -> 1.3
    actors.HERO["str"] = 0.5 + 1.0 * st("sila") / 100            # punches and kicks hit harder / softer
    actors.HERO["end"] = 1.4 - 0.8 * st("izdrzlivost") / 100     # damage taken in fights
    actors.HERO["drv"] = 0.6 + 0.8 * st("vozenje") / 100         # how fast the steering follows the keys
    actors.HERO["top"] = 0.8 + 0.4 * st("vozenje") / 100         # car top speed: 0 -> 0.8x, 50 -> 1.0x, 100 -> 1.2x
    actors.HERO["acc"] = 0.75 + 0.5 * st("vozenje") / 100        # car acceleration


def apply(sim, i):
    """Применува одбран лик на новата игра."""
    sim.lik = i % len(LIKOVI)
    set_hero(i)
    try:
        sim.money = hero_profiles.profile(LIKOVI[i % len(LIKOVI)][0])["money"]
    except Exception:  # noqa: BLE001
        pass
