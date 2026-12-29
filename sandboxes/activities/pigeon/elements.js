// What makes a pigeon a pigeon: food, bugs, droppings, nest, eggs, city things. One line per element:
// name|shape|colour|arguments. Food lies where the beak lands and is eaten piece by piece when the bird pecks.
(() => {
const { V, hash, lerp } = PigeonModel.util, range = n => [...Array(n).keys()];
const TABLE = {
  'Seeds and grain': `Wheat|grain|#c9964a|26,.34,.15,.16
Barley|grain|#d8b877|26,.42,.15,.17
Millet|grain|#e3c05a|46,.12,.11,.12
Oats|grain|#dccb9c|24,.55,.12,.14
Rye|grain|#8f7a52|26,.4,.11,.12
Rice|grain|#f3f0e6|34,.33,.1,.1
Cracked corn|chunk|#e8b02a|30,.24
Sorghum|grain|#b0603a|34,.2,.17,.19
Hemp seed|grain|#6e6a4c|36,.18,.14,.16
Flax seed|grain|#7a4524|36,.24,.06,.12
Sesame|grain|#efe2bd|46,.15,.05,.09
Poppy seed|grain|#2e3340|60,.06,.05,.06
Rapeseed|grain|#2f2421|48,.1,.1,.1
Buckwheat|chunk|#4b3527|30,.2
Lentils|grain|#8a7440|30,.28,.09,.28
Split peas|grain|#d5b83c|26,.32,.16,.32
Chickpeas|grain|#dfbf86|16,.45,.4,.42
Vetch|grain|#4a4238|28,.22,.2,.22
White beans|grain|#f1e9d8|14,.75,.34,.42
Pumpkin seeds|grain|#e9e0c4|18,.85,.12,.48
Melon seeds|grain|#d9b26b|24,.5,.09,.24
Safflower|grain|#f2ede0|26,.36,.16,.18
Peanuts|grain|#c08a55|12,.75,.4,.42
Hazelnuts|grain|#9a5f31|9,.7,.7,.68
Grass seed|grain|#a59a66|40,.36,.05,.07
Popcorn|cluster|#fbf3dc|12,.42`,
  'City food': `Bread crust|chunk|#a8682f|14,.7
Stale roll|ball|#c98f4a|3.6,.65
Burek flakes|flake|#d49a48|22,1
White cheese crumbs|chunk|#f7f4ea|20,.34
Pizza crust|bar|#c8894a|3,6,1.1
French fries|bar|#e8bf55|9,5,.5
Crisps|flake|#e5b84e|12,1.7
Pretzel sticks|bar|#9a5c2a|7,6,.25
Biscuit crumbs|chunk|#b98548|26,.3
Cooked rice|cluster|#f7f5ee|16,.28
Macaroni|bar|#e9cf8c|12,2.2,.3
Baked beans|grain|#a65a34|16,.7,.35,.42
Kebab pieces|bar|#6d3c25|4,3,1
Ajvar drops|splat|#a82a12|6,1.1
Tomato slice|disc|#cf3a26|2,2.6,.35
Pepper strips|bar|#c62b1c|6,4,.35
Shredded cabbage|bar|#cfdcae|16,3,.14
Apple core|ball|#e9dba9|1.4,1.5
Grapes|cluster|#5b3a63|7,.8
Cherries|cluster|#8e1626|5,.9
Fig|ball|#5a3a55|1.9,1.1
Watermelon rind|disc|#4c8a3e|2,5,.7
Melted ice cream|splat|#f4d9dc|4,2.2
Sugar cubes|box|#fbfbf8|4,1.5,1.5,1.5
Cake crumbs|chunk|#5b3322|24,.32`,
  'Worms and insects': `Earthworm|worm|#a8645a|2,9,.26
Red worms|worm|#9c3034|5,4,.14
Fat grub|worm|#ecdcb4|3,2.6,.45
Mealworms|worm|#c9943f|8,2.4,.16
Maggots|worm|#f2ead4|10,1.1,.14
Green caterpillar|worm|#79a83c|2,4,.32
Hairy caterpillar|worm|#5a3a22|2,4.5,.42
Slug|worm|#6e5540|2,5,.5
Snail|snail|#a07a4a|3,1.2
Ants|bug|#1d1613|14,.5
Red ants|bug|#7d2c14|12,.45
Beetle|bug|#1f2420|3,1.5
Ladybirds|bug|#c7241a|5,.75
Cockroach|bug|#5c2f16|2,2.6
Cricket|bug|#4a3826|3,1.9
Grasshopper|bug|#6f9a35|3,2.6
Woodlice|bug|#5f6266|7,.9
Spider|bug|#3a2d24|2,1.3,8
Earwig|bug|#56301a|3,1.4
Aphids|bug|#9cc25a|22,.22
Fruit flies|fly|#7a5a30|14,.3
Houseflies|fly|#25282b|5,.8
Mosquitoes|fly|#4d4a45|7,.6
Moth|fly|#b7a68a|2,1.6
Butterfly|fly|#e88a24|2,2.2
Bee|fly|#d6a019|2,1.3
Dragonfly|fly|#2f8fa3|1,3.4`,
  'Greens and minerals': `Clover|leaf|#4f8a3a|12,1
Dandelion leaves|leaf|#5c9440|7,2.6
Grass tufts|grass|#5b8f3c|40,5
Chickweed|leaf|#6aa04a|16,.8
Linden seeds|grain|#8c8455|18,.36,.34,.36
Mulberries|cluster|#3d1a33|7,.8
Elderberries|cluster|#1f1628|18,.32
Rose hips|grain|#b9301c|8,.85,.6,.6
Ivy berries|cluster|#22252c|12,.42
Buds|grain|#7f9a4c|18,.42,.24,.24
Moss|cluster|#4c7030|22,1
Grit|chunk|#8f8a82|40,.18
Gravel|chunk|#a7a199|26,.6
Brick dust|chunk|#a94f35|40,.16
Oyster shell|flake|#ece6da|18,.6
Snail shells|snailshell|#cdb084|5,1
Sand|chunk|#d6c08d|90,.09
Salt|chunk|#ffffff|60,.09`,
  'Droppings and dirt': `Fresh dropping|dropping|#f1f0ea|1,1.7
Dropping pile|dropping|#e6e4da|7,1.4
Splatter|dropping|#f4f3ee|16,.7
Runny dropping|dropping|#c9cfa8|2,2.4
Seedy dropping|dropping|#6a5a72|3,1.5
Dry droppings|dropping|#cfcac0|14,1
Dropping under a perch|dropping|#dcd9cf|34,1
Mud patch|splat|#4a3524|7,3.4
Oil stain|splat|#17181b|4,4.5
Cigarette butts|bar|#e3a45c|6,2.6,.36
Chewing gum|splat|#d98fa5|3,1
Footprints in mud|prints|#4a3a2b|12,1
Wet footprints|prints|#4c565c|12,1`,
  'Nest building': `Dry twigs|bar|#6d5236|16,9,.14
Forked twigs|bar|#5b432c|12,6,.18
Loose straw|bar|#d8bd6a|24,8,.08
Pine needles|bar|#7c5a34|34,5,.05
Roots|bar|#8a6d50|14,8,.1
Grass stems|bar|#92a35a|18,9,.07
Plastic straw|bar|#e2452f|2,11,.32
Cable ties|bar|#22242a|6,9,.12
Bent wire|bar|#8d9196|5,12,.09
Ice-cream sticks|box|#dcc08f|5,8,.2,.9
String|worm|#cfc8b8|2,14,.07
Red ribbon|worm|#c01f33|1,16,.2
Wool|cluster|#e6e0d2|14,1
Cotton|cluster|#ffffff|12,1.1
Foil bits|flake|#c9d0d6|12,1.1
Paper scraps|flake|#f2efe6|9,1.9
Scruffy starter nest|nest|#6b5238|28,.35
Decent nest|nest|#74593a|110,.75
Palace nest|nest|#8a6a42|230,1.15,1`,
  'Eggs and family': `One egg|egg|#f7f4ec|1,1.45
Pair of eggs|egg|#f7f4ec|2,1.45
Perfect glossy eggs|egg|#fffaf0|2,1.6,.1
Dud egg|egg|#b9b3a2|1,1.25,1
Scrawny little egg|egg|#dcd5c2|1,.95,1
Lopsided egg|egg|#e9e0cb|1,1.2,1,1.9
Cracked egg|shell|#f4f0e6|1,1.45
Empty shells|shell|#f6f2e8|4,1.45
Newly hatched chick|chick|#e8c95a|1,2.2
Two chicks|chick|#ecd06a|2,2.4
Scrawny chick|chick|#d6a48c|1,1.6
Half-grown squab|chick|#7f8790|1,4.2
Hungry brood|chick|#e8c95a|3,2.4`,
  'Feathers and air': `Lost breast feathers|feather|#8f98a3|8,2.4
Lost flight feather|feather|#4e535b|2,12
Tail feathers|feather|#69727d|3,10
White feathers|feather|#f1efe9|7,4
Green neck feathers|feather|#2f6b52|7,2
Down fluff|down|#e9ecef|26,.35
Floating dust|down|#b8a88c|60,.12
Soap bubbles|bubble|#dff2ff|16,1.3
Pollen|down|#e6cf4e|60,.1
Autumn leaves in the air|down|#b5651d|22,.9
Smog|down|#8b8f8c|80,1.4`,
  'Water': `Water bowl|bowl|#5f8ea6|5.5,2.4
Bird bath|bowl|#c8c2b4|11,4
Fountain drops|spray|#cfe8f5|70,.16
Leaking tap drip|spray|#cfe8f5|6,.2
Ice patch|splat|#d9ecf4|4,6
Hail|chunk|#f4fbff|40,.4`,
  'City things': `Crisp bag|box|#d6332a|1,9,.5,6
Plastic bottle|tin|#8fc4d8|1,3,17
Drinks can|tin|#c9252d|1,3.1,11
Glass jar|tin|#b9d2c4|1,3.6,9
Bottle caps|disc|#c8a13a|7,1.4,.3
Coins|disc|#c9a04a|8,1.1,.16
Bus ticket|flake|#e9e4d2|2,3
Newspaper|box|#e4e0d4|1,24,.4,17
Paper bag|box|#c39a66|1,9,14,6
Cardboard box|box|#b98d58|1,24,15,20
Traffic cone|cone|#ee6a1f|1,9,30
Football|ball|#f2f2ee|11,1
Brick|box|#a84f38|2,24,7,12
Paving stone|box|#a39f97|1,30,5,30
Flower pot|bowl|#b3603a|8,13
Street bin|tin|#3f5a4a|1,15,45
Bench|bench|#8a5a32|1
Balcony rail|rail|#3a3f44|1
Bird spikes|spikes|#b9bfc4|30
Shoe|box|#2b2d33|2,26,8,9
Shiny pebble|ball|#7fb7c9|.9,1
Marbles|cluster|#3f7fc0|7,.7
Lost key|bar|#c9a64a|1,5,.4
Bicycle bell|ball|#c4ccd2|2.6,.7`,
  'Neighbours': `Sparrows|bird|#8a6a4a|4,3.4
Crow|bird|#1b1d22|1,9
Magpie|bird|#22262e|1,7
Tiny rival pigeon|bird|#7d8894|1,8
Dove in love|bird|#d6c7ba|1,7
Mouse|mouse|#8b8178|1,3.4
Cat far away|cat|#c47a34|1
Hawk shadow|shadow|#000000|1`,
};
const std = (c, o = {}) => new THREE.MeshStandardMaterial({ color: c, roughness: .75, ...o });
const mesh = (g, m, p = [0, 0, 0], r = [0, 0, 0]) => { const x = new THREE.Mesh(g, m); x.position.set(...p); x.rotation.set(...r); x.castShadow = x.receiveShadow = true; return x; };
const grp = (...a) => { const g = new THREE.Group(); if (a.length) g.add(...a); return g; };
const shade = (c, k) => new THREE.Color(c).multiplyScalar(k);
// Many copies of one piece. place(i) -> {p, r, s}; eaten pieces shrink away and come back later.
function many(geo, mat, n, place, o = {}) {
  const m = new THREE.InstancedMesh(geo, mat, n), d = new THREE.Object3D(), P = range(n).map(place), gone = new Float32Array(n).fill(-1);
  const put = i => { const q = P[i]; d.position.copy(q.p); d.rotation.set(...q.r); d.scale.setScalar(Math.max(q.s * (gone[i] < 0 ? 1 : gone[i] < .12 ? 1 - gone[i] / .12 : 0), 1e-4)); d.updateMatrix(); m.setMatrixAt(i, d.matrix); };
  P.forEach((q, i) => { put(i); if (n > 1) m.setColorAt(i, new THREE.Color().setScalar(lerp(.78, 1.12, hash(i + 3.7)))); }); m.castShadow = true; m.frustumCulled = false;
  return { at: 'ground', obj: m, P, put, tick(dt, t) { o.tick?.(dt, t, P); for (let i = 0; i < n; i++) if (gone[i] >= 0) { gone[i] += dt; if (gone[i] > 9) gone[i] = -1; put(i); } else if (o.tick) put(i); m.instanceMatrix.needsUpdate = true; },
    eat: o.food === false ? null : at => { let best = -1, bd = 5.5; for (let i = 0; i < n; i++) if (gone[i] < 0) { const e = Math.hypot(P[i].p.x + m.position.x - at.x, P[i].p.z - at.z); if (e < bd) { bd = e; best = i; } } if (best >= 0) gone[best] = 0; return best >= 0; } };
}
const SHAPES = (() => {
  const near = (k, R = 6) => i => { const a = hash(i + k) * 6.28, r = R * Math.sqrt(hash(i + k + 50)); return [13 + Math.cos(a) * r, Math.sin(a) * r]; }; // around the peck
  const spot = (k, i = 0, R = 1) => { const a = 1.1 + hash(k) * 4.1 + i * 1.3, r = (20 + 16 * hash(k + 2)) * R; return [Math.cos(a) * r, Math.sin(a) * r]; }; // beside or behind the bird
  const flat = (k, y, R, up = .35) => i => { const [x, z] = near(k, R)(i); return { p: V(x, y, z), r: [up * (hash(i + 7) - .5), hash(i + 9) * 6.28, up * (hash(i + 5) - .5)], s: lerp(.8, 1.2, hash(i + 11)) }; };
  const sph = (a = 12, b = 9) => new THREE.SphereGeometry(1, a, b);
  const S = {
    grain: (c, k, n, x, y, z) => many(sph(9, 7).scale(x, y, z), std(c), n, flat(k, y * .9, Math.min(9, 4 + n * .1))),
    chunk: (c, k, n, s) => many(new THREE.DodecahedronGeometry(s), std(c, { roughness: .95 }), n, flat(k, s * .6, Math.min(10, 4 + n * .09), 6)),
    cluster: (c, k, n, s) => many(sph(10, 8).scale(s, s * .9, s), std(c), n, i => { const a = i * 2.4, r = s * .95 * Math.sqrt(i); return { p: V(13 + Math.cos(a) * r, s * .85 + (i % 3 === 0 ? s * .7 : 0), Math.sin(a) * r), r: [0, a, 0], s: lerp(.8, 1.15, hash(i + k)) }; }),
    flake: (c, k, n, s) => many(new THREE.CircleGeometry(s, 5).rotateX(-Math.PI / 2), std(c, { side: THREE.DoubleSide }), n, flat(k, .25, 9, .7)),
    bar: (c, k, n, l, r) => many(new THREE.CylinderGeometry(r, r * .85, l, 7).rotateZ(Math.PI / 2), std(c), n, flat(k, r + .05, 4 + l * .5, .12)),
    box: (c, k, n, x, y, z) => { const big = x > 8.5, g = many(new THREE.BoxGeometry(x, y, z), std(c), n, i => { const [a, b] = big ? spot(k, i, 1.15) : near(k)(i); return { p: V(a, y / 2 + .02 * i, b), r: [0, hash(i + k) * 6.28, 0], s: 1 }; }, { food: !big && x < 3 }); return g; },
    disc: (c, k, n, r, h) => many(new THREE.CylinderGeometry(r, r, h, 26), std(c, { metalness: h < .2 ? .7 : 0, roughness: .4 }), n, flat(k, h / 2 + .05, 7, .1), { food: h > .32 }),
    ball: (c, k, r, sq) => { const [x, z] = r > 5 ? spot(k) : near(k, 5)(1); return many(sph(26, 18).scale(r, r * sq, r), std(c, { roughness: .45 }), 1, () => ({ p: V(x, r * sq, z), r: [0, 0, 0], s: 1 }), { food: r < 4 && sq > .6 }); },
    leaf: (c, k, n, s) => many(sph(10, 4).scale(s, .05, s * .45), std(c), n, flat(k, .25, 8, .5)),
    grass: (c, k, n, h) => many(new THREE.ConeGeometry(.16, h, 4).translate(0, h / 2, 0), std(c), n, i => { const [x, z] = spot(k, 0, .8), a = i * 2.4, r = .5 * Math.sqrt(i); return { p: V(x + Math.cos(a) * r, 0, z + Math.sin(a) * r), r: [.5 * (hash(i) - .5), a, .5 * (hash(i + 4) - .5)], s: lerp(.6, 1.2, hash(i + 2)) }; }, { food: false }),
    splat: (c, k, n, s) => many(sph(16, 6).scale(s, .09, s * .8), std(c, { roughness: .25 }), n, i => { const [x, z] = spot(k, 0, .75), a = i * 2.1, r = i ? s * (.5 + hash(i)) : 0; return { p: V(x + Math.cos(a) * r, .05 + i * .004, z + Math.sin(a) * r), r: [0, a, 0], s: i ? lerp(.3, .8, hash(i + k)) : 1.2 }; }, { food: false }),
    dropping: (c, k, n, s) => { const g = grp(), [x, z] = spot(k, 0, .7); range(n).forEach(i => { const a = hash(i + k) * 6.28, r = n > 1 ? 1.3 * s * Math.sqrt(i) * (.6 + hash(i)) : 0, q = splat(c, s * lerp(.6, 1.15, hash(i + 4)), i + k); q.position.set(x + Math.cos(a) * r, .02 + i * .003, z + Math.sin(a) * r); g.add(q); }); return { at: 'ground', obj: g }; },
    worm: (c, k, n, l, r) => { const N = Math.max(16, Math.min(110, Math.ceil(l / r / 1.3))), tot = n * N, g = many(sph(8, 6), std(c, { roughness: .35 }), tot, i => ({ p: V(), r: [0, 0, 0], s: r }), { tick: (dt, t, P) => { for (let w = 0; w < n; w++) { const [x, z] = near(k, 4)(w), a = hash(w + k) * 6.28; for (let j = 0; j < N; j++) { const u = j / (N - 1) - .5, side = Math.sin(u * 7 + t * 2.2 + w) * l * .11 * (l > 13 ? 1.6 : 1), al = u * l * (1 + .09 * Math.sin(t * 3 + w)), q = P[w * N + j]; q.p.set(x + Math.cos(a) * al - Math.sin(a) * side, r * .9, z + Math.sin(a) * al + Math.cos(a) * side); q.s = r * (j === 0 || j === N - 1 ? .65 : 1); } } } });
      return { ...g, eat: at => { let ok = false; for (let j = 0; j < N / 4; j++) ok = g.eat(at) || ok; return ok; } }; }, // a worm goes down in a few bites
    bug: (c, k, n, l, legs = 6) => crawl(c, k, n, l, legs, false), fly: (c, k, n, l) => crawl(c, k, n, l, 6, true),
    snail: (c, k, n, s) => { const g = grp(); range(n).forEach(i => { const q = grp(mesh(sph().scale(s * 1.5, s * .25, s * .45), std('#8b7a63', { roughness: .3 }), [0, s * .25, 0]), mesh(new THREE.TorusGeometry(s * .42, s * .34, 10, 20), std(c), [-s * .2, s * .95, 0]), ...[1, -1].map(d => mesh(new THREE.CylinderGeometry(.03, .05, s * .7, 5), std('#8b7a63'), [s * 1.35, s * .6, d * s * .15], [d * .3, 0, -.4]))); q.userData = near(k)(i); g.add(q); }); return { at: 'ground', obj: g, tick: (dt, t) => g.children.forEach((q, i) => { const a = i * 2 + t * .05; q.position.set(q.userData[0] + Math.cos(a) * 2, 0, q.userData[1] + Math.sin(a) * 2); q.rotation.y = -a - Math.PI / 2; }) }; },
    snailshell: (c, k, n, s) => many(new THREE.TorusGeometry(s * .42, s * .34, 10, 20), std(c), n, flat(k, s * .5, 7, 2)),
    prints: (c, k, n) => { const g = grp(), m = std(c, { roughness: .5 }); range(n).forEach(i => { const q = grp(); [0, 38, -36, 176].forEach((d, j) => { const a = d * Math.PI / 180, L = [2.75, 2.15, 2.3, 1.35][j]; q.add(mesh(new THREE.CapsuleGeometry(.16, L, 2, 6).rotateZ(Math.PI / 2).scale(1, .15, 1).translate(L / 2, 0, 0), m, [0, 0, 0], [0, -a, 0])); }); q.position.set(-12 - i * 5, .04, (i % 2 ? 2.2 : -2.2) + 9); g.add(q); }); return { at: 'ground', obj: g }; },
    nest: (c, k, n, h, lux = 0) => { const [x, z] = spot(k, 0, 1), R = 8, g = many(new THREE.CylinderGeometry(.16, .1, 9, 5).rotateZ(Math.PI / 2), std(c), n, i => { const a = hash(i + k) * 6.28, r = R * lerp(.72, 1.08, hash(i + 1)); return { p: V(x + Math.cos(a) * r, .3 + h * 3.4 * hash(i + 2), z + Math.sin(a) * r), r: [0, -a + Math.PI / 2 + (.5 + (1.2 - h)) * (hash(i + 7) - .5), .3 * (hash(i + 6) - .5)], s: lerp(.7, 1.2, hash(i + 4)) }; }, { food: false }), o = grp(g.obj);
      o.add(mesh(new THREE.CircleGeometry(R * .85, 30), std(shade(c, .7)), [x, .12, z], [-Math.PI / 2, 0, 0])); if (lux) { range(30).forEach(i => { const a = i * 2.4, r = 1.1 * Math.sqrt(i); o.add(mesh(sph(8, 6).scale(1.2, .5, 1), std('#fbf8f2', { roughness: 1 }), [x + Math.cos(a) * r, .8, z + Math.sin(a) * r])); }); range(9).forEach(i => { const a = i * .7; o.add(mesh(sph(8, 6).scale(.7, .7, .7), std(['#d8344c', '#f2c313', '#7a5bd0'][i % 3]), [x + Math.cos(a) * R, 4.2, z + Math.sin(a) * R])); }); } return { at: 'ground', obj: o }; },
    egg: (c, k, n, s, ugly = 0, lop = 1.32) => { const [x, z] = spot(k, 0, .6), g = grp(); range(n).forEach(i => { const e = eggGeo(s, lop, ugly === 1); g.add(mesh(e, std(c, { roughness: ugly && ugly < 1 ? .12 : .55, vertexColors: ugly === 1 }), [x, s * .95, z + i * s * 2.2], [0, 1.2 * i + .4, .08])); }); return { at: 'ground', obj: g }; },
    shell: (c, k, n, s) => { const [x, z] = spot(k, 0, .6), g = grp(), m = std(c, { side: THREE.DoubleSide }); range(Math.max(2, n)).forEach(i => g.add(mesh(new THREE.SphereGeometry(s, 9, 7, 0, 6.3, 0, 1.45 + .3 * hash(i)), m, [x + 3.2 * Math.cos(i * 2), s * .7, z + 3.2 * Math.sin(i * 2)], [2 + i, i, .5]))); return { at: 'ground', obj: g }; },
    chick: (c, k, n, s) => { const g = grp(), [x, z] = spot(k, 0, .7), m = std(c, { roughness: 1 }); range(n).forEach(i => { const hd = grp(mesh(sph().scale(s * .42, s * .42, s * .4), m), ...[1, -1].map(d => mesh(new THREE.ConeGeometry(s * .13, s * .5, 8), std('#c99a86'), [s * .55, d * s * .08, 0], [0, 0, -Math.PI / 2 + d * .35])), ...[1, -1].map(d => mesh(sph(8, 6).scale(s * .07, s * .07, s * .07), std('#15110f', { roughness: .1 }), [s * .2, s * .14, d * s * .34]))); hd.position.set(s * .7, s * 1.35, 0); const q = grp(mesh(sph().scale(s, s * .75, s * .75), m, [0, s * .7, 0]), hd); q.position.set(x + i * s * 1.1, 0, z + (i % 2) * s * 1.9); q.rotation.y = 2.5 - i; q.userData.hd = hd; g.add(q); }); return { at: 'ground', obj: g, tick: (dt, t) => g.children.forEach((q, i) => { q.userData.hd.rotation.z = .5 + .35 * Math.sin(t * 7 + i * 2); q.userData.hd.position.y = s * (1.4 + .16 * Math.sin(t * 7 + i * 2)); }) }; },
    feather: (c, k, n, l) => many(featherGeo(l), std(c, { side: THREE.DoubleSide }), n, flat(k, .3, 11, .4), { food: false }),
    down: (c, k, n, s) => air(sph(6, 5).scale(s, s * .5, s), std(c, { transparent: true, opacity: s > 1.2 ? .22 : .85, depthWrite: s <= 1.2 }), n, -2, 3), bubble: (c, k, n, s) => air(sph(18, 12).scale(s, s, s), new THREE.MeshPhysicalMaterial({ color: c, roughness: .02, transparent: true, opacity: .28, iridescence: 1, depthWrite: false }), n, 5, 3),
    spray: (c, k, n, s) => { const [x, z] = spot(k, 0, .8), one = n < 10; return many(sph(6, 5).scale(s, s * 1.4, s), std(c, { roughness: .05, transparent: true, opacity: .8 }), n, () => ({ p: V(), r: [0, 0, 0], s: 1 }), { food: false, tick: (dt, t, P) => P.forEach((q, i) => { const u = (t * (one ? .7 : 1.1) + hash(i)) % 1, a = i * 2.4; one ? q.p.set(x, 18 * (1 - u * u), z) : q.p.set(x + Math.cos(a) * u * 9, 1 + 60 * u * (1 - u), z + Math.sin(a) * u * 9); }) }); },
    bowl: (c, k, r, h) => { const [x, z] = spot(k, 0, 1), pts = [[r * .6, 0], [r, h], [r * .92, h], [r * .55, h * .2], [0, h * .2]].map(p => new THREE.Vector2(...p)), pot = h > 10; return { at: 'ground', obj: grp(mesh(new THREE.LatheGeometry(pts, 36), std(c, { side: THREE.DoubleSide }), [x, 0, z]), mesh(new THREE.CircleGeometry(r * .88, 36), std(pot ? '#3b2a1c' : '#7fa9bb', { roughness: pot ? 1 : .03 }), [x, h * .82, z], [-Math.PI / 2, 0, 0])) }; },
    tin: (c, k, n, r, h) => { const [x, z] = spot(k, 0, h > 30 ? 1.7 : 1), up = h > 30; return { at: 'ground', obj: mesh(new THREE.CylinderGeometry(r * .92, r, h, 28), std(c, { roughness: .25, metalness: .3 }), [x, up ? h / 2 : r, z], up ? [0, 0, 0] : [Math.PI / 2, 0, hash(k) * 6]) }; },
    cone: (c, k, n, r, h) => { const [x, z] = spot(k, 0, 1.3); return { at: 'ground', obj: grp(mesh(new THREE.CylinderGeometry(1.4, r, h, 28), std(c), [x, h / 2, z]), mesh(new THREE.CylinderGeometry(r * .57, r * .74, h * .2, 28), std('#f5f3ee'), [x, h * .5, z]), mesh(new THREE.BoxGeometry(r * 2.5, 1.4, r * 2.5), std(c), [x, .7, z])) }; },
    bench: c => ({ at: 'ground', obj: grp(...range(4).map(i => mesh(new THREE.BoxGeometry(130, 3, 8), std(c), [0, 42, -45 - i * 10])), ...range(2).map(i => mesh(new THREE.BoxGeometry(130, 9, 3), std(c), [0, 58 + i * 14, -78 - i * 3])), ...[-50, 50].map(x => mesh(new THREE.BoxGeometry(5, 42, 36), std('#2e3236'), [x, 20, -60]))) }),
    rail: c => ({ at: 'ground', obj: grp(mesh(new THREE.BoxGeometry(150, 4, 5), std(c), [0, 80, -45]), ...range(16).map(i => mesh(new THREE.CylinderGeometry(.8, .8, 80, 8), std(c), [i * 10 - 75, 40, -45]))) }),
    spikes: (c, k, n) => many(new THREE.CylinderGeometry(.03, .1, 11, 5).translate(0, 5.5, 0), std(c, { metalness: .8, roughness: .3 }), n, i => ({ p: V(i * 1.4 - 22, 0, -18), r: [(i % 3 - 1) * .5, 0, .1 * (hash(i) - .5)], s: 1 }), { food: false }),
    bird: (c, k, n, s) => { const g = grp(), m = std(c); range(n).forEach(i => { const [x, z] = spot(k + i * .13, i, 1), hd = grp(mesh(sph().scale(s * .3, s * .3, s * .28), m), mesh(new THREE.ConeGeometry(s * .09, s * .35, 8), std('#4a4238'), [s * .4, 0, 0], [0, 0, -Math.PI / 2])); hd.position.set(s * .6, s * 1.3, 0); const q = grp(mesh(sph(18, 12).scale(s * .8, s * .5, s * .45), m, [0, s * .8, 0], [0, 0, .35]), mesh(new THREE.BoxGeometry(s * .9, s * .07, s * .3), std(shade(c, .7)), [-s, s * .6, 0], [0, 0, .25]), ...[1, -1].map(d => mesh(new THREE.CylinderGeometry(s * .03, s * .03, s * .5, 5), std('#7a5a4a'), [0, s * .22, d * s * .18])), hd); q.position.set(x, 0, z); q.rotation.y = hash(i + k) * 6; q.userData = { hd, i }; g.add(q); });
      return { at: 'ground', obj: g, tick: (dt, t) => g.children.forEach(q => { const u = q.userData, p = Math.max(0, Math.sin(t * 1.7 + u.i * 2.1)) ** 6; q.rotation.z = -.7 * p; u.hd.rotation.y = .6 * Math.sin(Math.floor(t * 1.2 + u.i) * 2.3); q.position.y = Math.abs(Math.sin(t * 5 + u.i)) * s * .12 * (Math.sin(t * .8 + u.i) > .6 ? 1 : 0); }) }; },
    mouse: (c, k, n, s) => { const m = std(c), q = grp(mesh(sph().scale(s, s * .55, s * .55), m, [0, s * .5, 0]), mesh(new THREE.ConeGeometry(s * .35, s, 10), m, [s * 1.1, s * .45, 0], [0, 0, -Math.PI / 2]), ...[1, -1].map(d => mesh(sph(10, 8).scale(s * .06, s * .24, s * .22), std('#c79a8e'), [s * .75, s * .95, d * s * .3])), mesh(new THREE.CylinderGeometry(.06, .16, s * 2, 5), std('#c79a8e'), [-s * 1.8, s * .3, 0], [0, 0, Math.PI / 2 - .1])); return { at: 'ground', obj: grp(q), tick: (dt, t) => { const u = t * .5; q.position.set(-10 + 34 * Math.cos(u), 0, 34 * Math.sin(u)); q.rotation.y = -u - Math.PI / 2; } }; },
    cat: c => { const m = std(c), h = grp(mesh(sph().scale(6, 5.5, 5.5), m), ...[1, -1].map(d => mesh(new THREE.ConeGeometry(2, 4, 4), m, [0, 6, d * 3.2])), ...[1, -1].map(d => mesh(sph(8, 6).scale(.7, .9, .7), std('#b7d640', { emissive: '#4a5a10' }), [5.2, 1, d * 2]))); h.position.set(17, 21, 0); const tail = mesh(new THREE.CylinderGeometry(1.1, 1.6, 26, 8).translate(0, 13, 0), m, [-17, 17, 0], [0, 0, .7]); const q = grp(mesh(sph(20, 14).scale(18, 7.5, 7), m, [0, 15, 0]), ...[[11, 4], [11, -4], [-11, 4], [-11, -4]].map(([x, z]) => mesh(new THREE.CylinderGeometry(1.7, 1.5, 13, 8), m, [x, 6.5, z])), h, tail); q.position.set(-95, 0, -120); q.rotation.y = -.9; return { at: 'ground', obj: q, tick: (dt, t) => { tail.rotation.x = .5 * Math.sin(t * 2.2); h.rotation.y = .15 * Math.sin(t * .7); q.position.y = -1.5 + .4 * Math.sin(t * 9) * (Math.sin(t * .6) > .5 ? 1 : 0); } }; },
    shadow: () => { const s = new THREE.Shape([[24, 0], [10, 7], [6, 46], [-6, 50], [-6, 8], [-28, 10], [-28, -10], [-6, -8], [-6, -50], [6, -46], [10, -7]].map(p => new THREE.Vector2(...p))), q = new THREE.Mesh(new THREE.ShapeGeometry(s).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ color: '#000', transparent: true, opacity: .33, depthWrite: false })); return { at: 'ground', obj: grp(q), tick: (dt, t) => { const u = t * .45; q.position.set(70 * Math.cos(u), .15, 70 * Math.sin(u)); q.rotation.y = -u - Math.PI / 2; } }; },
  };
  function eggGeo(s, lop, rough) { const g = new THREE.SphereGeometry(s, 28, 20), p = g.attributes.position, col = []; for (let i = 0; i < p.count; i++) { const x = p.getX(i) / s, k = 1 - .13 * x; p.setXYZ(i, p.getX(i) * lop, p.getY(i) * k * (rough ? 1 + .05 * Math.sin(x * 9) : 1), p.getZ(i) * k * (lop > 1.5 ? .8 + .2 * x : 1)); const d = hash(Math.floor(p.getX(i) * 4) + Math.floor(p.getY(i) * 4) * 7.1 + Math.floor(p.getZ(i) * 4) * 3.3) > .72 ? .62 : 1; col.push(d, d * .95, d * .85); } g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3)); g.computeVertexNormals(); return g; }
  function featherGeo(l) { const s = new THREE.Shape(), N = 14; for (let j = 0; j <= N; j++) { const u = j / N; s[j ? 'lineTo' : 'moveTo'](u * l, l * .13 * Math.sin(Math.PI * u ** .8) ** .7); } for (let j = N; j >= 0; j--) { const u = j / N; s.lineTo(u * l, -l * .08 * Math.sin(Math.PI * u ** .8) ** .7); } const g = new THREE.ShapeGeometry(s).rotateX(-Math.PI / 2), p = g.attributes.position; for (let i = 0; i < p.count; i++) p.setY(i, .1 * l * (p.getX(i) / l - .4) ** 2); g.computeVertexNormals(); return g; }
  function air(geo, mat, n, speed, sway) { const r = many(geo, mat, n, i => ({ p: V((hash(i) - .5) * 110, hash(i + .5) * 60, (hash(i + .25) - .5) * 110), r: [i, i * 2, 0], s: lerp(.6, 1.4, hash(i + 2)) }), { food: false, tick: (dt, t, P) => P.forEach((q, i) => { q.p.y = (q.p.y + speed * dt * (.6 + hash(i)) + 60) % 60; q.p.x += Math.sin(t + i) * sway * dt; q.r[0] += dt * hash(i); }) }); r.obj.castShadow = false; r.at = 'world'; return r; }
  function crawl(c, k, n, l, legs, wings) { // body, legs and wings as one geometry per part, moved together
    const g = grp(), m = std(c, { roughness: .35 }), leg = new THREE.CylinderGeometry(l * .025, l * .015, l * .55, 4).translate(0, -l * .2, 0), wg = new THREE.CircleGeometry(1, 12).scale(l * .5, l * (l > 1.4 ? .38 : .2), 1).translate(-l * .3, l * (l > 1.4 ? .38 : .2), 0).rotateX(-Math.PI / 2), wm = l > 1.4 && l < 3 ? std(c, { side: THREE.DoubleSide }) : new THREE.MeshStandardMaterial({ color: '#dfe8ee', transparent: true, opacity: .5, side: THREE.DoubleSide });
    range(n).forEach(i => { const q = grp(mesh(sph(10, 8).scale(l * .3, l * .19, l * .2), m, [-l * .25, l * .24, 0]), mesh(sph(8, 6).scale(l * .16, l * .13, l * .13), m, [l * .1, l * .24, 0]), mesh(sph(8, 6).scale(l * .12, l * .11, l * .12), m, [l * .32, l * .25, 0])), L = [], W = [];
      if (n < 20) for (let j = 0; j < legs; j++) { const d = j % 2 ? 1 : -1, x = mesh(leg, m, [l * (.22 - .3 * Math.floor(j / 2) / (legs / 2 - 1)), l * .24, d * l * .1], [d * -1, 0, 0]); L.push(x); q.add(x); } if (wings) for (const d of [1, -1]) { const x = mesh(wg, wm, [0, l * .36, 0]); x.scale.z = -d; W.push(x); q.add(x); }
      const [x, z] = near(k, wings ? 15 : 8)(i); q.userData = { x, z, L, W, gone: -1 }; g.add(q); });
    return { at: 'ground', obj: g, tick: (dt, t) => g.children.forEach((q, i) => { const u = q.userData, w = .5 + hash(i + k), a = t * w * (wings ? 1.3 : .35) + i * 2, R = wings ? 7 : 2.6; if (u.gone >= 0 && (u.gone += dt) > 9) u.gone = -1; q.visible = u.gone < 0; q.position.set(u.x + Math.cos(a) * R, wings ? 9 + 14 * hash(i) + 3 * Math.sin(t * 2.1 + i) : 0, u.z + Math.sin(a * 1.3) * R); q.rotation.y = -Math.atan2(1.3 * Math.cos(a * 1.3), -Math.sin(a)); u.L.forEach((x, j) => { x.rotation.z = .35 * Math.sin(t * 22 * w + j * 2.2); }); u.W.forEach((x, j) => { x.rotation.x = (j ? 1 : -1) * (.3 + .8 * Math.sin(t * (l > 1.4 ? 14 : 60) + i)); }); }),
      eat: at => { let best, bd = 5.5; for (const q of g.children) { const e = Math.hypot(q.position.x + g.position.x - at.x, q.position.z - at.z); if (q.userData.gone < 0 && q.position.y < 6 && e < bd) { bd = e; best = q; } } if (best) best.userData.gone = 0; return !!best; } };
  }
  return S;
})();
// One dropping: white rim, dark core. Also used by the Poop action.
function splat(c = '#f1f0ea', s = 1.5, k = 0) { const g = grp(), m = std(c, { roughness: .4 }); range(6).forEach(i => { const a = i * 1.05 + k, r = i ? s * .75 : 0; g.add(mesh(new THREE.SphereGeometry(1, 14, 6).scale(s * (i ? .2 + .4 * hash(i + k) : .8), .07 * s, s * (i ? .2 + .3 * hash(i + k + 3) : .72)), m, [Math.cos(a) * r, .03, Math.sin(a) * r], [0, a, 0])); }); g.add(mesh(new THREE.TorusGeometry(s * .26, s * .1, 6, 14, 4.6).scale(1, 1, .7), std('#3d4128', { roughness: .5 }), [0, .09 * s, 0], [-Math.PI / 2, 0, k])); return g; }
const LIST = []; for (const [group, text] of Object.entries(TABLE)) for (const row of text.split('\n')) { const [name, shape, color, args] = row.split('|'), k = LIST.length * 1.7 + 1; LIST.push([name.toLowerCase().replace(/[^a-z]+/g, '-'), name, () => SHAPES[shape](color, k, ...args.split(',').map(Number)), group]); }
const OLD = { crumbs: 'City food', seeds: 'Seeds and grain', corn: 'Seeds and grain', burek: 'City food', gevrek: 'City food', puddle: 'Water', leaves: 'Greens and minerals', cup: 'City things', eggs: 'Eggs and family', wire: 'City things', pedestal: 'City things', rain: 'Weather', snow: 'Weather', wind: 'Weather', flock: 'Neighbours' };
// The older foods: scattered crumbs vanish one by one, a whole burek or gevrek shrinks bite by bite.
function edible(p) {
  const obj = p.obj, d = new THREE.Object3D(), tick = p.tick;
  if (obj.isInstancedMesh) {
    const P = range(obj.count).map(i => { const m = new THREE.Matrix4(); obj.getMatrixAt(i, m); return m; }), gone = new Float32Array(obj.count).fill(-1), v = new THREE.Vector3();
    const set = (i, m) => { obj.setMatrixAt(i, m); obj.instanceMatrix.needsUpdate = true; };
    p.eat = at => { let best = -1, bd = 5.5; P.forEach((m, i) => { v.setFromMatrixPosition(m); const e = Math.hypot(v.x + obj.position.x - at.x, v.z - at.z); if (gone[i] < 0 && e < bd) { bd = e; best = i; } }); if (best < 0) return false; gone[best] = 0; d.position.setFromMatrixPosition(P[best]); d.scale.setScalar(1e-4); d.updateMatrix(); set(best, d.matrix); return true; };
    p.tick = (dt, t) => { tick?.(dt, t); gone.forEach((g, i) => { if (g >= 0 && (gone[i] += dt) > 9) { gone[i] = -1; set(i, P[i]); } }); };
  } else {
    const c = new THREE.Box3().setFromObject(obj).getCenter(new THREE.Vector3()).setY(0), inner = new THREE.Group(); inner.add(...obj.children); obj.add(inner); let left = 1, rest = 0;
    const size = () => { const s = Math.max(left, 1e-4); inner.scale.setScalar(s); inner.position.copy(c).multiplyScalar(1 - s); };
    p.eat = at => { if (left <= 0 || Math.hypot(c.x + obj.position.x - at.x, c.z - at.z) > 11) return false; left = left < .2 ? 0 : left - .12; rest = 0; size(); return true; };
    p.tick = (dt, t) => { tick?.(dt, t); if (left < 1 && (rest += dt) > 9) { left = 1; size(); } };
  }
  return p;
}
const all = [...PigeonProps.PROPS.map(p => [p[0], p[1], ['crumbs', 'seeds', 'corn', 'burek', 'gevrek'].includes(p[0]) ? () => edible(p[2]()) : p[2], OLD[p[0]] || 'Worn and carried']), ...LIST], order = [...Object.keys(TABLE), 'Weather', 'Worn and carried'];
PigeonProps.PROPS = all.sort((a, b) => order.indexOf(a[3]) - order.indexOf(b[3])); PigeonProps.splat = splat;
})();
