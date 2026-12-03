"""Macedonian quotation-mark pairing checks."""

import re


_HIDDEN = (
    re.compile(r"\{[^{}]*\}|%[sdif]|⟨[^⟩]*⟩|\[[A-Z][A-Z0-9_]*\]"),
    re.compile(r"\b(?:https?://|www\.)\S+", re.IGNORECASE),
)


def _mask(text):
    chars = list(text)
    for pattern in _HIDDEN:
        for match in pattern.finditer(text):
            chars[match.start():match.end()] = " " * (match.end() - match.start())
    return "".join(chars)


def check(text, context=None):
    """Report unpaired Macedonian opening „ and closing “ quotation marks."""
    context = context or {}
    if context.get("check_quote_balance") is False:
        return []

    openings = []
    unmatched_closings = []
    for offset, char in enumerate(_mask(text)):
        if char == "„":
            openings.append(offset)
        elif char == "“":
            if openings:
                openings.pop()
            else:
                unmatched_closings.append(offset)
    unmatched = openings + unmatched_closings
    if not unmatched:
        return []

    start, end = min(unmatched), max(unmatched) + 1
    return [{
        "rule_id": "mk.punctuation.quotes.pairing",
        "type": "punctuation_quote_pair",
        "severity": "review",
        "message": "The Macedonian opening „ and closing “ quotation marks are not paired.",
        "suggestion": "Pair each opening „ with a closing “, unless another quoted-string format is intentional.",
        "confidence": 0.97,
        "source": "Правопис на македонскиот јазик, 2nd ed. (2017), pp. 122–123",
        "start_offset": start,
        "end_offset": end,
        "matched_text": text[start:end],
    }]
