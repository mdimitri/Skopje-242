"""Recover an interrupted non-Git installation before importing game modules."""
import json
import os
import shutil


def rollback(root):
    """Restore files displaced by an interrupted update, including version markers."""
    work = os.path.join(root, ".update-rollback")
    journal = os.path.join(work, "files.json")
    if not os.path.isfile(journal):
        # Only the updater's own numbered backups or temporary journal may
        # remain after a crash outside the replacement phase.
        if os.path.isdir(work) and all(n.isdecimal() or n == "files.json.tmp" for n in os.listdir(work)):
            shutil.rmtree(work)
        return False
    with open(journal, encoding="utf-8") as f:
        files = json.load(f)
    for i, (rel, existed) in reversed(list(enumerate(files))):
        dest = os.path.abspath(os.path.join(root, rel))
        if os.path.commonpath((root, dest)) != root:
            raise ValueError("Invalid update record")
        backup = os.path.join(work, str(i))
        if os.path.exists(backup):
            os.replace(backup, dest)
        elif not existed and os.path.isfile(dest):
            os.remove(dest)
    os.remove(journal)
    shutil.rmtree(work)
    return True


def apply(root, stage, sha, music_mark, version_file):
    files = [os.path.relpath(os.path.join(dp, name), stage) for dp, _, names in os.walk(stage) for name in names]
    for path, text in ((music_mark, ""), (version_file, sha)):
        rel = os.path.relpath(path, root)
        with open(os.path.join(stage, rel), "w", encoding="utf-8") as f:
            f.write(text)
        if rel not in files:
            files.append(rel)
    apply_staged(root, stage, files)


def apply_staged(root, stage, files):
    work = os.path.join(root, ".update-rollback")
    journal = os.path.join(work, "files.json")
    os.mkdir(work)
    with open(journal + ".tmp", "w", encoding="utf-8") as f:
        json.dump([(rel, os.path.exists(os.path.join(root, rel))) for rel in files], f)
    os.replace(journal + ".tmp", journal)
    try:
        for i, rel in enumerate(files):
            dest = os.path.join(root, rel)
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            if os.path.isfile(dest):
                # Keep the installed file available until its replacement is complete.
                backup = os.path.join(work, str(i))
                try:
                    os.link(dest, backup)
                except OSError:
                    shutil.copy2(dest, backup + ".tmp")
                    os.replace(backup + ".tmp", backup)
            os.replace(os.path.join(stage, rel), dest)
        os.remove(journal)
    except Exception:
        rollback(root)
        raise
    shutil.rmtree(work, ignore_errors=True)
