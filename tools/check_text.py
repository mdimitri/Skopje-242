"""Check the text/ folder: syntax, keys used by the code vs keys defined.

    python tools/check_text.py [--smart-editor]
Exit code 1 for invalid or missing text. Unreferenced keys are warnings.  Run it after editing text/*.txt.
"""
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
import texts  # noqa: E402

bad = 0
# Keep the vocabulary rule in AGENTS.md out of dialogue and generated join codes.
forbidden = re.compile(r"\b(?:лимк(?:а(?:та|ва|на)?|и(?:те|ве|не)?)|limk(?:a(?:ta|va|na)?|i(?:te|ve|ne)?))\b", re.I)
for pattern in ("text/*.txt", "src/*.py", "src/changelog_mk.txt", "docs/Skopje_slang_bible.txt", "sandboxes/**/*.py"):
    for path in glob.glob(os.path.join(ROOT, pattern), recursive=True):
        with open(path, encoding="utf-8") as source:
            for no, line in enumerate(source, 1):
                if forbidden.search(line):
                    print(f"Forbidden term ({path}:{no})")
                    bad += 1

table = {}
for path in sorted(glob.glob(os.path.join(texts.DIR, "*.txt"))):
    try:
        for no, key, val in texts.parse_file(path):
            if key in table:
                print("duplicate key %s (%s:%d)" % (key, path, no))
                bad += 1
            table[key] = val
            if not val.strip():
                print("empty text: %s" % key)
                bad += 1
    except ValueError as e:
        print(e)
        bad += 1

used = set()
for f in glob.glob(os.path.join(ROOT, "src", "*.py")) + glob.glob(os.path.join(ROOT, "tools", "*.py")):
    with open(f, encoding="utf-8") as fh:
        used.update(re.findall(r"TXT\([\"']([a-z_0-9]+\.\d+)[\"']\)", fh.read()))
with open(os.path.join(ROOT, "src", "graffiti.py"), encoding="utf-8") as fh:
    pieces = int(re.search(r"^N_PIECES = (\d+)", fh.read(), re.M)[1])
used.update(f"graffiti.{i:04d}" for i in range(1, pieces + 1))
for k in sorted(used - set(table)):
    print("key used in code but missing in text/: %s" % k)
    bad += 1
unused = sorted(set(table) - used)
if unused:
    print(f"Warning: {len(unused)} keys without a static reference (may be generated dynamically)")
    if "--show-unused" in sys.argv:
        print(*unused, sep="\n")

if "--smart-editor" in sys.argv:
    sys.path.insert(0, ROOT)
    import smartEditor  # noqa: E402

    entries = [{"id": key, "text": value, "context": {"surface": "game_text"}}
               for key, value in sorted(table.items())]
    language = smartEditor.check_batch(entries)
    all_issues = [(r["id"], issue) for r in language["reports"] for issue in r["issues"]]
    bad += sum(issue["severity"] in ("high", "blocker") for _, issue in all_issues)
    human_review = sum(bool(r["review_required"]) for r in language["reports"])
    print("SmartEditor: %d texts, %d findings; %d need agent/human review" % (
        language["count"], len(all_issues), human_review))
    for key, issue in all_issues[:100]:
        print("  %s [%s/%s] %s" % (key, issue["severity"], issue["type"], issue["message"]))
    if len(all_issues) > 100:
        print("  ... %d more; use python -m smartEditor request batch.json for the full JSON report" % (len(all_issues) - 100))

print("%d texts, %d keys used in code, %d problems" % (len(table), len(used), bad))
sys.exit(1 if bad else 0)
