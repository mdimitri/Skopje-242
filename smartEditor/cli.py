"""CLI and JSON interface for Codex, Claude, game tools, and human reviewers."""
import argparse
import json
import sys
from pathlib import Path

from .core import check_batch, check_text, validate_candidate


def _json_file(path):
    return json.loads(Path(path).read_text(encoding="utf-8")) if path else {}


def _emit(value):
    print(json.dumps(value, ensure_ascii=False, indent=2))


def _handle_request(request):
    action = request.get("action", "check")
    if action == "check":
        return check_text(request.get("text", ""), request.get("context"),
                          agent_review=request.get("agent_review"))
    if action == "validate":
        return validate_candidate(request.get("original", ""), request.get("candidate", ""),
                                  request.get("context"))
    if action == "batch":
        return check_batch(request.get("entries", []), request.get("glossary"))
    raise ValueError("action must be check, validate, or batch")


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Macedonian game-text checker with conservative fixes and agent review support.")
    sub = parser.add_subparsers(dest="command", required=True)

    check = sub.add_parser("check", help="check one text and show safe corrections")
    source = check.add_mutually_exclusive_group(required=False)
    source.add_argument("--text", help="candidate text")
    source.add_argument("--file", help="UTF-8 file containing candidate text")
    check.add_argument("--context", help="JSON file with speaker, audience, references, and layout constraints")
    check.add_argument("--agent-review", help="JSON file with an agent's candidate_text, checked categories, and findings")
    check.add_argument("--plain", action="store_true", help="print only corrected_text")

    validate = sub.add_parser("validate", help="validate a proposed rewrite against game-text invariants")
    validate.add_argument("--original", required=True)
    validate.add_argument("--candidate", required=True)
    validate.add_argument("--context")

    request = sub.add_parser("request", help="read one JSON request from a file or stdin")
    request.add_argument("file", nargs="?", help="JSON request file; omit to read stdin")

    args = parser.parse_args(argv)
    try:
        if args.command == "request":
            payload = json.loads(Path(args.file).read_text(encoding="utf-8") if args.file else sys.stdin.read())
            result = _handle_request(payload)
        elif args.command == "check":
            if args.file:
                text = Path(args.file).read_text(encoding="utf-8")
            elif args.text is not None:
                text = args.text
            else:
                text = sys.stdin.read()
            result = check_text(text, _json_file(args.context), agent_review=_json_file(args.agent_review) or None)
            if args.plain:
                print(result["corrected_text"])
                return 0
        else:
            result = validate_candidate(args.original, args.candidate, _json_file(args.context))
        _emit(result)
        return 1 if result.get("decision") == "blocked" or result.get("valid") is False else 0
    except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
