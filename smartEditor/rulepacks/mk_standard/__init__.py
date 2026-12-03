"""Selected standard Macedonian rules grounded in the supplied references."""

from .grammar import check as _check_grammar
from .mechanics import check as _check_mechanics
from .orthography import check as _check_orthography

RULEPACKS = [
    {
        "id": "mk-standard-orthography",
        "version": "1.0",
        "locale": "mk-MK",
        "coverage": ["Macedonian Cyrillic alphabet membership", "selected fixed expressions using сѐ/се"],
        "source": "Правопис на македонскиот јазик, 2nd ed. (2017), pp. 3, 74, 78, 97",
        "runtime": "bundled rules; no PDF or network access",
    },
    {
        "id": "mk-standard-punctuation",
        "version": "1.0",
        "locale": "mk-MK",
        "coverage": ["paired Macedonian quotation marks „…“"],
        "source": "Правопис на македонскиот јазик, 2nd ed. (2017), pp. 122–123",
        "runtime": "bundled rules; no PDF or network access",
    },
    {
        "id": "mk-standard-agreement",
        "version": "1.0",
        "locale": "mk-MK",
        "coverage": ["unambiguous subject–copula person and number agreement patterns"],
        "source": "Минова-Ѓуркова, Граматика на македонскиот стандарден јазик за странци (2006), pp. 428–430",
        "runtime": "bundled rules; no PDF or network access",
    },
]


def check(text, context=None):
    """Return findings from the installed standard Macedonian rule packs."""
    context = context or {}
    findings = []
    findings.extend(_check_orthography(text, context))
    findings.extend(_check_mechanics(text, context))
    findings.extend(_check_grammar(text, context))
    return findings
