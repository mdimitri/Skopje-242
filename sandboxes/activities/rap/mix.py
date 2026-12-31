"""One sample clock for the instrumental, vocal percussion and live platter."""
from queue import SimpleQueue

import numpy as np
import pyray as r
import sounddevice as sd
import speech
import hero_names
import vehicles
from battle import HERE


def speaker(key,name):
    base=hero_names.NAMES.get(key)
    if base is None:
        base=vehicles.PED_NAMES[vehicles.PED_IDS.index(key)]
    return base+'#'+name


def decode(path):
    wave=r.load_wave(str(path))
    samples=r.load_wave_samples(wave)
    data=np.frombuffer(r.ffi.buffer(samples,wave.frameCount*wave.channels*4),'f').copy()
    r.unload_wave_samples(samples)
    r.unload_wave(wave)
    return data


class Mix:
    def __init__(self):
        self.bpm=96
        self.style=0
        self.mute=self.pause=False
        self.gain=.6
        self.position=0.
        self.events=[]
        self.pending=SimpleQueue()
        self.vocals=True
        self.speech=speech.SpeechWorker()
        self.speech.set_speed(1.48)
        self.phrase=None
        self.vocal=None
        self.data={p.stem:decode(p) for p in HERE.glob('*.ogg')}
        try:
            self.stream=sd.OutputStream(samplerate=48000,channels=1,blocksize=512,callback=self.fill)
            self.stream.start()
        except (sd.PortAudioError,OSError) as exc:
            print(exc)
            self.stream=None

    def cue(self,name):
        if self.stream and not self.mute:
            audience=name in ("crowd","wow","woo")
            self.pending.put([self.data[name],0,.24 if audience else .57])

    def mic(self,text,who,seconds):
        phrase=(text,who)
        if not self.vocals or self.mute or not self.stream:
            phrase=None
        if self.phrase!=phrase:
            self.phrase=phrase
            self.vocal=None
            self.speech.flush()
            if phrase and text and text!='…':
                self.speech.request(phrase,text,who,prio=True)
        while clip:=self.speech.poll():
            key,pcm,sr=clip
            if key==self.phrase and seconds>.4:
                n=min(int(48000*seconds),round(len(pcm)*48000/sr))
                self.vocal=[np.interp(np.linspace(0,len(pcm)-1,n),np.arange(len(pcm)),pcm)/32768,0]

    def fill(self,out,count,timing,status):
        if self.pause:
            out.fill(0)
            return
        speed=self.bpm/96
        t=self.position+np.arange(count)*speed
        self.position+=count*speed
        track=('soul','trap','funk','jazz')[self.style]
        music=self.data[track]
        # Ride the actual record backwards and forwards on the last beat of a phrase.
        beat=t/30000
        u=np.maximum(0,beat%16-15)
        needle=t+np.sin(4*np.pi*u)*6800*np.sin(np.pi*u)
        gain=(.44,.22,.46,.74)[self.style]
        backing=music[needle.astype(int)%len(music)]*gain
        voice=self.data['mouth']
        mix=backing*(.5+.5*(beat%32<28))+voice[t.astype(int)%len(voice)]*.68
        vocal=self.vocal
        if vocal and vocal[1]<len(vocal[0]):
            data,offset=vocal
            chunk=data[offset:offset+count]
            mix[:len(chunk)]=mix[:len(chunk)]*.61+chunk*.8
            vocal[1]+=count
        while not self.pending.empty():
            self.events.append(self.pending.get())
        for event in self.events:
            data,offset,gain=event
            chunk=data[offset:offset+count]
            mix[:len(chunk)]+=chunk*gain
            event[1]+=count
        self.events=[e for e in self.events if e[1]<len(e[0])]
        out[:,0]=np.tanh(mix)*self.gain*(not self.mute)

    def close(self):
        self.speech.dead=True
        if self.speech.go.is_set():
            self.speech.flush()
        if self.stream:
            self.stream.close()
