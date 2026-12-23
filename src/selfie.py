"""Selfie: key P.  The camera swings round in front of the avatar at eye level, the avatar blurts a catchy phrase,
and a burst of frames is saved to selfies/<date-time>/frame_NNN.jpg.  The world is drawn with a short view distance
(cheap city overview beyond it), over a procedural sky: clouds by day, stars and moon at night."""
from texts import TXT
import math
import os
import random
import time

import pyray as rl

import font
import gl3d
import vehicles
import renderer_v2
import poi

V3 = rl.Vector3
UP = V3(0, 1, 0)
DUR = 2.6
SHOTS = 10
FOVY = 68.0
VIEW = 150.0                                         # metres of full-detail world around the avatar

PHRASES = [TXT("selfie.0001"), TXT("selfie.0002"), TXT("selfie.0003"), TXT("selfie.0004"), TXT("selfie.0005"),
           TXT("selfie.0006"), TXT("selfie.0007"), TXT("selfie.0008"), TXT("selfie.0009"), TXT("selfie.0010")]


def _mix(a, b, k):
    return tuple(int(a[i] + (b[i] - a[i]) * k) for i in range(3))


def _cloud_sun(elevation, sun, cover):
    """High wisps see the low Sun while the city is still behind the ridge."""
    def ramp(x):
        t = min(1., max(0., x))
        return t*t*(3.-2.*t)

    deg = math.degrees(elevation)
    strength = ramp((deg+5.)/4.) * ramp((12.-deg)/7.) * ramp((.95-cover)/.55)
    amber = ramp((deg+1.5)/9.)
    return (sun[0], .055 + (sun[1]-.055)*amber, .085 + (sun[2]-.085)*amber, strength)


SKY_FS = """#version 330
in vec2 fragTexCoord;
out vec4 finalColor;
uniform vec3 camF; uniform vec3 camR; uniform vec3 camU;   // camera basis (world: x east, y up, z south)
uniform vec4 proj;                                         // x = tan(fovy/2), y = aspect, z = time, w = night (0..1)
uniform vec4 sunD;                                         // xyz = unit vector to the sun, w = sky colour elevation (rad)
uniform vec4 sunC;                                         // rgb = sun colour, a = cloud / rain cover
uniform sampler2D starMap;
uniform vec4 rotation, moonState;
#define moonD moonState.xyz
uniform vec4 cloudSun; // transmitted sunlight and twilight strength
uniform vec4 skyEye;
uniform sampler2D texture0;
uniform vec4 ridgeState; // x: distant-only blend, y: atlas available
uniform vec4 skyTop, skyBand;
uniform vec3 wetView, wetSkyH, wetSkyZ, SUNL, SUNCOL, hazeTune;
uniform vec4 hazeInfo;
uniform float moonFill;
#define SKY_AIR_ONLY
""" + gl3d.AIR_FN + gl3d.HORIZON_FN + """
""" + (renderer_v2.shader("cloud_density.glsl") if renderer_v2.ENABLED else "") + """

float h21(vec2 p){ p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
float vnoise(vec2 p){ vec2 i = floor(p), f = fract(p); f = f*f*(3.0-2.0*f);
  return mix(mix(h21(i), h21(i+vec2(1,0)), f.x), mix(h21(i+vec2(0,1)), h21(i+vec2(1,1)), f.x), f.y); }

void main(){
  vec2 q = vec2((fragTexCoord.x - 0.5) * 2.0 * proj.y, (0.5 - fragTexCoord.y) * 2.0) * proj.x;
  vec3 d = normalize(camF + camR * q.x + camU * q.y);
  vec3 s = sunD.xyz;
  float el = sunD.w;                               // sky colour elevation, radians
  float day = smoothstep(-0.10, 0.12, el);         // 0 = night sky, 1 = full daylight
""" + ("""
  float twi = 1.0 - smoothstep(0.0, 0.31, abs(skyTop.w + 0.02)); // V2 palette elevation
""" if renderer_v2.ENABLED else """
  float twi = 1.0 - smoothstep(0.0, 0.1875, abs(el + 0.02));
""") + """
  float mu = dot(d, s);
  float y = max(d.y, 0.0);
  // Rayleigh-ish clear sky: deep blue overhead, pale at the horizon (long air path), brighter and whiter nearer the sun
  float path = 1.0 / (y + 0.12);
  vec3 zen = mix(vec3(0.04, 0.10, 0.30), vec3(0.10, 0.27, 0.66), smoothstep(0.0, 0.5, sin(max(el, 0.0))));
  vec3 hor = mix(vec3(0.40, 0.52, 0.72), vec3(0.62, 0.76, 0.94), smoothstep(0.0, 0.7, sin(max(el, 0.0))));
  vec3 sky = mix(hor, zen, pow(y, 0.45));
  // Mie forward scatter: warm glow round the sun, wide halo plus a tight bright aureole
  float glow = pow(max(mu, 0.0), 6.0) * 0.30 + pow(max(mu, 0.0), 48.0) * 0.55 + pow(max(mu, 0.0), 600.0) * 1.8;
  vec3 mieC = mix(vec3(1.0, 0.93, 0.80), sunC.rgb, 0.7);
  sky += mieC * glow * (0.35 + 0.65 * (1.0 - y)) * smoothstep(-0.12, 0.1, el);
  // Twilight: sun side of the horizon burns orange-red, the opposite side shows a pink belt of Venus over a blue-grey earth shadow
  float az = dot(normalize(vec3(d.x, 0.0, d.z) + 1e-5), normalize(vec3(s.x, 0.0, s.z) + 1e-5));
  float sunSide = smoothstep(-0.3, 1.0, az);
  float hb = exp(-y * 3.0);                                      // hugging the horizon
  vec3 burn = mix(vec3(1.0, 0.46, 0.16), vec3(1.0, 0.72, 0.42), 1.0 - sunSide);
  sky = mix(sky, burn * (0.55 + 0.7 * sunSide), min(1.0, twi * 1.5) * hb * (0.30 + 0.70 * sunSide) * (1.0 - 0.2 * y));
  vec3 vio = vec3(0.50, 0.38, 0.62);
  float oppo = (1.0 - sunSide) * twi;
  sky = mix(sky, mix(vio, vec3(0.95, 0.62, 0.62), exp(-y * 14.0)), oppo * exp(-y * 3.2) * 0.55);
  sky = mix(sky, vec3(0.22, 0.26, 0.42), oppo * exp(-y * 40.0) * 0.30);
  // Night: deep navy gradient, faint horizon sky-glow, stars and the milky band, a real moon
  vec3 nz = vec3(0.012, 0.020, 0.060), nh = vec3(0.060, 0.075, 0.140);
  vec3 night = mix(nh, nz, pow(y, 0.5));
  // Inverse local rotation to catalogue right ascension and declination.
  float meridian = dot(d.yz,rotation.wz);
  float ra = atan(rotation.x,rotation.y) + atan(d.x,meridian);
  float dec = asin(clamp(rotation.z*d.y-rotation.w*d.z,-1.,1.));
  vec2 sp = vec2(ra,dec)*70.;
  vec3 star = texture(starMap,vec2(fract(ra/6.2831853),.5-dec/3.14159265)).rgb;
  vec2 seed = star.gb;
  float tw = 0.84 + 0.16 * sin(proj.z * (1.5 + 3.0 * seed.x) + seed.x * 40.0);
  vec3 starC = mix(vec3(0.75, 0.85, 1.0), vec3(1.0, 0.88, 0.70), seed.y);
  night += starC * star.r * star.r * tw * 6.0 * smoothstep(0.0, 0.12, d.y);
  float band = exp(-pow(dot(d, normalize(vec3(0.35, 0.80, -0.48))) * 5.0, 2.0));
  night += vec3(0.055, 0.060, 0.085) * band * (0.5 + vnoise(sp * 0.35)) * 0.8 * smoothstep(0.0, 0.2, d.y);
  float mm = dot(d, moonD);
  float lunar = (1.0 - smoothstep(-0.15, 0.0, el))*smoothstep(-.03,.03,moonD.y);
  float moonDisc = lunar * smoothstep(0.99955, 0.99975, mm);             // ~2 degrees: a little larger than the real half degree
  vec3 mt = normalize(cross(moonD, vec3(0.0, 1.0, 0.0))); vec3 mu2 = cross(mt, moonD);
  vec2 mp = vec2(dot(d, mt), dot(d, mu2)) / 0.0300;
  vec3 normal = mt*mp.x + mu2*mp.y - moonD*sqrt(max(0.,1.-dot(mp,mp)));
  float lit = smoothstep(-.045,.045,dot(normal,s));
  night *= 1.-moonDisc;
  lunar *= 1.+moonState.w;
  float crater = 0.78 + 0.22 * vnoise(mp * 3.0 + 4.0) * vnoise(mp * 7.0);
  vec3 moonLight = vec3(0.95, 0.93, 0.85) * moonDisc * (1.+moonState.w) * mix(0.025, 1.0, lit) * crater * 1.7;
  moonLight += vec3(0.45, 0.55, 0.80) * lunar * moonState.w * (pow(max(mm, 0.0), 120.0) * 0.30 + pow(max(mm, 0.0), 12.0) * 0.05);
  night += moonLight;
  float below = smoothstep(0.0, -0.04, d.y);
  vec3 col = mix(night, sky, day);
  // Sun disc and bloom, only when it is up and not covered; clouds / rain grey the whole sky
  float sd = smoothstep(0.99985, 0.99992, mu) * smoothstep(-0.05, 0.02, el + (d.y - s.y) * 0.0);
  col += sunC.rgb * sd * 6.0 * (1.0 - sunC.a);
  float cover = sunC.a;
  vec3 gray = mix(vec3(0.60, 0.64, 0.70), vec3(0.03, 0.035, 0.05), 1.0 - day) * (0.55 + 0.45 * (1.0 - y * 0.6));
  gray += mix(vec3(0.0), burn * 0.35, twi * hb * sunSide);
  col = mix(col, gray, cover * 0.85);
  moonLight *= (1.-day)*(1.-cover*.85)*(1.-below);
  col = mix(col, hor * mix(0.04, 1.0, day) * 0.9, below);
""" + (renderer_v2.shader("clouds.glsl") if renderer_v2.ENABLED else "") + """
  // Double only the visible Moon contribution after the sky curve, which
  // otherwise clips the bright disc before the scene receives it.
  vec3 mapped = pow(1. - exp(-col * 1.7), vec3(.92));
  if (lunar > 0. && mm > 0.) {
    vec3 background = max(vec3(0.), col - moonLight);
    mapped += mapped - pow(1. - exp(-background * 1.7), vec3(.92));
  }
  col = mapped;
""" + ("""
  // Offset part of Night.draw's multiply on moonlit clouds only.
  col*=1.+vec3(1.05,.82,.16)*opacity*(1.-day)*(.5+.5*rim);
  // Elevated clouds still see direct light above the city's blue twilight tint.
  col+=vec3(.78,.28,.085)*sunlit*opacity*(.54+proj.w);
  // Retain a bright core for metering and wet reflections before the final
  // display curve. Geometry drawn over the sky also occludes this energy.
  float glare=(2.6*sd+.86*pow(max(mu,0.),420.)*smoothstep(-.04,.04,el));
  col+=skyEye.w*sunC.rgb*glare*(1.-opacity)*(1.-cover);
""" if renderer_v2.ENABLED else "") + """
  // The atlas fades out below its base. Keep the low Sun out of that fade.
  if(ridgeState.y>.5 && d.y<0.)
    col=mix(col,vec3(.11,.14,.21),smoothstep(.0,.06,-d.y)*ridgeSun.w);
  // North at the seam, clockwise. Four padded quarters per 16K panorama.
  if (ridgeState.y > .5 && d.y > -.35 && d.y < .28) {
    float quarter = fract(atan(d.x,-d.z) / 6.28318530718) * 4.;
    // Project the distant band at an effective 23 km, relative to city elevation.
    float slope = d.y / length(d.xz) + ridgeState.z / 23000.;
    float row = 576. - atan(slope / 1.25) * (16384. / 6.28318530718);
    vec2 uv = vec2((1. + fract(quarter)*4096.)/4098.,
                   (floor(quarter)*800. + clamp(row,.5,799.5))/6400.);
    vec4 ridge = mix(texture(texture0,uv), texture(texture0,uv+vec2(0.,.5)),ridgeState.x);
    ridge.rgb = clamp((ridge.rgb - .5*ridge.a)*1.5 + .5*ridge.a,vec3(0.),vec3(ridge.a));
    vec3 tint = mix(vec3(.095,.13,.20),vec3(1.),day);
    tint *= mix(vec3(1.),vec3(1.,.72,.60),twi*.55);
    // Apply air to straight colour, then restore coverage at the antialiased edge.
    if(ridge.a>0.) {
      vec3 hills = horizonAir(ridge.rgb*tint/ridge.a,d,23000.,-d);
      col = mix(col,hills,ridge.a);
    }
  }
  finalColor = vec4(col, 1.0);
}
"""




def _vodno_blend(pos):
    """Fade out the painted summit on the southern slopes, before reaching the crest."""
    def ramp(v):
        t = min(1., max(0., v))
        return t*t*(3.-2.*t)
    south = ramp((pos.z-1000.)/1100.)
    west = ramp((2000.-pos.x)/2000.)
    return south * west * max(ramp((pos.y-45.)/155.), ramp((pos.z-2100.)/1100.))


class Selfie:
    def __init__(self, root):
        self.root = os.path.join(root, "selfies")
        self.t = None
        self.dir = None
        self.n = 0
        self.rng = random.Random(5)
        self.clouds = [(self.rng.uniform(0, math.tau), self.rng.uniform(0.1, 0.85), self.rng.uniform(0.8, 1.9),
                        [(self.rng.uniform(-1, 1), self.rng.uniform(-0.3, 0.3), self.rng.uniform(0.5, 1.0)) for _ in range(5)]) for _ in range(30)]
        # cartoon shape: puffs in a row, biggest in the middle, all resting on one flat base line
        self.clouds = [(az, el, sz, sorted((ox, 0.0, (0.6 + 0.4 * (1 - abs(ox))) * r) for ox, _oy, r in puffs)) for az, el, sz, puffs in self.clouds]
        self.stars = [(self.rng.uniform(0, math.tau), self.rng.uniform(0.05, 0.9), self.rng.uniform(0.4, 1.0)) for _ in range(190)]
        self.phrase = ""
        self.cam = None
        self.flash = 0.0
        self.saved_dir = ""

    @property
    def active(self):
        return self.t is not None

    def start(self, sim, lik_id, say):
        wk = sim.walker
        if self.active or sim.mode != "foot" or wk is None or wk.health <= 0:
            return False
        self.t, self.n = 0.0, 0
        stamp = time.strftime("%Y%m%d_%H%M%S")
        self.dir = os.path.join(self.root, "selfie_" + stamp)
        self.phrase = f"{self.rng.choice(PHRASES)} {poi.tail_for(lik_id, self.rng)}"
        say(self.phrase, wk.x, wk.y)
        return True

    def camera(self, sim, world):
        """-> (Camera3D, rect) looking at the avatar's face from slightly to one side."""
        wk = sim.walker
        s = self.t / DUR
        ang = wk.h + math.sin(s * 3.1) * 0.55 + 0.1
        d = 1.35 + 0.25 * math.sin(s * 2.0)
        az = wk.az if wk.az is not None else world.ground_y(wk.x, wk.y)
        px, pz = wk.x + math.cos(ang) * d, wk.y + math.sin(ang) * d
        eye = az + 1.62 + 0.08 * math.sin(s * 5.0)
        cam = rl.Camera3D(V3(px, eye, pz), V3(wk.x, az + 1.52, wk.y), UP, FOVY, rl.CAMERA_PERSPECTIVE)
        rect = (wk.x - VIEW, wk.y - VIEW, wk.x + VIEW, wk.y + VIEW)
        return cam, rect

    def tunnel(self, world, o):
        """-> (blend 0..1, heading) when o is down in a covered road underpass: 0 -> 1 over the first 10% of its length, back over the last 10%."""
        best = (0.0, 0.0)
        for u in getattr(world, "underpass", None) or ():
            path = u.get("_camera_path")
            if path is None:
                P = u.get("camera_pts", u["pts"])
                if len(P) < 2:
                    continue
                roof = u.get("camera_roof", u["roof"])
                cum = [0.0]
                for (ax, ay), (bx, by) in zip(P, P[1:]):
                    cum.append(cum[-1] + math.hypot(bx - ax, by - ay))
                xs, ys = zip(*P)
                r = u["hw"]
                path = u["_camera_path"] = (min(xs) - r, min(ys) - r, max(xs) + r, max(ys) + r, P, roof, cum)
            x0, y0, x1, y1, P, roof, cum = path
            if not (x0 <= o.x <= x1 and y0 <= o.y <= y1):
                continue
            L = cum[-1]
            if L < 1.0:
                continue
            for i, ((ax, ay), (bx, by)) in enumerate(zip(P, P[1:])):
                dx, dy = bx - ax, by - ay
                l2 = dx * dx + dy * dy or 1e-9
                t = max(0.0, min(1.0, ((o.x - ax) * dx + (o.y - ay) * dy) / l2))
                if math.hypot(o.x - ax - dx * t, o.y - ay - dy * t) < u["hw"] and o.az is not None and o.az < roof[i] - 2.0:
                    sd = cum[i] + t * (cum[i + 1] - cum[i])
                    k = max(0.0, min(1.0, min(sd, L - sd) / (0.1 * L)))
                    if k > best[0]:
                        hd = math.atan2(dy, dx)
                        if math.cos(o.h - hd) < 0:                 # face the way the avatar goes
                            hd += math.pi
                        best = (k, hd)
        return best

    def tunnel_cam(self, cam, o, world, dt):
        """Top view -> low wide 3rd-person view through a covered underpass (under its ceiling), blended by tunnel()."""
        k, hd = self.tunnel(world, o)
        k_ = getattr(self, "tk_", 0.0)
        k_ += (k - k_) * (-math.expm1(-8.0 * dt))          # just smooths the step at the mouths
        self.tk_ = k_
        if k_ < 1e-3:
            return cam
        d = (hd - getattr(self, "th_", hd) + math.pi) % math.tau - math.pi
        self.th_ = getattr(self, "th_", hd) + d * (-math.expm1(-3.0 * dt))
        h = self.th_
        az = o.az if o.az is not None else world.ground_y(o.x, o.y)
        P = (o.x - math.cos(h) * 7.0, az + 2.7, o.y - math.sin(h) * 7.0)      # 4.4 m headroom: well under the ceiling
        T = (o.x + math.cos(h) * 3.0, az + 1.0, o.y + math.sin(h) * 3.0)
        p, t = cam.position, cam.target
        s = k_ * k_ * (3 - 2 * k_)
        m = lambda a, b: a + (b - a) * s
        return rl.Camera3D(V3(m(p.x, P[0]), m(p.y, P[1]), m(p.z, P[2])), V3(m(t.x, T[0]), m(t.y, T[1]), m(t.z, T[2])),
                           UP, m(cam.fovy, FOVY * 1.12), rl.CAMERA_PERSPECTIVE)

    def chase(self, sim, world, dt):
        """Street-level chase camera: slightly behind and above the avatar or car."""
        o = sim.car if sim.mode == "car" else sim.walker
        tgt = o.h
        d = (tgt - getattr(self, "cy_", tgt) + math.pi) % math.tau - math.pi
        self.cy_ = getattr(self, "cy_", tgt) + d * (-math.expm1(-5.0 * dt))
        h = self.cy_
        az_tgt = o.az if o.az is not None else world.ground_y(o.x, o.y)
        az = getattr(self, "ch_az_", None)
        if az is None or abs(az_tgt - az) > 6.0:
            az = az_tgt
        else:
            az += (az_tgt - az) * (-math.expm1(-10.0 * dt))
        self.ch_az_ = az
        heli = sim.mode == "car" and sim.car is not None and sim.car.kind in vehicles.FLY
        length = vehicles.DIMS[o.kind][0] if sim.mode == "car" else 0.0
        back, up, ahead = (17.0, 8.5, 5.0) if heli else (max(8.0, length * 0.9), 5.0, 3.0) if sim.mode == "car" else (4.5, 3.6, 2.0)
        tunnel, _ = self.tunnel(world, o) if not heli else (0.0, 0.0)
        smooth = getattr(self, "ch_tunnel_", 0.0)
        smooth += (tunnel - smooth) * (-math.expm1(-8.0 * dt))
        self.ch_tunnel_ = smooth
        up -= 2.3 * smooth
        h += getattr(self, "look_yaw", 0.0)                # mouse free-look orbit (0 when the mouse steers)
        lp = getattr(self, "look_pitch", 0.0)
        up += max(lp, 0.0) * back
        lift = max(-lp, 0.0) * 30.0                     # mouse up: the camera tilts up towards the sky
        ind = getattr(o, "indoor", None)
        px, pz = o.x - math.cos(h) * back, o.y - math.sin(h) * back
        cy_ = az + up
        if ind is not None:                                # in the mall: its own walls and ceiling
            px, pz = ind.cam_fit(px, pz)
            cy_ = min(cy_, az + ind.cam_top(px, pz))        # under the mall's ceiling (lower in the corridors and doors)
        cam = rl.Camera3D(V3(px, cy_, pz), V3(o.x + math.cos(h) * ahead, az + 0.44 + 0.6 * smooth + lift, o.y + math.sin(h) * ahead), UP, FOVY, rl.CAMERA_PERSPECTIVE)
        self.cam = cam
        f = VIEW * 1.35 * (2.0 if heli else 1.0)           # matches main.py streaming ring; FarView + buildinglod seamlessly cover beyond
        return cam, (o.x - f, o.y - f, o.x + f, o.y + f)

    _CLOUD_DISC = None

    @classmethod
    def _cloud_disc_id(cls):
        if cls._CLOUD_DISC is None:
            n = 64
            img = rl.gen_image_color(n, n, rl.Color(255, 255, 255, 0))
            for j in range(n):
                dy = (j + 0.5) / n * 2.0 - 1.0
                for i in range(n):
                    dx = (i + 0.5) / n * 2.0 - 1.0
                    d = math.hypot(dx, dy)
                    if d <= 0.94:
                        a = 255
                    elif d < 1.0:
                        a = int(255 * (1.0 - d) / 0.06)
                    else:
                        continue
                    rl.image_draw_pixel(img, i, j, rl.Color(255, 255, 255, a))
            tex = rl.load_texture_from_image(img)
            rl.unload_image(img)
            rl.set_texture_filter(tex, rl.TEXTURE_FILTER_BILINEAR)
            cls._CLOUD_DISC = tex
        return cls._CLOUD_DISC.id

    def _sky_shader_draw(self, cam, f, r, u, hour, dark, t, sw, sh, cover):
        """Whole sky in one full-screen pass: scattering gradient, sun disc and glow, twilight belts, stars, moon."""
        import sunshadow
        sh_ = getattr(self, "_sky_sh", None)
        if sh_ is None:
            sh_ = self._sky_sh = rl.load_shader_from_memory(rl.ffi.NULL, SKY_FS)
            gl3d._sun_register(sh_)
            self._sky_loc = {n: rl.get_shader_location(sh_, n) for n in ("camF", "camR", "camU", "proj", "sunD", "sunC", "moonState", "rotation", "skyEye", "cloudSun", "skyTop", "skyBand", "ridgeState")}
            self._sky_buf = {n: rl.ffi.new("float[4]") for n in self._sky_loc}
            atlas = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "sky", "skopje.png")
            self._stars = rl.load_texture(os.path.join(os.path.dirname(atlas), "stars.png"))
            rl.set_texture_filter(self._stars, rl.TEXTURE_FILTER_BILINEAR)
            self._star_loc = rl.get_shader_location(sh_, "starMap")
            self._sky_tex = rl.load_texture(atlas) if os.path.isfile(atlas) else None
            self._ridges = bool(self._sky_tex and self._sky_tex.id)
            if self._ridges:
                rl.set_texture_filter(self._sky_tex, rl.TEXTURE_FILTER_BILINEAR)
            else:
                self._sky_tex = rl.load_texture_from_image(rl.gen_image_color(2, 2, rl.WHITE))
        sv, el = sunshadow.sun_at(hour, shadow=False)
        sc = sunshadow.sun_color(hour, cover)
        cloud_sun = _cloud_sun(el, sc, cover)
        ml, fraction = sunshadow.moon_at(hour, getattr(self, "day", 0)) if el < 0 else (-sv, 0.)
        vals = {"ridgeState": (1. if getattr(self,"terrain_horizon",False) else _vodno_blend(cam.position), float(self._ridges), cam.position.y, 0.),
                "camF": f + (0.0,), "camR": r + (0.0,), "camU": u + (0.0,),
                "proj": (math.tan(math.radians(cam.fovy) * 0.5), sw / max(1.0, sh), t, dark),
                "sunD": (*sv, sunshadow.daylight_elevation(el)), "sunC": sc + (cover,), "moonState": (*ml, fraction),
                "rotation": sunshadow.sky_rotation(hour)}
        if renderer_v2.ENABLED:
            top, band, haze = sunshadow.sky_palette(el)
            vals["skyTop"] = (*top, sunshadow.color_elevation(el))
            vals["skyBand"] = (*band, haze)
            vals["cloudSun"] = cloud_sun
            vals["skyEye"] = (cam.position.x,cam.position.y,cam.position.z,float(getattr(self,'hdr_adapt',False)))
        for n, v in vals.items():
            self._sky_buf[n][0:4] = v
            rl.set_shader_value(sh_, self._sky_loc[n], self._sky_buf[n], rl.SHADER_UNIFORM_VEC3 if n in ("camF", "camR", "camU") else rl.SHADER_UNIFORM_VEC4)
        rl.begin_shader_mode(sh_)
        rl.set_shader_value_texture(sh_, self._star_loc, self._stars)
        rl.draw_texture_pro(self._sky_tex, rl.Rectangle(0, 0, self._sky_tex.width, self._sky_tex.height), rl.Rectangle(0, 0, sw, sh), rl.Vector2(0, 0), 0.0, rl.WHITE)
        rl.end_shader_mode()
        return cloud_sun

    def sky(self, cam, dark, hour, t, sw, sh, cloud=0.0, rain=0.0, simple=False):
        """Gradient + clouds / stars, drawn before the 3D pass; returns the horizon screen y."""
        import raylib as RL
        # Fast inline horizon projection (avoids rl.get_world_to_screen CFFI alloc)
        p_, q_, up_ = cam.position, cam.target, cam.up
        fx_, fy_, fz_ = q_.x - p_.x, q_.y - p_.y, q_.z - p_.z
        fl_ = math.sqrt(fx_ * fx_ + fy_ * fy_ + fz_ * fz_) or 1.0
        fx_, fy_, fz_ = fx_ / fl_, fy_ / fl_, fz_ / fl_
        rx_ = fy_ * up_.z - fz_ * up_.y
        ry_ = fz_ * up_.x - fx_ * up_.z
        rz_ = fx_ * up_.y - fy_ * up_.x
        rn_ = math.sqrt(rx_ * rx_ + ry_ * ry_ + rz_ * rz_) or 1.0
        rx_, ry_, rz_ = rx_ / rn_, ry_ / rn_, rz_ / rn_
        ux_, uy_, uz_ = ry_ * fz_ - rz_ * fy_, rz_ * fx_ - rx_ * fz_, rx_ * fy_ - ry_ * fx_
        fpx_ = (sh * 0.5) / math.tan(math.radians(cam.fovy) * 0.5)
        yaw = math.atan2(fz_, fx_)
        dx_, dz_ = math.cos(yaw) * 4000.0, math.sin(yaw) * 4000.0
        zc_ = dx_ * fx_ + dz_ * fz_
        hz_raw = sh * 0.5 - ((dx_ * ux_ + dz_ * uz_) * (fpx_ / zc_)) if zc_ > 0.1 else -3.0 * sh
        hz = max(-3.0 * sh, min(4.0 * sh, hz_raw))   # true horizon: sky objects hang off it
        hy = int(max(sh * 0.15, min(sh * 0.9, hz)))
        dusk = 1.0 - abs(dark - 0.5) * 2.0 if 0.0 < dark < 1.0 else 0.0
        ov = min(1.0, max(cloud, rain))
        cloud_sun = self._sky_shader_draw(cam, (fx_, fy_, fz_), (rx_, ry_, rz_), (ux_, uy_, uz_), hour, dark, t, sw, sh, ov)
        if simple or renderer_v2.ENABLED:
            return hy
        hfov = 2 * math.atan(math.tan(math.radians(cam.fovy) / 2) * sw / sh)
        ppr = sw / (2 * math.tan(hfov / 2))                           # pixels per radian near the centre
        def sx(az):
            d = (az - yaw + math.pi) % math.tau - math.pi
            return None if abs(d) > hfov * 0.7 else sw / 2 + math.tan(d) * ppr
        def ey(el):                                               # screen y of an elevation (el*0.6 rad above the horizon)
            return hz - math.tan(el * 0.6) * ppr
        c4, v2, tc = RL.rlColor4ub, RL.rlVertex2f, RL.rlTexCoord2f
        night = min(1.0, max(0.0, dark - 0.45) / 0.45)                              # cartoon clouds: outline, shaded body, bright top, flat bottom
        top_rgb = _mix(_mix((255, 255, 255), (255, 226, 196), dusk), (92, 102, 140), night)
        body_rgb = _mix(_mix((206, 218, 238), (236, 158, 150), dusk), (50, 58, 92), night)
        line_rgb = _mix(_mix((118, 146, 192), (160, 92, 108), dusk), (26, 30, 56), night)
        if ov > 0.01:
            top_rgb = _mix(top_rgb, _mix((116, 124, 136), (34, 40, 54), night), ov * 0.90)
            body_rgb = _mix(body_rgb, _mix((68, 76, 88), (20, 24, 36), night), ov * 0.92)
            line_rgb = _mix(line_rgb, _mix((40, 46, 58), (12, 14, 24), night), ov * 0.92)
        if cloud_sun[3] > 0.:
            warm = tuple(255*math.sqrt(c) for c in cloud_sun[:3])
            body_rgb = _mix(body_rgb, _mix(warm, (196, 120, 155), .45), cloud_sun[3])
            top_rgb = _mix(top_rgb, _mix(warm, (255, 197, 149), .56), cloud_sun[3])
            line_rgb = _mix(line_rgb, (145, 75, 96), cloud_sun[3])
        vis_clouds = []
        for az, el, sz, puffs in self.clouds:
            # project the cloud's true direction through the real camera basis: it pitches, heaves and rolls exactly like the 3D world
            a_, e_ = az + t * 0.004, el * 0.6
            ce_ = math.cos(e_)
            dxc, dyc, dzc = math.cos(a_) * ce_, math.sin(e_), math.sin(a_) * ce_
            zc = dxc * fx_ + dyc * fy_ + dzc * fz_
            if zc < 0.15:
                continue
            x = sw / 2 + (dxc * rx_ + dyc * ry_ + dzc * rz_) / zc * fpx_
            if x < -0.6 * sw or x > 1.6 * sw:
                continue
            base = sh / 2 - (dxc * ux_ + dyc * uy_ + dzc * uz_) / zc * fpx_ + 20 * sz
            if base - 80 * sz > hy + 40:
                continue
            pc = [(x + ox * 90 * sz, r * 40 * sz) for ox, _oy, r in puffs]
            vis_clouds.append((pc, pc[0][0], pc[-1][0], base, min(r for _x, r in pc) * 1.2))
        if vis_clouds:
            # 1) Outline + body flat-bottom slabs (untextured quads)
            # 2) Outline + body + lit-top puffs (4-vert textured disc quads = 10x fewer CFFI calls)
            disc_id = self._cloud_disc_id()
            for grow, rgb in ((3.0, line_rgb), (0.0, body_rgb)):
                RL.rlSetTexture(0)
                RL.rlBegin(RL.RL_QUADS)
                c4(rgb[0], rgb[1], rgb[2], 255)
                for _pc, x0, x1, base, hb in vis_clouds:
                    rx0, ry0, rx1, ry1 = x0 - grow, base - hb - grow, x1 + grow, base + grow
                    v2(rx0, ry0); v2(rx0, ry1); v2(rx1, ry1); v2(rx1, ry0)
                RL.rlEnd()
                RL.rlSetTexture(disc_id)
                RL.rlBegin(RL.RL_QUADS)
                c4(rgb[0], rgb[1], rgb[2], 255)
                for pc, _x0, _x1, base, _hb in vis_clouds:
                    for px, r in pc:
                        rr = r + grow
                        cy_ = base - r
                        tc(0.0, 0.0); v2(px - rr, cy_ - rr)
                        tc(0.0, 1.0); v2(px - rr, cy_ + rr)
                        tc(1.0, 1.0); v2(px + rr, cy_ + rr)
                        tc(1.0, 0.0); v2(px + rr, cy_ - rr)
                RL.rlEnd()
            RL.rlSetTexture(disc_id)
            RL.rlBegin(RL.RL_QUADS)
            c4(top_rgb[0], top_rgb[1], top_rgb[2], 255)
            for pc, _x0, _x1, base, _hb in vis_clouds:
                for px, r in pc:
                    rr = r * 0.78
                    cx_ = px - r * 0.08
                    cy_ = base - r * 1.22
                    tc(0.0, 0.0); v2(cx_ - rr, cy_ - rr)
                    tc(0.0, 1.0); v2(cx_ - rr, cy_ + rr)
                    tc(1.0, 1.0); v2(cx_ + rr, cy_ + rr)
                    tc(1.0, 0.0); v2(cx_ + rr, cy_ - rr)
            RL.rlEnd()
            RL.rlSetTexture(0)
            # Subtle dark rain curtains hanging beneath storm clouds when raining
            if rain > 0.15:
                RL.rlBegin(RL.RL_QUADS)
                rc = _mix((96, 108, 124), (24, 30, 44), night)
                ra = int(52 * rain)
                for _pc, x0, x1, base, _hb in vis_clouds:
                    drop_h = max(35.0, (hy - base) * 0.55)
                    c4(rc[0], rc[1], rc[2], ra); v2(x0 + 8, base); v2(x1 - 8, base)
                    c4(rc[0], rc[1], rc[2], 0);  v2(x1 - 24, base + drop_h); v2(x0 - 8, base + drop_h)
                RL.rlEnd()
        return hy

    def haze(self, hy, dark, sw, rain=0.0, cloud=0.0):
        """Subtle far-clip blend at the horizon; fades out when 3D isotropic rain haze is active."""
        ov = min(1.0, max(cloud * 0.5, rain))
        a = int(110 * max(0.2, 1.0 - ov * 0.75))
        c = _mix((200, 215, 230), (30, 36, 70), dark)
        if ov > 0.01:
            c = _mix(c, _mix((142, 152, 166), (26, 32, 46), dark), ov * 0.8)
        rl.draw_rectangle_gradient_v(0, hy - 55, sw, 55, rl.Color(*c, 0), rl.Color(*c, a))
        rl.draw_rectangle_gradient_v(0, hy, sw, 40, rl.Color(*c, a), rl.Color(*c, 0))

    def overlay(self, sw, sh):
        """Phone-style frame, caption and the flash of a shot."""
        rl.draw_rectangle_lines_ex(rl.Rectangle(10, 10, sw - 20, sh - 20), 6, rl.Color(255, 255, 255, 190))
        wpx = font.measure_text(self.phrase, 34)
        font.draw_text(self.phrase, sw // 2 - wpx // 2 + 2, sh - 92, 34, rl.Color(0, 0, 0, 200))
        font.draw_text(self.phrase, sw // 2 - wpx // 2, sh - 94, 34, rl.Color(255, 240, 150, 255))
        if self.flash > 0:
            rl.draw_rectangle(0, 0, sw, sh, rl.Color(255, 255, 255, int(150 * self.flash)))

    def advance(self, dt):
        """Call once per frame; returns True on frames that must be saved AFTER end_drawing's draw (see take)."""
        self.t += dt
        self.flash = max(0.0, self.flash - dt * 6.0)
        due = self.t >= (self.n + 1) * (DUR - 0.2) / (SHOTS + 1) and self.n < SHOTS
        if self.t >= DUR:
            self.t = None
        return due

    def take(self, tex=None):
        """Save one selfie.  Call after the frame is complete (the world lives in the offscreen buffer `tex`, the window's own
        framebuffer is not what the player sees), as a polaroid JPEG."""
        if self.dir is None:
            self.n += 1
            return
        try:
            os.makedirs(self.dir, exist_ok=True)
        except OSError:
            self.n += 1
            return
        try:
            if tex is not None:
                img = rl.load_image_from_texture(tex)
                rl.image_flip_vertical(img)
            else:
                img = rl.load_image_from_screen()
            rl.image_format(img, rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8)
            w, h = img.width, img.height
            raw = bytes(rl.ffi.buffer(img.data, w * h * 4))
            rl.unload_image(img)
            from PIL import Image
            polaroid(Image.frombytes("RGBA", (w, h), raw).convert("RGB")).save(
                os.path.join(self.dir, f"frame_{self.n:03d}.jpg"), "JPEG", quality=92)
        except Exception as e:               # a failed photo must never take the game down
            print("[selfie] save failed:", e)
        self.n += 1
        self.flash = 1.0
        self.saved_dir = self.dir


def polaroid(im):
    """Instant-film look: warm faded tint, soft vignette, white frame with a thick bottom border and 'Скопје 242' inscribed."""
    from PIL import Image, ImageDraw, ImageFont, ImageEnhance
    import numpy as np
    w, h = im.size
    a = np.asarray(im, dtype=np.float32) / 255.0
    a = 0.06 + a * 0.90                                             # lifted blacks, softer whites
    a *= np.array([1.05, 1.00, 0.90], dtype=np.float32)             # warm tint
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    r = np.hypot((xx - w / 2) / (w / 2), (yy - h / 2) / (h / 2))
    a *= (1.0 - 0.28 * np.clip(r - 0.55, 0.0, 1.0) ** 1.5)[..., None]   # vignette
    im = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))
    im = ImageEnhance.Color(im).enhance(0.88)
    side = max(12, w // 28)
    bottom = side * 4
    out = Image.new("RGB", (w + 2 * side, h + side + bottom), (250, 248, 242))
    out.paste(im, (side, side))
    d = ImageDraw.Draw(out)
    try:
        f = ImageFont.truetype(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "fonts", "Oswald-SemiBold.ttf"), int(bottom * 0.5))
    except OSError:
        f = ImageFont.load_default()
    txt = "Скопје 242"
    tw = d.textlength(txt, font=f)
    d.text(((out.width - tw) / 2, h + side + bottom * 0.2), txt, font=f, fill=(70, 62, 55))
    return out
