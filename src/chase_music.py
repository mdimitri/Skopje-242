"""Independent chase-score playback from assets/music chase/."""
import math
import os
import queue
import random
import shutil
import tempfile
import threading
import wave

import pyray as rl

import modelpool
import radio

EXTS = radio.EXTS
LEVEL = 0.56
FRAGMENT_S = (65.0, 95.0)
FADE_IN_S = 1.6
FADE_OUT_S = 2.8
ENDING_FADE_S = 3.5
CROSSFADE_S = 3.0
CROSSFADE_LEAD_S = 3.6
INTRO_SKIP_S = 12.0


class ChaseMusic:
    def __init__(self, root, aud):
        self.aud = aud
        self.directory = os.path.join(root, "assets", "music chase")
        self.enabled = bool(aud.ok and not aud.dry)
        self.available = False
        self._scanned = False
        self._files = []
        self._bad = set()
        self._last_path = None
        self._rng = random.Random()
        self._seq = 0
        self._tmp = tempfile.mkdtemp(prefix="sk242_chase_") if self.enabled else None
        self._ready = queue.Queue(maxsize=1)
        self._request = threading.Event()
        self._closed = threading.Event()
        self._load_lock = threading.Lock()
        self._loading = False
        self.current = None
        self.next = None
        self._transition = False
        self._transition_elapsed = 0.0
        self._transition_duration = CROSSFADE_S
        self.mix = 0.0
        self.ambient_mix = 0.0
        self._audible = True
        self._target = False
        self._had_pursuit = False
        self._fade_from = 0.0
        self._fade_elapsed = 0.0
        self._fade_duration = FADE_OUT_S
        self._clear_after_fade = False
        self.volume = 0.55
        self.wanted = None
        self._worker = None
        if self.enabled:
            self._worker = threading.Thread(target=self._load_loop, name="chase-music-loader", daemon=True)
            self._worker.start()
            self._request_track()

    def _scan(self):
        files = []
        for directory, _subdirs, names in os.walk(self.directory):
            for name in names:
                if os.path.splitext(name)[1].lower() in EXTS:
                    files.append(os.path.join(directory, name))
        return files

    def _request_track(self):
        if not self.enabled or self._closed.is_set() or self._scanned and not self.available:
            return
        with self._load_lock:
            if self._loading or not self._ready.empty():
                return
            self._loading = True
        self._request.set()

    def _load_loop(self):
        self._files = self._scan()
        self._scanned = True
        self.available = bool(self._files)
        if not self._files:
            with self._load_lock:
                self._loading = False
            return
        while not self._closed.is_set():
            if not self._request.wait(0.1):
                continue
            self._request.clear()
            item = None
            candidates = [p for p in self._files if p not in self._bad and p != self._last_path]
            if not candidates:
                candidates = [p for p in self._files if p not in self._bad]
            self._rng.shuffle(candidates)
            for path in candidates:
                if self._closed.is_set():
                    break
                self._last_path = path
                self._seq += 1
                out = os.path.join(self._tmp, f"fragment_{self._seq}.wav")
                try:
                    length = self._rng.uniform(*FRAGMENT_S)
                    skip_intro = INTRO_SKIP_S
                    if not modelpool.call(radio.cut_fragment, path, out, length, False, None, skip_intro):
                        self._bad.add(path)
                        continue
                    with wave.open(out, "rb") as wav:
                        duration = wav.getnframes() / max(1, wav.getframerate())
                    with self._load_lock:
                        if self._closed.is_set():
                            break
                        sound = rl.load_sound(out)
                        if not rl.is_sound_valid(sound):
                            rl.unload_sound(sound)
                            self._bad.add(path)
                            continue
                    item = {"sound": sound, "path": path, "duration": duration, "elapsed": 0.0,
                            "playing": False, "paused": False}
                    self.available = True
                    break
                except Exception:  # noqa: BLE001 - skip an unsupported or damaged music file
                    self._bad.add(path)
                finally:
                    try:
                        os.remove(out)
                    except OSError:
                        pass
            if item is None and len(self._bad) >= len(self._files):
                self.available = False
            if item is not None and not self._closed.is_set():
                while not self._closed.is_set():
                    with self._load_lock:
                        if self._closed.is_set():
                            break
                        try:
                            self._ready.put_nowait(item)
                            item = None
                        except queue.Full:
                            pass
                    if item is None:
                        break
                    self._closed.wait(0.1)
            if item is not None:
                self._free(item)
            with self._load_lock:
                self._loading = False

    @staticmethod
    def _free(track):
        try:
            rl.stop_sound(track["sound"])
            rl.unload_sound(track["sound"])
        except Exception:  # noqa: BLE001
            pass

    def _collect(self):
        try:
            track = self._ready.get_nowait()
        except queue.Empty:
            return
        if self.current is None:
            self.current = track
        elif self.next is None:
            self.next = track
        else:
            self._free(track)

    def _set_target(self, active, duration, force=False):
        if bool(active) == self._target and not force:
            return
        self._target = bool(active)
        self._fade_from = self.mix
        self._fade_elapsed = 0.0
        self._fade_duration = max(0.05, float(duration))
        if active:
            self._clear_after_fade = False

    def fade_out(self, seconds=ENDING_FADE_S):
        """Use a longer fade for arrest/death, including a chase song already fading in search mode."""
        self._set_target(False, seconds, force=True)
        self._clear_after_fade = self.mix > 0.001 or bool(self.current and (self.current["playing"] or self.current["paused"]))

    def set_volume(self, value):
        self.volume = max(0.0, min(1.0, float(value)))

    def _start(self, track):
        if track is None or track["playing"]:
            return
        try:
            if track["paused"]:
                rl.resume_sound(track["sound"])
            else:
                rl.set_sound_volume(track["sound"], 0.0)
                rl.play_sound(track["sound"])
            track["playing"], track["paused"] = True, False
        except Exception:  # noqa: BLE001
            track["playing"], track["paused"] = False, False

    def _pause(self, track):
        if track is None or not track["playing"]:
            return
        try:
            rl.pause_sound(track["sound"])
        except Exception:  # noqa: BLE001
            pass
        track["playing"], track["paused"] = False, True

    def _begin_transition(self, duration):
        if self.next is None or self._transition:
            return
        self._transition = True
        self._transition_elapsed = 0.0
        self._transition_duration = max(0.5, min(CROSSFADE_S, duration))
        self._start(self.next)

    def _promote_next(self):
        if self.next is None:
            return
        old = self.current
        self.current, self.next = self.next, None
        self._transition = False
        self._transition_elapsed = 0.0
        if old is not None:
            self._free(old)
        if self._target and self.mix > 0.001:
            self._start(self.current)
        self._request_track()

    def _quiet_tracks(self):
        if self._transition and self.next is not None:
            p = min(1.0, self._transition_elapsed / self._transition_duration)
            if p >= 0.5:
                old = self.current
                self.current, self.next = self.next, None
                if old is not None:
                    self._free(old)
            else:
                self._free(self.next)
                self.next = None
            self._transition = False
            self._transition_elapsed = 0.0
        if self._clear_after_fade:
            if self.current is not None:
                self._free(self.current)
            self.current, self.next = self.next, None
            self._transition = False
            self._clear_after_fade = False
        else:
            self._pause(self.current)
            self._free(self.next) if self.next is not None else None
            self.next = None
        if self.current is None:
            self._request_track()

    def _apply_volumes(self, master, duck):
        base = LEVEL * self.volume * max(0.0, float(master)) * max(0.0, float(duck)) * max(0.0, 2.0 * self.mix - 1.0)
        if not self._audible:
            base = 0.0
        if self._transition and self.next is not None:
            p = min(1.0, self._transition_elapsed / self._transition_duration)
            current_gain, next_gain = math.cos(p * math.pi * 0.5), math.sin(p * math.pi * 0.5)
        else:
            current_gain, next_gain = 1.0, 0.0
        for track, gain in ((self.current, current_gain), (self.next, next_gain)):
            if track is not None:
                try:
                    rl.set_sound_volume(track["sound"], min(1.0, base * gain))
                except Exception:  # noqa: BLE001
                    pass

    def update(self, dt, wanted=None, volume=None, master=None, duck=None, enabled=True):
        """Update fades and the pre-cut, in-memory tracks; no file decoding happens in the frame loop."""
        if not self.enabled:
            return
        self._collect()
        if volume is not None:
            self.set_volume(volume)
        master = self.aud.master if master is None else master
        duck = self.aud.duck if duck is None else duck
        self.wanted = wanted
        level = getattr(wanted, "level", 0)
        state = getattr(wanted, "state", "none")
        if not level:
            self._had_pursuit = False
        elif state == "pursuit":
            self._had_pursuit = True
        active = enabled and level > 0 and (state == "pursuit" or not self._had_pursuit) and self.volume > 0 and self.current is not None
        self._audible = bool(enabled)
        if active != self._target:
            self._set_target(active, FADE_IN_S if active else FADE_OUT_S)
            if not active and not level:
                self._clear_after_fade = True
        if self._target:
            self._fade_elapsed += max(0.0, dt)
            f = min(1.0, self._fade_elapsed / self._fade_duration)
            f = f * f * (3.0 - 2.0 * f)
            self.mix = self._fade_from + (1.0 - self._fade_from) * f
        else:
            self._fade_elapsed += max(0.0, dt)
            f = min(1.0, self._fade_elapsed / self._fade_duration)
            f = f * f * (3.0 - 2.0 * f)
            self.mix = self._fade_from * (1.0 - f)

        if self.current is None:
            self._request_track()
        elif self._target and self.next is None:
            self._request_track()

        if self._target and self.mix > 0.001 and self.current is not None:
            self._start(self.current)
        if self.current is not None and self.current["playing"]:
            self.current["elapsed"] = min(self.current["duration"], self.current["elapsed"] + max(0.0, dt))
        if self.next is not None and self.next["playing"]:
            self.next["elapsed"] = min(self.next["duration"], self.next["elapsed"] + max(0.0, dt))
        if self._target and self.current is not None:
            remaining = self.current["duration"] - self.current["elapsed"]
            if not self._transition and self.next is not None and remaining <= CROSSFADE_LEAD_S:
                self._begin_transition(remaining)
        if self._transition:
            self._transition_elapsed += max(0.0, dt)
            if self._transition_elapsed >= self._transition_duration:
                self._promote_next()
        elif self._target and self.current is not None and self.current["elapsed"] >= self.current["duration"]:
            if self.next is not None:
                self._promote_next()
            else:
                self._free(self.current)
                self.current = None
                self._request_track()
        if self._target is False and self.mix <= 0.001 and self._fade_elapsed >= self._fade_duration:
            self.mix = 0.0
            self._quiet_tracks()
        self._apply_volumes(master, duck)
        self.ambient_mix = self.mix if self.available and enabled and self.volume > 0.001 else 0.0
        self.aud.set_chase_ambience(self.ambient_mix)

    def menu_update(self):
        """Keep the in-game chase score and its live volume control moving while the pause menu is open."""
        self.update(rl.get_frame_time(), self.wanted, self.volume, self.aud.master, self.aud.duck, not self.aud.muted)

    def close(self):
        self._closed.set()
        self._request.set()
        if self._worker is not None:
            self._worker.join()
        for track in (self.current, self.next):
            if track is not None:
                self._free(track)
        self.current = self.next = None
        while True:
            try:
                self._free(self._ready.get_nowait())
            except queue.Empty:
                break
        if self._tmp is not None:
            shutil.rmtree(self._tmp, ignore_errors=True)
