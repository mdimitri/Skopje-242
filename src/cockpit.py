"""Driver-seat presentation. The artwork is a foreground plate over the live world."""
import math
import os

import pyray as rl

import carmesh
import cockpit_arms
import cockpit_art
import font
import sunshadow
import vehicles

YUGO = vehicles.IDS.index("Zastava Yugo")
GOLF = vehicles.IDS.index("Golf Dvojka")
INTERIORS = {YUGO, GOLF} | cockpit_art.SHEETS.keys()
TOP, CHASE, INSIDE = range(3)
BASE_FOV = math.degrees(2.0 * math.atan(math.tan(math.radians(48.0) * 0.5) / 0.49))
LOOK_LIMIT = math.radians(12)
ASPECT = 1672 / 941
PIVOTS = (0.32, 0.64)
PIVOT_Y = 0.658
WIPE_START, WIPE_SWEEP = 0.11, 1.65
MIRROR_RANGE = 85.0
WARM = rl.Color(247, 211, 157, 255)
DIAL = rl.Color(18, 19, 19, 255)

# The plate's alpha masks glass effects against its pillars, roof and dashboard.
# The two swept arcs share their pivots, span and timing with the drawn blades.
GLASS_FS = """#version 330
in vec2 fragTexCoord;
in vec4 fragColor;
uniform sampler2D texture0;
uniform vec4 glass; // time, rain deposited on glass, wiper cycle, wear
uniform vec4 sun;   // position in plate UV, flare intensity, aspect-correct viewport center x
uniform float sill;
out vec4 finalColor;

float hash(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}
float wipe(vec2 p, float pivot) {
    vec2 d = vec2((p.x - pivot) * 1.777, sill - p.y) * (0.658 / sill);
    float r = length(d);
    float u = (atan(d.y, d.x) - 0.11) / 1.65;
    if (r < 0.21 || r > 0.487 || u < 0.0 || u > 1.0) return 1.0;
    float crossed = 0.36 * acos(1.0 - 2.0 * u) / 3.14159265;
    if (glass.z > 0.72 - crossed) crossed = 0.72 - crossed;
    float age = fract(glass.z - crossed);
    return mix(0.06, 1.0, smoothstep(0.03, 0.75, age));
}
float drops(vec2 p, float cols, float speed, float seed, float density) {
    // Non-uniform per-column speed, stick-slip slide, horizontal wobble, and varied drop radii break any grid feel.
    float cs = cos(seed * 0.37), sn = sin(seed * 0.37);
    vec2 q = mat2(cs, -sn, sn, cs) * p + vec2(seed * 1.73, seed * 2.91);
    q *= vec2(cols, cols * 0.74);
    float colId = floor(q.x);
    float colRand = hash(vec2(colId, seed * 19.3));
    float t = glass.x * speed * (0.45 + 1.15 * colRand) + colRand * 37.0;
    float slip = t + 0.32 * sin(t * 2.1 + colRand * 6.28) + 0.14 * sin(t * 4.7 + colId);
    q.y -= slip;
    q.x += 0.12 * sin(q.y * 1.7 + colRand * 11.0);
    vec2 cell = floor(q);
    float h = hash(cell + seed * 31.7);
    float h2 = hash(cell + vec2(17.3, 43.1) + seed * 13.0);
    float h3 = hash(cell + vec2(71.9, 11.7) + seed * 29.0);
    float h4 = hash(cell + vec2(5.1, 89.3) + seed * 7.0);
    vec2 center = vec2(0.16 + 0.68 * h2, 0.18 + 0.64 * h3);
    vec2 d = fract(q) - center;
    float rad = mix(0.065, 0.24, h4 * h4);
    float stretch = mix(0.68, 1.08, h2);
    float body = 1.0 - smoothstep(rad * 0.42, rad, length(d * vec2(1.0, stretch)));
    float trail = (1.0 - smoothstep(0.005, 0.042 * (0.5 + h4), abs(d.x))) *
                  smoothstep(-0.52, -0.18, d.y) * (1.0 - smoothstep(-0.12, 0.04, d.y)) *
                  step(0.32, h4) * smoothstep(0.0, 0.4, speed);
    float show = smoothstep(density, density * 0.72, h / max(0.001, glass.y));
    return show * (0.85 * body + 0.42 * trail);
}
float microDrops(vec2 p, float scale, float seed) {
    vec2 q = p * vec2(scale, scale * 0.88) + vec2(seed * 4.1, seed * 7.3);
    vec2 cell = floor(q);
    float h = hash(cell + seed * 53.0);
    float h2 = hash(cell + vec2(23.1, 61.7));
    float h3 = hash(cell + vec2(83.3, 19.9));
    vec2 d = fract(q) - vec2(0.18 + 0.64 * h2, 0.18 + 0.64 * h3);
    float rad = mix(0.08, 0.22, hash(cell + 91.7));
    float bead = 1.0 - smoothstep(rad * 0.4, rad, length(d));
    return step(h, min(0.95, glass.y * 1.35)) * bead;
}
void main() {
    vec2 p = fragTexCoord;
    vec4 plate = texture(texture0, p) * fragColor;
    if (plate.a >= 0.999) { finalColor = plate; return; }
    if (p.y > sill + 0.012 || p.x < 0.024 || p.x > 0.976) { finalColor = plate; return; }
    vec2 glassP = p * vec2(1.777, 1.0);
    float edge = smoothstep(0.22, 0.62, abs(p.x - 0.5))
               + 0.5 * smoothstep(0.4, 0.65, p.y);
    vec2 scratches = glassP * vec2(66.0, 45.0);
    vec2 cell = floor(scratches);
    vec2 f = fract(scratches) - 0.5;
    float a = hash(cell + 3.0) * 3.14159;
    vec2 d = vec2(dot(f, vec2(cos(a), sin(a))), dot(f, vec2(-sin(a), cos(a))));
    float fine = step(0.87, hash(cell)) * (1.0 - smoothstep(0.012, 0.047, abs(d.y)))
               * (1.0 - smoothstep(0.13, 0.48, abs(d.x)));
    float grit = step(0.96, hash(floor(p * vec2(414.0, 221.0))));
    float dirt = glass.w * (0.025 * edge + 0.083 * fine + 0.037 * grit);
    float wet = 0.0;
    if (glass.y > 0.003) {
        float d1 = drops(glassP, 23.0, 2.6, 0.0, 1.15);
        float d2 = drops(glassP, 41.0, 1.45, 0.11, 1.30);
        float d3 = drops(glassP, 68.0, 0.65, -0.09, 1.40);
        float d4 = microDrops(glassP, 108.0, 3.7) * 0.65 + microDrops(glassP, 156.0, 8.2) * 0.45;
        wet = glass.y * clamp(0.42 * d1 + 0.34 * d2 + 0.26 * d3 + 0.22 * d4 + 0.045, 0.0, 1.15);
        wet *= min(wipe(p, 0.32), wipe(p, 0.64));
    }
    vec2 src = sun.xy * vec2(1.777, 1.0);
    vec2 toward = vec2(sun.w, 0.45) - src;
    float glow = sun.z * (0.77 * exp(-length(glassP - src) * 20.0)
                         + 0.27 * exp(-length(glassP - src) * 6.0));
    float ghost = sun.z * (0.31 * (1.0 - smoothstep(0.013, 0.038, length(glassP - src - toward * 0.84)))
                          + 0.20 * (1.0 - smoothstep(0.009, 0.022, length(glassP - src - toward * 1.52)))
                          + 0.095 * (1.0 - smoothstep(0.044, 0.070, length(glassP - src - toward * 1.24))));
    float alpha = clamp(dirt + wet + glow + ghost, 0.0, 0.8);
    vec3 glassCol = (vec3(0.87, 0.84, 0.72) * dirt + vec3(0.69, 0.79, 0.86) * wet
                    + vec3(1.0, 0.70, 0.39) * glow + vec3(1.0, 0.52, 0.40) * ghost)
                    / max(0.001, dirt + wet + glow + ghost);
    float outA = plate.a + alpha * (1.0 - plate.a);
    finalColor = vec4((plate.rgb * plate.a + glassCol * alpha * (1.0 - plate.a)) / max(outA, 0.001), outA);
}
"""

MIRROR_FS = """#version 330
in vec2 fragTexCoord;
in vec4 fragColor;
uniform sampler2D texture0;
uniform sampler2D sideMask;
uniform vec4 mirrorBox;
uniform vec3 mirrorMode; // mirror feed or housing, side, horizontal flip
out vec4 finalColor;
void main() {
    vec2 uv = fragTexCoord;
    float clip = 1.0;
    if (mirrorMode.y != 0.0) {
        vec2 local = uv;
        if (mirrorMode.z != 0.0) local.x = 1.0 - local.x;
        if (mirrorMode.x == 0.0) local.y = 1.0 - local.y;
        vec2 opacity = texture(sideMask, mirrorBox.xy + local * mirrorBox.zw).rg;
        clip = mirrorMode.y < 0.0 ? opacity.r : opacity.g;
    }
    if (mirrorMode.x != 0.0) {
        finalColor = texture(texture0, uv) * fragColor;
        finalColor.a *= clip;
        return;
    }
    vec2 p = abs(fragTexCoord - 0.5);
    float corner = length(max((p - vec2(0.414, 0.326)) / vec2(0.086, 0.174), vec2(0.0)));
    float edge = 1.0 - smoothstep(0.91, 1.0, corner);
    finalColor = vec4(texture(texture0, fragTexCoord).rgb * fragColor.rgb, edge * clip);
}
"""


def next_view(view, has_interior):
    return (view + 1) % (3 if has_interior else 2)


_SEAT_H = {}


def seat_eye_height(kind):
    """Driver eye height above ground (m) matching the vehicle's 3D model seating position."""
    h = _SEAT_H.get(kind)
    if h is None:
        h = carmesh.driver_eye(vehicles.IDS[kind])
        if h is None:
            h = max(1.22, vehicles.DIMS[kind][4] * 0.84)
        _SEAT_H[kind] = h
    return h


def available_car(sim):
    cmp_ = getattr(sim, "compounds", None)
    if (cmp_ is not None and cmp_.bust is not None) or getattr(sim, "riding", None) is not None:
        return None
    car = sim.car if sim.mode == "car" else None
    return car if car is not None and car.kind in INTERIORS and car.alive else None


def _texture(tex, dest, tint=rl.WHITE, angle=0.0, pivot=None, flip=False, reverse=False):
    src = rl.Rectangle(0, 0, -tex.width if flip or reverse else tex.width,
                       -tex.height if flip else tex.height)
    rl.draw_texture_pro(tex, src, dest, pivot or rl.Vector2(0, 0), angle, tint)


def _camera(car, height, fore, right, yaw, pitch, roll, fov):
    ca, sa = math.cos(car.h), math.sin(car.h)
    fx, fz = math.cos(yaw), math.sin(yaw)
    down = math.cos(pitch)
    forward = (fx * down, math.sin(pitch), fz * down)
    x, y, z = car.x + fore * ca - right * sa, height + fore * math.sin(car.pitch), car.y + fore * sa + right * ca
    up = rl.Vector3(-fz * math.sin(roll), math.cos(roll), fx * math.sin(roll))
    return rl.Camera3D(rl.Vector3(x, y, z), rl.Vector3(x + forward[0], y + forward[1], z + forward[2]),
                       up, fov, rl.CAMERA_PERSPECTIVE)


class Cockpit:
    def __init__(self, root):
        self.root = os.path.join(root, "assets", "interiors")
        self.art_kind = None
        self.parts = {}
        self.window_mask = None
        self.wide = False
        self.sill = PIVOT_Y
        self.side_sign = 0
        self.turn_look = 0.0
        self.car = None
        self.yaw = self.aim = 0.0
        self.zoom = 1.0
        self.rpm = 800.0
        self.gear = 1
        self.rain = self.wiper = 0.0
        self.rear_at = self.left_at = -math.inf
        self.dash = None
        self.arms = cockpit_arms.CockpitArms()

    def select(self, car):
        if car is not self.car:
            self.car = car
            self.yaw = self.aim = 0.0
            self.turn_look = 0.0
            self.rpm, self.gear = 800.0, 1
            self.rain = self.wiper = 0.0
            self.rear_at = self.left_at = -math.inf
            self.side_sign = 0
            self.arms.reset()

    @staticmethod
    def fov_for_zoom(zoom=1.0):
        z = max(0.5, min(2.0, float(zoom)))
        return math.degrees(2.0 * math.atan(math.tan(math.radians(BASE_FOV) * 0.5) / z))

    def _max_yaw(self, aspect=ASPECT):
        tan_hfov_half = aspect * math.tan(math.radians(self.fov_for_zoom(self.zoom)) * 0.5)
        return min(LOOK_LIMIT, math.atan(2.0 * tan_hfov_half * 0.094))

    def look(self, dx, dt, recenter=False):
        lim = self._max_yaw()
        self.aim = 0.0 if recenter else max(-lim, min(lim, self.aim + dx))
        self.yaw += (self.aim - self.yaw) * -math.expm1(-18 * dt)
        self.yaw = max(-lim, min(lim, self.yaw))

    def camera(self, world, zoom=1.0, dt=0.0):
        self.zoom = max(0.5, min(2.0, float(zoom)))
        lim = self._max_yaw()
        self.aim = max(-lim, min(lim, self.aim))
        self.yaw = max(-lim, min(lim, self.yaw))
        car = self.car
        target = max(-0.09, min(0.09, car.w * 0.30))
        self.turn_look += (target - self.turn_look) * -math.expm1(-4.0 * dt)
        yaw = self.view_yaw
        ground = car.az if car.az is not None else world.ground_y(car.x, car.y)
        susp = car.susp
        heave, pitch, roll = (susp.z, susp.p, susp.r) if susp is not None else (0.0, 0.0, 0.0)
        # Keep the 3D view mostly fixated on the road while the interior overlay carries cabin motion.
        seat_h = seat_eye_height(car.kind)
        eye = ground + seat_h + heave * 0.25
        attitude = car.pitch + pitch * 0.38
        bank = car.roll + roll * 0.16
        right = -min(0.65, max(0.32, vehicles.HALF_W[car.kind] * 0.50))
        return _camera(car, eye, -0.24, right + yaw * 0.12, car.h + yaw,
                       attitude - 0.11, bank, self.fov_for_zoom(self.zoom))

    @property
    def view_yaw(self):
        return max(-LOOK_LIMIT, min(LOOK_LIMIT, self.yaw + self.turn_look))

    def _ensure_art(self):
        kind = self.car.kind if self.car is not None else YUGO
        if self.art_kind != kind:
            if self.dash is not None:
                rl.unload_texture(self.dash)
                rl.unload_texture(self.window_mask)
            for tex in self.parts.values():
                rl.unload_texture(tex)
            self.parts, self.sill = {}, PIVOT_Y
            self.wide = True
            if kind in cockpit_art.SHEETS:
                self.dash, self.parts, self.sill, self.window_mask = cockpit_art.load(kind)
            else:
                self.dash, self.sill, self.window_mask = cockpit_art.load_cabin(os.path.join(self.root, f"vehicle{kind}", "wide-cabin.png"))
            rl.set_texture_filter(self.dash, rl.TEXTURE_FILTER_BILINEAR)
            self.art_kind = kind

    def _load(self):
        self._ensure_art()
        shared = os.path.join(self.root, f"vehicle{YUGO}")
        self.wheel = rl.load_texture(os.path.join(shared, "steering-wheel.png"))
        self.mirror_housing = rl.load_texture(os.path.join(shared, "left-mirror.png"))
        self.glass = rl.load_shader_from_memory(rl.ffi.NULL, GLASS_FS)
        self.mirror_shader = rl.load_shader_from_memory(rl.ffi.NULL, MIRROR_FS)
        self.glass_loc = rl.get_shader_location(self.glass, "glass")
        self.sun_loc = rl.get_shader_location(self.glass, "sun")
        self.sill_loc = rl.get_shader_location(self.glass, "sill")
        self.mask_loc = rl.get_shader_location(self.mirror_shader, "sideMask")
        self.mirror_box_loc = rl.get_shader_location(self.mirror_shader, "mirrorBox")
        self.mirror_mode_loc = rl.get_shader_location(self.mirror_shader, "mirrorMode")
        self.mirror_box = rl.ffi.new("float[4]")
        self.mirror_mode = rl.ffi.new("float[3]")
        self.glass_info = rl.ffi.new("float[4]")
        self.sun_info = rl.ffi.new("float[4]")
        self.rear = rl.load_render_texture(416, 110)
        self.left = rl.load_render_texture(216, 112)
        for tex in (self.dash, self.wheel, self.mirror_housing, self.rear.texture, self.left.texture):
            rl.set_texture_filter(tex, rl.TEXTURE_FILTER_BILINEAR)

    def close(self):
        if self.dash is not None:
            for tex in (self.dash, self.window_mask, self.wheel, self.mirror_housing):
                rl.unload_texture(tex)
            for tex in self.parts.values():
                rl.unload_texture(tex)
            for target in (self.rear, self.left):
                rl.unload_render_texture(target)
            if getattr(self, "_dials_rt", None) is not None:
                rl.unload_render_texture(self._dials_rt)
                self._dials_rt = None
            rl.unload_shader(self.glass)
            rl.unload_shader(self.mirror_shader)
        self.arms.close()

    def arms_pass(self, sim, now, dt, height):
        if self.car is None:
            return
        self._ensure_dials_cache(height * 1.055 * (0.56 if self.wide else 1.0))
        self.arms.render_pass(sim.lik, self.car, now, dt, sim.clock.dark)

    def mirror_pass(self, renderer, sim, selfie, night, wx, now, frame_time):
        if self.dash is None:
            self._load()
        self._ensure_art()
        side = -1 if self.view_yaw < -0.060 else 1 if self.view_yaw > 0.060 else 0
        length, width, _, _, _ = vehicles.DIMS[self.car.kind]
        if side and (side != self.side_sign or
                     self.left_at < self.rear_at and frame_time >= self.left_at + 1 / 15):
            rt, fore, right, yaw, fov = self.left, length * 0.13, side * (width * 0.5 + 0.10), -side * 0.35, 38.0
            self.side_sign = side
            self.left_at = frame_time
        elif frame_time >= self.rear_at + 1 / 15:
            rt, fore, right, yaw, fov = self.rear, -length * 0.39, 0.0, 0.0, 24.0
            self.rear_at = frame_time
        else:
            return
        car = self.car
        ground = car.az if car.az is not None else sim.w.ground_y(car.x, car.y)
        rect = (car.x - MIRROR_RANGE, car.y - MIRROR_RANGE, car.x + MIRROR_RANGE, car.y + MIRROR_RANGE)
        far, keys = renderer.view_far, renderer.far_keys
        renderer.view_far, renderer.far_keys = 0.0, None
        seat_h = seat_eye_height(car.kind)
        cam = _camera(car, ground + (seat_h - 0.03 if not right else seat_h - 0.16), fore, right, car.h + math.pi + yaw,
                      -car.pitch - 0.04, -car.roll, fov)
        w, h = rt.texture.width, rt.texture.height
        rl.begin_texture_mode(rt)
        try:
            rl.clear_background(rl.BLACK)
            selfie.sky(cam, sim.clock.dark, sim.clock.hour, now, w, h, wx.cloud, wx.rain)
            renderer.draw(cam, 0.0, rect, 26.0, sim, None, now, True, 0.12, True, hidden_car=car, aspect=w / h, mirror=True)
            if sim.clock.dark > 0.25:
                night.vis.clear()
                night.draw(cam, rect, 26.0, sim, sim.clock.dark, now, w, h, True, renderer.frustum)
        finally:
            rl.end_texture_mode()
            night.vis.clear()
            renderer.view_far, renderer.far_keys = far, keys

    def _plate(self, sw, sh):
        aspect = sw / max(1.0, sh)
        tan_hfov_half = aspect * math.tan(math.radians(self.fov_for_zoom(self.zoom)) * 0.5)
        pan = math.tan(self.view_yaw) / (2.0 * tan_hfov_half)
        reveal = max(0.0, -self.view_yaw) * 0.56
        return rl.Rectangle(sw * (-0.035 - pan + reveal), -0.018 * sh, sw * 1.07, sh * 1.055)

    def _motion(self, sw, sh):
        """Interior plate (dx, dy, rot_deg, zoom) from suspension: tilts, shifts and zooms slightly while eyes stay on the road."""
        susp = self.car.susp if self.car is not None else None
        if susp is None:
            return 0.0, 0.0, 0.0, 1.035
        rot_deg = max(-2.2, min(2.2, math.degrees(susp.r * 0.45)))
        dx = max(-0.018, min(0.018, -susp.r * 0.16)) * sw
        dy = max(-0.014, min(0.014, -susp.p * 0.14 - susp.z * 0.09)) * sh
        zoom = 1.035 * (1.0 + max(-0.018, min(0.028, -susp.p * 0.28)))
        return dx, dy, rot_deg, zoom

    def _cam2d(self, sw, sh):
        dx, dy, rot_deg, zoom = self._motion(sw, sh)
        return rl.Camera2D(rl.Vector2(sw * 0.5 + dx, sh * 0.5 + dy),
                           rl.Vector2(sw * 0.5, sh * 0.5), rot_deg, zoom * max(1.0, self.zoom))

    @staticmethod
    def _box(plate, x, y, w, h):
        return rl.Rectangle(plate.x + x * plate.width, plate.y + y * plate.height, w * plate.width, h * plate.height)

    def _gps_screen(self, plate):
        if self.wide:
            if vehicles.ENGINE_SOUND[self.art_kind] == "engine_ev":
                return self._box(plate, 0.462, self.sill + 0.078, 0.069, 0.198)
            return self._box(plate, 0.665, self.sill + 0.035, 0.113, 0.108)
        return self._box(plate, 0.72925 - 0.062475, 0.70575 - 0.062475, 0.12495, 0.12495)

    def _controls_plate(self, plate):
        if not self.wide:
            return plate
        scale = 0.56
        return self._box(plate, 0.334 - 0.311 * scale, self.sill + 0.154 - 0.949 * scale, scale, scale)

    def gps(self, sw, sh):
        box = self._gps_screen(self._plate(sw, sh))
        dx, dy, rot_deg, zoom = self._motion(sw, sh)
        zoom *= max(1.0, self.zoom)
        cx, cy = box.x + box.width * 0.5 - sw * 0.5, box.y + box.height * 0.5 - sh * 0.5
        a = math.radians(rot_deg)
        ca, sa = math.cos(a), math.sin(a)
        nx = sw * 0.5 + dx + (cx * ca - cy * sa) * zoom
        ny = sh * 0.5 + dy + (cx * sa + cy * ca) * zoom
        w, h = box.width * zoom, box.height * zoom
        return rl.Rectangle(nx - w * 0.5, ny - h * 0.5, w, h)

    def sun(self, cam, world, hour, wx, sw, sh):
        direction, elevation = sunshadow.sun_at(hour)
        if elevation <= 0 or wx.cloud > 0.84:
            return None
        dx, dz = direction[0], direction[2]
        dy = math.tan(elevation) * math.hypot(dx, dz)
        pos, target = cam.position, cam.target
        if dx * (target.x - pos.x) + dy * (target.y - pos.y) + dz * (target.z - pos.z) <= 0:
            return None
        point = rl.get_world_to_screen_ex(rl.Vector3(pos.x + dx * 1000, pos.y + dy * 1000, pos.z + dz * 1000), cam, sw, sh)
        if not (0 <= point.x < sw and 0 <= point.y < sh):
            return None
        for distance in (1, 3, 5, 8, 12, 17, 24, 34, 48, 68, 96, 136, 192, 272, 384, 544, 768):
            x, z, y = pos.x + dx * distance, pos.z + dz * distance, pos.y + dy * distance
            if world.plat_wall(x, z, y - 0.7) or world.th(x, z) > y:
                return None
            deck = world.deck_h(x, z)
            if deck is not None and y <= deck and pos.y < deck:
                return None
        glow = min(1.0, elevation * 48) * math.exp(-elevation * 3.8) * (1.0 - wx.cloud) ** 2
        return point, glow

    def draw(self, sw, sh, clock, wx, now, dt, sun, covered, handbrake, wear):
        plate = self._plate(sw, sh)
        cam2d = self._cam2d(sw, sh)
        rain = 0.0 if covered else wx.rain
        self.rain += (rain - self.rain) * -math.expm1(-1.7 * dt)
        cycle = 0.25 + 0.90 * rain
        self.wiper = (self.wiper + cycle * dt) % 1.0 if rain > 0.05 or 0 < self.wiper < 0.72 else 0.0
        pos = min(self.wiper / 0.36, (0.72 - self.wiper) / 0.36)
        angle = WIPE_START + WIPE_SWEEP * (1.0 - math.cos(math.pi * max(0.0, pos))) * 0.5
        sx, sy, strength = -1.0, -1.0, 0.0
        if sun is not None and not covered:
            point, strength = sun
            wp = rl.get_screen_to_world_2d(point, cam2d)
            sx, sy = (wp.x - plate.x) / plate.width, (wp.y - plate.y) / plate.height
            if not (0.08 + 0.105 * sy < sx < 0.93 - 0.105 * sy and 0.045 < sy < self.sill):
                strength = 0.0
        tint = rl.Color(int(255 - clock.dark * 113), int(255 - clock.dark * 101), int(255 - clock.dark * 71), 255)
        self.glass_info[0:4] = (now % 4096, self.rain, self.wiper, 0.25 + wear)
        self.sun_info[0:4] = (sx, sy, strength, (sw / 2 - plate.x) / plate.width * ASPECT)
        rl.set_shader_value(self.glass, self.glass_loc, self.glass_info, rl.SHADER_UNIFORM_VEC4)
        rl.set_shader_value(self.glass, self.sun_loc, self.sun_info, rl.SHADER_UNIFORM_VEC4)
        rl.set_shader_value(self.glass, self.sill_loc, rl.ffi.new("float *", self.sill), rl.SHADER_UNIFORM_FLOAT)
        controls = self._controls_plate(plate)
        self._ensure_dials_cache(controls.height)
        rl.begin_mode_2d(cam2d)
        try:
            self._side_mirror(plate, tint)
            # Blades have a rubber edge and a lighter stamped arm.
            for x in PIVOTS:
                pivot = self._box(plate, x, self.sill, 0, 0)
                scale = self.sill / PIVOT_Y
                vx = math.cos(angle) * plate.width / ASPECT * scale
                vy = -math.sin(angle) * plate.height * scale
                start = rl.Vector2(pivot.x, pivot.y)
                joint = rl.Vector2(pivot.x + vx * 0.34, pivot.y + vy * 0.34)
                a = rl.Vector2(pivot.x + vx * 0.21, pivot.y + vy * 0.21)
                b = rl.Vector2(pivot.x + vx * 0.487, pivot.y + vy * 0.487)
                rl.draw_line_ex(start, joint, plate.height * 0.0040, DIAL)
                rl.draw_line_ex(start, joint, plate.height * 0.0018, rl.Color(52, 55, 55, 255))
                rl.draw_line_ex(a, b, plate.height * 0.0058, rl.Color(9, 12, 13, 255))
            rl.begin_shader_mode(self.glass)
            _texture(self.dash, plate, tint)
            rl.end_shader_mode()
            if plate.x > 0:
                rl.draw_rectangle_rec(rl.Rectangle(-sw * 0.08, -sh * 0.08,
                                                     plate.x + sw * 0.08, sh * 0.114), DIAL)
                rl.draw_rectangle_rec(rl.Rectangle(-sw * 0.08, sh * 0.65,
                                                     plate.x + sw * 0.08, sh * 0.49), DIAL)
            gps = self._gps_screen(plate)
            pad = plate.height * 0.012
            bezel = rl.Rectangle(gps.x - pad, gps.y - pad, gps.width + 2 * pad, gps.height + 2 * pad)
            if self.parts:
                _texture(self.parts["gps"], bezel, tint)
            else:
                rl.draw_rectangle_rounded(bezel, 0.20, 10, DIAL)
            self._mirrors(plate, tint)
            if vehicles.ENGINE_SOUND[self.car.kind] == "engine_ev" and self.parts:
                self._digital_cluster(plate, clock, handbrake, now)
            else:
                self._cluster(controls, clock, now, handbrake)
            self._steering(controls, tint)
            self.arms.draw_overlay(controls, now, clock.dark)
        finally:
            rl.end_mode_2d()

    def _mirrors(self, plate, tint):
        box = self._box
        if self.parts:
            _texture(self.parts["rear"], box(plate, 0.442, 0.103, 0.175, 0.111), tint)
            rear = box(plate, 0.453, 0.152, 0.153, 0.051)
        else:
            rear = box(plate, 0.489, 0.087, 0.203, 0.094)
            stalk = box(plate, 0.580, 0.023, 0.018, 0.083)
            rl.draw_rectangle_rec(stalk, DIAL)
            bezel = rl.Rectangle(rear.x - rear.height * 0.09, rear.y - rear.height * 0.11,
                                 rear.width + rear.height * 0.18, rear.height * 1.22)
            rl.draw_rectangle_rounded(bezel, 0.38, 12, rl.Color(20, 22, 23, 255))
        rl.begin_shader_mode(self.mirror_shader)
        self._mirror_mode(0.0, 0, False)
        _texture(self.rear.texture, rear, rl.Color(208, 221, 221, 255), flip=True)
        rl.end_shader_mode()

    def _mirror_mode(self, housing, side, reverse, box=(0.0, 0.0, 1.0, 1.0)):
        rl.rl_draw_render_batch_active()
        self.mirror_mode[0:3] = (housing, side, float(reverse))
        self.mirror_box[0:4] = box
        rl.set_shader_value(self.mirror_shader, self.mirror_mode_loc, self.mirror_mode, rl.SHADER_UNIFORM_VEC3)
        rl.set_shader_value(self.mirror_shader, self.mirror_box_loc, self.mirror_box, rl.SHADER_UNIFORM_VEC4)
        if side:
            rl.set_shader_value_texture(self.mirror_shader, self.mask_loc, self.window_mask)

    def _side_mirror(self, plate, tint):
        side = self.side_sign
        if not side or side * self.view_yaw <= 0.060 or self.left_at == -math.inf:
            return
        if self.wide:
            width = 0.128
            x = 0.048 if side < 0 else 0.952 - width
            y = self.sill - 0.073
            housing = self.parts.get("left", self.mirror_housing)
            mask_x = x + (0.009 if side < 0 else 0.029)
            height = min(0.165, max(0.115, width * plate.width / plate.height * housing.height / housing.width))
        else:
            x, y, width, height, mask_x = -0.045, 0.512, 0.107, 0.105, -0.041
            housing = self.mirror_housing
        # Draw from the outside. The opaque door and pillar in the cabin plate
        # occlude both the housing and its live reflection at the actual glass edge.
        rl.begin_shader_mode(self.mirror_shader)
        self._mirror_mode(1.0, side, side > 0, (x, y, width, height))
        _texture(housing, self._box(plate, x, y, width, height), tint, reverse=side > 0)
        lens = (mask_x, y + height * 0.13, width * 0.69, height * 0.65)
        self._mirror_mode(0.0, side, True, lens)
        _texture(self.left.texture, self._box(plate, *lens), rl.Color(208, 221, 221, 255), flip=True)
        rl.end_shader_mode()

    def _digital_cluster(self, plate, clock, handbrake, now):
        car = self.car
        forward = car.vx * math.cos(car.h) + car.vy * math.sin(car.h)
        gear = "R" if forward < -0.4 else "D"
        box = self._box(plate, 0.267, self.sill + 0.019, 0.124, 0.088)
        rl.draw_rectangle_rounded(box, 0.22, 10, DIAL)
        size = max(10, int(box.height * 0.38))
        font.draw_text(f"{car.speed * 3.6:.0f}   {gear}", int(box.x + size * 0.35), int(box.y + box.height * 0.12), size, rl.WHITE, True)
        blink = int(now * 3.2) % 2 == 0
        lights = " ".join(label for label, on in (
            ("<", car.indicator < 0 and blink), (">", car.indicator > 0 and blink),
            ("L", vehicles.headlights(car, clock.dark)), ("P", handbrake or car.braking), ("H", car.honk_t > 0.88)
        ) if on)
        font.draw_text(f"{car.fuel:.0%}  {lights}", int(box.x + size * 0.35), int(box.y + box.height * 0.56),
                       max(7, int(size * 0.66)), rl.Color(130, 220, 247, 255), True)

    def _ensure_dials_cache(self, h):
        speed_limit = self._speed_limit()
        key = int(round(h)), speed_limit
        if getattr(self, "_dials_key", None) == key and getattr(self, "_dials_rt", None) is not None:
            return self._dials_rt
        if getattr(self, "_dials_rt", None) is not None:
            rl.unload_render_texture(self._dials_rt)
        r = h * 0.074
        pad = int(math.ceil(r * 1.15))
        cell = pad * 2
        rt = rl.load_render_texture(cell * 2, cell)
        rl.set_texture_filter(rt.texture, rl.TEXTURE_FILTER_BILINEAR)
        font_size = max(6, int(h * 0.014))
        fs = max(6, int(font_size * 0.85))
        rl.begin_texture_mode(rt)
        try:
            rl.clear_background(rl.BLANK)
            step = 40 if speed_limit > 200 else 20
            for idx, (limit, increment, label) in enumerate(((speed_limit, step, "km/h"), (6000, 1000, "rpm ×1000"))):
                x, y = pad + idx * cell, pad
                rl.draw_circle_v(rl.Vector2(x, y), r * 1.05, rl.Color(53, 51, 47, 255))
                rl.draw_circle_v(rl.Vector2(x, y), r, DIAL)
                for i in range(0, limit + 1, increment // 4):
                    a = math.radians(145 + 250 * i / limit)
                    dx, dy = math.cos(a), math.sin(a)
                    major = i % increment == 0
                    start = r * (0.72 if major else 0.84)
                    col = rl.Color(230, 82, 60, 255) if idx == 1 and i >= 5000 else WARM
                    rl.draw_line_ex(rl.Vector2(x + dx * start, y + dy * start), rl.Vector2(x + dx * r * 0.94, y + dy * r * 0.94),
                                    max(0.7, h * (0.002 if major else 0.001)), col)
                    if major:
                        s = str(i if idx == 0 else i // 1000)
                        font.draw_text(s, int(x + dx * r * 0.56 - font.measure_text(s, font_size) / 2),
                                       int(y + dy * r * 0.56 - font_size / 2), font_size, col)
                font.draw_text(label, int(x - font.measure_text(label, fs) / 2), int(y + r * 0.36), fs, WARM)
        finally:
            rl.end_texture_mode()
        self._dials_rt = rt
        self._dials_key = key
        self._dials_pad = pad
        return rt

    def _speed_limit(self):
        return max(120, 40 * math.ceil(vehicles.PERF[self.car.kind][0] * 3.6 / 40))

    def _cluster(self, plate, clock, now, handbrake):
        car = self.car
        h = plate.height
        box = self._box
        font_size = max(6, int(h * 0.014))
        rt = self._ensure_dials_cache(h)
        pad = self._dials_pad
        cell = pad * 2
        r = h * 0.074
        for idx, (u, value, limit) in enumerate(((0.253, car.speed * 3.6, self._speed_limit()), (0.363, self.rpm, 6000))):
            p = box(plate, u, 0.811, 0, 0)
            x, y = p.x, p.y
            src = rl.Rectangle(idx * cell, 0, cell, -cell)
            rl.draw_texture_pro(rt.texture, src, rl.Rectangle(x - pad, y - pad, cell, cell), rl.Vector2(0, 0), 0.0, rl.WHITE)
            a = math.radians(145 + 250 * min(1.0, max(0.0, value / limit)))
            rl.draw_line_ex(rl.Vector2(x, y), rl.Vector2(x + math.cos(a) * r * 0.87, y + math.sin(a) * r * 0.87),
                            max(1.0, h * 0.003), rl.Color(250, 91, 48, 255))
            rl.draw_circle_v(rl.Vector2(x, y), max(1.4, h * 0.006), rl.Color(93, 70, 53, 255))
        forward = car.vx * math.cos(car.h) + car.vy * math.sin(car.h)
        gear = "R" if forward < -0.4 else str(self.gear)
        p = box(plate, 0.309, 0.752, 0, 0)
        size = max(9, int(h * 0.022))
        font.draw_text(gear, int(p.x - font.measure_text(gear, size) / 2), int(p.y), size, WARM, True)
        blink = int(now * 3.2) % 2 == 0
        states = (("<", car.indicator < 0 and blink, (131, 238, 120)),
                  (">", car.indicator > 0 and blink, (131, 238, 120)),
                  ("L", vehicles.headlights(car, clock.dark), (120, 209, 250)),
                  ("P", handbrake or car.braking, (253, 103, 70)),
                  ("H", car.honk_t > 0.88, (255, 215, 120)))
        for i, (label, active, rgb) in enumerate(states):
            p = box(plate, 0.305 + (i % 2) * 0.0105, 0.789 + (i // 2) * 0.022, 0, 0)
            font.draw_text(label, int(p.x - font.measure_text(label, font_size) / 2), int(p.y), font_size,
                           rl.Color(*rgb, 255) if active else rl.Color(104, 96, 85, 255), True)
        for i, (label, fraction) in enumerate((("F", car.fuel), ("+", car.health / 100.0))):
            p = box(plate, 0.417, 0.789 + 0.036 * i, 0.025, 0.009)
            font.draw_text(label, int(p.x), int(p.y - font_size * 0.48), font_size, WARM)
            bar = rl.Rectangle(p.x + font_size, p.y, p.width, p.height)
            rl.draw_rectangle_rec(bar, rl.Color(69, 62, 54, 255))
            bar.width *= max(0.0, min(1.0, fraction))
            rl.draw_rectangle_rec(bar, WARM if fraction > 0.2 else rl.Color(253, 103, 70, 255))

    def _steering(self, plate, tint):
        car = self.car
        p = self._box(plate, 0.311, 0.949, 0, 0)
        h = plate.height
        for side, tilt in ((-1, car.indicator * 0.035), (1, 0.018 if car.headlights is False else -0.012 if car.headlights else 0.0)):
            if self.parts:
                stalk = self.parts["turn" if side < 0 else "lights"]
                width = h * 0.31
                height = min(h * 0.078, width * stalk.height / stalk.width)
                pivot = rl.Vector2(width * (0.91 if side < 0 else 0.09), height * 0.5)
                _texture(stalk, rl.Rectangle(p.x + side * h * 0.07, p.y - h * 0.067, width, height),
                         tint, -side * (12 + tilt * 250), pivot)
                continue
            base = rl.Vector2(p.x + side * h * 0.052, p.y - h * 0.020)
            tip = rl.Vector2(p.x + side * h * 0.349, p.y + h * (-0.088 + tilt))
            rl.draw_line_ex(base, tip, h * 0.015, DIAL)
            knob = rl.Vector2(tip.x + side * h * 0.028, tip.y - h * 0.006)
            rl.draw_line_ex(tip, knob, h * 0.024, rl.Color(37, 39, 38, 255))
            rl.draw_line_ex(tip, knob, h * 0.006, rl.Color(139, 138, 126, 255))
        size = h * 0.65
        _texture(self.parts.get("wheel", self.wheel), rl.Rectangle(p.x, p.y, size, size), tint,
                 math.degrees(car.wheel) * 9.0, rl.Vector2(size / 2, size / 2))
