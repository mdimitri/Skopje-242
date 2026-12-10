"""Short additional speech banks by trigger and language setting."""

from texts import TXT


NAGS = tuple(tuple(row.split("|")) for row in TXT("streetspeech.0001").splitlines())
SAYINGS = tuple(tuple(row.split("|")) for row in TXT("streetspeech.0002").splitlines())
THREATS = tuple(tuple(row.split("|")) for row in TXT("streetspeech.0003").splitlines())
HERO = tuple(tuple(row.split("|")) for row in TXT("streetspeech.0004").splitlines())

_ORDERS = TXT("streetspeech.0005").splitlines()
ORDERS = {
    kind: tuple(tuple(_ORDERS[tier * 5 + i].split("|")) for tier in range(3))
    for i, kind in enumerate(("stop", "arrest", "seen", "lost", "helicopter"))
}
ARREST = tuple(TXT("streetspeech.0006").split("|"))
FIGHT_QUOTES = tuple(tuple(row.split("|")) for row in TXT("streetspeech.0007").splitlines())
GUN_QUOTES = tuple(TXT("streetspeech.0008").split("|"))
