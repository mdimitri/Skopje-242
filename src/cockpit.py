"""Driver-seat presentation. The artwork is a foreground plate over the live world."""
import math
import os
import time

import pyray as rl

import carmesh
import cockpit_arms
import cockpit_art
import renderer_v2
import font
import sunshadow
import foothills
import vehicles

YUGO = vehicles.IDS.index("Zastava Yugo")
GOLF = vehicles.IDS.index("Golf Dvojka")
INTERIORS = {YUGO, GOLF} | cockpit_art.SHEETS.keys()
TOP, CHASE, INSIDE = range(3)
BASE_FOV = 68.0
LOOK_LIMIT = math.radians(20)
ASPECT = 1672 / 941
PIVOTS = (0.32, 0.64)
PIVOT_Y = 0.658
WIPE_START, WIPE_SWEEP = 0.11, 1.65
MIRROR_RANGE = 65.0
WARM = rl.Color(247, 211, 157, 255)
DIAL = rl.Color(18, 19, 19, 255)

# The plate's alpha masks glass effects against its pillars, roof and dashboard.
# The two swept arcs share their pivots, span and timing with the drawn blades.
GLASS_FS = """#version 330
in vec2 fragTexCoord;
in vec4 fragColor;
uniform sampler2D texture0;
uniform vec4 glass;  // time, rain deposited on glass, wiper cycle, wear
uniform vec4 sun;    // position in plate UV, flare intensity, aspect-correct viewport center x
uniform vec4 sunCol; // sun colour temperature RGB, w = low-sun sunset factor (0..1)
uniform float sill;
uniform float glassBot;   // lowest row of open glass (>= sill): drops and dirt reach it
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
float wiperArcWear(vec2 p, float pivot) {
    vec2 d = vec2((p.x - pivot) * 1.777, sill - p.y) * (0.658 / sill);
    float r = length(d);
    float u = (atan(d.y, d.x) - 0.11) / 1.65;
    if (r < 0.21 || r > 0.495 || u < 0.0 || u > 1.0) return 0.0;
    float band = smoothstep(0.21, 0.25, r) * (1.0 - smoothstep(0.465, 0.495, r));
    // Concentric fine rubber-blade arc tracks + slight grit buildup near outer arc tip.
    float ringId = floor(r * 240.0);
    float track = step(0.76, hash(vec2(ringId, pivot * 37.0))) * (1.0 - abs(fract(r * 240.0) - 0.5) * 2.0);
    float outerRim = smoothstep(0.44, 0.488, r) * (1.0 - smoothstep(0.488, 0.495, r)) * 0.45;
    return band * (0.35 * track + outerRim) * smoothstep(0.0, 0.08, u) * smoothstep(1.0, 0.92, u);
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
float patchNoise(vec2 p) {
    vec2 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y);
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
    return step(h, min(0.95, glass.y * 2.0)) * bead;
}
void main() {
    vec2 p = fragTexCoord;
    vec4 plate = texture(texture0, p) * fragColor;
    if (plate.a >= 0.999) { finalColor = plate; return; }
    if (p.y > glassBot + 0.012 || p.x < 0.024 || p.x > 0.976) { finalColor = plate; return; }
    vec2 glassP = p * vec2(1.777, 1.0);
    // High-quality windshield wear: edge dust, multi-scale hairline scratches, road-sand micro-pits, and wiper-arc tracks.
    float edge = smoothstep(0.20, 0.56, abs(p.x - 0.5)) * 0.85
               + 0.65 * smoothstep(max(0.15, glassBot - 0.16), glassBot, p.y)
               + 0.25 * smoothstep(0.16, 0.08, p.y);
    vec2 sc1 = glassP * vec2(74.0, 52.0);
    vec2 c1 = floor(sc1); vec2 f1 = fract(sc1) - 0.5;
    float a1 = hash(c1 + 3.0) * 3.14159;
    vec2 d1s = vec2(dot(f1, vec2(cos(a1), sin(a1))), dot(f1, vec2(-sin(a1), cos(a1))));
    float fine1 = step(0.84, hash(c1)) * (1.0 - smoothstep(0.010, 0.040, abs(d1s.y)))
                * (1.0 - smoothstep(0.12, 0.46, abs(d1s.x)));
    vec2 sc2 = glassP * vec2(138.0, 96.0) + vec2(11.7, 5.3);
    vec2 c2 = floor(sc2); vec2 f2 = fract(sc2) - 0.5;
    float a2 = hash(c2 + 17.0) * 3.14159;
    vec2 d2s = vec2(dot(f2, vec2(cos(a2), sin(a2))), dot(f2, vec2(-sin(a2), cos(a2))));
    float fine2 = step(0.88, hash(c2)) * (1.0 - smoothstep(0.012, 0.044, abs(d2s.y)))
                * (1.0 - smoothstep(0.10, 0.44, abs(d2s.x)));
    float fine = fine1 + 0.65 * fine2;
    vec2 pitGrid = glassP * vec2(260.0, 180.0);
    vec2 pitCell = floor(pitGrid);
    vec2 pitOff = fract(pitGrid) - vec2(0.2 + 0.6 * hash(pitCell + 7.1), 0.2 + 0.6 * hash(pitCell + 19.3));
    float pits = step(0.955, hash(pitCell + 41.0)) * (1.0 - smoothstep(0.06, 0.16, length(pitOff)));
    float arcWear = max(wiperArcWear(p, 0.32), wiperArcWear(p, 0.64));
    float dirt = glass.w * (0.036 * edge + 0.072 * fine + 0.055 * pits + 0.062 * arcWear);

    float wet = 0.0;
    if (glass.y > 0.003) {
        float d1 = drops(glassP, 23.0, 2.6, 0.0, 1.15);
        float d2 = drops(glassP, 41.0, 1.45, 0.11, 1.30);
        float d3 = drops(glassP, 68.0, 0.65, -0.09, 1.40);
        float d4 = microDrops(glassP, 108.0, 3.7) * 0.65 + microDrops(glassP, 156.0, 8.2) * 0.45;
        float rr = min(1.0, glass.y / 0.85);
        // uneven coverage: slowly drifting patches of heavier and lighter wetness (mean ~1, so the total stays at the target)
        float patch = 0.35 + 1.3 * (0.6 * patchNoise(glassP * 3.3 + vec2(0.0, glass.x * 0.05)) + 0.4 * patchNoise(glassP * 9.0 + vec2(7.0, -glass.x * 0.11)));
        wet = glass.y * (1.0 + 2.5 * rr * rr) * patch * clamp(0.42 * d1 + 0.34 * d2 + 0.26 * d3 + 0.33 * d4 + 0.045, 0.0, 1.15);   // heavier rain: up to 3.5x the glass wetness
        wet *= min(wipe(p, 0.32), wipe(p, 0.64));
    }

    // Sun-lit glass scatter: catches wiper arcs, hairline scratches, micro-pits, and dust inside the glass aperture.
    vec3 sCol = max(sunCol.rgb, vec3(0.05));
    float lowSun = sunCol.w;
    float sunsetBoost = mix(1.0, 2.0, lowSun);
    vec2 src = sun.xy * vec2(1.777, 1.0);
    float dist = length(glassP - src);
    float scatter = 0.0;
    if (sun.z > 0.002) {
        float wearCatch = 0.12 + 2.8 * (arcWear + pits * 1.4 + fine * 1.0 + edge * 0.28);
        scatter = sun.z * sunsetBoost * exp(-dist * 3.4) * wearCatch * (0.14 + 0.34 * glass.w);
    }

    float alpha = clamp(dirt + wet + scatter, 0.0, 0.82);
    vec3 glassCol = (vec3(0.86, 0.83, 0.74) * dirt
                    + vec3(0.69, 0.79, 0.86) * wet
                    + mix(sCol, vec3(1.0, 0.94, 0.82), 0.25) * scatter)
                    / max(0.001, dirt + wet + scatter);
    float outA = plate.a + alpha * (1.0 - plate.a);
    finalColor = vec4((plate.rgb * plate.a + glassCol * alpha * (1.0 - plate.a)) / max(outA, 0.001), outA);
}
"""

# Screen-space additive optical lens flare pass (drawn AFTER the cabin, wheel, and arms so blinding
# sun bloom, starburst rays, anamorphic streaks, and chromatic hexagonal ghosts pierce inside the car).
FLARE_FS = renderer_v2.shader("flare.frag") if renderer_v2.ENABLED else """#version 330
in vec2 fragTexCoord;
in vec4 fragColor;
uniform vec4 flareSun;  // xy = sun screen UV (0..1), z = intensity, w = screen aspect
uniform vec4 flareCol;  // rgb = sun colour temperature, w = low-sun sunset boost (0..1)
out vec4 finalColor;

float hexDist(vec2 p) {
    p = abs(p);
    return max(dot(p, normalize(vec2(1.0, 1.7320508))), p.x);
}
float hexGhost(vec2 p, vec2 center, float rad, float softness) {
    float d = hexDist(p - center);
    float body = 1.0 - smoothstep(rad * (1.0 - softness), rad, d);
    float rim = smoothstep(rad * 0.65, rad * 0.95, d) * (1.0 - smoothstep(rad * 0.95, rad * 1.05, d));
    return body * 0.55 + rim * 0.65;
}
void main() {
    float intensity = flareSun.z;
    if (intensity <= 0.002) { finalColor = vec4(0.0); return; }
    float asp = max(0.5, flareSun.w);
    vec2 uv = fragTexCoord;
    vec2 p = vec2((uv.x - 0.5) * asp, uv.y - 0.5);
    vec2 src = vec2((flareSun.x - 0.5) * asp, flareSun.y - 0.5);
    vec2 dp = p - src;
    float d = length(dp);
    float lowSun = flareCol.w;
    float boost = min(1.15, intensity) * mix(0.45, 0.75, lowSun);
    vec3 sCol = max(flareCol.rgb, vec3(0.05));
    vec3 whiteHot = vec3(1.0, 0.99, 0.95);

    // 1. Tight sun core + restrained optical bloom + subtle sunset veiling glare so the road stays visible
    float core = exp(-d * 60.0) * 1.10 + exp(-d * 24.0) * 0.38;
    float halo = 0.16 / (1.0 + d * d * 68.0);
    float veil = (0.035 + 0.045 * lowSun) / (1.0 + d * d * 12.0);

    // 2. Sharp 6-point + 12-point starburst diffraction spikes piercing across the cabin
    float ang = atan(dp.y, dp.x);
    float rays6 = pow(abs(cos(ang * 3.0 + 0.26)), 26.0) * exp(-d * 4.2) * 0.68;
    float rays12 = pow(abs(cos(ang * 6.0 - 0.15)), 40.0) * exp(-d * 7.5) * 0.42;

    // 3. Cinema anamorphic horizontal glare streaks (razor core + warm wide wash)
    float anamTight = exp(-abs(dp.y) * 82.0) * exp(-abs(dp.x) * 2.2) * (0.48 + 0.42 * lowSun);
    float anamWide  = exp(-abs(dp.y) * 19.0) * exp(-abs(dp.x) * 1.4) * (0.16 + 0.18 * lowSun);

    // 4. Chromatic hexagonal aperture ghosts & prismatic halo ring piercing over dashboard & arms
    vec2 axis = -src;
    vec3 ghosts = vec3(0.0);
    // Chromatic offsets along optical axis for authentic lens dispersion (R/G/B split)
    float g1r = hexGhost(p, src + axis * 0.54, 0.052, 0.35);
    float g1g = hexGhost(p, src + axis * 0.56, 0.054, 0.35);
    float g1b = hexGhost(p, src + axis * 0.58, 0.056, 0.35);
    ghosts += vec3(g1r, g1g, g1b) * mix(sCol, vec3(1.0, 0.78, 0.42), 0.35) * 0.24;

    float g2r = hexGhost(p, src + axis * 1.12, 0.032, 0.25);
    float g2g = hexGhost(p, src + axis * 1.15, 0.034, 0.25);
    float g2b = hexGhost(p, src + axis * 1.18, 0.036, 0.25);
    ghosts += vec3(g2r, g2g, g2b) * mix(sCol, vec3(0.45, 0.85, 1.0), 0.45) * 0.22;

    float g3r = hexGhost(p, src + axis * 1.58, 0.085, 0.42);
    float g3g = hexGhost(p, src + axis * 1.62, 0.088, 0.42);
    float g3b = hexGhost(p, src + axis * 1.66, 0.091, 0.42);
    ghosts += vec3(g3r, g3g, g3b) * mix(sCol, vec3(1.0, 0.52, 0.28), 0.40) * 0.17;

    float g4 = hexGhost(p, src + axis * 2.15, 0.044, 0.30);
    ghosts += sCol * g4 * 0.14;

    // Subtle chromatic rainbow halo ring around the optical axis
    float ringD = length(p - (src + axis * 0.86));
    float rr = exp(-pow((ringD - 0.118) * 52.0, 2.0));
    float rg = exp(-pow((ringD - 0.112) * 52.0, 2.0));
    float rb = exp(-pow((ringD - 0.106) * 52.0, 2.0));
    ghosts += vec3(rr, rg, rb) * mix(sCol, vec3(0.95, 0.85, 1.0), 0.35) * (0.14 + 0.10 * lowSun);

    vec3 col = whiteHot * (core + anamTight * 0.55)
             + sCol * (halo + veil + rays6 + rays12 + anamTight * 0.45 + anamWide)
             + ghosts;
    col = clamp(col * boost, 0.0, 1.0);
    float a = clamp(max(col.r, max(col.g, col.b)), 0.0, 0.88);
    finalColor = vec4(col, a);
}
"""

MIRROR_FS = """#version 330
in vec2 fragTexCoord;
in vec4 fragColor;
uniform sampler2D texture0;
uniform sampler2D sideMask;
uniform sampler2D glassMask;
uniform vec4 mirrorBox;
uniform vec4 glassBox;   // sprite UV (u0, v0, uw, vh) of the mirror glass; uw <= 0 uses rounded fallback
uniform vec4 mirrorMode; // x: housing(1)/feed(0), y: side(-1/0/+1), z: horiz flip, w: mirror glassMask X
out vec4 finalColor;
void main() {
    vec2 uv = fragTexCoord;
    vec2 local = uv;
    if (mirrorMode.z != 0.0) local.x = 1.0 - local.x;
    if (mirrorMode.x == 0.0) local.y = 1.0 - local.y;
    float clip = 1.0;
    if (mirrorMode.y != 0.0) {
        vec2 opacity = texture(sideMask, mirrorBox.xy + local * mirrorBox.zw).rg;
        clip = mirrorMode.y < 0.0 ? opacity.r : opacity.g;
    }
    if (mirrorMode.x != 0.0) {
        finalColor = texture(texture0, uv) * fragColor;
        finalColor.a *= clip;
        return;
    }
    float edge;
    if (glassBox.z > 0.0) {
        float lx = mirrorMode.w != 0.0 ? 1.0 - local.x : local.x;
        vec2 gUv = glassBox.xy + vec2(lx, local.y) * glassBox.zw;
        edge = texture(glassMask, gUv).r;
    } else {
        vec2 p = abs(local - 0.5);
        float corner = length(max((p - vec2(0.414, 0.326)) / vec2(0.086, 0.174), vec2(0.0)));
        edge = 1.0 - smoothstep(0.91, 1.0, corner);
    }
    finalColor = vec4(texture(texture0, uv).rgb * fragColor.rgb, edge * clip);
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
            h = max(1.32, vehicles.DIMS[kind][4] * 0.84)
        _SEAT_H[kind] = h
    return h


def available_car(sim):
    cmp_ = getattr(sim, "compounds", None)
    if (cmp_ is not None and cmp_.bust is not None) or getattr(sim, "riding", None) is not None:
        return None
    car = sim.car if sim.mode == "car" else None
    return car if car is not None and car.kind in INTERIORS and car.kind not in vehicles.BIKES and car.alive else None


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


def _sun_wall(world, pos, dx, dy, dz):
    """Intersect the view ray with building sides, including narrow walls
    between the terrain samples. Visit each 8 m platform cell along the ray."""
    x,z = math.floor(pos.x/8),math.floor(pos.z/8)
    sx,sz = (1 if dx>0 else -1),(1 if dz>0 else -1)
    tx = ((x+(dx>0))*8-pos.x)/dx if dx else math.inf
    tz = ((z+(dz>0))*8-pos.z)/dz if dz else math.inf
    seen = set()
    t = 0.
    while t<768.:
        for item in world.pg2.get((x,z),()):
            if item[0]!=1 or id(item[1]) in seen:
                continue
            ring,roof = item[1:3]
            seen.add(id(ring))
            if dy>=0 and roof<=pos.y+dy*t:
                continue
            if t==0. and roof>pos.y and world._in_ring(pos.x,pos.z,ring):
                return True
            ax,az = ring[-1]
            for bx,bz in ring:
                u,v = bx-ax,bz-az
                det = dx*v-dz*u
                if abs(det)>1.e-9:
                    rx,rz = ax-pos.x,az-pos.z
                    distance = (rx*v-rz*u)/det
                    if 0.<distance<768. and 0.<=(rx*dz-rz*dx)/det<=1. and pos.y+dy*distance<roof:
                        return True
                ax,az = bx,bz
        if tx<tz:
            x,t,tx = x+sx,tx,tx+8./abs(dx)
        elif dz:
            z,t,tz = z+sz,tz,tz+8./abs(dz)
        else:
            break
    return False


class Cockpit:
    def __init__(self, root):
        self.root = os.path.join(root, "assets", "interiors")
        self.art_kind = None
        self.parts = {}
        self.glass_masks = {}
        self.glass_boxes = {}
        self.window_mask = None
        self.sill = 0.42
        self.ws_top = 0.11
        self.cluster_u = 0.334
        self.cluster_v = 0.495
        self.side_wins = ((0.0, 0.12, 0.16, 0.42), (0.84, 0.12, 1.0, 0.42))
        self.dials = []
        self.screen_box = None
        self.info_screen = None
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
        self.mirror_mask = None
        self.mirror_glass_box = None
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

    def _plate_dims(self, sw=1672.0, sh=941.0):
        """Return (scale_w, scale_h, y_off) preserving the cabin's native aspect ratio while showing ~top 60%."""
        screen_aspect = sw / max(1.0, sh)
        dash_aspect = (self.dash.width / max(1, self.dash.height)) if self.dash is not None else ASPECT
        if self.car is not None and self.car.kind in vehicles.BIKES:
            scale_h = 1.18
            scale_w = max(1.15, min(2.4, scale_h * (dash_aspect / screen_aspect)))
            return scale_w, scale_h, -0.02
        scale_h = max(1.14, min(1.46, 0.565 / max(0.35, self.sill)))
        scale_w = max(1.14, scale_h * (dash_aspect / screen_aspect))
        return scale_w, scale_h, -0.042

    def _max_yaw(self, aspect=ASPECT):
        scale_w, _, _ = self._plate_dims(aspect * 1000.0, 1000.0)
        half_margin = max(0.08, (scale_w - 1.0) * 0.48)
        tan_hfov_half = aspect * math.tan(math.radians(self.fov_for_zoom(self.zoom)) * 0.5)
        return min(LOOK_LIMIT, math.atan(2.0 * tan_hfov_half * half_margin))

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
        fov = self.fov_for_zoom(self.zoom)
        # Place the horizon in the upper-middle of the windshield so the road stretches from
        # right past the hood to the horizon in the distance, matching the driver's head pose.
        _, scale_h, y_off = self._plate_dims()
        sill_screen = y_off + self.sill * scale_h
        horizon_y = max(0.28, min(0.40, sill_screen - 0.24))
        down_pitch = math.atan(((0.50 - horizon_y) / 0.50) * math.tan(math.radians(fov) * 0.5)) * 0.80
        return _camera(car, eye, -0.22, right + yaw * 0.12, car.h + yaw,
                       attitude - down_pitch, bank, fov)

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
            for tex in self.glass_masks.values():
                rl.unload_texture(tex)
            self.parts, self.glass_masks, self.glass_boxes = {}, {}, {}
            self.sill, self.ws_top = 0.42, 0.11
            self.glass_bottom = 0.42
            self.cluster_u, self.cluster_v = 0.334, 0.495
            self.side_wins = ((0.0, 0.12, 0.16, 0.42), (0.84, 0.12, 1.0, 0.42))
            if kind in cockpit_art.SHEETS:
                self.dash, self.parts, self.sill, self.window_mask, layout, self.glass_masks, self.glass_boxes = cockpit_art.load(kind)
            else:
                self.dash, self.sill, self.window_mask, layout = cockpit_art.load_cabin(
                    os.path.join(self.root, f"vehicle{kind}", "wide-cabin.png")
                )
            self.ws_top = layout["ws_top"]
            self.glass_bottom = layout.get("glass_bottom", self.sill)
            self.cluster_u = layout["cluster_u"]
            self.cluster_v = layout["cluster_v"]
            self.side_wins = layout["side_wins"]
            self.dials = self._assign_dial_roles(layout.get("dials", []))
            self.screen_box = layout.get("screen_box")
            self.info_screen = layout.get("info_screen")
            self._dials_key = None
            rl.set_texture_filter(self.dash, rl.TEXTURE_FILTER_BILINEAR)
            self.art_kind = kind

    @staticmethod
    def _assign_dial_roles(dials):
        """Map detected [(u, v, r), ...] circles to (role, u, v, r) gauge assignments."""
        if not dials:
            return []
        if len(dials) == 1:
            u, v, r = dials[0]
            return [("speed", u, v, r)]
        max_r = max(d[2] for d in dials)
        prim = [i for i, d in enumerate(dials) if d[2] >= max_r * 0.72]
        prim.sort(key=lambda i: (-dials[i][2], dials[i][0]))
        roles = [None] * len(dials)
        if len(prim) >= 2:
            a, b = sorted(prim[:2], key=lambda i: dials[i][0])
            roles[a] = "speed"
            roles[b] = "rpm"
        else:
            sp = prim[0]
            roles[sp] = "speed"
            rem = [i for i in range(len(dials)) if i != sp]
            # Pick the largest remaining dial for RPM (preferring right side on ties).
            rpm_i = max(rem, key=lambda i: (round(dials[i][2], 3), 1 if dials[i][0] > dials[sp][0] else 0))
            roles[rpm_i] = "rpm"
        aux_roles = ("fuel", "health", "volts", "boost")
        ai = 0
        for i in range(len(dials)):
            if roles[i] is None:
                roles[i] = aux_roles[ai % len(aux_roles)]
                ai += 1
        return [(roles[i], dials[i][0], dials[i][1], dials[i][2]) for i in range(len(dials))]

    def _load(self):
        self._ensure_art()
        shared = os.path.join(self.root, f"vehicle{YUGO}")
        self.wheel = rl.load_texture(os.path.join(shared, "steering-wheel.png"))
        self.mirror_housing, self.mirror_mask, self.mirror_glass_box = cockpit_art.load_mirror(
            os.path.join(shared, "left-mirror.png")
        )
        self.glass = rl.load_shader_from_memory(rl.ffi.NULL, GLASS_FS)
        self.flare_shader = rl.load_shader_from_memory(rl.ffi.NULL, FLARE_FS)
        self.mirror_shader = rl.load_shader_from_memory(rl.ffi.NULL, MIRROR_FS)
        self.glass_loc = rl.get_shader_location(self.glass, "glass")
        self.sun_loc = rl.get_shader_location(self.glass, "sun")
        self.sun_col_loc = rl.get_shader_location(self.glass, "sunCol")
        self.sill_loc = rl.get_shader_location(self.glass, "sill")
        self.flare_sun_loc = rl.get_shader_location(self.flare_shader, "flareSun")
        self.flare_col_loc = rl.get_shader_location(self.flare_shader, "flareCol")
        self.mask_loc = rl.get_shader_location(self.mirror_shader, "sideMask")
        self.glass_mask_loc = rl.get_shader_location(self.mirror_shader, "glassMask")
        self.mirror_box_loc = rl.get_shader_location(self.mirror_shader, "mirrorBox")
        self.glass_box_loc = rl.get_shader_location(self.mirror_shader, "glassBox")
        self.mirror_mode_loc = rl.get_shader_location(self.mirror_shader, "mirrorMode")
        self.mirror_box = rl.ffi.new("float[4]")
        self.glass_box = rl.ffi.new("float[4]")
        self.mirror_mode = rl.ffi.new("float[4]")
        self.glass_info = rl.ffi.new("float[4]")
        self.sun_info = rl.ffi.new("float[4]")
        self.sun_col_info = rl.ffi.new("float[4]")
        self.flare_sun_info = rl.ffi.new("float[4]")
        self.flare_col_info = rl.ffi.new("float[4]")
        img1 = rl.gen_image_color(2, 2, rl.WHITE)
        self._white_tex = rl.load_texture_from_image(img1)
        rl.unload_image(img1)
        self.rear = rl.load_render_texture(640, 170) if renderer_v2.ENABLED else rl.load_render_texture(416, 110)
        self.left = rl.load_render_texture(384, 256) if renderer_v2.ENABLED else rl.load_render_texture(216, 144)
        for tex in (self.dash, self.wheel, self.mirror_housing, self.mirror_mask, self.rear.texture, self.left.texture):
            rl.set_texture_filter(tex, rl.TEXTURE_FILTER_BILINEAR)

    def close(self):
        if self.dash is not None:
            for tex in (self.dash, self.window_mask, self.wheel, self.mirror_housing, self.mirror_mask):
                if tex is not None:
                    rl.unload_texture(tex)
            for tex in self.parts.values():
                rl.unload_texture(tex)
            for tex in self.glass_masks.values():
                rl.unload_texture(tex)
            for target in (self.rear, self.left):
                rl.unload_render_texture(target)
            if getattr(self, "_dials_rt", None) is not None:
                rl.unload_render_texture(self._dials_rt)
                self._dials_rt = None
            rl.unload_shader(self.glass)
            rl.unload_shader(self.flare_shader)
            rl.unload_shader(self.mirror_shader)
            if getattr(self, "_white_tex", None) is not None:
                rl.unload_texture(self._white_tex)
        self.arms.close()

    def arms_pass(self, sim, now, dt, height):
        if self.car is None:
            return
        if self.dash is None:
            self._load()
        else:
            self._ensure_art()
        _, scale_h, _ = self._plate_dims()
        self._ensure_dials_cache(height * scale_h)
        self.arms.render_pass(getattr(sim, "lik", 0), self.car, now, dt, sim.clock.dark)

    def mirror_pass(self, renderer, sim, selfie, night, wx, now, frame_time):
        if self.dash is None:
            self._load()
        self._ensure_art()
        side = -1 if self.view_yaw < -0.035 else 1 if self.view_yaw > 0.035 else 0
        interval = 1 / 20 if renderer_v2.ENABLED else 1 / 8
        length, width, _, _, _ = vehicles.DIMS[self.car.kind]
        if side and (side != self.side_sign or
                     self.left_at < self.rear_at and frame_time >= self.left_at + interval):
            rt, fore, right, yaw, fov = self.left, length * 0.13, side * (width * 0.5 + 0.10), -side * 0.35, 38.0
            self.side_sign = side
            self.left_at = frame_time
        elif frame_time >= self.rear_at + interval:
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
            selfie.sky(cam, sim.clock.dark, sim.clock.hour, now, w, h, wx.cloud, wx.rain, simple=True)
            renderer.draw(cam, 0.0, rect, 26.0, sim, None, now, True, 0.12, True, hidden_car=car, aspect=w / h, mirror=True)
            if sim.clock.dark > 0.25:
                night.draw(cam, rect, 26.0, sim, sim.clock.dark, now, w, h, True, renderer.frustum, mirror=True)
        finally:
            rl.end_texture_mode()
            renderer.view_far, renderer.far_keys = far, keys

    def _plate(self, sw, sh):
        scale_w, scale_h, y_off = self._plate_dims(sw, sh)
        aspect = sw / max(1.0, sh)
        tan_hfov_half = aspect * math.tan(math.radians(self.fov_for_zoom(self.zoom)) * 0.5)
        pan = math.tan(self.view_yaw) / (2.0 * tan_hfov_half)
        extra = max(0.0, scale_w - 1.0)
        bike = self.car is not None and self.car.kind in vehicles.BIKES
        # Keep the driver's instrument binnacle/wheel around screen_x=0.34 (center for bikes),
        # while allowing mouse-look to pan all the way to both side mirrors without exposing borders.
        if bike:
            neutral_x = -extra * 0.5
        else:
            neutral_x = 0.34 - self.cluster_u * scale_w
            neutral_x = max(-extra + 0.010, min(-0.010, neutral_x))
        # Leave room for suspension roll and lateral camera travel at full look.
        margin = 0.016 + 0.5 * (sh / sw) * math.sin(math.radians(2.0))
        min_x = -extra + margin
        max_x = -margin
        if self.view_yaw < 0.0:
            t = min(1.0, abs(self.view_yaw) / max(1e-4, self._max_yaw(aspect)))
            x = neutral_x + (max_x - neutral_x) * max(t, min(1.0, -pan / max(0.05, max_x - neutral_x)))
        elif self.view_yaw > 0.0:
            t = min(1.0, abs(self.view_yaw) / max(1e-4, self._max_yaw(aspect)))
            x = neutral_x + (min_x - neutral_x) * max(t, min(1.0, pan / max(0.05, neutral_x - min_x)))
        else:
            x = neutral_x
        x = max(min_x, min(max_x, x))
        return rl.Rectangle(sw * x, y_off * sh, sw * scale_w, sh * scale_h)

    def _motion(self, sw, sh):
        """Interior plate (dx, dy, rot_deg, zoom) from suspension: tilts, shifts and zooms slightly while eyes stay on the road."""
        susp = self.car.susp if self.car is not None else None
        if susp is None:
            return 0.0, 0.0, 0.0, 1.04
        rot_deg = max(-2.0, min(2.0, math.degrees(susp.r * 0.42)))
        dx = max(-0.016, min(0.016, -susp.r * 0.14)) * sw
        dy = max(-0.014, min(0.014, -susp.p * 0.14 - susp.z * 0.09)) * sh
        zoom = 1.04 * (1.0 + max(-0.014, min(0.024, -susp.p * 0.24)))
        return dx, dy, rot_deg, zoom

    def _cam2d(self, sw, sh):
        dx, dy, rot_deg, zoom = self._motion(sw, sh)
        return rl.Camera2D(rl.Vector2(sw * 0.5 + dx, sh * 0.5 + dy),
                           rl.Vector2(sw * 0.5, sh * 0.5), rot_deg, zoom * max(1.0, self.zoom))

    @staticmethod
    def _box(plate, x, y, w, h):
        return rl.Rectangle(plate.x + x * plate.width, plate.y + y * plate.height, w * plate.width, h * plate.height)

    def _gps_bezel(self, plate):
        """Outer GPS housing rectangle: uses the dash infotainment screen when large enough, else addon GPS."""
        if self.info_screen is not None:
            u0, v0, u1, v1 = self.info_screen
            return self._box(plate, u0, v0, max(0.01, u1 - u0), max(0.01, v1 - v0))
        if self.art_kind is not None and vehicles.ENGINE_SOUND[self.art_kind] == "engine_ev":
            return self._box(plate, 0.474, self.sill + 0.034, 0.078, 0.166)
        tex = self.parts.get("gps")
        plate_aspect = plate.width / max(1.0, plate.height)
        bh = 0.088 if (self.car is not None and self.car.kind in vehicles.BIKES) else 0.074
        if tex is not None and tex.height > 0:
            bw = min(0.115, max(0.045, bh * (tex.width / tex.height) / plate_aspect))
        else:
            bw = bh * 1.35 / plate_aspect
        # Center above the center console with the mounting foot resting on the dashboard sill.
        bx = 0.504 - bw * 0.5
        by = self.sill + 0.014 - bh
        return self._box(plate, bx, by, bw, bh)

    def _gps_screen(self, plate):
        bezel = self._gps_bezel(plate)
        if self.info_screen is not None:
            return bezel
        if self.art_kind is not None and vehicles.ENGINE_SOUND[self.art_kind] == "engine_ev":
            pad_x, pad_y = bezel.width * 0.06, bezel.height * 0.04
            return rl.Rectangle(bezel.x + pad_x, bezel.y + pad_y,
                                bezel.width - 2 * pad_x, bezel.height - 2 * pad_y)
        box = self.glass_boxes.get("gps")
        if box is not None:
            u0, v0, u1, v1 = box
            return rl.Rectangle(
                bezel.x + u0 * bezel.width,
                bezel.y + v0 * bezel.height,
                max(4.0, (u1 - u0) * bezel.width),
                max(4.0, (v1 - v0) * bezel.height),
            )
        pad = bezel.height * 0.08
        return rl.Rectangle(bezel.x + pad, bezel.y + pad, bezel.width - 2 * pad, bezel.height - 2 * pad)

    def _controls_plate(self, plate):
        """Aspect-correct (1672:941) controls frame anchored to the vehicle's detected instrument binnacle."""
        ctrl_h = plate.height * 0.54
        ctrl_w = ctrl_h * ASPECT
        cx = plate.x + self.cluster_u * plate.width
        cy = plate.y + self.cluster_v * plate.height
        # Dials center sits at (0.309, 0.811) in controls space; wheel hub at (0.311, 0.949).
        return rl.Rectangle(cx - 0.309 * ctrl_w, cy - 0.811 * ctrl_h, ctrl_w, ctrl_h)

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

    def sun(self, cam, world, hour, wx, sw, sh, occluded=False, walker=None, flight=False):
        now_t = time.perf_counter()
        prev_t = getattr(self, "_flare_t", None)
        dt = 1.0 / 60.0 if prev_t is None else max(0.0, min(0.15, now_t - prev_t))
        self._flare_t = now_t
        vis = getattr(self, "_flare_vis", 0.0)
        last = getattr(self, "_flare_last", None)

        direction, elevation = sunshadow.sun_at(hour)
        clearance = sunshadow.ridge_clearance(direction, elevation, cam.position.y)
        if clearance <= 0.:
            self._flare_vis = 0.
            self._flare_last = None
            return None
        sun_up = wx.cloud <= 0.86
        point = None
        target_vis = 0.0
        glow = 0.0
        sun_rgb = sunshadow.sun_color(hour, wx.cloud)
        low_k = 0.0

        if sun_up:
            dx, dz = direction[0], direction[2]
            dy = math.tan(max(-0.02, elevation)) * math.hypot(dx, dz)
            pos, target = cam.position, cam.target
            in_front = dx * (target.x - pos.x) + dy * (target.y - pos.y) + dz * (target.z - pos.z) > 0
            if in_front:
                point = rl.get_world_to_screen_ex(rl.Vector3(pos.x + dx * 1000, pos.y + dy * 1000, pos.z + dz * 1000), cam, sw, sh)
                on_screen = -sw * 0.15 <= point.x < sw * 1.15 and -sh * 0.15 <= point.y < sh * 1.15
                if on_screen and not occluded:
                    blocked = False
                    for distance in (1, 3, 6, 10, 15, 22, 31, 42, 56, 74, 96, 124, 160, 206, 265, 340, 440, 580, 768):
                        x, z, y = pos.x + dx * distance, pos.z + dz * distance, pos.y + dy * distance
                        if world.plat_wall(x, z, y - 0.7) or world.th(x, z) > y:
                            blocked = True
                            break
                        deck = world.deck_h(x, z)
                        if deck is not None and y <= deck and pos.y < deck:
                            blocked = True
                            break
                    if not blocked and foothills.blocks_sun(world, pos, dx, dy, dz, flight):
                        self._flare_vis = 0.
                        self._flare_last = None
                        return None
                    if not blocked and renderer_v2.ENABLED and hasattr(world,"pg2"):
                        blocked = _sun_wall(world,pos,dx,dy,dz)
                        if not blocked and walker is not None:
                            feet = walker.az if walker.az is not None else world.ground_y(walker.x,walker.y)
                            head = rl.Vector3(walker.x,feet+1.6,walker.y)
                            blocked = _sun_wall(world,head,dx,dy,dz)
                    if not blocked:
                        target_vis = 1.0
                horizon_fade = min(1., clearance / .02)
                low_k = max(0.0, min(1.0, (math.radians(26.0) - sunshadow.color_elevation(elevation)) / math.radians(24.0)))
                glow = horizon_fade * (0.42 + 0.88 * (low_k ** 1.35)) * max(0.0, 1.0 - wx.cloud * 0.88) ** 2

        # Retina burn-in smoothing: smooth bloom-in when emerging, slower afterimage fade-out behind objects.
        rate = 2.6 if target_vis > vis else (1.35 if point is not None else 3.5)
        vis += (target_vis - vis) * -math.expm1(-rate * dt)
        if target_vis == 0.0 and (renderer_v2.ENABLED or vis < 0.002):
            vis = 0.0
        self._flare_vis = vis

        if point is not None and glow > 0.0:
            self._flare_last = (point, glow, sun_rgb, low_k)
        elif last is not None and point is not None:
            self._flare_last = (point, last[1], last[2], last[3])

        if vis <= 0.002 or self._flare_last is None:
            return None
        pt, g0, rgb0, lk0 = self._flare_last
        return pt, g0 * vis, rgb0, lk0

    def draw(self, sw, sh, clock, wx, now, dt, sun, covered, handbrake, wear):
        plate = self._plate(sw, sh)
        cam2d = self._cam2d(sw, sh)
        bike = self.car.kind in vehicles.BIKES
        rain = 0.0 if covered or bike else wx.rain
        self.rain += (rain - self.rain) * -math.expm1(-1.7 * dt)
        cycle = 0.25 + 0.90 * rain
        self.wiper = (self.wiper + cycle * dt) % 1.0 if not bike and (rain > 0.05 or 0 < self.wiper < 0.72) else 0.0
        pos = min(self.wiper / 0.36, (0.72 - self.wiper) / 0.36)
        angle = WIPE_START + WIPE_SWEEP * (1.0 - math.cos(math.pi * max(0.0, pos))) * 0.5
        sx, sy, strength = -1.0, -1.0, 0.0
        sun_rgb, low_k = sunshadow.sun_color(getattr(clock, "hour", 13.0), getattr(wx, "cloud", 0.0)), 0.0
        if sun is not None and not covered and not bike:
            point, strength, sun_rgb, low_k = sun
            wp = rl.get_screen_to_world_2d(point, cam2d)
            sx, sy = (wp.x - plate.x) / plate.width, (wp.y - plate.y) / plate.height
            if not (-0.06 <= sx <= 1.06 and -0.05 <= sy <= self.sill + 0.05):
                strength = 0.0
        tr, tg, tb = sunshadow.sun_city_tint(getattr(clock, "hour", 13.0), clock.dark, getattr(wx, "cloud", 0.0))
        cr = int(max(90, min(255, (255 - clock.dark * 113) * (0.72 + 0.28 * tr))))
        cg = int(max(95, min(255, (255 - clock.dark * 101) * (0.72 + 0.28 * tg))))
        cb = int(max(105, min(255, (255 - clock.dark * 71) * (0.72 + 0.28 * tb))))
        tint = rl.Color(cr, cg, cb, 255)
        self.glass_info[0:4] = (now % 4096, self.rain, self.wiper, 0.34 + wear)
        self.sun_info[0:4] = (sx, sy, strength, (sw / 2 - plate.x) / plate.width * ASPECT)
        self.sun_col_info[0:4] = (sun_rgb[0], sun_rgb[1], sun_rgb[2], low_k)
        rl.set_shader_value(self.glass, self.glass_loc, self.glass_info, rl.SHADER_UNIFORM_VEC4)
        rl.set_shader_value(self.glass, self.sun_loc, self.sun_info, rl.SHADER_UNIFORM_VEC4)
        rl.set_shader_value(self.glass, self.sun_col_loc, self.sun_col_info, rl.SHADER_UNIFORM_VEC4)
        sill_buf = getattr(self, "_sill_info", None)
        if sill_buf is None:
            sill_buf = self._sill_info = rl.ffi.new("float[1]")
        sill_buf[0] = self.sill
        rl.set_shader_value(self.glass, self.sill_loc, sill_buf, rl.SHADER_UNIFORM_FLOAT)
        gb_buf = getattr(self, "_gb_info", None)
        if gb_buf is None:
            gb_buf = self._gb_info = rl.ffi.new("float[1]")
        gb_buf[0] = getattr(self, "glass_bottom", self.sill)
        rl.set_shader_value(self.glass, rl.get_shader_location(self.glass, "glassBot"), gb_buf, rl.SHADER_UNIFORM_FLOAT)
        controls = self._controls_plate(plate)
        if getattr(self, "_dials_rt", None) is None:
            self._ensure_dials_cache(plate.height)
        rl.begin_mode_2d(cam2d)
        try:
            self._side_mirror(plate, tint)
            if not bike:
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
            else:
                _texture(self.dash, plate, tint)
            bezel = self._gps_bezel(plate)
            if self.info_screen is None:
                if self.parts:
                    if vehicles.ENGINE_SOUND[self.car.kind] != "engine_ev":
                        _texture(self.parts["gps"], bezel, tint)
                else:
                    rl.draw_rectangle_rounded(bezel, 0.20, 10, DIAL)
            self._mirrors(plate, tint)
            if (vehicles.ENGINE_SOUND[self.car.kind] == "engine_ev" or (not self.dials and self.screen_box is not None)) and self.parts:
                self._digital_cluster(plate, clock, handbrake, now)
            else:
                self._cluster(plate, controls, clock, now, handbrake)
            self._steering(controls, tint)
            self.arms.draw_overlay(controls, now, clock.dark)
        finally:
            rl.end_mode_2d()
        # Additive piercing optical lens flare pass: blinding sun core, starburst, anamorphic streak,
        # and chromatic hexagonal ghosts pierce across the windshield, dashboard, wheel, and arms (<0.15 ms).
        if sun is not None and strength > 0.002 and not covered:
            point, _, _, _ = sun
            self.flare_sun_info[0:4] = (point.x / max(1.0, sw), point.y / max(1.0, sh), strength, sw / max(1.0, sh))
            self.flare_col_info[0:4] = (sun_rgb[0], sun_rgb[1], sun_rgb[2], low_k)
            rl.set_shader_value(self.flare_shader, self.flare_sun_loc, self.flare_sun_info, rl.SHADER_UNIFORM_VEC4)
            rl.set_shader_value(self.flare_shader, self.flare_col_loc, self.flare_col_info, rl.SHADER_UNIFORM_VEC4)
            rl.rl_set_blend_factors_separate(0x0001, 0x0001, 0x0001, 0x0303, 0x8006, 0x8006)
            rl.begin_blend_mode(rl.BLEND_CUSTOM_SEPARATE)
            rl.begin_shader_mode(self.flare_shader)
            rl.draw_texture_pro(self._white_tex, rl.Rectangle(0, 0, 2, 2), rl.Rectangle(0, 0, sw, sh),
                                rl.Vector2(0, 0), 0.0, rl.WHITE)
            rl.end_shader_mode()
            rl.end_blend_mode()

    def outside_flare(self, sw, sh, sun):
        """Lens flare over the 3D street / selfie view (the same additive pass as inside the cabin)."""
        if sun is None or sun[1] <= 0.002:
            return
        ex = getattr(self, "_ext_flare", None)
        if ex is None:
            shd = rl.load_shader_from_memory(rl.ffi.NULL, FLARE_FS)
            img = rl.gen_image_color(2, 2, rl.WHITE)
            ex = self._ext_flare = (shd, rl.get_shader_location(shd, "flareSun"), rl.get_shader_location(shd, "flareCol"),
                                    rl.load_texture_from_image(img), rl.ffi.new("float[4]"), rl.ffi.new("float[4]"))
            rl.unload_image(img)
        shd, l1, l2, white, b1, b2 = ex
        point, strength, sun_rgb, low_k = sun
        b1[0:4] = (point.x / max(1.0, sw), point.y / max(1.0, sh), strength * 0.8, sw / max(1.0, sh))
        b2[0:4] = (sun_rgb[0], sun_rgb[1], sun_rgb[2], low_k)
        rl.set_shader_value(shd, l1, b1, rl.SHADER_UNIFORM_VEC4)
        rl.set_shader_value(shd, l2, b2, rl.SHADER_UNIFORM_VEC4)
        rl.rl_set_blend_factors_separate(0x0001, 0x0001, 0x0001, 0x0303, 0x8006, 0x8006)
        rl.begin_blend_mode(rl.BLEND_CUSTOM_SEPARATE)
        rl.begin_shader_mode(shd)
        rl.draw_texture_pro(white, rl.Rectangle(0, 0, 2, 2), rl.Rectangle(0, 0, sw, sh), rl.Vector2(0, 0), 0.0, rl.WHITE)
        rl.end_shader_mode()
        rl.end_blend_mode()

    def _mirrors(self, plate, tint):
        if self.car.kind in vehicles.BIKES:
            return
        box = self._box
        if self.parts:
            rear_tex = self.parts["rear"]
            plate_aspect = plate.width / max(1.0, plate.height)
            mh = 0.092
            mw = min(0.165, max(0.085, mh * (rear_tex.width / max(1, rear_tex.height)) / plate_aspect))
            mx = 0.50 - mw * 0.5
            my = max(0.045, self.ws_top - mh * 0.18)
            housing = box(plate, mx, my, mw, mh)
            _texture(rear_tex, housing, tint)
            gbox = self.glass_boxes.get("rear")
            gmask = self.glass_masks.get("rear")
            if gbox is not None and gmask is not None:
                u0, v0, u1, v1 = gbox
                rear = rl.Rectangle(
                    housing.x + u0 * housing.width,
                    housing.y + v0 * housing.height,
                    (u1 - u0) * housing.width,
                    (v1 - v0) * housing.height,
                )
                rl.begin_shader_mode(self.mirror_shader)
                self._mirror_mode(0.0, 0, True, glass_box=(u0, v0, u1 - u0, v1 - v0), glass_mask=gmask)
                _texture(self.rear.texture, rear, rl.Color(208, 221, 221, 255), flip=True)
                rl.end_shader_mode()
                return
            rear = box(plate, mx + mw * 0.06, my + mh * 0.44, mw * 0.88, mh * 0.48)
        else:
            rear = box(plate, 0.42, self.ws_top + 0.015, 0.16, 0.062)
            stalk = box(plate, 0.493, self.ws_top - 0.025, 0.014, 0.048)
            rl.draw_rectangle_rec(stalk, DIAL)
            bezel = rl.Rectangle(rear.x - rear.height * 0.09, rear.y - rear.height * 0.11,
                                 rear.width + rear.height * 0.18, rear.height * 1.22)
            rl.draw_rectangle_rounded(bezel, 0.38, 12, rl.Color(20, 22, 23, 255))
        rl.begin_shader_mode(self.mirror_shader)
        self._mirror_mode(0.0, 0, True)
        _texture(self.rear.texture, rear, rl.Color(208, 221, 221, 255), flip=True)
        rl.end_shader_mode()

    def _mirror_mode(self, housing, side, reverse, box=(0.0, 0.0, 1.0, 1.0),
                     glass_box=(0.0, 0.0, 0.0, 0.0), glass_mask=None, mirror_glass_x=False):
        rl.rl_draw_render_batch_active()
        self.mirror_mode[0:4] = (housing, side, float(reverse), float(mirror_glass_x))
        self.mirror_box[0:4] = box
        self.glass_box[0:4] = glass_box
        rl.set_shader_value(self.mirror_shader, self.mirror_mode_loc, self.mirror_mode, rl.SHADER_UNIFORM_VEC4)
        rl.set_shader_value(self.mirror_shader, self.mirror_box_loc, self.mirror_box, rl.SHADER_UNIFORM_VEC4)
        rl.set_shader_value(self.mirror_shader, self.glass_box_loc, self.glass_box, rl.SHADER_UNIFORM_VEC4)
        if side:
            rl.set_shader_value_texture(self.mirror_shader, self.mask_loc, self.window_mask)
        if glass_mask is not None:
            rl.set_shader_value_texture(self.mirror_shader, self.glass_mask_loc, glass_mask)

    def _side_mirror(self, plate, tint):
        side = self.side_sign
        if not side or side * self.view_yaw <= 0.035 or self.left_at == -math.inf:
            return
        bike = self.car.kind in vehicles.BIKES
        mirror_part = "rear" if bike and side > 0 else "left"
        housing = self.parts.get(mirror_part, self.mirror_housing)
        gmask = self.glass_masks.get(mirror_part, self.mirror_mask)
        gbox = self.glass_boxes.get(mirror_part, self.mirror_glass_box)
        sp_aspect = housing.height / max(1, housing.width)
        plate_aspect = plate.width / max(1.0, plate.height)
        win_u0, win_v0, win_u1, win_v1 = self.side_wins[0 if side < 0 else 1]
        win_w = max(0.06, win_u1 - win_u0)
        if sp_aspect > 1.15:
            # Tall vertical bus/truck mirror: size by height so it keeps its authentic silhouette.
            height = 0.165
            width = min(win_w * 0.85, max(0.045, height / (plate_aspect * sp_aspect)))
            height = width * plate_aspect * sp_aspect
        else:
            height = 0.105
            width = height / max(0.25, plate_aspect * sp_aspect)
            max_w = min(0.115, win_w * 0.88)
            if width > max_w:
                width = max_w
                height = width * plate_aspect * sp_aspect
        if bike:
            x = 0.08 if side < 0 else 0.92 - width
            y = self.sill - height * 0.72
        elif side < 0:
            # Anchor the mounting stalk flush into the left A-pillar, glass extending cleanly into the left window.
            x = max(win_u0 + 0.004, min(win_u1 - width * 0.72, win_u1 + 0.010 - width))
            y = max(win_v0 + 0.02, min(self.sill + 0.02 - height * 0.45, win_v1 - height * 0.88))
        else:
            # Anchor the mounting stalk flush into the right A-pillar, glass extending cleanly into the right window.
            x = min(win_u1 - width - 0.004, max(win_u0 - width * 0.28, win_u0 - 0.010))
            y = max(win_v0 + 0.02, min(self.sill + 0.02 - height * 0.45, win_v1 - height * 0.88))
        # Draw from the outside. The opaque door and pillar in the cabin plate
        # occlude both the housing and its live reflection at the actual glass edge.
        rl.begin_shader_mode(self.mirror_shader)
        self._mirror_mode(1.0, 0 if bike else side, side > 0, (x, y, width, height))
        _texture(housing, self._box(plate, x, y, width, height), tint, reverse=side > 0)
        if gbox is not None and gmask is not None:
            u0, v0, u1, v1 = gbox
            gu, gw = (u0, u1 - u0) if side < 0 else (1.0 - u1, u1 - u0)
            lens = (x + gu * width, y + v0 * height, gw * width, (v1 - v0) * height)
            self._mirror_mode(0.0, 0 if bike else side, True, lens,
                              glass_box=(u0, v0, u1 - u0, v1 - v0),
                              glass_mask=gmask, mirror_glass_x=side > 0)
        else:
            mask_x = x + (0.009 if side < 0 else 0.029)
            lens = (mask_x, y + height * 0.13, width * 0.69, height * 0.65)
            self._mirror_mode(0.0, 0 if bike else side, True, lens)
        _texture(self.left.texture, self._box(plate, *lens), rl.Color(208, 221, 221, 255), flip=True)
        rl.end_shader_mode()

    def _digital_cluster(self, plate, clock, handbrake, now):
        car = self.car
        forward = car.vx * math.cos(car.h) + car.vy * math.sin(car.h)
        gear = "R" if forward < -0.4 else ("D" if vehicles.ENGINE_SOUND[car.kind] == "engine_ev" else str(self.gear))
        if self.screen_box is not None:
            u0, v0, u1, v1 = self.screen_box
            pad_u = (u1 - u0) * 0.06
            pad_v = (v1 - v0) * 0.08
            box = self._box(plate, u0 + pad_u, v0 + pad_v, max(0.04, u1 - u0 - 2 * pad_u), max(0.03, v1 - v0 - 2 * pad_v))
        else:
            box = self._box(plate, self.cluster_u - 0.046, self.cluster_v - 0.028, 0.092, 0.056)
        rl.draw_rectangle_rounded(box, 0.20, 10, rl.Color(14, 17, 20, 235))
        size = max(10, int(box.height * 0.36))
        sub = max(7, int(size * 0.58))
        spd_txt = f"{car.speed * 3.6:.0f}"
        font.draw_text(spd_txt, int(box.x + box.width * 0.10), int(box.y + box.height * 0.12), size, rl.WHITE, True)
        font.draw_text("km/h", int(box.x + box.width * 0.10 + font.measure_text(spd_txt, size, True) + 4),
                       int(box.y + box.height * 0.12 + size * 0.36), max(6, int(sub * 0.85)), rl.Color(150, 172, 188, 255))
        font.draw_text(gear, int(box.x + box.width * 0.80), int(box.y + box.height * 0.14), size, WARM, True)
        # Compact RPM / power bar across the middle of the digital screen
        bar_x = box.x + box.width * 0.10
        bar_y = box.y + box.height * 0.55
        bar_w = box.width * 0.80
        bar_h = max(3.0, box.height * 0.08)
        rl.draw_rectangle_rec(rl.Rectangle(bar_x, bar_y, bar_w, bar_h), rl.Color(42, 48, 54, 255))
        frac = min(1.0, max(0.0, (car.speed * 3.6 / self._speed_limit()) if vehicles.ENGINE_SOUND[car.kind] == "engine_ev" else (self.rpm / 6000.0)))
        bar_col = rl.Color(235, 86, 62, 255) if frac > 0.82 else rl.Color(115, 212, 245, 255)
        rl.draw_rectangle_rec(rl.Rectangle(bar_x, bar_y, bar_w * frac, bar_h), bar_col)
        blink = int(now * 3.2) % 2 == 0
        lights = " ".join(label for label, on in (
            ("<", car.indicator < 0 and blink), (">", car.indicator > 0 and blink),
            ("L", vehicles.headlights(car, sunshadow.automatic_headlights(clock.hour, car, clock.day))), ("P", handbrake or car.braking), ("H", car.honk_t > 0.88)
        ) if on)
        font.draw_text(f"F {car.fuel:.0%}  +{car.health:.0f}%  {lights}", int(bar_x), int(box.y + box.height * 0.69),
                       sub, rl.Color(138, 220, 245, 255), True)

    @staticmethod
    def _draw_dial_face(x, y, r, role, speed_limit):
        """Draw one static analog dial face centered at (x, y) with radius r."""
        rl.draw_circle_v(rl.Vector2(x, y), r * 1.03, rl.Color(48, 46, 43, 255))
        rl.draw_circle_v(rl.Vector2(x, y), r, DIAL)
        if role in ("speed", "rpm"):
            limit = speed_limit if role == "speed" else 6000
            step = (40 if speed_limit > 200 else 20) if role == "speed" else 1000
            label = "km/h" if role == "speed" else "rpm ×1000"
            font_size = max(5, int(r * 0.21))
            fs = max(5, int(font_size * 0.82))
            for i in range(0, limit + 1, max(1, step // 4)):
                a = math.radians(145 + 250 * i / limit)
                dx, dy = math.cos(a), math.sin(a)
                major = i % step == 0
                start = r * (0.70 if major else 0.83)
                col = rl.Color(230, 82, 60, 255) if role == "rpm" and i >= 5000 else WARM
                rl.draw_line_ex(rl.Vector2(x + dx * start, y + dy * start), rl.Vector2(x + dx * r * 0.94, y + dy * r * 0.94),
                                max(0.7, r * (0.032 if major else 0.016)), col)
                if major and r >= 16:
                    s = str(i if role == "speed" else i // 1000)
                    font.draw_text(s, int(x + dx * r * 0.54 - font.measure_text(s, font_size) / 2),
                                   int(y + dy * r * 0.54 - font_size / 2), font_size, col)
            if r >= 16:
                font.draw_text(label, int(x - font.measure_text(label, fs) / 2), int(y + r * 0.34), fs, WARM)
        else:
            # Compact analog auxiliary dial: fuel (F), health/temp (+), volts (V), or oil/boost (P)
            lbl = {"fuel": "F", "health": "+", "volts": "V", "boost": "P"}.get(role, "")
            fs = max(5, int(r * 0.34))
            for i in range(9):
                a = math.radians(170 + 200 * i / 8.0)
                dx, dy = math.cos(a), math.sin(a)
                major = i % 2 == 0
                start = r * (0.64 if major else 0.78)
                red = (role in ("fuel", "health") and i <= 1) or (role == "boost" and i >= 7)
                col = rl.Color(235, 84, 60, 255) if red else WARM
                rl.draw_line_ex(rl.Vector2(x + dx * start, y + dy * start), rl.Vector2(x + dx * r * 0.92, y + dy * r * 0.92),
                                max(0.7, r * (0.048 if major else 0.025)), col)
            if lbl:
                font.draw_text(lbl, int(x - font.measure_text(lbl, fs) / 2), int(y + r * 0.24), fs, WARM)

    def _dial_specs(self):
        if self.dials:
            return self.dials
        # Fallback 2-dial layout when no circular recesses were detected (e.g. legacy wide-cabin.png).
        return [("speed", None, None, 0.040), ("rpm", None, None, 0.040)]

    def _ensure_dials_cache(self, plate_h):
        speed_limit = self._speed_limit()
        specs = self._dial_specs()
        sig = tuple((role, round(r, 3)) for role, _, _, r in specs)
        key = int(round(plate_h)), speed_limit, sig
        if getattr(self, "_dials_key", None) == key and getattr(self, "_dials_rt", None) is not None:
            return self._dials_rt
        if getattr(self, "_dials_rt", None) is not None:
            rl.unload_render_texture(self._dials_rt)
        radii = [max(10.0, plate_h * r * 0.94) for _, _, _, r in specs]
        pads = [int(math.ceil(r * 1.12)) for r in radii]
        total_w = sum(p * 2 for p in pads)
        max_h = max(p * 2 for p in pads)
        rt = rl.load_render_texture(max(4, total_w), max(4, max_h))
        rl.set_texture_filter(rt.texture, rl.TEXTURE_FILTER_BILINEAR)
        offsets = []
        rl.begin_texture_mode(rt)
        try:
            rl.clear_background(rl.BLANK)
            ox = 0
            for (role, _, _, _), r, pad in zip(specs, radii, pads):
                cell = pad * 2
                cy = max_h * 0.5
                self._draw_dial_face(ox + pad, cy, r, role, speed_limit)
                offsets.append((ox, (max_h - cell) * 0.5, cell, pad, r))
                ox += cell
        finally:
            rl.end_texture_mode()
        self._dials_rt = rt
        self._dials_key = key
        self._dials_slots = offsets
        return rt

    def _speed_limit(self):
        return max(120, 40 * math.ceil(vehicles.PERF[self.car.kind][0] * 3.6 / 40))

    def _dial_value(self, role):
        car = self.car
        if role == "speed":
            return min(1.0, max(0.0, (car.speed * 3.6) / self._speed_limit())), 145.0, 250.0
        if role == "rpm":
            return min(1.0, max(0.0, self.rpm / 6000.0)), 145.0, 250.0
        if role == "fuel":
            return min(1.0, max(0.0, car.fuel)), 170.0, 200.0
        if role == "health":
            return min(1.0, max(0.0, car.health / 100.0)), 170.0, 200.0
        if role == "volts":
            return min(1.0, max(0.0, 0.55 + 0.25 * (self.rpm / 6000.0))), 170.0, 200.0
        return min(1.0, max(0.0, (self.rpm / 6000.0) * 0.85)), 170.0, 200.0

    def _cluster(self, plate, controls, clock, now, handbrake):
        car = self.car
        ph = plate.height
        rt = (self._dials_rt if getattr(self, "_dials_rt", None) is not None and getattr(self, "_dials_key", None) is not None
              else self._ensure_dials_cache(ph))
        scale_k = ph / max(1.0, self._dials_key[0])
        specs = self._dial_specs()
        slots = getattr(self, "_dials_slots", ())
        centers = []
        for idx, (role, du, dv, dr) in enumerate(specs):
            if idx >= len(slots):
                break
            ox, oy, cell, pad, r_cached = slots[idx]
            if du is not None:
                x = plate.x + du * plate.width
                y = plate.y + dv * plate.height
            else:
                p = self._box(controls, 0.253 if idx == 0 else 0.363, 0.811, 0, 0)
                x, y = p.x, p.y
            draw_pad = pad * scale_k
            draw_cell = draw_pad * 2
            r = r_cached * scale_k
            src = rl.Rectangle(ox, oy, cell, -cell)
            rl.draw_texture_pro(rt.texture, src, rl.Rectangle(x - draw_pad, y - draw_pad, draw_cell, draw_cell),
                                rl.Vector2(0, 0), 0.0, rl.WHITE)
            frac, a0, sweep = self._dial_value(role)
            a = math.radians(a0 + sweep * frac)
            rl.draw_line_ex(rl.Vector2(x, y), rl.Vector2(x + math.cos(a) * r * 0.84, y + math.sin(a) * r * 0.84),
                            max(1.0, r * 0.055), rl.Color(250, 91, 48, 255))
            rl.draw_circle_v(rl.Vector2(x, y), max(1.3, r * 0.10), rl.Color(93, 70, 53, 255))
            centers.append((role, x, y, r))
        # Gear & indicator lamps placed cleanly between primary dials (or inside lower speedo on 1-dial dashes).
        forward = car.vx * math.cos(car.h) + car.vy * math.sin(car.h)
        gear = "R" if forward < -0.4 else str(self.gear)
        spd_c = next((c for c in centers if c[0] == "speed"), None)
        rpm_c = next((c for c in centers if c[0] == "rpm"), None)
        if spd_c is not None and rpm_c is not None and abs(rpm_c[1] - spd_c[1]) > (spd_c[3] + rpm_c[3]) * 0.95:
            gx = (spd_c[1] + rpm_c[1]) * 0.5
            gy = (spd_c[2] + rpm_c[2]) * 0.5
            g_size = max(8, int(min(spd_c[3], rpm_c[3]) * 0.36))
        elif spd_c is not None:
            gx = spd_c[1]
            gy = spd_c[2] + spd_c[3] * 0.52
            g_size = max(8, int(spd_c[3] * 0.32))
        else:
            p = self._box(controls, 0.309, 0.77, 0, 0)
            gx, gy, g_size = p.x, p.y, max(8, int(controls.height * 0.022))
        font.draw_text(gear, int(gx - font.measure_text(gear, g_size) / 2), int(gy - g_size * 0.85), g_size, WARM, True)
        blink = int(now * 3.2) % 2 == 0
        states = (("<", car.indicator < 0 and blink, (131, 238, 120)),
                  (">", car.indicator > 0 and blink, (131, 238, 120)),
                  ("L", vehicles.headlights(car, sunshadow.automatic_headlights(clock.hour, car, clock.day)), (120, 209, 250)),
                  ("P", handbrake or car.braking, (253, 103, 70)),
                  ("H", car.honk_t > 0.88, (255, 215, 120)))
        l_size = max(6, int(g_size * 0.68))
        span = l_size * 1.15
        lx0 = gx - span * 2.0
        for i, (label, active, rgb) in enumerate(states):
            lx = lx0 + i * span
            font.draw_text(label, int(lx - font.measure_text(label, l_size) / 2), int(gy + g_size * 0.15), l_size,
                           rl.Color(*rgb, 255) if active else rl.Color(94, 88, 78, 255), True)
        # If this vehicle has no analog fuel/health mini-dials, draw compact fuel/health bars cleanly underneath.
        has_aux = any(r in ("fuel", "health") for r, _, _, _ in centers)
        if not has_aux and spd_c is not None:
            bw = max(24.0, spd_c[3] * 0.75)
            bh = max(3.0, spd_c[3] * 0.09)
            bx = gx - bw * 0.5
            by = gy + g_size * 0.95
            for i, (fraction, col_ok) in enumerate(((car.fuel, WARM), (car.health / 100.0, rl.Color(131, 238, 120, 255)))):
                bar = rl.Rectangle(bx, by + i * (bh + 3), bw, bh)
                rl.draw_rectangle_rec(bar, rl.Color(54, 49, 44, 255))
                bar.width *= max(0.0, min(1.0, fraction))
                rl.draw_rectangle_rec(bar, col_ok if fraction > 0.2 else rl.Color(253, 103, 70, 255))

    def _steering(self, plate, tint):
        car = self.car
        p = self._box(plate, 0.311, 0.949, 0, 0)
        h = plate.height
        if car.kind in vehicles.FLY:
            size = h * 0.65 * 0.40
            steer = float(getattr(car, "steer", 0.0))
            pitch = float(getattr(car, "pitch", 0.0))
            dx = steer * size * 0.14
            dy = -pitch * size * 0.35
            _texture(self.parts.get("wheel", self.wheel), rl.Rectangle(p.x + dx, p.y + dy, size, size), tint,
                     steer * 14.0, rl.Vector2(size / 2, size / 2))
            return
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
