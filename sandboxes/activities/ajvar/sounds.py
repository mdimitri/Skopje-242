"""Short procedural kitchen sounds. Keep them local to the sandbox audio device."""
import numpy as np
import pyray as rl


class Sounds:
    def __init__(self):
        self.clips = {}

    def prepare(self, volume):
        if not volume or not rl.is_audio_device_ready():
            return
        sr = 22050
        rng = np.random.default_rng(242)
        t = np.arange(sr)/sr
        hiss = rng.standard_normal(sr)
        pops = np.zeros_like(t)
        for i in rng.integers(0,sr-800,90):
            pops[i:i+800] += np.exp(-100*t[:800])*hiss[i:i+800]*rng.uniform(.02,.22)
        for key,wave in {
            "fire": .036*hiss + pops,
            "turn": (.17*hiss+np.sin(1280*t)*.26)*np.exp(-22*t),
            "grind": (.28*np.sin(t*419)+.16*hiss)*np.exp(-16*t),
            "jar": (.34*np.sin(t*8120)+.17*np.sin(t*12380))*np.exp(-7*t),
            "pour": .2*np.sin(t*940+t*t*530)*np.sin(32*t)**2*np.exp(-4*t),
        }.items():
            pcm = np.asarray(np.clip(wave,-1,1)*30000,dtype=np.int16)
            sound = rl.load_sound_from_wave(rl.Wave(sr,sr,16,1,rl.ffi.from_buffer(pcm)))
            if rl.is_sound_valid(sound):
                rl.set_sound_volume(sound,volume)
                self.clips[key] = sound

    def play(self,key,pitch=1.):
        if key in self.clips:
            snd = self.clips[key]
            if key!="fire" or not rl.is_sound_playing(snd):
                rl.set_sound_pitch(snd,pitch)
                rl.play_sound(snd)

    def close(self):
        for snd in self.clips.values():
            rl.stop_sound(snd)
            rl.unload_sound(snd)
