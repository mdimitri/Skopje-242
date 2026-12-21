"""Per-draw motion for rigid vehicles and character roots, in the main view only."""
import pyray as rl


def outputs(source):
    # Both the vehicle and actor shaders expose the original local vertex position.
    source = source.replace("out vec4 finalColor;", """
layout(location=0) out vec4 finalColor;
layout(location=1) out vec4 motion;
uniform mat4 previousObject;
""", 1)
    return source.replace("void main(){", """void main(){
    vec4 old=previousObject*vec4(localPos,1.);
    motion=old.w>.01 ? vec4(old.xy/old.w*.5+.5,old.w,1.) : vec4(0.,0.,-1.,1.);
""", 1)


class Motion:
    def __init__(self):
        self.current = {}
        self.locations = {}
        self.zero = rl.Matrix()

    def begin(self, vp):
        self.previous, self.current = self.current, {}
        self.vp = vp

    def draw(self, mesh, material, transform, key, pose):
        shader = material.shader
        if shader.id not in self.locations:
            self.locations[shader.id] = rl.get_shader_location(shader,"previousObject")
        loc = self.locations[shader.id]
        if loc < 0:
            rl.draw_mesh(mesh,material,transform)
            return
        old = self.previous.get(key)
        self.current[key] = (pose, rl.matrix_multiply(transform, self.vp))
        # Poses are independent generated meshes. Reject pose/topology changes rather
        # than treating a new hand or wheel as a point on the preceding surface.
        previous = old[1] if old and old[0] == pose else self.zero
        rl.set_shader_value_matrix(shader, loc, previous)
        rl.rl_active_draw_buffers(2)
        try:
            rl.draw_mesh(mesh,material,transform)
        finally:
            rl.rl_active_draw_buffers(1)
