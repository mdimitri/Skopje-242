// Wear and tear. Each effect starts at its own point on the slider; the painter reads the levels as W_<id>,
// apply() turns the physical ones into bone changes, pose() into posture and movement.
(() => {
const { clamp, lerp, ss, hash } = PigeonModel.util;
// id, label, group, where on the slider it starts (0-1)
const EFFECTS = [
  ['fade', 'Faded pigment', 'Plumage', .05], ['bleach', 'Sun-browned flight feathers', 'Plumage', .15], ['yellow', 'Yellowed whites', 'Plumage', .2], ['gloss', 'Lost neck shine', 'Plumage', .1],
  ['fringe', 'Pale worn fringes', 'Plumage', .08], ['fray', 'Frayed feather edges', 'Plumage', .12], ['split', 'Split barbs', 'Plumage', .18], ['tips', 'Broken feather tips', 'Plumage', .35],
  ['stress', 'Stress bars', 'Plumage', .3], ['mites', 'Mite holes', 'Plumage', .42], ['grey', 'Grey age flecks', 'Plumage', .38], ['greasy', 'Greasy matted feathers', 'Plumage', .4],
  ['ruffled', 'Ruffled feathers', 'Plumage', .22], ['bent', 'Bent feathers', 'Plumage', .45], ['missWing', 'Missing flight feathers', 'Plumage', .5], ['missTail', 'Missing tail feathers', 'Plumage', .55],
  ['missCov', 'Gaps in the wing coverts', 'Plumage', .62], ['pins', 'Pin feathers growing in', 'Plumage', .48], ['baldNeck', 'Bald neck patch', 'Plumage', .7], ['baldHead', 'Bald spots on the head', 'Plumage', .78], ['baldChest', 'Bare breast patch', 'Plumage', .82],
  ['grime', 'City grime', 'Dirt and stains', .06], ['soot', 'Exhaust soot', 'Dirt and stains', .2], ['dust', 'Dust', 'Dirt and stains', .04], ['mud', 'Mud splashes', 'Dirt and stains', .25], ['wet', 'Damp patches', 'Dirt and stains', .32],
  ['oil', 'Engine oil', 'Dirt and stains', .5], ['poop', 'Droppings from above', 'Dirt and stains', .36], ['burek', 'Burek grease', 'Dirt and stains', .28], ['ajvar', 'Ajvar stain', 'Dirt and stains', .46], ['coffee', 'Coffee splash', 'Dirt and stains', .52],
  ['paint', 'Facade paint', 'Dirt and stains', .6], ['rust', 'Rust from railings', 'Dirt and stains', .4], ['gum', 'Chewing gum', 'Dirt and stains', .66], ['burn', 'Cigarette burn', 'Dirt and stains', .72], ['mould', 'Green algae tint', 'Dirt and stains', .74],
  ['scaly', 'Scaly legs', 'Legs and feet', .3], ['paleFeet', 'Pale legs', 'Legs and feet', .15], ['dirtyFeet', 'Dirty feet', 'Legs and feet', .05], ['cracks', 'Cracked skin', 'Legs and feet', .44], ['bumble', 'Swollen foot', 'Legs and feet', .64],
  ['claws', 'Overgrown claws', 'Legs and feet', .34], ['lostClaw', 'Missing claw', 'Legs and feet', .54], ['stub', 'Missing toe', 'Legs and feet', .8], ['string', 'String around the leg', 'Legs and feet', .58], ['ringRust', 'Corroded leg ring', 'Legs and feet', .3],
  ['beakLong', 'Overgrown beak', 'Face', .56], ['beakScratch', 'Scratched beak', 'Face', .14], ['beakChip', 'Chipped beak edge', 'Face', .6], ['crust', 'Food crust on the beak', 'Face', .24], ['cere', 'Flaking cere', 'Face', .33],
  ['cloudy', 'Cloudy eye', 'Face', .76], ['dullEye', 'Dull iris', 'Face', .26], ['redEye', 'Bloodshot eye ring', 'Face', .43], ['squint', 'Half-closed eye', 'Face', .68], ['droopLid', 'Droopy eyelids', 'Face', .4], ['warts', 'Bumps around the eye', 'Face', .84], ['tears', 'Tear streaks', 'Face', .5],
  ['scar', 'Old scar', 'Body', .57], ['thin', 'Weight loss', 'Body', .52], ['crop', 'Sagging crop', 'Body', .65], ['hunch', 'Hunched posture', 'Body', .47], ['wingDroop', 'Drooping wing', 'Body', .6], ['tailDroop', 'Drooping tail', 'Body', .53],
  ['limp', 'Limp', 'Movement', .7], ['tremor', 'Head tremor', 'Movement', .75], ['slow', 'Slower movement', 'Movement', .35], ['breath', 'Heavy breathing', 'Movement', .58],
  // the last number is the share of birds that can have it
  ['beakStain', 'Discoloured beak', 'Face', .3], ['beakCross', 'Crossed beak', 'Face', .78, .5], ['toesLost', 'Several toes missing', 'Legs and feet', .7, .6], ['stump', 'Stub foot, no toes', 'Legs and feet', .84, .5], ['halfWing', 'Half a wing missing', 'Body', .86, .5], ['wild', 'Feathers in chaos', 'Plumage', .68],
];
const IDX = Object.fromEntries(EFFECTS.map((e, i) => [e[0], i]));
class Wear {
  constructor() { this.amount = 0; this.off = new Set(); this.levels = new Float32Array(EFFECTS.length); this.seed = 1; }
  update() { EFFECTS.forEach((e, i) => { this.levels[i] = this.off.has(e[0]) || hash(this.seed * 5.3 + i) > (e[4] ?? 1) ? 0 : ss(e[3], Math.min(e[3] + .4, 1.02), this.amount) * lerp(.65, 1, hash(this.seed * 3.7 + i)); }); }
  get(id) { return this.levels[IDX[id]]; }
  apply(rig, ringed) { // bone changes, rebuilt from scratch every time
    const m = rig.mods = {}, g = id => this.get(id), sd = this.seed, info = rig.info, side = hash(sd) > .5 ? 'R' : 'L', set = (n, o) => Object.assign(m[n] ||= {}, o);
    const pick = (f, k, p) => hash(f.id * 1.31 + sd * 2.17 + k) < p;
    for (const f of [...info.feathers, ...info.tail, ...info.scap]) {
      const rf = g('ruffled') + 1.3 * g('wild'), flight = /^(primary|secondary|tail\d)/.test(f.name), tail = f.name.startsWith('tail');
      const lost = tail ? .3 * g('missTail') : flight ? .22 * g('missWing') : .16 * g('missCov');
      if (pick(f, 1, lost)) { set(f.name, { s: 0 }); continue; }
      if (flight && pick(f, 2, .2 * g('pins'))) set(f.name, { s: .45 });
      set(f.name, { lift: (hash(f.id + sd) ** 2) * (flight ? 3 : 20) * rf, turn: (hash(f.id * 2.3 + sd) - .5) * (flight ? 7 : 26) * rf });
      if (pick(f, 3, .16 * g('bent'))) { m[f.name].turn += (hash(f.id) - .5) * 34; m[f.name].lift += 9; }
    }
    const kb = 1 + .75 * g('beakLong'); set('beakTip', { sv: [kb, 1 + .3 * g('beakLong'), 1] });
    for (const T of ['L', 'R']) for (let i = 1; i <= 4; i++) set(`toe${i}c${T}`, { sv: [1 + .9 * g('claws'), 1 + .3 * g('claws'), 1 + .9 * g('claws')] });
    if (g('lostClaw') > .3) set('toe2c' + side, { s: 0, sv: null }); if (g('stub') > .3) { set('toe3b' + side, { s: .02 }); }
    set('foot' + side, { s: 1 + .32 * g('bumble') });
    if (g('toesLost') > .3) for (const i of [1, 4]) set(`toe${i}b${side}`, { s: .02 }); if (g('stump') > .3) { for (let i = 1; i <= 4; i++) set(`toe${i}a${side}`, { s: .03 }); set('foot' + side, { s: 1.5 }); }
    if (g('beakCross') > .3) set('jaw', { yaw: 13 * (side === 'R' ? 1 : -1) * g('beakCross') });
    if (g('halfWing') > .3) { const w = side === 'R' ? 'L' : 'R'; for (const f of info.feathers) if (f.name.endsWith(w) && (f.hand || /^secondary/.test(f.name) && f.s > .3)) set(f.name, { s: 0 }); set('hand' + w, { s: .35 }); }
    set('string', { s: g('string') > .25 ? 1 : 0 }); set('legRing', { s: ringed ? 1 : 0 });
    const sq = .55 * g('squint'), dr = .3 * g('droopLid'); rig.squint = { L: dr + (side === 'L' ? sq : 0), R: dr + (side === 'R' ? sq : 0) }; this.side = side;
  }
  pose(c, t) {
    const g = id => this.get(id), s = this.side || 'R', gait = clamp(Math.abs(c.vx) / 8) * (1 - c.air);
    c.pitch -= 7 * g('hunch') * (1 - c.air); c.hy -= 2.6 * g('hunch') * (1 - c.air); c.hx -= .8 * g('hunch'); c['f' + s] += .13 * g('wingDroop') * (1 - c['f' + s]); c['fl' + s] -= 20 * g('wingDroop'); c.tp += 10 * g('tailDroop'); c.ruff += .1 * g('ruffled') + .3 * g('wild');
    const L = Math.max(g('limp'), .8 * g('stump')) * gait, k = c['pp' + s] < -4 ? 0 : 1; c.roll += (s === 'R' ? -1 : 1) * 6 * L * k; c.y -= .5 * L * k;
    c.hroll += 3.2 * g('tremor') * Math.sin(t * 41); c.hyaw += 2 * g('tremor') * Math.sin(t * 33); c.puff += .16 * g('breath') * Math.sin(t * 8.5); c.jaw += .12 * g('breath') * (1 + Math.sin(t * 8.5));
  }
  get speed() { return 1 - .4 * this.get('slow'); }
}
window.PigeonWear = { EFFECTS, IDX, Wear };
})();
