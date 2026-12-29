"""The flag of North Macedonia: its exact drawing, and the cloth that flies in the wind on every pole.

The drawing is the official one in a field of 280 x 140 (u from the hoist, v up, origin in the middle): eight rays that widen from the
centre to the edges, and a disc kept apart from them by a red ring. World.flags holds the flags (x, z, y of the top of the hoist, height of the hoist);
they come from the "flags" of the Ultra models, the school yards and the gates of the police stations and barracks. The cloth is one mesh
that the shader bends for each flag: the wind is the one that sways the trees.
"""
import math

import numpy as np

RED, GOLD = (216, 33, 38), (248, 233, 46)
HALF_U, HALF_V = 140., 70.
RAYS = [[(-140, -14), (-140, 14), (0, 0)], [(140, -14), (140, 14), (0, 0)], [(-14, -70), (14, -70), (0, -15)], [(-14, 70), (14, 70), (0, 15)],
        [(-140, -70), (-98, -70), (12.86, 7.72)], [(-140, 70), (-98, 70), (12.86, -7.72)],
        [(140, -70), (98, -70), (-12.86, 7.72)], [(140, 70), (98, 70), (-12.86, -7.72)]]
RING, DISC = 25., 20.
ASPECT = 2.                                             # length of the flag for a hoist of 1
FAR = 700.                                              # metres: a flag further away is a few pixels
SCHOOL_TOP, SCHOOL_H = 6.9, 1.0


def _circle(r, n=24):
    return [(r * math.cos(k * math.tau / n), r * math.sin(k * math.tau / n)) for k in range(n)]


def shapes():
    """[(polygon, colour)] of what lies on the red field, bottom first."""
    return [(p, GOLD) for p in RAYS] + [(_circle(RING), RED), (_circle(DISC), GOLD)]


def pixels(h=256):
    from PIL import Image, ImageDraw
    k = 4 * h / (2 * HALF_V)
    im = Image.new("RGBA", (int(2 * HALF_U * k), 4 * h), RED + (255,))
    d = ImageDraw.Draw(im)
    for poly, col in shapes():
        d.polygon([((u + HALF_U) * k, (HALF_V - v) * k) for u, v in poly], fill=col + (255,))
    return np.asarray(im.resize((int(2 * h), h), Image.BOX))


def collect(world, compounds=()):
    """All flags of the city as an array (x, z, y, hoist)."""
    out = [tuple(f) for f in getattr(world, "flags", ())]
    out += [(x, z, world.th(x, z) + SCHOOL_TOP, SCHOOL_H) for x, z in school_poles(world)]
    for c in compounds:
        out += [gate_flag(world, g) for g in c.gates]
    return np.array(out, np.float64).reshape(-1, 4)


def gate_pole(gate):
    """Foot of the flag pole beside a gate of a police station or barracks."""
    x, y, along, gw, onx, ony = gate
    return x - onx * 2.5 + math.cos(along) * (gw / 2 + 4.0), y - ony * 2.5 + math.sin(along) * (gw / 2 + 4.0)


def gate_flag(world, gate):
    x, y = gate_pole(gate)
    return x, y, world.th(x, y) + 7.4, 1.2


def school_poles(world):
    return [(s[1], s[2]) for s in getattr(world, "sites", None) or () if s[0] == "school"]


def without_school_cloth(world, pos, col):
    """Baked furniture without the stiff flags that worlds built before 2026-12-28 have on their school poles."""
    cloth = ((col[:, :3] == (210, 30, 30)).all(1) | (col[:, :3] == (250, 220, 40)).all(1))
    if not cloth.any():
        return pos
    poles = getattr(world, "_school_poles", None)
    if poles is None:
        poles = world._school_poles = np.array(school_poles(world), np.float64).reshape(-1, 2)
    idx = np.nonzero(cloth)[0]
    if not len(poles):
        return pos
    p = pos[idx]
    x0, z0, x1, z1 = p[:, 0].min(), p[:, 2].min(), p[:, 0].max(), p[:, 2].max()
    near = poles[(poles[:, 0] > x0 - 2) & (poles[:, 0] < x1 + 2) & (poles[:, 1] > z0 - 2) & (poles[:, 1] < z1 + 2)]
    drop = np.zeros(len(idx), bool)
    for x, z in near:
        g = world.th(float(x), float(z))
        drop |= (np.abs(p[:, 0] - x - .6) < .7) & (np.abs(p[:, 2] - z) < .1) & (p[:, 1] > g + 5.5) & (p[:, 1] < g + 7.3)
    if drop.any():
        pos = pos.copy()
        pos[idx[drop]] = 0
    return pos


# ---------------------------------------------------------------------------- the cloth
VS = """#version 330
in vec3 vertexPosition; in vec2 vertexTexCoord; in vec4 vertexColor;
uniform mat4 mvp; uniform mat4 matModel; uniform float time; uniform vec3 wind; uniform vec4 flag;   // x, y, z of the hoist's top, height
out vec2 fragTexCoord; out vec4 fragColor; out vec2 wpos; out vec3 wp; out vec3 clothN;
// Wind strength 0..1, and its sum since the start. The waves run on the sum: strength times the clock would make them race after hours of play.
float gustAt(float t, float a, float b){ return 0.62 + 0.24 * sin(t * 0.29 + a) + 0.12 * sin(t * 0.71 + b); }
float gustSum(float t, float a, float b){ return 0.62 * t - 0.24 / 0.29 * cos(t * 0.29 + a) - 0.12 / 0.71 * cos(t * 0.71 + b); }
// The cloth keeps its length: from the hoist outwards each step follows the direction the waves and its weight give it there.
// run = how far the waves have travelled, in hoists
vec3 cloth(float s, float v, float gust, float run, float ph){
  vec3 p = vec3(0.0, -v, 0.0);
  float ds = s / 10.0;
  for (int i = 0; i < 10; i++) {
    float q = (float(i) + 0.5) * ds;
    float grow = smoothstep(0.0, 0.9, q) * (0.60 + 0.20 * q);                         // held at the hoist, free at the fly
    float yaw = grow * (0.78 * sin(3.9 * (q - run) + ph + 1.1 * v)
                      + 0.24 * sin(6.7 * (q - 0.86 * run) + ph * 1.7 - 1.3 * v)) * (0.55 + 0.55 * gust)
              + 0.14 * sin(0.45 * run + ph);
    float sag = mix(0.95, 0.10, gust) * (0.55 + 0.45 * smoothstep(0.0, 1.0, q)) + 0.08 * sin(1.7 * (q - 0.8 * run) + ph);
    p += ds * vec3(cos(yaw) * cos(sag), -sin(sag), sin(yaw) * cos(sag));
  }
  return p;
}
void main(){
  float s = vertexPosition.x, v = vertexPosition.y;
  float ph = flag.x * 0.37 + flag.z * 0.23, far = flag.x * 0.022 + flag.z * 0.018;
  float gust = clamp(gustAt(time, far, ph), 0.0, 1.0);
  float run = (0.45 * time + 1.00 * gustSum(time, far, ph)) / sqrt(max(flag.w, 0.8));       // a large flag is heavier and swings slower
  vec3 p = cloth(s, v, gust, run, ph);
  vec3 du = cloth(s + 0.04, v, gust, run, ph) - p, dv = cloth(s, v + 0.04, gust, run, ph) - p;
  vec3 n = normalize(cross(dv, du));
  vec2 w = normalize(wind.xy);
  mat3 turn = mat3(w.x, 0.0, w.y, 0.0, 1.0, 0.0, -w.y, 0.0, w.x);
  wp = flag.xyz + turn * p * flag.w;
  clothN = turn * n;
  wpos = wp.xz; fragTexCoord = vertexTexCoord; fragColor = vertexColor;
  gl_Position = mvp * vec4(wp, 1.0); }"""

FS_MAIN = """in vec3 clothN;
void main(){
  vec3 c = texture(texture0, fragTexCoord).rgb * colDiffuse.rgb * 0.86;
  vec3 eye = normalize(wetView - wp);
  vec3 n = normalize(clothN);
  if (dot(n, eye) < 0.0) n = -n;
  float occ = sunShadow(wp, vec3(0.0, 1.0, 0.0));
  float open = max(0.0, moonFill - occ / 0.48);
  float lit = dot(n, SUNL);
  float side = max(0.0, lit) + 0.55 * max(0.0, -lit);                          // the sun on this face, or shining through from behind
  c *= mix(sqrt(skyFill()), 1.0, side * (1.0 - occ) * skyLayer.z) * (0.80 + 0.20 * abs(n.y) + 0.12 * n.y);
  c += (c + 0.02) * SUNCOL * (0.24 * moonFill + open * side);
  c += c * lampLight(wp, n) + c * spotLight(wp, n);
  c = rainHaze(c, length(wp - wetView));
  finalColor = vec4(c, 1.0);
}"""


class Cloth:
    """Draws the flags near the camera."""

    def __init__(self, flags):
        import gl3d
        from gl3d import rl, ffi
        self.flags = flags
        fs = gl3d.DETAIL_FS
        sh = rl.load_shader_from_memory(VS, fs[:fs.index("void main(){")] + FS_MAIN)
        if not sh.id or sh.id == rl.rl_get_shader_id_default():
            raise RuntimeError("the flag shader did not compile")
        gl3d._sun_register(sh)
        nu, nv = 32, 10
        grid = [[(ASPECT * i / nu, j / nv) for i in range(nu + 1)] for j in range(nv + 1)]
        tri = [t for j in range(nv) for i in range(nu)
               for t in ((j, i), (j + 1, i), (j + 1, i + 1), (j, i), (j + 1, i + 1), (j, i + 1))]
        pos = np.array([(*grid[j][i], 0) for j, i in tri], np.float32)
        uv = np.array([(grid[j][i][0] / ASPECT, grid[j][i][1]) for j, i in tri], np.float32)
        self.model = m = gl3d.make_model(pos, uv, np.full((len(pos), 4), 255, np.uint8))
        px = pixels()
        img = rl.gen_image_color(px.shape[1], px.shape[0], rl.BLACK)
        rl.image_format(img, rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8)
        tex = rl.load_texture_from_image(img)
        rl.unload_image(img)
        rl.update_texture(tex, ffi.new("unsigned char[]", px.tobytes()))
        rl.gen_texture_mipmaps(tex)
        rl.set_texture_filter(tex, rl.TEXTURE_FILTER_ANISOTROPIC_8X)
        rl.set_texture_wrap(tex, rl.TEXTURE_WRAP_CLAMP)
        m.materials[0].shader = sh
        m.materials[0].maps[0].texture = tex
        if gl3d.SHADOW_TEX is not None:
            m.materials[0].maps[3].texture = gl3d.SHADOW_TEX
        gl3d.bind_lamp_maps(m.materials[0])
        self.sh, self.loc = sh, {k: rl.get_shader_location(sh, k) for k in ("time", "wind", "flag")}

    def draw(self, t, eye, seen, wind=(.8, .6, 1.)):
        """seen(x, z, y, pad) -> on screen."""
        if not len(self.flags):
            return
        from gl3d import rl, ffi
        near = self.flags[np.hypot(self.flags[:, 0] - eye[0], self.flags[:, 1] - eye[2]) < FAR]
        near = [f for f in near if seen(f[0], f[1], f[2], 2.5 * f[3])]
        if not near:
            return
        rl.set_shader_value(self.sh, self.loc["time"], ffi.new("float *", float(t % 3600.)), rl.SHADER_UNIFORM_FLOAT)
        rl.set_shader_value(self.sh, self.loc["wind"], ffi.new("float[3]", list(wind)), rl.SHADER_UNIFORM_VEC3)
        rl.rl_disable_backface_culling()
        for x, z, y, h in near:
            rl.set_shader_value(self.sh, self.loc["flag"], ffi.new("float[4]", [x, y, z, h]), rl.SHADER_UNIFORM_VEC4)
            rl.draw_model(self.model, (0., 0., 0.), 1., rl.WHITE)
        rl.rl_enable_backface_culling()
