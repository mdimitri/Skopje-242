"""Conservative, reference-backed Macedonian orthography findings."""

import re


_EXPRESSIONS = (
    (
        re.compile(r"(?<!\w)се\s+на\s+се(?!\w)", re.IGNORECASE),
        "Правопис на македонскиот јазик, 2nd ed. (2017), p. 78",
    ),
    (
        re.compile(r"(?<!\w)се\s+(?:уште|повеќе|помалку|погоре|подолу)(?!\w)", re.IGNORECASE),
        "Правопис на македонскиот јазик, 2nd ed. (2017), p. 78",
    ),
    (
        re.compile(r"(?<!\w)од\s+се\s+срце(?!\w)", re.IGNORECASE),
        "Правопис на македонскиот јазик, 2nd ed. (2017), p. 74",
    ),
    (
        re.compile(r"(?<!\w)пред\s+се(?!\w)", re.IGNORECASE),
        "Правопис на македонскиот јазик, 2nd ed. (2017), p. 97",
    ),
    (
        re.compile(r"(?<!\w)при\s+се\s+што(?!\w)", re.IGNORECASE),
        "Правопис на македонскиот јазик, 2nd ed. (2017), p. 78",
    ),
)


def _quantifier_case(token):
    if token.isupper():
        return "СЀ"
    if token[:1].isupper():
        return "Сѐ"
    return "сѐ"


def _replacement(match):
    return re.sub(
        r"(?<!\w)се(?!\w)",
        lambda token: _quantifier_case(token.group(0)),
        match.group(0),
        flags=re.IGNORECASE,
    )


def check(text, context=None):
    """Suggest the marked quantitative pronoun in listed fixed expressions.

    These are review suggestions rather than automatic edits because ``се``
    can also be a valid clitic and the surrounding sentence determines intent.
    Offsets are Unicode code-point offsets into the supplied text.
    """
    context = context or {}
    if str(context.get("locale", "mk-MK")).casefold() not in ("mk", "mk-mk"):
        return []

    findings = []
    seen = set()
    for pattern, source in _EXPRESSIONS:
        for match in pattern.finditer(text):
            key = (match.start(), match.end())
            if key in seen:
                continue
            seen.add(key)
            proposed = _replacement(match)
            findings.append({
                "rule_id": "mk.orthography.se_everything.fixed_expression",
                "type": "orthography_quantifier",
                "severity": "review",
                "message": "This listed fixed expression uses the quantitative pronoun сѐ (with grave accent); check the intended meaning before changing it.",
                "suggestion": proposed,
                "confidence": 0.94,
                "source": source,
                "start_offset": match.start(),
                "end_offset": match.end(),
                "matched_text": match.group(0),
                "replacement": proposed,
            })
    return findings
