// Every move the pigeon can do. base = replaces the current stance or gait, add = plays on top of it.
// fn(c, t, d): c = pose channels to fill, t = seconds since start, d = duration.
(() => {
const { clamp, lerp, ss, hash } = PigeonModel.util, TAU = Math.PI * 2, sin = Math.sin, cos = Math.cos, abs = Math.abs;
const win = (t, a, b, r = .15) => ss(a, a + r, t) * (1 - ss(b - r, b, t)); // smooth 0-1-0 window
const osc = (t, f, p = 0) => sin(TAU * (f * t + p)), hump = x => sin(Math.PI * clamp(x));
const both = (c, o) => { for (const k in o) { c[k + 'L'] = (c[k + 'L'] || 0) + o[k]; c[k + 'R'] = (c[k + 'R'] || 0) + o[k]; } };
const add = (c, o) => { for (const k in o) c[k] += o[k]; };

// ---- shared leg motion: u = progress through swing or stance
const swing = (u, reach, lift) => ({ // toes peel off, bunch while passing, open before touchdown
  px: lerp(-reach, reach, u < 1 ? ss(0, .92, u) : 1) , py: lift * sin(Math.PI * Math.min(1, u * 1.04) ** .85) ** 1.1,
  pp: -62 * (1 - ss(.0, .55, u)) - 26 * win(u, .05, .75, .3) + 16 * win(u, .6, 1, .18), te: 58 * (1 - ss(0, .22, u)) + 14 * win(u, .62, 1, .16), cu: .95 * win(u, .06, .74, .26), ts: win(u, .62, 1.3, .25) });
const stance = (u, reach) => { const k = ss(.62, 1, u); return { px: lerp(reach, -reach, u), py: .75 * k, pp: -62 * k, te: 58 * k, cu: 0, ts: 1 - k }; };
// Head-bob: the head stays put over the ground while the body passes under it, then snaps forward.
const THRUST = .36;
const bob = (u, step) => { const m = step * (1 - THRUST) / 2; return u < THRUST ? lerp(-m, m, ss(0, 1, u / THRUST)) : lerp(m, -m, (u - THRUST) / (1 - THRUST)); };
function walk(c, t, { T = .62, reach = 2.9, duty = .62, lift = 2.1, head = 1, crouch = .55, sway = 3, dir = 1, wide = 0 } = {}) {
  const p = t / T, step = 2 * reach / duty / 2; let i = 0;
  for (const S of ['L', 'R']) { let u = (p + (i++ ? .5 : 0)) % 1; if (dir < 0) u = 1 - u; const o = u < duty ? stance(u / duty, reach) : swing((u - duty) / (1 - duty), reach, lift);
    for (const k in o) c[k + S] += o[k]; c['pz' + S] += (S === 'R' ? 1 : -1) * (wide - .35); }
  let h = (p * 2 + 1 - duty) % 1; if (dir < 0) h = 1 - h;
  c.hx += head * bob(h, step); c.hy += head * -.25 * hump(h / THRUST); c.y += -crouch + .28 * cos(TAU * p * 2);
  c.roll += sway * sin(TAU * (p + .06)); c.yaw += sway * .8 * cos(TAU * p); c.z += -.35 * sin(TAU * (p + .06)); c.pitch += 1.2 * sin(TAU * p * 2); c.ty += -sway * cos(TAU * p); c.tp += 1.5 * sin(TAU * p * 2);
  c.vx += dir * 2 * reach / (duty * T);
}
// Wingbeat: strong downstroke with spread primaries, folded-wrist upstroke. amp in degrees.
function flap(c, t, { f = 5, amp = 48, mid = 6, spread = 1, fold = .55, sweep = 14, body = .5, side = 'LR' } = {}) {
  const p = (t * f) % 1, down = p < .54, u = down ? p / .54 : (p - .54) / .46, a = down ? cos(Math.PI * u) : -cos(Math.PI * u), up = down ? 0 : hump(u), dn = down ? hump(u) : 0;
  for (const S of side) add(c, { ['f' + S]: spread, ['fl' + S]: mid + amp * a, ['wr' + S]: fold * up ** .8, ['be' + S]: amp * (.42 * dn - .55 * up), ['sw' + S]: sweep * (down ? lerp(-.5, 1, u) : lerp(1, -.5, u)), ['tw' + S]: -14 * dn + 20 * up });
  c.y += body * (down ? -cos(Math.PI * u) : cos(Math.PI * u)); return a;
}
const fly = (c, tuck = 1) => { add(c, { air: 1, alt: 34, tp: 12, hx: 1.2, hy: -2.8, pitch: -8, st: -.2 }); both(c, { tu: tuck }); };
const sacc = p => { const u = p % 1; return u < .3 ? lerp(-1, 1, ss(0, .3, u)) : lerp(1, -1, (u - .3) / .7); }; // eyes hold still while the body turns, then flick ahead
const crouch = (c, k) => { c.y -= 3.2 * k; c.pitch -= 8 * k; };
const peck = (c, k, side = 0) => add(c, { pitch: -28 * k, hx: -.6 * k, hy: -11.2 * k, hz: side * k, hpitch: -72 * k, y: -.9 * k, tp: -14 * k });
const preen = (c, k, s, o = {}) => { const p = { hx: -7, hy: -8.2, hz: 7.2, yaw: 150, pitch: -38, roll: 0, ...o }; add(c, { hx: p.hx * k, hy: p.hy * k, hz: p.hz * s * k, hyaw: -p.yaw * s * k, hpitch: p.pitch * k, hroll: p.roll * s * k, puff: .35 * k }); };
const nibble = (c, t, k) => { c.jaw += .35 * k * Math.max(0, osc(t, 7)); c.hx += .25 * k * osc(t, 3.5); c.hy += .3 * k * osc(t, 3.5, .25); both(c, { bl: .2 * k }); };
const sit = (c, k = 1) => { c.y -= 5.0 * k; c.puff += .3 * k; both(c, { ts: k, cu: .15 * k }); };

const L = [], group = (g, rows) => rows.forEach(([name, kind, dur, fn]) => L.push({ id: name.toLowerCase().replace(/[^a-z0-9]+/g, '-'), name, group: g, kind, dur, fn }));

group('Walking', [
  ['Stand', 'base', 4, (c, t) => {}],
  ['Walk', 'base', .62, (c, t) => walk(c, t)],
  ['Stroll', 'base', .9, (c, t) => walk(c, t, { T: .9, reach: 2.3, lift: 1.7 })],
  ['Strut', 'base', .7, (c, t) => { walk(c, t, { T: .7, reach: 2.8, lift: 3, sway: 5 }); add(c, { pitch: 9, crop: .45, tp: 10, fan: .15 }); }],
  ['Run', 'base', .34, (c, t) => { walk(c, t, { T: .34, reach: 3.6, duty: .44, lift: 2.6, head: .15, sway: 2, crouch: .9 }); add(c, { pitch: -9, hx: 1.5, hy: -1 }); both(c, { f: .04 }); }],
  ['Waddle', 'base', .8, (c, t) => { walk(c, t, { T: .8, reach: 1.9, sway: 11, wide: .5 }); c.puff += .5; }],
  ['Sneak', 'base', 1.4, (c, t) => { walk(c, t, { T: 1.4, reach: 2.8, lift: 3.4, sway: 1.5, crouch: 2.6 }); add(c, { pitch: -14, hx: 3, hy: -3.5 }); }],
  ['March', 'base', .8, (c, t) => { walk(c, t, { T: .8, reach: 2.6, lift: 4.6, sway: 1, head: .5 }); add(c, { pitch: 8, hy: 1 }); }],
  ['Walk backwards', 'base', .8, (c, t) => walk(c, t, { T: .8, reach: 2.0, dir: -1 })],
  ['Moonwalk', 'base', .9, (c, t) => { walk(c, t, { T: .9, reach: 2.8, lift: .5, sway: 1 }); c.vx *= -1; }],
  ['Limp', 'base', .95, (c, t) => { walk(c, t, { T: .95, reach: 2.2, sway: 2 }); const u = (t / .95) % 1, k = win(u, .45, 1.02, .15); add(c, { roll: 9 * k, y: -.9 * k, hy: -1 * k }); }],
  ['Side-step', 'base', .8, (c, t) => { const p = t / .8 % 1, lr = (S, q) => { const u = (p + q) % 1; c['pz' + S] += u < .6 ? lerp(-1.1, 1.1, u / .6) * -1 : lerp(-1.1, 1.1, (u - .6) / .4); c['py' + S] += u < .6 ? 0 : 1.5 * hump((u - .6) / .4); c['cu' + S] += u < .6 ? 0 : .7 * hump((u - .6) / .4); }; lr('L', 0); lr('R', .5); c.roll += 3 * osc(t, 1.25); }],
  ['Turn left', 'base', .7, (c, t) => { walk(c, t, { T: .7, reach: .5, lift: 1.7, head: 0 }); c.vx = 0; c.vyaw += 95; c.hyaw += 20 * sacc(t / .35); }],
  ['Turn right', 'base', .7, (c, t) => { walk(c, t, { T: .7, reach: .5, lift: 1.7, head: 0 }); c.vx = 0; c.vyaw -= 95; c.hyaw -= 20 * sacc(t / .35); }],
  ['Walk in circles', 'base', .62, (c, t) => { walk(c, t); c.vyaw += 60; c.roll -= 4; c.hyaw += 14; }],
  ['Hop', 'base', .7, (c, t) => { const u = t / .7 % 1, h = hump((u - .25) / .5); crouch(c, win(u, 0, .28, .13) + win(u, .74, 1.0, .12)); c.alt += 5 * h; both(c, { cu: .6 * h, te: 30 * win(u, .2, .4, .08), f: .12 * h }); c.vx += 26 * (h > 0 ? 1 : 0); }],
  ['Hop on one leg', 'base', .6, (c, t) => { const u = t / .6 % 1, h = hump((u - .25) / .55); add(c, { alt: 2.6 * h, y: -.9 * (1 - h), z: 1.5, roll: 5, pyL: 5, pxL: -.6, cuL: 1, fL: .1 * h, fR: .1 * h }); }],
]);

group('Flying', [
  ['Take off', 'add', 1.9, (c, t) => { crouch(c, win(t, 0, .26, .12)); const k = ss(.2, .34, t) * (1 - ss(1.55, 1.9, t)), h = ss(.22, 1.1, t) * (1 - ss(1.3, 1.9, t)); add(c, { alt: 34 * h, air: k, pitch: 34 * k * (1 - .4 * h), fan: .8 * k, tp: -12 * k, st: .2 * k }); both(c, { te: 45 * win(t, .16, .34, .08), tu: .75 * ss(.4, .9, t) * (1 - ss(1.3, 1.7, t)) }); const w = {}; Object.assign(w, PigeonRig.zero()); flap(w, Math.max(0, t - .2), { f: 7.5, amp: 66, mid: 14 }); for (const q in w) c[q] += w[q] * k; }],
  ['Cruise', 'base', .4, (c, t) => { fly(c); flap(c, t, { f: 5, amp: 42 }); c.vx += 900; }],
  ['Fast flight', 'base', .28, (c, t) => { fly(c); flap(c, t, { f: 7.14, amp: 38, sweep: 22, fold: .7 }); add(c, { pitch: -4, vx: 1700 }); both(c, { wr: .2 }); }],
  ['Climb', 'base', .32, (c, t) => { fly(c); flap(c, t, { f: 6.25, amp: 58, mid: 10 }); add(c, { pitch: 30, vx: 600, fan: .3, alt: 6 }); }],
  ['Hover', 'base', .25, (c, t) => { fly(c, .25); flap(c, t, { f: 8, amp: 60, sweep: 34, mid: 8, body: .8 }); add(c, { pitch: 48, fan: .9, tp: 10, st: .25 }); both(c, { px: 1.5, cu: .4 }); }],
  ['Coast', 'base', 4, (c, t) => { fly(c); both(c, { f: 1, fl: 8 + 1.5 * osc(t, .5), be: 5, wr: .1 }); add(c, { roll: 2.5 * osc(t, .25), vx: 1000, fan: .1 }); }],
  ['Soar', 'base', 6, (c, t) => { fly(c); both(c, { f: 1, fl: 11 + 2 * osc(t, .5), be: 11 }); add(c, { roll: 24, vyaw: -34, vx: 700, fan: .85, pitch: 5, alt: 10 + 5 * osc(t, 1 / 6), hyaw: -14 }); }],
  ['V-glide', 'base', 3, (c, t) => { fly(c); both(c, { f: 1, fl: 38 + osc(t, 1), be: 4 }); c.vx += 800; }],
  ['Bank left', 'base', 3, (c, t) => { fly(c); both(c, { f: 1, fl: 7, be: 6 }); add(c, { roll: -48, vyaw: 70, vx: 1000, fan: .4, ty: 12, hroll: 6, hyaw: 18 }); }],
  ['Bank right', 'base', 3, (c, t) => { fly(c); both(c, { f: 1, fl: 7, be: 6 }); add(c, { roll: 48, vyaw: -70, vx: 1000, fan: .4, ty: -12, hroll: -6, hyaw: -18 }); }],
  ['Dive', 'base', 2, (c, t) => { fly(c); both(c, { f: .5, wr: .85, fl: 4 + 1.2 * osc(t, 6), sw: -18 }); add(c, { pitch: -52, vx: 2600, hpitch: -8, alt: 12, st: -.45 }); }],
  ['Pull out of a dive', 'add', 1.6, (c, t) => { const a = win(t, 0, .8, .25), b = win(t, .6, 1.6, .3); add(c, { pitch: -45 * a + 28 * b, alt: 34 * win(t, 0, 1.6, .3) + 10 * a - 6 * b, fan: b, air: Math.max(a, b) }); both(c, { fl: 24 * b, be: 16 * b }); }],
  ['Barrel roll', 'add', 1, (c, t) => { const u = ss(.05, .95, t); add(c, { roll: 360 * u, st: -.75 * win(t, 0, 1, .02), alt: 22 * hump(t), air: win(t, 0, 1, .12) }); both(c, { f: win(t, 0, 1, .2) * .75, wr: .4 * hump(t), tu: hump(t) }); }],
  ['Back tumble', 'add', .95, (c, t) => { const u = ss(.05, .9, t / .95); add(c, { pitch: 360 * u, st: -.75 * win(t, 0, .95, .02), alt: 26 * hump(t / .95), fan: hump(t / .95), air: win(t, 0, .95, .12), hy: -2 * hump(t / .95) }); both(c, { f: hump(t / .95), fl: 55 * hump(t / .95), tu: hump(t / .95) }); }],
  ['Double tumble', 'add', 1.5, (c, t) => { const h = hump(t / 1.5); add(c, { pitch: 720 * ss(.06, .94, t / 1.5), st: -.75 * win(t, 0, 1.5, .02), alt: 40 * h, air: win(t, 0, 1.5, .12), fan: h }); both(c, { f: h, fl: 55 * h, tu: h }); }],
  ['Flat spin', 'add', 1.4, (c, t) => { const h = hump(t / 1.4); add(c, { ryaw: 720 * ss(.02, .98, t / 1.4), alt: 24 * h, air: win(t, 0, 1.4, .15), fan: h, roll: 10 * h }); both(c, { f: h, fl: 12 * h, tu: h }); }],
  ['Corkscrew dive', 'base', .8, (c, t) => { fly(c); both(c, { f: .55, wr: .8 }); add(c, { pitch: -48, roll: 360 * (t / .8 % 1), st: -.55, vx: 2200, alt: 14 }); }],
  ['Stall and recover', 'add', 2, (c, t) => { const a = win(t, 0, 1, .4), b = win(t, .85, 1.7, .3); add(c, { pitch: 50 * a - 42 * b, alt: 32 * win(t, 0, 2, .3) + 12 * a - 10 * b, fan: a, air: win(t, 0, 2, .2) }); both(c, { fl: 28 * a, f: win(t, 0, 2, .25), tu: win(t, 0, 2, .25) }); }],
  ['Clap flight', 'base', .3, (c, t) => { fly(c); flap(c, t, { f: 3.333, amp: 78, mid: 6, fold: .3 }); add(c, { pitch: 14, vx: 600, crop: .3, fan: .5 }); }],
  ['Bounding flight', 'base', 1.6, (c, t) => { fly(c); const u = t % 1.6, k = 1 - win(u, .8, 1.6, .15), w = PigeonRig.zero(); flap(w, t, { f: 5 }); for (const q in w) c[q] += w[q] * k; both(c, { f: .12 * (1 - k) }); add(c, { alt: 7 * osc(u, 1 / 1.6, -.1), pitch: 8 * osc(u, 1 / 1.6, .1), vx: 1100 }); }],
  ['Fly into the wind', 'base', 1, (c, t) => { fly(c, .8); flap(c, t, { f: 6, amp: 40 }); add(c, { x: 1.2 * osc(t, 1), roll: 6 * osc(t, 2) + 3 * osc(t, 3), vx: 120, fan: .4, pitch: 10 }); }],
  ['Land', 'add', 1.7, (c, t) => { const h = 1 - ss(0, 1.05, t), k = 1 - ss(1.05, 1.35, t), s = ss(0, .12, t); add(c, { alt: 30 * h * s, air: ss(0, .1, t) * (1 - ss(.85, 1.05, t)), pitch: 48 * s * (1 - ss(.75, 1.15, t)), fan: s * k, tp: 8 * s * k, y: -3 * win(t, 1, 1.5, .16) }); const w = PigeonRig.zero(); flap(w, t, { f: 7, amp: 56, sweep: 36, mid: 14 }); for (const q in w) c[q] += w[q] * s * k; both(c, { px: 3.4 * win(t, .1, 1.08, .3), pp: 34 * win(t, .1, 1.08, .3), te: 20 * win(t, .1, 1.08, .3), ts: 1.4 * win(t, .1, 1.3, .3) }); }],
  ['Flutter jump', 'add', .9, (c, t) => { const h = hump((t - .1) / .7), w = PigeonRig.zero(); crouch(c, win(t, 0, .2, .09) + .6 * win(t, .75, .9, .07)); flap(w, t, { f: 8, amp: 55, mid: 12 }); for (const q in w) c[q] += w[q] * win(t, .06, .85, .1); add(c, { alt: 14 * h, air: ss(0, .3, h), pitch: 16 * h }); both(c, { cu: .5 * h }); }],
]);

group('Wings and body', [
  ['Flap wings', 'add', 1.5, (c, t, d) => { const w = PigeonRig.zero(), k = win(t, 0, d, .18); flap(w, t, { f: 4.667, amp: 50, mid: 14 }); for (const q in w) c[q] += w[q] * k; add(c, { pitch: 16 * k, fan: .35 * k }); }],
  ['One big flap', 'add', .9, (c, t) => { const k = win(t, 0, .9, .2); both(c, { f: k, fl: k * 62 * cos(TAU * clamp((t - .2) / .5) * .5) }); c.pitch += 12 * k; }],
  ['Shrug', 'add', .7, (c, t) => { const k = hump(t / .7); both(c, { f: .16 * k, fl: 10 * k }); add(c, { hy: -1.6 * k, hroll: 8 * k }); }],
  ['Stretch left wing and leg', 'add', 2.4, (c, t) => { const k = win(t, 0, 2.4, .6); add(c, { fL: k, flL: -34 * k, swL: -28 * k, pxL: -6 * k, pyL: 2.2 * k, ppL: -70 * k, cuL: .5 * k, roll: 7 * k, z: 1.4 * k, fan: .45 * k, hx: 1.5 * k }); }],
  ['Stretch right wing and leg', 'add', 2.4, (c, t) => { const k = win(t, 0, 2.4, .6); add(c, { fR: k, flR: -34 * k, swR: -28 * k, pxR: -6 * k, pyR: 2.2 * k, ppR: -70 * k, cuR: .5 * k, roll: -7 * k, z: -1.4 * k, fan: .45 * k, hx: 1.5 * k }); }],
  ['Raise both wings', 'add', 2, (c, t) => { const k = win(t, 0, 2, .5); both(c, { f: .8 * k, fl: 70 * k, wr: .3 * k }); add(c, { pitch: -16 * k, hx: 2 * k, hy: -2 * k }); }],
  ['Show off wingspan', 'base', 4, (c, t) => { both(c, { f: 1, fl: 6 + 2 * osc(t, .5), be: 4 }); add(c, { fan: .8, pitch: -6 }); }],
  ['Half-open wings', 'base', 3, (c, t) => { both(c, { f: .42, fl: 4 }); c.pitch -= 6; }],
  ['Droop wings', 'base', 3, (c, t) => { both(c, { f: .2, fl: -26 }); }],
  ['Quiver wings', 'add', 1.6, (c, t) => { const k = win(t, 0, 1.6, .2); add(c, { fL: k * (.24 + .05 * osc(t, 13)), fR: k * (.24 + .05 * osc(t, 13, .4)), flL: k * 7 * osc(t, 13), flR: k * 7 * osc(t, 13, .4), y: -1.2 * k }); }],
  ['Wing slap', 'add', .8, (c, t) => { const k = win(t, 0, .8, .12); add(c, { fR: .9 * k, flR: k * lerp(65, -30, ss(.3, .42, t)), swR: k * lerp(-20, 50, ss(.3, .42, t)), roll: -8 * k, yaw: 14 * k }); }],
  ['Ruffle and shake', 'add', 1.7, (c, t) => { const k = win(t, 0, 1.7, .3), s = win(t, .35, 1.4, .2); add(c, { ruff: .8 * k, puff: 1 * k, roll: 9 * s * osc(t, 7), hroll: 16 * s * osc(t, 7, .2), ty: 14 * s * osc(t, 7, .35) }); both(c, { bl: .3 * s, f: .08 * k }); }],
  ['Puff up', 'base', 4, (c, t) => add(c, { puff: 1.15 + .08 * osc(t, .5), ruff: .25, hy: -1.8 })],
  ['Slim down', 'base', 3, (c, t) => add(c, { hy: 2.6, puff: -.25, pitch: 7, y: .3 })],
  ['Shiver', 'add', 2, (c, t) => { const k = win(t, 0, 2, .25); add(c, { puff: .9 * k, z: .12 * k * osc(t, 14), roll: 1.3 * k * osc(t, 14, .2), hy: -2 * k }); }],
  ['Wag tail', 'add', 1, (c, t) => { const k = win(t, 0, 1, .15); c.ty += 18 * k * osc(t, 5); c.fan += .2 * k; }],
  ['Fan tail', 'add', 1.8, (c, t) => { const k = win(t, 0, 1.8, .35); add(c, { fan: k, tp: -16 * k }); }],
  ['Pump tail', 'add', 1.2, (c, t) => { c.tp += 15 * win(t, 0, 1.2, .1) * osc(t, 2.5); }],
]);

group('Head and face', [
  ['Bob head', 'add', 1.6, (c, t) => { const k = win(t, 0, 1.6, .1), u = t * 3.75 % 1; add(c, { hx: 2 * k * bob(u, 2.4), hy: -.4 * k * hump(u / THRUST) }); }],
  ['Nod', 'add', .9, (c, t) => { const k = win(t, 0, .9, .12); add(c, { hpitch: -20 * k * hump(t * 2.4 % 1), hy: -1 * k * hump(t * 2.4 % 1) }); }],
  ['Shake head', 'add', .8, (c, t) => { const k = win(t, 0, .8, .12); add(c, { hyaw: 24 * k * osc(t, 6), hroll: 14 * k * osc(t, 6, .2) }); both(c, { bl: .3 * k }); }],
  ['Look left', 'add', 1.8, (c, t) => { c.hyaw += 78 * win(t, 0, 1.8, .16); }],
  ['Look right', 'add', 1.8, (c, t) => { c.hyaw -= 78 * win(t, 0, 1.8, .16); }],
  ['Look behind', 'add', 2.2, (c, t) => { const k = win(t, 0, 2.2, .28); add(c, { hyaw: 160 * k, hx: -1.2 * k, hy: .5 * k }); }],
  ['Look up', 'add', 1.6, (c, t) => { const k = win(t, 0, 1.6, .2); add(c, { hpitch: 55 * k, hx: -1 * k }); }],
  ['Look down', 'add', 1.6, (c, t) => { const k = win(t, 0, 1.6, .2); add(c, { hpitch: -60 * k, hx: 1 * k }); }],
  ['Tilt head left', 'add', 1.5, (c, t) => { c.hroll -= 42 * win(t, 0, 1.5, .14); }],
  ['Tilt head right', 'add', 1.5, (c, t) => { c.hroll += 42 * win(t, 0, 1.5, .14); }],
  ['Scan around', 'add', 4, (c, t) => { const s = [0, 40, -35, 75, -70, 20, 0], i = t / 4 * 6, k = Math.min(Math.floor(i), 5); c.hyaw += lerp(s[k], s[k + 1], ss(0, .22, i - k)); c.hroll += 10 * osc(k, .37) * win(t, 0, 4, .2); }],
  ['Double take', 'add', 1.5, (c, t) => { c.hyaw += 50 * (win(t, 0, .4, .1) + 1.25 * win(t, .55, 1.5, .08)); c.hx += 1.6 * win(t, .55, 1.5, .08); }],
  ['One-eyed stare', 'add', 2.4, (c, t) => { const k = win(t, 0, 2.4, .15); add(c, { hyaw: 62 * k, hroll: 14 * k, hx: 1.2 * k }); }],
  ['Stretch neck', 'add', 1.6, (c, t) => { const k = win(t, 0, 1.6, .3); add(c, { hy: 4.2 * k, hx: .6 * k, puff: -.2 * k }); }],
  ['Pull neck in', 'add', 1.8, (c, t) => { const k = win(t, 0, 1.8, .3); add(c, { hy: -4.6 * k, hx: -1.4 * k, puff: .4 * k }); }],
  ['Blink', 'add', .3, (c, t) => both(c, { bl: hump(t / .3) })],
  ['Wink', 'add', .6, (c, t) => { c.blR += win(t, 0, .6, .12); c.hroll += 8 * win(t, 0, .6, .12); }],
  ['Sleepy eyes', 'add', 3, (c, t) => both(c, { bl: .62 * win(t, 0, 3, .5) + .38 * win(t, 1.2, 2, .3) })],
  ['Open beak', 'add', 1, (c, t) => { c.jaw += win(t, 0, 1, .15); }],
  ['Clap beak', 'add', .8, (c, t) => { c.jaw += .6 * win(t, 0, .8, .1) * Math.max(0, osc(t, 7)); }],
  ['Yawn', 'add', 1.8, (c, t) => { const k = win(t, 0, 1.8, .5); add(c, { jaw: 1.25 * k, hpitch: 16 * k, hy: 1 * k, tongue: .4 * k }); both(c, { bl: .5 * k }); }],
  ['Pant', 'add', 2.4, (c, t) => { const k = win(t, 0, 2.4, .2); add(c, { jaw: k * (.45 + .2 * osc(t, 5)), crop: .12 * k * osc(t, 5), tongue: .5 * k }); }],
  ['Sneeze', 'add', 1, (c, t) => { const a = win(t, 0, .5, .3), b = win(t, .46, .8, .06); add(c, { hpitch: 20 * a - 34 * b, hx: -1 * a + 2.4 * b, hy: -1.5 * b, jaw: .3 * a + .8 * b, ruff: .3 * b }); both(c, { bl: Math.max(a, b) }); }],
  ['Stick tongue out', 'add', 1, (c, t) => { const k = win(t, 0, 1, .15); add(c, { jaw: .7 * k, tongue: 1.3 * k }); }],
  ['Wipe beak', 'add', 1.4, (c, t) => { const k = win(t, 0, 1.4, .25); peck(c, .9 * k); c.hz += 1.4 * k * osc(t, 3); c.hroll += 38 * k * osc(t, 3); }],
]);

group('Food and care', [
  ['Peck', 'add', .75, (c, t) => { const k = win(t, 0, .75, .22); peck(c, k); c.jaw += .6 * win(t, .2, .42, .07); }],
  ['Peck fast', 'add', 2.4, (c, t) => { const k = win(t, 0, 2.4, .25), u = Math.max(0, osc(t, 3.3)); peck(c, k * (.72 + .28 * u)); c.jaw += .5 * k * hump(t * 3.3 % 1); }],
  ['Search for crumbs', 'base', 2.48, (c, t) => { walk(c, t, { T: 1.24, reach: 2, head: .3 }); const k = .75 + .25 * Math.max(0, osc(t, 1.613)); peck(c, k, 1.8 * osc(t, 1 / 2.48)); c.jaw += .4 * Math.max(0, osc(t, 1.613, .1)); }],
  ['Toss food', 'add', 1.4, (c, t) => { const a = win(t, 0, .6, .22), b = win(t, .5, 1.2, .12); peck(c, a); add(c, { hpitch: 32 * b + 9 * b * osc(t, 5), hyaw: 20 * b * osc(t, 5), jaw: .6 * b }); }],
  ['Drink', 'add', 3, (c, t) => { const k = win(t, 0, 3, .35); peck(c, .98 * k); add(c, { crop: .14 * win(t, .5, 2.6, .2) * (1 + osc(t, 3)), jaw: .1 * k }); }],
  ['Swallow', 'add', .9, (c, t) => { add(c, { hy: 1.4 * hump(t / .9), hpitch: 12 * hump(t / .9), crop: .5 * hump((t - .3) / .6) }); }],
  ['Feed a chick', 'add', 2.4, (c, t) => { const k = win(t, 0, 2.4, .35); peck(c, .62 * k); add(c, { jaw: .7 * k, hy: .9 * k * osc(t, 3.5), crop: .35 * k * (1 + osc(t, 3.5)) }); }],
  ['Preen chest', 'add', 2.4, (c, t) => { const k = win(t, 0, 2.4, .35); add(c, { hx: 1.6 * k, hy: -3.2 * k, hpitch: -100 * k, puff: .5 * k }); nibble(c, t, k); }],
  ['Preen left wing', 'add', 2.8, (c, t) => { const k = win(t, 0, 2.8, .4); preen(c, k, -1); nibble(c, t, k); c.fL += .12 * k; }],
  ['Preen right wing', 'add', 2.8, (c, t) => { const k = win(t, 0, 2.8, .4); preen(c, k, 1); nibble(c, t, k); c.fR += .12 * k; }],
  ['Preen back', 'add', 2.6, (c, t) => { const k = win(t, 0, 2.6, .4); preen(c, k, 1, { hx: -6, hy: -3.6, hz: 1.6, yaw: 172, pitch: -28 }); nibble(c, t, k); c.ruff += .15 * k; }],
  ['Oil gland', 'add', 2.6, (c, t) => { const k = win(t, 0, 2.6, .45); preen(c, k, 1, { hx: -10.5, hy: -7.2, hz: 4.6, yaw: 165, pitch: -20 }); nibble(c, t, k); add(c, { tp: -18 * k, yaw: -14 * k }); }],
  ['Scratch head', 'add', 2, (c, t) => { const k = win(t, 0, 2, .3); add(c, { roll: -8 * k, z: -1.7 * k, pxR: 6.4 * k, pyR: (11.6 + .8 * osc(t, 8)) * k, pzR: .5 * k, ppR: 60 * k, cuR: .5 * k, y: -1 * k, hx: .4 * k, hy: -8.4 * k, hz: 2.6 * k, hroll: 45 * k, hpitch: -25 * k }); both(c, { bl: .35 * k }); }],
  ['Bathe', 'add', 3, (c, t) => { const k = win(t, 0, 3, .35); add(c, { y: -4.4 * k, puff: .8 * k, ruff: .6 * k, roll: 8 * k * osc(t, 5), hy: -3 * k + 2 * k * osc(t, 1.3), hpitch: -30 * k, fan: .5 * k, fL: k * (.35 + .14 * osc(t, 8)), fR: k * (.35 + .14 * osc(t, 8, .5)), flL: 14 * k * osc(t, 8), flR: 14 * k * osc(t, 8, .5) }); both(c, { bl: .25 * k }); }],
  ['Sunbathe', 'base', 4, (c, t) => { sit(c); add(c, { roll: 16, fL: .9, flL: 34, wrL: .2, fan: .7, hroll: -12, ruff: .2 }); both(c, { bl: .45 }); }],
]);

group('Social', [
  ['Coo', 'add', 2.2, (c, t) => { const k = win(t, 0, 2.2, .25), u = hump(t * 1.36 % 1); add(c, { crop: k * (.5 + .55 * u), hy: -1.4 * k * u, hpitch: -12 * k, puff: .2 * k }); }],
  ['Bow and coo', 'add', 3.2, (c, t) => { const k = win(t, 0, 3.2, .3), u = hump(t / 1.6 % 1); add(c, { crop: 1.05 * k, puff: .4 * k, hy: -9 * k * u, hx: 1.6 * k * u, hpitch: -48 * k * u, pitch: -14 * k * u, fan: .5 * k * u, tp: 14 * k * u }); }],
  ['Courtship spin', 'add', 3.2, (c, t) => { const k = win(t, 0, 3.2, .25), w = PigeonRig.zero(); walk(w, t, { T: .5, reach: .6, head: 0 }); w.vx = 0; for (const q in w) c[q] += w[q] * k; add(c, { ryaw: 360 * ss(0, 1, t / 3.2), crop: k, puff: .4 * k, hy: -4 * k, hpitch: -26 * k, fan: .6 * k, tp: 16 * k }); }],
  ['Tail drag', 'base', .62, (c, t) => { walk(c, t); add(c, { fan: .9, tp: 22, pitch: 12, crop: .8, hy: -2 }); }],
  ['Kiss', 'add', 1.8, (c, t) => { const k = win(t, 0, 1.8, .4); add(c, { hx: 3 * k, hy: -1 * k + .5 * k * osc(t, 3), hroll: 26 * k, jaw: .3 * k }); both(c, { bl: .4 * k }); }],
  ['Beg', 'add', 2, (c, t) => { const k = win(t, 0, 2, .25); add(c, { y: -2.5 * k, pitch: 12 * k, hpitch: 24 * k, jaw: k * .7 * Math.max(0, osc(t, 3)), fL: .24 * k + .06 * k * osc(t, 10), fR: .24 * k - .06 * k * osc(t, 10) }); }],
  ['Threaten', 'add', 2, (c, t) => { const k = win(t, 0, 2, .2); add(c, { puff: k, ruff: .5 * k, fL: .5 * k, fR: .5 * k, flL: 30 * k, flR: 30 * k, pitch: -14 * k, hx: 2 * k, hy: -3 * k, jaw: .5 * k, fan: .7 * k }); }],
  ['Startle', 'add', .9, (c, t) => { const k = win(t, 0, .9, .07); add(c, { hy: 3 * k, y: .3 * k, puff: -.3 * k, alt: 3 * hump(t / .25), fL: .3 * win(t, 0, .4, .07), fR: .3 * win(t, 0, .4, .07) }); }],
  ['Dance the oro', 'base', 1.6, (c, t) => { const p = t / 1.6; c.y += -.9 + .8 * abs(osc(p, 2)); c.z += 1.5 * osc(p, 1); c.roll += 7 * osc(p, 1); c.hx += 1.3 * osc(p, 4); c.pyL += 3.2 * Math.max(0, osc(p, 1)); c.cuL += .8 * Math.max(0, osc(p, 1)); c.pyR += 3.2 * Math.max(0, -osc(p, 1)); c.cuR += .8 * Math.max(0, -osc(p, 1)); both(c, { f: .3, fl: 16 + 10 * osc(p, 2) }); }],
  ['Headbang', 'add', 2.4, (c, t) => { const k = win(t, 0, 2.4, .2), u = abs(osc(t, 1.7)); add(c, { hpitch: (-46 * u + 12) * k, hy: -4 * u * k, hx: 1.4 * u * k, ruff: .3 * k }); }],
  ['Salute', 'add', 1.6, (c, t) => { const k = win(t, 0, 1.6, .22); add(c, { fR: .85 * k, flR: 66 * k, wrR: .55 * k, swR: 14 * k, pitch: 9 * k, hy: 1 * k }); }],
  ['Take a bow', 'add', 1.8, (c, t) => { const k = win(t, 0, 1.8, .4); add(c, { pitch: -30 * k, hy: -4.5 * k, hx: 1 * k, hpitch: -34 * k, fL: .55 * k, fR: .55 * k, flL: 8 * k, flR: 8 * k, pxL: -2 * k }); }],
]);

group('Rest and mischief', [
  ['Sit', 'base', 4, (c, t) => sit(c)],
  ['Doze', 'base', 5, (c, t) => { sit(c); add(c, { hy: -4.6 + .2 * osc(t, .2), hx: -1.6, puff: .4, hpitch: -6 }); both(c, { bl: 1 }); }],
  ['Sleep with head tucked', 'base', 5, (c, t) => { sit(c); preen(c, 1, 1, { hx: -5.4, hy: -6.0, hz: 3.0, yaw: 162, pitch: -14 }); add(c, { puff: .35 + .05 * osc(t, .2) }); both(c, { bl: 1 }); }],
  ['Stand on one leg', 'base', 4, (c, t) => add(c, { z: 1.7, roll: 4, pyL: 5.2, pxL: -.8, pzL: 1, cuL: 1.1, ppL: -30, puff: .4, hy: -2 })],
  ['Brood eggs', 'base', 4, (c, t) => { sit(c, .9); add(c, { roll: 2 * osc(t, .5), puff: .6 }); both(c, { f: .06 }); }],
  ['Poop', 'add', 1.3, (c, t) => { const k = win(t, 0, 1.3, .3); add(c, { y: -1.7 * k, tp: -26 * k, pitch: 6 * k, ty: 9 * win(t, .8, 1.3, .1) * osc(t, 7), fan: .2 * k }); }],
  ['Play dead', 'base', 4, (c, t) => { add(c, { roll: 172, y: -4.5, air: 1, st: -.75, hy: -1.5, hx: 2, jaw: .4, tongue: .8 }); both(c, { f: .32, py: .5, cu: .8, bl: 1 }); }],
  ['Dizzy', 'add', 2.6, (c, t) => { const k = win(t, 0, 2.6, .3); add(c, { hx: 1.7 * k * osc(t, 1.2), hz: 1.7 * k * osc(t, 1.2, .25), hroll: 18 * k * osc(t, 1.2), roll: 6 * k * osc(t, 1.2, .3), z: .8 * k * osc(t, 1.2, .3) }); both(c, { bl: .4 * k }); }],
  ['Wiggle toes', 'add', 1.8, (c, t) => { const k = win(t, 0, 1.8, .2); add(c, { teL: 26 * k * Math.max(0, osc(t, 2.5)), teR: 26 * k * Math.max(0, osc(t, 2.5, .5)), tsL: .8 * k, tsR: .8 * k, hpitch: -45 * k, hy: -2 * k }); }],
  ['Grip', 'add', 1.4, (c, t) => both(c, { cu: .5 * win(t, 0, 1.4, .25), py: .75 * win(t, 0, 1.4, .25) })],
  ['Kick', 'add', .8, (c, t) => { const k = win(t, 0, .8, .15); add(c, { pxR: k * lerp(-3, 5.4, ss(.28, .4, t)), pyR: 3.4 * k, ppR: 30 * k, z: -1.5 * k, roll: -5 * k }); }],
]);

const byId = Object.fromEntries(L.map(a => [a.id, a]));
// Small life signs on top of everything: breathing, blinks and quick head moves.
function idle(c, t, amount = 1) {
  c.puff += .035 * osc(t, .75); const k = Math.floor(t / 2.7), u = t - k * 2.7 - hash(k) * 1.8; if (u > 0 && u < .2) both(c, { bl: hump(u / .2) });
  const j = Math.floor(t / 1.9), a = s => (hash(j + s) - .5), b = s => (hash(j - 1 + s) - .5), m = ss(0, .11, t - j * 1.9); c.hyaw += amount * 38 * lerp(b(.3), a(.3), m); c.hroll += amount * 16 * lerp(b(5.1), a(5.1), m); c.hpitch += amount * 9 * lerp(b(9.7), a(9.7), m);
}
window.PigeonActions = { list: L, byId, idle, walk, flap, swing, stance, bob, THRUST, win, hump };
})();
