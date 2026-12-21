"""Render actual Ultra meshes and a controlled terrain boundary using the live V2 shaders."""
import json
import os
from pathlib import Path
import sys
import tempfile

import numpy as np
from PIL import Image
import pyray as rl
import raylib as RL

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
os.environ["SK242_RENDERER"] = "v2"
import gl3d
import surfacepack
import ultrabld

W,H = 1920,1080
V = rl.Vector3


def render(rt,model,eye,target):
    camera = rl.Camera3D(V(*eye),V(*target),V(0,1,0),51,0)
    gl3d.weather_frame(camera.position,0.,0.,0.,1.,hour=13.)
    rl.begin_texture_mode(rt)
    rl.clear_background(rl.Color(148,185,217,255))
    rl.begin_mode_3d(camera)
    rl.rl_disable_backface_culling()
    RL.DrawMesh(model.meshes[0],model.materials[0],rl.matrix_identity())
    rl.rl_enable_backface_culling()
    rl.end_mode_3d()
    rl.end_texture_mode()
    img = rl.load_image_from_texture(rt.texture)
    rgb = Image.frombytes("RGBA",(W,H),bytes(rl.ffi.buffer(img.data,W*H*4))).convert("RGB")
    rl.unload_image(img)
    return rgb.transpose(Image.Transpose.FLIP_TOP_BOTTOM)


def building(rt,path,out,osm):
    with tempfile.TemporaryDirectory() as tmp:
        f = str(Path(tmp)/"building.bin")
        result = ultrabld._bake_file(path,f)
        assert "items" in result, result
        data = np.fromfile(f,np.uint8).reshape(-1,24)
        pos,uv,col = np.split(data.ravel(),[len(data)*12,len(data)*20])
        pos = pos.view(np.float32).reshape(-1,3)
        uv = uv.view(np.float32).reshape(-1,2)
        col = col.reshape(-1,4)
    center = (pos.min(0)+pos.max(0))*.5
    yaw = json.loads(path.with_name("manifest.json").read_text(encoding="utf8"))[0]["site"]["angle"]
    normal = np.array([np.sin(yaw),0.,np.cos(yaw)])
    if np.ptp(pos@normal)>np.ptp(pos@np.array([normal[2],0.,-normal[0]])):
        normal = np.array([normal[2],0.,-normal[0]])
    side = np.array([normal[2],0.,-normal[0]])
    depth = np.percentile((pos-center)@normal,98)
    height = np.ptp(pos[:,1])
    target = center+normal*depth
    model = gl3d.make_model(pos,uv,col)
    gl3d.apply_building_detail(model,17)
    surfacepack.bind(model)
    gl3d.set_sun(normal*.78+side*.36+[0,.51,0],.92,np.eye(4),.001,.0001)
    row = Image.new("RGB",(W*3,H))
    for i,d in enumerate((7,32,115)):
        target[1] = pos[:,1].min()+min(height*.48,4+d*.17)
        eye = target+(normal*.93+side*.37)*d
        eye[1] = pos[:,1].min()+2+d*.095
        frame = render(rt,model,eye,target)
        frame.save(out/f"{osm}-{d}.png",compress_level=2)
        row.paste(frame,(i*W,0))
    gl3d.free_model(model)
    return row


def terrain(rt,index):
    pixels = np.full((128,128,4),[201,196,182,255],np.uint8)
    z,x = (np.indices((128,128))+.5-64)/4
    masks = [x<0, x<.65*z, x<1.6*np.sin(.85*z),
             abs(x-.85*np.sin(.83*z))>1.1, (x*x+z*z>3.7)&((x-2.6)**2+(z+2.2)**2>1.2),
             x<.45*np.sin(1.7*z), x<.8*np.sin(1.2*z)+.4*np.sin(z*3.1), (x<0)&(z<0)]
    colors = [(158,196,118),(146,190,110),(128,165,100),(158,196,118),(146,190,110),(100,152,86),(158,196,118),(150,186,126)]
    pixels[masks[index]] = (*colors[index],255)
    im = rl.Image(rl.ffi.cast("void *",pixels.ctypes.data),128,128,1,rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8)
    tex = rl.load_texture_from_image(im)
    rl.set_texture_wrap(tex,rl.TEXTURE_WRAP_CLAMP)
    rl.gen_texture_mipmaps(tex)
    rl.set_texture_filter(tex,rl.TEXTURE_FILTER_TRILINEAR)
    uv = np.array([(0,0),(0,1),(1,1),(0,0),(1,1),(1,0)])
    pos = np.column_stack((uv[:,0]-.5,np.zeros(6),uv[:,1]-.5))*32
    model = gl3d.make_model(pos,uv,np.full((6,4),255))
    model.materials[0].maps[0].texture = tex
    gl3d.apply_ground_detail(model)
    surfacepack.bind(model)
    gl3d.set_sun((.25,.84,.48),.92,np.eye(4),.001,.0001)
    eyes = [(1,5,4),(-1,5,3),(1,6,3),(-1,4,5),(0,8,2),(1,1.65,3.8),(.5,1.25,1.1),(1,4,4)]
    image = render(rt,model,eyes[index],(0,0,0))
    gl3d.free_model(model)
    rl.unload_texture(tex)
    return image


def main():
    rl.set_config_flags(rl.FLAG_WINDOW_HIDDEN)
    rl.init_window(W,H,"Material review")
    rt = rl.load_render_texture(W,H)
    surfacepack.select(2)
    out = ROOT/"output"/"surfaces"/"HD"
    out.mkdir(exist_ok=True,parents=True)
    ids = ("1001530936","38004666","1115010645","127328366")
    sheet = Image.new("RGB",(1920,1440))
    for i,osm in enumerate(ids):
        path = next((ROOT/"assets/buildings").glob(f"osm_{osm}_*/*.glb"))
        sheet.paste(building(rt,path,out,osm).resize((1920,360),Image.Resampling.LANCZOS),(0,i*360))
    sheet.save(out/"buildings.jpg",quality=96)
    sheet = Image.new("RGB",(1920,2160))
    for i in range(8):
        frame=terrain(rt,i)
        frame.save(out/f"ground-{i+1}.png",compress_level=2)
        sheet.paste(frame.resize((960,540),Image.Resampling.LANCZOS),(i%2*960,i//2*540))
    sheet.save(out/"ground.jpg",quality=96)
    rl.unload_render_texture(rt)
    rl.close_window()


if __name__=="__main__":
    main()
