"""Live debug helper: the analysing side of the in-game inspector (src/liveinspect.py).

    python tools/livedebug.py watch  [GAME_DIR]     wait for new requests, print each one with a digest of its scene (Ctrl-C to stop)
    python tools/livedebug.py show   ID [GAME_DIR]  digest of one request (the full JSON is debug/snapshots/<ID>.json)
    python tools/livedebug.py reply  ID "text" [GAME_DIR]   answer: the text pops up next to the clicked thing in the game
GAME_DIR defaults to the folder above this script (D:\\GTA on Martin's PC)."""
import json
import os
import sys
import time


def _dir(args):
    return os.path.join(args[0] if args else os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "debug")


def digest(d, rid):
    """A request is a batch of notes (one per clicked thing, possibly from several pauses)."""
    inbox = [json.loads(x) for x in open(os.path.join(d, "inbox.jsonl"), encoding="utf-8").read().splitlines() if x.strip()]
    req = next(r for r in inbox if r["id"] == rid)
    out = [f"request {rid}: {len(req['notes'])} notes"]
    for n in req["notes"]:
        s = json.load(open(os.path.join(d, "snapshots", n["id"] + ".json"), encoding="utf-8"))
        sel = s["selected"]
        out += ["-" * 60, f"note {n['id']}: {sel['id']} at ({sel['x']}, {sel['y']}), game hour {s['game_hour']}", f"Martin says: {s['text']}",
                f"screenshot: {os.path.join(d, 'shots', n['id'] + '.png')}", f"full scene: {os.path.join(d, 'snapshots', n['id'] + '.json')}"]
        me = next((c for c in s["cars"] if c["id"] == sel["id"]), None)
        if me:
            out.append("selected car: " + json.dumps({k: me[k] for k in ("e", "d", "s", "v", "stuck", "braking", "lane", "nxt", "turn", "to_end", "end_signal", "edge", "ai") if k in me}, ensure_ascii=False))
        if s.get("blocker_chain"):
            out.append("blocker chain: " + " -> ".join(f"{c['car']}[{c['signal_at_end'] or '-'} light, {c['to_end']} m to end] waits for {c['waits_for']}" for c in s["blocker_chain"]))
        stuck = [c["id"] for c in s["cars"] if c.get("stuck", 0) >= 3.0]
        out.append(f"{len(s['cars'])} cars ({len(stuck)} stuck >= 3 s: {', '.join(stuck[:12])}), {len(s['peds'])} people, {len(s['bodies'])} bodies, {len(s['cones'])} cones, {len(s.get('signals', []))} signals")
    return "\n".join(out)


def main():
    a = sys.argv[1:]
    if not a:
        print(__doc__)
        return
    cmd = a[0]
    if cmd == "watch":
        d = _dir(a[1:2])
        os.makedirs(d, exist_ok=True)
        path, seen = os.path.join(d, "inbox.jsonl"), 0
        print("waiting for requests in", path)
        while True:
            if os.path.exists(path):
                lines = open(path, encoding="utf-8").read().splitlines()
                for ln in lines[seen:]:
                    print("=" * 70)
                    print(digest(d, json.loads(ln)["id"]))
                    sys.stdout.flush()
                seen = len(lines)
            time.sleep(1.0)
    elif cmd == "show":
        print(digest(_dir(a[2:3]), a[1]))
    elif cmd == "reply":
        d = _dir(a[3:4])
        with open(os.path.join(d, "outbox.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps({"id": a[1], "text": a[2]}, ensure_ascii=False) + "\n")
        print("sent")


if __name__ == "__main__":
    main()
