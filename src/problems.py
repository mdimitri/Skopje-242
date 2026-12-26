"""Пешаци со проблеми: смешни, малку избезумени реплики за ситните (и не толку ситни) маки на Скопјанците.
Општите важат за секого; по тип има дополнителни.  Од мене, непроверено од мајчин говорител (docs/TEXT_SOURCES.md)."""

from texts import TXT
GENERIC = [
    TXT("problems.0001"), TXT("problems.0002"),
    TXT("problems.0003"), TXT("problems.0004"),
    TXT("problems.0005"), TXT("problems.0006"),
    TXT("problems.0007"), TXT("problems.0008"),
    TXT("problems.0009"), TXT("problems.0010"),
    TXT("problems.0011"), TXT("problems.0012"),
    TXT("problems.0013"), TXT("problems.0014"),
    TXT("problems.0015"), TXT("problems.0016"),
    TXT("problems.0017"), TXT("problems.0018"),
    TXT("problems.0019"), TXT("problems.0020"),
    TXT("problems.0021"), TXT("problems.0022"),
    TXT("problems.0023"), TXT("problems.0024"),
    TXT("problems.0025"), TXT("problems.0026"),
    TXT("problems.0027"), TXT("problems.0028"),
    TXT("problems.0029"), TXT("problems.0030"),
    TXT("problems.0031"), TXT("problems.0032"),
    TXT("problems.0033"), TXT("problems.0034"),
    TXT("problems.0035"), TXT("problems.0036"),
    TXT("problems.0037"), TXT("problems.0038"),
    TXT("problems.0039"), TXT("problems.0040"),
    TXT("problems.0041"), TXT("problems.0042"),
    TXT("problems.0043"), TXT("problems.0044"),
    TXT("problems.0045"), TXT("problems.0046"),
    TXT("problems.0047"), TXT("problems.0048"),
    TXT("problems.0049"), TXT("problems.0050"),
    TXT("problems.0051"), TXT("problems.0052"),
    TXT("problems.0053"), TXT("problems.0054"),
    TXT("problems.0055"), TXT("problems.0056"),
    TXT("problems.0057"), TXT("problems.0058"),
    TXT("problems.0059"), TXT("problems.0060"),
    TXT("problems.0061"), TXT("problems.0062"),
    TXT("problems.0063"), TXT("problems.0064"),
    TXT("problems.0065"), TXT("problems.0066"),
    TXT("problems.0067"), TXT("problems.0068"),
    TXT("problems.0069"), TXT("problems.0070"),
    TXT("problems.0071"), TXT("problems.0072"),
    TXT("problems.0073"), TXT("problems.0074"),
]

TYPE = {
    "Baba": [TXT("problems.0075"), TXT("problems.0076"), TXT("problems.0077")],
    "Chichko": [TXT("problems.0078"), TXT("problems.0079"), TXT("problems.0080")],
    "Penzioner": [TXT("problems.0081"), TXT("problems.0082")],
    "Student": [TXT("problems.0083"), TXT("problems.0084"), TXT("problems.0085")],
    "Biznismen": [TXT("problems.0086"), TXT("problems.0087"), TXT("problems.0088")],
    "Dete": [TXT("problems.0089"), TXT("problems.0090"), TXT("problems.0091")],
    "Rabotnik": [TXT("problems.0092"), TXT("problems.0093"), TXT("problems.0094")],
    "Devojka": [TXT("problems.0095"), TXT("problems.0096"), TXT("problems.0097")],
    "Buregdzija": [TXT("problems.0098"), TXT("problems.0099"), TXT("problems.0100")],
    "Pandur": [TXT("problems.0101"), TXT("problems.0102"), TXT("problems.0103")],
    "Pop": [TXT("problems.0104"), TXT("problems.0105"), TXT("problems.0106")],
    "Hipster": [TXT("problems.0107"), TXT("problems.0108"), TXT("problems.0109")],
    "Influenser": [TXT("problems.0110"), TXT("problems.0111"), TXT("problems.0112")],
    "Turist": [TXT("problems.0113"), TXT("problems.0114"), TXT("problems.0115")],
    "Gastarbajter": [TXT("problems.0116"), TXT("problems.0117"), TXT("problems.0118")],
    "Advokat": [TXT("problems.0119"), TXT("problems.0120")],
    "Navivach": [TXT("problems.0121"), TXT("problems.0122"), TXT("problems.0123")],
    "Teretana Brat": [TXT("problems.0124"), TXT("problems.0125"), TXT("problems.0126")],
    "Kiosk Chika": [TXT("problems.0127"), TXT("problems.0128"), TXT("problems.0129")],
    "Ribar": [TXT("problems.0130"), TXT("problems.0131"), TXT("problems.0132")],
    "Nevesta": [TXT("problems.0133"), TXT("problems.0134"), TXT("problems.0135")],
    "Dostavuvach": [TXT("problems.0136"), TXT("problems.0137"), TXT("problems.0138")],
    "Telefonash": [TXT("problems.0139"), TXT("problems.0140")],
    "Majka so Kolichka": [TXT("problems.0141"), TXT("problems.0142")],
    "Komunalec": [TXT("problems.0143"), TXT("problems.0144")],
    "Parkingar": [TXT("problems.0145"), TXT("problems.0146")],
    "Golabar": [TXT("problems.0147"), TXT("problems.0148")],
    "Jogger": [TXT("problems.0149"), TXT("problems.0150")],
}


from street_profiles import STORIES
from street_profiles import DETAILS
TYPE.update({key: TYPE.get(key, []) + [s.problem, DETAILS[key].gripe, f"Доцнам, а треба {s.task}."] for key, s in STORIES.items()})


def for_arch(arch):
    """What a pedestrian of type `arch` (internal id) can complain about: the type's own lines plus the general ones (<= 88 letters so the speaker can say them)."""
    return [x for x in TYPE.get(arch, []) * 2 + GENERIC if len(x) <= 88] or GENERIC[:5]
