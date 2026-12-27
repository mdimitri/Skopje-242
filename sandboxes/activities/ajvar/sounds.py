"""Quiet fire bed, small action cues and in-game Macedonian callouts."""
from .art import ASSETS
from .cast import ROLES
import wave
import numpy as np
import pyray as rl


class Sounds:
    def __init__(self):
        self.clips = {}
        self.worker = self.voice = self.line = None

    def prepare(self, volume):
        if not volume or not rl.is_audio_device_ready():
            return
        sr = 22050
        rng = np.random.default_rng(242)
        t = np.arange(sr)/sr
        hiss = rng.standard_normal(sr)
        self.volume = volume
        self.clips["fire"]=rl.load_sound(str(ASSETS/"kjumbe.wav"))
        rl.set_sound_volume(self.clips["fire"],.35*volume)
        with wave.open(str(ASSETS/"peppers.wav")) as recording:
            frames=recording.getnframes()//6
            for i in range(6):
                pcm=recording.readframes(frames)
                self.clips[i]=rl.load_sound_from_wave(rl.Wave(frames,recording.getframerate(),16,1,rl.ffi.from_buffer(pcm)))
        for key,waveform in {
            "pop": .22*np.sin(2400*t+17000*t*t)*np.exp(-30*t),
            "bite": .26*hiss*np.exp(-14*t)*np.cos(45*t)**4,
            "turn": (.17*hiss+np.sin(1280*t)*.26)*np.exp(-22*t),
            "grind": (.28*np.sin(t*419)+.16*hiss)*np.exp(-16*t),
            "jar": (.34*np.sin(t*8120)+.17*np.sin(t*12380))*np.exp(-7*t),
            "pour": .2*np.sin(t*940+t*t*530)*np.sin(32*t)**2*np.exp(-4*t),
        }.items():
            pcm = np.asarray(np.clip(waveform,-1,1)*30000,dtype=np.int16)
            sound = rl.load_sound_from_wave(rl.Wave(sr,sr,16,1,rl.ffi.from_buffer(pcm)))
            if rl.is_sound_valid(sound):
                rl.set_sound_volume(sound,volume)
                self.clips[key] = sound

    def roast(self,index,heat):
        if index in self.clips:
            rl.set_sound_volume(self.clips[index],self.volume*(.25+.58*heat))
            self.play(index,.95+.08*heat)

    def play(self,key,pitch=1.):
        if key in self.clips:
            snd = self.clips[key]
            if key!="fire" or not rl.is_sound_playing(snd):
                rl.set_sound_pitch(snd,pitch)
                rl.play_sound(snd)

    def update(self,fire,line):
        if not self.clips:
            return
        if fire:
            self.play("fire")
        elif rl.is_sound_playing(self.clips["fire"]):
            rl.stop_sound(self.clips["fire"])
        if line and self.line!=line:
            from speech import SpeechWorker
            if self.worker is None:
                self.worker=SpeechWorker()
            self.line=line
            who,msg=line
            self.worker.flush()
            self.worker.request(line,msg,ROLES[who],prio=True)
        if self.worker:
            result=self.worker.poll()
            if result and result[0]==line:
                _,pcm,sr=result
                if self.voice is not None:
                    rl.stop_sound(self.voice)
                    rl.unload_sound(self.voice)
                self.voice=rl.load_sound_from_wave(rl.Wave(len(pcm),sr,16,1,rl.ffi.from_buffer(pcm)))
                rl.set_sound_volume(self.voice,self.volume*.73)
                rl.play_sound(self.voice)

    def close(self):
        if self.worker:
            self.worker.dead=True
            self.worker.go.set()
        if self.voice is not None:
            rl.stop_sound(self.voice)
            rl.unload_sound(self.voice)
        for snd in self.clips.values():
            rl.stop_sound(snd)
            rl.unload_sound(snd)
