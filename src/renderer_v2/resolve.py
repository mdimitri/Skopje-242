"""Reproject world history using the actual GL matrices, before optics and UI."""
import pyray as rl
from . import shader


class Resolve:
    def __init__(self):
        self.targets = []
        self.last = None
        self.program = rl.load_shader_from_memory(rl.ffi.NULL, shader("resolve.frag"))
        if self.program.id in (0, rl.rl_get_shader_id_default()):
            raise RuntimeError("V2 resolve shader failed")
        self.loc = {key: rl.get_shader_location(self.program, key) for key in
                    ("previousFromCurrent", "clipInfo", "pixel", "depthTex", "historyTex")}

    def release_targets(self):
        for target in self.targets:
            rl.unload_render_texture(target)
        self.targets.clear()
        self.last = None

    def close(self):
        self.release_targets()
        rl.unload_shader(self.program)

    def run(self, source, depth, camera, make_target):
        w, h = source.texture.width, source.texture.height
        if self.targets and (w, h) != (self.targets[0].texture.width, self.targets[0].texture.height):
            self.release_targets()
        if not self.targets:
            for _ in range(2):
                rt = make_target(w, h)
                self.targets.append(rt)
                if rt.texture.format != rl.PIXELFORMAT_UNCOMPRESSED_R16G16B16A16:
                    self.release_targets()
                    raise RuntimeError("V2 requires a floating-point history target")
                rl.set_texture_filter(rt.texture, rl.TEXTURE_FILTER_BILINEAR)
                rl.set_texture_wrap(rt.texture, rl.TEXTURE_WRAP_CLAMP)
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
        sh, loc = self.program, self.loc
        rl.begin_texture_mode(current)
        rl.rl_disable_color_blend()
        rl.begin_shader_mode(sh)
        try:
            rl.set_shader_value_matrix(sh, loc["previousFromCurrent"], transform)
            rl.set_shader_value(sh, loc["pixel"], rl.ffi.new("float[2]", [1/w, 1/h]), rl.SHADER_UNIFORM_VEC2)
            values = rl.ffi.new("float[4]", [*planes, float(ortho), float(valid)])
            rl.set_shader_value(sh, loc["clipInfo"], values, rl.SHADER_UNIFORM_VEC4)
            rl.set_shader_value_texture(sh, loc["depthTex"], rl.Texture(depth, w, h, 1, 19))
            rl.set_shader_value_texture(sh, loc["historyTex"], previous.texture)
            rl.draw_texture_pro(source.texture, rl.Rectangle(0, 0, w, -h), rl.Rectangle(0, 0, w, h),
                                rl.Vector2(0, 0), 0.0, rl.WHITE)
        finally:
            rl.end_shader_mode()
            rl.rl_enable_color_blend()
            rl.end_texture_mode()
        self.last = camera
        self.targets.reverse()
        return current
