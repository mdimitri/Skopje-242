// Every sound is synthesised with WebAudio, no files. RECIPES are one-shots, LOOPS run on, ACTS and thingSound() say what plays when.
// emit() is the only way out, so a game can replace it with its own audio.
(() => {
const { clamp, lerp, ss } = PigeonModel.util, R = Math.random, rr = (a, b) => a + (b - a) * R();
class Desk { // the few building blocks
  constructor(ctx, out) { this.c = ctx; this.out = out; const n = ctx.sampleRate * 2, b = this.buf = ctx.createBuffer(1, n, ctx.sampleRate), d = b.getChannelData(0); for (let i = 0; i < n; i++) d[i] = R() * 2 - 1; }
  env(t, dur, g, a) { const v = this.c.createGain(); v.gain.setValueAtTime(0, t); v.gain.linearRampToValueAtTime(g, t + Math.min(a, dur * .5)); v.gain.exponentialRampToValueAtTime(Math.max(g * .001, 1e-6), t + dur); return v; }
  filt(type, f, q, t, dur) { const x = this.c.createBiquadFilter(); x.type = type; x.Q.value = q; this.line(x.frequency, f, t, dur); return x; }
  line(p, f, t, dur) { f = [].concat(f); p.setValueAtTime(f[0], t); f.forEach((v, i) => i && p.linearRampToValueAtTime(v, t + dur * i / (f.length - 1))); }
  am(t, dur, rate, depth) { const g = this.c.createGain(), o = this.c.createOscillator(), k = this.c.createGain(); g.gain.value = 1 - depth / 2; o.frequency.value = rate; k.gain.value = depth / 2; o.connect(k).connect(g.gain); o.start(t); o.stop(t + dur); return g; }
  chain(...n) { n.filter(Boolean).reduce((a, b) => (a.connect(b), b)).connect(this.out); }
  // f: centre frequency or a path of them
  noise(t, dur, f, g, { q = 1, type = 'bandpass', a = .004, am } = {}) { const s = this.c.createBufferSource(); s.buffer = this.buf; s.loop = true; s.start(t, R() * 1.5); s.stop(t + dur + .02); this.chain(s, this.filt(type, f, q, t, dur), am && this.am(t, dur, ...am), this.env(t, dur, g, a)); }
  tone(t, dur, f, g, { type = 'sine', a = .012, am, vib, lp, bp, q = 1 } = {}) { const o = this.c.createOscillator(); o.type = type; this.line(o.frequency, f, t, dur); if (vib) { const l = this.c.createOscillator(), k = this.c.createGain(); l.frequency.value = vib[0]; k.gain.value = vib[1]; l.connect(k).connect(o.frequency); l.start(t); l.stop(t + dur); } o.start(t); o.stop(t + dur + .02); this.chain(o, lp && this.filt('lowpass', lp, .7, t, dur), bp && this.filt('bandpass', bp, q, t, dur), am && this.am(t, dur, ...am), this.env(t, dur, g, a)); }
}
// a throaty dove note: fundamental, soft overtones and breath
const oo = (d, t, dur, f, g, roll) => { f = [].concat(f); const am = roll && [roll, .75], a = dur * .3; d.tone(t, dur, f, g, { a, am }); d.tone(t, dur, f.map(x => x * 2), g * .16, { a, am }); d.tone(t, dur, f.map(x => x * 3), g * .05, { a, am }); d.noise(t, dur, f[0] * 1.6, g * .22, { q: 3, a, am }); };
const many = (n, span, f) => { for (let i = 0; i < n; i++) f(R() * span, i); };
const RECIPES = { // (desk, start time, gain, pitch)
  coo: (d, t, g, p) => { oo(d, t, .3, [300 * p, 345 * p], g * .5); oo(d, t + .3, .75, [340 * p, 415 * p, 360 * p], g * .7, 27); oo(d, t + 1.1, .55, [385 * p, 300 * p], g * .6); },
  bowcoo: (d, t, g, p) => { for (let i = 0; i < 2; i++) { const s = t + i * 1.55; oo(d, s, .55, [280 * p, 420 * p], g * .7, 24); oo(d, s + .55, .5, [430 * p, 330 * p, 380 * p], g * .75, 30); oo(d, s + 1.05, .35, [330 * p, 260 * p], g * .5); } },
  murmur: (d, t, g, p) => oo(d, t, .55, [290 * p, 320 * p, 270 * p], g * .35, 22), grunt: (d, t, g, p) => oo(d, t, .24, [240 * p, 330 * p, 230 * p], g * .7, 45), alarm: (d, t, g, p) => { oo(d, t, .2, [420 * p, 300 * p], g * .9, 60); d.noise(t, .08, 900, g * .25); },
  snore: (d, t, g, p) => { d.noise(t, 1.1, [260, 420], g * .22, { q: 4, a: .5, am: [19, .8] }); d.noise(t + 1.5, .9, [700, 380], g * .1, { q: 3, a: .3 }); }, yawn: (d, t, g, p) => { d.noise(t, .8, [500, 1100], g * .14, { q: 2, a: .4 }); oo(d, t + .7, .8, [420 * p, 460 * p, 250 * p], g * .4); }, sigh: (d, t, g) => d.noise(t, .7, [900, 400], g * .14, { q: 1.5, a: .15 }),
  step: (d, t, g) => { const p = rr(.85, 1.2); d.noise(t, .022, 3400 * p, g * .3, { q: 1.4, a: .001 }); d.noise(t + .012, .016, 5200 * p, g * .16, { q: 2, a: .001 }); d.tone(t, .045, [190 * p, 90], g * .22, { a: .002 }); },
  flap: (d, t, g, p) => { d.noise(t, .12, [1300 * p, 420 * p], g * .5, { q: .8, a: .018 }); d.noise(t + .02, .1, [260, 130], g * .6, { q: .9, a: .02 }); d.noise(t + .03, .07, 3600 * p, g * .08, { q: 7, a: .02 }); }, clap: (d, t, g) => { d.noise(t, .035, 1900, g * .9, { q: .7, a: .001 }); d.noise(t + .004, .07, 700, g * .5, { a: .001 }); },
  whoosh: (d, t, g) => d.noise(t, .75, [320, 1500, 380], g * .5, { q: 1.3, a: .3 }), touch: (d, t, g) => { d.tone(t, .09, [150, 60], g * .55, { a: .002 }); d.noise(t, .04, 2500, g * .35, { a: .001 }); d.noise(t + .05, .03, 3300, g * .22, { a: .001 }); d.noise(t, .2, [900, 300], g * .2); },
  rustle: (d, t, g) => many(7, .3, x => d.noise(t + x, rr(.03, .08), rr(2200, 5200), g * .12, { q: 1.2, a: .01 })), ruffle: (d, t, g) => { d.noise(t, .75, [900, 2300, 1100], g * .4, { q: .8, a: .1, am: [15, .85] }); d.noise(t, .7, 280, g * .3, { am: [15, .8], a: .1 }); }, quiver: (d, t, g) => d.noise(t, 1.3, [1400, 1900], g * .22, { q: 1, a: .2, am: [26, .9] }), stretch: (d, t, g) => { RECIPES.rustle(d, t, g); d.tone(t + .3, .8, [150, 210, 170], g * .06, { type: 'sawtooth', lp: 700, am: [31, .9], a: .3 }); d.noise(t + .2, .9, [1600, 2800], g * .09, { a: .4 }); },
  peck: (d, t, g) => { const p = rr(.9, 1.15); d.tone(t, .03, [1700 * p, 700], g * .5, { a: .001 }); d.noise(t, .018, 3800 * p, g * .4, { a: .001 }); }, beak: (d, t, g) => { d.tone(t, .02, [2300, 1500], g * .4, { a: .001 }); d.noise(t, .012, 5200, g * .3, { a: .001 }); }, wipe: (d, t, g) => { for (let i = 0; i < 4; i++) d.noise(t + i * .17, .12, i % 2 ? [1800, 3000] : [3000, 1800], g * .25, { q: 2, a: .04 }); },
  scratch: (d, t, g) => { for (let i = 0; i < 13; i++) d.noise(t + i * .115, .06, 2600 + 500 * (i % 2), g * .28, { q: 1.6, a: .008 }); }, nibble: (d, t, g) => { for (let i = 0; i < 10; i++) d.noise(t + i * .14 + rr(0, .03), .03, rr(3500, 5500), g * .16, { q: 2, a: .004 }); }, swallow: (d, t, g) => { d.tone(t, .13, [380, 160], g * .4, { a: .02 }); d.tone(t + .15, .1, [230, 420], g * .25, { a: .02 }); }, drink: (d, t, g) => { for (let i = 0; i < 6; i++) { d.tone(t + i * .33, .08, [420 + 30 * i, 760], g * .22, { a: .01 }); d.noise(t + i * .33, .05, 1800, g * .12); } },
  splash: (d, t, g) => { d.noise(t, .45, [1700, 700], g * .5, { q: .7, a: .01 }); many(9, .5, x => d.tone(t + x, .05, [rr(700, 1500), rr(1500, 2600)], g * .12)); }, drip: (d, t, g) => { const p = rr(.85, 1.25); d.tone(t, .09, [900 * p, 1900 * p], g * .35, { a: .003 }); d.tone(t + .1, .05, [1300 * p, 2300 * p], g * .12, { a: .003 }); }, pop: (d, t, g) => { d.tone(t, .05, [600, 1700], g * .4, { a: .002 }); d.noise(t + .03, .02, 5000, g * .2, { a: .001 }); },
  sneeze: (d, t, g, p) => { d.noise(t, .3, [900, 2200], g * .12, { a: .25 }); d.noise(t + .46, .14, [3800, 1500], g * .7, { q: .7, a: .004 }); d.tone(t + .46, .1, [900 * p, 500 * p], g * .25); }, pant: (d, t, g) => { for (let i = 0; i < 10; i++) d.noise(t + i * .2, .13, i % 2 ? 1300 : 1700, g * .16, { q: 2, a: .05 }); }, hiss: (d, t, g) => { d.noise(t, .7, [3000, 2200], g * .3, { a: .1 }); d.noise(t + .75, .03, 2100, g * .6, { a: .001 }); }, tick: (d, t, g) => d.noise(t, .012, 4200, g * .3, { a: .001 }), blip: (d, t, g) => d.tone(t, .06, [1900, 2500], g * .12), wobble: (d, t, g) => d.tone(t, 2, [520, 380, 560, 340], g * .18, { vib: [5, 45], a: .3 }), kiss: (d, t, g) => { d.noise(t, .12, [1500, 3200], g * .3, { q: 3, a: .08 }); d.tone(t + .11, .04, [900, 2100], g * .4, { a: .002 }); }, stomp: (d, t, g) => { d.tone(t, .1, [170, 70], g * .5, { a: .002 }); d.noise(t, .03, 1500, g * .3, { a: .001 }); }, thud: (d, t, g) => { d.tone(t, .22, [120, 45], g * .8, { a: .002 }); d.noise(t, .12, 500, g * .5, { a: .002 }); },
  oro: (d, t, g) => [[0, 294], [.2, 330], [.4, 370], [.7, 392], [.9, 370], [1.15, 330], [1.4, 294]].forEach(([x, f], i) => { d.tone(t + x, .19, f * 1.5, g * .13, { type: 'square', lp: 2100, vib: [6, 5] }); if (i % 2 === 0) d.tone(t + x, .1, [150, 65], g * .4, { a: .002 }); }), metal: (d, t, g) => [0, .14, .28].forEach(x => d.tone(t + x, .16, 92 + 20 * (x > .2), g * .3, { type: 'sawtooth', lp: 900, a: .004 })), fanfare: (d, t, g) => [392, 523, 659].forEach((f, i) => d.tone(t + i * .13, i === 2 ? .4 : .13, f, g * .15, { type: 'sawtooth', lp: 1800 })), tada: (d, t, g) => { for (const f of [523, 659, 784]) d.tone(t + .1, .6, f, g * .1, { type: 'triangle' }); d.noise(t, .3, 3000, g * .1); },
  splat: (d, t, g) => { d.noise(t, .09, [1300, 400], g * .6, { q: .9, a: .002 }); d.tone(t, .08, [260, 90], g * .5, { a: .002 }); }, squirt: (d, t, g) => { d.noise(t, .13, [600, 1500, 500], g * .4, { q: 3, a: .02, am: [48, .7] }); d.tone(t, .12, [170, 120], g * .25, { type: 'sawtooth', lp: 600, am: [40, .8] }); },
  // food and materials
  crunch: (d, t, g) => many(5, .09, x => d.noise(t + x, .025, rr(1800, 4200), g * .4, { a: .001 })), squish: (d, t, g) => { d.noise(t, .1, [500, 1500], g * .4, { q: 2.5, a: .02 }); d.tone(t + .03, .08, [300, 520], g * .22); }, slurp: (d, t, g) => { d.noise(t, .26, [500, 2600], g * .35, { q: 4, a: .12, am: [34, .6] }); d.tone(t + .24, .05, [500, 1100], g * .3); }, gulp: (d, t, g) => { d.noise(t, .05, 1700, g * .25); d.tone(t + .05, .11, [420, 170], g * .4, { a: .015 }); }, leafbite: (d, t, g) => { d.noise(t, .05, 5200, g * .3, { a: .002 }); d.noise(t + .06, .05, 3800, g * .25, { a: .002 }); },
  scatter: (d, t, g) => many(16, .4, x => { d.noise(t + x, .014, rr(3000, 7000), g * .28 * (1.1 - x * 2), { q: 3, a: .001 }); }), stone: (d, t, g) => { const p = rr(.85, 1.15); d.tone(t, .05, [780 * p, 420], g * .4, { a: .001 }); d.noise(t, .06, 1300 * p, g * .5, { q: 2, a: .001 }); d.tone(t, .1, 130, g * .3, { a: .001 }); }, wood: (d, t, g) => { const p = rr(.85, 1.2); d.tone(t, .07, [520 * p, 400 * p], g * .5, { a: .001 }); d.tone(t + .09, .05, 610 * p, g * .25, { a: .001 }); d.noise(t, .03, 1500, g * .3, { a: .001 }); }, ting: (d, t, g) => { const p = rr(.9, 1.2); [2100, 3370, 5290].forEach((f, i) => d.tone(t, .5 - .12 * i, f * p, g * .15 / (i + 1), { a: .001 })); }, clang: (d, t, g) => { [410, 655, 1130, 1790].forEach((f, i) => d.tone(t, .7 - .12 * i, f, g * .17, { a: .001 })); d.noise(t, .05, 2400, g * .3, { a: .001 }); }, bell: (d, t, g) => [0, .11, .22, .5, .61].forEach(x => [2350, 4730].forEach((f, i) => d.tone(t + x, .6, f, g * .13 / (i + 1), { a: .001 }))), glass: (d, t, g) => [2900, 4300, 6100].forEach((f, i) => d.tone(t + i * .012, .35, f, g * .14, { a: .001 })),
  paper: (d, t, g) => many(12, .45, x => d.noise(t + x, rr(.015, .05), rr(2500, 6500), g * .22, { a: .004 })), plastic: (d, t, g) => many(14, .4, x => d.noise(t + x, .012, rr(3500, 8000), g * .3, { q: 4, a: .001 })), card: (d, t, g) => { d.tone(t, .13, [190, 110], g * .5, { a: .002 }); d.noise(t, .1, 650, g * .4, { a: .002 }); }, plop: (d, t, g) => { d.tone(t, .1, [260, 110], g * .4, { a: .004 }); d.noise(t, .06, 700, g * .2); }, bounce: (d, t, g) => [0, .34, .58, .74, .84].forEach((x, i) => { d.tone(t + x, .1, [210, 120], g * .6 * .7 ** i, { a: .002 }); d.noise(t + x, .02, 1400, g * .2 * .7 ** i, { a: .001 }); }), crack: (d, t, g) => many(6, .3, x => { d.noise(t + x, .012, rr(2200, 4500), g * .6, { q: 2, a: .001 }); d.tone(t + x, .02, rr(900, 1700), g * .2, { a: .001 }); }), flutter: (d, t, g) => d.noise(t, .6, [1900, 900], g * .16, { a: .1, am: [11, .8] }), ice: (d, t, g) => { d.tone(t, .4, [1900, 700], g * .16, { a: .002 }); d.noise(t, .05, 5200, g * .3, { a: .001 }); }, cloth: (d, t, g) => d.noise(t, .3, [900, 1700], g * .22, { a: .1 }), squelch: (d, t, g) => d.noise(t, .3, [300, 900, 350], g * .25, { q: 5, a: .1, am: [22, .6] }), skitter: (d, t, g) => { for (let i = 0; i < 14; i++) d.noise(t + i * .032, .008, rr(4500, 7500), g * .13, { q: 3, a: .001 }); },
  // other animals
  chirp: (d, t, g) => { const n = 1 + Math.floor(R() * 3), p = rr(.92, 1.12); for (let i = 0; i < n; i++) { const s = t + i * .16; d.tone(s, .075, [3500 * p, 5300 * p, 3100 * p], g * .3, { a: .008 }); d.tone(s + .02, .04, 7000 * p, g * .04); } }, caw: (d, t, g) => { for (let i = 0; i < 3; i++) { const s = t + i * .52; d.tone(s, .36, [470, 540, 410], g * .3, { type: 'sawtooth', bp: 1350, q: 1.1, am: [68, .7], a: .03 }); d.noise(s, .34, 1500, g * .22, { q: 1.2, a: .03, am: [68, .6] }); } }, chatter: (d, t, g) => { for (let i = 0; i < 11; i++) d.noise(t + i * .072, .04, [2900, 2100], g * .55, { q: 2, a: .004 }); }, dovecoo: (d, t, g, p) => { oo(d, t, .3, [480, 520], g * .45); oo(d, t + .36, .75, [540, 590, 550], g * .65); oo(d, t + 1.25, .28, [510, 450], g * .45); }, scream: (d, t, g) => { d.tone(t, 1.3, [2300, 3150, 2900, 1900], g * .13, { type: 'sawtooth', bp: 2900, q: 2, vib: [27, 40], a: .06 }); d.noise(t, 1.2, [3100, 2100], g * .16, { q: 4, a: .08 }); }, squeak: (d, t, g) => { for (let i = 0; i < 1 + R() * 3; i++) d.tone(t + i * .11, .055, [4300, 6300, 5200], g * .2, { a: .006 }); },
  meow: (d, t, g) => { d.tone(t, .95, [430, 690, 640, 400], g * .5, { type: 'sawtooth', bp: [800, 1900, 1500, 700], q: 2.2, vib: [6, 9], a: .12 }); d.tone(t, .95, [430, 690, 640, 400], g * .2, { a: .12 }); }, peep: (d, t, g, p) => { d.tone(t, .13, [3100 * p, 4500 * p, 3700 * p], g * .22, { a: .02, vib: [34, 160] }); d.noise(t, .12, 4100 * p, g * .08, { q: 6, a: .02 }); }, wheeze: (d, t, g, p) => { d.tone(t, .3, [1500 * p, 2300 * p, 1900 * p], g * .16, { type: 'triangle', vib: [40, 190], a: .06 }); d.noise(t, .3, 2100 * p, g * .14, { q: 4, a: .06 }); }, cricket: (d, t, g) => { for (let k = 0; k < 3; k++) for (let i = 0; i < 4; i++) d.tone(t + k * .33 + i * .035, .025, 4650, g * .16, { a: .005 }); },
};
const LOUD = { snore: 5, sigh: 3, squelch: 5, rustle: 1.8, flutter: 2.4, pant: 2.5, nibble: 2, cloth: 2, ruffle: 1.6, quiver: 1.6, stretch: 1.6, wipe: 1.6, scream: 2, skitter: 2 };
const LOOPS = { // build(ctx, noise source, gain) wires a running sound; the desk fades it in and out
  wind: ['bandpass', 420, .7, 1.1, .23, .5], rain: ['highpass', 1900, .3, .45, 9, .2], snow: ['lowpass', 420, .5, .3, .15, .5], water: ['bandpass', 1500, .6, .5, 6, .45], city: ['lowpass', 190, .5, .6, .1, .4], buzz: [0, 210, 3, .11, 7, .5], whine: [0, 560, 6, .045, 3, .5], purr: ['lowpass', 260, 1, 1.1, 24, .95], tinny: [0, 0, 0, .12] };

const parse = s => { let every = 0; if (s[0] === '~') { const i = s.indexOf(' '); every = +s.slice(1, i); s = s.slice(i + 1); } return { every, ev: s.split(';').map(x => { const [t, n, g = 1] = x.trim().split(' '); return { t: +t, n, g: +g }; }) }; };
const ACTS = {}; for (const row of `stand|~8 5 murmur .5
strut|~2.8 .3 grunt .6
waddle|~3.2 .5 murmur .5
sneak|~4 1.5 tick .8
march|~1.6 0 stomp .4;.8 stomp .4
limp|~2.8 .4 grunt .4
moonwalk|~1.8 .2 wipe .5
hop|~.7 .18 rustle .4
hop-on-one-leg|~.6 .5 step 1
take-off|0 grunt .6;.2 clap .7;.33 clap .5
clap-flight|~.3 .02 clap .6
pull-out-of-a-dive|.4 whoosh 1
barrel-roll|.1 whoosh 1
back-tumble|.1 whoosh .8;.1 clap .5
double-tumble|.1 whoosh .8;.7 whoosh .8;.1 clap .5
flat-spin|.1 whoosh .8;.6 whoosh .7
corkscrew-dive|~.8 .1 whoosh .6
stall-and-recover|.2 whoosh .5;1 whoosh .9
flutter-jump|.02 grunt .4
one-big-flap|.05 rustle .7
shrug|.05 rustle .7
stretch-left-wing-and-leg|.1 stretch 1;1.8 rustle .6
stretch-right-wing-and-leg|.1 stretch 1;1.8 rustle .6
raise-both-wings|.05 rustle .8;1.6 rustle .6
show-off-wingspan|~4 0 stretch .8
half-open-wings|~3 0 rustle .7
droop-wings|~3 0 rustle .6;.5 sigh .8
quiver-wings|.05 quiver 1
wing-slap|.05 rustle .5;.33 clap 1;.36 alarm .6
ruffle-and-shake|.3 ruffle 1;1.35 rustle .6
puff-up|~4 .1 flutter 1;1.6 murmur .7
slim-down|~3 0 rustle .5;.4 tick .4
shiver|.1 quiver .7
wag-tail|.1 flutter .8
fan-tail|.1 rustle .9;1.4 rustle .5
pump-tail|.1 flutter .5
bob-head|.1 tick .4;.4 tick .4;.7 tick .4;.95 tick .4;1.2 tick .4
nod|.2 murmur .4
shake-head|.1 flutter 1
look-left|.05 tick .4
look-right|.05 tick .4
look-behind|.1 rustle .35
look-up|.1 murmur .35
look-down|.1 tick .4
tilt-head-left|.05 blip .8
tilt-head-right|.05 blip .8
scan-around|.05 tick .4;.7 tick .4;1.35 tick .4;2 tick .4;2.7 tick .4;3.35 tick .4
double-take|.05 tick .5;.58 alarm .5
one-eyed-stare|.1 blip .8;.6 murmur .5
stretch-neck|.1 stretch .5
pull-neck-in|.1 flutter .5;.5 sigh .6
blink|.05 tick .15
wink|.1 blip 1
sleepy-eyes|.6 sigh .9
open-beak|.1 beak .5;.8 beak .6
clap-beak|.13 beak 1;.27 beak 1;.41 beak 1;.55 beak 1;.69 beak 1
yawn|.1 yawn 1
pant|.2 pant 1
sneeze|.02 sneeze 1
stick-tongue-out|.15 squish .4
wipe-beak|.25 wipe 1
peck|.24 peck 1
peck-fast|.2 peck .8;.5 peck 1;.8 peck .9;1.1 peck 1;1.4 peck .9;1.7 peck 1;2 peck .8
search-for-crumbs|~1.24 .2 peck .5;.8 peck .5
toss-food|.24 peck .9;.6 flutter .8;1.05 plop .4
drink|.5 drink 1;2.6 swallow .5
swallow|.35 swallow 1
feed-a-chick|.4 swallow .7;.8 wheeze .7;1.2 swallow .7;1.6 wheeze .7
preen-chest|.4 nibble .8
preen-left-wing|.4 nibble .9;2.3 rustle .5
preen-right-wing|.4 nibble .9;2.3 rustle .5
preen-back|.4 nibble .9
oil-gland|.4 nibble .8;1.4 squish .3
scratch-head|.25 scratch 1
bathe|.2 splash 1;.8 splash .8;1.4 splash 1;2 splash .8;2.5 ruffle .5
sunbathe|~4 .3 sigh .8;2 murmur .5
coo|.05 coo 1
bow-and-coo|.05 bowcoo 1
courtship-spin|.05 bowcoo .9
tail-drag|~3.1 .1 bowcoo .6
kiss|.45 kiss 1;.95 kiss .8
beg|.2 wheeze 1;.55 wheeze 1;.9 wheeze 1;1.25 wheeze 1;1.55 wheeze .8
threaten|.05 alarm .9;.25 hiss 1;1.1 hiss .8
startle|.02 alarm 1;.05 clap .5
dance-the-oro|~1.6 0 oro 1
headbang|.1 metal 1;.55 metal 1;1 metal 1;1.45 metal 1;1.9 metal .8
salute|.05 rustle .5;.25 fanfare 1
take-a-bow|.1 rustle .5;.6 tada 1
sit|~5 .1 flutter .6;2.5 murmur .4
doze|~3.4 .3 snore 1
sleep-with-head-tucked|~3.4 .1 snore .8
stand-on-one-leg|~5 .2 rustle .3;2.4 murmur .4
brood-eggs|~4 .4 murmur .8;2.4 rustle .4
poop|.3 grunt .3;.55 squirt 1
play-dead|~6 0 thud .9;.2 alarm .4
dizzy|.1 wobble 1
wiggle-toes|.2 step .4;.4 step .4;.6 step .4;.8 step .4;1 step .4;1.2 step .4;1.4 step .4
grip|.2 scratch .15
kick|.1 rustle .4;.32 stomp .8;.32 whoosh .4`.split('\n')) { const i = row.indexOf('|'); ACTS[row.slice(0, i)] = parse(row.slice(i + 1)); }

// things: what is heard when one appears, while it is there, and when it is eaten
const PLACE = { grain: 'scatter', chunk: 'scatter', cluster: 'plop', flake: 'paper', bar: 'wood', box: 'card', disc: 'ting', ball: 'plop', leaf: 'leafbite', grass: 'rustle', splat: 'squish', dropping: 'splat', worm: 'squelch', bug: 'skitter', fly: 'skitter', snail: 'squelch', snailshell: 'stone', prints: 'squelch', nest: 'rustle', egg: 'plop', shell: 'crack', chick: 'peep', feather: 'flutter', down: 'flutter', bubble: 'pop', spray: 'splash', bowl: 'stone', tin: 'clang', cone: 'card', bench: 'wood', rail: 'clang', spikes: 'ting', bird: 'flap', mouse: 'squeak', cat: 'meow', shadow: 'scream' };
const EAT = { grain: 'crunch', chunk: 'crunch', cluster: 'squish', flake: 'crunch', bar: 'crunch', disc: 'gulp', ball: 'gulp', leaf: 'leafbite', worm: 'slurp', bug: 'crunch', box: 'crunch' };
const OLD = { crumbs: 'scatter', seeds: 'scatter', corn: 'scatter', burek: 'paper', gevrek: 'plop', puddle: 'splash', leaves: 'rustle', cup: 'card', eggs: 'rustle', wire: 'wobble', pedestal: 'stone', rain: 'splash', snow: 'cloth', wind: 'whoosh', flock: 'flap', twig: 'wood', letter: 'paper', sunglasses: 'plastic', cap: 'cloth', straw: 'cloth', crown: 'ting', headphones: 'plastic', chain: 'ting', bowtie: 'cloth', scarf: 'cloth', bag: 'cloth', ring: 'ting' };
const BY_NAME = [[/bell/i, 'bell'], [/glass|marble|pebble/i, 'glass'], [/coin|key$|caps|wire|foil/i, 'ting'], [/ticket|paper|newspaper/i, 'paper'], [/crisp|plastic|cable/i, 'plastic'], [/brick$|paving|pot$|gravel|bowl|bath/i, 'stone'], [/football/i, 'bounce'], [/ice patch|hail/i, 'ice'], [/ribbon|string|wool|cotton/i, 'cloth'], [/mud|ajvar|yog/i, 'squelch']];
const CALLS = { sparrow: ['chirp', .5, 1.6], crow: ['caw', 4, 9], magpie: ['chatter', 3, 7], rival: ['bowcoo', 4, 8], dove: ['dovecoo', 3, 6], squab: ['wheeze', .8, 2.2], hawk: ['scream', 5, 10] };
function thingSound(id, name, shape, args = '') {
  const o = { place: BY_NAME.find(([r]) => r.test(name))?.[1] || PLACE[shape] || OLD[id] || 'plop', eat: EAT[shape] || (['burek', 'gevrek', 'crumbs', 'seeds', 'corn'].includes(id) ? 'crunch' : 'gulp') };
  if (shape === 'bird') { o.call = CALLS[args.split(',')[1]]; o.place = o.call[0]; } else if (id === 'half-grown-squab') o.call = CALLS.squab, o.place = 'wheeze'; else if (shape === 'shadow') o.call = CALLS.hawk; else if (shape === 'mouse') o.call = ['squeak', 1.5, 4]; else if (/cricket|grasshopper/i.test(name)) o.call = ['cricket', 1.2, 2.5]; else if (shape === 'bug') o.call = ['skitter', 1.5, 4]; else if (shape === 'worm' && /worm|grub|maggot|caterp|slug/i.test(name) || shape === 'snail') o.call = ['squelch', 2, 5]; else if (/tap drip|puddle|bird bath|water bowl/i.test(name)) o.call = ['drip', .8, 2.4]; else if (shape === 'bubble') o.call = ['pop', .5, 1.8]; else if (id === 'flock') o.call = ['murmur', .8, 2.5]; else if (id === 'hail') o.call = ['ice', .3, .9]; else if (id === 'leaves' || /autumn/i.test(name)) o.call = ['rustle', 2, 5]; else if (shape === 'down' && !/smog/i.test(name)) o.call = ['flutter', 3, 7];
  o.loop = shape === 'fly' ? (/mosq/i.test(name) ? 'whine' : /moth|butterfly/i.test(name) ? null : 'buzz') : { rain: 'rain', snow: 'snow', wind: 'wind', headphones: 'tinny', smog: 'city', 'fountain-drops': 'water', 'cat-far-away': 'purr' }[id] || null; if (/moth|butterfly/i.test(name)) o.call = ['flutter', .8, 2]; return o;
}

class Sound {
  constructor() { this.on = true; this.volume = .7; this.ctx = null; this.loops = {}; this.last = {}; this.things = {}; this.up = {}; this.voice = 1; this.log = null; this.w = { hi: 0, lo: 0, dir: 0 }; this.v = 0; }
  start() { if (this.on && !this.ctx) this.open(new (window.AudioContext || window.webkitAudioContext)()); if (this.on) this.ctx?.resume?.(); }
  open(ctx) { this.ctx = ctx; const m = this.master = ctx.createGain(), k = ctx.createDynamicsCompressor(); m.gain.value = this.volume; k.threshold.value = -14; k.ratio.value = 5; m.connect(k).connect(ctx.destination); this.desk = new Desk(ctx, m); }
  set(on, volume = this.volume) { this.on = on; this.volume = volume; if (on) this.start(); if (this.ctx) { this.master.gain.setTargetAtTime(on ? volume : 0, this.ctx.currentTime, .03); if (!on) for (const k in this.loops) this.loop(k, 0); } }
  emit(name, g = 1, p = 1) { this.log?.push(name); if (!this.on || !this.ctx || this.ctx.state === 'suspended' || g < .02) return; const t = this.ctx.currentTime; if (t - (this.last[name] ?? -1) < .035) return; this.last[name] = t; RECIPES[name](this.desk, t + .005, g * (LOUD[name] || 1), p); }
  loop(key, level, type = key) { if (level > .01) this.log?.push('~' + type); let l = this.loops[key]; if (!this.ctx || !this.on && !l) return; const t = this.ctx.currentTime; if (!l) { if (level <= .01) return; l = this.loops[key] = this.wire(type); } l.g.gain.setTargetAtTime(this.on ? level * l.level : 0, t, .12); if (level <= .01) l.end ??= t; else delete l.end; return l; }
  sweep() { for (const k in this.loops) { const l = this.loops[k]; if (l.end != null && this.ctx.currentTime - l.end > 1) { l.n.forEach(x => x.stop()); l.g.disconnect(); delete this.loops[k]; } } }
  wire(type) { const c = this.ctx, [f, freq, q, level, rate, depth] = LOOPS[type], g = c.createGain(), n = []; g.gain.value = 0; g.connect(this.master); let src;
    if (type === 'tinny') { const b = c.createBuffer(1, c.sampleRate * 2, c.sampleRate), d = b.getChannelData(0), mel = [440, 466, 554, 466, 440, 392, 440, 440]; for (let i = 0; i < d.length; i++) { const t = i / c.sampleRate, s = Math.floor(t * 4) % 8, u = t * 4 % 1; d[i] = .35 * Math.sign(Math.sin(6.283 * mel[s] * t)) * Math.exp(-3 * u) + (R() * 2 - 1) * .6 * Math.exp(-40 * (t * 4 % .5)); } src = c.createBufferSource(); src.buffer = b; src.loop = true; const h = c.createBiquadFilter(); h.type = 'highpass'; h.frequency.value = 1500; src.connect(h).connect(g); src.start(); return { g, n: [src], level }; }
    const l = c.createOscillator(), k = c.createGain(), a = c.createGain(); a.gain.value = 1 - depth / 2; l.frequency.value = rate; k.gain.value = depth / 2; l.connect(k).connect(a.gain); l.start(); n.push(l); let x;
    if (f) { src = c.createBufferSource(); src.buffer = this.desk.buf; src.loop = true; x = c.createBiquadFilter(); x.type = f; x.frequency.value = freq; x.Q.value = q; src.connect(x).connect(a).connect(g); } else { src = c.createOscillator(); src.type = 'sawtooth'; src.frequency.value = freq; const v = c.createGain(); v.gain.value = freq * .06; l.connect(v).connect(src.frequency); x = c.createBiquadFilter(); x.type = 'lowpass'; x.frequency.value = freq * 6; src.connect(x).connect(a).connect(g); } src.start(); n.push(src); return { g, n, level, x }; }
  events(ev, a, b, p) { for (const e of ev) if (e.t >= a && e.t < b) this.emit(e.n, e.g, p); }
  add(id, prop) { const s = this.things[id] = { ...thingSound(...prop), next: rr(.4, 1.6) }; this.emit(s.place, .8, s.place === 'peep' ? 1 : this.voice); }
  remove(id) { const s = this.things[id]; if (!s) return; if (s.loop) this.loop('t:' + id, 0, s.loop); delete this.things[id]; this.emit('rustle', .3); }
  // once per frame. c = pose, act = Performer, speed in cm/s, near = how close the things are (0-1), props = live things
  frame(dt, c, act, { flying = false, speed = 0, near = 1, props = {}, base = true }) {
    const p = this.voice; this.sweep(); for (const o of act.over) { const e = ACTS[o.a.id]; if (e) this.events(e.ev, o.heard ?? 0, o.t, p); o.heard = o.t; }
    if (base) { const e = ACTS[act.base.id]; if (this.baseWas !== act.base) { this.baseWas = act.base; this.heard = 0; } if (e?.every) { const n = Math.floor(act.baseT / e.every); this.events(e.ev, this.heard - n * e.every, act.baseT - n * e.every, p); if (Math.floor(this.heard / e.every) < n) this.events(e.ev, this.heard - (n - 1) * e.every, 1e9, p); } this.heard = act.baseT; }
    // feet, wings and landings are heard from the motion itself
    const grounded = !flying && c.air < .3 && c.alt < 1; for (const T of ['L', 'R']) { const y = c['py' + T]; if (y > .3) this.up[T] = 1; else if (y < .12 && this.up[T]) { this.up[T] = 0; if (grounded) this.emit('step', .45 + .5 * clamp(Math.abs(speed) / 90)); } }
    const S = c.fL > c.fR ? 'L' : 'R', w = this.w, fl = c['fl' + S]; if (c['f' + S] < .3) { w.dir = 0; w.lo = w.hi = fl; } else if (w.dir >= 0) { if (fl > w.hi) w.hi = fl; else if (fl < w.hi - 4) { if (w.hi - w.lo > 20) this.emit('flap', clamp((w.hi - w.lo) / 75, .2, 1), lerp(1.15, .9, clamp((w.hi - w.lo) / 120))); w.dir = -1; w.lo = fl; } } else if (fl < w.lo) w.lo = fl; else if (fl > w.lo + 4) { w.dir = 1; w.hi = fl; }
    const high = flying || c.alt > 3; if (this.high && !high) this.emit('touch', .8); this.high = high;
    const air = flying || c.air > .5 ? clamp(Math.abs(speed) / 2600) : 0, L = this.loop('air', air > .02 ? .12 + .9 * air : 0, 'wind'); if (L?.x) L.x.frequency.setTargetAtTime(260 + 1300 * air, this.ctx.currentTime, .1);
    for (const id in this.things) { const s = this.things[id]; if (s.loop) this.loop('t:' + id, near * (id === 'cat-far-away' ? .5 : 1), s.loop); if (s.call && (s.next -= dt) < 0) { s.next = rr(s.call[1], s.call[2]); this.emit(s.call[0], .55 * near, s.call[0] === 'bowcoo' ? 1.2 : s.call[0] === 'wheeze' ? .9 : rr(.95, 1.05)); }
      for (const a of props[id]?.list || []) { if (a.open != null) { if (a.open > .5 && !a.heard) this.emit('peep', .6 * near, a.thin ? 1.2 : rr(.95, 1.08)); a.heard = a.open > .2; } if (a.mew != null) { if (a.mew > .2 && !a.heard) this.emit('meow', .7 * near); a.heard = a.mew > .2; } } }
  }
}
window.PigeonSounds = { Sound, Desk, RECIPES, LOUD, LOOPS, ACTS, thingSound };
})();
