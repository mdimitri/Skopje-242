"""Rule-based Macedonian checks plus a review contract for human/LLM agents.

The local rules deliberately make only narrow, reversible corrections. Meaning,
grammar, Skopje usage, and speaker fit need contextual human or agent review.
"""
from __future__ import annotations

import copy
import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path

from .rulepacks import RULEPACKS as _RULEPACKS, check as _check_reference_rules


_PACKAGE = Path(__file__).resolve().parent
try:
    _PROFILE = json.loads((_PACKAGE / "profile.json").read_text(encoding="utf-8"))
except (OSError, ValueError):
    _PROFILE = {}

_PLACEHOLDER = re.compile(r"\{[^{}]*\}|%[sdif]|⟨[^⟩]*⟩|\[[A-Z][A-Z0-9_]*\]")
_URL = re.compile(r"\b(?:https?://|www\.)\S+", re.IGNORECASE)
_TOKEN = re.compile(r"[^\W_]+(?:[-’'][^\W_]+)*", re.UNICODE)
_LATIN = re.compile(r"[A-Za-z]")
_CONFUSABLES = str.maketrans({
    "a": "а", "A": "А", "c": "с", "C": "С", "e": "е", "E": "Е",
    "i": "и", "I": "И", "j": "ј", "J": "Ј", "k": "к", "K": "К",
    "m": "м", "M": "М", "o": "о", "O": "О", "p": "р", "P": "Р",
    "s": "ѕ", "S": "Ѕ", "t": "т", "T": "Т", "x": "х", "X": "Х",
    "y": "у", "Y": "У"
})

_REVIEW_CATEGORIES = {
    "spelling_mechanics": "Check spelling, accents and diacritics, capitalization, punctuation, and spacing.",
    "grammar": "Check sentence structure, agreement, tense, inflection, and Macedonian grammar.",
    "meaning_clarity": "Check ambiguity, omissions, contradictions, awkward phrasing, and unintended meaning.",
    "naturalness": "Check fluent, idiomatic Macedonian and authentic Skopje usage for the intended context.",
    "tone_audience": "Check register, voice, vocabulary, speaker identity, age, audience, and purpose.",
    "consistency": "Check terminology, names, abbreviations, numbers, and style against the supplied corpus or glossary.",
    "context_localization": "Check idioms, units, dates, cultural assumptions, and local references.",
    "sensitive_language": "Review inclusive or potentially harmful wording. Accept ordinary slang, curses, and swearing when they fit the game; do not flag profanity by itself.",
    "accessibility": "Check plain language and accessibility when the text is an instruction, warning, or public-facing notice.",
    "source_accuracy": "Check names, quotations, references, numbers, dates, and factual claims against supplied approved sources.",
    "code_switching": "Check borrowed words, code-switching, transliteration, and script choices; do not treat a valid local loanword as an error.",
    "pronunciation": "When spoken aloud, check pronunciation, number reading, and compatibility with the game's speech path.",
    "presentation": "Check line breaks, labels, formatting, and supplied character or line-length limits.",
    "translation_accuracy": "When a source text is supplied, compare meaning, register, omissions, and additions with it."
}


def _issue(kind, severity, message, *, suggestion=None, confidence=1.0, source="smartEditor"):
    try:
        confidence = max(0.0, min(1.0, float(confidence)))
    except (TypeError, ValueError):
        confidence = 0.0
    result = {
        "type": kind,
        "severity": severity,
        "message": message,
        "confidence": round(confidence, 2),
        "source": source,
        "auto_applied": False,
    }
    if suggestion is not None:
        result["suggestion"] = suggestion
    return result


def _reference_rule_issues(text, context):
    issues = []
    for finding in _check_reference_rules(text, context):
        issue = _issue(
            finding["type"], finding["severity"], finding["message"],
            suggestion=finding.get("suggestion"),
            confidence=finding.get("confidence", 0.6),
            source=finding.get("source", "bundled Macedonian rule pack"),
        )
        for key in ("rule_id", "start_offset", "end_offset", "matched_text", "replacement"):
            if key in finding:
                issue[key] = finding[key]
        if "start_offset" in issue:
            issue["offset_base"] = "corrected_text"
        issues.append(issue)
    return issues


def _is_cyr(ch):
    return "CYRILLIC" in unicodedata.name(ch, "")


def _safe_corrections(text):
    """Apply only narrow orthographic/spacing fixes and return their audit trail."""
    changes = []
    nfc = unicodedata.normalize("NFC", text)
    if nfc != text:
        changes.append(_issue("unicode_normalization", "low", "Text used decomposed Unicode characters.",
                              suggestion="NFC-normalized text", source="Unicode NFC"))
        changes[-1]["auto_applied"] = True
        text = nfc

    def apply(pattern, replacement, kind, message, source, flags=0):
        nonlocal text
        updated, count = re.subn(pattern, replacement, text, flags=flags)
        if count:
            changes.append(_issue(kind, "low", message, suggestion=updated, source=source))
            changes[-1]["auto_applied"] = True
            text = updated

    def ke_to_kje(match):
        return {"ке": "ќе", "Ке": "Ќе", "КЕ": "ЌЕ"}.get(match.group(0), "ќе")

    apply(r"(?<!\w)ке(?!\w)|(?<!\w)Ке(?!\w)|(?<!\w)КЕ(?!\w)", ke_to_kje,
          "orthography", "The project house style writes ќе, not ке.", "docs/TEXT_SOURCES.md · Правопис")
    apply(r"(?<=\S)[ \t]+([,.;!?])", r"\1", "punctuation_spacing",
          "Remove the space before punctuation.", "Macedonian spacing rule")
    apply(r"(?<=\S)[ \t]{2,}(?=\S)", " ", "spacing",
          "Collapse repeated spaces between words.", "SmartEditor spacing rule")
    apply(r"([,;:!?])(?=[А-Яа-яЀ-ӿA-Za-z])", r"\1 ", "punctuation_spacing",
          "Add a space after punctuation before the next word.", "Macedonian spacing rule")
    apply(r"([.!?])([А-Яа-яЀ-ӿ])", r"\1 \2", "punctuation_spacing",
          "Add a space after a sentence-ending mark.", "Macedonian spacing rule")
    return text, changes


def _masked(text):
    text = _URL.sub(" ", text)
    text = _PLACEHOLDER.sub(" ", text)
    return text


def _allowed_latin(context):
    terms = list(_PROFILE.get("allowed_latin_terms", []))
    terms.extend(context.get("allowed_latin_terms", []))
    return {str(term).casefold() for term in terms}


def _script_issues(text, context):
    if context.get("allow_transliteration") or context.get("script", "Cyrillic").casefold() == "latin":
        return []
    allowed = _allowed_latin(context)
    issues = []
    saw_cyrillic = False
    saw_letters = False
    saw_unapproved_latin = False
    seen = set()
    for token in _TOKEN.findall(_masked(text)):
        cyr = any(_is_cyr(ch) for ch in token)
        latin = bool(_LATIN.search(token))
        saw_cyrillic |= cyr
        saw_letters |= cyr or latin
        folded = token.casefold()
        if cyr and latin:
            saw_unapproved_latin = True
            if folded not in seen:
                seen.add(folded)
                translit = token.translate(_CONFUSABLES)
                issues.append(_issue(
                    "mixed_script", "review",
                    f"The token {token!r} mixes Cyrillic and Latin letters; check for look-alike characters.",
                    suggestion=translit if translit != token else None, confidence=0.8,
                    source="Unicode script check"))
        elif latin and folded not in allowed and not (token.isupper() and len(token) > 1):
            saw_unapproved_latin = True
            if folded not in seen:
                seen.add(folded)
                issues.append(_issue(
                    "possible_code_switch", "advisory",
                    f"The Latin-script token {token!r} may be a valid loanword, name, or intentional code-switch.",
                    suggestion="Add it to the approved term list if intentional.", confidence=0.45,
                    source="Unicode script check"))
    if saw_letters and not saw_cyrillic and saw_unapproved_latin:
        issues.append(_issue(
            "possible_transliteration", "advisory",
            "No Macedonian Cyrillic letters were found; confirm whether Latin transliteration is intentional.",
            suggestion="Use the intended Macedonian script or set allow_transliteration in the context.",
            confidence=0.7, source="Game profile"))
    return issues


def _glossary_issues(text, glossary):
    issues = []
    if not isinstance(glossary, dict):
        return issues
    for entry in glossary.get("terms", []):
        preferred = entry.get("preferred")
        if not preferred:
            continue
        for variant in entry.get("variants", []):
            if variant and re.search(re.escape(variant), text, flags=re.IGNORECASE):
                issues.append(_issue(
                    "terminology_consistency", "review",
                    f"Found {variant!r}; the supplied glossary prefers {preferred!r}.",
                    suggestion=preferred, confidence=0.95,
                    source=entry.get("source", "supplied glossary")))
    return issues


def _hunspell_result(text, context):
    executable = context.get("hunspell_path") or os.environ.get("SMARTEDITOR_HUNSPELL") or shutil.which("hunspell")
    if not executable:
        return None, "not_installed"
    dictionary = context.get("hunspell_dictionary") or os.environ.get("SMARTEDITOR_HUNSPELL_DICT") or "mk_MK"
    try:
        proc = subprocess.run([executable, "-d", dictionary, "-l"], input=_masked(text),
                              capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=3)
    except (OSError, subprocess.SubprocessError):
        return None, "unavailable"
    diagnostics = (proc.stdout + " " + proc.stderr).casefold()
    if proc.returncode not in (0, 1) or "can't open dictionary" in diagnostics or "error - opening dictionary" in diagnostics:
        return None, "dictionary_unavailable"
    known = {str(w).casefold() for w in context.get("allowed_words", [])}
    known.update(_allowed_latin(context))
    misses = []
    for word in dict.fromkeys(proc.stdout.split()):
        if word.casefold() not in known:
            misses.append(word)
    return misses, "available"


def _preserved_tokens(text):
    found = list(_PLACEHOLDER.findall(text))
    found.extend(re.findall(r"\\(?:n|t|r|s|\\|u[0-9a-fA-F]{4})", text))
    found.extend(re.findall(r"</?[A-Za-z][^>]*>|<[^<>]+>", text))
    return found


def _layout_issues(text, context):
    issues = []
    max_lines = context.get("max_lines")
    max_chars = context.get("max_chars_per_line")
    lines = text.splitlines() or [text]
    if max_lines is not None and len(lines) > int(max_lines):
        issues.append(_issue("layout_limit", "high", f"Text has {len(lines)} lines; limit is {max_lines}.",
                              suggestion="Shorten or reflow the text.", confidence=1.0, source="supplied layout limits"))
    if max_chars is not None:
        limit = int(max_chars)
        for no, line in enumerate(lines, 1):
            if len(line) > limit:
                issues.append(_issue("line_length", "high",
                                      f"Line {no} has {len(line)} characters; limit is {limit}.",
                                      suggestion="Shorten or reflow the line.", confidence=1.0,
                                      source="supplied layout limits"))
    return issues


def _plain_language_issues(text, context):
    if not context.get("plain_language"):
        return []
    limit = int(context.get("long_sentence_words", 24))
    issues = []
    for sentence in re.split(r"(?<=[.!?…])\s+|\n+", text):
        words = _TOKEN.findall(sentence)
        if len(words) > limit:
            issues.append(_issue("plain_language", "advisory",
                                  f"This sentence has {len(words)} words; the configured advisory limit is {limit}.",
                                  suggestion="Consider a clearer or shorter version if it preserves the intended voice.",
                                  confidence=0.5, source="sentence-length heuristic"))
    return issues


def _required_reviews(context, _hunspell_status):
    # Hunspell is only one part of mechanics review, so it never closes this category alone.
    required = ["spelling_mechanics", "grammar", "meaning_clarity", "naturalness", "tone_audience",
                "consistency", "context_localization", "sensitive_language", "code_switching"]
    if context.get("source_text") is not None:
        required.append("translation_accuracy")
    required.append("source_accuracy")
    surface = str(context.get("surface", "")).casefold()
    if context.get("plain_language") or surface in ("instruction", "notice", "warning", "help", "menu", "public_notice"):
        required.append("accessibility")
    if context.get("speech") or surface in ("spoken dialogue", "voice line", "radio"):
        required.append("pronunciation")
    if surface or context.get("max_lines") or context.get("max_chars_per_line"):
        required.append("presentation")
    return list(dict.fromkeys(required))


def _speech_issues(text, context):
    surface = str(context.get("surface", "")).casefold()
    if not context.get("speech") and surface not in ("spoken dialogue", "voice line", "radio"):
        return [], "not_requested"
    try:
        src = str(_PACKAGE.parent / "src")
        if src not in sys.path:
            sys.path.insert(0, src)
        import speech
        warnings = speech.input_warnings(text)
    except (ImportError, AttributeError, OSError):
        return [_issue("speech_path_unavailable", "advisory",
                       "The game's speech checker could not be loaded in this environment.",
                       suggestion="Review the spoken line with the game's speech path.", confidence=1.0,
                       source="src/speech.py")], "unavailable"
    return [_issue("speech_input", "review", warning, confidence=0.95, source="src/speech.py")
            for warning in warnings], "checked"


def _agent_request(text, context, required):
    return {
        "task": "Review and edit candidate Macedonian game text.",
        "locale": context.get("locale", "mk-MK"),
        "profile": _PROFILE,
        "context": context,
        "text": text,
        "source_text": context.get("source_text"),
        "reference_sources": context.get("reference_sources", _PROFILE.get("reference_sources", [])),
        "offline_rulepacks": copy.deepcopy(_RULEPACKS),
        "offline_mode": True,
        "required_checks": [{"id": key, "instruction": _REVIEW_CATEGORIES[key]} for key in required],
        "rules": [
            "Preserve the author's meaning and speaker voice. Do not standardize dialogue that is intentionally colloquial.",
            "Treat Skopje slang as valid when it fits the speaker and context; the project slang list is unverified and is not a normative authority.",
            "Ordinary curses and swearing are allowed in the game's spirit. Do not report profanity by itself; check audience and dialogue tier.",
            "Keep placeholders, formatting tokens, and line breaks unchanged unless context explicitly allows layout edits.",
            "Use supplied approved references for names, quotations, dates, numbers, and local facts. If evidence is missing, flag the point instead of guessing.",
            "Use the bundled offline rulepacks and supplied context only; do not make network or API lookups.",
            "Return uncertainty explicitly. Never claim perfect or 100% certainty."
        ],
        "response_schema": {
            "candidate_text": "string; corrected text, or the input unchanged",
            "checked": ["category ids actually reviewed"],
            "issues": [{"type": "category or issue id", "severity": "low|review|high|blocker", "message": "string", "suggestion": "optional string", "confidence": "0..1", "source": "optional reference", "rule_id": "optional local rule id", "start_offset": "optional Unicode code-point offset", "end_offset": "optional Unicode code-point offset", "offset_base": "corrected_text when offsets are present", "matched_text": "optional string", "replacement": "optional string"}],
            "questions": ["unresolved author questions"]
        }
    }


def check_text(text, context=None, *, agent_review=None):
    """Check one candidate and return JSON-safe findings and conservative corrections."""
    if not isinstance(text, str):
        raise TypeError("text must be str")
    ctx = copy.deepcopy(_PROFILE)
    ctx.update(context or {})
    original = text
    corrected, issues = _safe_corrections(text)
    if not corrected.strip():
        issues.append(_issue("empty_text", "high", "No text was supplied.", confidence=1.0))
    if str(ctx.get("locale", "mk-MK")).casefold() not in ("mk", "mk-mk"):
        issues.append(_issue("unsupported_locale", "high", "SmartEditor currently checks Macedonian (mk-MK) only.",
                              suggestion="Set locale to mk-MK or use a checker for the requested language.", confidence=1.0))
    issues.extend(_script_issues(corrected, ctx))
    issues.extend(_reference_rule_issues(corrected, ctx))
    issues.extend(_glossary_issues(corrected, ctx.get("glossary", {})))
    issues.extend(_layout_issues(corrected, ctx))
    issues.extend(_plain_language_issues(corrected, ctx))
    speech_issues, speech_status = _speech_issues(corrected, ctx)
    issues.extend(speech_issues)

    if ctx.get("surface") in ("menu", "settings"):
        for match in re.finditer(r"\b\d+\.\d+\b", corrected):
            issues.append(_issue("decimal_separator", "review",
                                  "A menu number uses a decimal point; the game house style uses a decimal comma.",
                                  suggestion=match.group(0).replace(".", ","), confidence=0.9,
                                  source="docs/TEXT_SOURCES.md · Правопис"))

    hunspell_misses, hunspell_status = (None, "not_requested")
    if ctx.get("use_hunspell", True):
        hunspell_misses, hunspell_status = _hunspell_result(corrected, ctx)
        if hunspell_misses is not None:
            for word in hunspell_misses:
                issues.append(_issue("possible_spelling", "review",
                                      f"Hunspell does not recognize {word!r}; this may still be a name, inflection, loanword, or slang.",
                                      suggestion="Verify with the approved glossary or a Macedonian editor.", confidence=0.45,
                                      source="Hunspell mk_MK"))

    checks = {
        "spelling_mechanics": "partial_reference_rules" if hunspell_status != "available" else "hunspell_plus_partial_reference_rules",
        "grammar": "partial_reference_rules_plus_agent_or_human",
        "meaning_clarity": "agent_or_human_required",
        "naturalness": "agent_or_human_required",
        "tone_audience": "agent_or_human_required",
        "consistency": "glossary_rules_only",
        "context_localization": "agent_or_human_required",
        "sensitive_language": "agent_or_human_required",
        "accessibility": "not_requested" if not (ctx.get("plain_language") or str(ctx.get("surface", "")).casefold() in ("instruction", "notice", "warning", "help", "menu", "public_notice")) else "heuristic_plus_agent_review",
        "source_accuracy": "agent_or_human_required",
        "code_switching": "script_rules_plus_agent_review",
        "pronunciation": "not_requested" if not (ctx.get("speech") or str(ctx.get("surface", "")).casefold() in ("spoken dialogue", "voice line", "radio")) else "game_speech_path_" + speech_status,
        "presentation": "not_requested" if not ctx.get("surface") and not ctx.get("max_lines") and not ctx.get("max_chars_per_line") else "supplied_limits_only",
        "translation_accuracy": "not_requested" if ctx.get("source_text") is None else "agent_or_human_required"
    }
    required = _required_reviews(ctx, hunspell_status)
    review_state = "partial"
    questions = []
    if agent_review is not None:
        if not isinstance(agent_review, dict):
            issues.append(_issue("invalid_agent_review", "blocker", "Agent review must be a JSON object.", confidence=1.0))
        else:
            candidate = agent_review.get("candidate_text", corrected)
            if not isinstance(candidate, str):
                issues.append(_issue("invalid_agent_review", "blocker", "candidate_text must be a string.", confidence=1.0))
            else:
                preservation = validate_candidate(original, candidate, ctx)
                if not preservation["valid"]:
                    issues.extend(preservation["blockers"])
                else:
                    corrected = preservation["safe_candidate_text"]
                    reviewed = check_text(corrected, {**ctx, "use_hunspell": False})
                    existing = {(i["type"], i["message"]) for i in issues}
                    reviewed_keys = {(i["type"], i["message"]) for i in reviewed["issues"]}
                    for issue in issues:
                        if not issue.get("auto_applied") and (issue["type"], issue["message"]) not in reviewed_keys:
                            issue["resolved_by_agent"] = True
                    issues.extend(i for i in reviewed["issues"] if (i["type"], i["message"]) not in existing)
            raw_checked = agent_review.get("checked", [])
            if not isinstance(raw_checked, list):
                raw_checked = []
                issues.append(_issue("invalid_agent_review", "review", "Agent checked categories must be a list.", confidence=1.0))
            checked = {key for key in raw_checked if key in _REVIEW_CATEGORIES}
            for key, state in checks.items():
                if key in checked and key in _REVIEW_CATEGORIES:
                    checks[key] = "agent_reviewed"
            for item in agent_review.get("issues", []):
                if isinstance(item, dict):
                    issue = _issue(str(item.get("type", "agent_review")), str(item.get("severity", "review")),
                                   str(item.get("message", "Agent reported an issue.")),
                                   suggestion=item.get("suggestion"), confidence=item.get("confidence", 0.6),
                                   source=str(item.get("source", "agent review")))
                    issues.append(issue)
            questions = [str(x) for x in agent_review.get("questions", [])]
            required = [key for key in required if key not in checked]
            review_state = "agent_reviewed" if not required else "partial_agent_review"

    # Validate the final proposal's protected data after applying conservative or agent edits.
    preservation_issues = _preservation_issues(original, corrected, ctx)
    for issue in preservation_issues:
        if issue not in issues:
            issues.append(issue)
    blocker = any(issue["severity"] == "blocker" for issue in issues)
    open_findings = any(issue["severity"] in ("review", "high", "blocker") and not issue.get("resolved_by_agent") for issue in issues)
    decision = "blocked" if blocker else "needs_review" if required or open_findings or questions else "agent_cleared"
    return {
        "locale": ctx.get("locale", "mk-MK"),
        "original_text": original,
        "corrected_text": corrected,
        "issues": issues,
        "checks": checks,
        "review_state": review_state,
        "review_required": required,
        "questions": questions,
        "decision": decision,
        "certainty_note": "No automated or AI checker can guarantee 100% linguistic accuracy; slang, meaning, context, and local usage require a qualified human review.",
        "rulepacks": copy.deepcopy(_RULEPACKS),
        "agent_review_request": _agent_request(corrected, ctx, required) if required else None
    }


def _preservation_issues(original, candidate, context):
    issues = []
    if _preserved_tokens(original) != _preserved_tokens(candidate):
        issues.append(_issue("protected_token_changed", "blocker",
                              "The correction changed or reordered a placeholder, format token, or escaped control.",
                              suggestion="Restore the original protected tokens in the same order.", confidence=1.0,
                              source="game text format"))
    if context.get("preserve_newlines", True) and original.count("\n") != candidate.count("\n"):
        issues.append(_issue("line_break_changed", "blocker",
                              "The correction changed the number of line breaks.",
                              suggestion="Keep the original line breaks unless the context permits reflow.",
                              confidence=1.0, source="game text layout"))
    return issues


def validate_candidate(original, candidate, context=None):
    """Validate an agent's proposed rewrite against protected game-text structure."""
    if not isinstance(original, str) or not isinstance(candidate, str):
        raise TypeError("original and candidate must be str")
    ctx = copy.deepcopy(_PROFILE)
    ctx.update(context or {})
    blockers = _preservation_issues(original, candidate, ctx)
    local = check_text(candidate, {**ctx, "use_hunspell": False})
    proposed = local["corrected_text"]
    if proposed != candidate:
        blockers.extend(issue for issue in local["issues"] if issue.get("auto_applied"))
    layout = _layout_issues(candidate, ctx)
    blockers.extend(issue for issue in layout if issue["severity"] == "high")
    return {
        "valid": not any(issue["severity"] in ("high", "blocker") for issue in blockers),
        "original_text": original,
        "candidate_text": candidate,
        "safe_candidate_text": proposed,
        "blockers": blockers,
        "remaining_review": local["review_required"],
        "certainty_note": "Validation protects structure and known rules; it does not certify meaning or naturalness."
    }


def check_batch(entries, glossary=None):
    """Check a batch of {id, text, context} records and apply one shared glossary."""
    reports = []
    for entry in entries:
        context = dict(entry.get("context", {}))
        context.setdefault("use_hunspell", False)
        if glossary is not None:
            context["glossary"] = glossary
        report = check_text(entry.get("text", ""), context, agent_review=entry.get("agent_review"))
        report["id"] = entry.get("id")
        reports.append(report)
    counts = {}
    for report in reports:
        for issue in report["issues"]:
            key = issue["type"]
            counts[key] = counts.get(key, 0) + 1
    return {"count": len(reports), "issue_counts": counts, "reports": reports}

