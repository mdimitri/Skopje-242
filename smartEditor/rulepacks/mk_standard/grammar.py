"""High-precision subject–copula agreement checks for Macedonian."""

import re


_PATTERN = re.compile(
    r"(?<!\w)(?P<subject>јас|тој|таа|ние|вие|тие)"
    r"\s+(?P<copula>сум|си|е|сме|сте|се|бев|беше|бевме|бевте|беа)(?!\w)",
    re.IGNORECASE,
)

_EXPECTED = {
    "јас": {"present": "сум", "past": "бев"},
    "тој": {"present": "е", "past": "беше"},
    "таа": {"present": "е", "past": "беше"},
    "ние": {"present": "сме", "past": "бевме"},
    "вие": {"present": "сте", "past": "бевте"},
    "тие": {"present": "се", "past": "беа"},
}
_PRESENT = {"сум", "си", "е", "сме", "сте", "се"}

# These strings can be valid reflexive/dative clitics after the subject, or a
# spacing ambiguity (e.g. "вие е" may have been intended as "ви е").
_CLITIC_AMBIGUITIES = {"си", "се"}
_SPACING_AMBIGUITIES = {
    ("ние", "е"), ("ние", "беше"),
    ("вие", "е"), ("вие", "беше"),
    ("тие", "е"),
}


def _match_case(source, target):
    if source.isupper():
        return target.upper()
    if source[:1].isupper():
        return target[:1].upper() + target[1:]
    return target


def check(text, context=None):
    """Review clear mismatches between an explicit pronoun and a copula.

    The check intentionally skips forms that can be clitics and common fused
    ``ни е``/``ви е`` ambiguities. It reports a suggestion without rewriting.
    """
    context = context or {}
    if str(context.get("locale", "mk-MK")).casefold() not in ("mk", "mk-mk"):
        return []
    if context.get("allow_nonstandard_grammar"):
        return []

    findings = []
    for match in _PATTERN.finditer(text):
        subject = match.group("subject").casefold()
        copula = match.group("copula").casefold()
        if copula in _CLITIC_AMBIGUITIES or (subject, copula) in _SPACING_AMBIGUITIES:
            continue
        expected = _EXPECTED.get(subject)
        if not expected:
            continue
        tense = "present" if copula in _PRESENT else "past"
        if copula == expected[tense]:
            continue
        replacement = expected[tense]
        replacement = _match_case(match.group("copula"), replacement)
        findings.append({
            "rule_id": "mk.grammar.subject_predicate.copula_agreement",
            "type": "grammar_agreement",
            "severity": "review",
            "message": f"The explicit subject {match.group('subject')!r} and copula {match.group('copula')!r} do not agree in standard Macedonian person/number. This local pattern cannot decide whether the wording is deliberate dialogue.",
            "suggestion": replacement,
            "confidence": 0.86,
            "source": "Минова-Ѓуркова, Граматика на македонскиот стандарден јазик за странци (2006), pp. 428–430",
            "start_offset": match.start("copula"),
            "end_offset": match.end("copula"),
            "matched_text": match.group("copula"),
            "replacement": replacement,
        })
    return findings
