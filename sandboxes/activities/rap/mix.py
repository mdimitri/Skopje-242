"""One sample clock for the instrumental, vocal percussion and live platter."""
from queue import SimpleQueue

import numpy as np
import pyray as r
import sounddevice as sd
import speech
import hero_names
import vehicles
from sandboxes.activities.rap.battle import HERE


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


class Take:
    """The callback owns the playhead. The speech worker supplies each line in order."""
    def __init__(self,count,position):
        self.lines=[None]*count
        self.index=0
        self.offset=0
        self.waiting=position

    @property
    def done(self):
        return self.index==len(self.lines)

    def render(self,t,mix):
        data=self.lines[self.index]
        if data is None:
            # Failed synthesis must not strand the battle.
            if t[0]-self.waiting>24*30000:
                self.index=len(self.lines)
            return 0.
        start=0
        if self.offset==0:
            # Include the first sample after a boundary between callbacks.
            step=t[1]-t[0]
            beat=(int((t[0]-step)//30000)+1)*30000
            start=int(np.searchsorted(t,beat))
            if start==len(t):
                return 0.
        chunk=data[self.offset:self.offset+len(t)-start]
        part=mix[start:start+len(chunk)]
        part[:]=part*.40+chunk*.96
        self.offset+=len(chunk)
        if self.offset>=len(data):
            self.index+=1
            self.waiting=t[-1]
            self.offset=0
        return min(1.,float(np.mean(np.abs(chunk)))*11)


class Mix:
    def __init__(self):
        self.bpm=96
        self.style=0
        self.mute=self.pause=False
        self.gain=.6
        self.master=1.
        self.position=0.
        self.events=[]
        self.pending=SimpleQueue()
        self.vocals=True
        self.speech=speech.SpeechWorker()
        self.speech.set_speed(1.0)
        self.phrase=None
        self.take=None
        self.level=0.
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

    @property
    def busy(self):
        return self.take is not None and self.stream and self.stream.active and not self.mute and self.vocals

    def mic(self,text,who):
        """Queue one uncompressed line per pickup. Never rush a late result."""
        phrase=(text,who)
        if not (self.vocals and not self.mute and self.stream and self.master and text and text!='…'):
            phrase=None
        if self.phrase!=phrase:
            self.phrase=phrase
            self.take=None
            self.speech.flush()
            if phrase:
                lines=text.splitlines()
                self.take=Take(len(lines),self.position)
                for i,line in enumerate(lines):
                    self.speech.request((phrase,i),line,who,prio=True)
        while clip:=self.speech.poll():
            (source,i),pcm,sr=clip
            if source==self.phrase and self.take is not None:
                # Trim leading silence so the voice itself lands on the beat.
                audible=np.flatnonzero(np.abs(pcm.astype(float))>240)
                if len(audible):
                    pcm=pcm[max(0,audible[0]-sr//200):audible[-1]+sr//25]
                sound=np.interp(np.arange(0,len(pcm),sr/48000),np.arange(len(pcm)),pcm)/32768
                self.take.lines[i]=sound.astype('f')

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
        take=self.take
        level=0.
        if take and self.vocals and not self.mute:
            level=take.render(t,mix)
            if take.done and self.take is take:
                self.take=None
        self.level=.6*self.level+.4*level
        while not self.pending.empty():
            self.events.append(self.pending.get())
        for event in self.events:
            data,offset,gain=event
            chunk=data[offset:offset+count]
            mix[:len(chunk)]+=chunk*gain
            event[1]+=count
        self.events=[e for e in self.events if e[1]<len(e[0])]
        out[:,0]=np.tanh(mix)*self.gain*self.master*(not self.mute)

    def close(self):
        self.speech.dead=True
        if self.speech.go.is_set():
            self.speech.flush()
        if self.stream:
            self.stream.close()
