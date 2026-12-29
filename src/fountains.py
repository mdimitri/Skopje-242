"""Moving water of the Ultra fountains. World.jets holds one array per model, a row per nozzle: x, y, z, velocity x, y, z,
seconds of flight, width of the stream, kind (0 steady, 1 dancing, 2 the mist where it lands). Every drop is a quad whose
path the vertex shader works out from the clock, so running water costs no work per frame."""
import math

import numpy as np

FAR = 260.                                              # metres: jets further away are a few pixels
HUES = (1., .84, .58), (.30, .52, 1.), (.36, .88, .78), (.74, .50, .95)      # the lamps in the water change slowly at night
STEP = 16.                                              # seconds a colour stays

VS = """#version 330
in vec3 vertexPosition; in vec3 vertexNormal; in vec2 vertexTexCoord; in vec4 vertexColor;
uniform mat4 mvp; uniform float time; uniform vec3 eye;
out vec2 p; out float age; out float kind; out float seed;
void main(){
  float T = abs(vertexTexCoord.y), w = abs(vertexTexCoord.x);
  p = sign(vertexTexCoord);
  seed = vertexColor.g; kind = floor(vertexColor.b * 255. + .5);
  age = fract(time / T + vertexColor.r + seed * .013);
  float t = age * T, launch = time - t;
  float h1 = fract(seed * 91.7) - .5, h2 = fract(seed * 47.3) - .5;
  vec3 at, up;
  if (kind == 2.) {                                      // mist: a soft puff that spreads and thins
    w *= .5 + 1.1 * age;
    at = vertexPosition + vertexNormal * t + vec3(h1, 0., h2) * (.4 + age);
    vec3 to = normalize(eye - at), side = normalize(cross(vec3(0., 1., 0.), to));
    at += side * p.x * w + cross(to, side) * p.y * w;
  } else {
    float k = 1. + .035 * sin(launch * 9. + vertexPosition.x * 3.);
    if (kind == 1.) k = .74 + .26 * sin(launch * 1.1 + vertexPosition.x * .55 + vertexPosition.z * .35);
    vec3 v = vertexNormal * k;
    v += vec3(h1, 0., h2) * length(v) * .035;
    at = vertexPosition + v * t; at.y -= 4.905 * t * t;
    v.y -= 9.81 * t;
    if (kind == 1. && age > k) w = 0.;                   // a lower jet is back on the ground earlier
    vec3 dir = normalize(v), side = normalize(cross(dir, eye - at));
    float len = max(w, length(v) * vertexColor.a * .25);
    w *= 1. + 1.3 * age;
    at += side * p.x * w + dir * p.y * len * step(1e-4, w);
  }
  gl_Position = mvp * vec4(at, 1.);
}"""
FS = """#version 330
in vec2 p; in float age; in float kind; in float seed;
uniform float dark; uniform vec3 hue;
out vec4 finalColor;
void main(){
  float a;
  if (kind == 2.) a = .13 * (1. - smoothstep(.1, 1., length(p))) * smoothstep(0., .15, age) * (1. - age);
  else a = (1. - smoothstep(.25, 1., abs(p.x))) * (1. - smoothstep(.1, 1., abs(p.y))) * mix(.72, .42, age) * (.75 + .5 * fract(seed * 13.7));
  vec3 water = vec3(.87, .94, 1.) * (1. - .70 * dark);
  water += hue * dark * mix(.62, .34, age);
  finalColor = vec4(min(water, vec3(1.)), a);
}"""


def _mesh(jets, rng):
    """(position, velocity, half width and seconds with the corner as sign, phase / seed / kind / streak seconds) of all drops."""
    rows = []
    for x, y, z, vx, vy, vz, T, w, kind in jets:
        n = 7 if kind == 2 else max(6, round(T * 26))
        for i in range(n):
            rows.append((x, y, z, vx, vy, vz, T, w, (i + rng.random()*.6) / n % 1., rng.random(), kind, T / n * 1.0 / .25))
    a = np.repeat(np.array(rows, np.float64), 6, 0)
    corner = np.tile(np.array([(-1, -1), (1, -1), (1, 1), (-1, -1), (1, 1), (-1, 1)], float), (len(rows), 1))
    col = np.column_stack([a[:, 8] * 255, a[:, 9] * 255, a[:, 10], np.minimum(a[:, 11], 1.) * 255]).round().astype(np.uint8)
    return a[:, :3], a[:, 3:6], np.column_stack([corner[:, 0] * a[:, 7], corner[:, 1] * a[:, 6]]), col


def hue(t):
    k, f = divmod(t / STEP, 1.)
    f = max(0., min(1., (f - .7) / .3))
    a, b = HUES[int(k) % len(HUES)], HUES[int(k + 1) % len(HUES)]
    return [p + (q - p) * f * f * (3 - 2 * f) for p, q in zip(a, b)]


class Fountains:
    def __init__(self, world):
        import gl3d
        from gl3d import rl
        self.items = []
        jets = getattr(world, "jets", ())
        if not jets:
            return
        self.sh = sh = rl.load_shader_from_memory(VS, FS)
        if not sh.id or sh.id == rl.rl_get_shader_id_default():
            raise RuntimeError("the fountain shader did not compile")
        self.loc = {k: rl.get_shader_location(sh, k) for k in ("time", "eye", "dark", "hue")}
        rng = np.random.default_rng(242)
        for group in jets:
            g = np.asarray(group, float)
            pos, vel, uv, col = _mesh(g, rng)
            m = gl3d.make_model(pos, uv, col, vel)
            m.materials[0].shader = sh
            c = (g[:, :3].min(0) + g[:, :3].max(0)) / 2
            self.items.append((m, c, float(np.linalg.norm(g[:, :3] - c, axis=1).max()) + 4.))

    def draw(self, cam, t, dark, seen):
        """seen(x, z, pad, y) -> on screen. Drawn over the finished night picture, like the other particles."""
        from gl3d import rl, ffi
        e = cam.position
        near = [m for m, c, r in self.items if math.dist(c, (e.x, e.y, e.z)) < FAR + r and seen(c[0], c[2], r, c[1])]
        if not near:
            return
        f = rl.SHADER_UNIFORM_FLOAT
        rl.set_shader_value(self.sh, self.loc["time"], ffi.new("float *", float(t % 3600.)), f)
        rl.set_shader_value(self.sh, self.loc["dark"], ffi.new("float *", float(dark)), f)
        rl.set_shader_value(self.sh, self.loc["eye"], ffi.new("float[3]", [e.x, e.y, e.z]), rl.SHADER_UNIFORM_VEC3)
        rl.set_shader_value(self.sh, self.loc["hue"], ffi.new("float[3]", hue(t)), rl.SHADER_UNIFORM_VEC3)
        rl.begin_mode_3d(cam)
        rl.rl_disable_depth_mask()
        rl.rl_disable_backface_culling()
        rl.begin_blend_mode(rl.BLEND_ALPHA)
        for m in near:
            rl.draw_model(m, (0., 0., 0.), 1., rl.WHITE)
        rl.end_blend_mode()
        rl.rl_enable_backface_culling()
        rl.rl_enable_depth_mask()
        rl.end_mode_3d()
