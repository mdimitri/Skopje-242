"""The flag of North Macedonia: its exact drawing, and the cloth that flies in the wind on every pole.

The drawing is the official one in a field of 280 x 140 (u from the hoist, v up, origin in the middle): eight rays that widen from the
centre to the edges, and a disc kept apart from them by a red ring. World.flags holds the flags (x, z, y of the top of the hoist, height of the hoist);
they come from the "flags" of the Ultra models, the school yards and the gates of the police stations and barracks. The cloth is one mesh
that the shader bends for each flag. Its motion is a recording of a cloth simulation in a changing wind (assets/flag_motion.npz, written by
tools/make_flag_motion.py): it hangs in a lull, lifts in a gust and swings round with the wind of the whole city (wind.py).
"""
import math

import numpy as np

import wind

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
class Motion:
    """The recorded cloth: one take per size of flag, all in the same wind."""

    def __init__(self):
        with np.load(wind.MOTION) as d:
            self.hoists, self.fps = d["hoists"], int(d["fps"])
            self.takes = [(np.cumsum(d[f"take{k}"], 0, dtype=np.int32) * float(d["unit"])).reshape(-1, 231, 3).astype(np.float32)
                          for k in range(len(self.hoists))]

    def pole(self, x, z, h):
        own = (x * .377 + z * .619) % 1.                                     # each flag is a little out of step and stands a little differently
        take = self.takes[int(np.abs(self.hoists - h).argmin())]
        turn = math.atan2(wind.WAY[1], wind.WAY[0]) + .3 * (own - .5)
        delay = (x * wind.WAY[0] + z * wind.WAY[1]) / wind.GUST_SPEED
        return take, delay, 1.6 * own, (math.cos(turn), math.sin(turn))

    def at(self, t, x, z, h):
        """(places of the 21 x 11 nodes in hoists, direction of the wind) for the flag at x, z with hoist h."""
        take, delay, offset, way = self.pole(x,z,h)
        f = (t - delay - offset) * self.fps
        k = math.floor(f)
        f -= k
        a, b, c, d = (take[(k + i) % len(take)] for i in (-1, 0, 1, 2))
        return b + .5 * f * (c - a + f * (2 * a - 5 * b + 4 * c - d + f * (3 * (b - c) + d - a))), way


VS = """#version 330
in vec3 vertexPosition; in vec2 vertexTexCoord; in vec4 vertexColor;
uniform mat4 mvp; uniform mat4 matModel; uniform vec2 wind; uniform vec4 flag;   // x, y, z of the hoist's top, height
uniform vec3 node[231];                                                          // 21 x 11 places of the cloth at this moment, in hoists
out vec2 fragTexCoord; out vec4 fragColor; out vec2 wpos; out vec3 wp; out vec3 clothN;
vec4 curve(float f){ return 0.5 * vec4(((2.0 - f) * f - 1.0) * f, (3.0 * f - 5.0) * f * f + 2.0, ((4.0 - 3.0 * f) * f + 1.0) * f, (f - 1.0) * f * f); }
vec4 slope(float f){ return 0.5 * vec4((4.0 - 3.0 * f) * f - 1.0, (9.0 * f - 10.0) * f, (8.0 - 9.0 * f) * f + 1.0, (3.0 * f - 2.0) * f); }
void main(){
  vec2 g = vertexPosition.xy * 10.0, c = min(floor(g), vec2(19.0, 9.0)), f = g - c;
  vec4 a = curve(f.x), b = curve(f.y), da = slope(f.x), db = slope(f.y);
  vec3 p = vec3(0.0), du = vec3(0.0), dv = vec3(0.0);
  for (int j = 0; j < 4; j++) {
    vec3 r = vec3(0.0), dr = vec3(0.0);
    int row = 21 * clamp(int(c.y) + j - 1, 0, 10);
    for (int i = 0; i < 4; i++) {
      vec3 q = node[row + clamp(int(c.x) + i - 1, 0, 20)];
      r += a[i] * q; dr += da[i] * q;
    }
    p += b[j] * r; du += b[j] * dr; dv += db[j] * r;
  }
  mat3 turn = mat3(wind.x, 0.0, wind.y, 0.0, 1.0, 0.0, -wind.y, 0.0, wind.x);
  wp = flag.xyz + turn * p * flag.w;
  clothN = turn * normalize(cross(dv, du) + vec3(0.0, 0.0, 1e-6));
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
        self.motion = Motion()
        from frame_native import driver
        self.native = getattr(driver, "cloth", None)
        if self.native:
            self.poles = [(self.motion.pole(x,z,h), (x,y,z,h)) for x,z,y,h in flags]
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
        self.sh, self.loc = sh, {k: rl.get_shader_location(sh, k) for k in ("node", "wind", "flag")}

    def draw(self, t, eye, seen):
        """seen(x, z, y, pad) -> on screen."""
        if not len(self.flags):
            return
        from gl3d import rl, ffi
        near = np.flatnonzero(np.hypot(self.flags[:, 0] - eye[0], self.flags[:, 1] - eye[2]) < FAR)
        visible = []
        for i in near:
            x,z,y,h = self.flags[i]
            if seen(x,z,y,2.5*h):
                visible.append(i)
        if not visible:
            return
        rl.rl_disable_backface_culling()
        try:
            if self.native:
                m = self.model
                for i in visible:
                    (take, delay, offset, way), flag = self.poles[i]
                    self.native(take, (t-delay-offset)*self.motion.fps, way, flag,
                                m.meshes[0], m.materials[0], m.transform, self.loc["node"], self.loc["wind"], self.loc["flag"])
                return
            for i in visible:
                x,z,y,h = self.flags[i]
                nodes, way = self.motion.at(t, x, z, h)
                nodes = np.ascontiguousarray(nodes, np.float32)
                rl.set_shader_value_v(self.sh, self.loc["node"], ffi.cast("float *", nodes.ctypes.data), rl.SHADER_UNIFORM_VEC3, len(nodes))
                rl.set_shader_value(self.sh, self.loc["wind"], ffi.new("float[2]", way), rl.SHADER_UNIFORM_VEC2)
                rl.set_shader_value(self.sh, self.loc["flag"], ffi.new("float[4]", [x, y, z, h]), rl.SHADER_UNIFORM_VEC4)
                rl.draw_model(self.model, (0., 0., 0.), 1., rl.WHITE)
        finally:
            rl.rl_enable_backface_culling()
