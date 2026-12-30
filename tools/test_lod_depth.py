"""Depth ordering of thin parallel surfaces far from the world origin."""
import numpy as np
from test_building_lod import rl, pixels
import gl3d


def errors(rt, vertex):
    shader = rl.load_shader_from_memory(vertex, """#version 330
in vec4 fragColor;
out vec4 finalColor;
void main(){finalColor=fragColor;}""")
    assert shader.id != rl.rl_get_shader_id_default()
    center = np.array([6890.,230.,-5210.])
    normal = np.array([.6,0.,.8])
    side = np.array([.8,0.,-.6])
    quad = np.array([center + x*side + [0,y,0] for x,y in
                     ((-16,-16),(16,-16),(16,16),(-16,-16),(16,16),(-16,16))])
    colors = np.repeat([[0,255,0,255],[255,0,0,255]],6,axis=0)
    # Draw the front (green) first, with a red plane 1 cm behind it.
    model = gl3d.make_model(np.vstack((quad+normal*.01,quad)),np.zeros((12,2)),colors)
    model.materials[0].shader = shader
    bad = []
    try:
        for i in range(24):
            eye = center+normal*65+side*(i*.13-1.5)
            cam = rl.Camera3D(rl.Vector3(*eye),rl.Vector3(*center),rl.Vector3(0,1,0),35.,0)
            rl.begin_texture_mode(rt)
            rl.clear_background(rl.BLACK)
            rl.begin_mode_3d(cam)
            rl.rl_disable_backface_culling()
            rl.draw_mesh(model.meshes[0],model.materials[0],rl.matrix_identity())
            rl.end_mode_3d()
            rl.end_texture_mode()
            image = pixels(rt)[32:96,32:96,:3]
            assert np.all(image.sum(2)>0)
            bad.append(np.count_nonzero(image[:,:,0]))
    finally:
        gl3d.free_model(model)
        rl.unload_shader(shader)
    return sum(bad)


if __name__=="__main__":
    rl.set_trace_log_level(rl.LOG_WARNING)
    rl.set_config_flags(rl.FLAG_WINDOW_HIDDEN)
    rl.init_window(128,128,"City depth")
    rl.rl_set_clip_planes(.13,32000.)
    rt = rl.load_render_texture(128,128)
    old = """#version 330
in vec3 vertexPosition; in vec4 vertexColor;
uniform mat4 mvp;
out vec4 fragColor;
void main(){fragColor=vertexColor; gl_Position=mvp*vec4(vertexPosition,1.);}"""
    before, after = errors(rt,old), errors(rt,gl3d.DETAIL_VS)
    print("rear pixels",before,after)
    rl.unload_render_texture(rt)
    rl.close_window()
    assert after==0
