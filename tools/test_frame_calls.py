"""Compare the frame-thread ABI with unmodified raylib on a real GL target."""
import os
import numpy as np
from test_building_lod import pixels, rl
import fastrl  # installs the game's actual entry points
import frame_native
from frame_calls import CALLS
import raylib as api


def check():
    raw = api.rl
    if frame_native.driver and os.environ.get("SK242_FRAME_CALLS","1") != "0":
        for name in CALLS:
            assert getattr(api, name) is not getattr(raw, name), name
    shader = rl.load_shader_from_memory(rl.ffi.NULL, """#version 330
        in vec2 fragTexCoord;
        in vec4 fragColor;
        out vec4 finalColor;
        uniform vec4 tint, accent;
        uniform mat4 pose;
        void main(){finalColor = fragColor * (pose * tint + accent * fragTexCoord.x);}
    """)
    tint = rl.get_shader_location(shader,"tint")
    accent = rl.get_shader_location(shader,"accent")
    pose = rl.get_shader_location(shader,"pose")
    assert min(tint,accent,pose) >= 0
    font = rl.get_font_default()
    model = rl.load_model_from_mesh(rl.gen_mesh_cube(.7,.5,.5))
    target = rl.load_render_texture(512,320)
    cam = rl.Camera3D(rl.Vector3(0,1.3,4),rl.Vector3(),rl.Vector3(0,1,0),45.,0)
    ident = rl.matrix_identity()
    rot = rl.matrix_rotate_z(.23)
    data = rl.ffi.new("float[]",[.2,.3,.5,1.])
    extra = rl.ffi.new("float[]",[.2,.2,.1,0.])

    from render import _wheel_mat
    wheel = _wheel_mat(ident,.38,.14,.25,-.2,-.37)
    assert type(wheel) is tuple
    def render(lib):
        transform = lib.MatrixMultiply(rot, wheel)
        transform = lib.MatrixMultiply(wheel, transform)
        lib.BeginTextureMode(target)
        lib.rlActiveDrawBuffers(1)
        rl.clear_background(rl.BLACK)
        rl.begin_mode_3d(cam)
        lib.DrawModel(model,(-1.,0.,0.),1.,rl.SKYBLUE)
        lib.DrawModelEx(model,(1.,0.,0.),(0.,1.,0.),15.,(.8,.9,.8),rl.YELLOW)
        lib.DrawMesh(model.meshes[0],model.materials[0],transform)
        lib.DrawMesh(model.meshes[0],model.materials[0],wheel)
        lib.DrawCube(rl.Vector3(0.,.9,0.),.5,.4,.3,(254,120,23,255))
        lib.DrawCylinderEx((-1.,-.7,0.),(1.,-.7,0.),.12,.04,9,rl.GREEN)
        lib.EndMode3D()
        lib.BeginBlendMode(rl.BLEND_ALPHA)
        lib.DrawTextEx(font,b"Skopje 242",(12.,12.),22.,1.,rl.WHITE)
        lib.DrawRectangleRounded((22.,70.,70.,40.),.2,4,rl.GREEN)
        lib.DrawRectangleRoundedLinesEx((22.,70.,70.,40.),.2,4,2.,rl.WHITE)
        lib.DrawCircle(432,42,14.,rl.SKYBLUE)
        lib.DrawTriangle((402.,60.),(402.,90.),(435.,90.),rl.ORANGE)
        lib.EndBlendMode()
        lib.SetShaderValue(shader,tint,data,rl.SHADER_UNIFORM_VEC4)
        lib.SetShaderValueV(shader,accent,extra,rl.SHADER_UNIFORM_VEC4,1)
        lib.SetShaderValueMatrix(shader,pose,ident)
        lib.BeginShaderMode(shader)
        lib.DrawTexturePro(rl.get_font_default().texture,(0.,0.,128.,128.),(10.,175.,100.,100.),(0.,0.),0.,rl.WHITE)
        lib.EndShaderMode()
        lib.rlDrawRenderBatchActive()
        lib.EndTextureMode()
        return pixels(target)
    try:
        expected = render(raw)
        assert np.any(expected[:,:,:3])
        actual = render(api)
        np.testing.assert_array_equal(expected,actual)
        print("PASS identical HUD, primitives, models, uniforms and transforms")
    finally:
        rl.unload_render_texture(target)
        rl.unload_model(model)
        rl.unload_shader(shader)


if __name__ == "__main__":
    rl.set_trace_log_level(rl.LOG_WARNING)
    rl.set_config_flags(rl.FLAG_WINDOW_HIDDEN)
    rl.init_window(512,320,"render ABI")
    try:
        check()
    finally:
        rl.close_window()
