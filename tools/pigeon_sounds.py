"""Everything the pigeon is heard doing, synthesised into assets/pigeon/sounds: several takes of each sound, no two alike. Plays nothing.
python tools/pigeon_sounds.py [name ...]      wind.ogg needs ffmpeg"""
import math
import os
import subprocess
import sys
import wave

import numpy as np
from scipy.signal import butter, fftconvolve, sosfilt

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "pigeon", "sounds")
SR = 32000


class Take:
    """One take: a stretch of silence that parts are added to."""
    def __init__(self, seconds, seed):
        self.r, self.a = np.random.default_rng(seed), np.zeros(int(seconds*SR))

    def u(self, a, b):
        return float(self.r.uniform(a, b))

    def add(self, t, x, g=1.):
        i = max(0, int(t*SR))
        x = x[:max(0, len(self.a)-i)]
        self.a[i:i+len(x)] += x*g

    def drift(self, n, rate, depth):
        """A wandering line around 1, as in every living throat."""
        k = max(4, int(n/SR*rate)+3)
        return 1+depth*np.interp(np.linspace(0, k-1, n), np.arange(k), self.r.normal(0, 1, k))

    def hiss(self, dur, lo, hi, order=2):
        n = int(dur*SR)
        x = self.r.normal(0, 1, n+400)
        return sosfilt(butter(order, (lo, min(hi, SR*.48)), "band", fs=SR, output="sos"), x)[400:]

    def thud(self, dur, f0, f1, decay):
        t = np.arange(int(dur*SR))/SR
        f = f1+(f0-f1)*np.exp(-t*60)
        return np.sin(math.tau*np.cumsum(f)/SR)*np.exp(-t*decay)

    def ring(self, dur, modes):
        """A struck body: (frequency, loudness, decay)."""
        t = np.arange(int(dur*SR))/SR
        return sum(g*np.sin(math.tau*f*t+self.u(0, 6))*np.exp(-t*d) for f, g, d in modes)

    def voice(self, dur, pitch, loud, roll=0., depth=.0, breath=.05, rough=.0):
        """A dove's closed-bill hoot: one strong tone, faint overtones, air in the crop, and the rolling 'rr' of the syrinx.
        pitch and loud: (time 0..1, value) points."""
        n = int(dur*SR)
        u = np.linspace(0, 1, n)

        def line(points):
            x, y = zip(*points)
            v = np.interp(u, x, y)
            w = max(3, int(.018*SR))
            return np.convolve(np.pad(v, w, "edge"), np.hanning(2*w+1)/w, "same")[w:-w]
        f = line(pitch)*self.drift(n, 9, .006)*self.drift(n, 45, .003)
        a = np.maximum(line(loud), 0)*self.drift(n, 14, .06)
        if roll:
            beat = np.cumsum(roll*self.drift(n, 8, .05))/SR
            pulse = (.5+.5*np.cos(math.tau*beat))**1.7
            a = a*(1-depth+depth*pulse)
            f = f*(1+.045*depth*(pulse-.5))
        ph = math.tau*np.cumsum(f)/SR
        x = np.sin(ph)+.11*np.sin(2*ph+.6)+.045*np.sin(3*ph+1.1)+.012*np.sin(4*ph)
        if rough:
            x += rough*np.sin(ph*.5+.3)
        air = self.hiss(dur, 220, 900)[:n]
        x = np.tanh(1.25*x*a)/1.25+breath*air*a**.7
        edge = int(.012*SR)
        x[:edge] *= np.linspace(0, 1, edge)
        x[-edge:] *= np.linspace(1, 0, edge)
        return x

    def done(self, peak, room=.10):
        """A little of the street around it, no rumble, faded ends."""
        n = int(.22*SR)
        t = np.arange(n)/SR
        ir = self.r.normal(0, 1, n)*np.exp(-t*26)*(t > .006)
        ir = sosfilt(butter(1, 3800, fs=SR, output="sos"), ir)
        wet = fftconvolve(self.a, ir/np.sqrt((ir**2).sum()))
        x = np.concatenate((self.a, np.zeros(len(wet)-len(self.a))))+room*wet
        x = sosfilt(butter(2, 70, "high", fs=SR, output="sos"), x)
        keep = np.flatnonzero(np.abs(x) > np.abs(x).max()*.004)
        x = x[max(0, keep[0]-40):keep[-1]+1]
        e = min(len(x)//4, 400)
        x[-e:] *= np.linspace(1, 0, e)
        return x*peak/np.abs(x).max()


def feather(q, dur, body, air):
    """The rush of a wing: a soft push of low air and a brighter hiss that comes a moment later."""
    n = int(dur*SR)
    u = np.linspace(0, 1, n)
    push = (u/.28)*np.exp(1-u/.28)
    late = np.clip((u-.1)/.9, 0, 1)
    out = q.hiss(dur, 90, 420)[:n]*push**1.6*body
    out += q.hiss(dur, 500, 2300)[:n]*(late/.25*np.exp(1-late/.25))**1.4*air
    slots = np.zeros(n)                                          # single vanes that clap over each other
    for _ in range(q.r.integers(9, 18)):
        i = int(np.clip(q.r.normal(.42, .16), .05, .93)*n)
        m = min(n-i, int(q.u(.002, .006)*SR))
        slots[i:i+m] += q.hiss(.01, 2200, 7500)[:m]*np.hanning(m)*q.u(.2, .8)
    return out+slots*air*.8


def coo(q):
    p, s = q.u(.90, 1.10), q.u(.9, 1.12)
    f = 330*p
    a, b, c = .30*s*q.u(.8, 1.2), .82*s*q.u(.85, 1.2), .46*s*q.u(.7, 1.3)
    q.add(.02, q.voice(a, ((0, f*.88), (.5, f*1.02), (1, f*.97)), ((0, 0), (.35, .55), (.8, .5), (1, 0)), breath=.07))
    q.add(.02+a*.93, q.voice(b, ((0, f), (.3, f*q.u(1.16, 1.28)), (.7, f*1.12), (1, f*1.02)), ((0, 0), (.15, .8), (.6, 1), (1, .05)), q.u(20, 27), q.u(.55, .8), .06, .10))
    if q.u(0, 1) < .85:
        q.add(.05+a+b*.97, q.voice(c, ((0, f*1.10), (.3, f*1.06), (1, f*.80)), ((0, 0), (.2, .75), (.6, .5), (1, 0)), breath=.08))
    return q.done(.40)


def bowcoo(q):
    p, t = q.u(.92, 1.10), .02
    for i in range(int(q.r.integers(2, 4))):
        f, a, b, c = 300*p*q.u(.97, 1.03), q.u(.3, .42), q.u(.5, .72), q.u(.3, .42)
        q.add(t, q.voice(a, ((0, f*.85), (1, f*1.35)), ((0, 0), (.5, .8), (1, .5)), q.u(24, 30), .7, .06, .15))
        q.add(t+a*.94, q.voice(b, ((0, f*1.38), (.4, f*1.45), (1, f*1.12)), ((0, .4), (.3, 1), (.8, .8), (1, .1)), q.u(24, 31), .85, .06, .16))
        q.add(t+a+b*.95, q.voice(c, ((0, f*1.1), (1, f*.78)), ((0, .2), (.3, .6), (1, 0)), breath=.09))
        t += a+b+c+q.u(.08, .22)
    return q.done(.42)


def murmur(q):
    p, t = q.u(.86, 1.12), .02
    for _ in range(int(q.r.integers(1, 4))):
        d, f = q.u(.16, .42), 285*p*q.u(.94, 1.08)
        q.add(t, q.voice(d, ((0, f*.95), (.4, f*q.u(1.02, 1.14)), (1, f*.88)), ((0, 0), (.3, .8), (.7, .6), (1, 0)), q.u(17, 25), q.u(.3, .75), .09, .05), q.u(.6, 1))
        t += d+q.u(.03, .16)
    return q.done(.34)


def grunt(q):
    f, d = 250*q.u(.9, 1.15), q.u(.13, .24)
    q.add(.01, q.voice(d, ((0, f*.9), (.25, f*1.35), (1, f*.82)), ((0, 0), (.12, 1), (.5, .6), (1, 0)), q.u(38, 55), .6, .14, .22))
    return q.done(.55)


def alarm(q):
    f, d = 390*q.u(.92, 1.14), q.u(.09, .16)
    q.add(.0, q.voice(d, ((0, f*1.25), (.3, f*1.1), (1, f*.68)), ((0, .4), (.08, 1), (.5, .7), (1, 0)), q.u(60, 80), .45, .30, .3))
    q.add(.0, q.hiss(.05, 500, 2600)*np.exp(-np.arange(int(.05*SR))/SR*70), .10)
    return q.done(.66)


def flap(q):
    d = q.u(.11, .16)
    q.add(.0, feather(q, d, q.u(.8, 1.1), q.u(.22, .42)))
    q.add(.012, q.thud(.09, q.u(120, 160), q.u(58, 80), q.u(38, 55)), .30)
    if q.u(0, 1) < .6:                                           # the thin whistle of the outer primaries
        n = int(d*SR)
        f = q.u(1500, 2300)*np.linspace(1, q.u(1.05, 1.25), n)*q.drift(n, 60, .02)
        q.add(.01, np.sin(math.tau*np.cumsum(f)/SR)*np.hanning(n)*q.drift(n, 90, .4), .035)
    return q.done(.42, .07)


def clap(q):
    for t, g in ((0, 1), (q.u(.004, .011), q.u(.4, .8))):        # quill on quill over the back
        n = int(.05*SR)
        e = np.exp(-np.arange(n)/SR*q.u(130, 210))
        q.add(t, q.hiss(.05, 700, 6500)[:n]*e*.5+q.ring(.05, ((q.u(850, 1150), .5, 150), (q.u(1900, 2500), .35, 230), (q.u(3300, 4300), .2, 320))), g)
    q.add(.004, feather(q, .11, .6, .25), .5)
    return q.done(.6, .16)


def step(q):
    for i in range(int(q.r.integers(2, 5))):                     # toes and claws come down one after another
        t = i*q.u(.004, .013)
        q.add(t, q.ring(.02, ((q.u(2300, 3300), .5, 420), (q.u(4300, 6200), .35, 600), (q.u(7000, 9000), .15, 800))), q.u(.35, 1))
        q.add(t, q.hiss(.012, 2500, 8000)*np.exp(-np.arange(int(.012*SR))/SR*420), q.u(.08, .2))
    q.add(.002, q.thud(.04, 230, q.u(95, 130), 110), .28)
    return q.done(.27, .09)


def peck(q):
    t = 0
    for i in range(1 if q.u(0, 1) < .6 else 2):                  # horn on stone, now and then a double tap
        g = 1 if i == 0 else q.u(.35, .7)
        q.add(t, q.ring(.05, ((q.u(1300, 1750), .7, 170), (q.u(2700, 3500), .55, 260), (q.u(4800, 6100), .3, 380), (q.u(420, 560), .35, 120))), g)
        q.add(t, q.hiss(.008, 1800, 9000)*np.exp(-np.arange(int(.008*SR))/SR*650), .35*g)
        t += q.u(.07, .12)
    return q.done(.55, .12)


def grains(q, dur, count, lo, hi, width, shape=lambda u: np.sin(math.pi*u)):
    """Vanes sliding over vanes: a swarm of tiny brushes instead of one hiss."""
    for u in np.sort(q.r.uniform(0, 1, count)):
        w = q.u(*width)
        n = int(w*SR)
        f = q.u(lo, hi)
        q.add(u*dur, q.hiss(w, f*.7, f*1.4, 1)[:n]*np.hanning(n), q.u(.25, 1)*float(shape(u)))


def rustle(q):
    d = q.u(.22, .42)
    grains(q, d, int(d*150), 1400, 5200, (.006, .034))
    grains(q, d, int(d*28), 400, 1100, (.02, .05))
    return q.done(.22, .05)


def ruffle(q):
    d, rate = q.u(.55, .95), q.u(13, 18)                         # the whole coat shaken, about fifteen times a second
    for i in range(int(d*rate)):
        u = i/(d*rate)
        q.add(i/rate+q.u(0, .008), feather(q, q.u(.05, .075), .8, .42), math.sin(math.pi*(u*.85+.1))*q.u(.7, 1))
    grains(q, d+.12, 60, 1600, 5000, (.008, .03))
    return q.done(.36, .07)


def stretch(q):
    d = q.u(.75, 1.05)
    grains(q, d, 95, 900, 3600, (.015, .06), lambda u: u**.7*(1-u)**.5*2)
    grains(q, d, 26, 260, 700, (.04, .09), lambda u: u*(1-u)*3)
    return q.done(.17, .05)


def whoosh(q):
    d = q.u(.5, .8)
    n = int(d*SR)
    u = np.linspace(0, 1, n)
    for lo, hi, at, g in ((120, 500, .45, 1), (500, 1400, .5, .55), (1400, 3600, .52, .22)):
        q.add(0, q.hiss(d, lo, hi)[:n]*np.exp(-((u-at)/.19)**2)*q.drift(n, 25, .15), g)
    return q.done(.34, .08)


def touch(q):
    q.add(0, q.thud(.09, 210, q.u(75, 100), 55), .7)
    q.a[:] += step_parts(q, len(q.a))
    q.add(.03, feather(q, .13, .7, .3), .45)
    return q.done(.5, .08)


def step_parts(q, n):
    k = Take(n/SR, int(q.r.integers(1 << 30)))
    for t in (0, q.u(.018, .045)):
        for i in range(3):
            k.add(t+i*k.u(.004, .01), k.ring(.02, ((k.u(2200, 3300), .4, 420), (k.u(4300, 6200), .3, 600))), k.u(.3, .7))
    return k.a


def splat(q):
    q.add(0, q.thud(.07, 330, q.u(90, 130), 75), .6)
    n = int(.09*SR)
    q.add(0, q.hiss(.09, 300, 1900)[:n]*np.exp(-np.arange(n)/SR*q.u(45, 75)), .4)
    for _ in range(int(q.r.integers(2, 6))):
        f = q.u(700, 1600)
        q.add(q.u(.02, .10), q.thud(.03, f*1.7, f, 170), q.u(.05, .14))
    return q.done(.5, .08)


def squirt(q):
    d = q.u(.09, .16)
    n = int(d*SR)
    rasp = (.5+.5*np.sign(np.sin(math.tau*np.cumsum(q.u(45, 65)*q.drift(n, 30, .12))/SR)))
    q.add(0, q.hiss(d, 350, 1900)[:n]*np.hanning(n)*(.35+.65*rasp))
    return q.done(.17, .05)


def nibble(q):
    t = 0
    while t < 1.25:                                              # one feather after another drawn through the bill
        for i in range(int(q.r.integers(3, 8))):
            q.add(t, q.ring(.012, ((q.u(2600, 3600), .5, 500), (q.u(5000, 7000), .3, 700))), q.u(.2, .7))
            t += q.u(.035, .06)
        m = q.u(.09, .17)
        n = int(m*SR)
        q.add(t, q.hiss(m, 2600, 6500)[:n]*np.hanning(n), .13)
        t += m+q.u(.04, .12)
    return q.done(.19, .04)


def scratch(q):
    t, rate = 0, q.u(8, 10.5)
    for i in range(int(rate*1.4)):
        m = q.u(.035, .06)
        n = int(m*SR)
        e = np.hanning(n)
        q.add(t, q.hiss(m, 1300, 4600)[:n]*e, q.u(.6, 1))
        q.add(t+m*.4, q.thud(.02, 300, 160, 150), .12)
        t += 1/rate*q.u(.92, 1.08)
    return q.done(.17, .04)


def swallow(q):
    for t, a, b in ((0, 420, 170), (q.u(.09, .13), 300, 520)):
        q.add(t, q.thud(.09, a, b, 45), .6)
    q.add(.02, q.hiss(.06, 400, 1500)*np.hanning(int(.06*SR)), .08)
    return q.done(.32, .04)


def drink(q):
    t = 0
    for _ in range(int(q.r.integers(5, 8))):
        for _ in range(int(q.r.integers(1, 4))):
            f, d = q.u(480, 1100), q.u(.025, .05)
            n = int(d*SR)
            v = np.linspace(f, f*q.u(1.5, 2.1), n)
            q.add(t+q.u(0, .05), np.sin(math.tau*np.cumsum(v)/SR)*np.exp(-np.linspace(0, 5, n)), q.u(.3, 1))
        n = int(.09*SR)
        q.add(t, q.hiss(.09, 700, 2600)[:n]*np.hanning(n), .10)
        t += q.u(.2, .3)
    return q.done(.24, .06)


def yawn(q):
    d = q.u(.7, .95)
    n = int(d*SR)
    q.add(0, q.hiss(d, 500, 1500)[:n]*np.hanning(n)**1.5, .20)
    f = 330*q.u(.9, 1.1)
    q.add(d*.7, q.voice(.6, ((0, f*1.25), (.3, f*1.3), (1, f*.7)), ((0, 0), (.25, .5), (1, 0)), 21, .35, .25))
    return q.done(.33)


def crunch(q):
    for _ in range(int(q.r.integers(4, 8))):
        q.add(q.u(0, .09), q.ring(.02, ((q.u(1500, 2600), .5, 300), (q.u(3000, 5200), .5, 420)))+q.hiss(.02, 1500, 7000)*np.exp(-np.arange(int(.02*SR))/SR*260)*.3, q.u(.3, 1))
    return q.done(.3, .05)


# name: (takes, longest length in seconds)
SOUNDS = {coo: (8, 2.4), bowcoo: (6, 5.), murmur: (8, 1.9), grunt: (7, .4), alarm: (6, .3), flap: (8, .3), clap: (6, .2), step: (8, .12), peck: (8, .3),
          rustle: (6, .5), ruffle: (6, 1.2), stretch: (6, 1.2), whoosh: (6, .9), touch: (7, .3), splat: (7, .25), squirt: (6, .2), nibble: (6, 1.6),
          scratch: (6, 1.7), swallow: (6, .35), drink: (6, 2.3), yawn: (6, 1.6), crunch: (6, .2)}


def wind(seconds=12):
    """Air past the ears: brown and pink noise that swells slowly, no whistle; the ends run into each other."""
    r, n = np.random.default_rng(5), seconds*SR
    f = np.fft.rfftfreq(n, 1/SR)
    f[0] = 1

    def noise(shape):                                            # made from a spectrum, so it repeats without a seam
        x = np.fft.irfft(shape*np.exp(2j*math.pi*r.random(len(f))), n)
        return x/x.std()
    low = noise((f > 45)/f**1.1/(1+(f/420)**2))
    mid = noise((f > 200)/f**.7/(1+(f/1500)**4))
    t = np.arange(n)/n*math.tau
    swell = 1+.22*np.sin(3*t+1)+.16*np.sin(7*t+2)+.10*np.sin(13*t)
    x = low*swell+.30*mid*(1+.35*np.sin(5*t)+.2*np.sin(11*t+1))
    return x*.5/np.abs(x).max()


def write(path, x):
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1)*32767).astype("<i2").tobytes())


def main(names):
    for make, (takes, seconds) in SOUNDS.items():
        name = make.__name__
        if names and name not in names:
            continue
        for f in os.listdir(OUT):
            if f.endswith(".wav") and f[:-4].rstrip("0123456789") == name:
                os.remove(os.path.join(OUT, f))
        for i in range(takes):
            write(os.path.join(OUT, f"{name}{i or ''}.wav"), make(Take(seconds, [sum(name.encode()), i])))
    if not names or "wind" in names:
        path = os.path.join(OUT, "wind.wav")
        write(path, wind())
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", path, "-c:a", "libvorbis", "-q:a", "4", path[:-3]+"ogg"], check=True)
        os.remove(path)


if __name__ == "__main__":
    main(sys.argv[1:])
