// Playable pigeon: physics and pose only, no rendering or DOM, so it can be ported to a game.
// update(dt, input) moves pos (cm), heading (radians about +y) and look, and returns a pose for PigeonRig.
(() => {
const { V, clamp, lerp, ss, D2R } = PigeonModel.util, { flap, swing, win, hump, THRUST } = PigeonActions;
const NECK = { yaw: 165, up: 78, down: -88 }; // how far a pigeon can turn its head, degrees
const G = 981, STALL = 420, CRUISE = 1300, MAXV = 3600;
const wrap = a => ((a + 540) % 360 + 360) % 360 - 180;
class Player {
  constructor(info) { this.pos = V(); this.heading = 0; this.look = { yaw: 0, pitch: 0 }; this.thermals = [[2500, -1500, 700], [-3500, 2500, 900], [800, 5200, 800], [6500, 3500, 1000], [-6000, -4500, 1100]]; this.setInfo(info); this.reset(); }
  setInfo(info) { this.info = info; this.eyeY = info.head.y + info.extraLeg; }
  reset() { Object.assign(this, { mode: 'ground', label: 'Standing', v: 0, gamma: 0, bank: 0, lift: 0, phase: 0, airT: 0, landT: 9, crouchT: -1, holdT: -1, vy: 0, smooth: new PigeonPerformer.Smooth(), wing: 0, t: 0, man: null, spin: 0, s: {}, head: V(), headFrom: V(), thrust: 1, feet: {} }); this.pos.set(0, 0, 0); this.heading = 0; this.look.yaw = this.look.pitch = 0; this.plantAll(); this.rest(this.head); }
  dir(o = V()) { return o.set(Math.cos(this.heading), 0, -Math.sin(this.heading)); }
  toWorld(x, z, o = V()) { const c = Math.cos(this.heading), s = Math.sin(this.heading); return o.set(this.pos.x + x * c + z * s, 0, this.pos.z - x * s + z * c); }
  toLocal(p, o = V()) { const c = Math.cos(this.heading), s = Math.sin(this.heading), x = p.x - this.pos.x, z = p.z - this.pos.z; return o.set(x * c - z * s, p.y, x * s + z * c); }
  rest(o) { const h = this.info.head, y = o.y; this.toWorld(h.x, 0, o); o.y = y; return o; }
  home(T, o = V()) { const f = this.info.leg[T].ft; return this.toWorld(f.x, f.z * .84, o); }
  plantAll() { for (const T of ['L', 'R']) this.feet[T] = { p: this.home(T), yaw: this.heading, k: -1, from: V(), dur: .2, yaw0: 0 }; }
  to(k, target, rate, dt) { const c = this.s[k] ?? target; return this.s[k] = c + (target - c) * (1 - Math.exp(-rate * dt)); }

  update(dt, inp) {
    this.t += dt; const L = this.look, c = PigeonRig.zero();
    // neck limits; pushing past them on the ground turns the body with small steps
    let yaw = L.yaw + inp.yaw; const over = Math.abs(yaw) > NECK.yaw ? yaw - Math.sign(yaw) * NECK.yaw : 0; L.yaw = clamp(yaw, -NECK.yaw, NECK.yaw);
    if (this.mode === 'ground' && over) this.heading += over * D2R;
    const back = ss(110, 165, Math.abs(L.yaw)); L.pitch = clamp(L.pitch + inp.pitch, lerp(NECK.down, -55, back), lerp(NECK.up, 40, back));
    const was = this.mode; was === 'ground' ? this.ground(dt, inp, c) : was === 'jump' ? this.jump(dt, inp, c) : this.air(dt, inp, c);
    if (!c.H) { const h = this.info.head, a = (c.pitch + this.info.G.posture) * D2R, r = c.roll * D2R, y = (h.y - 11) * Math.cos(r), z = (h.y - 11) * Math.sin(r); c.H = V(h.x * Math.cos(a) - y * Math.sin(a) + c.x, 11 + h.x * Math.sin(a) + y * Math.cos(a) + c.y, z + c.z); } // the head rides on the body in the air
    if (was !== this.mode) this.smooth.cut();
    c.hyaw += L.yaw; c.hpitch += L.pitch; c.st = this.man ? -.75 : .25; // a tumbling bird turns its head with the body
    return this.smooth.apply(c, dt);
  }
  steer(dt, rate, max) { const L = this.look, d = clamp(L.yaw * rate, -max, max) * dt; const k = Math.abs(d) > Math.abs(L.yaw) ? L.yaw : d; this.heading += k * D2R; L.yaw -= k; return k / dt; }

  ground(dt, inp, c) {
    const run = inp.fast && inp.fwd, want = this.crouchT >= 0 ? this.v : inp.fwd ? (run ? 82 : 26) : inp.back ? -13 : 0;
    this.v += clamp(want - this.v, -(this.v > 40 ? 90 : 160) * dt, 160 * dt);
    let turn = 0; if (inp.fwd && !inp.free) turn = this.steer(dt, 5, 260); const key = (inp.left ? 1 : 0) - (inp.right ? 1 : 0); if (key) { this.heading += key * 150 * D2R * dt; turn += key * 150; }
    const d = this.dir(), av = Math.abs(this.v), moving = av > 3; this.pos.addScaledVector(d, this.v * dt);
    const runK = ss(40, 70, av), T = lerp(lerp(.62, .46, ss(8, 26, av)), .27, runK), duty = lerp(.62, .43, runK), reach = Math.max(.6, av * duty * T / 2), sg = Math.sign(this.v) || 1;

    // step clock: every half cycle one foot lifts and the head thrusts forward
    if (moving) { const a = Math.floor(this.phase * 2); this.phase += dt / T; const b = Math.floor(this.phase * 2); if (b !== a) { this.start(b % 2 ? 'R' : 'L', (1 - duty) * T); this.headFrom.copy(this.head); this.thrust = 0; this.thrustT = THRUST * T / 2; } }
    else { let worst = null, e = 0; for (const S of ['L', 'R']) { const f = this.feet[S], x = f.p.distanceTo(this.home(S)) + Math.abs(wrap((f.yaw - this.heading) / D2R)) * .07; if (f.k >= 0) e = 99; else if (x > Math.max(e, 1.2)) { e = x; worst = S; } } if (worst && e < 99) this.start(worst, .17); }
    for (const S of ['L', 'R']) {
      const f = this.feet[S], sd = S === 'R' ? 1 : -1; let o;
      if (f.k >= 0) { f.k += dt / f.dur; const k = Math.min(f.k, 1), h = this.home(S), lead = (1 - k) * f.dur * this.v + reach * sg * (moving ? 1 : 0); h.addScaledVector(d, lead);
        o = swing(k, 0, lerp(1.7, 2.9, clamp(av / 50)) * (moving ? 1 : .7)); f.p.copy(f.from).lerp(h, ss(0, .94, k)); f.p.y = o.py; f.yaw = f.yaw0 + wrap((this.heading + turn * D2R * .1 - f.yaw0) / D2R) * D2R * ss(0, .9, k); if (f.k >= 1) { f.k = -1; f.p.y = 0; } }
      else { const l = this.toLocal(f.p), rear = clamp((this.info.leg[S].ft.x - l.x) / 3.9), k = ss(.35, 1.05, rear * (sg > 0 ? 1 : 0)); o = { pp: -60 * k, te: 56 * k, cu: 0, ts: 1 - k }; f.p.y = .8 * k; }
      const l = this.toLocal(f.p), r = this.info.leg[S].ft; c['px' + S] = l.x - r.x; c['pz' + S] = l.z - r.z; c['py' + S] = f.p.y; c['pw' + S] = wrap((f.yaw - this.heading) / D2R); for (const q of ['pp', 'te', 'cu', 'ts']) c[q + S] += o[q] || 0;
      if (f.k >= 0) c.roll += sd * -3.4 * hump(f.k), c.z += sd * -.45 * hump(f.k);
    }
    // body
    this.landT += dt; const ab = win(this.landT, 0, .55, .16), sp = this.to('run', runK, 8, dt), mv = this.to('mv', moving ? 1 : 0, 10, dt);
    c.y += -.75 * mv - .5 * sp + .3 * mv * Math.cos(this.phase * 4 * Math.PI) - 2.8 * ab; c.pitch += -8 * sp + 1.2 * mv * Math.sin(this.phase * 4 * Math.PI) - 6 * ab; c.ty += -3 * mv * Math.cos(this.phase * 2 * Math.PI); c.roll += clamp(turn * -.02, -4, 4); c.fan += .5 * ab;
    // head: held still over the ground, then a quick thrust to the next spot; running birds stop bobbing
    const up = this.info.head.y - .5 * mv, m = Math.max(0, this.v * T / 2 * (1 - THRUST) / 2) * (1 - runK), goal = this.rest(V()).addScaledVector(d, m); goal.y = up;
    if (moving && runK < .95) { if (this.thrust < 1) { this.thrust = Math.min(1, this.thrust + dt / this.thrustT); this.head.lerpVectors(this.headFrom, goal, ss(0, 1, this.thrust)); this.head.y -= .28 * hump(this.thrust); } if (runK > 0) this.head.lerp(goal, runK); }
    else this.head.lerp(goal, 1 - Math.exp(-14 * dt));
    const far = this.head.distanceTo(goal); if (far > 5) this.head.lerp(goal, 1 - 5 / far);
    c.H = this.toLocal(this.head); const down = ss(-25, -80, this.look.pitch), behind = ss(90, 165, Math.abs(this.look.yaw)); c.H.x += 1.6 * down - 1.1 * behind; c.H.y += -1.2 * down + .5 * behind;
    // space: crouch, then leap; keep holding it to take off
    if ((inp.up || inp.tap) && this.crouchT < 0) this.crouchT = this.holdT = 0;
    if (this.crouchT >= 0) { this.crouchT += dt; const k = ss(0, .11, this.crouchT); c.y -= 3 * k; c.pitch += 5 * k; for (const S of 'LR') { c['f' + S] = .7 * k; c['fl' + S] = 45 * k; } this.holdT = inp.up && this.holdT >= 0 ? this.holdT + dt : -1; if (this.crouchT > .1) { Object.assign(this, { mode: 'jump', crouchT: -1, vy: 290, gamma: 0, bank: 0, wing: 0, man: null, view: null }); this.s.amp = 1; this.s.spread = .8; this.s.leg = 0; } }
    else if (this.landT < .4) { const k = 1 - ss(.05, .4, this.landT); for (const S of 'LR') { c['f' + S] = k; c['fl' + S] = 38 * k; c['wr' + S] = .4 * (1 - k); } }
    if (run) for (const S of 'LR') c['f' + S] = Math.max(c['f' + S], .04 * sp);
    this.label = this.crouchT >= 0 || this.mode === 'jump' ? 'Jumping' : this.landT < .45 ? 'Touchdown' : !moving ? (turn ? 'Turning' : 'Standing') : this.v < 0 ? 'Backing up' : runK > .5 ? 'Running' : 'Walking';
  }
  start(S, dur) { const f = this.feet[S]; f.k = 0; f.dur = dur; f.from.copy(f.p); f.yaw0 = f.yaw; }

  // A tap of space is a fluttering hop over an obstacle; held for a second it turns into flight.
  jump(dt, inp, c) {
    if (inp.tap) this.holdT = 0; this.holdT = inp.up && this.holdT >= 0 ? this.holdT + dt : -1; const held = this.holdT >= 0;
    if (held) this.vy += (170 - this.vy) * (1 - Math.exp(-3 * dt)); else this.vy -= (this.vy > 0 ? 620 : 480) * dt;
    const want = inp.fwd ? (inp.fast ? 260 : 150) : inp.back ? -60 : 0; this.v += clamp(want - this.v, -300 * dt, 500 * dt);
    let turn = inp.free ? 0 : this.steer(dt, 4, 200); const key = (inp.left ? 1 : 0) - (inp.right ? 1 : 0); this.heading += key * 150 * D2R * dt; turn += key * 150;
    this.pos.addScaledVector(this.dir(), this.v * dt); this.pos.y += this.vy * dt; const h = this.pos.y, down = this.vy < 0 ? ss(26, 3, h) : 0;
    this.wingPose(dt, c, { freq: 8, amp: held || this.vy > 0 ? 62 : 40, spread: 1, wrist: 0, sweep: 0, dihedral: 14, tips: 5, beatSweep: 20 });
    c.air = 1; c.pitch = this.to('hop', clamp(this.vy * .07, -10, 22) + 14 * down, 9, dt); c.roll = clamp(turn * -.05, -10, 10); c.fan = this.to('fan', .55, 8, dt); c.tp = this.to('tp', 8, 6, dt); const tu = this.to('leg', .6 * (1 - down), 9, dt);
    for (const S of 'LR') { c['tu' + S] = tu; c['px' + S] = 1.6 * down; c['pp' + S] = 20 * down; c['te' + S] = 20 * down; c['ts' + S] = 1.3 * down; } this.flightHead(dt, c); this.label = 'Jumping';
    if (this.holdT >= 1) { this.v = Math.max(this.v, 120); Object.assign(this, { mode: 'air', holdT: -1, airT: .25, gamma: 32, sink: 0, lift: this.vy - this.v * Math.sin(32 * D2R) }); }
    else if (h <= 0 && this.vy < 0) this.touch(c);
  }
  touch(c) { this.mode = 'ground'; this.pos.y = 0; this.vy = 0; this.landT = 0; this.gamma = 0; this.plantAll(); this.head.y = this.info.head.y + c.hy; this.rest(this.head); this.thrust = 1; this.view = null; }

  air(dt, inp, c) {
    this.airT += dt; const L = this.look, launching = this.airT < .85, flapIn = inp.fwd || inp.up, h = this.pos.y, land = this.mode === 'land';
    let turn = 0, target, label, freq = 5, amp = 0, spread = 1, wrist = 0, sweep = 0, dihedral = 8, fan = .08, tilt = 0, leg = 1, flare = 0, flapStyle = {};
    const m = this.man; if (!land && !m) { if (inp.rollL || inp.rollR) this.man = { type: 'roll', t: 0, dur: .72, dir: inp.rollL ? -1 : 1 }; else if (inp.tumble) this.man = { type: 'tumble', t: 0, dur: .85, dir: 1 }; }
    if (land) return this.landing(dt, inp, c);

    const hover = inp.hover || (inp.back && this.v < 330), dive = inp.fast && !hover, spin = inp.spin && !hover;
    // attitude follows the eyes unless free look is held
    if (!inp.free) target = L.pitch; else target = this.gamma;
    if (launching) target = Math.max(target, 32); else if (dive) target = Math.min(target, 0) - 38; else if (!flapIn && !hover) { target -= 5 + 22 * ss(800, 380, this.v); }
    target = clamp(target, -82, flapIn ? 58 : 50); if (hover) target = 0; if (spin) target = -58;
    this.gamma += (target - this.gamma) * (1 - Math.exp(-(dive ? 2.6 : 3.2) * dt));
    if (!inp.free && !spin) turn = this.steer(dt, 2.1, hover ? 160 : 118); const key = (inp.left ? 1 : 0) - (inp.right ? 1 : 0); if (key) { const k = key * (hover ? 120 : 85); this.heading += k * D2R * dt; turn += k; }
    this.spinV = this.to('spinV', spin ? 420 : 0, 3, dt); if (this.spinV > 2) { this.heading += this.spinV * D2R * dt; }
    const bankT = clamp(-turn * (.25 + this.v / CRUISE * .55), -68, 68); this.bank += (bankT - this.bank) * (1 - Math.exp(-5 * dt));

    // speed: gravity along the path, drag by wing area, thrust from the wings
    const s = Math.sin(this.gamma * D2R); let acc;
    if (hover) acc = (40 * (inp.fwd ? 5 : inp.back ? -1.5 : 0) - this.v) * 2.2;
    else if (inp.back) acc = -1000; else { const k = dive ? 2.2e-5 : spin ? 9e-5 : 6.2e-5; acc = -G * s * (flapIn ? .35 : .85) - k * this.v * this.v; if (flapIn) acc += 105 + Math.max(0, 1 - this.v / CRUISE) * 950; }
    this.v = clamp(this.v + acc * dt, hover || inp.back ? -60 : 60, MAXV);
    this.lift *= Math.exp(-2.6 * dt); let therm = 0; for (const [x, z, r] of this.thermals) therm = Math.max(therm, 1 - ss(r * .5, r, Math.hypot(this.pos.x - x, this.pos.z - z)));
    if (h > 30000) therm = 0; const gliding = !flapIn && !dive && !hover && !spin && !inp.back; this.sink = this.to('sink', flapIn || hover ? 0 : 40 + 420 * ss(STALL, 150, this.v), 3, dt);
    let vy = this.v * s + this.lift - this.sink + (gliding ? therm * 260 : 0); if (hover) vy = (inp.up ? 130 : inp.fast ? -130 : L.pitch * .9 * (inp.fwd ? 1 : 0)) + 6 * Math.sin(this.t * 3);
    this.vy = vy; this.dir(this.d ||= V()); this.pos.addScaledVector(this.d, this.v * Math.cos(this.gamma * D2R) * dt); this.pos.y += vy * dt;

    // near the ground: skim if powered and level, otherwise flare and land
    const trig = clamp(-vy * .55, 55, 420); if (!launching && !this.man && vy < -12 && this.pos.y < trig && !(flapIn && !inp.back && L.pitch > -12)) { this.mode = 'land'; this.ld = { t: 0, h: Math.max(this.pos.y, 1), vy, v: this.v, T: clamp(.55 + this.v / 1900 + this.pos.y / 700, .6, 1.9), pitch: this.gamma }; }
    if (this.pos.y < 9) { this.pos.y = lerp(this.pos.y, 9, launching ? 0 : 1 - Math.exp(-12 * dt)); this.pos.y = Math.max(this.pos.y, 0); if (this.gamma < 0) this.gamma *= .8; }

    if (launching) { freq = 8; amp = 66; dihedral = 14; fan = .8; tilt = 18 * (1 - this.airT); leg = ss(.2, .8, this.airT); label = 'Taking off'; }
    else if (spin) { spread = .55; wrist = .75; fan = .3; label = 'Spinning'; }
    else if (hover) { freq = 8; amp = 60; tilt = 46; fan = .9; leg = .25; flapStyle = { sweep: 34 }; label = 'Hovering'; }
    else if (dive) { spread = .5; wrist = .85; sweep = -18; dihedral = 3; fan = 0; label = 'Diving'; }
    else if (inp.back) { freq = 7; amp = 46; tilt = 34; fan = 1; leg = .5; dihedral = 18; flapStyle = { sweep: 30 }; label = 'Braking'; }
    else if (flapIn) { const climb = ss(5, 45, this.gamma), slow = ss(900, 450, this.v); freq = 5 + climb + 1.5 * slow; amp = 38 + 16 * climb + 14 * slow; fan = .08 + .25 * slow; label = climb > .4 ? 'Climbing' : 'Flapping'; }
    else if (therm > .25) { dihedral = 11; fan = .85; label = 'Soaring'; flapStyle.tips = 9; }
    else { const fast = ss(1100, 2000, this.v); wrist = .1 + .45 * fast; spread = 1 - .25 * fast; fan = .55 * ss(700, 400, this.v); label = this.v < STALL ? 'Stalling' : 'Coasting'; }
    this.wingPose(dt, c, { freq, amp, spread, wrist, sweep, dihedral, tips: flapStyle.tips ?? 5, beatSweep: flapStyle.sweep ?? 14 });
    c.air = 1; c.fan = this.to('fan', fan, 7, dt); c.tp = this.to('tp', hover ? 10 : 12, 6, dt); c.ty = clamp(turn * .09, -12, 12); this.s.leg ??= 0; const tu = this.to('leg', leg, 5, dt); c.tuL = c.tuR = tu; c.cuL = c.cuR = .3 * (1 - tu); if (launching) c.teL = c.teR = 35 * (1 - ss(0, .3, this.airT)), c.ppL = c.ppR = -45 * (1 - ss(.05, .4, this.airT));
    c.pitch = this.gamma - 7 + this.to('tilt', tilt, 6, dt); c.roll = this.bank; this.view = { roll: this.bank * .28, pitch: 0 };
    if (this.man) { const q = this.man; q.t += dt; const u = ss(0, 1, q.t / q.dur), k = hump(q.t / q.dur); label = q.type === 'roll' ? 'Barrel roll' : 'Tumbling'; if (q.type === 'roll') { c.roll += q.dir * 360 * u; this.view.roll += q.dir * 360 * u; } else { c.pitch += 360 * u; this.view.pitch = 360 * u; c.fan += k; } for (const S of 'LR') { c['wr' + S] += .5 * k; c['tu' + S] = Math.max(c['tu' + S], k); } if (q.t >= q.dur) this.man = null; }
    this.flightHead(dt, c); this.label = label;
  }
  wingPose(dt, c, o) {
    const S = this.s; S.amp = lerp(S.amp ?? 0, o.amp > 0 ? 1 : 0, 1 - Math.exp(-7 * dt)); if (o.amp) S.a = lerp(S.a ?? o.amp, o.amp, 1 - Math.exp(-8 * dt)); this.freq = this.to('freq', o.freq, 6, dt); this.wing += dt * (S.amp > .02 ? this.freq : 0);
    const sp = this.to('spread', o.spread, 7, dt), wr = this.to('wrist', o.wrist, 7, dt), sw = this.to('sweep', o.sweep, 7, dt), di = this.to('dih', o.dihedral, 6, dt), ti = this.to('tips', o.tips, 6, dt), bs = this.to('bs', o.beatSweep, 6, dt), k = S.amp, w = PigeonRig.zero();
    flap(w, this.wing, { f: 1, amp: S.a ?? 40, mid: di, sweep: bs, spread: sp });
    for (const T of 'LR') { c['f' + T] = sp; c['fl' + T] = lerp(di + 1.2 * Math.sin(this.t * 3.1 + (T === 'L' ? 1 : 0)), w['fl' + T], k); c['wr' + T] = Math.min(1, wr + k * w['wr' + T]); c['be' + T] = lerp(ti, w['be' + T], k); c['sw' + T] = sw + k * w['sw' + T]; c['tw' + T] = k * w['tw' + T] + clamp(this.bank * (T === 'R' ? 1 : -1) * .06, -4, 4); }
    c.y += k * w.y;
  }
  flightHead(dt, c) { const y = this.to('hy', -2.4, 6, dt); c.hx = 1.2; c.hy = y; const b = ss(90, 165, Math.abs(this.look.yaw)); c.hx -= 1.6 * b; c.hy += 2.2 * b; this.view ||= { roll: 0, pitch: 0 }; }
  landing(dt, inp, c) { // pitch up, beat forwards, spread the tail, reach out with the feet, touch down
    const l = this.ld; if (inp.up && l.t < l.T * .8) { this.mode = 'air'; this.airT = 0; this.gamma = 25; this.lift = 60; return this.air(dt, inp, c); }
    l.t += dt; const u = Math.min(1, l.t / l.T), u2 = u * u, u3 = u2 * u; this.v = lerp(l.v, 42, ss(0, .92, u)); if (!inp.free) this.steer(dt, 2, 90);
    this.pos.y = Math.max(0, l.h * (2 * u3 - 3 * u2 + 1) + Math.max(l.vy, -2.9 * l.h / l.T) * l.T * (u3 - 2 * u2 + u) - 14 * l.T * (u3 - u2)); this.pos.addScaledVector(this.dir(this.d), this.v * dt); this.bank *= Math.exp(-5 * dt); this.lift = 0;
    const k = ss(0, .55, u), e = ss(.84, 1, u); this.wingPose(dt, c, { freq: 7.4, amp: 24 + 32 * k, spread: 1, wrist: 0, sweep: 0, dihedral: 16, tips: 5, beatSweep: 36 });
    c.pitch = lerp(l.pitch - 7, 46, k) * (1 - .72 * e) + 3; c.roll = this.bank; c.fan = this.to('fan', 1, 8, dt); c.tp = 9; c.air = 1 - ss(.9, 1, u);
    const tu = this.to('leg', 1 - ss(.08, .5, u), 14, dt), r = ss(.3, .75, u) * (1 - e); for (const S of 'LR') { c['tu' + S] = tu * (1 - e); c['px' + S] = 3.3 * r; c['pp' + S] = 34 * r; c['te' + S] = 24 * r; c['ts' + S] = 1.5 * ss(.3, .7, u); c['cu' + S] = -.25 * r; }
    this.view = { roll: this.bank * .28, pitch: 0 }; this.flightHead(dt, c); this.label = 'Landing'; this.vy = -l.h / l.T;
    if (u >= 1) this.touch(c);
  }
}
window.PigeonPlayer = { Player, NECK };
})();
