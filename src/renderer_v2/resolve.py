"""Reproject world history using the actual GL matrices, before optics and UI."""
import pyray as rl
import gl3d
from . import shader


class Resolve:
    def __init__(self):
        self.targets = []
        self.field = None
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
                    ("previousFromCurrent", "clipInfo", "pixel", "depthTex", "historyTex", "indirectTex", "jitter", "motionTex", "useMotion")}

    def release_targets(self):
        for target in self.targets:
            rl.unload_render_texture(target)
        self.targets.clear()
        if self.field is not None:
            rl.unload_render_texture(self.field)
            self.field = None
        self.last = None

    def close(self):
        self.release_targets()
        rl.unload_shader(self.program)
        rl.unload_shader(self.indirect)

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
            self.field = make_target(max(1,w//2), max(1,h//2))
            rl.set_texture_wrap(self.field.texture, rl.TEXTURE_WRAP_CLAMP)
        current, previous = self.targets
        vp, planes, ortho, eye, direction, key, dark, rain = camera
        valid = False
        transform = rl.matrix_identity()
        if self.last is not None:
            old_vp, old_planes, _, old_eye, old_direction, old_key, old_dark, old_rain = self.last
            valid = (key == old_key and planes == old_planes and abs(dark-old_dark) < .08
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
            bulbs = [x for bulb in state.get("shadowLamps", ()) for x in bulb] if state.get("farRadius") else []
            rl.set_shader_value_v(sh, loc["bulbs[0]"], rl.ffi.new("float[16]", bulbs), rl.SHADER_UNIFORM_VEC4, 4)
            rl.set_shader_value_texture(sh, loc["depthTex"], depth_tex)
            dst = rl.Rectangle(0, 0, self.field.texture.width, self.field.texture.height)
            rl.draw_texture_pro(source.texture, src, dst, rl.Vector2(0, 0), 0., rl.WHITE)
        finally:
            rl.end_shader_mode()
            rl.rl_enable_color_blend()
            rl.end_texture_mode()
        sh, loc = self.program, self.loc
        rl.begin_texture_mode(current)
        rl.rl_disable_color_blend()
        rl.begin_shader_mode(sh)
        try:
            rl.set_shader_value_matrix(sh, loc["previousFromCurrent"], transform)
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
        self.last = camera
        self.targets.reverse()
        return current
