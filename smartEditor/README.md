# SmartEditor

SmartEditor is a separate, dependency-light Macedonian text QA package for Skopje 242. It provides a Python API and JSON CLI that the game, Codex, Claude, or another agent can call. It does not claim 100% accuracy: meaning, grammar, cultural context, and local slang cannot be certified by rules alone.

## What it checks

- Conservative local rules for Unicode normalization, the project's `ќе` spelling, punctuation spacing, mixed Cyrillic/Latin tokens, explicit glossary variants, supplied line limits, and optional plain-language sentence length.
- Optional Hunspell word checks when a Macedonian `mk_MK` dictionary and the `hunspell` executable are installed. Unrecognized words are review suggestions because names, inflections, loanwords, and Skopje slang can be valid.
- Bundled reference rule packs for selected `сѐ` fixed expressions, non-Macedonian Cyrillic letters, unpaired Macedonian quotation marks, and clear subject–copula agreement patterns. Findings include the source page, matched span, and replacement suggestion where available; they are review items, not silent rewrites.
- Contextual review requests covering mechanics, grammar, meaning, naturalness, voice and audience, consistency, localization, inclusive wording, sources, accessibility, code-switching, pronunciation, presentation, and translation accuracy when a source is supplied.
- Candidate validation that protects placeholders, format tokens, and line breaks when an agent returns a rewrite.

The game profile is in [profile.json](profile.json). It treats the project's slang notes as an unverified vocabulary aid, permits profanity when it fits the speaker and game tier, and keeps child-dialogue constraints in view. The language-checking status in `docs/TEXT_SOURCES.md` remains unchanged until a native Macedonian reviewer has approved the text.

## Bundled offline rule packs

`rulepacks/mk_standard/` contains three source-backed packages:

- `orthography.py` checks the Macedonian Cyrillic alphabet and selected fixed expressions that use the quantitative pronoun `сѐ`, using *Правопис на македонскиот јазик* (2nd ed., 2017).
- `mechanics.py` reviews unmatched `„…“` quotation marks from the same reference (pp. 122–123).
- `grammar.py` reviews selected explicit-subject and copula person/number mismatches, based on the agreement section in Minova-Gjurkova's 2006 grammar (pp. 428–430).

The reference rules are encoded in Python and bundled with the package. Runtime does not open the PDFs, call a web service, or require OCR. Rule findings return a cited page, matched text, replacement, and Unicode code-point offsets into `corrected_text`. The grammar PDF is a scan, so only the reviewed agreement pages are represented in this first package. See [the rule-pack source notes](rulepacks/mk_standard/README.md) for precise coverage and limitations.

## CLI

Check one string and receive JSON with safe corrections, findings, and an `agent_review_request`:

```powershell
python -m smartEditor check --text "..."
```

Pass speaker, audience, locale, source text, references, glossary, and layout constraints in a UTF-8 JSON context file:

```powershell
python -m smartEditor check --file candidate.txt --context context.json
```

The checker never overwrites a file. `--plain` prints only the conservatively corrected candidate. Use `--agent-review review.json` to submit an agent's structured review alongside the original text.

Agents can use the general JSON request protocol. A request file looks like:

```json
{
  "action": "check",
  "text": "Еј, шо праиш?",
  "context": {
    "locale": "mk-MK",
    "speaker": "young pedestrian",
    "audience": "adult player",
    "dialogue_tier": "street",
    "surface": "spoken dialogue"
  }
}
```

Call it with:

```powershell
python -m smartEditor request request.json
```

The response's `agent_review_request` contains the review policy and required check IDs. After an agent has reviewed the text, pass its structured response as `agent_review` in a second request or with `--agent-review`. Keep the final wording under human review when local usage or context is uncertain.

An agent review can be returned in this shape:

```json
{
  "candidate_text": "Еј, шо правиш?",
  "checked": ["spelling_mechanics", "grammar", "meaning_clarity", "naturalness", "tone_audience", "consistency", "context_localization", "sensitive_language", "code_switching", "source_accuracy", "presentation", "pronunciation"],
  "issues": [],
  "questions": []
}
```

Only list categories the agent actually checked. The package checks protected tokens and known layout/mechanical rules again after the rewrite.

For consistency across a set of strings, use an `action: "batch"` request with `entries` and an optional glossary:

```json
{
  "action": "batch",
  "glossary": {"terms": [{"preferred": "Скопје", "variants": ["Скопие"], "source": "approved project glossary"}]},
  "entries": [{"id": "menu.title", "text": "...", "context": {"surface": "menu"}}]
}
```

## Python API and engine bridge

```python
from smartEditor import check_text, check_batch, validate_candidate

report = check_text(
    "Еј, шо праиш?",
    {"speaker": "young pedestrian", "dialogue_tier": "street", "surface": "dialogue"},
)
```

Game code can import the same functions through `src/smart_editor.py` (`import smart_editor`) or lazily call `texts.check_candidate(...)`. Keep calls in authoring, content-validation, or loading paths, never in the per-frame update loop. `make_exe.bat` includes the bridge and profile for bundled builds.

Run the existing keyed-text check with SmartEditor summaries using:

```powershell
python tools/check_text.py --smart-editor
```

## Scope and limits

The offline rules are intentionally conservative and cover only selected orthography and grammar patterns. They do not provide a complete dictionary or grammar, and they do not prove intent, regional authenticity, factual accuracy, inclusiveness, or pronunciation. For those checks, provide context and approved project data, then use an available language-model agent or Macedonian language reviewer. The editor returns `needs_review` until the required contextual categories have been reviewed; an `agent_cleared` result is a review outcome, not a guarantee of correctness.

Set `SMARTEDITOR_HUNSPELL` to the Hunspell executable and `SMARTEDITOR_HUNSPELL_DICT` to the installed `mk_MK` dictionary name or path to enable dictionary checks for a single text. No external dictionary is bundled. Batch checks skip the subprocess dictionary path by default to avoid launching one process per string.
