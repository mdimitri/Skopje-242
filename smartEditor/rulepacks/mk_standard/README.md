# Macedonian standard-language rule pack

This package is part of SmartEditor and has no runtime dependencies. Its rules are local Python code; it does not load the source PDFs or contact online services.

## Sources and encoded coverage

| Source | Reviewed material | Encoded check |
| --- | --- | --- |
| *Правопис на македонскиот јазик*, second edition, 2017 | Printed pages 74, 78, and 97 | Review suggestions for a small set of fixed expressions where the quantitative pronoun is written `сѐ`, including `сѐ на сѐ`, `сѐ уште`, `сѐ повеќе`, `сѐ помалку`, `од сѐ срце`, `пред сѐ`, and `при сѐ што`. |
| Минова-Ѓуркова, *Граматика на македонскиот стандарден јазик за странци*, 2006 | Subject–predicate agreement, printed pages 428–430 | Review suggestions for selected mismatches between an explicit personal pronoun and a nearby present or past form of `сум`. |

`orthography.py` and `grammar.py` return source citations, replacement suggestions, and Unicode code-point offsets. In SmartEditor's report, those offsets refer to `corrected_text`. These findings are advisory. The orthography check uses listed expressions because `се` can also be a valid clitic. The agreement check skips clitic forms and several common spacing ambiguities; dialogue that intentionally departs from the standard can set `allow_nonstandard_grammar` in its context.

## Limits

The orthography manual is text-searchable, while the grammar source PDF is image-only. Only the listed pages and rules were reviewed for this package. The package does not contain either book, a complete word list, a full inflectional grammar, or a Skopje slang corpus. The slang notes in the game remain unverified. Extend the package with additional reviewed rules and page citations; do not treat these checks as a proof of correctness.
