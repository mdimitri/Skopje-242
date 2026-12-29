// Plays actions on one bird and keeps every change smooth. No rendering or DOM, so it can be ported with the player.
(() => {
const KEYS = [...PigeonRig.KEYS, 'Hx', 'Hy', 'Hz'], TURN = new Set(['yaw', 'pitch', 'roll', 'ryaw', 'hyaw', 'hpitch', 'hroll']), wrap = a => ((a + 540) % 360 + 360) % 360 - 180;
// After cut() the pose carries on from where it was, with its speed, and settles into the new motion like a damped spring.
class Smooth {
  constructor() { this.out = null; this.w = 0; }
  cut() { this.want = true; }
  apply(c, dt) {
    if (c.H) { c.Hx = c.H.x; c.Hy = c.H.y; c.Hz = c.H.z; }
    if (!this.out) { this.out = {}; this.vel = {}; this.off = {}; this.ov = {}; for (const k of KEYS) { this.out[k] = c[k] || 0; this.vel[k] = this.off[k] = this.ov[k] = 0; } }
    const o = this.out, d = (k, a, b) => TURN.has(k) ? wrap(a - b) : a - b;
    if (this.want) { this.want = false; this.w = Math.abs(o.alt - c.alt) > 8 || Math.abs(o.air - c.air) > .5 ? 6 : 11; for (const k of KEYS) { this.off[k] = d(k, o[k], c[k] || 0); const lim = Math.abs(this.off[k]) * 6 + (TURN.has(k) ? 40 : 4); this.ov[k] = Math.max(-lim, Math.min(lim, this.vel[k])); } }
    const w = this.w, e = Math.exp(-w * dt);
    for (const k of KEYS) { if (this.off[k] || this.ov[k]) { const x = this.off[k], a = this.ov[k] + w * x; this.off[k] = (x + a * dt) * e; this.ov[k] = (this.ov[k] - w * a * dt) * e; if (Math.abs(this.off[k]) + Math.abs(this.ov[k]) < 1e-4) this.off[k] = this.ov[k] = 0; }
      const v = (c[k] || 0) + this.off[k]; this.vel[k] = dt > 0 ? d(k, v, o[k]) / dt : 0; o[k] = c[k] = v; }
    if (c.H) c.H.set(c.Hx, c.Hy, c.Hz); return c;
  }
}
class Performer {
  constructor(seed = 0) { this.A = PigeonActions; this.base = this.A.byId.stand; this.baseT = 0; this.over = []; this.time = seed; this.calm = 1; this.smooth = new Smooth(); }
  play(id) { // true when the stance or gait changed
    const a = this.A.byId[id]; if (a.kind === 'base') { if (a === this.base) return false; this.base = a; this.baseT = 0; this.smooth.cut(); return true; }
    if (this.over.some(o => o.a === a)) { this.over = this.over.filter(o => o.a !== a); this.smooth.cut(); } this.over.push({ a, t: 0 }); return false;
  }
  overlays(c, dt) { this.over = this.over.filter(o => (o.t += dt) < o.a.dur); for (const o of this.over) o.a.fn(c, o.t, o.a.dur); }
  pose(dt, still = 0) { // still: 1 = no idle head turns
    const c = PigeonRig.zero(); this.time += dt; this.baseT += dt; this.base.fn(c, this.baseT, this.base.dur); this.overlays(c, dt);
    const calm = this.base.id === 'stand' && !this.over.length && !still ? 1 : 0; this.calm += (calm - this.calm) * (1 - Math.exp(-7 * dt)); this.A.idle(c, this.time, this.calm); return this.smooth.apply(c, dt);
  }
}
window.PigeonPerformer = { Performer, Smooth };
})();
