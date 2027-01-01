"""One sample clock for the instrumental, vocal percussion and live platter."""
from concurrent.futures import ThreadPoolExecutor
from queue import SimpleQueue
import random

import numpy as np
import pyray as r
import sounddevice as sd
import speech
import hero_names
import vehicles
from sandboxes.activities.rap.battle import HERE
from sandboxes.activities.rap.pitbull import BARKS
from sandboxes.activities.rap.cadence import prepare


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
        self.grid=30000
        self.waiting=position

    @property
    def done(self):
        return self.index==len(self.lines)

    def fit(self,index,pcm,sr,bpm,who):
        kind=speech.voice_kind(who)
        self.lines[index]=prepare(pcm,sr,bpm,kind[2] if kind else None)

    def render(self,t,mix,step):
        start=0
        level=0.
        while start<len(t) and not self.done:
            data=self.lines[self.index]
            if data is None:
                # A missing clip can time out without throwing away later lines.
                if t[start]-self.waiting>24*30000:
                    self.index+=1
                    self.waiting=t[start]
                    continue
                break
            if self.offset==0:
                # First output sample on or after the boundary, even inside a block
                # where a previous line just ended (including a 2000-frame export).
                beat=(int((t[start]-step)//self.grid)+1)*self.grid
                start=max(start,int(np.searchsorted(t,beat)))
                if start==len(t):
                    break
            chunk=data[self.offset:self.offset+len(t)-start]
            part=mix[start:start+len(chunk)]
            # Glide into and out of the sidechain to avoid clicks at line seams.
            frames=np.arange(self.offset,self.offset+len(chunk))
            duck=np.minimum(1.,np.minimum(frames/384,(len(data)-frames)/1920))
            part[:]=part*(1-.60*duck)+chunk*.96
            self.offset+=len(chunk)
            start+=len(chunk)
            if len(chunk):
                level=max(level,float(np.mean(np.abs(chunk)))*11)
            if self.offset==len(data):
                self.index+=1
                self.waiting=t[start-1]
                self.offset=0
        return min(1.,level)


def track_name(style):
    return ('soul','trap','funk','jazz')[style] if style<4 else 'beat'+str(style-4)


class Mix:
    def __init__(self,street_style=None):
        self.bpm=96
        self.style=street_style or 0
        self.mute=self.pause=False
        self.gain=.6
        self.master=1. if street_style is None else 0.
        self.position=0.
        self.events=[]
        self.last_cue={}
        self.crowd_bar=-1
        self.dog=False
        self.quiet_until=0
        self.pending=SimpleQueue()
        self.vocals=True
        self.fitter=ThreadPoolExecutor(max_workers=1,thread_name_prefix='rap-cadence')
        self.speech=speech.SpeechWorker()
        self.speech.set_speed(1.0)
        self.phrase=None
        self.take=None
        self.level=0.
        self.data={p.stem:decode(p) for p in HERE.glob('*.ogg')
                   if street_style is None or p.stem==track_name(self.style)
                   or p.stem.startswith(('box','mouth','cut','crowd','woo','wow','bark'))}
        self.ui_sounds=dict(menu='tap',pick='pop',undo='drop',brake='stop',release='rise',
                            auto='flip',second='auto',hood='spray',mode='ping',rival='flick',select='switch',
                            page='shuffle',replay='rewind',go='bass',beat='chirp',help='can',
                            win='cash',miss='scuff',bump='clap',handoff='zip',start='smack')
        try:
            self.stream=sd.OutputStream(samplerate=48000,channels=1,blocksize=512,callback=self.fill)
            self.stream.start()
        except (sd.PortAudioError,OSError) as exc:
            print(exc)
            self.stream=None

    def ui(self,name):
        if self.stream and not self.mute:
            sound=self.data[self.ui_sounds[name]]
            self.pending.put([sound,0,.24 if name in ('pick','undo','menu','auto') else .36])

    def reaction(self,quality,speed=0,comeback=False):
        if not self.stream or self.mute:
            return
        self.quiet_until=self.position+4*30000
        if quality==2:
            names=['roar0','roar3','roar5'] if comeback or speed>.72 else ['roar1','roar2','roar4']
        elif quality==1:
            names=['laugh0','laugh1','groan2','groan3']
        elif quality<0:
            names=['groan0','groan1','boo1']
        else:
            names=['boo0','boo1','boo2']
        name=random.choice([s for s in names if s!=self.last_cue.get('reaction')])
        self.last_cue['reaction']=name
        self.pending.put([self.data[name],0,.39 if quality==1 else .62])
        if quality==2 and speed>.72:
            self.pending.put([self.data['chime'],0,.24])

    def cue(self,name):
        if self.stream and not self.mute:
            audience=name in ("crowd","wow","woo")
            choices=[name]+[name+str(i) for i in range(9)]
            sound=random.choice([s for s in choices if s!=self.last_cue.get(name)])
            self.last_cue[name]=sound
            self.pending.put([self.data[sound],0,.52 if audience else .57])

    @property
    def busy(self):
        return self.take is not None and self.stream and self.stream.active and not self.mute and self.vocals

    def mic(self,text,who):
        """Fit each bar outside the render and audio threads, including cached speech."""
        phrase=(text,who,self.bpm)
        if not (self.vocals and not self.mute and self.stream and self.master and text and text!='…'):
            phrase=None
        if self.phrase!=phrase:
            self.phrase=phrase
            self.take=None
            self.speech.flush()
            if phrase:
                lines=text.splitlines()
                self.take=Take(len(lines),self.position)
                for line in dict.fromkeys(lines):
                    # Same key as SpeechWorker.prefetch, even inside a four-line verse.
                    self.speech.request((line,who),line,who,prio=True)
        while clip:=self.speech.poll():
            (line,voice),pcm,sr=clip
            take=self.take
            if voice==who and take is not None:
                for i,expected in enumerate(text.splitlines()):
                    if line==expected:
                        self.fitter.submit(take.fit,i,pcm,sr,self.bpm,who)

    def fill(self,out,count,timing,status,*,demo=False):
        if self.pause:
            out.fill(0)
            return
        speed=self.bpm/96
        t=self.position+np.arange(count)*speed
        self.position+=count*speed
        style=self.style
        track=track_name(style)
        music=self.data[track]
        # Ride the actual record backwards and forwards on the last beat of a phrase.
        beat=t/30000
        u=np.maximum(0,beat%16-15)
        phrase=(beat//16).astype(int)
        cut=(phrase+style)%11
        needle=t+np.sin((2+cut%5)*np.pi*u)*(3900+cut*500)*np.sin(np.pi*u)
        gain=(.44,.22,.46,.74)[style] if style<4 else 1.
        backing=music[needle.astype(int)%len(music)]*gain
        if u.any():
            sample=self.data['cut'+str(cut[-1] if u[-1] else cut[0])]
            backing+=sample[(u*60000).astype(int)]*.31*np.sin(np.pi*u)
        bank=(style+int(phrase[0])//2)%11
        voice=self.data['box'+str(bank-1) if bank else 'mouth']
        mix=backing*(.5+.5*(beat%32<28))+voice[t.astype(int)%len(voice)]*.68
        if demo:
            # Compensate for vocal ducking without boosting crowd and UI sounds.
            mix*=2.5 if self.take and self.vocals else 1.5
        take=self.take
        if self.dog:
            # Render only the part of each bark inside this live or export block.
            for k in range(int(beat[0]),int(beat[-1])+1):
                voice_id=BARKS.get(k%32)
                if voice_id is None:
                    continue
                bark=self.data['bark'+str(voice_id)]
                offset=t-k*30000
                active=(offset>=0)&(offset<len(bark))
                mix[active]+=bark[offset[active].astype(int)]*(.16 if take else .36)
        level=0.
        if take and self.vocals and not self.mute:
            level=take.render(t,mix,speed)
            if take.done and self.take is take:
                self.take=None
        self.level=.6*self.level+.4*level
        bar=int(beat[-1]//8)
        if bar!=self.crowd_bar:
            self.crowd_bar=bar
            if bar and not take and self.position>self.quiet_until and random.random()<.30:
                self.cue(random.choice(('wow','woo','crowd')))
        while not self.pending.empty():
            self.events.append(self.pending.get())
        for event in self.events:
            data,offset,gain=event
            chunk=data[offset:offset+count]
            mix[:len(chunk)]+=chunk*gain*(.35 if take else 1.)
            event[1]+=count
        self.events=[e for e in self.events if e[1]<len(e[0])]
        out[:,0]=np.tanh(mix)*self.gain*self.master*(not self.mute)

    def close(self):
        self.fitter.shutdown(wait=False,cancel_futures=True)
        self.speech.dead=True
        if self.speech.go.is_set():
            self.speech.flush()
        if self.stream:
            self.stream.close()
