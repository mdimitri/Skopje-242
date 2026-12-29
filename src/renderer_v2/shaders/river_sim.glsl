// The river (river.py): one of four small programs over the state texture, whose left half is the fine and right half the coarse square.
// State: x = height, y = velocity through the left face, z = through the upper face, w = foam.  Bed: r = 0 solid, gb = wanted flow.
uniform sampler2D S, B, P, W;
uniform vec4 box[2], old[2];              // corner x, z, metres a cell, 1 = there is water
uniform float dt, time;
uniform int many;
uniform vec3 eye;
#ifdef PROBE
uniform vec4 pushAt[PROBES];
#else
uniform vec4 pushAt[PUSHERS], pushBy[PUSHERS];     // x, z, radius, force; velocity, lift
#endif
out vec4 finalColor;
const float M = float(N);

vec2 uvOf(vec2 c, int k){ return (clamp(c, vec2(0.5), vec2(M - 0.5)) + vec2(float(k) * M, 0.0)) / vec2(2.0 * M, M); }
vec4 st(ivec2 c, int k){ return texelFetch(S, clamp(c, ivec2(0), ivec2(N - 1)) + ivec2(k * N, 0), 0); }
vec4 gr(ivec2 c, int k){ return texelFetch(B, clamp(c, ivec2(0), ivec2(N - 1)) + ivec2(k * N, 0), 0); }
float h1(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
// velocity and height at a place in the world, from the finest square that has it
vec4 at(vec2 p, vec4 b[2], out float inside){
  inside = 0.0;
  for (int k = 0; k < 2; k++) {
    vec2 c = (p - b[k].xy) / b[k].z;
    if (b[k].w < 0.5 || min(c.x, c.y) < 1.5 || max(c.x, c.y) > M - 1.5) continue;
    inside = 1.0;
    vec4 m = texture(S, uvOf(c, k));
    return vec4(texture(S, uvOf(c + vec2(0.5, 0.0), k)).y, texture(S, uvOf(c + vec2(0.0, 0.5), k)).z, m.x, m.w);
  }
  return vec4(0.0);
}
float depthOf(float r){ return clamp((r - 0.25) * 20.0 * 0.07 + 0.07, 0.07, 0.36); }      // what the waves feel: slow short ones, as on a real river

#ifdef MOMENTUM
// sharp, so that eddies live on: Catmull-Rom in nine reads
vec4 sharp(vec2 c, int k){
  vec2 f = fract(c - 0.5), m = floor(c - 0.5) + 0.5;
  vec2 w0 = f * (-0.5 + f * (1.0 - 0.5 * f)), w1 = 1.0 + f * f * (-2.5 + 1.5 * f), w2 = f * (0.5 + f * (2.0 - 1.5 * f)), w3 = f * f * (-0.5 + 0.5 * f);
  vec2 w12 = w1 + w2, c12 = m + w2 / w12, c0 = m - 1.0, c3 = m + 2.0;
  return texture(S, uvOf(vec2(c12.x, c0.y), k)) * w12.x * w0.y + texture(S, uvOf(vec2(c0.x, c12.y), k)) * w0.x * w12.y
       + texture(S, uvOf(c12, k)) * w12.x * w12.y + texture(S, uvOf(vec2(c3.x, c12.y), k)) * w3.x * w12.y + texture(S, uvOf(vec2(c12.x, c3.y), k)) * w12.x * w3.y
       + texture(S, uvOf(c0, k)) * w0.x * w0.y + texture(S, uvOf(vec2(c3.x, c0.y), k)) * w3.x * w0.y
       + texture(S, uvOf(vec2(c0.x, c3.y), k)) * w0.x * w3.y + texture(S, uvOf(c3, k)) * w3.x * w3.y;
}
void main(){
  ivec2 c = ivec2(gl_FragCoord.xy);
  int k = c.x < N ? 0 : 1;
  c.x -= k * N;
  vec4 g = gr(c, k);
  finalColor = vec4(0.0);
  if (box[k].w < 0.5 || g.r <= 0.0) return;
  vec4 gl = gr(c - ivec2(1, 0), k), gu = gr(c - ivec2(0, 1), k);
  ivec2 o = c + ivec2(floor((box[k].xy - old[k].xy) / box[k].z + 0.5));                     // the same place in the square of the last step
  vec2 want = 0.5 * vec2(g.g + gl.g, g.b + gu.b), p = box[k].xy + (vec2(c) + 0.5) * box[k].z;
  if (old[k].w < 0.5 || min(o.x, o.y) < 1 || max(o.x, o.y) > N - 2) {                        // came into view: take over what the coarse square knows
    float in_;
    vec4 a = k == 0 ? at(p, old, in_) : vec4(0.0);
    finalColor = k == 0 && in_ > 0.5 ? vec4(a.z, a.xy, a.w) : vec4(0.0, want, 0.10);
    if (gl.r <= 0.0) finalColor.y = 0.0;
    if (gu.r <= 0.0) finalColor.z = 0.0;
    return;
  }
  vec4 s = st(o, k);
  vec4 l = st(o - ivec2(1, 0), k), u = st(o - ivec2(0, 1), k);
  vec2 q = vec2(o), d = vec2(dt / box[k].z);
  float vAtU = 0.25 * (s.z + l.z + st(o + ivec2(0, 1), k).z + st(o + ivec2(-1, 1), k).z);
  float uAtV = 0.25 * (s.y + u.y + st(o + ivec2(1, 0), k).y + st(o + ivec2(1, -1), k).y);
  vec2 fromU = q + vec2(0.5) - d * vec2(s.y, vAtU), fromV = q + vec2(0.5) - d * vec2(uAtV, s.z);
  vec2 v = k == 0 ? vec2(sharp(fromU, k).y, sharp(fromV, k).z) : vec2(texture(S, uvOf(fromU, k)).y, texture(S, uvOf(fromV, k)).z);
  float foam = texture(S, uvOf(q + 0.5 - d * 0.5 * vec2(s.y + st(o + ivec2(1, 0), k).y, s.z + st(o + ivec2(0, 1), k).z), k)).w;
  v -= 9.81 * d * vec2(s.x - l.x, s.x - u.x);
  // the slope of the bed drives it on, stones and holes below stir it
  float rim = min(min(float(c.x), float(c.y)), min(M - 1.0 - float(c.x), M - 1.0 - float(c.y)));
  float pull = 0.06 + 6.0 * pow(1.0 - smoothstep(0.0, 14.0, rim), 2.0);
  vec2 goal = want;
  if (k == 0 && rim < 14.0) { float in_; vec4 a = at(p, old, in_); if (in_ > 0.5 && old[1].w > 0.5) {
    vec2 cc = (p - old[1].xy) / old[1].z;
    goal = vec2(texture(S, uvOf(cc + vec2(0.5, 0.0), 1)).y, texture(S, uvOf(cc + vec2(0.0, 0.5), 1)).z); } }
  v += (goal - v) * (1.0 - exp(-pull * dt));
  float fast = length(want);
  vec2 n1 = texture(W, p / 37.0 + vec2(0.0, time * 0.011)).rg - 0.5, n2 = texture(W, p / 11.0 - vec2(time * 0.017, 0.0)).rg - 0.5;
  v += vec2(-n1.y - 0.5 * n2.y, n1.x + 0.5 * n2.x) * fast * 0.45 * dt;
  for (int i = 0; i < many; i++) {
    vec2 r = p - pushAt[i].xy;
    float far = length(r) / max(pushAt[i].z, box[k].z);
    if (far < 1.0) v = mix(v, pushBy[i].xy, pushAt[i].w * (1.0 - smoothstep(0.55, 1.0, far)));
  }
  v = clamp(v, vec2(-7.0), vec2(7.0));
  if (gl.r <= 0.0) v.x = 0.0;
  if (gu.r <= 0.0) v.y = 0.0;
  finalColor = vec4(s.x, v, foam);
}
#endif

#ifdef SURFACE
void main(){
  ivec2 c = ivec2(gl_FragCoord.xy);
  int k = c.x < N ? 0 : 1;
  c.x -= k * N;
  vec4 g = gr(c, k);
  finalColor = vec4(0.0);
  if (box[k].w < 0.5 || g.r <= 0.0) return;
  vec4 s = st(c, k), e = st(c + ivec2(1, 0), k), w = st(c - ivec2(1, 0), k), n = st(c - ivec2(0, 1), k), d = st(c + ivec2(0, 1), k);
  float ge = gr(c + ivec2(1, 0), k).r, gw = gr(c - ivec2(1, 0), k).r, gn = gr(c - ivec2(0, 1), k).r, gd = gr(c + ivec2(0, 1), k).r;
  float H = depthOf(g.r);
  float right = 0.5 * (H + depthOf(ge)) * e.y, left = 0.5 * (H + depthOf(gw)) * s.y, down = 0.5 * (H + depthOf(gd)) * d.z, up = 0.5 * (H + depthOf(gn)) * s.z;
  // the wanted flow is not free of divergence where the river widens: that part must not pile up
  vec4 bE = gr(c + ivec2(1, 0), k), bW = gr(c - ivec2(1, 0), k), bU = gr(c - ivec2(0, 1), k), bD = gr(c + ivec2(0, 1), k);
  float calm = 0.0;
  if (min(min(ge, gw), min(gn, gd)) > 0.0)
    calm = 0.25 * ((H + depthOf(ge)) * (bE.g + g.g) - (H + depthOf(gw)) * (bW.g + g.g) + (H + depthOf(gd)) * (bD.b + g.b) - (H + depthOf(gn)) * (bU.b + g.b));
  float h = s.x - dt / box[k].z * (right - left + down - up - calm);
  float mean = ((ge > 0.0 ? e.x : s.x) + (gw > 0.0 ? w.x : s.x) + (gn > 0.0 ? n.x : s.x) + (gd > 0.0 ? d.x : s.x)) * 0.25;
  h += (mean - s.x) * 0.03;
  vec2 p = box[k].xy + (vec2(c) + 0.5) * box[k].z;
  float rim = min(min(float(c.x), float(c.y)), min(M - 1.0 - float(c.x), M - 1.0 - float(c.y)));
  h *= exp(-dt * (0.25 + 8.0 * pow(1.0 - smoothstep(0.0, 14.0, rim), 2.0)));
  float stir = 0.0;
  for (int i = 0; i < many; i++) {
    float r = max(pushAt[i].z, box[k].z), far = length(p - pushAt[i].xy) / r;
    if (far > 2.0) continue;
    float bell = exp(-3.0 * far * far);
    h += pushBy[i].z * dt * bell * (1.0 - 1.6 * far * far);
    stir += bell * (0.2 * max(length(pushBy[i].xy - s.yz) - 0.5, 0.0) * pushAt[i].w + 0.5 * max(abs(pushBy[i].z) - 0.1, 0.0));      // gentle drifting makes none
  }
  // foam: where the surface is steep and where the water shears off behind a pier
  vec2 slope = vec2((ge > 0.0 ? e.x : s.x) - (gw > 0.0 ? w.x : s.x), (gd > 0.0 ? d.x : s.x) - (gn > 0.0 ? n.x : s.x)) / (2.0 * box[k].z);
  float curl = abs((e.z - w.z) - (d.y - n.y)) / (2.0 * box[k].z), speed = length(s.yz);
  if (k == 1) { slope *= 2.5; curl *= 3.0; }                                                // the coarse square blurs both
  float close = 1.0 - min(min(ge, gw), min(gn, gd));                                         // 1 beside something solid
  float make = 1.6 * smoothstep(0.10, 0.34, length(slope)) + 0.55 * smoothstep(0.9, 3.0, curl) * smoothstep(0.2, 0.9, speed) + stir;
  if (close > 0.99) make += 0.35 * smoothstep(0.25, 1.1, speed);
  float foam = clamp(s.w + dt * (make * (1.0 - s.w) - (0.08 + 0.10 * s.w) * s.w), 0.0, 1.0);
  finalColor = vec4(clamp(h, -0.6, 0.6), s.yz, foam);
}
#endif

#ifdef PROBE
void main(){
  float in_;
  vec4 a = at(pushAt[int(gl_FragCoord.x)].xy, box, in_);
  finalColor = vec4(a.xyz, in_);
}
#endif

#ifdef CARRY
// one texel a fleck: x, z, life left 1..0, kind
void main(){
  vec4 q = texelFetch(P, ivec2(gl_FragCoord.xy), 0);
  float who = h1(gl_FragCoord.xy), in_;
  float whole = q.w >= 4.0 ? 0.55 : q.w >= 2.0 ? 26.0 : 5.0 + 6.0 * who;
  if (q.z > 0.0) {
    vec4 a = at(q.xy, box, in_);
    vec4 b = at(q.xy + 0.5 * dt * a.xy, box, in_);
    q.xy += b.xy * dt * (q.w >= 4.0 ? 0.4 : 1.0);
    q.z -= dt / whole;
    vec2 c = (q.xy - box[0].xy) / box[0].z;
    if (box[0].w < 0.5 || min(c.x, c.y) < 2.0 || max(c.x, c.y) > M - 2.0 || distance(q.xy, eye.xz) > 70.0
        || (q.w < 1.0 && a.w < 0.05 * who)) q.z = 0.0;
    finalColor = q;
    return;
  }
  finalColor = vec4(0.0);
  vec2 r = vec2(h1(gl_FragCoord.xy + time * 1.37), h1(gl_FragCoord.yx * 1.9 + time * 2.11));
  float reach = 6.0 + 54.0 * r.x * who, turn = r.y * 6.2831853;
  vec2 p = eye.xz + reach * vec2(cos(turn), sin(turn)), c = (p - box[0].xy) / box[0].z;
  if (box[0].w < 0.5 || min(c.x, c.y) < 3.0 || max(c.x, c.y) > M - 3.0) return;
  vec4 g = texture(B, uvOf(c, 0)), s = texture(S, uvOf(c, 0));
  if (g.r < 0.2) return;
  float luck = h1(r * 91.7 + time), what = h1(r.yx * 57.3 + time);
  float solid = 1.0;
  for (int i = 0; i < 4; i++) solid = min(solid, texture(B, uvOf(c + 2.0 * vec2(i == 0 ? 1 : i == 1 ? -1 : 0, i == 2 ? 1 : i == 3 ? -1 : 0), 0)).r);
  if (solid < 0.05 && s.x > 0.03 && length(vec2(g.g, g.b)) > 0.6 && luck < 0.8) { finalColor = vec4(p, 1.0, 4.0); return; }     // spray at the bow of a pier
  if (luck < s.w * s.w * 1.3) { finalColor = vec4(p, 1.0, what < 0.75 ? 0.0 : 1.0); return; }
  if (luck > 0.994) finalColor = vec4(p, 1.0, what < 0.72 ? 2.0 : 3.0);
}
#endif
