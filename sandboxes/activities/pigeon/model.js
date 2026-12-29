// Pigeon geometry and skeleton. Units: cm. x = forward, y = up, z = the bird's right.
// Every bone has an identity rest rotation, so a pose is a world-space delta per bone.
(() => {
const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const lerp = (a, b, t) => a + (b - a) * t;
const ss = (a, b, x) => { x = clamp((x - a) / (b - a)); return x * x * (3 - 2 * x); };
const hash = n => { const s = Math.sin(n * 127.1 + 311.7) * 43758.5453; return s - Math.floor(s); };
const D2R = Math.PI / 180;

// Catmull-Rom through equally spaced rows of numbers.
function curve(rows, x) {
  x = clamp(x, 0, rows.length - 1);
  const i = Math.min(Math.floor(x), rows.length - 2), t = x - i;
  const p0 = rows[Math.max(i - 1, 0)], p1 = rows[i], p2 = rows[i + 1], p3 = rows[Math.min(i + 2, rows.length - 1)];
  return p1.map((_, k) => .5 * (2 * p1[k] + (p2[k] - p0[k]) * t + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t * t + (3 * p1[k] - p0[k] - 3 * p2[k] + p3[k]) * t * t * t));
}
const line = (rows, x) => { x = clamp(x, 0, rows.length - 1); const i = Math.min(Math.floor(x), rows.length - 2); return rows[i].map((v, k) => lerp(v, rows[i + 1][k], x - i)); };

const GROUP = { body: 0, thigh: 1, primary: 2, secondary: 3, greater: 4, median: 5, lesser: 6, primCov: 7, alula: 8, scapular: 9, lining: 10,
  tail: 11, tailUp: 12, tailUnder: 13, foot: 14, claw: 15, beak: 16, cere: 17, eye: 18, lid: 19, tongue: 20, arm: 21, crest: 22, muff: 23, ring: 24, string: 25, down: 26 };

const SHAPE = { size: 1, bodyW: 1, bodyD: 1, neckLen: 1, neckW: 1, headS: 1, beakL: 1, beakW: 1, cere: 1, eyeRing: 1, tailL: 1, tailN: 12,
  tailFan: 9, tailUp: 0, wingL: 1, legL: 1, crest: 0, muff: 0, posture: 0, thin: 0, featherW: 1, beakH: 1, hook: 1, down: 0, downL: 1 };

// Side silhouette: dorsal x,y, ventral x,y, half width. Tail root to bill root.
const STATIONS = [
  [-10.4, 9.55, -10.3, 8.75, .75], [-9.0, 10.55, -8.8, 7.75, 1.9], [-6.6, 12.35, -6.0, 6.75, 3.25], [-3.6, 14.35, -2.8, 6.1, 4.25],
  [-.8, 16.0, .8, 6.2, 4.75], [1.8, 17.2, 4.3, 7.4, 4.75], [3.5, 18.3, 7.0, 9.8, 4.2], [4.45, 19.6, 8.25, 12.6, 3.4],
  [4.7, 21.1, 8.5, 15.5, 2.85], [4.7, 22.6, 8.15, 18.2, 2.25], [4.8, 24.0, 7.95, 20.4, 1.78], [5.4, 25.15, 7.9, 21.85, 1.42],
  [6.5, 25.95, 8.25, 22.75, 1.3], [7.75, 26.1, 8.8, 23.2, 1.22], [8.85, 25.7, 9.35, 23.45, .98], [9.6, 25.05, 9.8, 23.65, .66], [10.05, 24.65, 10.05, 23.95, .34]];

// Surface the folded wing lies on: x, centre y, half height, half width.
const SHIELD = [[7.4, 13.3, 2.0, 3.5], [5.4, 13.0, 3.9, 4.6], [3, 12.4, 4.8, 5.1], [0, 11.7, 4.95, 5.2], [-3, 10.95, 4.35, 4.85], [-6, 10.2, 3.35, 3.95],
  [-9, 9.45, 2.35, 2.95], [-12, 8.45, 1.55, 2.2], [-15, 7.55, 1.1, 1.65], [-18, 6.6, .85, 1.25]];

class Builder {
  constructor() { this.parts = []; this.bones = []; this.map = {}; this.nv = 0; }
  bone(name, parent, p) { const b = { name, parent: parent == null ? -1 : this.map[parent], p: p.clone(), i: this.bones.length }; this.map[name] = b.i; this.bones.push(b); return b.i; }
  // fn(u,v) -> {p, A:[group,a,b,id], B:[4], w:[[bone,weight]..], m:[puff,crop,thin]}. Normal faces dU x dV unless flip.
  grid(nu, nv, w, h, fn, { closed = false, flip = false, density = 1 } = {}) {
    const vs = [];
    for (let j = 0; j <= nv; j++) for (let i = 0; i <= nu; i++) { const u = i / nu, v = j / nv, o = fn(u, v); o.u = u; o.v = v; vs.push(o); }
    const at = (i, j) => vs[j * (nu + 1) + i], a = V(), b = V();
    for (let j = 0; j <= nv; j++) for (let i = 0; i <= nu; i++) {
      const o = at(i, j);
      const i0 = closed ? (i === 0 ? nu - 1 : i - 1) : Math.max(i - 1, 0), i1 = closed ? (i === nu ? 1 : i + 1) : Math.min(i + 1, nu);
      a.subVectors(at(i1, j).p, at(i0, j).p); b.subVectors(at(i, Math.min(j + 1, nv)).p, at(i, Math.max(j - 1, 0)).p);
      o.n = V().crossVectors(a, b); if (flip) o.n.negate();
      if (o.n.length() < 1e-7) o.n.set(0, 0, 0); else o.n.normalize();
    }
    for (const [j, k] of [[0, 1], [nv, nv - 1]]) if (at(1, j).n.lengthSq() === 0) { // pole rows
      const s = V(); for (let i = 0; i < nu; i++) s.add(at(i, k).n); s.normalize();
      for (let i = 0; i <= nu; i++) at(i, j).n.copy(s);
    }
    this.parts.push({ nu, nv, w, h, vs, flip, density, base: this.nv }); this.nv += vs.length;
  }
  tube(nu, nv, w, h, path, extra, opt) { // path(v) -> {c, x, y, rx, ry}; the ring runs x -> y
    this.grid(nu, nv, w, h, (u, v) => {
      const k = path(v), t = u * Math.PI * 2, ca = Math.cos(t), sa = Math.sin(t);
      return { p: k.c.clone().addScaledVector(k.x, k.rx * ca).addScaledVector(k.y, (k.shape ? k.shape(sa) : sa) * k.ry), ...extra(u, v) };
    }, { closed: true, ...opt });
  }
  pack() { // shelf packing into the unit square, returns the square's side in cm
    const order = [...this.parts].sort((a, b) => b.h * b.density - a.h * a.density), G = .16;
    const fits = S => { let x = 0, y = 0, row = 0; for (const p of order) { const w = p.w * p.density + G, h = p.h * p.density + G; if (w > S) return false; if (x + w > S) { x = 0; y += row; row = 0; } p.x = x; p.y = y; x += w; row = Math.max(row, h); if (y + row > S) return false; } return true; };
    let lo = 10, hi = 400; for (let i = 0; i < 24; i++) { const m = (lo + hi) / 2; fits(m) ? hi = m : lo = m; } fits(hi); return hi;
  }
  geometry() {
    const S = this.pack(), n = this.nv, g = new THREE.BufferGeometry(), f = k => new Float32Array(n * k);
    const pos = f(3), nor = f(3), uv = f(2), A = f(4), B = f(4), si = new Uint16Array(n * 4), sw = f(4), morph = [f(3), f(3), f(3)], idx = [];
    const same = (x, y) => pos[x * 3] === pos[y * 3] && pos[x * 3 + 1] === pos[y * 3 + 1] && pos[x * 3 + 2] === pos[y * 3 + 2];
    for (const p of this.parts) {
      p.vs.forEach((o, k) => {
        const q = p.base + k;
        pos.set([o.p.x, o.p.y, o.p.z], q * 3); nor.set([o.n.x, o.n.y, o.n.z], q * 3);
        uv.set([(p.x + .08 + o.u * p.w * p.density) / S, (p.y + .08 + o.v * p.h * p.density) / S], q * 2);
        A.set(o.A, q * 4); B.set(o.B || [0, 0, p.w, p.h], q * 4);
        let s = 0; o.w.forEach(w => s += w[1]); o.w.forEach(([b, w], i) => { si[q * 4 + i] = b; sw[q * 4 + i] = w / s; });
        if (o.m) o.m.forEach((v, i) => morph[i].set([v.x, v.y, v.z], q * 3));
      });
      const R = p.nu + 1;
      for (let j = 0; j < p.nv; j++) for (let i = 0; i < p.nu; i++) {
        const a = p.base + j * R + i;
        for (const [x, y, z] of [[a, a + 1, a + R + 1], [a, a + R + 1, a + R]]) {
          if ((j === 0 || j === p.nv - 1) && (same(x, y) || same(y, z) || same(x, z))) continue;
          p.flip ? idx.push(x, z, y) : idx.push(x, y, z);
        }
      }
    }
    const set = (k, a, s) => g.setAttribute(k, new THREE.BufferAttribute(a, s));
    set('position', pos, 3); set('normal', nor, 3); set('uv', uv, 2); set('aA', A, 4); set('aB', B, 4); set('skinIndex', si, 4); set('skinWeight', sw, 4);
    g.morphAttributes.position = ['puff', 'crop', 'thin'].map((name, i) => { const a = new THREE.BufferAttribute(morph[i], 3); a.name = name; return a; });
    g.morphTargetsRelative = true; g.setIndex(idx);
    return { geometry: g, atlasCm: S, tris: idx.length / 3 };
  }
}

function build(shape = {}) {
  const G = { ...SHAPE, ...shape }, B = new Builder(), info = { G, feathers: [], scap: [], tail: [], arm: [], leg: {}, extraLeg: (G.legL - 1.2) * 5 };

  // ---- body silhouette with the shape parameters applied
  const neckShift = i => { const k = ss(6.2, 11, i) * (G.neckLen - 1.22) * 7; return [k * .12, k]; };
  const headPivot = V(7.0, 23.9, 0), hs = G.headS;
  const headXf = p => { const [dx, dy] = neckShift(16); return V((p.x - headPivot.x) * hs + headPivot.x + dx, (p.y - headPivot.y) * hs + headPivot.y + dy, p.z * hs); };
  const ST = STATIONS.map((r, i) => {
    let [tx, ty, bx, by, w] = r;
    if (i >= 11) { const a = headXf(V(tx, ty)), b = headXf(V(bx, by)); return [a.x, a.y, b.x, b.y, w * hs]; }
    const trunk = 1 - ss(6, 8, i), cx = (tx + bx) / 2, cy = (ty + by) / 2, nk = lerp(1, G.neckW, ss(5.5, 8.5, i));
    const d = lerp(1, G.bodyD, trunk) * nk;
    tx = cx + (tx - cx) * d; ty = cy + (ty - cy) * lerp(1, d, .45); bx = cx + (bx - cx) * d; by = cy + (by - cy) * d; w *= lerp(1, G.bodyW, trunk) * nk;
    const [dx, dy] = neckShift(i); return [tx + dx, ty + dy, bx + dx, by + dy, w];
  });
  const surf = (i, th) => { // th: 0 dorsal, +-PI ventral
    const [tx, ty, bx, by, w] = curve(ST, i), c = Math.cos(th), s = Math.sin(th);
    return V((tx + bx) / 2 + (tx - bx) / 2 * c, (ty + by) / 2 + (ty - by) / 2 * c, w * s);
  };
  const surfN = (i, th) => { const e = .02, a = surf(i, th + e).sub(surf(i, th - e)), b = surf(Math.min(i + e, 16), th).sub(surf(Math.max(i - e, 0), th)); return a.cross(b).normalize(); };
  const centre = i => { const r = curve(ST, i); return V((r[0] + r[2]) / 2, (r[1] + r[3]) / 2); };

  // ---- main bones
  B.bone('body', null, V(0, 11, 0));
  const neckAt = [6.4, 7.4, 8.4, 9.4, 10.3], headP = headXf(headPivot);
  neckAt.forEach((s, i) => B.bone('neck' + (i + 1), i ? 'neck' + i : 'body', centre(s)));
  B.bone('head', 'neck5', headP);
  B.bone('tail', 'body', V(-9.4, 9.2, 0));
  const chain = [[5.2, 'body'], ...neckAt.map((s, i) => [s, 'neck' + (i + 1)]), [11.2, 'head']];
  const bodyW = i => {
    if (i < 1.6) { const t = ss(0, 1.6, i); return [[B.map.tail, 1 - t], [B.map.body, t]]; }
    for (let k = 0; k < chain.length - 1; k++) if (i < chain[k + 1][0]) { const t = clamp((i - chain[k][0]) / (chain[k + 1][0] - chain[k][0])); return [[B.map[chain[k][1]], 1 - t], [B.map[chain[k + 1][1]], t]]; }
    return [[B.map.head, 1]];
  };

  // ---- body skin: rings spaced by arc length, feather rows counted for the painter
  const FINE = 400, cum = [0], rowCum = [0], uvCum = [0], cols = [];
  const rowLen = i => lerp(lerp(.8, .5, ss(5.5, 9, i)), .2, ss(9.5, 11.6, i));
  for (let k = 1; k <= FINE; k++) {
    const i = k / FINE * 16, ds = centre(i).distanceTo(centre(i - 16 / FINE)) + .02;
    cum.push(cum[k - 1] + ds * lerp(1, 1.7, ss(9, 12, i))); rowCum.push(rowCum[k - 1] + ds / rowLen(i)); uvCum.push(uvCum[k - 1] + ds * lerp(1, 2.1, ss(9, 12, i)));
  }
  const find = (arr, x) => { let a = 0, b = FINE; while (b - a > 1) { const m = (a + b) >> 1; arr[m] <= x ? a = m : b = m; } return (a + clamp((x - arr[a]) / (arr[b] - arr[a]))) * 16 / FINE; };
  const sample = (arr, i) => { const f = clamp(i / 16) * FINE, k = Math.min(Math.floor(f), FINE - 1); return lerp(arr[k], arr[k + 1], f - k); };
  const circ = i => { const r = curve(ST, i), h = Math.hypot(r[0] - r[2], r[1] - r[3]) / 2; return Math.PI * 2 * Math.sqrt((h * h + r[4] * r[4]) / 2); };
  for (let r = 0; r < 128; r++) { const i = find(rowCum, Math.min(r, rowCum[FINE])); cols.push(Math.max(5, Math.round(circ(i) / (rowLen(i) * 1.45)))); }
  const RINGS = 124, SEG = 96, eyeAt = [1, -1].map(sd => surf(13.35, sd * 77 * D2R));
  const station = v => v <= 0 ? 0 : v >= 1 ? 16 : find(cum, v * cum[FINE]);
  B.grid(SEG, RINGS + 2, 30, uvCum[FINE], (u, v) => {
    const j = Math.round(v * (RINGS + 2)), i = station((j - 1) / RINGS), th = (u - .5) * Math.PI * 2;
    const p = j === 0 || j === RINGS + 2 ? centre(i) : surf(i, th), n = surfN(clamp(i, .05, 15.95), th), t = Math.abs(th) / Math.PI;
    const trunk = 1 - ss(5, 7, i), neck = ss(5, 7, i) * (1 - ss(10, 11.5, i)), end = ss(0, 1.5, i), m = amt => n.clone().multiplyScalar(amt);
    const lean = -.9 * trunk * end * ss(.35, .7, t) * (1 - ss(.9, 1, t));
    const clear = ss(.5 * hs, 1.5 * hs, Math.min(p.distanceTo(eyeAt[0]), p.distanceTo(eyeAt[1]))); // puffed feathers stay clear of the eyes
    p.addScaledVector(n, G.thin * lean);
    return { p, A: [GROUP.body, u * 2 - 1, v, 1], B: [i, t, sample(rowCum, i), u], w: bodyW(i),
      m: [m(end * (trunk * .95 + neck + ss(10, 11.5, i) * (1 - ss(13, 15, i)) * .3 * clear)), m(2.3 * Math.exp(-(((i - 8.0) / 1.7) ** 2)) * ss(.25, .75, t) + .35 * neck), m(lean)] };
  }, { closed: true });
  info.cols = cols;

  // ---- feathers
  let fid = 10;
  const outline = (b, tip) => ss(-.06, .2, b) * (b > tip ? Math.sqrt(Math.max(0, 1 - ((b - tip) / (1 - tip)) ** 2)) : 1);
  // path(b, lateral) -> point. Each feather normally gets its own bone at the quill.
  function feather(name, parent, group, path, len, wid, { nu = 4, nv = 6, lead = 1, trail = 1, tip = .72, row = 0, s = 0, density = 1, bone = true, w = null, side = 1 }) {
    const id = fid++, piv = path(0, 0), bi = bone ? B.bone(name, parent, piv) : -1;
    B.grid(nu, nv, wid * (lead + trail) / 2, len, (u, v) => {
      const a = u * 2 - 1, b = v * .985 + .008, o = outline(b, tip) * wid / 2 * (a > 0 ? lead : trail);
      return { p: path(b, a * o), A: [group, a, v, id], B: [s, row, len, wid * side], w: w || [[bi, 1]] };
    }, { density, flip: side > 0 });
    return { name, bi, id, group, row, s, len, piv, sd: side };
  }

  // Folded wing shield
  const Sx = (x, ph) => { const k = x > 5.4 ? line(SHIELD, (7.4 - x) / 2) : x > 3 ? line(SHIELD, 1 + (5.4 - x) / 2.4) : line(SHIELD, 2 + (3 - x) / 3), w = lerp(1, G.bodyW, .9), d = lerp(1, G.bodyD, .5);
    return { p: V(x - .24 * k[2] * Math.cos(ph), k[1] + k[2] * d * Math.cos(ph), k[3] * w * Math.sin(ph)), r: (k[2] * d + k[3] * w) / 2 }; };
  const Sn = (x, ph) => { const e = .05, a = Sx(x, ph + e).p.sub(Sx(x, ph - e).p), b = Sx(x + e, ph).p.sub(Sx(x - e, ph).p); return a.cross(b).normalize(); };
  const Ssm = (x, ph) => { const p = V(), n = V(); for (const d of [-.9, -.45, 0, .45, .9]) { p.add(Sx(x + d, ph).p); n.add(Sn(x + d, ph)); } return { p: p.multiplyScalar(.2), n: n.normalize() }; };
  const foldPath = (x0, ph0, ph1, len, h0, h1, shingle) => (b, lat) => {
    const x = x0 - b * len, ph = lerp(ph0, ph1, b) * D2R, q = Ssm(x, ph + lat / Math.max(Sx(x, ph).r, 1.7));
    return q.p.addScaledVector(q.n, lerp(h0, h1, ss(0, .45, b)) - lat * shingle);
  };
  // Spread wing planform (right side). q runs along the inner wing, k along the hand.
  const WL = G.wingL, wz = z => 3 + (z - 3) * WL, wp = r => V(r[0], r[1], wz(r[2]));
  const quillIn = q => wp(line([[.2, 15.8, 4.2], [-.1, 15.95, 7.2], [1.9, 16.15, 10.4], [4.0, 16.3, 13.6]], q * 3));
  const leadIn = q => wp(curve([[4.6, 15.5, 4.2], [6.0, 15.9, 7.4], [6.5, 16.1, 10.8], [6.1, 16.3, 14.2]], q * 3));
  const quillOut = k => wp(line([[4.2, 16.3, 13.9], [4.1, 16.3, 16.6], [2.9, 16.25, 19.2]], k * 2));
  const leadOut = k => wp(line([[6.1, 16.3, 14.2], [5.5, 16.3, 17.2], [3.7, 16.25, 20.1]], k * 2));
  const dirIn = q => V(-1, -.05, lerp(-.06, .34, q)).normalize();
  const dirOut = k => { const a = lerp(20, 78, k ** .85) * D2R; return V(-Math.cos(a), -.03, Math.sin(a)); };

  function wingFeather(name, group, fold, spread, len, wid, opt) { // right side built explicitly, left side mirrored
    const path = foldPath(...fold), p0 = path(0, 0), d0 = path(.55, 0).sub(p0).normalize();
    const n0 = Sn(fold[0] - .5 * len, (fold[1] + fold[2]) / 2 * D2R); n0.addScaledVector(d0, -n0.dot(d0)).normalize();
    const d1 = spread.d, n1 = V(0, 1, 0); n1.addScaledVector(d1, -n1.dot(d1)).normalize();
    const M = (d, n) => new THREE.Matrix4().makeBasis(d, n, V().crossVectors(d, n));
    const q = new THREE.Quaternion().setFromRotationMatrix(M(d1, n1).multiply(M(d0, n0).transpose())), lat = V().crossVectors(d0, n0);
    for (const sd of [1, -1]) {
      const mir = p => { p.z *= sd; return p; };
      const f = feather(name + (sd > 0 ? 'R' : 'L'), 'body', group, (b, l) => mir(path(b, l)), len, wid, { ...opt, side: sd });
      Object.assign(f, { q: new THREE.Quaternion(q.x * sd, q.y * sd, q.z, q.w), sp: mir(spread.p.clone()), lat: V(lat.x * sd, lat.y * sd, lat.z), n0: mir(n0.clone()), hand: opt.hand || 0, lag: opt.lag || 0 });
      info.feathers.push(f);
    }
  }
  const FW = G.featherW, up = (p, h) => p.clone().add(V(0, h, 0));
  for (let i = 0; i < 10; i++) { const k = i / 9, len = lerp(11.4, 16.9, k ** .9) * lerp(1, WL, .8);
    wingFeather('primary' + (i + 1), GROUP.primary, [lerp(4.6, 1.4, k), lerp(96, 102, k), lerp(60, 70, k), len, lerp(-.1, -.2, k), lerp(.02, -.24, k), .02],
      { p: up(quillOut(k), -.02 * i), d: dirOut(k) }, len, lerp(2.5, 1.9, k), { nv: 13, lead: lerp(.75, .42, k), trail: lerp(1.25, 1.35, k), tip: lerp(.78, .68, k), s: .55 + .45 * k, row: 0, hand: 1, lag: k }); }
  for (let i = 0; i < 12; i++) { const q = i / 11, len = lerp(10.4, 9.6, q) * (i === 0 ? .86 : 1);
    wingFeather('secondary' + (i + 1), GROUP.secondary, [lerp(-8.9, -5.2, q) + len, lerp(26, 82, q), lerp(27, 76, q), len, -.12, lerp(.16, .06, q), .07],
      { p: up(quillIn(q), .02), d: dirIn(q) }, len, lerp(3.0, 2.4, q) * FW, { nv: 10, lead: .8, trail: 1.2, tip: .8, s: .55 * q, row: 1, lag: .3 * q }); }
  const cover = (nm, group, n, len, wid, c, tipA, tipB, phA, phB, h, row, lift) => { for (let i = 0; i < n; i++) {
    const q = (i + .5 * (row % 2)) / (n - .5), l = len * (1 + .08 * (hash(i * 7 + row) - .5));
    wingFeather(nm + (i + 1), group, [lerp(tipA, tipB, q) + l, lerp(phA, phB, q), lerp(phA + 2, phB - 3, q), l, h - .32, h, .075],
      { p: up(leadIn(q).lerp(quillIn(q), c), lift), d: dirIn(q).add(V(0, -.05, 0)).normalize() }, l, wid * FW, { nv: 5, tip: .55, s: .55 * q, row, density: 1.15, lag: .2 * q }); } };
  cover('greater', GROUP.greater, 11, 5.6, 2.15, .92, -5.2, -1.4, 27, 90, .24, 2, .16);
  cover('median', GROUP.median, 10, 4.0, 1.95, .66, -2.3, .9, 26, 96, .32, 3, .32);
  cover('lesserA', GROUP.lesser, 9, 3.3, 1.9, .48, -.4, 2.0, 25, 100, .39, 4, .46);
  cover('lesserB', GROUP.lesser, 9, 3.0, 1.85, .30, 1.2, 3.2, 26, 103, .44, 5, .52);
  cover('lesserC', GROUP.lesser, 8, 2.7, 1.8, .14, 2.7, 4.3, 28, 104, .47, 6, .46);
  cover('lesserD', GROUP.lesser, 8, 2.4, 1.75, .0, 3.9, 5.2, 34, 106, .47, 7, .28);
  for (let i = 0; i < 9; i++) { const k = i / 8;
    wingFeather('primCovert' + (i + 1), GROUP.primCov, [lerp(6.0, 4.6, k), lerp(94, 106, k), lerp(86, 92, k), 5.2, -.25, .09, .03], { p: up(leadOut(k).lerp(quillOut(k), .8), .12), d: dirOut(k * .97) }, 5.2, 1.6, { nv: 5, s: .55 + .45 * k, row: 2, hand: 1, lag: k, density: 1.1 }); }
  for (let i = 0; i < 7; i++) { const k = i / 6;
    wingFeather('handCovert' + (i + 1), GROUP.lesser, [lerp(6.6, 5.6, k), lerp(92, 112, k), lerp(90, 106, k), 2.9, -.25, .16, .03], { p: up(leadOut(k), .1), d: dirOut(k * .8) }, 2.9, 1.8, { nv: 4, tip: .55, s: .55 + .45 * k, row: 4, hand: 1, lag: k, density: 1.1 }); }
  for (let i = 0; i < 3; i++) { const l = 4.6 - i * .8;
    wingFeather('alula' + (i + 1), GROUP.alula, [6.2, 101 - i * 3, 98 - i * 3, l, -.2, .16 + .03 * i, .03], { p: up(leadOut(.06), .1 + .03 * i), d: V(-.5, .02, .866) }, l, 1.0, { nv: 5, lead: .6, s: .6, row: 3, hand: 1 }); }
  for (let i = 0; i < 9; i++) { const q = i / 8; // white underwing lining
    wingFeather('lining' + (i + 1), GROUP.lining, [lerp(-2.4, -.4, q) + 7.4, lerp(34, 82, q), lerp(34, 78, q), 7.4, -.4, -.34, 0], { p: up(leadIn(q).lerp(quillIn(q), .25), -.42), d: dirIn(q).add(V(0, .06, 0)).normalize() }, 7.4, 2.4, { nv: 5, tip: .6, s: .55 * q, row: 8 }); }
  for (let i = 0; i < 8; i++) { const k = i / 7;
    wingFeather('handLining' + (i + 1), GROUP.lining, [lerp(6, 4.6, k), lerp(88, 100, k), lerp(80, 90, k), 5.2, -.4, -.36, 0], { p: up(leadOut(k).lerp(quillOut(k), .45), -.3), d: dirOut(k * .92) }, 5.2, 2.0, { nv: 4, tip: .6, s: .55 + .45 * k, row: 8, hand: 1, lag: k }); }
  // Scapulars stay with the body and hide the wing root.
  for (const sd of [1, -1]) for (let r = 0; r < 2; r++) for (let i = 0; i < 6; i++) {
    const l = 4.8 - r * .7, x0 = lerp(2.2, -.4, i / 5) + r * 3.2, ph = lerp(33, 9, i / 5) - r * 2, path = foldPath(x0, ph + 4, ph, l, -.1, .36 + .07 * r, .06);
    info.scap.push(feather('scapular' + (r * 6 + i + 1) + (sd > 0 ? 'R' : 'L'), 'body', GROUP.scapular, (b, a) => { const p = path(b, a); p.z *= sd; return p; }, l, 2.1 * FW, { nv: 5, tip: .55, s: i / 5, row: r, side: sd, density: 1.1 })); }

  // Arm under the coverts
  const armF = [V(4.3, 14.6, 3.2), V(-1.3, 12.4, 3.9), V(5.6, 12.2, 4.0), V(1.4, 11.2, 4.3)], armS = [V(3.6, 15.4, 3.2), V(.9, 15.7, wz(7.6)), V(5.0, 16.1, wz(14)), V(3.3, 16.1, wz(19.6))];
  for (const sd of [1, -1]) {
    const T = sd > 0 ? 'R' : 'L', names = ['humerus', 'ulna', 'hand'], mir = p => V(p.x, p.y, p.z * sd), F = armF.map(mir), Sp = armS.map(mir);
    names.forEach((n, i) => { const bi = B.bone(n + T, i ? names[i - 1] + T : 'body', F[i]);
      info.arm.push({ bi, sd, piv: F[i], sp: Sp[i], q: new THREE.Quaternion().setFromUnitVectors(F[i + 1].clone().sub(F[i]).normalize(), Sp[i + 1].clone().sub(Sp[i]).normalize()), hand: i === 2 ? 1 : 0, lag: i * .2 }); });
    const seg = v => { const x = Math.min(v * 3, 2.9999), i = Math.floor(x); return [i, x - i]; };
    B.tube(8, 15, 4, 18, v => { const [i, t] = seg(v), d = F[i + 1].clone().sub(F[i]).normalize(), y = V().crossVectors(d, V(0, 1, 0)).normalize(), e = v > .99 ? .1 : 1;
      return { c: F[i].clone().lerp(F[i + 1], t), x: V().crossVectors(y, d).normalize(), y, rx: lerp(.62, .2, v) * e, ry: lerp(.75, .25, v) * e }; },
      (u, v) => { const [i, t] = seg(v), k = i && t < .2 ? .5 - t * 2.5 : 0; return { A: [GROUP.arm, u * 2 - 1, v, 2], w: [[B.map[names[i] + T], 1 - k], [B.map[names[Math.max(i - 1, 0)] + T], k]] }; }, { density: .4 });
  }

  // ---- tail: rest direction slopes down along the back
  const TD = V(-.962, -.273, 0), TN = V(-.273, .962, 0), nT = G.tailN, TR = V(-9.3, 9.2, 0), TL = 11.6 * G.tailL;
  info.tailN = TN;
  const tailPath = (ang, len, h0, h1, droop, off) => (b, lat) => {
    const c = Math.cos(ang * D2R), s = Math.sin(ang * D2R), d = V(TD.x * c, TD.y * c, s), l = V(-TD.x * s, -TD.y * s, c);
    const p = TR.clone().addScaledVector(d, b * len + .4).addScaledVector(l, lat); p.z += off; const z2 = p.z * p.z;
    return p.addScaledVector(TN, lerp(h0, h1, ss(0, .4, b)) - droop * b * b - .045 * z2 / (1 + .05 * z2)); };
  const tailRow = (nm, group, n, len, wid, fan, h0, h1, step, row, o) => { for (let i = 0; i < n; i++) {
    const c = i / (n - 1) * 2 - 1, l = len * (1 - .05 * c * c);
    const f = feather(nm + (i + 1), 'tail', group, tailPath(c * fan, l, h0, h1 - Math.abs(c) * step, .25, c * .9 * Math.min(1, 12 / n)), l, wid, { nv: 11, lead: c > 0 ? .8 : 1.2, trail: c > 0 ? 1.2 : .8, tip: .86, s: c, row, ...o });
    f.c = c; info.tail.push(f); } };
  tailRow('tail', GROUP.tail, nT, TL, 2.35 * Math.min(1, 16 / nT + .15), G.tailFan, 0, .1, .3, 0, { nu: nT > 16 ? 2 : 4 });
  tailRow('tailUpA', GROUP.tailUp, 7, 5.6, 2.1, 17, .15, .5, .2, 1, { nv: 5, tip: .55 });
  tailRow('tailUpB', GROUP.tailUp, 7, 3.7, 2.1, 24, .2, .68, .25, 2, { nv: 5, tip: .55 });
  tailRow('tailUnderA', GROUP.tailUnder, 7, 6.0, 2.1, 15, -.5, -.42, -.15, 1, { nv: 5, tip: .55 });
  tailRow('tailUnderB', GROUP.tailUnder, 7, 3.9, 2.1, 24, -.75, -.66, -.2, 2, { nv: 5, tip: .55 });

  // ---- head parts
  const H = (x, y, z = 0) => headXf(V(x, y, z)), HB = [[B.map.head, 1]], Z = V(0, 0, 1);
  const BL = 1.95 * G.beakL, BW = G.beakW, bx0 = 9.45;
  B.bone('jaw', 'head', H(8.9, 23.95)); B.bone('beakTip', 'head', H(bx0 + BL * .62, 24.05)); B.bone('tongue', 'jaw', H(9.5, 24.0));
  B.tube(18, 16, 2.6, 2.8, q => { const hook = .42 * G.hook * ss(.6, 1, q), t = Math.max(.012, Math.max(0, 1 - q) ** .62);
    return { c: H(bx0 + q * (BL + .5) - hook * .12, 24.32 - .1 * q - .22 * q * q - hook * .28), x: Z, y: V(.1, 1, 0).normalize(), rx: .42 * t * BW * hs, ry: .36 * t * hs * lerp(1, BW, .6) * G.beakH, shape: s => s < 0 ? s * .3 : s }; },
    (u, v) => ({ A: [GROUP.beak, u * 2 - 1, v, 3], w: [[B.map.beakTip, ss(.55, .72, v)], [B.map.head, 1 - ss(.55, .72, v)]] }), { density: 2.6, flip: true });
  B.tube(16, 12, 2.2, 2.4, v => { const t = Math.max(.012, (1 - v) ** .55);
    return { c: H(bx0 - .2 + v * (BL * .93 + .5), 24.25 - .12 * v - .22 * v * v), x: Z, y: V(0, 1, 0), rx: .37 * t * BW * hs, ry: .27 * t * hs * G.beakH, shape: s => s > 0 ? s * .12 : s }; },
    (u, v) => ({ A: [GROUP.beak, u * 2 - 1, v, 4], B: [1, 0, 2.2, 2.4], w: [[B.map.jaw, 1]] }), { density: 2.2, flip: true });
  B.tube(8, 7, .8, 1.2, v => ({ c: H(9.55 + v * BL * .72, 24.17 - .13 * v), x: Z, y: V(0, 1, 0), rx: .15 * Math.sin(Math.PI * (v * .9 + .1)) ** .5 * hs + .001, ry: .06 * hs * (1 - v) + .004 }),
    (u, v) => ({ A: [GROUP.tongue, u, v, 5], w: [[B.map.tongue, 1]] }), { density: 1.5, flip: true });
  const ell = (c, rx, ry, rz, tilt, nu, nv, w, h, extra, density) => B.grid(nu, nv, w, h, (u, v) => { const t = u * 2 * Math.PI, f = v * Math.PI; return { p: V(-Math.cos(f) * rx, Math.sin(f) * Math.sin(t) * ry, Math.sin(f) * Math.cos(t) * rz).applyAxisAngle(Z, tilt).add(c), ...extra(u, v) }; }, { closed: true, density, flip: true });
  info.lid = {};
  for (const sd of [1, -1]) {
    const T = sd > 0 ? 'R' : 'L', cs = G.cere * hs;
    ell(H(10.12, 24.56, .15 * sd * G.cere), .4 * cs, .17 * cs, .2 * cs, -.42, 12, 9, 1.2, .9, (u, v) => ({ A: [GROUP.cere, u * 2 - 1, v, 6 + sd], w: HB }), 2.4);
    const ei = 13.35, eth = sd * 77 * D2R, r = .37 * hs, P = surf(ei, eth), N = surfN(ei, eth), C = P.clone().addScaledVector(N, -.2 * hs);
    const F = V(1, -.15, 0); F.addScaledVector(N, -F.dot(N)).normalize(); const U = V().crossVectors(N, F).normalize(); if (U.y < 0) U.negate();
    B.bone('eye' + T, 'head', C); B.bone('lidUp' + T, 'head', C); B.bone('lidLow' + T, 'head', C);
    info.lid[T] = V().crossVectors(N, U).normalize(); // turning about this takes "outward" to "up"
    B.grid(20, 13, 1.6, 1.6, (u, v) => { const t = u * 2 * Math.PI * sd, f = v * 1.75; return { p: C.clone().addScaledVector(N, Math.cos(f) * r * 1.04).addScaledVector(F, Math.sin(f) * Math.cos(t) * r).addScaledVector(U, Math.sin(f) * Math.sin(t) * r), A: [GROUP.eye, u, f, 8 + sd], w: [[B.map['eye' + T], 1]] }; }, { closed: true, density: 3, flip: true });
    B.grid(24, 8, 2.4, .6, (u, v) => { const t = u * 2 * Math.PI * sd, f = v * 2 * Math.PI, k = (.03 + .025 * G.eyeRing) * hs, rad = (.325 + .02 * G.eyeRing) * hs + Math.cos(f) * k * 1.3;
      return { p: P.clone().addScaledVector(N, .005 + Math.sin(f) * k * .8 - .05 * Math.cos(t) ** 2 * hs).addScaledVector(F, Math.cos(t) * rad).addScaledVector(U, Math.sin(t) * rad), A: [GROUP.lid, u, v, 10 + sd], w: HB }; }, { closed: true, density: 1.6 });
    for (const [nm, dir] of [['lidUp', 1], ['lidLow', -1]]) B.grid(12, 6, 1.2, .7, (u, v) => { const be = u * Math.PI, ga = lerp(56, 150, v) * D2R * dir, R = r * 1.075;
      return { p: C.clone().addScaledVector(F, Math.cos(be) * R).addScaledVector(N, Math.sin(be) * Math.cos(ga) * R).addScaledVector(U, Math.sin(be) * Math.sin(ga) * R), A: [GROUP.lid, u, v, 12 + sd], B: [1, 0, 1.2, .7], w: [[B.map[nm + T], 1]] }; }, { density: 1.5, flip: dir * sd > 0 });
  }
  if (G.crest) for (let i = 0; i < 14; i++) { // 1 = pointed tuft, 2 = shell
    const shell = G.crest > 1, c = i / 13 * 2 - 1, i0 = shell ? 11.4 : 12.0, th = c * (shell ? 1.5 : .5), n = surfN(i0, th), o = surf(i0, th).addScaledVector(n, -.1);
    const d = n.clone().multiplyScalar(.75).add(V(-.35, .75, 0)).normalize(), s = V().crossVectors(d, V(1, .2, 0)).normalize(), L = (shell ? 1.6 : 1.8) * (1 - .35 * c * c) * hs;
    feather('', 'head', GROUP.crest, (b, l) => o.clone().addScaledVector(d, b * L).addScaledVector(s, l).add(V(.5 * b * b * (shell ? 1.1 : -.6), 0, 0)), L, .8 * hs, { nv: 4, nu: 2, tip: .5, s: c, bone: false, w: HB }); }

  for (let k = 0; k < G.down; k++) { // loose down of a growing chick
    const i = lerp(1, 12.4, hash(k + .3) ** .8), th = (hash(k + .7) * 2 - 1) * 2.6, o = surf(i, th), n = surfN(i, th), d = n.clone().addScaledVector(V(-1, .1, 0), .7 + .5 * hash(k)).normalize(), s = V().crossVectors(d, n).normalize(), L = G.downL * lerp(.7, 1.5, hash(k + .5));
    B.grid(1, 3, .1, .5, (u, v) => ({ p: o.clone().addScaledVector(d, v * L).addScaledVector(n, .35 * v * (1 - v) * L).addScaledVector(s, (u - .5) * .05 * (1.02 - v)), A: [GROUP.down, u, v, 60], w: bodyW(i) }), { density: .8 }); }

  // ---- legs
  const ex = info.extraLeg;
  for (const sd of [1, -1]) {
    const T = sd > 0 ? 'R' : 'L', hip = V(.6, 9.0, 2.35 * sd), ank = V(-1.35, 3.5 - ex * .45, 2.15 * sd), ft = V(.35, .34 - ex, 2.2 * sd);
    B.bone('tibia' + T, 'body', hip); B.bone('tarsus' + T, 'tibia' + T, ank); B.bone('foot' + T, 'tarsus' + T, ft);
    info.leg[T] = { sd, hip, ank, ft, l1: hip.distanceTo(ank), l2: ank.distanceTo(ft) };
    const wB = n => [[B.map[n], 1]], seg = (a, b, w, h, nu, nv, rad, extra, o) => { const d = b.clone().sub(a).normalize(), y = V().crossVectors(d, Z).normalize(); B.tube(nu, nv, w, h, v => { const k = rad(v); return { c: a.clone().lerp(b, v), x: Z, y, rx: k[0], ry: k[1] }; }, extra, o); };
    seg(hip.clone().add(V(.3, 1.4, -.2 * sd)), ank.clone().add(V(0, -.05, 0)), 8, 7.5, 20, 16, v => { const k = v >= 1 ? .1 : Math.max(.02, Math.sin(Math.min(1, v * 3.2 + .1) * Math.PI / 2)) * lerp(2.3, .36, ss(.1, 1, v) ** .85); return [k * .86, k * 1.12]; },
      (u, v) => { const t = ss(0, .3, v); return { A: [GROUP.thigh, u * 2 - 1, v, 14 + sd], w: [[B.map.body, 1 - t], [B.map['tibia' + T], t + .001]] }; });
    seg(ank.clone().add(V(-.05, .25, 0)), ft.clone().add(V(0, -.05, 0)), 1.9, 4, 12, 14, v => { const k = .25 + .1 * Math.exp(-(((v - .06) / .12) ** 2)) + .07 * ss(.8, 1, v); return [k * .9, k * 1.05]; },
      (u, v) => { const t = ss(.85, 1, v) * .7; return { A: [GROUP.foot, u * 2 - 1, v, 16 + sd], w: [[B.map['tarsus' + T], 1 - t], [B.map['foot' + T], t]] }; }, { density: 1.5 });
    ell(ft.clone().add(V(.05, -.03, 0)), .42, .29, .42, 0, 10, 7, 1.5, 1, (u, v) => ({ A: [GROUP.foot, u * 2 - 1, v, 18 + sd], B: [2, 0, 1.5, 1], w: wB('foot' + T) }), 1.2);
    // toe1 middle, toe2 outer, toe3 inner, toe4 hallux; a = base joint, b = mid joint, c = claw
    [[0, 2.75], [38, 2.15], [-36, 2.3], [176, 1.35]].forEach(([deg, L], ti) => {
      const a = deg * D2R * sd, d = V(Math.cos(a), 0, Math.sin(a)), y = V(0, 1, 0), x = V().crossVectors(y, d).normalize(), nm = 'toe' + (ti + 1), o = ft.clone().addScaledVector(d, .15), g = ft.y - .18;
      B.bone(nm + 'a' + T, 'foot' + T, o); B.bone(nm + 'b' + T, nm + 'a' + T, V(ft.x + d.x * L * .55, g + .02, ft.z + d.z * L * .55));
      const joints = ti === 0 ? 3 : 2;
      B.tube(10, 13, 1.2, L, v => { const k = lerp(.215, .13, v) * (1 + .13 * Math.cos(v * joints * Math.PI * 2)) * (v >= 1 ? .3 : 1); return { c: V(o.x + d.x * L * v * .95, lerp(o.y - .06, g, ss(0, .32, v)), o.z + d.z * L * v * .95), x, y, rx: k * 1.08, ry: k }; },
        (u, v) => { const t = ss(.45, .65, v); return { A: [GROUP.foot, u * 2 - 1, v, 20 + ti + sd * 5], B: [1, 0, 1.2, L], w: [[B.map[nm + 'a' + T], 1 - t], [B.map[nm + 'b' + T], t]] }; }, { density: 1.6 });
      const e = V(o.x + d.x * L * .92, g + .05, o.z + d.z * L * .92); B.bone(nm + 'c' + T, nm + 'b' + T, e);
      (info.leg[T].toes ||= []).push({ nm, ax: x.clone().negate() }); // turning about -x lifts the toe
      B.tube(8, 6, .5, .9, v => { const k = .105 * (1 - v) ** .8 + .004; return { c: e.clone().addScaledVector(d, v * .72).add(V(0, .07 * Math.sin(v * 2.4) - .2 * v * v, 0)), x, y, rx: k * .8, ry: k * 1.25 }; }, (u, v) => ({ A: [GROUP.claw, u * 2 - 1, v, 40 + ti], w: wB(nm + 'c' + T) }), { density: 1.4 });
    });
    if (G.muff) for (let i = 0; i < 10; i++) { const a = lerp(-30, 125, i / 9) * D2R * sd, d = V(Math.cos(a), -.05, Math.sin(a)), s = V().crossVectors(V(0, 1, 0), d).normalize(), L = 2.2 + 1.9 * Math.sin(i / 9 * Math.PI), o = ft.clone().add(V(0, .45 + .25 * (i % 3), 0));
      feather('', 'body', GROUP.muff, (b, l) => o.clone().addScaledVector(d, b * L).addScaledVector(s, l).add(V(0, .3 * b - .75 * b * b - l * l * .15, 0)), L, 1.7, { nv: 5, nu: 2, tip: .6, s: i / 9, bone: false, w: wB((i % 3 ? 'foot' : 'tarsus') + T) }); }
    if (sd > 0) for (const [nm, grp, t, R, k, n] of [['legRing', GROUP.ring, .45, .33, .05, 1], ['string', GROUP.string, .72, .32, .045, 3]]) {
      const c = ank.clone().lerp(ft, t), ax = ft.clone().sub(ank).normalize(), e2 = V().crossVectors(ax, Z).normalize(); B.bone(nm, 'tarsus' + T, c);
      B.grid(n * 14, 5, 2, .4, (u, v) => { const tt = u * Math.PI * 2 * n, f = v * Math.PI * 2, rad = R + Math.cos(f) * k + (n > 1 ? .04 * Math.sin(tt * 2.7) : 0); return { p: c.clone().addScaledVector(Z, Math.cos(tt) * rad).addScaledVector(e2, Math.sin(tt) * rad).addScaledVector(ax, Math.sin(f) * k * (n > 1 ? 1 : 4) + (n > 1 ? (u - .5) * .8 : 0)), A: [grp, u, v, 50], w: wB(nm) }; }, { closed: n === 1 });
    }
  }
  return Object.assign(info, { bones: B.bones, map: B.map, head: headP, neckAt, eye: H(8.7, 24.9) }, B.geometry());
}
window.PigeonModel = { build, SHAPE, GROUP, util: { V, clamp, lerp, ss, hash, D2R } };
})();
