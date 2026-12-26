"""Stable text IDs for street humour and personal reactions."""
from typing import NamedTuple
from texts import TXT
from street_details import DETAILS


class Voice(NamedTuple):
    jokes: tuple
    empathy: str
    embarrassment: str
    thanks: str
    boundary: str


# Preserve these offsets when adding roles. They are independent of spawn IDs.
_START = {
    "Influenserka": 1,
    "Studentka": 13,
    "Lekarka": 25,
    "Pekarka": 37,
    "Planinarka": 49,
    "Bibliotekarka": 61,
    "Mehanicharka": 73,
    "Cvekarka": 85,
    "Fotografka": 97,
    "Volonterka": 109,
    "Trenerka": 121,
    "Novinarka": 133,
    "Arhitektka": 145,
    "Muzicharka": 157,
    "Penzionerka": 169,
    "Programerka": 181,
    "Krojacka": 193,
    "Vodichka": 205,
    "Maratonka": 217,
    "KafeGazdarica": 229,
    "Ogovaracka": 241,
    "Redarka": 253,
    "Shminkerka": 265,
    "Preprodavachka": 277,
    "Direktorka": 289,
    "Sosedka": 301,
    "Kockarka": 313,
    "Navivachka": 325,
    "Blogerka": 337,
    "Agentka": 349,
    "TetkaVrski": 361,
    "Trendseterka": 373,
    "Organizatorka": 385,
}


def _voice(key, start):
    rows = [TXT(f"street_wit.{i:04d}") for i in range(start, start + 12)]
    d = DETAILS[key]
    return Voice((d.joke, d.punchline, *rows[:8]), *rows[8:])


VOICES = {key: _voice(key, start) for key, start in _START.items()}
