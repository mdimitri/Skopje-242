"""Render unlit front and side views of every medium-detail tree into the distant atlas."""
from pathlib import Path
import sys

import pyray as rl

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import gl3d
import treegen as trees


def bake():
    n, cols = trees.CAPTURE_N, trees.CAPTURE_COLS
    rows = trees.CAPTURE_ROWS
    target = rl.load_render_texture(cols*n, rows*n)
    pixels = trees.atlas(baking=True)
    image = rl.gen_image_color(pixels.shape[1], pixels.shape[0], rl.BLANK)
    tex = rl.load_texture_from_image(image)
    rl.unload_image(image)
    rl.update_texture(tex, rl.ffi.new("unsigned char[]", pixels.tobytes()))
    rl.gen_texture_mipmaps(tex)
    rl.set_texture_filter(tex, rl.TEXTURE_FILTER_TRILINEAR)
    shader = rl.load_shader_from_memory(rl.ffi.NULL, """#version 330
in vec2 fragTexCoord;
in vec4 fragColor;
uniform sampler2D texture0;
out vec4 finalColor;
void main(){
    vec4 c = texture(texture0,fragTexCoord);
    if(c.a < .45) discard;
    finalColor = vec4(c.rgb*fragColor.rgb,1.);
}""")
    if shader.id in (0, rl.rl_get_shader_id_default()):
        raise RuntimeError("tree capture shader unavailable")
    rl.begin_texture_mode(target)
    rl.clear_background(rl.BLANK)
    rl.begin_mode_3d(rl.Camera3D((0,0,50),(0,0,0),(0,1,0),rows,rl.CAMERA_ORTHOGRAPHIC))
    rl.rl_disable_backface_culling()
    for species in trees.CAPTURE_SPECIES:
        for seed in range(trees.VARIANTS):
            width, height, col, row = trees.silhouette(species, seed)
            for pos, uv, color in trees.tree_mesh(species, 2, seed):
                for side in range(2):
                    points = pos[:, [2,1,0]].copy() if side else pos.copy()
                    points[:,0] /= 2*width
                    points[:,1] /= height
                    if side:
                        points[:,2] *= -1
                    model = gl3d.make_model(points, uv, color)
                    model.materials[0].shader = shader
                    gl3d.set_texture(model, tex)
                    rl.draw_model(model, (col+side+.5-cols/2, rows/2-row-1, 0), 1, rl.WHITE)
                    gl3d.free_model(model)
    rl.end_mode_3d()
    rl.end_texture_mode()
    result = rl.load_image_from_texture(target.texture)
    rl.image_flip_vertical(result)
    if not rl.export_image(result, str(trees.BRANCH_DIR / "lod.png")):
        raise RuntimeError("could not write tree sprites")


if __name__ == "__main__":
    rl.set_config_flags(rl.FLAG_WINDOW_HIDDEN)
    rl.init_window(100, 100, "Tree sprites")
    try:
        bake()
    finally:
        rl.close_window()
