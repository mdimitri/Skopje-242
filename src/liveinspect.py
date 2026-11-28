"""Live debug inspector: pause the game, click a thing, say what looks wrong, get an analysis back in the game.

F8   pause + inspector on/off.  Arrow keys pan the camera, the wheel zooms, a click picks the nearest car / person / light / cone.
     A text box opens: type what is wrong (Macedonian or English) and press Enter to send.  Esc: cancel / leave.  F6 sends all collected notes.
F7   restart the AI traffic process with the code now on disk (cars stay where they are), so an algorithm change can be tried live.

Enter adds a note to the basket (it survives unpausing, several notes over several pauses); F6 sends the basket as one request.
On Enter the game writes the note's files, on F6 the request line:
    debug/snapshots/<id>.json   the whole scene round the clicked thing (every car with its AI state and the worker's blocker, people,
                                bodies, lights with their phases, cones, junction queues and reservations, the last 10 s of history)
    debug/shots/<id>.png        what the screen showed
    debug/inbox.jsonl           one line per request: {"id", "text", "selected", "snapshot", "screenshot", ...}
and watches debug/outbox.jsonl for {"id": ..., "text": ...} lines, which pop up next to the thing in the game.
tools/livedebug.py is the helper the analysing side runs.  See docs/live_debug.md."""
import collections
import json
import math
import os
import time
import traceback

import pyray as rl

import font
import trafficproc

_KP, _KD = rl.is_key_pressed, rl.is_key_down            # the real ones (the typing box silences the game's own key reads)
V3 = rl.Vector3
ON = os.environ.get("SK242_INSPECT") == "1" or bool(os.environ.get("SK242_TEST_INSPECT"))   # runDebug.bat sets it; a normal start has no inspector
HIST_EVERY, HIST_KEEP, RADIUS = 0.25, 40, 90.0
PICK_PX = 34
GOLD, WHITE = rl.Color(250, 214, 80, 255), rl.Color(240, 240, 240, 255)


def _r(v, n=2):
    return round(v, n) if isinstance(v, float) else v


class Inspector:
    def __init__(self, root, log=print, banner=None):
        self.dir = os.path.join(root, "debug")
        self.log, self.banner = log, banner or (lambda *_: None)
        self.active = False
        self.esc_used = False
        self.sel = None                    # {"kind", "obj", "id"}
        self.typing = False
        self.text = ""
        self.notes = []                    # the basket: notes added over one or more pauses, sent together with F6
        self.popups = []                   # {"id", "text", "t", "key"}
        self.keys = {}                     # request id -> the thing it was about (a popup is drawn next to it)
        self.hist = collections.deque(maxlen=HIST_KEEP)
        self._h_t = -9.0
        self.cands = []                    # (kind, obj, screen x, screen y, id) of this frame
        self.shot_path = None
        self.seq = 0
        self.pending_shot = None
        self._out_off = None
        self._out_t = 0.0
        self.reloading = None              # the new traffic worker while it loads
        self._muted = False
        self.intro = True                  # the how-to popup, shown once the world is up (F1 toggles it)

    # ------------------------------------------------------------------------------------------ input
    def _mute(self, on):
        if on and not self._muted:
            rl.is_key_pressed = rl.is_key_down = rl.is_key_released = lambda *_: False
            self._muted = True
        elif not on and self._muted:
            rl.is_key_pressed, rl.is_key_down = _KP, _KD
            self._muted = False

    def begin_frame(self, sim, world, now):
        """Start of the input phase: the hotkeys, the typing box, pending answers.  Call once per frame."""
        if not ON:
            return
        self._mute(False)
        self.esc_used = False
        self._poll_outbox(now)
        self._poll_reload(sim)
        if _KP(rl.KEY_F8):
            self.set_active(not self.active)
        if _KP(rl.KEY_F1) or (self.intro and _KP(rl.KEY_F8)):
            self.intro = not self.intro
        if _KP(rl.KEY_F6):
            self.send()
        if _KP(rl.KEY_F7):
            self.reload_traffic(sim, world)
        if not self.active:
            return
        if _KP(rl.KEY_ESCAPE):
            self.esc_used = True
            if self.popups:
                self.popups.pop()
            elif self.typing:
                self.typing, self.text, self.sel = False, "", None
            elif self.sel is not None:
                self.sel = None
            else:
                self.set_active(False)
        if self.typing:
            while True:
                ch = rl.get_char_pressed()
                if not ch:
                    break
                if ch >= 32 and len(self.text) < 600:
                    self.text += chr(ch)
            if _KP(rl.KEY_BACKSPACE) or rl.is_key_pressed_repeat(rl.KEY_BACKSPACE):
                self.text = self.text[:-1]
            if _KP(rl.KEY_ENTER) or _KP(rl.KEY_KP_ENTER):
                self.submit(sim, now)
            self._mute(True)               # the game must not read the letters as commands

    def set_active(self, on):
        self.active = on
        self.typing, self.text, self.sel = False, "", None
        if on:
            rl.enable_cursor()
        self.banner("Дебаг инспектор: клик на објект, Enter праќа, F8 излез" if on else "Дебаг инспектор исклучен", 2.5)

    def pan(self, dt, ppm):
        """Camera pan while paused: world metres to move this frame."""
        if self.typing:
            return 0.0, 0.0
        sp = 600.0 / max(ppm, 1.0) * dt * (3.0 if _KD(rl.KEY_LEFT_SHIFT) else 1.0)
        return ((_KD(rl.KEY_RIGHT) - _KD(rl.KEY_LEFT)) * sp, (_KD(rl.KEY_DOWN) - _KD(rl.KEY_UP)) * sp)

    # ------------------------------------------------------------------------------------------ picking
    def collect(self, sim, cam, sw, sh):
        """Project everything pickable to the screen."""
        world, out = sim.w, []

        def add(kind, obj, x, y, ident, hgt=1.0):
            try:
                q = rl.get_world_to_screen_ex(V3(x, world.ground_y(x, y) + hgt, y), cam, sw, sh)
            except Exception:  # noqa: BLE001
                return
            if -40 < q.x < sw + 40 and -40 < q.y < sh + 40:
                out.append((kind, obj, q.x, q.y, ident))

        for c in sim.traffic.cars:
            add("car", c, c.x, c.y, f"car#{c.uid}")
        for i, b in enumerate(sim.bodies):
            add("body", b, b.x, b.y, f"body#{i}")
        for p in sim.peds.list:
            add("ped", p, p.x, p.y, f"ped#{getattr(p, 'pid', 0)}", 0.9)
        if sim.walker is not None:
            add("player", sim.walker, sim.walker.x, sim.walker.y, "player", 0.9)
        lights = getattr(sim, "lights", None)
        if lights is not None:
            fx, fy = sim.focus()[:2]
            for i, it in enumerate(lights.items):
                if (it[4] - fx) ** 2 + (it[5] - fy) ** 2 < 250.0 ** 2:
                    add("light", i, it[4], it[5], f"light#{i}", 3.0)
        for k, b in enumerate(getattr(sim, "crews", None) and sim.crews.obstacles() or ()):
            add("cone", b, b.x, b.y, f"cone#{k}", 0.4)
        tx, ty = cam.target.x, cam.target.z                       # world x, y under the camera
        for e in world.points_near(tx, ty, 90.0):                 # trees, signs, poles, signal masts, billboards, low props
            nm, hg = self.prop_kind(world, e)
            add("prop", e, e[0], e[1], f"{nm}@{int(e[0])},{int(e[1])}", min(hg, 3.0) * 0.5)
        gb = getattr(sim, "garbage", None)
        if gb is not None:
            for i, st in enumerate(gb.sites):
                if abs(st["x"] - tx) < 90.0 and abs(st["y"] - ty) < 90.0:
                    add("bin", st, st["x"], st["y"], f"bin#{i}", 0.6)
        self.cands = out
        self.cam = cam

    @staticmethod
    def prop_kind(world, e):
        hg = e[4] - max(e[3], world.ground_y(e[0], e[1]) - 0.3)
        if e[2] >= 0.45 and hg > 8:
            return "tree", hg
        if hg >= 6.4:
            return "billboard", hg
        if hg >= 5.5:
            return "signal-mast", hg
        if hg >= 4.0:
            return "pole/lamp", hg
        if hg >= 2.8:
            return "sign", hg
        return "low-prop", hg

    def ground_hit(self, cam, mx, my, sw, sh, world):
        """Where the mouse ray meets the ground (x, y world metres) or None."""
        ray = rl.get_screen_to_world_ray_ex(rl.Vector2(mx, my), cam, sw, sh)
        if abs(ray.direction.y) < 1e-4:
            return None
        gy = world.ground_y(cam.target.x, cam.target.z)
        for _ in range(4):
            t = (gy - ray.position.y) / ray.direction.y
            x, z = ray.position.x + ray.direction.x * t, ray.position.z + ray.direction.z * t
            gy = world.ground_y(x, z)
        return x, z

    def ground_info(self, world, x, y):
        """What the ground at (x, y) is: the nearest roads / paths, which lane or sidewalk, the surface class."""
        if not hasattr(self, "_ebox"):
            self._ebox = [(min(p[0] for p in e["pts"]), min(p[1] for p in e["pts"]), max(p[0] for p in e["pts"]), max(p[1] for p in e["pts"]))
                          for e in world.edges]
        near = []
        for i, (x0, y0, x1, y1) in enumerate(self._ebox):
            if x0 - 40 < x < x1 + 40 and y0 - 40 < y < y1 + 40:
                e = world.edges[i]
                best = None
                for a, b in zip(e["pts"], e["pts"][1:]):
                    dx, dy = b[0] - a[0], b[1] - a[1]
                    L2 = dx * dx + dy * dy or 1.0
                    t = max(0.0, min(1.0, ((x - a[0]) * dx + (y - a[1]) * dy) / L2))
                    px, py = a[0] + dx * t, a[1] + dy * t
                    d = math.hypot(x - px, y - py)
                    if best is None or d < best[0]:
                        best = (d, (dx * (y - a[1]) - dy * (x - a[0])) / math.sqrt(L2), t, a, b)
                if best is not None:
                    near.append((best[0], i, best[1]))
        near.sort()
        roads = []
        for d, i, side in near[:4]:
            e = world.edges[i]
            half = e["w"] / 2.0
            if e["drive"]:
                if d <= half:
                    nl = max(1, e["lanes"])
                    lw = e["w"] / nl
                    zone = f"carriageway: lane {min(nl, int(d / lw) + 1) if not e['ow'] else min(nl, int((side + half) / lw) + 1)} of {nl} counted " + ("from the road centre" if not e["ow"] else "from the right edge") + f", {'right' if side < 0 else 'left'} of the edge direction"
                elif d <= half + 4.5:
                    zone = f"sidewalk / verge strip {round(d - half, 1)} m outside the carriageway"
                else:
                    zone = "beside the road (not on it)"
            else:
                zone = "on the footpath" if d <= half else "beside the footpath"
            roads.append({"edge": i, "cls": e["cls"], "name": e.get("name"), "drive": e["drive"], "oneway": e["ow"], "width": _r(e["w"]), "lanes": e["lanes"],
                          "directional_lanes": e.get("directional_lanes"), "sidewalk_sides": e.get("sidewalk_sides"), "bridge": e["bridge"], "tunnel": e["tunnel"],
                          "dist_to_centreline": _r(d), "side": _r(side), "zone": zone, "a": e["a"], "b": e["b"]})
        return {"surface": ("ground", "water", "bridge", "road")[world.surface(x, y)], "zebra": bool(world.on_zebra(x, y)),
                "kerb": bool(world.kerb(x, y)), "pedestrian_ground": bool(world.pedestrian_ground(x, y)), "roads": roads}

    def _pos(self, kind, obj, sim):
        if kind == "light":
            it = sim.lights.items[obj]
            return it[4], it[5]
        if kind == "prop":
            return obj[0], obj[1]
        if kind in ("bin", "ground"):
            return obj["x"], obj["y"]
        return obj.x, obj.y

    def handle_click(self, sim, sw, sh, now):
        """A left click while paused: close a popup under it, else pick the nearest thing and open the text box."""
        if not self.active or self.typing or not rl.is_mouse_button_pressed(rl.MOUSE_BUTTON_LEFT):
            return
        mx, my = rl.get_mouse_x(), rl.get_mouse_y()
        for pp in self.popups:
            x, y, w, h = pp.get("box", (0, 0, 0, 0))
            if x <= mx <= x + w and y <= my <= y + h:
                self.popups.remove(pp)
                return
        if my < 50 and mx > sw - 430:                      # the menu / exit buttons
            return
        best, bd = None, PICK_PX ** 2
        for c in self.cands:
            d = (c[2] - mx) ** 2 + (c[3] - my) ** 2
            if d < bd:
                best, bd = c, d
        if best is None:                                   # bare ground: the road lane / sidewalk / crossing under the pointer
            gh = self.ground_hit(self.cam, mx, my, sw, sh, sim.w)
            if gh is None:
                return
            info = self.ground_info(sim.w, *gh)
            best = ("ground", {"x": gh[0], "y": gh[1], "info": info}, mx, my, f"ground@{int(gh[0])},{int(gh[1])}")
        self.seq += 1
        rid = time.strftime("%H%M%S") + f"-{self.seq}"
        self.sel = {"kind": best[0], "obj": best[1], "id": best[4], "rid": rid}
        self.typing, self.text = True, ""
        self.shot_path = os.path.join(self.dir, "shots", rid + ".png")

    def selftest(self, sim, frame, f0):
        """--test only (SK242_TEST_INSPECT=<frame>): press F8, click the car nearest the screen centre, type, send, and fake an answer."""
        if frame == f0:
            self.set_active(True)
        elif frame == f0 + 3 and self.cands:
            want = os.environ.get("SK242_TEST_INSPECT_KIND", "car")
            if want == "ground":
                sw_, sh_ = rl.get_screen_width(), rl.get_screen_height()
                gh = self.ground_hit(self.cam, sw_ // 2, sh_ // 2, sw_, sh_, sim.w)
                c = ("ground", {"x": gh[0], "y": gh[1], "info": self.ground_info(sim.w, *gh)}, 0, 0, "ground@test")
            else:
                cars = [c for c in self.cands if c[0] == want] or self.cands
                c = min(cars, key=lambda q: (q[2] - 640) ** 2 + (q[3] - 360) ** 2)
            self.sel = {"kind": c[0], "obj": c[1], "id": c[4], "rid": "selftest"}
            self.typing, self.text = True, "Колата стои и не знам зошто"
            self.shot_path = os.path.join(self.dir, "shots", "selftest.png")
        elif frame == f0 + 6 and self.sel is not None:
            self.submit(sim, frame / 60.0)
        elif frame == f0 + 8:
            self.send("selftest")
        elif frame == f0 + 10:
            self.reload_traffic(sim, sim.w)
        elif frame == f0 + 20:
            with open(os.path.join(self.dir, "outbox.jsonl"), "a", encoding="utf-8") as f:
                f.write(json.dumps({"id": "selftest", "text": "Тест одговор: колата чека зад друга кола на црвено светло. Ова е проба на popup прозорецот со долг текст кој се прелева во повеќе редови."}, ensure_ascii=False) + "\n")

    # ------------------------------------------------------------------------------------------ history
    def sample(self, sim, now):
        if not ON or self.active or now - self._h_t < HIST_EVERY:
            return
        self._h_t = now
        fx, fy = sim.focus()[:2]
        snap = {}
        for c in sim.traffic.cars:
            if (c.x - fx) ** 2 + (c.y - fy) ** 2 < 160.0 ** 2:
                snap[c.uid] = (_r(c.x, 1), _r(c.y, 1), _r(c.v, 1), _r(c.stuck, 1), int(bool(c.braking)), c.e, c.d, _r(c.s, 1))
        self.hist.append((round(now, 2), snap))

    # ------------------------------------------------------------------------------------------ snapshot
    def _car(self, sim, c, sig):
        w = sim.w
        d = {"id": f"car#{c.uid}", **{k: _r(getattr(c, k, None)) for k in trafficproc.SYNC if k not in ("color", "cab", "gz", "pitch", "roll", "tgz", "tpitch", "troll")}}
        for k in ("nxt", "nx2", "goal", "turnaround", "arr"):
            d[k] = trafficproc._ser(d.get(k))
        e = w.edges[c.e]
        end = 1 if c.d == 1 else 0
        d["edge"] = {"cls": e["cls"], "name": e.get("name"), "w": _r(e["w"]), "oneway": e["ow"], "len": _r(e["len"]), "a": e["a"], "b": e["b"]}
        d["to_end"] = _r(e["len"] - c.s if c.d == 1 else c.s)
        d["end_signal"] = {None: None, 0: "green", 1: "yellow", 2: "red"}[sig.state_of(c.e, end)] if sig is not None else None
        return d

    def snapshot(self, sim, sel, text, tproc, now):
        cx, cy = self._pos(sel["kind"], sel["obj"], sim)
        R2 = RADIUS ** 2

        def near(o):
            return (o.x - cx) ** 2 + (o.y - cy) ** 2 <= R2

        sig = getattr(sim, "lights", None)
        snap = {"id": sel["rid"], "text": text, "game_hour": _r(sim.clock.hour), "game_time_s": _r(now),
                "selected": {"kind": sel["kind"], "id": sel["id"], "x": _r(cx), "y": _r(cy)}, "radius_m": RADIUS}
        w_ = sim.w
        if sel["kind"] == "prop":
            nm, hg = self.prop_kind(w_, sel["obj"])
            snap["selected"]["detail"] = {"what": nm, "height_m": _r(hg), "radius_m": _r(sel["obj"][2]), "raw": list(map(_r, sel["obj"][:5]))}
        elif sel["kind"] == "bin":
            snap["selected"]["detail"] = {k: (_r(v) if not isinstance(v, (dict, list)) else str(v)[:80]) for k, v in sel["obj"].items()}
        elif sel["kind"] == "ground":
            snap["selected"]["detail"] = sel["obj"]["info"]
        if sel["kind"] != "ground":
            snap["ground_here"] = self.ground_info(w_, cx, cy)
        snap["props_nearby"] = [{"what": self.prop_kind(w_, e)[0], "x": _r(e[0]), "y": _r(e[1]), "height_m": _r(self.prop_kind(w_, e)[1])}
                                for e in w_.points_near(cx, cy, 30.0)][:80]
        gb = getattr(sim, "garbage", None)
        if gb is not None:
            snap["bins_nearby"] = [{"id": f"bin#{i}", "x": _r(st["x"]), "y": _r(st["y"]), "edge": st["edge"], "kind": st["kind"]}
                                   for i, st in enumerate(gb.sites) if (st["x"] - cx) ** 2 + (st["y"] - cy) ** 2 < 30.0 ** 2][:30]
        snap["cars"] = [self._car(sim, c, sig) for c in sim.traffic.cars if near(c)]
        snap["peds"] = [{"id": f"ped#{getattr(p, 'pid', 0)}", "x": _r(p.x), "y": _r(p.y), "mode": p.mode, "vx": _r(p.vx), "vy": _r(p.vy)}
                        for p in sim.peds.list if near(p)]
        snap["bodies"] = [{"id": f"body#{i}", "x": _r(b.x), "y": _r(b.y), "h": _r(b.h), "kind": b.kind, "vx": _r(b.vx), "vy": _r(b.vy),
                           "player": bool(b.player_car), "health": _r(b.health), "parked_idx": b.parked_idx}
                          for i, b in enumerate(sim.bodies) if near(b)]
        if sim.walker is not None:
            snap["player"] = {"x": _r(sim.walker.x), "y": _r(sim.walker.y), "mode": sim.mode}
        snap["cones"] = [{"x": _r(b.x), "y": _r(b.y)} for b in (sim.crews.obstacles() if getattr(sim, "crews", None) else ()) if near(b)]
        if sig is not None:
            snap["signals"] = [{"id": f"light#{i}", "node": it[0], "edge": it[1], "end": it[2], "group": it[3], "x": _r(it[4]), "y": _r(it[5]),
                                "state": ("green", "yellow", "red")[sig.state(i)]}
                               for i, it in enumerate(sig.items) if (it[4] - cx) ** 2 + (it[5] - cy) ** 2 <= R2]
        ai = tproc.inspect({"cx": cx, "cy": cy, "radius": RADIUS}) if tproc is not None else None
        snap["ai_process"] = ai if ai is not None else "traffic runs in the game process (no worker): blk/arr are in each car record"
        if ai:                                                  # the worker's blocker next to each car, and the chain from the selected one
            by = {c["id"]: c for c in snap["cars"]}
            for k, a in ai["cars"].items():
                if k in by:
                    by[k]["ai"] = a
            chain, cur, seen = [], sel["id"] if sel["kind"] == "car" else None, set()
            while cur in ai["cars"] and cur not in seen:
                seen.add(cur)
                blk = ai["cars"][cur]["blk"]
                chain.append({"car": cur, "waits_for": blk, "signal_at_end": by.get(cur, {}).get("end_signal"), "to_end": by.get(cur, {}).get("to_end")})
                cur = blk if isinstance(blk, str) else None
            snap["blocker_chain"] = chain
        snap["history_10s"] = [{"t": t, "cars": {f"car#{u}": v for u, v in s.items() if (v[0] - cx) ** 2 + (v[1] - cy) ** 2 <= R2}}
                               for t, s in self.hist]
        snap["history_fields"] = ["x", "y", "v", "stuck", "braking", "edge", "dir", "s"]
        return snap

    def send(self, bid=None):
        """F6: write the whole basket as ONE request and empty it."""
        if not self.notes:
            self.banner("Нема белешки за испраќање", 2.0)
            return
        bid = bid or time.strftime("%H%M%S") + "-batch"
        try:
            notes = [{k: v for k, v in n.items() if k != "obj"} for n in self.notes]
            line = {"id": bid, "time": time.strftime("%Y-%m-%dT%H:%M:%S"), "text": "\n".join(f"[{n['selected']['id']}] {n['text']}" for n in notes), "notes": notes}
            with open(os.path.join(self.dir, "inbox.jsonl"), "a", encoding="utf-8") as f:
                f.write(json.dumps(line, ensure_ascii=False) + "\n")
            self.keys[bid] = (self.notes[0]["kind"], self.notes[0]["obj"])
            self.banner(f"Испратено на анализа: {len(notes)} белешки ({bid})", 3.0)
            self.log(f"[inspect] request {bid} sent with {len(notes)} notes")
            self.notes = []
        except Exception:  # noqa: BLE001
            self.log("[inspect] send failed:\n" + traceback.format_exc())
            self.banner("Инспекторот не успеа да запише", 3.0)

    def submit(self, sim, now):
        sel, text = self.sel, self.text.strip()
        self.typing, self.text = False, ""
        if sel is None:
            return
        try:
            os.makedirs(os.path.join(self.dir, "snapshots"), exist_ok=True)
            os.makedirs(os.path.join(self.dir, "shots"), exist_ok=True)
            snap = self.snapshot(sim, sel, text, getattr(sim, "tproc", None), now)
            sp = os.path.join(self.dir, "snapshots", sel["rid"] + ".json")
            with open(sp, "w", encoding="utf-8") as f:
                json.dump(snap, f, ensure_ascii=False, separators=(",", ":"))
            self.notes.append({"id": sel["rid"], "text": text, "selected": snap["selected"], "kind": sel["kind"], "obj": sel["obj"],
                               "snapshot": f"debug/snapshots/{sel['rid']}.json", "screenshot": f"debug/shots/{sel['rid']}.png",
                               "cars": len(snap["cars"]), "peds": len(snap["peds"])})
            self.banner(f"Додадена белешка {len(self.notes)} (F6: испрати сè на анализа)", 3.0)
            self.log(f"[inspect] note {len(self.notes)} added: {sel['id']} \"{text[:80]}\"")
        except Exception:  # noqa: BLE001
            self.log("[inspect] submit failed:\n" + traceback.format_exc())
            self.banner("Инспекторот не успеа да запише", 3.0)
        self.sel = None

    # ------------------------------------------------------------------------------------------ answers
    def _poll_outbox(self, now):
        if now - self._out_t < 0.5:
            return
        self._out_t = now
        p = os.path.join(self.dir, "outbox.jsonl")
        try:
            size = os.path.getsize(p)
        except OSError:
            if self._out_off is None:
                self._out_off = 0
            return
        if self._out_off is None:                          # first look: ignore answers of earlier sessions
            self._out_off = size
            return
        if size < self._out_off:
            self._out_off = 0
        if size == self._out_off:
            return
        try:
            with open(p, "rb") as f:
                f.seek(self._out_off)
                data = f.read()
        except OSError:
            return
        nl = data.rfind(b"\n")
        if nl < 0:
            return
        self._out_off += nl + 1
        for ln in data[:nl].decode("utf-8", "replace").splitlines():
            try:
                m = json.loads(ln)
                self.popups.append({"id": str(m.get("id", "")), "text": str(m.get("text", "")), "t": now})
                self.banner("Одговор од анализата", 2.0)
            except ValueError:
                self.log("[inspect] bad outbox line ignored")

    # ------------------------------------------------------------------------------------------ hot reload of the traffic AI
    def reload_traffic(self, sim, world):
        if self.reloading is not None:
            return
        old = getattr(sim, "tproc", None)
        if old is None:
            self.banner("Нема процес за сообраќај (работи во играта)", 3.0)
            return
        try:
            self.reloading = trafficproc.start(sim, world, report=self.log)
        except Exception:  # noqa: BLE001
            self.reloading = None
        self.banner("Сообраќајот се вчитува со новиот код..." if self.reloading else "Рестартот не успеа", 3.0)

    def _poll_reload(self, sim):
        nw = self.reloading
        if nw is None:
            return
        try:
            if not nw.conn.poll():
                return
            ok = nw.wait_ready(timeout=5.0)
        except Exception:  # noqa: BLE001
            ok = False
        self.reloading = None
        if not ok:
            self.banner("Новиот сообраќаен процес не стартуваше (старот продолжува)", 4.0)
            return
        old = sim.tproc
        if old is not None:
            nw.uid_next = old.uid_next
            old.stop()
        sim.tproc = nw
        self.log("[inspect] traffic worker restarted with the code on disk")
        self.banner("Сообраќајот: нов код вчитан (F7)", 3.0)

    # ------------------------------------------------------------------------------------------ drawing
    def end_of_frame_shot(self):
        """After the composed frame is drawn: save the screenshot the click asked for."""
        p, self.shot_path = self.shot_path, None
        if not p:
            return
        try:
            os.makedirs(os.path.dirname(p), exist_ok=True)
            im = rl.load_image_from_screen()
            ok = rl.export_image(im, p)
            self.log(f"[inspect] screenshot {p} ok={ok} {im.width}x{im.height}")
            rl.unload_image(im)
        except Exception:  # noqa: BLE001
            self.log("[inspect] screenshot failed:\n" + traceback.format_exc())

    @staticmethod
    def _wrap(text, size, width):
        lines = []
        for para in text.split("\n"):
            cur = ""
            for wd in para.split(" "):
                t = (cur + " " + wd).strip()
                if font.measure_text(t, size) > width and cur:
                    lines.append(cur)
                    cur = wd
                else:
                    cur = t
            lines.append(cur)
        return lines

    HELP = ("ДЕБАГ ИНСПЕКТОР - како се користи",
            "",
            "F8   Пауза на играта + вклучи/исклучи инспектор",
            "       стрелки: движи камера (Shift побрзо), тркалце: зум",
            "Клик   избери објект (кола, човек, семафор, конус, знак, столб,",
            "       контејнер) или празна земја = лента/тротоар/раскрсница.",
            "       Отвора се кутија: опиши што не е во ред",
            "Enter  додај белешка во корпата (чува се и по откочување,",
            "       можеш да собереш повеќе белешки од повеќе паузи)",
            "F6   испрати ја целата корпа на анализа",
            "       (снимка на сцената + слика одат во debug/)",
            "F7   рестартирај го сообраќајот со новиот код од дискот",
            "Esc  откажи / назад / излез од инспекторот",
            "F1   покажи/скриј го ова упатство",
            "",
            "Одговорот од анализата се појавува во игра до објектот",
            "(клик на него го затвора).")
    LEGEND = ("F8 пауза/инспектор", "Клик избери (и лента/тротоар)", "Enter додај белешка", "F6 испрати белешки", "F7 рестарт сообраќај", "F1 упатство")

    def _legend(self, sw, sh):
        x, y, w = sw - 236, 232, 226
        h = 26 + 19 * len(self.LEGEND)
        rl.draw_rectangle_rounded(rl.Rectangle(x, y, w, h), 0.08, 6, rl.Color(10, 10, 14, 200))
        font.draw_text("ДЕБАГ" + (" (пауза)" if self.active else ""), x + 10, y + 5, 15, GOLD)
        for i, t in enumerate(self.LEGEND):
            font.draw_text(t, x + 10, y + 26 + i * 19, 15, WHITE)
        font.draw_text("Излез: " + self.dir, 10, sh - 70, 14, rl.Color(200, 200, 210, 230))

    def _intro(self, sw, sh):
        w, lh = min(640, sw - 40), 24
        lines = self.HELP + ("", "Излез (белешки, снимки, сцени): " + self.dir)
        h = 24 + lh * len(lines) + 26
        x, y = (sw - w) // 2, max(20, (sh - h) // 2 - 40)
        rl.draw_rectangle_rounded(rl.Rectangle(x, y, w, h), 0.04, 6, rl.Color(10, 12, 20, 240))
        for i, t in enumerate(lines):
            font.draw_text(t, x + 20, y + 14 + i * lh, 19 if i else 22, GOLD if i == 0 else WHITE)
        font.draw_text("F1 или F8: затвори", x + 20, y + h - 28, 16, rl.Color(160, 160, 170, 255))

    def draw(self, sim, cam, sw, sh, now):
        if not ON:
            return
        self._legend(sw, sh)
        if self.intro:
            self._intro(sw, sh)
        if not (self.active or self.popups):
            return
        if self.active:
            font.draw_text("ДЕБАГ ИНСПЕКТОР  |  клик: избери  |  стрелки: движи  |  Enter: додај белешка  |  F6: испрати сè  |  Esc: назад  |  F7: рестарт на сообраќај", 10, sh - 26, 16, GOLD)
            mx, my = rl.get_mouse_x(), rl.get_mouse_y()
            hover = None
            for kind, obj, x, y, ident in self.cands:
                col = rl.Color(120, 200, 255, 200)
                if kind == "car" and (obj.stuck >= 3.0):
                    col = rl.Color(255, 70, 50, 255)
                elif kind == "car" and obj.v < 0.3:
                    col = rl.Color(255, 170, 40, 230)
                elif kind == "prop":
                    col = rl.Color(150, 150, 150, 170)
                elif kind == "bin":
                    col = rl.Color(190, 120, 60, 220)
                elif kind == "light":
                    col = (rl.Color(60, 230, 90, 255), rl.Color(250, 220, 40, 255), rl.Color(255, 60, 60, 255))[sim.lights.state(obj)]
                rl.draw_circle(int(x), int(y), 4, col)
                if (x - mx) ** 2 + (y - my) ** 2 < PICK_PX ** 2 and (hover is None or (x - mx) ** 2 + (y - my) ** 2 < hover[0]):
                    hover = ((x - mx) ** 2 + (y - my) ** 2, x, y, ident)
            if hover:
                rl.draw_circle_lines(int(hover[1]), int(hover[2]), 16, WHITE)
                font.draw_text(hover[3], int(hover[1]) + 20, int(hover[2]) - 8, 15, WHITE)
            for n in self.notes:
                for kind, obj, x, y, ident in self.cands:
                    if ident == n["selected"]["id"]:
                        rl.draw_circle_lines(int(x), int(y), 14, rl.Color(120, 255, 160, 255))
            if self.notes:
                font.draw_text(f"Белешки: {len(self.notes)}  (F6: испрати)", 10, sh - 48, 16, rl.Color(120, 255, 160, 255))
            if self.sel is not None and self.sel["kind"] == "ground":
                o = self.sel["obj"]
                q = rl.get_world_to_screen_ex(V3(o["x"], sim.w.ground_y(o["x"], o["y"]), o["y"]), cam, sw, sh)
                rl.draw_circle_lines(int(q.x), int(q.y), 20, GOLD)
                rl.draw_circle_lines(int(q.x), int(q.y), 21, GOLD)
            if self.sel is not None:
                for kind, obj, x, y, ident in self.cands:
                    if ident == self.sel["id"]:
                        rl.draw_circle_lines(int(x), int(y), 20, GOLD)
                        rl.draw_circle_lines(int(x), int(y), 21, GOLD)
            if self.typing:
                w, h = min(760, sw - 40), 150
                x, y = (sw - w) // 2, sh - h - 30
                rl.draw_rectangle_rounded(rl.Rectangle(x, y, w, h), 0.06, 6, rl.Color(10, 10, 14, 235))
                font.draw_text(f"{self.sel['id']} — што не е во ред? (Enter: додај белешка, Esc: откажи)", x + 14, y + 8, 18, GOLD)
                lines = self._wrap(self.text + ("|" if int(now * 2) % 2 == 0 else " "), 20, w - 28)[-4:]
                for i, ln in enumerate(lines):
                    font.draw_text(ln, x + 14, y + 40 + i * 26, 20, WHITE)
        for pp in self.popups:
            if not self.active and now - pp["t"] > 45.0:
                continue
            kt = self.keys.get(pp["id"])
            ax, ay = 40, 110
            if kt is not None:
                for kind, obj, x, y, ident in self.cands:
                    if (kind, obj) == kt:
                        ax, ay = int(x) + 24, int(y) - 40
                        break
            w = min(520, sw - 60)
            lines = self._wrap(pp["text"], 17, w - 24)[:18]
            h = 34 + 22 * len(lines)
            ax, ay = max(10, min(ax, sw - w - 10)), max(10, min(ay, sh - h - 10))
            pp["box"] = (ax, ay, w, h)
            rl.draw_rectangle_rounded(rl.Rectangle(ax, ay, w, h), 0.06, 6, rl.Color(20, 28, 44, 240))
            font.draw_text("Анализа " + pp["id"] + (" (клик: затвори)" if self.active else ""), ax + 12, ay + 6, 15, GOLD)
            for i, ln in enumerate(lines):
                font.draw_text(ln, ax + 12, ay + 30 + i * 22, 17, WHITE)
