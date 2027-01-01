"""Lay recorded speech against the rap clock before the audio callback sees it."""
import numpy as np


def trim(x,sr):
    """Preserve attacks and breaths. Shorten long silent SAPI punctuation gaps."""
    # Use short RMS windows rather than trimming at individual zero crossings.
    width=max(1,sr//500)
    energy=np.convolve(x*x,np.ones(width,'f')/width,'same')
    active=np.flatnonzero(energy>.008**2)
    if not len(active):
        return x
    start=max(0,active[0]-sr//500)
    stop=min(len(x),active[-1]+sr//30)
    pieces=[]
    for i in np.flatnonzero(np.diff(active)>sr*.14):
        left,right=active[i:i+2]
        pieces.append(x[start:left+sr//20])
        start=right-sr//20
    pieces.append(x[start:stop])
    x=np.concatenate(pieces)
    # Discard inaudible lead-in before choosing the musical anchors.
    first=np.flatnonzero(np.abs(x)>.006*max(.5,np.sqrt(np.mean(x*x))/.145))
    return x[max(0,first[0]-sr//500):] if len(first) else x


def accents(x,sr,bpm,hero=None):
    """Source and destination sample anchors. Preserve the release after the rhyme."""
    hop=sr//100
    beat=60*sr/bpm
    if len(x)<beat:
        return np.array([0,len(x)]),np.array([0,len(x)])
    # Smooth vowel energy over 50 ms so that a single plosive cannot set the tempo.
    frames=x[:len(x)//hop*hop].reshape(-1,hop)
    energy=np.convolve(np.mean(frames**2,axis=1),[1,2,3,2,1],'same')
    peaks=np.flatnonzero((energy[1:-1]>=energy[:-2])&(energy[1:-1]>energy[2:]))+1
    peaks=peaks[energy[peaks]>.055*energy.max()]
    if not len(peaks):
        return np.array([0,len(x)]),np.array([0,len(x)])
    # Prefer the last prominent vowel, not a trailing weak syllable or hiss.
    tail=peaks[peaks>=peaks[-1]-38]
    last=tail[np.argmax(energy[tail])]
    final=(last+.5)*hop
    if final<.65*beat:
        return np.array([0,len(x)]),np.array([0,len(x)])
    # These three street voices run at 1.18–1.22x in the shared voice profiles.
    fast=hero in ('fitka','navivac','srednoskolec')
    preferred=final*(1.14 if fast else 1.03)
    for division in (2,4,8):
        slot=beat/division
        goal=round(preferred/slot)*slot
        if (1.07 if fast else .94)<=goal/final<=(1.20 if fast else 1.14):
            break
    source,target=[0],[0]
    centers=(peaks+.5)*hop
    projected=centers*goal/final
    for tick in np.arange(beat,goal-.7*beat,beat):
        # Only pull a nearby accent onto a beat if both neighbouring phrases fit.
        distance=np.abs(projected-tick)
        ok=(distance<.115*beat)&((tick-target[-1])>=.87*(centers-source[-1]))
        ok&=(tick-target[-1])<=1.20*(centers-source[-1])
        ok&=(goal-tick)>=.87*(final-centers)
        ok&=(goal-tick)<=1.20*(final-centers)
        if ok.any():
            score=energy[peaks]*(1-distance/(.14*beat))
            source.append(centers[np.argmax(np.where(ok,score,-1))])
            target.append(tick)
    return np.array(source+[final,len(x)]),np.array(target+[goal,goal+len(x)-final])


def stretch(x,sr,source,target):
    """Pitch-preserving waveform similarity overlap-add on the worker thread."""
    if np.array_equal(source,target):
        return x
    hop=sr//40
    radius=sr//120
    size=round(target[-1])
    y=np.zeros(size+2*hop,'f')
    y[:2*hop]=x[:2*hop]
    fade=np.linspace(0,1,hop,dtype='f')
    offsets=np.arange(hop,size,hop)
    expected=np.interp(offsets+hop, target,source).round().astype(int)-hop
    padded=np.pad(x,(0,3*hop))
    for pos,src in zip(offsets,expected):
        a=max(0,src-radius)
        window=padded[a:src+radius+hop]
        # Align the carrier in the overlap, keeping consonants and pitch intact.
        corr=np.correlate(window,y[pos:pos+hop],'valid')
        power=np.cumsum(np.r_[0.,window**2])
        best=a+np.argmax(corr/np.sqrt(1e-6+power[hop:]-power[:-hop]))
        y[pos:pos+hop]+=fade*(padded[best:best+hop]-y[pos:pos+hop])
        y[pos+hop:pos+2*hop]=padded[best+hop:best+2*hop]
    return y[:size]


def prepare(pcm,sr,bpm,hero=None):
    """Return mono 48 kHz audio, independent of the original voice's sample rate."""
    x=trim(pcm.astype('f')/32768,sr)
    if not len(x):
        return np.zeros(1,'f')
    source,target=accents(x,sr,bpm,hero)
    x=stretch(x,sr,source,target)
    if hero=='bilder':
        # Leave space for the kick under this particularly bass-heavy MC.
        width=min(len(x),sr//450)
        x-=.55*np.convolve(x,np.ones(width,'f')/width,'same')
    # Match vocal levels before the mixer's soft limiter.
    rms=np.sqrt(np.mean(x*x))
    x=x*min(2.,.145/max(rms,.001))
    fade=min(len(x)//2,sr//1000)
    if fade:
        ramp=np.linspace(0,1,fade,dtype='f')
        x[:fade]*=ramp
        x[-fade:]*=ramp[::-1]
    return np.interp(np.arange(0,len(x),sr/48000),np.arange(len(x)),x).astype('f')
