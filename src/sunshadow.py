"""Real-time sun shadows. The sun follows the game clock over Skopje; buildings, trees and street furniture are drawn
once into a small depth map seen from the sun (depth packed into two colour channels), and the ground, road and facade
shaders (gl3d.sunShadow) look it up. The map only covers the area around the camera and is redrawn when the camera has
moved a long way, when the sun has moved a little, or when new chunk meshes arrive, so most frames cost nothing extra."""
import math
from functools import lru_cache
from pathlib import Path

import numpy as np
import pyray as rl

import gl3d
import renderer_v2

ffi = rl.ffi
LAT = math.radians(41.9973)         # Skopje
DECL = math.radians(18.0)           # sun declination: a late-spring / early-autumn day, ~14 h of daylight
NOON = 13.0                         # solar noon in game (local summer) time
MIN_ELEV = math.radians(7.0)        # shadows never get longer than ~8x the height; the sun is faded out below this
SIZE = 3072                         # shadow map resolution (9.7 cm/texel over 300 m: crisp gantry, sign and bus-stop shadows)
HALF = 150.0                        # the map covers 300 m x 300 m of ground around the camera
JOB_FRAMES = 8                      # a new map is painted over this many frames, then swapped in
RECENTER = 65.0                     # redraw when the camera has moved this far from the centre of the map
SUN_STEP = 0.008                    # redraw when the sun direction changed by this much (about 0.45 degrees)
BIAS_M = 0.35                       # depth bias in metres
SKIP_MATS = (3, 6, 21, 24)              # road surface, graffiti decals and leaf sprites (square shadows: a crown blob, mat 22, stands in) cast none
# First/last limb at city elevation against skopje.png (see test_sky_cycle).
SUNRISE = 5 + 57.5/60
SUNSET = 19 + 52.6/60
RIDGE = np.load(Path(__file__).resolve().parents[1]/"assets"/"sky"/"ridge.npy")
FULL_MOON = 0.48                   # clear night, above the horizon fade
MOON_COL = (0.64, 0.74, 0.96)       # cool silver-blue moonlight specular tint

DEPTH_VS = """#version 330
in vec3 vertexPosition;
uniform mat4 mvp;
out float dz;
void main(){ gl_Position = mvp * vec4(vertexPosition, 1.0); dz = gl_Position.z * 0.5 + 0.5; }"""
DEPTH_FS = """#version 330
in float dz;
out vec4 finalColor;
void main(){ float d = clamp(dz, 0.0, 1.0) * 255.0; finalColor = vec4(floor(d) / 255.0, fract(d), 0.0, 1.0); }"""


def sun_at(hour, *, shadow=True):
    """(unit vector towards the sun in world axes x = east, y = up, z = south; elevation in radians) at a game hour."""
    h = math.radians(15.0 * (hour - NOON))
    se = math.sin(LAT) * math.sin(DECL) + math.cos(LAT) * math.cos(DECL) * math.cos(h)
    e = math.asin(max(-1.0, min(1.0, se)))
    ce = math.cos(e)
    az = math.atan2(-math.cos(DECL) * math.sin(h) / ce, (math.sin(DECL) - se * math.sin(LAT)) / (ce * math.cos(LAT)))
    ee = max(e, MIN_ELEV) if shadow else e  # Only the shadow projection needs a minimum angle.
    return np.array([math.cos(ee) * math.sin(az), math.sin(ee), -math.cos(ee) * math.cos(az)]), e


def ridge_clearance(direction, elevation, height):
    """Angle above the same 23 km panorama sampled by Selfie."""
    az = math.atan2(direction[0], -direction[2])
    i = math.floor(az / math.tau * len(RIDGE))
    slope = 1.25 * math.tan((576. - RIDGE[i]) * math.tau / len(RIDGE))
    return elevation - math.atan(slope - height / 23000.)


def night_minutes(hour):
    return 60 * (SUNRISE - hour if hour < NOON else hour - SUNSET)


def _delay(hour, day, key):
    # Different reproducible switch times for each dawn and dusk.
    seed = (2*day + int(hour >= NOON))*0.754877666 + key*0.618033989
    return (math.sin(seed % 1 * math.tau)*43758.5453) % 1.


def automatic_headlights(hour, car=None, day=0):
    minutes = night_minutes(hour)
    if minutes < 2 or minutes >= 20:
        return minutes >= 20
    key = getattr(car, "uid", None)
    if key is None:
        key = id(car) >> 4 if car is not None else 0
    return minutes >= 2 + 18*_delay(hour, day, key)


def street_minutes(hour, day):
    # Shift the evening circuit ten minutes earlier. Keep the pre-dawn cutoff.
    return night_minutes(hour) - (5 + 10*_delay(hour, day, 0)) + (10 if hour >= NOON else 0)


def street_lights(hour, day):
    return street_minutes(hour, day) >= 0


TILT = math.radians(23.44)
SOLAR_LONG = math.asin(math.sin(DECL)/math.sin(TILT))
SOLAR_RA = math.atan2(math.cos(TILT)*math.sin(SOLAR_LONG), math.cos(SOLAR_LONG))


def sky_rotation(hour):
    """Local sidereal angle and latitude for the game's fixed summer date."""
    a = SOLAR_RA + (hour-NOON)*math.pi/12
    return math.sin(a), math.cos(a), math.sin(LAT), math.cos(LAT)


def moon_at(hour, day=0):
    """Inclined circular orbit relative to the fixed-season Sun. Full at midnight on day zero."""
    age = day + hour/24
    phase = math.pi + math.tau*age/29.53059
    lon = SOLAR_LONG + phase
    lat = math.radians(5.145)*math.sin(math.tau*age/27.21222)
    x, y, z = math.cos(lat)*math.cos(lon), math.cos(lat)*math.sin(lon), math.sin(lat)
    y, z = y*math.cos(TILT)-z*math.sin(TILT), y*math.sin(TILT)+z*math.cos(TILT)
    sa, ca, sl, cl = sky_rotation(hour)
    meridian = ca*x + sa*y
    direction = np.array([ca*y-sa*x, cl*meridian+sl*z, sl*meridian-cl*z])
    return direction, (1.-math.cos(lat)*math.cos(phase))*.5


def moon_key(hour, day):
    direction, fraction = moon_at(hour, day)
    return direction, 2.*fraction*min(1., max(0., direction[1]/.12))


@lru_cache(maxsize=16)
def daylight_elevation(elevation):
    """Sample daylight colours half an hour closer to noon, easing out at the ridge and high sun."""
    deg = math.degrees(elevation)
    if deg <= 3. or deg >= 65.:
        return elevation
    blend = min(1., (deg-3.)/11., (65.-deg)/14.)
    offset = math.radians(7.5) * blend*blend*(3.-2.*blend)
    # Invert the fixed solar path so both halves of the day share the same shift.
    a = math.sin(LAT)*math.sin(DECL)
    b = math.cos(LAT)*math.cos(DECL)
    angle = math.acos((math.sin(elevation)-a)/b)
    return math.asin(a + b*math.cos(angle-offset))


def color_elevation(elevation):
    """Apply the existing golden-hour grade to the shorter colour transition."""
    elevation = daylight_elevation(elevation)
    if not renderer_v2.ENABLED:
        return elevation
    deg = math.degrees(elevation)
    rise = min(1., max(0., (deg-6.)/18.))
    fall = min(1., max(0., (49.-deg)/14.))
    delay = 8.5 * rise*rise*(3.-2.*rise) * fall*fall*(3.-2.*fall)
    return elevation - math.radians(delay)


def sun_color(hour, cloud=0.0):
    """Physically motivated sun RGB (0..1) from solar elevation: deep orange-red at sunset/sunrise to crisp white at noon."""
    _, e = sun_at(hour)
    deg = math.degrees(color_elevation(e))
    # Control points in degrees of elevation: horizon -> golden hour -> afternoon/morning -> high noon
    stops = (
        (-2.0, (1.00, 0.34, 0.12)),
        (3.5,  (1.00, 0.48, 0.18)),
        (10.0, (1.00, 0.68, 0.34)),
        (20.0, (1.00, 0.85, 0.64)),
        (36.0, (1.00, 0.96, 0.88)),
        (58.0, (1.00, 0.99, 0.96)),
    )
    if deg <= stops[0][0]:
        r, g, b = stops[0][1]
    elif deg >= stops[-1][0]:
        r, g, b = stops[-1][1]
    else:
        r, g, b = stops[-1][1]
        for (d0, c0), (d1, c1) in zip(stops, stops[1:]):
            if d0 <= deg <= d1:
                t = (deg - d0) / max(1e-5, d1 - d0)
                t = t * t * (3.0 - 2.0 * t)
                r = c0[0] + (c1[0] - c0[0]) * t
                g = c0[1] + (c1[1] - c0[1]) * t
                b = c0[2] + (c1[2] - c0[2]) * t
                break
    if renderer_v2.ENABLED:
        # Keep the solar position astronomical. Extend and saturate the warm
        # light only while the sun is low.
        gold = min(1.,max(0.,(38.-deg)/24.))
        g = max(.22, g - .24*(r-g)*gold)
        b = max(.075, b - .32*(r-b)*gold)
    # Overcast clouds cool and desaturate direct sunlight toward neutral overcast sky.
    c = max(0.0, min(1.0, float(cloud))) * 0.62
    return (
        r + (0.93 - r) * c,
        g + (0.95 - g) * c,
        b + (0.98 - b) * c,
    )


def sky_palette(elevation):
    """Zenith, horizon and low-altitude haze for both halves of the solar day."""
    stops = ((-14., (.018,.027,.077), (.065,.087,.17), .08),
             (-8., (.074,.063,.20), (.32,.17,.48), .29),
             (-4., (.16,.13,.37), (.74,.28,.51), .48),
             (0., (.21,.23,.49), (1.,.43,.34), .60),
             (6., (.23,.37,.67), (1.,.66,.31), .46),
             (16., (.21,.46,.79), (.99,.81,.62), .23),
             (35., (.15,.45,.86), (.71,.83,.98), .09),
             (48., (.115,.415,.84), (.63,.80,1.), .065))
    # Stretch the twilight palette by 40% on either side of the horizon.
    d = math.degrees(color_elevation(elevation))/1.4
    for a,b in zip(stops,stops[1:]):
        if d <= b[0]:
            t = max(0.,(d-a[0])/(b[0]-a[0]))
            t = t*t*(3.-2.*t)
            weight = min(1., max(0., (d+14.)/6.), max(0., (35.-d)/19.))
            weight = weight*weight*(3.-2.*weight)
            def grade(x,y):
                rgb = tuple(u+(v-u)*t for u,v in zip(x,y))
                grey = sum(rgb)/3.
                return tuple(max(.012,c+.5*weight*(c-grey)) for c in rgb)
            return grade(a[1],b[1]), grade(a[2],b[2]), (a[3]+(b[3]-a[3])*t)*(1.+.4*weight)
    return stops[-1][1:]


def sky_fill(elevation, cover):
    """Exposure-compressed diffuse scale, before the city's separate dusk/night tint."""
    degrees = math.degrees(daylight_elevation(elevation))
    # Separate clear and fully diffuse skies. Cloud reduces direct light in update().
    stops = ((-90., .25, .23), (-6., .25, .23), (-.25, .31, .33),
             (6., .36, .51), (20., .40, .68), (55., .43, .76), (90., .43, .76))
    for (a, lo, gray), (b, hi, overcast) in zip(stops, stops[1:]):
        if degrees <= b:
            u = max(0., (degrees-a)/(b-a))
            u = u*u*(3.-2.*u)
            clear = lo + u*(hi-lo)
            return clear + min(1.,max(0.,cover))*(gray+u*(overcast-gray)-clear)
    return .43


def sun_city_tint(hour, dark=0.0, cloud=0.0):
    """Multiply-blend RGB tint (0..1) for the entire city matching sun color temperature and night transition."""
    sr, sg, sb = sun_color(hour, cloud)
    _, e = sun_at(hour)
    # Warm daylight wash scales with how low the sun is; at midday it stays neutral (1, 1, 1).
    low = max(0.0, min(1.0, (math.radians(26.0) - color_elevation(e)) / math.radians(24.0)))
    warm_k = low * 0.44 * max(0.0, 1.0 - dark * 0.9) * max(0.25, 1.0 - float(cloud) * 0.65)
    dr = 1.0 + (sr - 1.0) * warm_k
    dg = 1.0 + (sg - 1.0) * warm_k
    db = 1.0 + (sb - 1.0) * warm_k
    # Blend smoothly into the cool night ambient multiply tint as dark approaches 1.
    nr = 1.0 - dark * (175.0 / 255.0)
    ng = 1.0 - dark * (160.0 / 255.0)
    nb = 1.0 - dark * (100.0 / 255.0)
    d = max(0.0, min(1.0, float(dark)))
    return (
        dr * (1.0 - d) + nr * d,
        dg * (1.0 - d) + ng * d,
        db * (1.0 - d) + nb * d,
    )


def _strength(e):
    t = min(1.0, max(0.0, (e - math.radians(2.0)) / math.radians(8.0)))
    return 0.92 * t * t * (3.0 - 2.0 * t)


def strength_at(hour, dark=0.0):
    """Clear-sky directional strength. The V2 sun is independent of the street-light schedule."""
    e = sun_at(hour)[1]
    if renderer_v2.ENABLED:
        t = min(1., max(0., e / math.radians(8.)))
        return .92 * (1.-(1.-t*t*(3.-2.*t))**1.6)
    return _strength(e) * max(0.0, 1.0 - 2.0 * dark)


def moon_strength_at(dark, cloud=0.0):
    """Subtle moonlight directional shadow strength (0..0.24) at night, faded smoothly by dusk and cloud cover."""
    t = max(0.0, min(1.0, (float(dark) - 0.52) / 0.35))
    return .5 * FULL_MOON * t * t * (3.0 - 2.0 * t) * max(0.0, 1.0 - 0.85 * float(cloud))


def _look_at(eye, target):
    f = target - eye
    f /= np.linalg.norm(f)
    r = np.cross(f, (0.0, 1.0, 0.0))
    r /= np.linalg.norm(r)
    u = np.cross(r, f)
    V = np.eye(4)
    V[0, :3], V[1, :3], V[2, :3] = r, u, -f
    V[:3, 3] = -V[:3, :3] @ eye
    return V


def _ortho(l, r, b, t, n, f):
    P = np.eye(4)
    P[0, 0], P[1, 1], P[2, 2] = 2 / (r - l), 2 / (t - b), -2 / (f - n)
    P[0, 3], P[1, 3], P[2, 3] = -(r + l) / (r - l), -(t + b) / (t - b), -(f + n) / (f - n)
    return P


def _mat(M):
    return rl.Matrix(*[float(x) for x in M.ravel()])


class SunShadow:
    def __init__(self, world, streamer):
        self.world, self.st = world, streamer
        self.enabled = True
        self.ok = False
        self.center = None
        self.L = None
        self.loaded = -1
        self.job = None
        self.strength = 0.0
        self._sun_col = (1.0, 0.96, 0.88)
        self._bb_model = None
        self._bb_cap = 0
        try:
            if renderer_v2.ENABLED:
                from renderer_v2.shadows import Atlas, TILE
                self.atlas = Atlas()
                self.rt = rl.load_render_texture(2*TILE, 2*TILE)
                if not rl.is_render_texture_valid(self.rt):
                    raise RuntimeError("shadow atlas allocation failed")
            else:
                self.rt = rl.load_render_texture(SIZE, SIZE)
                self.rt2 = rl.load_render_texture(SIZE, SIZE)
                rl.set_texture_filter(self.rt2.texture, rl.TEXTURE_FILTER_POINT)
                rl.set_texture_wrap(self.rt2.texture, rl.TEXTURE_WRAP_CLAMP)
            rl.set_texture_filter(self.rt.texture, rl.TEXTURE_FILTER_POINT)
            rl.set_texture_wrap(self.rt.texture, rl.TEXTURE_WRAP_CLAMP)
            vs, fs = DEPTH_VS, DEPTH_FS
            if renderer_v2.ENABLED:
                from renderer_v2.shadows import ActorRanges
                index = "gl_InstanceID"
                if ActorRanges.supported():
                    vs = vs.replace("#version 330", "#version 330\n#extension GL_ARB_shader_draw_parameters : require")
                    index += " + gl_DrawIDARB"
                    self.atlas.packed = ActorRanges()
                vs = vs.replace("mat4 mvp;", "mat4 mvp[64];").replace("mvp *", f"mvp[{index}] *")
                fs = fs.replace("clamp(dz,", "clamp(gl_FragCoord.z,")
            sh = rl.load_shader_from_memory(vs, fs)
            if not sh.id or sh.id == rl.rl_get_shader_id_default():
                raise RuntimeError("depth shader did not compile")
            self.mat = rl.load_material_default()
            self.mat.shader = sh
            self.cam = rl.Camera3D(rl.Vector3(0, 10, 0), rl.Vector3(0, 0, 0), rl.Vector3(0, 1, 0), 30.0, rl.CAMERA_PERSPECTIVE)
            gl3d.SHADOW_TEX = self.rt.texture               # models made from now on bind it (gl3d.apply_*_detail)
            self.ok = True
        except Exception as e:  # noqa: BLE001 - no shadows rather than no game
            print(f"[gfx] sun shadows off: {e}")

    def _billboard_shadow_mesh(self, cx, cz, pad):
        """Pack nearby freestanding roadside/shelter billboard quads into one reusable shadow-only mesh."""
        boards = getattr(self.world, "billboards", None)
        if boards is None or not getattr(boards, "_grid", None):
            return None
        from billboards import CELL, _vertices
        x0, x1, z0, z1 = cx - pad, cx + pad, cz - pad, cz + pad
        broken = boards._broken
        tris = []
        for gx in range(math.floor(x0 / CELL), math.floor(x1 / CELL) + 1):
            for gz in range(math.floor(z0 / CELL), math.floor(z1 / CELL) + 1):
                for p in boards._grid.get((gx, gz), ()):
                    if p.mount not in ("road", "stop") or p in broken:
                        continue
                    if p.x < x0 or p.x > x1 or p.z < z0 or p.z > z1:
                        continue
                    cy = p.ground + p.base + p.height * 0.5
                    v0, v1, v2, v3 = _vertices(p.x, cy, p.z, p.nx, p.nz, p.width, p.height, 0.0, 1.0, 1.0, 0.0)
                    tris.extend((v0, v1, v2, v0, v2, v3))
        if not tris:
            return None
        arr = np.asarray(tris, dtype=np.float32)
        n = len(arr)
        if n > self._bb_cap or self._bb_model is None:
            if self._bb_model is not None:
                gl3d.free_model(self._bb_model)
            cap = max(512, n * 2)
            self._bb_cap = cap
            self._bb_pos = np.zeros((cap, 3), dtype=np.float32)
            self._bb_pos[:n] = arr
            mesh = rl.Mesh()
            mesh.vertexCount = cap
            mesh.triangleCount = cap // 3
            mesh.vertices = ffi.from_buffer("float[]", self._bb_pos)
            rl.upload_mesh(ffi.addressof(mesh), True)
            mesh.vertices = ffi.NULL
            self._bb_model = rl.load_model_from_mesh(mesh)
        else:
            self._bb_pos[:n] = arr
            rl.update_mesh_buffer(self._bb_model.meshes[0], 0, ffi.cast("void *", ffi.from_buffer(self._bb_pos)), n * 12, 0)
        mesh = self._bb_model.meshes[0]
        mesh.vertexCount = n
        mesh.triangleCount = n // 3
        return mesh

    def update(self, hour, cx, cz, dark=0.0, cloud=0.0, renderer=None, sim=None):
        """Call once per frame before drawing (outside any texture mode): moves the sun and redraws the map when needed."""
        gl3d._sun_state["moon"] = 0.
        L, e = sun_at(hour)
        sc = sun_color(hour, cloud)
        day = getattr(getattr(sim, "clock", None), "day", 0)
        k = strength_at(hour, dark) * max(0.0, 1.0 - 0.92 * float(cloud))     # overcast / rain fades out sharp sun shadows
        if 0. < e < .28:
            k *= min(1., max(0., ridge_clearance(L, e, 0.)/.034 + .5))
        if e < 0.:
            t = min(1., -e/math.radians(4.))
            L, gain = moon_key(hour, day)
            k, sc = gain*moon_strength_at(dark, cloud)*t*t*(3.-2.*t), MOON_COL
            gl3d._sun_state["moon"] = k/FULL_MOON
        if not (self.ok and self.enabled):
            # With no atlas, V2 still uses the key for its BRDF. V1 needs
            # zero shadow strength but can still light surfaces from moonFill.
            self.L, self.strength, self.center = L, k if renderer_v2.ENABLED else 0., None
            gl3d._sun_state["farRadius"] = 0.
            gl3d.set_sun(L, self.strength, np.eye(4), 1.0 / SIZE, 0.0, sc)
            return
        if renderer_v2.ENABLED:
            if getattr(renderer, "far_keys", None) is not None:
                cx, cz = renderer.far_keys
            self.atlas.update(self, renderer, L, k, sc, cx, cz, sim)
            return
        if k <= 0.005:
            col_moved = max(abs(a - b) for a, b in zip(sc, self._sun_col)) > 0.012
            self.job = None
            if self.strength > 0.0 or col_moved:
                self.strength = 0.0
                self.L = L
                self._sun_col = sc
                gl3d.set_sun(L, 0.0, getattr(self, "vp", np.eye(4)), 1.0 / SIZE, getattr(self, "bias", 0.0), sc)
            return
        col_moved = max(abs(a - b) for a, b in zip(sc, self._sun_col)) > 0.012
        redraw = (self.center is None or self.L is None or np.abs(L - self.L).max() > SUN_STEP
                  or math.hypot(cx - self.center[0], cz - self.center[1]) > RECENTER)
        if not redraw and self.st.mesh_loaded != self.loaded:              # new meshes: only those inside the map matter
            pad = HALF + 170.0
            near = self.st.loaded_near(self.loaded, self.center[0] - pad, self.center[1] - pad, self.center[0] + pad, self.center[1] + pad)
            if near is False:
                self.loaded = self.st.mesh_loaded
            else:
                redraw = True
        job = self.job
        if job is not None:                                # a map is being painted over several frames: it replaces the old one when finished
            if np.abs(L - job["L"]).max() > 4 * SUN_STEP or math.hypot(cx - job["c"][0], cz - job["c"][1]) > HALF * 0.6:
                self.job = job = None                      # the sun or the camera ran away from it: start again below
            else:
                self._step_job(k)
                return
        if not redraw:
            if abs(k - self.strength) > 0.01 or col_moved:   # the strength and colour temperature shift smoothly at dawn and dusk
                self.strength = k
                self._sun_col = sc
                gl3d.set_sun(self.L, k, self.vp, 1.0 / SIZE, self.bias, sc)
            return
        w = self.world
        gy = float(w.ground_y(cx, cz))
        pts = np.array([(cx + sx * HALF, gy + dy, cz + sz * HALF) for sx in (-1, 1) for sz in (-1, 1) for dy in (-30.0, 120.0)])
        V = _look_at(np.array([cx, gy, cz]) + L * 500.0, np.array([cx, gy, cz]))
        q = (V[:3, :3] @ pts.T).T + V[:3, 3]
        near, far = -q[:, 2].max() - 250.0, -q[:, 2].min() + 5.0         # 250 m more towards the sun: tall blocks outside the map still cast in
        P = _ortho(q[:, 0].min(), q[:, 0].max(), q[:, 1].min(), q[:, 1].max(), near, far)
        pad = HALF + 170.0
        todo = []
        for key, (models, _last) in list(self.st.meshes.items()):
            ch = w.chunks.get(key)
            bb = ch["bb"] if ch else None
            if bb is None or bb[2] < cx - pad or bb[0] > cx + pad or bb[3] < cz - pad or bb[1] > cz + pad:
                continue
            todo.extend(m.meshes[0] for mat, m in models.items() if mat not in SKIP_MATS)
        # Include runtime freestanding billboards and compound fences/booths in the sun shadow map.
        bb_mesh = self._billboard_shadow_mesh(cx, cz, pad)
        if bb_mesh is not None:
            todo.append(bb_mesh)
        cmp_art = getattr(renderer, "cmp_art", None) if renderer is not None else None
        if cmp_art is not None and getattr(cmp_art, "cells", None):
            for _ver, pieces in cmp_art.cells.values():
                for x0, y0, x1, y1, m in pieces:
                    if x1 >= cx - pad and x0 <= cx + pad and y1 >= cz - pad and y0 <= cz + pad:
                        todo.append(m.meshes[0])
        if self.center is None:                            # the first map: all at once, the screen has nothing to show before it
            self.L, self.center, self.loaded, self.strength = L, (cx, cz), self.st.mesh_loaded, k
            self.vp, self.bias = P @ V, BIAS_M / (far - near)
            self._sun_col = sc
            self._draw_depth(self.rt, _mat(V), _mat(P), todo, True)
            gl3d.set_sun(L, k, self.vp, 1.0 / SIZE, self.bias, sc)
            return
        self.job = {"L": L, "c": (cx, cz), "loaded": self.st.mesh_loaded, "V": _mat(V), "P": _mat(P), "todo": todo, "i": 0,
                    "vp": P @ V, "bias": BIAS_M / (far - near), "col": sc}
        self._step_job(k)

    def _step_job(self, k):
        """Paints the next share of the pending map into the spare target (JOB_FRAMES frames in all); copies it over the live map when done."""
        job = self.job
        todo, i = job["todo"], job["i"]
        j = min(len(todo), i + max(8, -(-len(todo) // JOB_FRAMES)))      # an even share per frame (issue time is tiny, the GPU work is what counts)
        self._draw_depth(self.rt2, job["V"], job["P"], todo[i:j], i == 0)
        job["i"] = j
        if j < len(todo):
            return
        self.job = None
        rl.begin_texture_mode(self.rt)                       # the models hold the live map's texture: copy the finished one into it
        rl.draw_texture_rec(self.rt2.texture, rl.Rectangle(0, 0, SIZE, -SIZE), rl.Vector2(0, 0), rl.WHITE)
        rl.end_texture_mode()
        self.L, self.center, self.loaded, self.strength = job["L"], job["c"], job["loaded"], k
        self.vp, self.bias = job["vp"], job["bias"]
        self._sun_col = job.get("col", self._sun_col)
        gl3d.set_sun(self.L, k, self.vp, 1.0 / SIZE, self.bias, self._sun_col)

    def _draw_depth(self, rt, view, proj, meshes, clear):
        ident = rl.matrix_identity()
        rl.begin_texture_mode(rt)
        if clear:
            rl.clear_background(rl.Color(255, 0, 0, 255))          # far plane = depth 1
        rl.begin_mode_3d(self.cam)
        try:
            rl.rl_set_matrix_projection(proj)
            rl.rl_set_matrix_modelview(view)
            rl.rl_disable_backface_culling()
            rl.rl_enable_depth_test()
            for m in meshes:
                rl.draw_mesh(m, self.mat, ident)
            rl.rl_draw_render_batch_active()
        finally:
            rl.end_mode_3d()
            rl.end_texture_mode()
