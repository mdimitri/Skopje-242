"""Close lance, reflected spray and drain returns for the manual wash bay."""
from pathlib import Path
import math
import pyray as rl

ROOT = Path(__file__).resolve().parents[1] / "assets" / "carwash"


class BayAudio:
    def __init__(self, volume):
        self.volume = volume
        self.loops = {}
        self.cues = {}
        self.held = False
        self.tail = 0.
        if volume > 0 and rl.is_audio_device_ready():
            for name in ("pump", "jet", "foam", "splash", "drain", "towel", "buff"):
                stream = rl.load_music_stream(str(ROOT / (name+".wav")))
                stream.looping = True
                rl.set_music_volume(stream, 0)
                rl.play_music_stream(stream)
                self.loops[name] = stream, 0.
            for name in ("click", "release", "drips"):
                self.cues[name] = rl.load_sound(str(ROOT / (name+".wav")))

    def cue(self, name, level):
        snd = self.cues[name]
        rl.set_sound_volume(snd, self.volume*level)
        rl.play_sound(snd)

    def update(self, dt, firing, soap, on_car, pan, runoff, cloth=0., buff=False):
        if not self.loops:
            return
        if firing != self.held:
            if firing:
                rl.stop_sound(self.cues["drips"])
                self.cue("click", .38)
            else:
                self.cue("release", .32)
                self.cue("drips", .26)
            self.held = firing
        self.tail = 1. if firing else self.tail*math.exp(-dt*2.7)
        # Motor coasts to a stop. The wet floor stays audible after pressure falls.
        targets = {"pump": .29*self.tail, "jet": .62 if firing and not soap else 0.,
                   "foam": .55 if firing and soap else 0.,
                   "splash": firing*(.42 if on_car else .16)*(.5 if soap else 1.),
                   "towel": .33*cloth if not buff else 0.,
                   "buff": .28*cloth if buff else 0.,
                   "drain": .23*min(1., runoff)}
        for name, (stream, gain) in self.loops.items():
            rl.update_music_stream(stream)
            gain += (targets[name]-gain)*(1-math.exp(-dt*(5 if name=="drain" else 23)))
            rl.set_music_volume(stream, gain*self.volume)
            if name in ("towel","buff"):
                rl.set_music_pitch(stream,.72+.34*cloth)
            if name in ("jet","foam","splash","towel","buff"):
                rl.set_music_pan(stream, .5-.26*pan)
            if name=="splash":
                rl.set_music_pitch(stream, 1.1 if on_car else .79)
            self.loops[name] = stream, gain

    def close(self):
        for stream,_ in self.loops.values():
            rl.stop_music_stream(stream)
            rl.unload_music_stream(stream)
        for snd in self.cues.values():
            rl.stop_sound(snd)
            rl.unload_sound(snd)
