# Macedonian standard-language rule pack

This package is part of SmartEditor and has no runtime dependencies. Its rules are local Python code; it does not load the source PDFs or contact online services.

## Sources and encoded coverage

| Source | Reviewed material | Encoded check |
| --- | --- | --- |
| *Правопис на македонскиот јазик*, second edition, 2017 | Printed pages 3, 74, 78, 97, and 123 | Review suggestions for Cyrillic letters outside the Macedonian 31-letter alphabet; a small set of fixed expressions where the quantitative pronoun is written `сѐ`; and unpaired `„…“` quotation marks. |
| Минова-Ѓуркова, *Граматика на македонскиот стандарден јазик за странци*, 2006 | Subject–predicate agreement, printed pages 428–430 | Review suggestions for selected mismatches between an explicit personal pronoun and a nearby present or past form of `сум`. |

`orthography.py`, `mechanics.py`, and `grammar.py` return source citations, replacement suggestions where available, and Unicode code-point offsets. In SmartEditor's report, those offsets refer to `corrected_text`. These findings are advisory: foreign names and code-switching can contain other Cyrillic letters, and `се` can also be a valid clitic. The agreement check skips clitic forms and several common spacing ambiguities; dialogue that intentionally departs from the standard can set `allow_nonstandard_grammar` in its context.

## Limits

The orthography manual is text-searchable, while the grammar source PDF is image-only. Only the listed pages and rules were reviewed for this package. The package does not contain either book, a complete word list, a full inflectional grammar, or a Skopje slang corpus. The slang notes in the game remain unverified. Extend the package with additional reviewed rules and page citations; do not treat these checks as a proof of correctness.
