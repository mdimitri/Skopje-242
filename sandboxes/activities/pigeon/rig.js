// Pose solver. A pose is a flat object of channels (all 0 = standing at rest); apply() turns it into bone transforms.
// Suffix L/R = side. Angles in degrees, distances in cm.
(() => {
const { V, clamp, lerp, ss, hash, D2R } = PigeonModel.util;
const Q = () => new THREE.Quaternion(), X = V(1, 0, 0), Y = V(0, 1, 0), Z = V(0, 0, 1);
const KEYS = ['x', 'y', 'z', 'yaw', 'pitch', 'roll',              // body
  'hx', 'hy', 'hz', 'hyaw', 'hpitch', 'hroll', 'st',              // head offset and turn; st lowers gaze stabilisation
  'jaw', 'tongue', 'puff', 'crop', 'ruff', 'tp', 'ty', 'tr', 'fan', 'air', // face, plumage, tail; air = feet follow the body
  'ryaw', 'alt', 'vx', 'vyaw',                                    // whole bird: turn, height, ground speed, ground turn rate
  ...['bl',                                                       // eyelid
    'f', 'fl', 'sw', 'tw', 'wr', 'be',                            // wing: spread 0-1, flap up, sweep forward, twist, wrist fold 0-1, tip bend up
    'px', 'py', 'pz', 'pp', 'pw',                                 // foot: offset, pitch (+ toes up), turn
    'tu', 'cu', 'te', 'ts'].flatMap(k => [k + 'L', k + 'R'])];    // leg tuck, toe curl, toe lift, toe spread
const zero = () => Object.fromEntries(KEYS.map(k => [k, 0]));

class Rig {
  constructor(info) {
    this.info = info; this.bones = info.bones.map(b => { const o = new THREE.Bone(); o.name = b.name; return o; });
    this.W = info.bones.map(b => ({ p: b.p.clone(), q: Q() }));
    info.bones.forEach((b, i) => { if (b.parent >= 0) { this.bones[b.parent].add(this.bones[i]); this.bones[i].position.subVectors(b.p, info.bones[b.parent].p); } else this.bones[i].position.copy(b.p); });
    this.mods = {}; // bone name -> {s: scale, sv: [x,y,z], lift, turn} set by wear and variation
    this.t = {}; for (const k of 'a b c d e f g h qa qb qc qd qe qB qH qI'.split(' ')) this.t[k] = k[0] === 'q' ? Q() : V();
  }
  euler(yaw, pitch, roll, q) { const a = this.t.qe; q.setFromAxisAngle(Y, yaw * D2R); q.multiply(a.setFromAxisAngle(Z, pitch * D2R)); return q.multiply(a.setFromAxisAngle(X, roll * D2R)); }
  apply(c) {
    const { info, W, t } = this, M = info.map, bones = info.bones, pivB = bones[M.body].p, qB = t.qB, pB = W[M.body].p;
    this.euler(c.yaw, c.pitch + info.G.posture, c.roll, qB); W[M.body].q.copy(qB); pB.copy(pivB); pB.x += c.x; pB.y += c.y; pB.z += c.z;
    const toBody = (v, o) => o.subVectors(v, pivB).applyQuaternion(qB).add(pB);
    const rigid = (name, parentRest, P, q) => { const w = W[M[name]]; w.p.subVectors(bones[M[name]].p, parentRest).applyQuaternion(P.q).add(P.p); w.q.copy(P.q); if (q) w.q.multiply(q); return w; };

    // head, partly stabilised against body rotation, then the neck blended between body and head
    const qH = t.qH, keep = clamp(.75 + c.st); qH.copy(qB).slerp(t.qI.identity(), keep).multiply(this.euler(c.hyaw, c.hpitch, c.hroll, t.qa));
    const head = W[M.head]; toBody(info.head, head.p); head.p.x += c.hx; head.p.y += c.hy; head.p.z += c.hz; if (c.H) head.p.copy(c.H).add(t.a.set(c.hx, c.hy, c.hz)); head.q.copy(qH);
    for (let i = 1; i <= 5; i++) { const w = W[M['neck' + i]], r = bones[M['neck' + i]].p, k = ss(0, 1, i / 6);
      toBody(r, t.a); t.b.subVectors(r, info.head).applyQuaternion(qH).add(head.p); w.p.copy(t.a).lerp(t.b, k); w.q.copy(qB).slerp(qH, k); }
    rigid('jaw', info.head, head, t.qa.setFromAxisAngle(Z, -26 * c.jaw * D2R)); rigid('beakTip', info.head, head);
    const jaw = W[M.jaw]; rigid('tongue', bones[M.jaw].p, jaw, t.qa.setFromAxisAngle(Z, 14 * c.tongue * D2R)).p.add(t.a.set(.7 * c.tongue, 0, 0).applyQuaternion(jaw.q));
    for (const T of ['L', 'R']) { const b = clamp(c['bl' + T] + (this.squint?.[T] || 0)); rigid('eye' + T, info.head, head);
      rigid('lidUp' + T, info.head, head, t.qa.setFromAxisAngle(info.lid[T], -57 * b * D2R)); rigid('lidLow' + T, info.head, head, t.qa.setFromAxisAngle(info.lid[T], 56 * b * D2R)); }

    // tail
    const tail = W[M.tail]; toBody(bones[M.tail].p, tail.p); tail.q.copy(qB).multiply(this.euler(c.ty, -c.tp - info.G.tailUp, c.tr, t.qa));
    for (const f of info.tail) { const m = this.mods[f.name], w = W[f.bi];
      w.p.subVectors(f.piv, bones[M.tail].p).applyQuaternion(tail.q).add(tail.p);
      w.q.copy(tail.q).multiply(t.qa.setFromAxisAngle(info.tailN, (c.fan * 46 * f.c * (f.row ? .6 : 1) + (m?.turn || 0)) * D2R)).multiply(t.qb.setFromAxisAngle(Z, -(c.ruff * 14 * hash(f.id) * (f.row ? 1 : .3) + (m?.lift || 0)) * D2R)); }

    // wings
    for (const [T, sd] of [['R', 1], ['L', -1]]) {
      const s = clamp(c['f' + T]), fl = -c['fl' + T] * sd * D2R, be = -c['be' + T] * sd * D2R, wr = -c['wr' + T] * sd * D2R, sw = c['sw' + T] * sd * D2R, tw = c['tw' + T] * D2R;
      const hand = info.arm.find(a => a.sd === sd && a.hand), sh = t.h.set(3.6, 15.4, 3.2 * sd);
      const place = (o, w, isFeather) => {
        const e = ss(0, 1, clamp(s * 1.35 - o.lag * .35)), m = this.mods[o.name], p = t.a.copy(o.piv).lerp(o.sp, e), q = t.qa.identity().slerp(o.q, e);
        if (isFeather) {
          const lift = c.ruff * (10 + 22 * hash(o.id)) * (1 - .75 * e) * (o.row ? 1 : .25) + (m?.lift || 0); // tip up, about the quill
          t.qb.setFromAxisAngle(o.lat, lift * D2R); q.multiply(t.qb); if (m?.turn) q.multiply(t.qb.setFromAxisAngle(o.n0, m.turn * D2R));
          p.addScaledVector(o.n0, c.puff * .7 * (1 - e));
        }
        if (e > 0) {
          if (o.hand) { const wp = t.b.copy(hand.piv).lerp(hand.sp, e); p.sub(wp); q.premultiply(t.qb.setFromAxisAngle(X, be * e * (.5 + .7 * o.lag)));
            p.applyQuaternion(t.qb.setFromAxisAngle(X, be * e * .5)); t.qb.setFromAxisAngle(Y, wr * 72 * e * (1 - .12 * o.lag)); p.applyQuaternion(t.qb).add(wp); q.premultiply(t.qb); }
          t.qc.setFromAxisAngle(X, fl * e).multiply(t.qb.setFromAxisAngle(Y, sw * e)).multiply(t.qb.setFromAxisAngle(Z, tw * e * (.4 + .6 * (o.hand || 0))));
          p.sub(sh).applyQuaternion(t.qc).add(sh); q.premultiply(t.qc);
        }
        toBody(p, w.p); w.q.copy(qB).multiply(q); w.s = o.row === 8 ? Math.max(.01, ss(.6, .92, s)) : 1; // the lining only shows on an open wing
      };
      for (const f of info.feathers) if (f.sd === sd) place(f, W[f.bi], true);
      for (const a of info.arm) if (a.sd === sd) place(a, W[a.bi], false);
    }
    for (const f of info.scap) { const w = W[f.bi], m = this.mods[f.name]; t.a.copy(f.piv); t.a.y += c.puff * .6; t.a.z += c.puff * .4 * f.sd; toBody(t.a, w.p);
      w.q.copy(qB).multiply(t.qa.setFromAxisAngle(Z, -(c.ruff * (8 + 18 * hash(f.id)) + (m?.lift || 0)) * D2R)); }

    // legs: the foot goes to its target, the ankle bends backwards
    for (const T of ['L', 'R']) {
      const L = info.leg[T], H = toBody(L.hip, t.a), F = t.b.copy(L.ft), g = k => c[k + T];
      F.x += g('px'); F.y += g('py'); F.z += g('pz');
      if (c.air > 0) F.lerp(toBody(F, t.c), clamp(c.air));
      const tu = clamp(g('tu')); if (tu > 0) F.lerp(toBody(t.d.set(-5.6, 6.1, 1.7 * L.sd), t.c), tu);
      const u = t.c.subVectors(F, H), full = L.l1 + L.l2 - .02; let d = u.length(); u.divideScalar(d);
      if (d > full || d < L.l1 - L.l2 + .3) { d = clamp(d, L.l1 - L.l2 + .3, full); F.copy(H).addScaledVector(u, d); }
      const a = (d * d + L.l1 * L.l1 - L.l2 * L.l2) / (2 * d), h = Math.sqrt(Math.max(0, L.l1 * L.l1 - a * a));
      const back = t.d.set(-1, -.12, 0).applyQuaternion(qB); back.addScaledVector(u, -back.dot(u)).normalize();
      const A = t.e.copy(H).addScaledVector(u, a).addScaledVector(back, h);
      const aim = (name, from, to, r0, r1) => { const w = W[M[name + T]]; w.p.copy(from); t.f.subVectors(r1, r0).normalize().applyQuaternion(qB); t.g.subVectors(to, from).normalize(); w.q.setFromUnitVectors(t.f, t.g).multiply(qB); return w; };
      aim('tibia', H, A, L.hip, L.ank); const ta = aim('tarsus', A, F, L.ank, L.ft);
      const ft = W[M['foot' + T]]; ft.p.copy(F); ft.q.identity().slerp(qB, clamp(Math.max(c.air, tu)));
      ft.q.multiply(this.euler(g('pw'), g('pp') - 105 * tu, 0, t.qa));
      const cu = g('cu') + .75 * tu, te = g('te'), sp = g('ts');
      L.toes.forEach((o, i) => { const hal = i === 3, k = o.k ||= ['a', 'b', 'c'].map(x => M[o.nm + x + T]), side = [0, 1, -1, 0][i] * L.sd;
        let P = ft, pr = L.ft; [[-48 * cu + (hal ? -te * .35 : te), 1], [-62 * cu + (hal ? 0 : -te * .25), 0], [-30 * cu, 0]].forEach(([ang, base], j) => {
          const w = W[k[j]], r = bones[k[j]].p; w.p.subVectors(r, pr).applyQuaternion(P.q).add(P.p); w.q.copy(P.q);
          if (base && side) w.q.multiply(t.qb.setFromAxisAngle(Y, -side * (sp * 14 - cu * 16) * D2R)); w.q.multiply(t.qb.setFromAxisAngle(o.ax, ang * D2R)); P = w; pr = r; }); });
      if (T === 'R') for (const n of ['legRing', 'string']) rigid(n, L.ank, ta);
    }
    this.write();
  }
  write() { // world deltas -> local transforms
    const { bones, W, t } = this, src = this.info.bones;
    for (let i = 0; i < bones.length; i++) { const w = W[i], b = bones[i], pr = src[i].parent, m = this.mods[src[i].name];
      if (pr < 0) { b.position.copy(w.p); b.quaternion.copy(w.q); } else { const P = W[pr]; t.qa.copy(P.q).invert(); b.position.subVectors(w.p, P.p).applyQuaternion(t.qa); b.quaternion.copy(t.qa).multiply(w.q); }
      if (m?.yaw) b.quaternion.multiply(t.qa.setFromAxisAngle(Y, m.yaw * D2R));
      if (m?.sv) b.scale.set(...m.sv); else b.scale.setScalar((m?.s ?? 1) * (w.s ?? 1)); }
  }
}
window.PigeonRig = { Rig, KEYS, zero };
})();
