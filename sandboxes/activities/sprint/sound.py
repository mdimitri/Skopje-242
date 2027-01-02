"""Loop the city's petrol and diesel stems at each engine's crank speed."""
import io
import wave

import numpy as np
import pyray as rl
import engine_synth as engine


class Sound:
    def __init__(self, volume):
        self.loops, self.cues = [], {}
        self.volume = volume
        if not volume or not rl.is_audio_device_ready():
            return
        for i, key in enumerate(("small", "i4", "truck", "bus")):
            ratio = 3. if i<2 else 2.
            samples = engine._stem(engine.PROFILES[key], ratio, 242+i)
            buf = io.BytesIO()
            with wave.open(buf, "wb") as w:
                w.setparams((1, 2, engine.SR, 0, "NONE", ""))
                w.writeframes((samples*32000).astype("<i2").tobytes())
            raw = buf.getvalue()
            stream = rl.load_music_stream_from_memory(".wav", raw, len(raw))
            stream.looping = True
            rl.set_music_pan(stream, .35 if i%2==0 else .7)
            self.loops.append((stream, raw, engine._rpm(engine.PROFILES[key], ratio)))
        t = np.arange(engine.SR)/engine.SR
        noise = np.random.default_rng(242).standard_normal(len(t))
        for name, hz, length, hiss in (("ready", 493, .11, 0), ("go", 987, .32, 0),
                                       ("shift", 108, .1, .32), ("boost", 184, .72, .62),
                                       ("spin", 860, .81, .23), ("win", 660, .58, 0),
                                       ("loss", 247, .43, 0), ("air", 78, .35, .63),
                                       ("horn", 147, .65, .02), ("reply", 196, .56, .02)):
            phase = hz*t + (6*np.sin(t*21) if name=="spin" else 0)
            signal = np.sin(np.pi*2*phase)*(1-hiss)+hiss*noise
            if name=="win":
                signal += .7*np.sin(np.pi*3*phase)
            if name in ("horn", "reply"):
                signal = np.tanh(2.4*(signal+.76*np.sin(2.5*np.pi*phase)))
                if name=="reply":
                    signal *= np.where((t>.1)&(t<.17), 0., 1.)
            pcm = (signal*np.exp(-4*t/length)*np.minimum(t*400, 1)*14500)[:int(length*engine.SR)].astype("<i2")
            self.cues[name] = rl.load_sound_from_wave(rl.Wave(len(pcm), engine.SR, 16, 1, rl.ffi.from_buffer(pcm)))

    def cue(self, name):
        if name in self.cues:
            s = self.cues[name]
            rl.set_sound_volume(s, self.volume*.64)
            rl.play_sound(s)

    def mix(self, race, gas):
        gap = abs(race.player.x-race.other.x)
        stems = self.loops[2:] if race.player.kind else self.loops[:2]
        for car, (stream, _, rpm) in zip((race.player, race.other), stems):
            gain = (.48 if gas else .25) if car is race.player else .28/(1+gap*.09)
            rl.set_music_volume(stream, self.volume*gain*(.4 if car.cut>0 else 1))
            rl.set_music_pitch(stream, car.rpm/rpm)
            if not rl.is_music_stream_playing(stream):
                rl.play_music_stream(stream)
            rl.update_music_stream(stream)

    def stop(self):
        for stream, _, _ in self.loops:
            rl.stop_music_stream(stream)
        for s in self.cues.values():
            rl.stop_sound(s)

    def close(self):
        self.stop()
        for stream, _, _ in self.loops:
            rl.unload_music_stream(stream)
        for s in self.cues.values():
            rl.unload_sound(s)
