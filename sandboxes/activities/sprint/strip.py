"""A private two-lane strip, separate from city traffic and the world renderer."""
import math
from pathlib import Path
import random

import numpy as np
import pyray as rl
import carmesh
import fx
import gl3d
import vehicles

from .race import DISTANCE
from .hill import GEOMETRY, STACK_Z, rise, road
from . import forest

V = rl.Vector3
UP = V(0, 1, 0)
UNIT = V(1, 1, 1)
VERTEX = """#version 330
in vec3 vertexPosition;
in vec2 vertexTexCoord;
in vec4 vertexColor;
uniform mat4 mvp, matModel;
uniform vec4 pose, axles;
out vec3 P, N;
out vec4 color;
out vec2 uv;
void main(){
    vec3 pos=vertexPosition;
    float roll=0.;
    if(axles.w>1.5){
        // The trailer wheels also spin about Z. Apply axle tilt in world space.
        pos+=transpose(mat3(matModel))*vec3(0.,pose.z*pos.z,0.);
    }else if(axles.w>0.){
        float u=pos.x-axles.x;
        roll=pose.z+pose.w*clamp((u+axles.z)/(axles.z-axles.y),0.,1.);
        pos+=vec3(-pose.y*(pos.y-1.),pose.x+pose.y*u+roll*pos.z,-roll*(pos.y-1.));
    }
    gl_Position=mvp*vec4(pos,1.);
    P=(matModel*vec4(pos,1.)).xyz;
    color=vertexColor;
    uv=vertexTexCoord;
    N=vec3(0.);
    if(uv.x>=0. && uv.x<3. && uv.y>.5){
        // carmesh.pack_normals stores two 11-bit octahedral coordinates.
        vec2 p=vec2(mod(uv.y-1.,2048.),floor((uv.y-1.)/2048.))/2047.*2.-1.;
        vec3 n=vec3(p,1.-abs(p.x)-abs(p.y));
        if(n.z<0.) n.xy=(1.-abs(n.yx))*sign(n.xy);
        N=mat3(matModel)*normalize(n);
        if(axles.w>0.) N+=vec3(-pose.y*N.y,pose.y*N.x+roll*N.z,-roll*N.y);
    }
}"""


def scenery(hill=False):
    blocks = []
    steel, ivory, coral = (78, 89, 99), (222, 219, 199), (223, 57, 34)
    rng = random.Random(242)

    def block(x, y, z, w, h, d, rgb, tag=0):
        if hill and tag!=-5 and x<400:
            y += rise(x)
        blocks.append(((x, y, z), (w, h, d), (*rgb, 255), (tag, 0)))

    block(124, -155, 0, 880, 425, 690, ivory, -5)
    if not hill:
        block(132, -.5, 0, 400, .46, 290, (92, 96, 83))
        block(132, -.03, 0, 400, .03, 10.8, (85, 85, 88), -1)
    for z in (() if hill else range(-48, 49, 12)):
        block(-60, -.04, z, 8, 7, 11.9, (156, 162, 164), -2)
        block(-55.9, 0, z, .24, 4.8, 8, steel)
        block(-55.7, 4.8, z, .83, .21, 8.6, coral)
    for side in (-1, 1):
        if hill:
            for x in range(-60, 333, 3):
                block(x, -.24, side*5.68, .14, 1.16, .16, steel)
                block(x, .92, side*5.68, .16, .15, .16, coral if x%6 else ivory, -3)
                block(x, .39, side*5.56, 3.01, .31, .12, (154, 160, 159))
                block(x, .52, side*5.50, 3.01, .07, .08, steel)
            for x in (0, DISTANCE):
                block(x, -.15, side*5.88, .42, 5.25, .41, steel, -6)
            continue
        for x in range(-48, 320, 3):
            block(x, 0, side*5.45, 2.98, .62, .4, ivory if x%6 else coral)
            block(x, 0, side*5.28, 2.99, .18, .24, steel)
            block(x, .62, side*5.48, .07, .37, .08, steel)
        block(135, .94, side*5.48, 369, .07, .08, steel)
        for x in range(-48, 321, 24):
            block(x, -.04, side*6.5, .15, 6, .15, steel)
            block(x, 5.88, side*6.5, 1.65, .49, .24, steel)
            for i in range(-2, 3):
                block(x+.31*i, 5.96, side*6.5, .24, .31, .26, ivory, -3)
            high = rng.choice((3.3, 5.2, 6.4))
            block(x+8, -.04, side*17, 15, high, 8, rng.choice(((183, 142, 116), (144, 151, 156), ivory)), -2)
            block(x+8, high-.04, side*17, 15.4, .18, 8.5, steel)
            block(x+4, 0, side*12.94, 4.7, 2.95, .19, steel)
            for j in range(10):
                block(x+4, .24+j*.26, side*12.8, 4.6, .05, .13, (116, 121, 127))
            block(x+4, 2.94, side*12.72, 5, .14, .87, coral)
            for j in range(3):
                h = rng.uniform(8, 37)
                z = side*rng.uniform(46, 110)
                u = x+j*9
                block(u, -.04, z, 14, h, 13, rng.choice((ivory, (150, 140, 123), (169, 178, 181))), -2)
                block(u, h-.04, z, 6, 1.3, 5, steel)
        for x in (0, DISTANCE):
            block(x, 0, side*5.88, .42, 5.1, .41, steel, -6)
            for i in range(4):
                block(x+side*2, 1.2+.65*i, side*9, .88, .59, .08, coral if i%2 else ivory)
    for x in (0, DISTANCE):
        block(x, 4.9, 0, .39, .87, 12.2, steel, -6)
        for i in range(-14, 15):
            for j in (0, 1):
                block(x, 4.94+.4*j, i*.4, .41, .4, .4, (22, 23, 31) if (i+j)%2 else ivory, -6)
    # A distant cross on the ridge, above the finish.
    block(530, 42, 24, 1, 28, 1, steel)
    block(530, 68, 24, 1, 14, 1, ivory, -3)
    block(530, 77, 24, 1, 1, 8, ivory, -3)
    cube = np.concatenate([p for p, n in gl3d.box_faces(0, 0, 0, 1, 1, 1, bottom=True).values()])
    origin, size, rgba, tag = map(np.array, zip(*blocks))
    pos = origin[:, None, :] + cube*size[:, None, :]
    if hill:
        rails = (size[:, 0]==3.01)
        pos[rails, :, 1] += 3.01*cube[:, 0]*(.1+np.sin(origin[rails, 0:1]/24)/32)
    return pos.reshape(-1, 3), tag.repeat(len(cube), 0), rgba.repeat(len(cube), 0)


def pipes(kind, nose):
    _, _, stack, height, _ = GEOMETRY[kind]
    points, colors = [], []
    for side in (-1, 1):
        def ring(y, r):
            return [(nose-stack+r*math.cos(a), y, side*STACK_Z+r*math.sin(a))
                    for a in np.linspace(0, math.tau, 17)]
        lower = ring(.82, .10)
        for y, radius, tone in ((1.24, .10, 64), (1.27, .14, 167), (2.12, .14, 96),
                                (2.15, .10, 195), (height-.36, .10, 148), (height-.03, .10, 72),
                                (height, .11, 199), (height, .083, 176), (height-.12, 0, 9)):
            upper = ring(y, radius)
            for i in range(16):
                points.extend((lower[i], lower[i+1], upper[i], upper[i], lower[i+1], upper[i+1]))
                colors.extend([(tone, tone, tone, 255)]*6)
            lower = upper
    return np.array(points), np.tile((1., 0.), (len(points), 1)), np.array(colors)


class Strip:
    def __init__(self):
        self.shader = rl.load_shader_from_memory(VERTEX, Path(__file__).with_name("strip.fs").read_text())
        self.models = []
        self.course = self.model(*scenery())
        self.climb = []
        self.exhaust = fx.Particles()
        self.atlas = gl3d.ped_atlas(2)
        self.people = []
        for i in (0, 1, 3, 5):
            (p, uv, c), _ = gl3d.ped_visual(100+i, 0, 12, 0, 2)
            m = self.model(p, uv+(10, 0), c)
            gl3d.set_texture(m, self.atlas)
            self.people.append(m)
        self.fleet = {}
        self.target = None
        self.resize(False)

    def resize(self, low):
        if self.target:
            rl.unload_render_texture(self.target)
        self.low = low
        self.target = rl.load_render_texture(854, 480) if low else rl.load_render_texture(1280, 720)
        rl.set_texture_filter(self.target.texture, rl.TEXTURE_FILTER_BILINEAR)

    def model(self, p, uv, c):
        m = gl3d.make_model(p, uv, c)
        m.materials[0].shader = self.shader
        self.models.append(m)
        return m

    def build_hill(self):
        self.climb = [self.model(*scenery(True)), self.model(*forest.surface()), self.model(*forest.surface(True))]
        trunks, (p, uv, c) = forest.forest()
        self.climb.append(self.model(*trunks))
        trees = gl3d.tree_pack()
        if trees:
            leaves = self.model(p, uv+(12, 0), c)
            gl3d.set_texture(leaves, trees[1])
            self.climb.append(leaves)

    def build(self, kind):
        paint = {0: 0, 1: 1, 5: 0, 4: 4, 95: 2, 96: 3, 51: 2, 49: 0}[kind]
        p, uv, c = gl3d.car_arrays(kind, paint, steer_wheels=True)
        nose = float(p[:, 0].max())
        if kind in GEOMETRY:
            p, uv, c = (np.concatenate(pair) for pair in zip((p, uv, c), pipes(kind, nose)))
        wheels = []
        rig = vehicles.RIGS.get(kind)
        tow = None
        if rig:
            trailer, tags, colors = gl3d.trailer_arrays(False, kind, paint)
            tow = self.model(trailer, tags, colors)
            axles, radius, axle = gl3d.trailer_axles(kind)
            axle.materials[0].shader = self.shader
            self.models.append(axle)
            wheels.extend((rig.hitch+x, radius, 0, axle) for x in axles)
        body = self.model(p, uv, c)
        for x, r, track, pair in carmesh.axles(vehicles.IDS[kind]):
            if rig:
                x += rig.shift
            for z, pos, rgba in pair:
                wheels.append((x, r, z, self.model(pos, np.zeros((len(pos), 2)), rgba)))
        self.fleet[kind] = body, wheels, nose, tow

    def uniform(self, name, args):
        rl.set_shader_value(self.shader, rl.get_shader_location(self.shader, name),
                            rl.ffi.new("float[]", args), rl.SHADER_UNIFORM_VEC4)

    def draw_car(self, kind, x, z, car, photo):
        if kind not in self.fleet:
            self.build(kind)
        body, wheels, nose, tow = self.fleet[kind]
        at = V(x-nose, 0, z)
        ride = car.ride
        if ride:
            pose = photo or ride.pose
            self.uniform("axles", (nose, ride.front, ride.rear, 1))
            self.uniform("pose", pose)
        rl.draw_model(body, at, 1, rl.WHITE)
        if tow:
            rig = vehicles.RIGS[kind]
            hitch = at.x+rig.hitch
            y = pose[0]+pose[1]*(rig.hitch-nose)
            rear = sum(road(hitch-rig.axle, z+w) for w in (-1, 1))*.5
            self.uniform("axles", (0, 0, 1, 1))
            self.uniform("pose", (y, (y-rear)/rig.axle, pose[2]*.5, 0))
            rl.draw_model(tow, V(hitch, 0, z), 1, rl.WHITE)
        if ride:
            self.uniform("axles", (0, 0, 0, 0))
        for u, r, w, model in wheels:
            driven = u>0 if not kind else u==wheels[-1][0]
            extra = (1.-car.spin/.95)*math.tau*4 if car.launch=="spin" and driven else 0.
            turn = x/r + extra
            ground = road(at.x+u, z+w) if ride else 0.
            if not w and tow:
                # The stock trailer axle mesh contains both wheels. Tilt the pair.
                left, right = (road(at.x+u, z+side*rig.track) for side in (-1, 1))
                ground = .5*(left+right)
                self.uniform("axles", (0, 0, 1, 2))
                self.uniform("pose", (0, 0, (right-left)/(2*rig.track), 0))
            rl.draw_model_ex(model, V(at.x+u, r+ground, z+w), V(0, 0, 1), -math.degrees(turn), UNIT, rl.WHITE)
            if not w and tow:
                self.uniform("axles", (0, 0, 0, 0))

    def draw_smoke(self, race, dusk):
        self.exhaust.p.clear()
        for car in (race.player, race.other):
            for t, x, y, z, side, speed, load in car.ride.smoke:
                age = car.ride.time-t
                seed = (t*37+side)%6.28
                travel = (1-math.exp(-5*age))*.2
                x += speed*travel-age*1.6
                y += (3.4+speed*.10)*travel+age*(1.74+.54*math.sin(seed))
                z += age*(side*.92+.63*math.cos(seed))
                size = (.33+5*travel+age*1.9)*(.48+.62*load+.19*math.sin(t*21))
                shade = int(23+66*max(0., 1-load)+age*22+11*math.cos(seed))
                self.exhaust.p.append((x, y, z, 0, 0, 0, 2.35-age, 2.60, size,
                                       (shade, shade, shade+2), 0, 0, seed, "e", 0))
        # Preserve the opaque offscreen target so old HUD text can't show through.
        rl.rl_color_mask(True, True, True, False)
        try:
            self.exhaust.draw(dark=.6*dusk)
        finally:
            rl.rl_color_mask(True, True, True, True)

    def draw(self, ui, race, lobby, side, dusk):
        p, o = race.player, race.other
        x, y = race.photo if race.done else (p.x, o.x)
        length = vehicles.DIMS[p.kind][0]
        other = vehicles.DIMS[o.kind][0]
        if p.kind and not self.climb:
            self.build_hill()
        if p.kind and race.done:
            cam = rl.Camera3D(V(237, 13.5, 4.9), V(237, 1.2, .8), UP, 54, 0)
        elif p.kind and lobby:
            cam = rl.Camera3D(V(9.2, 3.42, 5.04), V(-3, 1.34, .5), UP, 38, 0)
        elif p.kind and side:
            cam = rl.Camera3D(V(x+2, 3.22, 10.9), V(x-3.85, 2.65, 2), UP, 57, 0)
        elif p.kind:
            cam = rl.Camera3D(V(x-length-9, 3.72, 4.27), V(x-length+2, 1.98, .82), UP, 52+3*p.boost, 0)
        elif race.done:
            cam = rl.Camera3D(V(DISTANCE-2.7, 5.65, 5.08), V(DISTANCE-2.7, .4, 1.05), UP, 65, 0)
        elif lobby:
            cam = rl.Camera3D(V(5.1, 1.35, 4.73), V(-1.6, .76, .1), UP, 38, 0)
        elif side:
            cam = rl.Camera3D(V(x-.7, 1.64, 5.14), V(x-2, .48, 2), UP, 60, 0)
        else:
            cam = rl.Camera3D(V(x-9.35, 2.88, 2.87), V(x+2, .33, .45), UP, 46+4*p.boost, 0)
        if p.kind:
            cam.position.y += rise(cam.position.x)
            cam.target.y += rise(cam.target.x)
        axle = -p.ride.rear if p.kind else -.75
        burnout = min(2., x) if p.launch=="spin" else -2
        for name, args in (("eye", (cam.position.x, cam.position.y, cam.position.z, float(dusk))),
                           ("sizes", (length, other, axle, float(race.done))),
                           ("cars", (x, y, burnout, float(p.boost>0 and not race.done)))):
            self.uniform(name, args)
        clip = rl.rl_get_cull_distance_near(), rl.rl_get_cull_distance_far()
        rl.end_mode_2d()
        rl.begin_texture_mode(self.target)
        rl.clear_background(rl.BLACK)
        rl.rl_set_clip_planes(.055, 1100.)
        rl.begin_mode_3d(cam)
        rl.rl_disable_backface_culling()
        try:
            for model in self.climb if p.kind else (self.course,):
                rl.draw_model(model, V(0, 0, 0), 1, rl.WHITE)
            for start in (0, DISTANCE):
                if abs(start-cam.position.x)>55:
                    continue
                for i in range(8):
                    at = V(start-5+1.23*i, -.04, -6.19-.26*(i%3))
                    if p.kind:
                        at.y = forest.bank(at.x, at.z)
                    watch = math.degrees(math.atan2(at.z+2, (x+y)/2-at.x))
                    rl.draw_model_ex(self.people[i%4], at, UP, watch, UNIT, rl.WHITE)
            poses = race.photo_poses if race.done and p.kind else (None, None)
            self.draw_car(race.rival.kind, y, -2, o, poses[1])
            self.draw_car(p.kind, x, 2, p, poses[0])
            if p.spin > 0 and not race.done:
                for i in range(16):
                    age = (race.time*2+i/16)%1
                    pos = V(x+axle-age, .09+age*.64, 2+(-1 if i%2 else 1)*((1.1 if p.kind else .72)+.18*age))
                    if p.kind:
                        pos.y += road(pos.x, pos.z)
                    rl.draw_sphere_ex(pos, .07+.27*age, 5, 7, (218, 223, 228, int(66*(1-age))))
            if p.kind and not race.done:
                self.draw_smoke(race, dusk)
        finally:
            rl.rl_enable_backface_culling()
            rl.end_mode_3d()
            rl.rl_set_clip_planes(*clip)
            rl.end_texture_mode()
            rl.begin_mode_2d(ui.camera)
        tx = self.target.texture
        rl.draw_texture_pro(tx, (0, 0, tx.width, -tx.height), (0, 0, 1280, 720), (0, 0), 0, rl.WHITE)

    def close(self):
        for m in self.models:
            gl3d.free_model(m)
        rl.unload_texture(self.atlas)
        rl.unload_shader(self.shader)
        rl.unload_render_texture(self.target)
