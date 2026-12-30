"""Shared material texture. Rows 0–539 hold RGBD, 540–699 hold the probe, 700+ hold sky moments followed by the old probe."""
import math
import pyray as rl
import gl3d

from . import shader
from .irradiance import SIZE, HEIGHTS, PLANES

# Direction and up, in the same order used by probeRay.
FACES = (((1,0,0),(0,1,0)),((-1,0,0),(0,1,0)),((0,1,0),(0,0,1)),
         ((0,-1,0),(0,0,-1)),((0,0,1),(0,1,0)),((0,0,-1),(0,1,0)))


class Reflections:
    def __init__(self, make_target, make_color_target=None):
        from farview import VS
        color_fn = (lambda w, h: make_color_target(w, h, hdr=True)) if make_color_target is not None else make_target
        self.target = color_fn(960, 860+SIZE*len(HEIGHTS)*PLANES)
        self.pitch = 0.
        self.stage = make_target(960, 160)
        self.program = rl.load_shader_from_memory(VS,shader("probe.frag")+"\n"+shader("shell.glsl"))
        if self.program.id in (0,rl.rl_get_shader_id_default()):
            raise RuntimeError("reflection probe shader failed")
        self.loc = {key:rl.get_shader_location(self.program,key) for key in ("origin","light","weather")}
        self.material = rl.load_material_default()
        self.material.shader = self.program
        self.face = 0
        self.active = self.old = None
        self.blend = 1.
        self.previous = None
        gl3d.REFLECTION_TEX = self.target.texture
        rl.set_texture_filter(self.target.texture, rl.TEXTURE_FILTER_BILINEAR)
        rl.set_texture_wrap(self.target.texture, rl.TEXTURE_WRAP_CLAMP)

    def install_sky(self, field, pitch):
        if self.target.texture.format == rl.PIXELFORMAT_UNCOMPRESSED_R16G16B16A16:
            rect = rl.Rectangle(0,700,SIZE,SIZE*len(HEIGHTS)*PLANES)
            rl.update_texture_rec(self.target.texture,rect,rl.ffi.cast("void *",field.ctypes.data))
            self.pitch = pitch

    def _probe(self, city, eye, dark):
        # A turn never invalidates a world-space probe. Keep the old six faces
        # while drawing the new one at a fixed origin over six frames.
        pos = (eye.x, eye.y, eye.z)
        self.blend = min(1., self.blend + 1./6.)
        if self.face == 0:
            light = [*gl3d._sun_state["L"],gl3d._sun_state["shd"][0]]
            if (self.active and math.dist(pos,self.active[:3])<1.6 and abs(dark-self.active[3])<.025
                    and math.dist(light,self.light)<.025):
                return
            if self.active:
                self._publish(0)  # preserve previous complete cube in the top strip
            self.anchor = (*pos,dark)
            self.light = light
            s = city.w.chunk
            self.keys = tuple((i,j) for i in range(math.floor((eye.x-250)/s),math.floor((eye.x+250)/s)+1)
                              for j in range(math.floor((eye.z-250)/s),math.floor((eye.z+250)/s)+1)
                              if (i,j) in city.roots)
        x,y,z,d = self.anchor
        direction, up = FACES[self.face]
        cam = rl.Camera3D(rl.Vector3(x,y,z),rl.Vector3(x+direction[0],y+direction[1],z+direction[2]),
                          rl.Vector3(*up),90.,rl.CAMERA_PERSPECTIVE)
        rl.begin_texture_mode(self.stage)
        rl.rl_enable_scissor_test()
        rl.rl_scissor(self.face*160,0,160,160)
        rl.rl_viewport(self.face*160,0,160,160)
        rl.clear_background(rl.BLANK)
        rl.begin_mode_3d(cam)
        rl.rl_disable_color_blend()
        try:
            rl.rl_disable_backface_culling()
            rl.rl_set_matrix_projection(rl.matrix_perspective(math.pi*.5,1.,.25,250.))
            gl3d._put(self.program,self.loc,"origin",rl.SHADER_UNIFORM_VEC3,[x,y,z])
            gl3d._put(self.program,self.loc,"light",rl.SHADER_UNIFORM_VEC4,self.light)
            gl3d._put(self.program,self.loc,"weather",rl.SHADER_UNIFORM_VEC4,[d,float(getattr(city,"shells",False)),0.,0.])
            if city.tex is not None:
                self.material.maps[0].texture=city.tex
            keys = self.keys
            if hasattr(city, "draw_roots"):
                city.draw_roots(keys, self.material)
            else:
                for key in keys:
                    rl.draw_mesh(city.roots[key].meshes[0], self.material, rl.matrix_identity())
        finally:
            rl.rl_enable_color_blend()
            rl.end_mode_3d()
            rl.rl_disable_scissor_test()
            rl.end_texture_mode()
        self.face = (self.face+1)%6
        if not self.face:
            self._publish(self.target.texture.height-700)
            self.old, self.active = self.active, self.anchor
            self.blend = 0. if self.old and math.dist(self.old[:3],self.active[:3])<16. else 1.

    def _publish(self, y):
        rl.begin_texture_mode(self.target)
        rl.rl_disable_color_blend()
        rl.draw_texture_rec(self.stage.texture,rl.Rectangle(0,0,960,-160),rl.Vector2(0,y),rl.WHITE)
        rl.rl_draw_render_batch_active()
        rl.rl_enable_color_blend()
        rl.end_texture_mode()

    def prepare(self, camera, key, city=None, dark=0.):
        previous = self.previous
        eye = camera.position
        if city is not None:
            self._probe(city,eye,dark)
        else:
            self.active = self.old = None
            self.face = 0
        probe = [*self.active[:3],1.] if self.active and math.dist((eye.x,eye.y,eye.z),self.active[:3])<32 else [0.]*4
        direction = rl.vector3_normalize(rl.vector3_subtract(camera.target, eye))
        valid = (previous is not None and not previous[2] and key == previous[5]
                 and rl.vector3_distance(eye, previous[3]) < 4.
                 and rl.vector3_dot_product(direction, previous[4]) > .96)
        values = [previous[3].x, previous[3].y, previous[3].z, 1.] if valid else [0.]*4
        old = [*self.old[:3],1.-self.blend] if self.old else [0.]*4
        for sh, loc in gl3d._sun_shaders:
            gl3d._put(sh,loc,"skyPitch",rl.SHADER_UNIFORM_FLOAT,[self.pitch])
            gl3d._put(sh, loc, "oldProbe", rl.SHADER_UNIFORM_VEC4, old)
            gl3d._put(sh, loc, "probeCenter", rl.SHADER_UNIFORM_VEC4, probe)
            if loc.get("reflectionEye", -1) >= 0:
                gl3d._put(sh, loc, "reflectionEye", rl.SHADER_UNIFORM_VEC4, values)
                if valid:
                    rl.set_shader_value_matrix(sh, loc["reflectionVP"], previous[0])

    def capture(self, source, camera):
        self.previous = camera
        rl.begin_texture_mode(self.target)
        rl.rl_disable_color_blend()
        try:
            src = rl.Rectangle(0, 0, source.width, -source.height)
            dst = rl.Rectangle(0, self.target.texture.height-540, 960, 540)
            rl.draw_texture_pro(source, src, dst, rl.Vector2(0, 0), 0., rl.WHITE)
            rl.rl_draw_render_batch_active()
        finally:
            rl.rl_enable_color_blend()
            rl.end_texture_mode()

    def close(self):
        gl3d.REFLECTION_TEX = None
        rl.unload_render_texture(self.target)
        rl.unload_render_texture(self.stage)
        self.material.maps[0].texture = rl.Texture()
        rl.unload_material(self.material)
