"""Night lights without touching the scene's geometry: street lamps, headlights and tail lights are painted as soft
additive sprites into one small top-down texture around the view (the light map, 512 px, redrawn every frame: it is only
a few dozen sprites), and that texture is laid over the ground as a thin additive grid (one cheap textured pass, depth
tested so buildings and cars hide it).  Lamp bulbs are small depth-tested glows.  A second light pass only makes a few
building windows glow (windows.py-style shader below).  Nothing here depends on how many lights there are or on zoom:
the map always covers the view, so layers cannot pop in and out."""
import math

import numpy as np
import pyray as rl
import raylib as RL
import renderer_v2

V3 = rl.Vector3
SIZE = 512
GRID = 56                        # the finer grid follows slopes without light pools clipping through terrain
LIFT = 0.18                      # metres above the ground: just above the 0.16 m kerb tops (0.28 floated visibly over the asphalt)
WIN_R = 150.0                    # windows glow within this distance of the view centre (top-down); STREET_WIN_R in street view
STREET_WIN_R = 300.0             # the street view sees far down the street: all those facades get lit windows too
BUILDING_WIN_R = 2600.0          # full meshes and captured building LODs share one night-light fade
SKIP_MATS = (3, 6, 20, 21, 22, 23, 24)              # trees (leaf sprites are dark green: they glowed as windows), road surface meshes, shadow proxies and graffiti decals have no windows (the decal's transparent texels would glow as a lit pane)

def window_fraction(hour):
    """Evening peak, quiet hours after midnight and a smaller pre-dawn rise."""
    t = hour % 24
    if t < 12:
        t += 24
    if t <= 18 or t >= 31:
        return 0.
    for a, b, low, high in ((18, 21, 0., .68), (21, 27, .68, .09), (27, 29.5, .09, .34), (29.5, 31, .34, 0.)):
        if t <= b:
            u = (t - a) / (b - a)
            return low + (high - low) * u * u * (3 - 2 * u)


def window_phase(hour, day):
    """Keep the same night's pattern across midnight, with gradual room turnover from 21 to 05."""
    night = day - int(hour < 12)
    elapsed = hour + (24 if hour < 12 else 0) - 21
    return (night * .618033989) % 1., min(8., max(0., elapsed)) * .065


def _soft_tex():
    n = 128
    y, x = np.mgrid[0:n, 0:n]
    d = np.hypot((x + 0.5) / n * 2 - 1, (y + 0.5) / n * 2 - 1)
    v = np.clip(1.0 - d, 0.0, 1.0) ** 2
    px = np.zeros((n, n, 4), np.uint8)
    px[..., :3] = (v * 255)[..., None]
    px[..., 3] = 255
    img = rl.gen_image_color(n, n, rl.BLACK)
    rl.image_format(img, rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8)
    tex = rl.load_texture_from_image(img)
    rl.unload_image(img)
    rl.update_texture(tex, rl.ffi.new("unsigned char[]", px.tobytes()))
    rl.set_texture_filter(tex, rl.TEXTURE_FILTER_BILINEAR)
    rl.set_texture_wrap(tex, rl.TEXTURE_WRAP_CLAMP)
    return tex


# Static lamp centres. Expand to a camera-facing quad in view space.
BULB_VS = """#version 330
in vec3 vertexPosition;
in vec4 vertexColor;
in vec2 vertexTexCoord;
uniform mat4 matView, matProjection;
uniform vec2 focus;
out vec2 uv;
out float brightness;
void main(){
    brightness = vertexColor.a;
    uv = vertexTexCoord;
    vec2 delta = vertexPosition.xz - focus;
    vec4 p = matView * vec4(vertexPosition,1.);
    float radius = max(.5, length(p.xyz)*.012);
    p.xy += radius * (2.*uv-1.);
    gl_Position = dot(delta,delta) > 360.*360. ? vec4(2.,0.,0.,1.) : matProjection * p;
}"""
BULB_FS = """#version 330
uniform sampler2D texture0;
uniform vec4 colDiffuse;
in vec2 uv;
in float brightness;
out vec4 finalColor;
void main(){ finalColor = texture(texture0,uv)*colDiffuse*vec4(1.,1.,1.,brightness); }
"""


class LightMap:
    def __init__(self, world, streamer):
        self.w, self.st = world, streamer
        from present import _color_target
        self.rt = _color_target(SIZE, SIZE, hdr=False)
        rl.set_texture_filter(self.rt.texture, rl.TEXTURE_FILTER_BILINEAR)
        rl.set_texture_wrap(self.rt.texture, rl.TEXTURE_WRAP_CLAMP)
        self.soft = _soft_tex()
        self.sprites, self.bulbs = [], []
        self.ox = self.oz = 0.0
        self.span = 100.0
        self.cx = self.cz = 0.0
        self._overlay_model = None
        self._overlay_bounds = None
        self._strength = -1.0
        self._axis = np.arange(GRID + 1)
        i, j = np.meshgrid(self._axis[:-1], self._axis[:-1], indexing="ij")
        corner = (j * (GRID + 1) + i).ravel()
        opposite = corner + GRID + 2
        self._indices = np.column_stack((corner, corner + 1, opposite, corner, opposite, corner + GRID + 1)).astype(np.uint16)
        self._positions = np.empty(((GRID + 1) ** 2, 3), dtype=np.float32)
        self._uv = np.empty(((GRID + 1) ** 2, 2), dtype=np.float32)
        self._colors = np.full(((GRID + 1) ** 2, 4), 255, dtype=np.uint8)
        self.street = False
        self.bulb_model = None
        self.street_on = False

    # ------------------------------------------------------------ region + queue (before the frame's drawing starts)
    def begin(self, cam, rect, street):
        """The map covers the view: the visible rect (top-down) or 380 m forward-biased around the view (street view)."""
        if street:
            fx = cam.target.x - cam.position.x
            fz = cam.target.z - cam.position.z
            fl = math.hypot(fx, fz) or 1.0
            cx = cam.target.x + (fx / fl) * 55.0
            cz = cam.target.z + (fz / fl) * 55.0
            span = 380.0
        else:
            cx, cz = (rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2
            span = min(480.0, max(120.0, 1.25 * max(rect[2] - rect[0], rect[3] - rect[1])))
            span = round(span / 8.0) * 8.0
        step = span / GRID                                       # snap to the overlay grid cell: avoids rebuilding/uploading the 57x57 VBO every frame
        self.cx = round(cx / step) * step
        self.cz = round(cz / step) * step
        self.span = span
        self.ox, self.oz = self.cx - self.span / 2, self.cz - self.span / 2
        self.sprites, self.bulbs = [], []
        self.street = street

    def inside(self, x, z, pad=0.0):
        h = self.span / 2 + pad
        return abs(x - self.cx) < h and abs(z - self.cz) < h

    def pool(self, x, z, r, col, k):
        """A round pool of light (street lamp, tail light): radius r metres, peak strength k (0..1)."""
        self.sprites.append((x, z, 2 * r, 2 * r, 0.0, col, k))

    def spot(self, x, z, h, length, width, col, k):
        """A headlight beam on the ground: an ellipse starting at (x, z) and reaching length metres along heading h."""
        ca, sa = math.cos(h), math.sin(h)
        self.sprites.append((x + ca * length / 2, z + sa * length / 2, length, width, math.degrees(h), col, k))

    def street_bulbs(self, positions, levels, key, fallen):
        if self.bulb_model is None:
            import gl3d
            count = len(positions)
            uv = np.tile(np.array([[0,0],[1,0],[1,1],[0,0],[1,1],[0,1]], np.float32), (count,1))
            self.bulb_colors = np.full((count,6,4),255,np.uint8)
            self.bulb_key, self.bulb_fallen = None, fallen
            self.bulb_model = gl3d.make_model(np.repeat(positions,6,axis=0), uv, self.bulb_colors.reshape(-1,4))
            gl3d.set_texture(self.bulb_model, self.soft)
            shader = rl.load_shader_from_memory(BULB_VS, BULB_FS)
            self.bulb_model.materials[0].shader = shader
            self.bulb_focus = rl.get_shader_location(shader, "focus")
        mesh = self.bulb_model.meshes[0]
        if self.bulb_fallen != fallen:
            vertices = np.repeat(positions,6,axis=0)
            RL.UpdateMeshBuffer(mesh, 0, rl.ffi.from_buffer(vertices), vertices.nbytes, 0)
            self.bulb_fallen, self.bulb_key = fallen, None
        if self.bulb_key != key:
            self.bulb_colors[:,:,3] = 255*levels[:,None]
            RL.UpdateMeshBuffer(mesh, 3, rl.ffi.from_buffer(self.bulb_colors), self.bulb_colors.nbytes, 0)
            self.bulb_key = key

    def bulb(self, x, y, z, col):
        self.bulbs.append((x, y, z, col))

    # ------------------------------------------------------------ draw: texture first (outside any texture mode)
    def render(self):
        rl.begin_texture_mode(self.rt)
        rl.clear_background(rl.Color(0, 0, 0, 255))
        rl.begin_mode_2d(rl.Camera2D(rl.Vector2(0, 0), rl.Vector2(self.ox, self.oz), 0.0, SIZE / self.span))
        rl.begin_blend_mode(rl.BLEND_ADDITIVE)
        src = rl.Rectangle(0, 0, 128, 128)
        try:
            for x, z, ln, wd, deg, col, k in self.sprites:
                rl.draw_texture_pro(self.soft, src, rl.Rectangle(x, z, ln, wd), rl.Vector2(ln / 2, wd / 2), deg,
                                    rl.Color(col[0], col[1], col[2], int(255 * min(1.0, k))))
        finally:
            rl.end_blend_mode()
            rl.end_mode_2d()
            rl.end_texture_mode()

    # ------------------------------------------------------------ draw: overlay (inside the scene's render target, after the night tint)
    def _update_overlay(self, dark):
        bounds = (self.ox, self.oz, self.span)
        strength = min(1.0, dark * 1.5)
        geometry_changed = self._overlay_bounds != bounds
        if geometry_changed:
            xs = self.ox + self._axis * (self.span / GRID)
            zs = self.oz + self._axis * (self.span / GRID)
            x, z = np.meshgrid(xs, zs)
            xf, zf = x.ravel(), z.ravel()
            self._positions[:, 0] = xf
            ground = self.w.th_v(x, z).ravel() if self.w.hilly else np.zeros(x.size, np.float32)
            if self.w.dgrid:
                if hasattr(self.w, "apply_deck_heights"):
                    self.w.apply_deck_heights(xf, zf, ground)
                else:
                    for i, (px, pz) in enumerate(zip(xf, zf)):
                        deck = self.w.deck_h(float(px), float(pz))
                        if deck is not None and deck > ground[i]:
                            ground[i] = deck
            self._positions[:, 1] = ground + LIFT
            self._positions[:, 2] = zf
            self._uv[:, 0] = (xf - self.ox) / self.span
            self._uv[:, 1] = 1.0 - (zf - self.oz) / self.span
            radius = np.maximum(np.abs(xf - self.cx), np.abs(zf - self.cz)) / (self.span / 2)
            self._fade = 1.0 - np.clip((radius - 0.75) / 0.25, 0.0, 1.0)
            self._overlay_bounds = bounds
        if geometry_changed or self._strength != strength:
            self._colors[:, 3] = 255 * strength * self._fade
            self._strength = strength
            if self._overlay_model is not None:
                mesh = self._overlay_model.meshes[0]
                from renderer_v2.native import orphan_mesh_vbo
                if geometry_changed:
                    if not orphan_mesh_vbo(mesh, 0, self._positions, self._positions.nbytes):
                        RL.UpdateMeshBuffer(mesh, 0, rl.ffi.from_buffer(self._positions), self._positions.nbytes, 0)
                    if not orphan_mesh_vbo(mesh, 1, self._uv, self._uv.nbytes):
                        RL.UpdateMeshBuffer(mesh, 1, rl.ffi.from_buffer(self._uv), self._uv.nbytes, 0)
                if not orphan_mesh_vbo(mesh, 3, self._colors, self._colors.nbytes):
                    RL.UpdateMeshBuffer(mesh, 3, rl.ffi.from_buffer(self._colors), self._colors.nbytes, 0)
        if self._overlay_model is None:
            mesh = rl.Mesh()
            mesh.vertexCount = len(self._positions)
            mesh.triangleCount = self._indices.size // 3
            mesh.vertices = rl.ffi.from_buffer("float[]", self._positions)
            mesh.texcoords = rl.ffi.from_buffer("float[]", self._uv)
            mesh.colors = rl.ffi.from_buffer("unsigned char[]", self._colors)
            mesh.indices = rl.ffi.cast("unsigned short *", rl.mem_alloc(self._indices.nbytes))
            rl.ffi.memmove(mesh.indices, rl.ffi.from_buffer(self._indices), self._indices.nbytes)
            rl.upload_mesh(rl.ffi.addressof(mesh), True)
            # DrawMesh uses the retained raylib-owned index pointer to select indexed drawing.
            mesh.vertices = mesh.texcoords = mesh.colors = rl.ffi.NULL
            self._overlay_model = rl.load_model_from_mesh(mesh)
            self._overlay_model.materials[0].maps[0].texture = self.rt.texture

    def close(self):
        if self.bulb_model is not None:
            rl.unload_shader(self.bulb_model.materials[0].shader)
            rl.unload_model(self.bulb_model)
        if self._overlay_model is not None:
            rl.unload_model(self._overlay_model)
        rl.unload_texture(self.soft)
        rl.unload_render_texture(self.rt)

    def overlay(self, cam, dark):
        self._update_overlay(dark)
        rl.begin_mode_3d(cam)
        try:
            rl.rl_disable_backface_culling()
            rl.rl_enable_depth_test()
            rl.rl_disable_depth_mask()
            # Light multiplies the already-lit ground (dst*(1+light)) so asphalt texture, paint and kerbs keep their detail;
            # a flat additive layer lifted dark asphalt into a grey haze.  Three passes = dst*(1+l)^3: a lamp pool is clearly bright.
            rl.rl_set_blend_factors_separate(0x0306, 1, 0, 1, 0x8006, 0x8006)       # DST_COLOR, ONE
            rl.begin_blend_mode(rl.BLEND_CUSTOM_SEPARATE)
            for _ in range(3):
                rl.draw_model(self._overlay_model, V3(0, 0, 0), 1.0, rl.WHITE)
            rl.end_blend_mode()
            rl.begin_blend_mode(rl.BLEND_ADDITIVE)
            rl.draw_model(self._overlay_model, V3(0, 0, 0), 1.0, rl.Color(255, 255, 255, 40))   # faint tint only: colour cast, no veil
            if self.street_on and self.street and self.bulb_model is not None:
                focus = rl.ffi.new("float[2]", [cam.target.x,cam.target.z])
                rl.set_shader_value(self.bulb_model.materials[0].shader, self.bulb_focus, focus, rl.SHADER_UNIFORM_VEC2)
                rl.draw_model(self.bulb_model, V3(0,0,0), 1., rl.Color(255,215,140,int(255*min(1.,dark*1.5))))
                rl.end_blend_mode()
                return
            RL.rlSetTexture(self.soft.id)
            RL.rlBegin(RL.RL_QUADS)
            p, q = cam.position, cam.target
            px0, py0, pz0 = p.x, p.y, p.z
            fx_, fy_, fz_ = q.x - px0, q.y - py0, q.z - pz0
            fl = math.sqrt(fx_ * fx_ + fy_ * fy_ + fz_ * fz_) or 1.0
            fx_, fy_, fz_ = fx_ / fl, fy_ / fl, fz_ / fl
            rx, rz = fz_, -fx_                                              # right = forward x up
            rn = math.hypot(rx, rz) or 1.0
            rx, rz = rx / rn, rz / rn
            ux, uy, uz = -fy_ * rz, fx_ * rz - fz_ * rx, fy_ * rx           # up = right x forward
            un = math.sqrt(ux * ux + uy * uy + uz * uz) or 1.0
            ux, uy, uz = ux / un, uy / un, uz / un
            alpha = int(255 * min(1.0, dark * 1.5))
            tc = RL.rlTexCoord2f
            v3 = RL.rlVertex3f
            c4 = RL.rlColor4ub
            sqrt = math.sqrt
            for x, y, z, col in self.bulbs:
                dx, dy, dz = x - px0, y - py0, z - pz0
                if dx * fx_ + dy * fy_ + dz * fz_ <= 0.0:
                    continue
                d = sqrt(dx * dx + dy * dy + dz * dz)
                s = d * 0.012
                if s < 0.5:
                    s = 0.5
                rxs, rzs = rx * s, rz * s
                uxs, uys, uzs = ux * s, uy * s, uz * s
                c4(col[0], col[1], col[2], alpha)
                tc(0.0, 0.0); v3(x - rxs - uxs, y - uys, z - rzs - uzs)
                tc(1.0, 0.0); v3(x + rxs - uxs, y - uys, z + rzs - uzs)
                tc(1.0, 1.0); v3(x + rxs + uxs, y + uys, z + rzs + uzs)
                tc(0.0, 1.0); v3(x - rxs + uxs, y + uys, z - rzs + uzs)
            RL.rlEnd()
            RL.rlSetTexture(0)
            rl.end_blend_mode()
        finally:
            rl.rl_enable_depth_mask()
            rl.end_mode_3d()

    def windows(self, cam, dark, frustum=None, hour=22.0, day=0):
        return  # Emission belongs to the visible surface in facade.glsl.
