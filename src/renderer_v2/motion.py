"""Rigid motion and matching pose-vertex reprojection in the main view."""
import pyray as rl
import sys
from frame_native import install
import raylib as RL
from frame_native import bind_graphics

driver = bind_graphics(RL)


# Invalidate borrowed VBOs before raylib frees their owning model.
LIVE = {}
TOPOLOGY = {}
CHANGED = set()                 # VAOs whose vertices were rewritten in place since shadows.py copied them


def vertex(source):
    return source.replace("void main(){", """
layout(location=7) in vec3 previousVertex;
uniform int deform;
out vec3 previousLocal;
void main(){
    previousLocal=deform==1 ? previousVertex : vertexPosition;
""", 1)


def outputs(source, cars=False):
    # Both the vehicle and actor shaders expose the original local vertex position.
    extra = "uniform int carBatch; in vec4 carPrevious;" if cars else ""
    old = "previousObject*vec4(previousLocal,1.)"
    if cars:
        old = "carBatch!=0 ? carPrevious : " + old
    source = source.replace("out vec4 finalColor;", """
layout(location=0) out vec4 finalColor;
layout(location=1) out vec4 motion;
uniform mat4 previousObject;
in vec3 previousLocal;
""" + extra, 1)
    return source.replace("void main(){", """void main(){
    vec4 old=""" + old + """;
    motion=old.w>.01 ? vec4(old.xy/old.w*.5+.5,old.w,1.) : vec4(0.,0.,-1.,1.);
""", 1)


class Motion:
    def __init__(self, vectors=True):
        self.vectors = vectors
        self.retired = []
        self.current = {}
        self.locations = {}
        self.zero = rl.Matrix()

    def release_retired(self):
        # A dent rebuild can replace a body immediately before this frame's draw.
        # Its previous position stream remains valid until the last draw is issued.
        import gl3d
        for model in self.retired:
            gl3d.free_model(model)
        self.retired.clear()

    def begin(self, vp):
        self.previous, self.current = self.current, {}
        self.vp = vp
        self.parts = {}

    def begin_pass(self):
        if driver and self.vectors and hasattr(driver, "begin_motion"):
            driver.begin_motion()

    def end_pass(self):
        if driver and hasattr(driver, "end_motion"):
            driver.end_motion()

    def draw(self, mesh, material, transform, key, pose):
        vao = mesh.vaoId
        generation = LIVE.setdefault(vao, object())
        matrix = rl.ffi.new("Matrix *", transform)[0]
        self.parts[key] = (vao, generation, mesh, matrix)
        if not self.vectors:
            if driver:
                driver.actor(mesh,material,matrix)
            else:
                RL.DrawMesh(mesh,material,transform)
            return
        shader = material.shader
        if shader.id not in self.locations:
            self.locations[shader.id] = (rl.get_shader_location(shader,"previousObject"),
                                         rl.get_shader_location(shader,"deform"))
        loc, deform = self.locations[shader.id]
        if loc < 0:
            if driver:
                driver.actor(mesh,material,matrix)
            else:
                RL.DrawMesh(mesh,material,transform)
            return
        old = self.previous.get(key)
        topology = TOPOLOGY.get(vao)
        self.current[key] = (pose, RL.MatrixMultiply(transform, self.vp), vao, generation, topology, mesh.vboId[0])
        same = old and old[0] == pose and old[2] == vao and old[3] is generation
        morph = (old and not same and topology is not None and topology == old[4]
                 and LIVE.get(old[2]) is old[3] and deform >= 0)
        previous = old[1] if same or morph else self.zero
        if driver:
            driver.actor(mesh,material,matrix,loc,previous,deform if morph else -1,old[5] if morph else 0)
            return
        if morph:
            rl.rl_enable_vertex_array(vao)
            rl.rl_enable_vertex_buffer(old[5])
            rl.rl_set_vertex_attribute(7,3,rl.RL_FLOAT,False,0,0)
            rl.rl_enable_vertex_attribute(7)
            rl.rl_disable_vertex_buffer()
            rl.rl_disable_vertex_array()
            rl.set_shader_value(shader,deform,rl.ffi.new("int *",1),rl.SHADER_UNIFORM_INT)
        try:
            RL.SetShaderValueMatrix(shader, loc, previous)
            RL.rlActiveDrawBuffers(2)
            try:
                RL.DrawMesh(mesh,material,transform)
            finally:
                RL.rlActiveDrawBuffers(1)
        finally:
            if morph:
                rl.set_shader_value(shader,deform,rl.ffi.new("int *",0),rl.SHADER_UNIFORM_INT)
                rl.rl_enable_vertex_array(vao)
                # Disabled attributes still retain a reference to their VBO.
                rl.rl_enable_vertex_buffer(mesh.vboId[0])
                rl.rl_set_vertex_attribute(7,3,rl.RL_FLOAT,False,0,0)
                rl.rl_disable_vertex_buffer()
                rl.rl_disable_vertex_attribute(7)
                rl.rl_disable_vertex_array()


install(sys.modules[__name__], Motion)
