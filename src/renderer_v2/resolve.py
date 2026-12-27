"""Reproject world history using the actual GL matrices, before optics and UI."""
import time
import pyray as rl
import gl3d
from . import shader


def _heat_plumes(vp, eye, direction):
    """Project the hot air just above each light. Radius is in screen heights."""
    fires = gl3d._wet_state.get("fires", ())
    plumes = []
    for i in range(0, len(fires), 4):
        x, y, z, power = fires[i:i+4]
        if not power:
            break
        y += .85
        depth = (x-eye.x)*direction.x + (y-eye.y)*direction.y + (z-eye.z)*direction.z
        if depth <= .25:
            continue
        clip = rl.quaternion_transform(rl.Vector4(x,y,z,1.), vp)
        scale = .5 / clip.w
        radius = (vp.m1**2 + vp.m5**2 + vp.m9**2)**.5 * scale * min(1.35, (1.7*power)**.5)
        if radius > .012:
            plumes.extend((.5+clip.x*scale, .5+clip.y*scale, depth, min(.65,radius)))
    return plumes + [0.] * (16-len(plumes))


class Resolve:
    def __init__(self):
        self.targets = []
        self.debug = 0
        self.meters = []
        self.meter_time = None
        self.field = None
        self.volume = rl.load_shader_from_memory(rl.ffi.NULL, shader("volume.frag"))
        if self.volume.id in (0,rl.rl_get_shader_id_default()):
            raise RuntimeError("V2 volume shader failed")
        self.vol_loc = {k:rl.get_shader_location(self.volume,k) for k in
                        ("eye","lightVP","primary","inverseVP","weather","bulbs[0]","atlas","depthTex","hasAtlas","showAtlas","slopes","apex[0]","beam[0]","tint[0]")}
        self.indirect = rl.load_shader_from_memory(rl.ffi.NULL, shader("indirect.frag"))
        if self.indirect.id in (0, rl.rl_get_shader_id_default()):
            raise RuntimeError("V2 indirect shader failed")
        self.ind_loc = {key: rl.get_shader_location(self.indirect, key) for key in
                        ("viewProjection", "inverseVP", "primary", "bulbs[0]", "pixel", "depthTex", "clipInfo")}
        self.last = None
        self.program = rl.load_shader_from_memory(rl.ffi.NULL, shader("resolve.frag"))
        if self.program.id in (0, rl.rl_get_shader_id_default()):
            raise RuntimeError("V2 resolve shader failed")
        self.loc = {key: rl.get_shader_location(self.program, key) for key in
                    ("previousFromCurrent", "clipInfo", "pixel", "depthTex", "historyTex", "indirectTex", "jitter", "motionTex", "useMotion", "useVolume", "diagnostic", "inverseVP",
                     "plumes[0]", "heatTime")}

    def release_targets(self):
        for target in self.targets:
            rl.unload_render_texture(target)
        self.targets.clear()
        if self.field is not None:
            rl.unload_render_texture(self.field)
            self.field = None
        self.last = None

    def exposure(self, source, make_target):
        if not self.meters:
            self.meter_shader = rl.load_shader_from_memory(rl.ffi.NULL, shader("exposure.frag"))
            if self.meter_shader.id in (0,rl.rl_get_shader_id_default()):
                raise RuntimeError("V2 exposure shader failed")
            self.meter_loc = {n:rl.get_shader_location(self.meter_shader,n) for n in ("previous","elapsed","stage")}
            self.meters = [make_target(1,1) for _ in range(2)]
            self.meter_grid = make_target(8, 6)
            self._stage0 = rl.ffi.new("int *", 0)
            self._stage1 = rl.ffi.new("int *", 1)
        now = time.perf_counter()
        if self.meter_time is None:
            rl.begin_texture_mode(self.meters[0])
            rl.clear_background(rl.WHITE)
            rl.end_texture_mode()
            self.meter_time = now
        dt = min(.1, now-self.meter_time)
        self.meter_time = now
        sh = self.meter_shader
        # Stage 0: parallel 8x6 tile reduction
        rl.begin_texture_mode(self.meter_grid)
        rl.rl_disable_color_blend()
        rl.begin_shader_mode(sh)
        rl.set_shader_value(sh, self.meter_loc["stage"], self._stage0, rl.SHADER_UNIFORM_INT)
        rl.draw_texture_pro(source, rl.Rectangle(0, 0, source.width, -source.height),
                            rl.Rectangle(0, 0, 8, 6), rl.Vector2(0, 0), 0., rl.WHITE)
        rl.end_shader_mode()
        rl.rl_enable_color_blend()
        rl.end_texture_mode()
        # Stage 1: final 48-tap 1x1 adaptation
        rl.begin_texture_mode(self.meters[1])
        rl.rl_disable_color_blend()
        rl.begin_shader_mode(sh)
        rl.set_shader_value(sh, self.meter_loc["stage"], self._stage1, rl.SHADER_UNIFORM_INT)
        gl3d._put(sh,self.meter_loc,"elapsed",rl.SHADER_UNIFORM_FLOAT,[dt])
        rl.set_shader_value_texture(sh,self.meter_loc["previous"],self.meters[0].texture)
        rl.draw_texture_rec(self.meter_grid.texture,rl.Rectangle(0,0,1,1),rl.Vector2(0,0),rl.WHITE)
        rl.end_shader_mode()
        rl.rl_enable_color_blend()
        rl.end_texture_mode()
        self.meters.reverse()
        return self.meters[0].texture

    def close(self):
        if self.meters:
            for target in self.meters:
                rl.unload_render_texture(target)
            rl.unload_render_texture(self.meter_grid)
            rl.unload_shader(self.meter_shader)
        self.release_targets()
        rl.unload_shader(self.program)
        rl.unload_shader(self.indirect)
        rl.unload_shader(self.volume)

    def run(self, source, depth, camera, make_target, output=None, jitter=(0.,0.), motion=None):
        w, h = source.texture.width, source.texture.height
        ow, oh = output or (w, h)
        if self.targets and self.size != (w,h,ow,oh):
            self.release_targets()
        if not self.targets:
            self.size = (w,h,ow,oh)
            for _ in range(2):
                rt = make_target(ow, oh)
                self.targets.append(rt)
                if rt.texture.format != rl.PIXELFORMAT_UNCOMPRESSED_R16G16B16A16:
                    self.release_targets()
                    raise RuntimeError("V2 requires a floating-point history target")
                rl.set_texture_filter(rt.texture, rl.TEXTURE_FILTER_BILINEAR)
                rl.set_texture_wrap(rt.texture, rl.TEXTURE_WRAP_CLAMP)
            # Pack the volume above AO to stay within rlgl's four auxiliary samplers.
            self.field = make_target(max(2,w//4*2), max(1,h//4)*3)
            rl.set_texture_filter(self.field.texture, rl.TEXTURE_FILTER_BILINEAR)
            rl.set_texture_wrap(self.field.texture, rl.TEXTURE_WRAP_CLAMP)
        current, previous = self.targets
        vp, planes, ortho, eye, direction, key, dark, rain = camera
        valid = False
        transform = rl.matrix_identity()
        if self.last is not None:
            old_vp, old_planes, _, old_eye, old_direction, old_key, old_dark, old_rain = self.last
            valid = (self.debug == self.last_debug and key == old_key and planes == old_planes and abs(dark-old_dark) < .08
                     and abs(rain-old_rain) < .12 and rl.vector3_distance(eye, old_eye) < 6
                     and rl.vector3_dot_product(direction, old_direction) > .94)
            if valid:
                transform = rl.matrix_multiply(rl.matrix_invert(vp), old_vp)
        sh, loc = self.indirect, self.ind_loc
        pixel = rl.ffi.new("float[2]", [1/w, 1/h])
        values = rl.ffi.new("float[4]", [*planes, float(ortho), float(valid)])
        depth_tex = rl.Texture(depth, w, h, 1, 19)
        src = rl.Rectangle(0, 0, w, -h)
        state = gl3d._sun_state
        rl.begin_texture_mode(self.field)
        rl.rl_disable_color_blend()
        rl.begin_shader_mode(sh)
        try:
            rl.set_shader_value_matrix(sh, loc["viewProjection"], vp)
            rl.set_shader_value_matrix(sh, loc["inverseVP"], rl.matrix_invert(vp))
            rl.set_shader_value(sh, loc["clipInfo"], values, rl.SHADER_UNIFORM_VEC4)
            rl.set_shader_value(sh, loc["pixel"], pixel, rl.SHADER_UNIFORM_VEC2)
            sun = rl.ffi.new("float[4]", [*state["L"], state["shd"][0]])
            rl.set_shader_value(sh, loc["primary"], sun, rl.SHADER_UNIFORM_VEC4)
            bulbs = [x for bulb in state.get("shadowLamps", ())[:4] for x in bulb] if state.get("farRadius") else []
            rl.set_shader_value_v(sh, loc["bulbs[0]"], rl.ffi.new("float[16]", bulbs), rl.SHADER_UNIFORM_VEC4, 4)
            rl.set_shader_value_texture(sh, loc["depthTex"], depth_tex)
            fw,fh = self.field.texture.width,self.field.texture.height//3
            dst = rl.Rectangle(0, fh, fw, 2*fh)
            rl.draw_texture_pro(source.texture, src, dst, rl.Vector2(0, 0), 0., rl.WHITE)
        finally:
            rl.end_shader_mode()
            rl.rl_enable_color_blend()
            rl.end_texture_mode()
        sh, loc = self.volume, self.vol_loc
        rl.begin_texture_mode(self.field)
        rl.rl_disable_color_blend()
        rl.begin_shader_mode(sh)
        try:
            sheltered = isinstance(key,tuple) and len(key)==6 and (key[3] or key[5])
            if (not ortho and not sheltered) or self.debug==7:
                wet = gl3d._wet_state
                has = bool(state.get("farRadius") and gl3d.SHADOW_TEX is not None)
                rl.set_shader_value(sh,loc["showAtlas"],rl.ffi.new("int *",int(self.debug==7)),rl.SHADER_UNIFORM_INT)
                rl.set_shader_value(sh,loc["hasAtlas"],rl.ffi.new("int *",int(has)),rl.SHADER_UNIFORM_INT)
                if has:
                    rl.set_shader_value_texture(sh,loc["atlas"],gl3d.SHADOW_TEX)
                    rl.set_shader_value_matrix(sh,loc["lightVP"],rl.Matrix(*state["vp"].ravel().tolist()))
                gl3d._put(sh,loc,"slopes",rl.SHADER_UNIFORM_VEC2,list(gl3d._lamp_state.get("slopes",(0.,0.))))
                for name,field in (("apex[0]","sa"),("beam[0]","sb"),("tint[0]","sc")):
                    beam = gl3d._lamp_state[field][:16] if has else []
                    rl.set_shader_value_v(sh,loc[name],rl.ffi.new("float[16]",beam),rl.SHADER_UNIFORM_VEC4,4)
                rl.set_shader_value_texture(sh,loc["depthTex"],depth_tex)
                rl.set_shader_value_matrix(sh,loc["inverseVP"],rl.matrix_invert(vp))
                rl.set_shader_value(sh,loc["primary"],sun,rl.SHADER_UNIFORM_VEC4)
                rl.set_shader_value(sh,loc["eye"],rl.ffi.new("float[3]",[eye.x,eye.y,eye.z]),rl.SHADER_UNIFORM_VEC3)
                params = [wet["haze"][0],rain,dark,wet["info"][3]]
                rl.set_shader_value(sh,loc["weather"],rl.ffi.new("float[4]",params),rl.SHADER_UNIFORM_VEC4)
                rl.set_shader_value_v(sh,loc["bulbs[0]"],rl.ffi.new("float[16]",bulbs),rl.SHADER_UNIFORM_VEC4,4)
                rl.draw_texture_pro(source.texture,src,rl.Rectangle(0,0,fw//2,fh),rl.Vector2(0,0),0.,rl.WHITE)
        finally:
            rl.end_shader_mode()
            rl.rl_enable_color_blend()
            rl.end_texture_mode()
        sh, loc = self.program, self.loc
        rl.begin_texture_mode(current)
        rl.rl_disable_color_blend()
        rl.begin_shader_mode(sh)
        try:
            rl.set_shader_value(sh,loc["diagnostic"],rl.ffi.new("int *",self.debug),rl.SHADER_UNIFORM_INT)
            if self.debug == 2:
                rl.set_shader_value_matrix(sh,loc["inverseVP"],rl.matrix_invert(vp))
            rl.set_shader_value(sh,loc["useVolume"],rl.ffi.new("int *",int((not ortho and not sheltered) or self.debug==7)),rl.SHADER_UNIFORM_INT)
            rl.set_shader_value_matrix(sh, loc["previousFromCurrent"], transform)
            plumes = _heat_plumes(vp, eye, direction)
            gl3d._put(sh, loc, "plumes[0]", rl.SHADER_UNIFORM_VEC4, plumes, 4)
            if plumes[3]:
                gl3d._put(sh, loc, "heatTime", rl.SHADER_UNIFORM_FLOAT, [gl3d._wet_state["info"][3]])
            rl.set_shader_value(sh, loc["jitter"], rl.ffi.new("float[2]", list(jitter)), rl.SHADER_UNIFORM_VEC2)
            rl.set_shader_value(sh, loc["pixel"], pixel, rl.SHADER_UNIFORM_VEC2)
            rl.set_shader_value(sh, loc["clipInfo"], values, rl.SHADER_UNIFORM_VEC4)
            rl.set_shader_value_texture(sh, loc["depthTex"], depth_tex)
            rl.set_shader_value_texture(sh, loc["indirectTex"], self.field.texture)
            rl.set_shader_value_texture(sh, loc["historyTex"], previous.texture)
            rl.set_shader_value(sh, loc["useMotion"], rl.ffi.new("int *", int(motion is not None)), rl.SHADER_UNIFORM_INT)
            if motion is not None:
                rl.set_shader_value_texture(sh, loc["motionTex"], motion)
            rl.draw_texture_pro(source.texture, src, rl.Rectangle(0, 0, ow, oh),
                                rl.Vector2(0, 0), 0.0, rl.WHITE)
        finally:
            rl.end_shader_mode()
            rl.rl_enable_color_blend()
            rl.end_texture_mode()
        # History diagnostics read only the prior alpha depth. Never reuse
        # diagnostic colour on returning to the scene.
        self.last = camera if self.debug in (0,6) else None
        self.last_debug = self.debug
        self.targets.reverse()
        return current
