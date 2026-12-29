// Viewer: scene, camera, sliders, action list, first-person mode, GLB export.
(() => {
const T = THREE, { V, clamp, lerp, ss, hash, D2R } = PigeonModel.util, $ = id => document.getElementById(id), A = PigeonActions;
const renderer = new T.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' }); document.body.prepend(renderer.domElement); const cv = renderer.domElement;
renderer.setPixelRatio(Math.min(devicePixelRatio, 2)); renderer.shadowMap.enabled = true; renderer.shadowMap.type = T.PCFSoftShadowMap; renderer.toneMapping = T.ACESFilmicToneMapping;
const scene = new T.Scene(), cam = new T.PerspectiveCamera(32, 1, .4, 90000); cam.position.set(52, 27, 60);
const orbit = new OrbitControls(cam, cv); orbit.target.set(-1, 13, 0); orbit.enableDamping = true; orbit.minDistance = 9; orbit.maxDistance = 420; orbit.maxPolarAngle = 1.75;
scene.environment = new T.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), .03).texture;
const sun = new T.DirectionalLight('#fff', 3), hemi = new T.HemisphereLight('#fff', '#777', .6); sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048); sun.shadow.bias = -.0004; sun.shadow.normalBias = .06; scene.add(sun, sun.target, hemi);
const LIGHT = { Day: ['#fff1dc', 2.9, .3, '#7f9dac', '#b9c6ca', [34, 54, 40], .82], Overcast: ['#e6edf2', 1.1, .75, '#a3adb2', '#c0c6c8', [10, 70, 20], 1], Sunset: ['#ff9a52', 3.6, .3, '#5f6f92', '#f0a77c', [62, 17, 26], 1], Night: ['#8fb0ff', .8, .09, '#0d1526', '#22304a', [-26, 50, 34], 1.1] };
let light = 'Day';
const sky = new T.Mesh(new T.SphereGeometry(80000, 32, 16), new T.ShaderMaterial({ side: T.BackSide, depthWrite: false, uniforms: { a: { value: new T.Color() }, b: { value: new T.Color() } }, vertexShader: 'varying vec3 d;void main(){d=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}', fragmentShader: 'uniform vec3 a,b;varying vec3 d;void main(){float y=normalize(d).y;gl_FragColor=vec4(mix(b,a,smoothstep(-.02,.55,y)),1.);\n#include <colorspace_fragment>\n}' })); sky.frustumCulled = false; scene.add(sky);
function setLight(k) { light = k; const [c, i, e, a, b, p, x] = LIGHT[k]; sun.color.set(c); sun.intensity = i; scene.environmentIntensity = e * 1.5; hemi.intensity = e * .9; sky.material.uniforms.a.value.set(a); sky.material.uniforms.b.value.set(b); sun.userData.dir = V(...p).normalize(); renderer.toneMappingExposure = x; scene.fog = new T.Fog(b, 6000, 42000); }

// ---- ground: stone paving for the viewer, a measured grid for flight
const paving = (() => { const c = document.createElement('canvas'); c.width = c.height = 1024; const x = c.getContext('2d'), n = 6, s = 1024 / n; x.fillStyle = '#6d6a65'; x.fillRect(0, 0, 1024, 1024);
  for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) { const k = hash(i + j * 9), g = 150 + k * 26; x.fillStyle = `rgb(${g},${g - 4},${g - 11})`; x.fillRect(i * s + 2, j * s + 2, s - 4, s - 4); }
  for (let i = 0; i < 26000; i++) { x.fillStyle = `rgba(${hash(i) > .5 ? '255,250,240' : '30,28,26'},${.05 + .1 * hash(i + .4)})`; x.fillRect(hash(i + .1) * 1024, hash(i + .2) * 1024, 1 + 2 * hash(i + .3), 1 + 2 * hash(i + .6)); }
  const t = new T.CanvasTexture(c); t.wrapS = t.wrapT = T.RepeatWrapping; t.repeat.set(10, 10); t.colorSpace = T.SRGBColorSpace; t.anisotropy = 8; return t; })();
const floor = new T.Mesh(new T.CircleGeometry(600, 64), new T.MeshStandardMaterial({ map: paving, roughness: .9, transparent: true })); floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true; scene.add(floor);
floor.material.onBeforeCompile = s => { s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec2 vP;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvP=position.xy;'); s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec2 vP;').replace('#include <opaque_fragment>', 'diffuseColor.a*=1.-smoothstep(110.,480.,length(vP));\n#include <opaque_fragment>'); };
const world = new T.Group(); world.visible = false; scene.add(world);
const grid = new T.Mesh(new T.PlaneGeometry(120000, 120000), new T.MeshStandardMaterial({ color: '#7d8b90', roughness: 1 })); grid.rotation.x = -Math.PI / 2; grid.receiveShadow = true; world.add(grid);
grid.material.onBeforeCompile = s => { s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vW;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvW=(modelMatrix*vec4(position,1.)).xyz;');
  s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 vW;float gl(float st,float w){vec2 q=vW.xz/st,f=fwidth(q),d=abs(fract(q-.5)-.5);vec2 l=1.-smoothstep(vec2(w/st),vec2(w/st)+f*1.5,d);return max(l.x,l.y)*(1.-smoothstep(.15,.6,max(f.x,f.y)));}')
  .replace('#include <color_fragment>', '#include <color_fragment>\ndiffuseColor.rgb=mix(diffuseColor.rgb,vec3(.42,.5,.53),gl(10.,.12)*.55);diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.85,.9,.92),gl(100.,.5)*.8);diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.95,.62,.03),gl(1000.,2.5));'); };
{ const g = new T.CylinderGeometry(6, 6, 100, 10), n = 25 * 10, m = new T.InstancedMesh(g, new T.MeshStandardMaterial({ roughness: .8 }), n), o = new T.Object3D(); let k = 0; // striped 10 m poles, one band per metre
  for (let i = 0; i < 25; i++) for (let j = 0; j < 10; j++) { o.position.set((i % 5 - 2) * 3000 + 1500, 50 + j * 100, (Math.floor(i / 5) - 2) * 3000 + 1500); o.updateMatrix(); m.setMatrixAt(k, o.matrix); m.setColorAt(k++, new T.Color(j % 2 ? '#f4f2ec' : '#c8202c')); } m.frustumCulled = false; world.add(m); }

// ---- the bird
const bird = new T.Group(), inner = new T.Group(); bird.add(inner); scene.add(bird);
const wear = new PigeonWear.Wear(), painter = new PigeonPaint.Painter(renderer, Math.min(innerWidth < 860 ? 2048 : 4096, renderer.capabilities.maxTextureSize));
function plumage(painter) {
const mat = new T.MeshPhysicalMaterial({ map: painter.map, normalMap: painter.normal, roughnessMap: painter.packed, aoMap: painter.packed, aoMapIntensity: .8, roughness: 1, metalness: 0, side: T.DoubleSide, alphaTest: .45, specularIntensity: .55 }); mat.normalScale.set(.8, .8);
mat.onBeforeCompile = s => { s.fragmentShader = s.fragmentShader.replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>
 float shine=texture2D(roughnessMap,vRoughnessMapUv).b; float nv=abs(dot(normal,normalize(vViewPosition))); vec3 shineC=mix(vec3(.62,.10,.55),vec3(.04,.62,.34),smoothstep(.28,.8,nv)); diffuseColor.rgb=mix(diffuseColor.rgb,shineC*(.06+.9*dot(diffuseColor.rgb,vec3(.333))),shine*.21*(.55+.45*texture2D(normalMap,vNormalMapUv).g*2.-.2));`)
 .replace('#include <lights_physical_fragment>', '#include <lights_physical_fragment>\n material.specularColor=mix(material.specularColor,shineC*.26,min(1.,shine)*.8);'); };
return mat; }
const mat = plumage(painter);
let info, rig, mesh, helper, B, props = {}, propOn = new Set(), helpers = {};
function skin(info, rig, material) { const m = new T.SkinnedMesh(info.geometry, material); m.name = 'Pigeon'; m.add(rig.bones[0]); m.bind(new T.Skeleton(rig.bones, info.bones.map(b => new T.Matrix4().makeTranslation(-b.p.x, -b.p.y, -b.p.z))), new T.Matrix4()); m.castShadow = m.receiveShadow = true; m.frustumCulled = false; m.position.y = info.extraLeg; return m; }
let repaint = true;
function sampleBird(seed) {
  B = PigeonBirds.sample(seed); if (mesh) { inner.remove(mesh); mesh.geometry.dispose(); mesh.skeleton.dispose(); } if (helper) { scene.remove(helper); helper = null; }
  info = PigeonModel.build(B.shape); rig = new PigeonRig.Rig(info); mesh = skin(info, rig, mat); inner.add(mesh); inner.scale.setScalar(B.shape.size); painter.set(B.look, info); wear.seed = 1 + seed % 97; for (const m of flock) scene.remove(m); flock.length = 0;
  if (player) { player.setInfo(info); player.reset(); } for (const id of propOn) { delete props[id]; addProp(id); } sound.voice = clamp(1 / B.shape.size ** 1.4 * lerp(.93, 1.07, hash(seed + .5)), .75, 1.4); setWear(); showBird(); if (helpers.Skeleton) toggleHelper('Skeleton', true);
}
function setWear() { wear.amount = +$('wear').value / 100; wear.update(); wear.apply(rig, B.ringed || propOn.has('ring')); repaint = true; $('wv').textContent = $('wear').value + '%'; const n = B.name(wear.amount); $('n1').textContent = n[0]; $('n2').textContent = n[1]; if (tab === 'wear') levels(); }

// ---- props
const flock = [];
function addProp(id) { const p = props[id] = PigeonProps.PROPS.find(p => p[0] === id)[2](); if (p.at === 'world') bird.add(p.obj); else if (p.at === 'ground') scene.add(p.obj); else { const i = info.map[p.at], g = new T.Group(), hs = p.at === 'head' ? B.shape.headS : p.at === 'body' ? B.shape.bodyW : B.shape.neckW; g.add(p.obj); p.obj.position.sub(V(...REST[p.at])); g.scale.setScalar(hs); rig.bones[i].add(g); p.holder = g; }
  if (p.flock) for (let i = 0; i < 5; i++) { const m = new T.SkinnedMesh(info.geometry, mat); const r = new PigeonRig.Rig(info); m.add(r.bones[0]); m.bind(new T.Skeleton(r.bones, mesh.skeleton.boneInverses), new T.Matrix4()); m.castShadow = m.receiveShadow = true; m.frustumCulled = false; const a = 1.1 + i * 1.02; m.position.set(Math.cos(a) * 42, info.extraLeg * B.shape.size, Math.sin(a) * 42); m.rotation.y = hash(i) * 6.3; m.scale.setScalar(B.shape.size * (.92 + .13 * hash(i + 2))); m.userData = { r, i }; r.mods = rig.mods; scene.add(m); flock.push(m); } }
const REST = (() => { const i = PigeonModel.build(); return Object.fromEntries(['head', 'body', 'neck2', 'neck3'].map(n => [n, i.bones[i.map[n]].p.toArray()])); })(); REST.head = [7, 23.9, 0]; REST.neck2[1] += .25; REST.neck3[1] += .7; // props are modelled before the neck is shortened
function dropProp(id) { const p = props[id]; if (!p) return; (p.holder || p.obj).removeFromParent(); if (p.flock) { flock.forEach(m => scene.remove(m)); flock.length = 0; } delete props[id]; }
function toggleProp(id) { setTimeout(mark); if (propOn.has(id)) { propOn.delete(id); if (id !== 'ring') dropProp(id); sound.remove(id); } else { propOn.add(id); if (id !== 'ring') addProp(id); const e = PigeonProps.PROPS.find(p => p[0] === id) || [id, id]; sound.add(id, [e[0], e[1], e[4], e[5]]); } if (id === 'ring') setWear(); }
function toggleHelper(k, on) { helpers[k] = on; if (k === 'Skeleton') { if (helper) { scene.remove(helper); helper = null; } if (on) { helper = new T.SkeletonHelper(mesh); helper.material.depthTest = false; scene.add(helper); } } if (k === 'Wireframe') { mat.wireframe = on; } if (k === 'Plain clay') { mat.map = on ? null : painter.map; mat.needsUpdate = true; } if (k === 'Turntable') orbit.autoRotate = on; }

const sound = new PigeonSounds.Sound(); for (const e of ['pointerdown', 'keydown']) addEventListener(e, () => sound.start(), true); // browsers allow sound only after a click or key
const mute = on => { sound.set(on); $('mute').setAttribute('aria-pressed', on); if (tab === 'scene') pane(); }; $('mute').onclick = () => mute(!sound.on);
Object.assign(PigeonNeighbours.env, { renderer, plumage, skin });

// ---- action playback
const act = new PigeonPerformer.Performer(); let time = 0, slow = 1, scroll = 0, lastScroll = 0, spinY = 0;

function play(id) { if (fp && act.over.some(o => o.a.id === id)) return; if (act.play(id)) mark(); }
function mark() { document.querySelectorAll('#list button').forEach(b => b.dataset.prop ? b.setAttribute('aria-pressed', propOn.has(b.dataset.prop)) : b.classList.toggle('on', b.dataset.id === act.base.id)); }
function studioPose(dt) {
  const c = { ...act.pose(dt) };
  if (props.wind) { c.ruff += .16 + .1 * Math.sin(time * 5) * Math.sin(time * 1.7); c.ty += 5 * Math.sin(time * 3.1); c.roll += 1.5 * Math.sin(time * 2.3); } if (props.wire && c.alt < .5 && Math.abs(c.vx) < 1) { c.cuL += .8; c.cuR += .8; }
  return c;
}

// ---- first person
let player = null, fp = false, chase = false; const inp = { yaw: 0, pitch: 0 };
const KEY = { KeyW: 'fwd', ArrowUp: 'fwd', KeyS: 'back', ArrowDown: 'back', KeyA: 'left', ArrowLeft: 'left', KeyD: 'right', ArrowRight: 'right', Space: 'up', ShiftLeft: 'fast', ShiftRight: 'fast', KeyQ: 'rollL', KeyE: 'rollR', KeyX: 'tumble', KeyZ: 'spin', KeyF: 'hover' };
const QUICK = { Digit1: 'peck', Digit2: 'coo', Digit3: 'ruffle-and-shake', Digit4: 'stretch-left-wing-and-leg', Digit5: 'bow-and-coo', Digit6: 'drink', Digit7: 'poop' };
$('keys').innerHTML = '<div>' + [['Mouse', 'turn the head, up to the neck’s limit'], ['W S', 'walk, or flap and brake in the air'], ['A D', 'turn the body'], ['Shift', 'run, or dive'], ['Space', 'tap to jump, hold for a second to take off, flap'], ['Alt', 'hold to look around without steering'], ['F', 'hover'], ['Q E', 'barrel roll'], ['X Z', 'tumble, spin'], ['1–7', 'peck, coo, ruffle, stretch, bow, drink, poop'], ['V', 'chase camera'], ['M', 'sound on or off'], ['R', 'back to the start']].map(([k, t]) => `<span>${k.split(' ').map(x => `<kbd>${x}</kbd>`).join('')}</span><span>${t}</span>`).join('') + '</div>';
function enter(on) { fp = on; document.body.classList.toggle('fp', on); world.visible = on; floor.visible = !on; orbit.enabled = !on; act.over = []; for (const k in inp) inp[k] = 0; if (on) { poops.clear(); player = new PigeonPlayer.Player(info); cv.requestPointerLock?.()?.catch?.(() => {}); } else { player = null; document.exitPointerLock?.(); poops.clear(); bird.position.set(0, 0, 0); bird.rotation.y = 0; cam.fov = 32; cam.up.set(0, 1, 0); cam.position.set(52, 27, 60); orbit.target.set(-1, 13, 0); cam.updateProjectionMatrix(); } document.activeElement?.blur(); }
addEventListener('keydown', e => { if (!fp || e.target.type === 'search') return; if (KEY[e.code]) { inp[KEY[e.code]] = 1; e.preventDefault(); } if (e.key === 'Alt') { inp.free = 1; e.preventDefault(); } if (e.repeat) return; if (e.code === 'Space') inp.tap = 1; if (e.code === 'KeyM') mute(!sound.on); if (e.code === 'KeyV') chase = !chase; if (e.code === 'KeyR') player.reset(); if (QUICK[e.code] && (player.mode === 'ground' || e.code === 'Digit7')) play(QUICK[e.code]); });
addEventListener('keyup', e => { if (KEY[e.code]) inp[KEY[e.code]] = 0; if (e.key === 'Alt') { inp.free = 0; e.preventDefault(); } }); addEventListener('blur', () => { for (const k in inp) inp[k] = 0; });
let drag = false; cv.addEventListener('pointerdown', e => { if (!fp) return; drag = true; if (e.button === 2) inp.free = 1; if (document.pointerLockElement !== cv) cv.requestPointerLock?.()?.catch?.(() => {}); else if (e.button === 0 && player.mode === 'ground') play('peck'); }); addEventListener('pointerup', e => { drag = false; if (e.button === 2) inp.free = 0; }); cv.addEventListener('contextmenu', e => fp && e.preventDefault());
addEventListener('pointermove', e => { if (fp && (drag || document.pointerLockElement === cv)) { inp.yaw -= e.movementX * .13; inp.pitch -= e.movementY * .13; } });
cv.addEventListener('wheel', e => { if (fp) chaseD = clamp(chaseD * (1 + Math.sign(e.deltaY) * .1), 45, 400); }, { passive: true }); let chaseD = 95;
function fpCamera(dt, c) {
  const s = B.shape.size, W = rig.W[info.map.head], p = player, yaw = p.heading + p.look.yaw * D2R, vr = p.view || { roll: 0, pitch: 0 };
  const headW = q => V(q.x, q.y + info.extraLeg, q.z).applyAxisAngle(V(0, 1, 0), p.heading).add(p.pos);
  const at = headW(W.p); // the bobbing head, softened by the slider
  if (p.mode === 'ground') { const calm = headW(V(info.head.x, c.H.y, c.H.z * 0)); at.lerp(calm, 1 - $('bobs').value / 100); }
  const e = new T.Euler((p.look.pitch + vr.pitch) * D2R, yaw - Math.PI / 2, -vr.roll * D2R, 'YXZ'), q = new T.Quaternion().setFromEuler(e);
  if (chase) { const f = V(0, 0, -1).applyQuaternion(new T.Quaternion().setFromEuler(new T.Euler(clamp(p.look.pitch * .8, -70, 60) * D2R, yaw - Math.PI / 2, 0, 'YXZ'))), t = p.pos.clone().add(V(0, 15, 0)); cam.position.copy(t).addScaledVector(f, -chaseD).add(V(0, 12, 0)); cam.position.y = Math.max(cam.position.y, 2); cam.position.multiplyScalar(s); cam.up.set(0, 1, 0); cam.lookAt(t.multiplyScalar(s)); }
  else { cam.quaternion.copy(q); cam.position.copy(at.add(V(0, .9, -1.7).applyQuaternion(q)).multiplyScalar(s)); }
  const fov = chase ? 45 : 78 + 14 * ss(900, 3000, p.v); if (Math.abs(cam.fov - fov) > .05) { cam.fov = lerp(cam.fov, fov, 1 - Math.exp(-6 * dt)); cam.updateProjectionMatrix(); }
}
let hudT = 0;

// ---- eating and droppings
const poops = new T.Group(); scene.add(poops); const beakP = V(), tailP = V(); let bite = 0;
function dropPoop() { rig.bones[info.map.tail].getWorldPosition(tailP); const m = new T.Mesh(new T.SphereGeometry(.5, 10, 8), new T.MeshStandardMaterial({ color: '#f1f0ea', roughness: .4 })); m.position.copy(tailP); m.userData.v = V(); if (fp && player.mode !== 'ground') m.userData.v.copy(player.dir()).multiplyScalar(player.v * Math.cos(player.gamma * D2R)).setY(player.vy || 0); poops.add(m); if (poops.children.length > 60) poops.remove(poops.children[0]); }
function body(dt, moved) {
  for (const o of act.over) if (o.a.id === 'poop' && o.t >= .6 && !o.done) { o.done = 1; dropPoop(); }
  for (const m of [...poops.children]) { const v = m.userData.v; if (!fp) m.position.x -= moved; if (v) { v.y -= 981 * dt; m.position.addScaledVector(v, dt); if (m.position.y <= .1) { const s = PigeonProps.splat('#f1f0ea', 1.1 + Math.min(1.6, -v.y / 700), poops.children.length + time); s.position.set(m.position.x, .03, m.position.z); poops.remove(m); poops.add(s); sound.emit('splat', .8); } } else if (m.position.x < -160) poops.remove(m); }
  bite -= dt; const b = rig.bones[info.map.beakTip]; b.getWorldPosition(beakP); if (beakP.y < 4 && bite < 0) for (const id in props) if (props[id].eat?.(beakP)) { bite = .28; sound.emit(sound.things[id]?.eat || 'gulp', .9); }
}

// ---- frame
function step(dt) {
  time += dt; let c;
  if (repaint) { painter.paint(wear.levels, wear.seed); repaint = false; }
  const adt = dt * slow * wear.speed;
  if (fp) { c = player.update(dt, inp); inp.yaw = inp.pitch = inp.tap = 0; act.overlays(c, dt); if (player.mode === 'ground' && player.v < 3) A.idle(c, time, 0); bird.position.copy(player.pos).multiplyScalar(B.shape.size); bird.rotation.y = player.heading; }
  else { c = studioPose(adt); const s = B.shape.size, wire = props.wire ? .6 : 0; bird.position.set(0, (c.alt + wire) * s, 0); spinY += c.vyaw * D2R * adt; if (!c.vyaw) spinY *= Math.exp(-3 * adt); spinY = Math.atan2(Math.sin(spinY), Math.cos(spinY)); bird.rotation.y = spinY + c.ryaw * D2R; const v = Math.min(Math.abs(c.vx), 260) * Math.sign(c.vx) * adt * s; paving.offset.x += v * Math.cos(spinY) / 120; paving.offset.y += v * Math.sin(spinY) / 120; scroll += v; }
  wear.pose(c, time); const crest = B.headPose; if (crest && !c.air) { c.hx += crest[0] * (1 - Math.min(1, Math.abs(c.hy) / 4)); }
  rig.apply(c); mesh.morphTargetInfluences[0] = Math.max(-.4, c.puff); mesh.morphTargetInfluences[1] = c.crop + .55 * wear.get('crop'); mesh.morphTargetInfluences[2] = 1.2 * wear.get('thin');
  if (fp && !chase) rig.bones[info.map.head].scale.setScalar(.001);
  for (const id in props) { const p = props[id]; p.tick?.(dt, time); if (p.at === 'ground') { p.obj.position.x = fp ? 0 : -(((scroll + 60) % 120 + 120) % 120 - 60) * (Math.abs(scroll) > .01 ? 1 : 0); } }
  scene.updateMatrixWorld(); body(dt, scroll - lastScroll); lastScroll = scroll;
  for (const m of flock) { const { r, i } = m.userData, z = PigeonRig.zero(), pool = ['peck', 'preen-left-wing', 'coo', 'look-behind', 'ruffle-and-shake', 'scratch-head', 'peck'], k = Math.floor((time + i * 1.7) / 4), a = A.byId[pool[Math.floor(hash(k + i * 7) * pool.length)]], u = (time + i * 1.7) - k * 4; if (u < a.dur) a.fn(z, u, a.dur); A.idle(z, time + i * 11); r.apply(z); m.morphTargetInfluences[0] = z.puff; m.morphTargetInfluences[1] = z.crop; m.visible = !fp; }
  const air = fp && player.mode !== 'ground'; sound.frame(dt, c, act, { flying: air, speed: fp ? player.v : c.vx, near: fp ? 1 / (1 + player.pos.length() / 160) : 1, props, base: !fp });
  if (fp) { fpCamera(dt, c); if ((hudT += dt) > .1) { hudT = 0; $('hs').textContent = player.label; $('hv').textContent = `${(Math.hypot(player.v, 0) * .036 * B.shape.size).toFixed(player.mode === 'ground' ? 1 : 0)} km/h, ${(player.pos.y * B.shape.size / 100).toFixed(1)} m up`; } }
  else { floor.visible = !Object.values(props).some(p => p.hideGround); orbit.update(dt); }
  const f = bird.position, R = fp ? 60 + Math.min(500, f.y * .4) : 70, sc = sun.shadow.camera; sky.position.copy(cam.position); grid.position.set(Math.round(f.x / 1000) * 1000, 0, Math.round(f.z / 1000) * 1000); const tx = fp ? V(f.x, f.y * .5, f.z) : V(0, 8, 0); sun.target.position.copy(tx); sun.position.copy(tx).addScaledVector(sun.userData.dir, 300 + f.y); if (sc.right !== R) { sc.left = sc.bottom = -R; sc.right = sc.top = R; sc.near = 10; sc.far = 1200 + f.y * 3; sc.updateProjectionMatrix(); }
  renderer.render(scene, cam);
}
function size() { renderer.setSize(innerWidth, innerHeight, false); cam.aspect = innerWidth / innerHeight; cam.updateProjectionMatrix(); } addEventListener('resize', size);

// ---- panels
const el = (tag, o = {}, ...kids) => { const e = Object.assign(document.createElement(tag), o); e.append(...kids); return e; };
function listActions() { const q = $('find').value.trim().toLowerCase(), box = $('list'); box.replaceChildren(); let g; for (const a of A.list) { if (q && !(a.name + a.group).toLowerCase().includes(q)) continue; if (a.group !== g) box.append(el('h2', { textContent: g = a.group })); const b = el('button', { textContent: a.name, onclick: () => play(a.id) }); b.dataset.id = a.id; box.append(b); }
  for (const [id, name, , group] of PigeonProps.PROPS) { if (q && !(name + group).toLowerCase().includes(q)) continue; if (group !== g) box.append(el('h2', { textContent: g = group })); const b = el('button', { textContent: name, onclick: () => toggleProp(id) }); b.dataset.prop = id; box.append(b); } mark(); }
let tab = 'bird';
function levels() { document.querySelectorAll('.fx button').forEach(b => { b.firstElementChild.style.width = wear.get(b.dataset.id) * 100 + '%'; b.setAttribute('aria-pressed', !wear.off.has(b.dataset.id)); }); }
function showBird() { $('sv').textContent = $('seed').value; if (tab === 'bird') pane(); }
const toggle = (label, on, fn) => { const b = el('button', { textContent: label, onclick: () => { const v = b.getAttribute('aria-pressed') !== 'true'; b.setAttribute('aria-pressed', v); fn(v); } }); b.setAttribute('aria-pressed', on); return b; };
function pane() {
  const p = $('pane'); p.replaceChildren(); document.querySelectorAll('.tabs button').forEach(b => b.classList.toggle('on', b.dataset.tab === tab));
  if (tab === 'bird') { const d = el('dl'); for (const [k, v] of [...B.traits, ['Triangles', info.tris.toLocaleString('en')], ['Bones', info.bones.length]]) d.append(el('dt', { textContent: k }), el('dd', { textContent: v })); p.append(d); if (!window.claude) p.append(el('h2', { textContent: 'Model file' }), el('button', { textContent: 'Save this bird as GLB', onclick: async e => { e.target.textContent = 'Preparing…'; await new Promise(r => setTimeout(r, 50)); const u = URL.createObjectURL(new Blob([await exportGLB()])); el('a', { href: u, download: 'pigeon.glb' }).click(); e.target.textContent = 'Save this bird as GLB'; } })); }
  if (tab === 'wear') { const box = el('div', { className: 'fx' }); let g; for (const [id, name, grp] of PigeonWear.EFFECTS) { if (grp !== g) box.append(el('h2', { textContent: g = grp })); const b = el('button', { onclick: () => { wear.off.has(id) ? wear.off.delete(id) : wear.off.add(id); setWear(); } }, el('i'), name); b.dataset.id = id; box.append(b); } p.append(box); levels(); }
  if (tab === 'scene') { const add = (t, ...b) => p.append(el('h2', { textContent: t }), el('div', { className: 'row' }, ...b)); const lights = Object.keys(LIGHT).map(k => { const b = el('button', { textContent: k, className: k === light ? 'on' : '', onclick: () => { setLight(k); pane(); } }); return b; });
    add('Light', ...lights); const vol = el('input', { type: 'range', min: 0, max: 100, value: sound.volume * 100, ariaLabel: 'Volume', oninput: () => { sound.set(true, vol.value / 100); $('mute').setAttribute('aria-pressed', true); } }); add('Sound volume', vol); add('Things', el('button', { textContent: 'Clear all things', onclick: () => { [...propOn].forEach(toggleProp); pane(); } }), toggle('Leg ring', propOn.has('ring'), () => toggleProp('ring'))); add('View', ...['Turntable', 'Skeleton', 'Wireframe', 'Plain clay'].map(k => toggle(k, !!helpers[k], v => toggleHelper(k, v))), toggle('Slow motion', slow < 1, v => { slow = v ? .2 : 1; })); }
}
document.querySelectorAll('.tabs button').forEach(b => b.onclick = () => { tab = b.dataset.tab; pane(); });
$('find').oninput = listActions; $('wear').oninput = setWear; let want = null; $('seed').oninput = () => { $('sv').textContent = $('seed').value; if (want === null) requestAnimationFrame(() => { const s = want; want = null; sampleBird(s); }); want = +$('seed').value; };
$('rand').onclick = () => { $('seed').value = Math.floor(Math.random() * 1000); sampleBird(+$('seed').value); sound.emit('flap', .7); setTimeout(() => sound.emit('murmur', 1, sound.voice), 250); }; $('enter').onclick = () => enter(true); $('exit').onclick = () => enter(false); $('cam').onclick = () => { chase = !chase; $('cam').blur(); };
$('mA').onclick = () => { document.body.classList.toggle('sl'); document.body.classList.remove('sr'); }; $('mB').onclick = () => { document.body.classList.toggle('sr'); document.body.classList.remove('sl'); };

// ---- GLB export: metres, +Z forward, baked textures, every action as a clip
async function exportGLB(ids = A.list.map(a => a.id), res = 2048, fps = 20) {
  const P = new PigeonPaint.Painter(renderer, res); P.set(B.look, info); P.paint(wear.levels, wear.seed);
  const tex = (c, srgb, mime) => { const t = new T.CanvasTexture(c); t.flipY = false; t.colorSpace = srgb ? T.SRGBColorSpace : T.NoColorSpace; t.userData.mimeType = mime; return t; };
  const orm = tex(P.canvas(2, (b, k) => { b[k + 2] = 0; b[k + 3] = 255; }), false, 'image/jpeg'), irid = tex(P.canvas(2, (b, k) => { b[k] = b[k + 1] = b[k + 2]; b[k + 3] = 255; }), false, 'image/jpeg');
  const m = new T.MeshPhysicalMaterial({ name: 'Plumage', map: tex(P.canvas(0), true, 'image/png'), normalMap: tex(P.canvas(1), false, 'image/jpeg'), roughnessMap: orm, metalnessMap: orm, aoMap: orm, roughness: 1, metalness: 1, side: T.DoubleSide, alphaTest: .45, iridescence: .7, iridescenceMap: irid, iridescenceIOR: 1.6, iridescenceThicknessRange: [180, 420] });
  const g = info.geometry.clone(); g.deleteAttribute('aA'); g.deleteAttribute('aB'); const r = new PigeonRig.Rig(info); r.mods = rig.mods; r.squint = rig.squint;
  const sk = new T.SkinnedMesh(g, m); sk.name = 'Pigeon'; const root = new T.Group(); root.name = 'PigeonRoot'; root.scale.setScalar(.01 * B.shape.size); root.rotation.y = -Math.PI / 2; const arm = new T.Group(); arm.name = 'Armature'; arm.position.y = info.extraLeg; root.add(arm); arm.add(r.bones[0], sk); r.apply(PigeonRig.zero()); sk.bind(new T.Skeleton(r.bones, mesh.skeleton.boneInverses.map(x => x.clone())), new T.Matrix4()); sk.morphTargetDictionary = { puff: 0, crop: 1, thin: 2 };
  const rest = r.bones.map(b => [b.position.toArray(), b.quaternion.toArray()]), clips = [], q = new T.Quaternion(), Yax = V(0, 1, 0);
  for (const id of ids) { const a = A.byId[id], n = Math.max(2, Math.round(a.dur * fps)), times = [], pos = r.bones.map(() => []), rot = r.bones.map(() => []), mo = [[], []];
    for (let i = 0; i <= n; i++) { const t = a.dur * i / n, c = PigeonRig.zero(); a.fn(c, a.kind === 'base' && i === n ? 0 : t, a.dur); r.apply(c); const b0 = r.bones[0]; q.setFromAxisAngle(Yax, c.ryaw * D2R); b0.position.applyQuaternion(q); b0.position.y += c.alt; b0.quaternion.premultiply(q); times.push(t);
      r.bones.forEach((b, k) => { const L = rot[k], o = L.length - 4; if (o >= 0 && b.quaternion.x * L[o] + b.quaternion.y * L[o + 1] + b.quaternion.z * L[o + 2] + b.quaternion.w * L[o + 3] < 0) b.quaternion.set(-b.quaternion.x, -b.quaternion.y, -b.quaternion.z, -b.quaternion.w); L.push(...b.quaternion.toArray()); pos[k].push(...b.position.toArray()); }); mo[0].push(Math.max(-.4, c.puff)); mo[1].push(c.crop); }
    const tr = [], moves = (arr, base, w) => arr.some((v, i) => Math.abs(v - base[i % w]) > 1e-3); r.bones.forEach((b, k) => { if (moves(pos[k], rest[k][0], 3)) tr.push(new T.VectorKeyframeTrack(b.name + '.position', times, pos[k])); if (moves(rot[k], rest[k][1], 4)) tr.push(new T.QuaternionKeyframeTrack(b.name + '.quaternion', times, rot[k])); });
    mo.forEach((v, i) => { if (v.some(Math.abs)) tr.push(new T.NumberKeyframeTrack(`Pigeon.morphTargetInfluences[${['puff', 'crop'][i]}]`, times, v)); }); if (tr.length) clips.push(new T.AnimationClip(a.name, a.dur, tr)); }
  r.apply(PigeonRig.zero()); root.updateMatrixWorld(true); return new GLTFExporter().parseAsync(root, { binary: true, animations: clips, onlyVisible: false });
}

setLight('Day'); size(); listActions(); sampleBird(0); pane();
(async () => {
await renderer.compileAsync(painter.scene, painter.cam); step(1e-3); $('load').remove(); window.PIGEON.ready = performance.now();
let last = performance.now(); renderer.setAnimationLoop(now => { const dt = Math.min(.05, (now - last) / 1000); last = now; if (!window.PIGEON.hold) step(dt); }); })();
window.PIGEON = { step, play, enter, exportGLB, sampleBird, setWear, toggleProp, toggleHelper, setLight, inp, cam, orbit, renderer, sound, act, props, wear, get player() { return player; }, get info() { return info; }, get rig() { return rig; }, set chase(v) { chase = v; }, hold: false };
})();
