// The surface of rivers and lakes for gl3d.DETAIL_FS, over the running water of river.py.
uniform sampler2D riverState, riverWave, riverBed;
uniform vec4 riverBox[2];                 // the fine and the coarse square: corner x, z, metres a cell, 1 = running
vec2 riverUV(vec2 c, float k, float n){ return (clamp(c, vec2(0.6), vec2(n - 0.6)) + vec2(k * n, 0.0)) / vec2(2.0 * n, n); }
// What the simulation knows here: slope of the surface, velocity, foam; ground = the bed (see river.bed)
float riverHere(vec2 p, out vec2 slope, out vec2 flow, out float foam, out vec4 ground){
  slope = flow = vec2(0.0); foam = 0.0; ground = vec4(1.0, 0.0, 0.0, 0.0);
  float n = float(textureSize(riverState, 0).y), left = 1.0;
  vec4 g = vec4(0.0);
  for (int k = 0; k < 2; k++) {
    vec2 c = (p - riverBox[k].xy) / riverBox[k].z;
    float rim = min(min(c.x, c.y), min(n - c.x, n - c.y));
    if (riverBox[k].w < 0.5 || rim < 2.0) continue;
    float w = left * smoothstep(2.0, 40.0, rim), f = float(k);
    vec4 e = textureLod(riverState, riverUV(c + vec2(1.0, 0.0), f, n), 0.0), a = textureLod(riverState, riverUV(c - vec2(1.0, 0.0), f, n), 0.0);
    vec4 s = textureLod(riverState, riverUV(c + vec2(0.0, 1.0), f, n), 0.0), b = textureLod(riverState, riverUV(c - vec2(0.0, 1.0), f, n), 0.0);
    slope += w * vec2(e.x - a.x, s.x - b.x) / (2.0 * riverBox[k].z);
    flow += w * 0.25 * (e.yz + a.yz + s.yz + b.yz);
    foam += w * 0.25 * (e.w + a.w + s.w + b.w);
    g += w * textureLod(riverBed, riverUV(c, f, n), 0.0);
    left -= w;
    if (left < 0.01) break;
  }
  if (left < 0.99) ground = g / (1.0 - left);
  return 1.0 - left;
}
// Ripples, height and lace carried along by the flow: two copies that take turns, so that neither is ever stretched far
vec4 riverCarried(vec2 p, vec2 flow, float size, float period){
  float a = fract(time / period), b = fract(a + 0.5), n = floor(time / period), m = floor(time / period + 0.5);
  vec4 s = texture(riverWave, (p - flow * (a - 0.5) * period) / size + 0.37 * vec2(n, -n)), t = texture(riverWave, (p - flow * (b - 0.5) * period) / size + 0.37 * vec2(m, -m) + 0.5);
  return mix(s, t, abs(2.0 * a - 1.0));
}
#ifdef SK242_V2
// The last picture seen in the water.  Level water mirrors things that are far off, so the ray is followed further than in reflectedScene
vec3 riverMirror(vec3 env, vec3 p, vec3 R){
  env = environmentAt(env, p, R, 0.12);
  float dist = length(p - reflectionEye.xyz);
  if (reflectionEye.w < 0.5 || dist > 170.0) return env;
  vec4 origin = reflectionVP * vec4(p, 1.0), delta = reflectionVP * vec4(R, 0.0);
  float a = max(0.5 + 0.015 * dist, 0.12 / max(R.y, 0.02)), old = -1.0;             // the water does not mirror itself
  for (int i = 0; i < 13; i++) {
    float b = a * 1.45 + 0.1;
    vec4 h = origin + b * delta;
    vec2 uv = h.xy / h.w * 0.5 + 0.5;
    if (h.w < 0.2 || min(min(uv.x, uv.y), min(1.0 - uv.x, 1.0 - uv.y)) < 0.003) break;
    float gap = h.w - screenRay(uv).a;
    if (gap > 0.0 && old <= 0.0) {
      float left = a, right = b;
      for (int j = 0; j < 6; j++) {
        float mid = 0.5 * (left + right);
        vec4 m = origin + mid * delta;
        if (m.w > screenRay(m.xy / m.w * 0.5 + 0.5).a) right = mid; else left = mid;
      }
      vec4 hit = origin + right * delta;
      vec2 st = hit.xy / hit.w * 0.5 + 0.5;
      float edge = min(min(st.x, st.y), min(1.0 - st.x, 1.0 - st.y));
      float sure = (1.0 - smoothstep(0.3 + 0.02 * right, 0.8 + 0.07 * right, abs(hit.w - screenRay(st).a))) * smoothstep(0.004, 0.09, edge)
                 * (1.0 - smoothstep(100.0, 170.0, dist)) * (1.0 - smoothstep(60.0, 130.0, right));
      vec2 step1 = vec2(1.5 / 960.0, 0.0);                                         // the outline of something nearer is no hit
      sure *= 1.0 - smoothstep(0.06, 0.12, abs(screenRay(st + step1).a - screenRay(st - step1).a) / hit.w);
      if (sure > 0.02) {
        vec2 tc = clamp(st * vec2(960.0, 540.0), vec2(0.5), vec2(959.5, 539.5));
        return mix(env, min(textureLod(texture5, tc / vec2(textureSize(texture5, 0)), 0.0).rgb, vec3(3.0)), sure * 0.92);
      }
    }
    old = gap;
    a = b;
  }
  return env;
}
#endif
vec3 riverColor(float edge, float shade, out float height){
  float dk = hazeInfo.z, far = length(wetView - wp);
  vec2 slope, flow; float foam; vec4 ground;
  float known = riverHere(wpos, slope, flow, foam, ground);
  float speed = length(flow), bank = known > 0.0 ? max((ground.r - 0.25) * 20.0, 0.0) : 6.0 * smoothstep(0.4, 1.0, edge);
  vec4 big = riverCarried(wpos, flow, 14.0, 5.0), small = riverCarried(wpos.yx + 3.1, flow.yx, 3.7, 2.2);
  float rough = 0.30 + 0.45 * smoothstep(0.1, 1.6, speed) + 1.1 * smoothstep(0.04, 0.35, length(slope));      // a fast or stirred river is choppier
  height = big.b;
  vec2 tilt = slope * 1.35 + ((big.rg - 0.5) * 0.52 + (small.gr - 0.5) * 0.40) * rough;
  vec3 V = normalize(wetView - wp);
  tilt *= mix(1.0, 0.45, smoothstep(0.35, 0.05, V.y));                             // at a glancing angle the backs of the waves are hidden
  vec3 calm = normalize(vec3(-tilt.x, 1.0, -tilt.y));
  vec3 N_ = normalize(mix(rainRippleN(calm, wpos, 1.8), calm, smoothstep(9.0, 38.0, far)));      // rings smaller than a pixel would only sparkle
  float nv = max(dot(N_, V), 0.02), fresnel = 0.025 + 0.975 * pow(1.0 - nv, 5.0);
  // ---- the water itself: the silt, algae and drains of a city river, thicker in some reaches than in others
  float cloud = riverCarried(wpos * vec2(0.9, 1.1), flow * 0.7, 46.0, 17.0).b, wisp = riverCarried(wpos + 21.0, flow, 19.0, 9.0).b;
  float silt = smoothstep(0.30, 0.72, 0.6 * cloud + 0.4 * wisp);
  vec3 body = mix(vec3(0.185, 0.215, 0.150), vec3(0.315, 0.300, 0.195), 0.65 * silt + 0.25 * smoothstep(0.05, 0.4, length(slope)));
  float deep = 0.10 + 0.34 * bank;
  if (bank < 3.5) {                                                                // the bed shows through close to the bank, bent by the waves
    vec2 q = wpos + tilt * deep * 1.4;
    float stones = texture(texture1, q / 2.3).r, moss = texture(texture1, q / 7.1).g;
    vec3 below = mix(vec3(0.40, 0.36, 0.27), vec3(0.24, 0.27, 0.15), smoothstep(0.35, 0.7, moss)) * (0.55 + 0.9 * stones);
    float web = 1.0 - abs(riverCarried(wpos + tilt * 0.8, flow * 0.3, 2.6, 2.6).b * 2.0 - 1.0);
    below *= 1.0 + 1.3 * pow(web, 9.0) * (1.0 - dk) * clamp(SUNL.y * 2.0, 0.0, 1.0) * clamp(shd.x, 0.0, 1.0);
    body = mix(below, body, 1.0 - exp(-deep * (2.1 + silt) / max(V.y, 0.25)));
  }
  float lit = clamp((shd.x - sunShadow(wp, vec3(0.0, 1.0, 0.0))) / 0.92, 0.0, 1.0);
  vec3 sun = SUNCOL * clamp(SUNL.y * 1.6 + 0.12, 0.0, 1.0) * lit * (1.0 - dk);
  vec3 light = mix(vec3(0.52, 0.56, 0.62), vec3(0.17, 0.21, 0.30) * (1.0 + 0.6 * moonFill), dk) * mix(1.0, 0.8, wetInfo.y) + 0.62 * sun;
  vec3 c = body * light;
  c += body * SUNCOL * 0.55 * lit * (1.0 - dk) * pow(max(dot(-V, SUNL), 0.0), 3.0) * smoothstep(0.0, 0.25, length(tilt));      // light through the crests
  // ---- what it mirrors
  vec3 R = reflect(-V, N_); R.y = max(R.y, 0.02); R = normalize(R);
  vec3 sky = mix(wetSkyH * mix(0.95, 0.55, dk), wetSkyZ * mix(0.95, 0.55, dk), pow(clamp(R.y, 0.0, 1.0), 0.55));
  float veil = _pnVal(R.xz / (R.y + 0.27) * 0.65 + wp.xz * 0.008);
  sky = mix(sky, mix(vec3(0.86, 0.88, 0.90), wetSkyH * 0.85, clamp(dk * 1.4, 0.0, 1.0)), smoothstep(0.45, 0.78, veil) * 0.42 * (1.0 - 0.75 * dk));
  float disc = max(dot(R, SUNL), 0.0), seen = clamp(shd.x / 0.92, 0.0, 1.0);
  sky += SUNCOL * pow(disc, 14.0) * 0.20 * seen;
#ifdef SK242_V2
  if (nv < 0.55) sky = mix(riverMirror(sky, wp, normalize(mix(reflect(-V, vec3(0.0, 1.0, 0.0)), R, 0.55))), sky, smoothstep(0.30, 0.55, nv));
#endif
  float film = foam * foam;
  c = mix(c, sky, clamp(fresnel * (1.0 - 0.6 * film) + 0.035, 0.0, 0.93));
  float tight = mix(420.0, 60.0, smoothstep(10.0, 160.0, far));                     // far away many ripples share a pixel: a broad glitter
  c += SUNCOL * lit * (pow(disc, tight) * mix(2.6, 0.9, smoothstep(10.0, 160.0, far)) + pow(disc, 40.0) * 0.16);
  if (dk > 0.15) c += lampGlint(wp, R, 0.55 + 0.3 * rough) * dk * (0.35 + 0.65 * fresnel);
  // ---- foam, and the scum and oil that a town adds to it
  float near = 1.0 - smoothstep(60.0, 220.0, far);
  float lace = 0.62 * riverCarried(wpos, flow, 3.1, 2.4).a + 0.38 * riverCarried(wpos + 7.0, flow, 1.15, 1.6).a;
  float white = smoothstep(1.02 - 1.05 * foam, 1.30 - 1.0 * foam, lace + 0.22) * smoothstep(0.03, 0.22, foam);
  float drift = riverCarried(wpos.yx * vec2(1.0, 0.8) + 40.0, flow.yx, 27.0, 13.0).b;
  float scum = smoothstep(0.62, 0.86, drift + 0.12 * (1.0 - smoothstep(0.0, 5.0, bank)) + 0.10 * foam + 0.22 * (wisp - 0.5)) * smoothstep(0.24, 0.50, lace) * 0.50;
  vec3 air_ = light * 1.05;
  c = mix(c, vec3(0.55, 0.51, 0.36) * air_, scum * mix(0.35, 1.0, near));
  c = mix(c, vec3(0.80, 0.79, 0.69) * air_, clamp(white * 0.86 + 0.16 * film, 0.0, 0.92));
  float oil = smoothstep(0.66, 0.78, riverCarried(wpos + 90.0, flow, 33.0, 15.0).b) * (1.0 - white) * near;
  c += (0.5 + 0.5 * cos(6.2832 * (2.2 * big.b + 1.3 * nv + vec3(0.0, 0.33, 0.67))) - 0.42) * oil * 0.030 * light;
  return c * (1.0 - 0.45 * shade);
}
