"""Launch-time update check against the public GitHub repo (mdimitri/skopje-242, branch main).

Compares the commit id stored in `.version` next to run.bat with the latest commit on GitHub.  If they differ the
player chooses: update (download the repo zip, overwrite game files, restart) or keep the version on disk.
Offline / slow network / any error -> silently skip.  User data (settings, saves, built world, logs, own music, .runtime)
and the .bat files (cmd may be reading run.bat right now) are never touched; files are only overwritten, never deleted.
"""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import urllib.error
import urllib.parse
import urllib.request
import zipfile

import pyray as rl

import font
import update_files

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VERSION_FILE = os.path.join(ROOT, ".version")       # commit sha of the installed copy (what the update check compares)
MUSIC_MARK = os.path.join(ROOT, ".music_synced")     # present once a zip install has the radio stations the game ships with
def _game_version():
    """Release version (4.01 .. 4.99, then 5.00 ...), written to src/version.txt by the build-number Action after every push."""
    try:
        with open(os.path.join(ROOT, "src", "version.txt")) as f:
            return f.read().strip() or "4.00"
    except OSError:
        return "4.00"


GAME_VERSION = _game_version()                      # release version shown on the splash screen and menus
REPO = "mdimitri/skopje-242"
API_URL = f"https://api.github.com/repos/{REPO}/commits/main"
ZIP_URL = f"https://codeload.github.com/{REPO}/zip/refs/heads/main"
CHECK_TIMEOUT = 4          # seconds: an offline launch must not hang
KEEP_DIRS = {"data", "logs", ".runtime", "library", "music", "saves", "sound_requests", ".crlf", ".git"}
KEEP_FILES = {"settings.json", ".version"}


def local_version():
    try:
        with open(VERSION_FILE, "r", encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return ""


def _raw(sha, rel):
    """Text of a repo file at commit `sha`; '' if absent, None on a request failure."""
    try:
        req = urllib.request.Request(f"https://raw.githubusercontent.com/{REPO}/{sha}/{rel}", headers={"User-Agent": "skopje-242"})
        with urllib.request.urlopen(req, timeout=CHECK_TIMEOUT) as r:
            return r.read().decode("utf-8", "ignore")
    except urllib.error.HTTPError as e:
        return "" if e.code == 404 else None
    except Exception:  # noqa: BLE001
        return None


def _sections(text):
    sections = []
    current = None
    for line in text.splitlines():
        match = re.match(r"^(#{2,3})\s+(.+?)\s*$", line.strip())
        if match:
            if current is not None:
                sections.append((current[0], current[1], current[2]))
            current = [len(match.group(1)), match.group(2), []]
        elif current is not None and line.strip() and not line.strip().startswith("#"):
            current[2].append(line.strip())
    if current is not None:
        sections.append((current[0], current[1], current[2]))
    return sections


def _current_entries(text):
    return next((entries for depth, title, entries in _sections(text)
                 if depth == 2 and title == "Тековно ажурирање"), [])


def _active_entries(text):
    entries = []
    in_active = False
    for depth, title, items in _sections(text):
        if depth == 2:
            in_active = title != "Тековно ажурирање" and not title.startswith("Архива")
        if in_active:
            entries.extend(items)
    return entries


def release_info(sha, installed_sha=""):
    """(newest version, added update notes or None if unavailable, grouped history)."""
    ver = (_raw(sha, "src/version.txt") or "").strip()
    remote_text = _raw(sha, "src/changelog_mk.txt")
    try:
        with open(os.path.join(ROOT, "src", "changelog_mk.txt"), encoding="utf-8") as f:
            local_text = f.read()
    except OSError:
        local_text = ""
    base_text = _raw(installed_sha, "src/changelog_mk.txt") if len(installed_sha) == 40 else local_text
    display_text = remote_text if remote_text is not None else local_text
    if remote_text is None:
        notes = None
    else:
        current = _current_entries(remote_text)
        if base_text is None:
            notes = list(current) or None
        else:
            seen = set(_current_entries(base_text)) | set(_active_entries(base_text))
            notes = []
            for entry in (*current, *_active_entries(remote_text)):
                if entry not in seen:
                    seen.add(entry)
                    notes.append(entry)
            if not notes:
                notes = list(current)
    history = [(depth, title, entries) for depth, title, entries in _sections(display_text)
               if not (depth == 2 and title == "Тековно ажурирање")]
    return ver[:8], notes, history


def remote_version():
    """Latest commit sha on main, or '' when it cannot be fetched."""
    try:
        req = urllib.request.Request(API_URL, headers={"Accept": "application/vnd.github.sha", "User-Agent": "skopje-242"})
        with urllib.request.urlopen(req, timeout=CHECK_TIMEOUT) as r:
            sha = r.read().decode("ascii", "ignore").strip()
        return sha if len(sha) == 40 and all(c in "0123456789abcdef" for c in sha) else ""
    except Exception:  # noqa: BLE001 - offline, rate limited, ...
        return ""


GIT = shutil.which("git")
REPO_URL = f"https://github.com/{REPO}.git"


def _git(*args, timeout=30):
    """Run git in the game folder; returns (exit code, stdout).  Never prompts for credentials (the repo is public)."""
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    r = subprocess.run([GIT, *args], cwd=ROOT, capture_output=True, text=True, timeout=timeout, creationflags=flags,
                       env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
    return r.returncode, (r.stdout.strip() or r.stderr.strip())


def is_git_checkout():
    """True when the game folder is a git checkout on branch main with a usable git executable: then git does the update."""
    if not GIT or not os.path.exists(os.path.join(ROOT, ".git")):
        return False
    try:
        return _git("symbolic-ref", "--short", "-q", "HEAD", timeout=10) == (0, "main")
    except Exception:  # noqa: BLE001
        return False


def git_versions():
    """(local, remote) shas for a git checkout.  Fetches main from the public URL (config untouched, no sign-in needed).
    remote == local when nothing new upstream, also when the checkout is AHEAD of GitHub (local commits) or has diverged
    (cannot be fast-forwarded safely, so it is never offered).  ('', '') on any error."""
    try:
        if _git("fetch", "--quiet", REPO_URL, "main", timeout=CHECK_TIMEOUT + 6)[0] != 0:
            return "", ""
        _, local = _git("rev-parse", "HEAD", timeout=10)
        _, remote = _git("rev-parse", "FETCH_HEAD", timeout=10)
        if len(local) != 40 or len(remote) != 40:
            return "", ""
        if _git("merge-base", "--is-ancestor", "HEAD", "FETCH_HEAD", timeout=10)[0] != 0:
            return local, local          # ahead of / diverged from GitHub: nothing safe to apply
        return local, remote
    except Exception:  # noqa: BLE001
        return "", ""


def install_git(sha, prog):
    """Fast-forward main to the fetched commit.  Git itself refuses (and changes nothing) if an uncommitted edit or an
    untracked file would be overwritten; other local changes, text/ included, are left exactly as they are."""
    prog["phase"] = "git"
    try:
        _git("checkout", "--", "src/build.txt", "src/version.txt", timeout=10)   # generated by the build-number bot; a stale local copy must not block the merge
        code, out = _git("merge", "--ff-only", "--quiet", sha, timeout=120)
        if code != 0 and "would be overwritten" in out:
            # Local edits (or untracked files) clash with the update: keep them safely aside instead of failing.
            blocked = [ln.strip() for ln in out.splitlines() if ln.startswith(("\t", " ")) and ln.strip() and not ln.strip().startswith(("Please", "Aborting"))]
            tracked = [f for f in blocked if _git("ls-files", "--error-unmatch", f, timeout=10)[0] == 0]
            if tracked:
                _git("stash", "push", "-m", "updater: local changes before " + sha[:7], "--", *tracked, timeout=60)
            for f in set(blocked) - set(tracked):
                src = os.path.join(ROOT, f)
                backup = src + ".local"
                number = 1
                while os.path.lexists(backup):
                    backup = f"{src}.local.{number}"
                    number += 1
                os.rename(src, backup)
                print(f"[update] {f} -> {backup}")
            code, out = _git("merge", "--ff-only", "--quiet", sha, timeout=120)
        if code != 0:
            raise RuntimeError(out.splitlines()[0] if out else "git merge failed")
        with open(VERSION_FILE, "w", encoding="utf-8") as f:
            f.write(sha)
    except Exception as e:  # noqa: BLE001
        prog["err"] = str(e) or e.__class__.__name__
    finally:
        prog["finished"] = True


def _keep(rel):
    parts = rel.replace("\\", "/").split("/")
    if parts[0] == "music" and len(parts) > 2:           # a station shipped in the repo (the player's own files are not in it)
        return False
    return parts[0] in KEEP_DIRS or rel in KEEP_FILES or (len(parts) == 1 and rel.lower().endswith(".bat"))


def install_delta(base, sha, prog, stage):
    """Fetch only the files that changed between commits `base` and `sha` (GitHub compare API + raw files).
    Raises when that is not possible (unknown base, >= 300 changed files, network error) so the caller falls back to the zip."""
    req = urllib.request.Request(f"https://api.github.com/repos/{REPO}/compare/{base}...{sha}", headers={"User-Agent": "skopje-242"})
    with urllib.request.urlopen(req, timeout=15) as r:
        cmp_ = json.loads(r.read().decode("utf-8"))
    files = cmp_.get("files") or []
    if cmp_.get("status") not in ("ahead",) or not files or len(files) >= 300:
        raise ValueError("delta not usable")
    todo = [f["filename"] for f in files if f.get("status") != "removed" and not _keep(f["filename"])]   # deletions are never applied (see module doc)
    _download(todo, sha, prog, stage)


def install_music(sha, prog, stage):
    """Fetch the shipped station files of `sha` that are missing or differ in size (older updaters never wrote into music/)."""
    req = urllib.request.Request(f"https://api.github.com/repos/{REPO}/git/trees/{sha}?recursive=1", headers={"User-Agent": "skopje-242"})
    with urllib.request.urlopen(req, timeout=15) as r:
        data = json.loads(r.read().decode("utf-8"))
    if data.get("truncated"):
        raise ValueError("tree too large")
    tree = data["tree"]
    todo = []
    for f in tree:
        if f["type"] == "blob" and f["path"].startswith("music/") and not _keep(f["path"]):
            dest = os.path.join(ROOT, *f["path"].split("/"))
            if not os.path.isfile(dest) or os.path.getsize(dest) != f["size"]:
                todo.append(f["path"])
    _download(todo, sha, prog, stage)


def _download(todo, sha, prog, stage):
    """Download into a private directory before replacing any installed file."""
    prog["phase"], prog["n"], prog["nn"] = "extract", 0, len(todo)
    for rel in todo:
        if ".." in rel.split("/"):
            raise ValueError("unexpected path: " + rel)
        url = f"https://raw.githubusercontent.com/{REPO}/{sha}/{urllib.parse.quote(rel)}"
        dest = os.path.join(stage, *rel.split("/"))
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "skopje-242"}), timeout=30) as r, open(dest + ".new", "wb") as out:
            shutil.copyfileobj(r, out)
        os.replace(dest + ".new", dest)
        prog["n"] += 1


def install(sha, prog):
    try:
        update_files.rollback(ROOT)
        with tempfile.TemporaryDirectory(dir=ROOT) as stage:
            _stage(sha, prog, stage)
            update_files.apply(ROOT, stage, sha, MUSIC_MARK, VERSION_FILE)
    except Exception as e:
        prog["err"] = str(e) or e.__class__.__name__
    finally:
        prog["finished"] = True


def _stage(sha, prog, stage):
    base = local_version()
    if len(base) == 40:
        try:
            if base != sha:
                install_delta(base, sha, prog, stage)
            if not os.path.exists(MUSIC_MARK):
                install_music(sha, prog, stage)
            return
        except Exception:  # noqa: BLE001 - fall back to the full zip below
            shutil.rmtree(stage)
            os.mkdir(stage)
            prog["phase"], prog["n"], prog["done"] = "", 0, 0
    tmp = tempfile.mkdtemp(prefix="sk242_upd_")
    try:
        zpath = os.path.join(tmp, "repo.zip")
        req = urllib.request.Request(f"https://codeload.github.com/{REPO}/zip/{sha}", headers={"User-Agent": "skopje-242"})
        with urllib.request.urlopen(req, timeout=30) as r, open(zpath, "wb") as out:
            prog["total"] = int(r.headers.get("Content-Length") or 0)
            while True:
                b = r.read(1 << 16)
                if not b:
                    break
                out.write(b)
                prog["done"] += len(b)
        with zipfile.ZipFile(zpath) as z:
            names = [n for n in z.namelist() if not n.endswith("/")]
            top = names[0].split("/")[0] + "/"
            for n in names:                                   # check everything before touching the game
                if not n.startswith(top) or ".." in n.split("/"):
                    raise ValueError("unexpected path in zip: " + n)
            prog["phase"], prog["n"] = "extract", 0
            for n in names:
                prog["n"] += 1
                prog["nn"] = len(names)
                rel = n[len(top):]
                if _keep(rel):
                    continue
                dest = os.path.join(stage, *rel.split("/"))
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                with z.open(n) as src, open(dest + ".new", "wb") as out:
                    shutil.copyfileobj(src, out)
                os.replace(dest + ".new", dest)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _screen(lines, bar=None, music=None):
    """Progress / error screen in the same comic panel as the update question."""
    import menu
    th = menu._th
    w, h = rl.get_screen_width(), rl.get_screen_height()
    pw, ph = min(w - 40, 880), 300
    px, py = (w - pw) // 2, (h - ph) // 2
    if music is not None:
        music.update()
    rl.begin_drawing()
    rl.clear_background(th["paper"])
    menu._panel(px, py, pw, ph)
    y = py + 34
    for i, (text, size, _c) in enumerate(lines):
        text = font.fit(text, size, pw - 60, "cond")
        col = th["fg"] if i == 0 else th["mu"]
        font.draw_text(text, px + (pw - font.measure_text(text, size, "cond")) // 2, y, size, col, bold="cond")
        y += size + 30
    if bar is not None:
        bw = pw - 80
        bx, by = px + 40, py + ph - 70
        rl.draw_rectangle(bx, by, bw, 28, th["p2"])
        menu._skew(bx, by, max(2, int(bw * bar)), 28, -8, th["a1"])
        rl.draw_rectangle_lines_ex(rl.Rectangle(bx, by, bw, 28), 3, th["ink"])
    if music is not None:
        music.widget()
    rl.end_drawing()


def _prompt(local, remote, music=None, info=("", [], []), ultra=None):
    """Themed update question with current notes and a scrollable grouped release history."""
    import menu
    t0 = rl.get_time()
    sel = 1 if ultra else 0
    last = None
    scroll = 0
    history = info[2] if len(info) > 2 else []
    notes = info[1]
    if notes is None:
        notes = ["Белешките за промените не се достапни."]
    elif not notes:
        notes = ["Нема нови ставки во дневникот за ова ажурирање."]
    title = "Достапна е нова верзија на Скопје 242"
    subtitle = f"Тековна верзија: {GAME_VERSION}   Нова верзија: {info[0] or remote[:7]}"
    buttons = ("Преземи и ажурирај", "Продолжи со тековната")
    content = [("Што е ново во ова ажурирање:", "heading")]
    if ultra:
        count, size, title, notes = ultra
        subtitle = f"Нови или ажурирани модели: {count}     За преземање: {size / 1e6:.2f} МБ"
        buttons = ("Преземи", "Прескокни")
        content = [("Дали сакаш да ги преземеш моделите?", "heading")]
    content.extend(("• " + ln, "current") for ln in notes)
    for depth, heading, entries in history:
        if depth == 2:
            content.extend((("", "blank"), (heading + ":", "heading")))
        else:
            content.append((heading, "subheading"))
        content.extend(("• " + ln, "history") for ln in entries)
    while not rl.window_should_close():
        if music is not None:
            music.update()
        W, H = rl.get_screen_width(), rl.get_screen_height()
        th = menu._th
        pw, ph = min(W - 40, 920), min(H - 40, 760)
        px, py = (W - pw) // 2, (H - ph) // 2
        bw, bh, gap = (pw - 90) // 2, 56, 30
        by = py + ph - bh - 30
        rects = [(px + 30, by), (px + 60 + bw, by)]
        fs = max(16, min(20, H // 36))
        line_h = fs + 6
        text_x, text_w = px + 38, pw - 100
        content_y = py + 136
        view_h = max(60, by - content_y - 14)
        lines = []
        for txt, kind in content:
            if not txt:
                lines.append(("", kind))
            else:
                bold = "cond" if kind in ("heading", "subheading") else False
                lines.extend((part, kind) for part in font.wrap(txt, fs, text_w, bold))
        content_h = len(lines) * line_h
        max_scroll = max(0, content_h - view_h)
        m = rl.get_mouse_position()
        if px + 20 <= m.x < px + pw - 20 and content_y <= m.y < content_y + view_h:
            scroll -= round(rl.get_mouse_wheel_move()) * line_h * 3
        if rl.is_key_pressed(rl.KEY_PAGE_UP):
            scroll -= max(line_h, int(view_h * 0.8))
        if rl.is_key_pressed(rl.KEY_PAGE_DOWN):
            scroll += max(line_h, int(view_h * 0.8))
        scroll = max(0, min(max_scroll, scroll))
        if last is not None and (m.x, m.y) != last:
            for i, (bx, byy) in enumerate(rects):
                if bx <= m.x < bx + bw and byy <= m.y < byy + bh:
                    sel = i
        last = (m.x, m.y)
        hit = next((i for i, (bx, byy) in enumerate(rects) if bx <= m.x < bx + bw and byy <= m.y < byy + bh), None)
        if rl.is_key_pressed(rl.KEY_LEFT) or rl.is_key_pressed(rl.KEY_RIGHT) or rl.is_key_pressed(rl.KEY_TAB):
            sel = 1 - sel
        if rl.get_time() - t0 > 0.3:
            if rl.is_key_pressed(rl.KEY_ENTER) or rl.is_key_pressed(rl.KEY_KP_ENTER) or rl.is_key_pressed(rl.KEY_SPACE):
                return sel == 0
            if rl.is_key_pressed(rl.KEY_ESCAPE):
                return False
            if hit is not None and rl.is_mouse_button_pressed(rl.MOUSE_BUTTON_LEFT):
                return hit == 0
        rl.begin_drawing()
        rl.clear_background(th["paper"])
        menu._panel(px, py, pw, ph)
        for txt, sz, y, col in ((title, 36, py + 34, th["fg"]), (subtitle, 24, py + 100, th["mu"])):
            txt = font.fit(txt, sz, pw - 50, "cond")
            font.draw_text(txt, px + (pw - font.measure_text(txt, sz, "cond")) // 2, y, sz, col, bold="cond")
        rl.begin_scissor_mode(px + 24, content_y, pw - 48, view_h)
        for i, (ln, kind) in enumerate(lines):
            yy = content_y + i * line_h - scroll
            if not ln or -line_h < yy - content_y < view_h:
                col = th["a1"] if kind == "heading" else th["fg"] if kind in ("current", "subheading") else th["mu"]
                font.draw_text(ln, text_x, yy, fs, col, bold="cond" if kind in ("heading", "subheading") else False)
        rl.end_scissor_mode()
        if max_scroll:
            track_x, track_w = px + pw - 16, 6
            thumb_h = max(22, int(view_h * view_h / content_h))
            thumb_y = content_y + int((view_h - thumb_h) * scroll / max_scroll)
            rl.draw_rectangle(track_x, content_y, track_w, view_h, th["p2"])
            rl.draw_rectangle(track_x, thumb_y, track_w, thumb_h, th["a1"])
        for i, (lab, (bx, byy)) in enumerate(zip(buttons, rects)):
            menu._btn(bx, byy, bw, bh, lab, sel == i, 26)
        if music is not None:
            music.widget(keys=False)
        rl.end_drawing()
    return False


SKIP_NOTE = "Ако прескокнеш, можеш да продолжиш да играш и повторно да одбереш при следното ажурирање."


def check_ultra(wait, music, draw):
    import ultra_update
    _check_models(wait, music, draw, ultra_update, "ultra-skipped.txt", "„Ултра“", "Детални модели на згради „Ултра“",
                  ["Ќе се преземат само моделите што недостигаат или се разликуваат од објавените.",
                   "Новите модели ќе ги заменат локалните копии. Архивите не се чуваат.", SKIP_NOTE])


PUBLISH_CARS = ".publish_cars"         # this file in the game folder: the PC whose car models are the ones all players get


def publish_cars():
    """On that PC: a background run that publishes car models changed since the last time (tools/publish_cars.py)."""
    if not os.path.exists(os.path.join(ROOT, PUBLISH_CARS)):
        return
    os.makedirs(os.path.join(ROOT, "logs"), exist_ok=True)
    with open(os.path.join(ROOT, "logs", "publish_cars.log"), "a", encoding="utf-8") as out:
        subprocess.Popen([sys.executable, os.path.join(ROOT, "tools", "publish_cars.py")], cwd=ROOT, stdout=out, stderr=out,
                         env={**os.environ, "PYTHONUTF8": "1"},
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0))


def check_cars(wait, music, draw):
    """Returns True when models were downloaded: the game must restart, its vehicle list is made while this runs."""
    import car_update
    return _check_models(wait, music, draw, car_update, "car-models-skipped.txt", "на возилата", "Детални модели на возила",
                         ["Повеќе од 400 модели на возила: во градот ќе возат уште 331 возило, а постојните ќе бидат подетални.",
                          "Моделите што ги додаде во папката остануваат непроменети. Архивите не се чуваат.", SKIP_NOTE])


def _check_models(wait, music, draw, source, skip_file, what, title, notes):
    root = Path(ROOT).resolve()
    skipped = root / "data/cache" / skip_file
    if not rl.is_window_ready() or rl.window_should_close():
        return False
    status = f"Ги проверувам моделите {what}…"

    def report(done, total):
        nonlocal status
        status = f"Проверка на моделите {what} {done}/{total}"

    commit, todo = wait(lambda: source.pending(root, report), lambda: draw(status))
    marker = GAME_VERSION + " " + commit
    if not todo or (skipped.exists() and skipped.read_text() == marker):
        return False
    total = sum(e["size"] for _, e in todo)
    models = sum(len(e.get("models", "1")) for _, e in todo)                 # a zip holds one building or several cars
    if not _prompt("", "", music, ultra=(models, total, title, notes)):
        skipped.parent.mkdir(parents=True, exist_ok=True)
        skipped.write_text(marker)
        return False
    progress = {"done": 0, "count": 0}
    def run():
        try:
            source.download(root, REPO, commit, todo, progress)
        except Exception as exc:
            print(f"[{source.__name__}] download failed: {exc}")

    def draw_download():
        font.poll_latch()
        if rl.window_should_close():
            raise SystemExit(0)
        status = f'{progress["count"]} / {len(todo)}     {progress["done"] / 1e6:.2f} / {total / 1e6:.2f} МБ'.replace(".", ",")
        _screen([(f"Се преземаат моделите {what}…", 30, rl.WHITE), (status, 20, rl.WHITE)],
                progress["done"] / total, music)
        font.clear_latch()

    wait(run, draw_download)
    if progress["count"] < len(todo):
        until = rl.get_time() + 4
        while rl.get_time() < until and not rl.window_should_close():
            _screen([("Преземањето е прекинато.", 28, rl.WHITE),
                     ("Инсталираните модели се зачувани. Обиди се повторно при следното вклучување.", 18, rl.WHITE)],
                    music=music)
        return False
    return True


def check(wait, music=None):
    """Call once at launch with the window open. Returns True when the game was updated and must restart."""
    if not rl.is_window_ready():
        return False
    def versions():
        use_git = is_git_checkout()
        return use_git, git_versions() if use_git else (local_version(), remote_version())

    use_git, (local, remote) = wait(versions)
    if not remote or (remote == local and (use_git or os.path.exists(MUSIC_MARK))):
        return False
    info = wait(lambda: release_info(remote, local))
    white, grey = rl.WHITE, rl.Color(170, 174, 184, 255)
    if not _prompt(local, remote, music, info):
        return False
    prog = {"done": 0, "total": 0, "err": "", "finished": False}
    th = threading.Thread(target=install_git if use_git else install, args=(remote, prog), daemon=True)
    th.start()
    while not prog["finished"]:
        if prog.get("phase") == "git":
            frac, what = 0.5, "Се ажурира преку git"
        elif prog.get("phase") == "extract":                      # download = first 70 %, unpacking files = the rest
            frac, what = 0.7 + 0.3 * prog["n"] / max(1, prog.get("nn", 1)), f"Се ажурира: {prog['n']} / {prog.get('nn', 0)} датотеки"
        else:
            mb = prog["done"] / 1048576
            # codeload sends no Content-Length (chunked zip): fall back to a typical zip size so the bar still moves
            frac, what = 0.7 * min(0.99, prog["done"] / (prog["total"] or 60 * 1048576)), f"Се презема: {mb:.1f} МБ"
        _screen([("Се презема и се ажурира…", 30, white), (what, 20, grey)], frac, music)
    if prog["err"]:
        t0 = rl.get_time()
        while rl.get_time() - t0 < 4 and not rl.window_should_close():
            _screen([("Ажурирањето не успеа. Играта ќе продолжи со тековната верзија.", 26, white), (prog["err"][:90], 18, grey)],
                    music=music)
        return False
    return True


def restart():
    """Start the game again through run.bat (it re-runs setup if requirements changed) and let this process end."""
    bat = os.path.join(ROOT, "run.bat")
    args = sys.argv[1:]
    if os.name == "nt" and os.path.exists(bat):
        subprocess.Popen(["cmd", "/c", "start", "", "/min", bat] + args, cwd=ROOT)
    else:
        subprocess.Popen([sys.executable] + sys.argv, cwd=ROOT)
