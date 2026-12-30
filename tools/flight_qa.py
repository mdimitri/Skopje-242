"""Freeze the in-flight colour/depth buffers at the skyline pass and fork a source draw."""
import ctypes as c
from collections import defaultdict
import json
from pathlib import Path
import numpy as np
from PIL import Image
import raylib as RL
import gl3d
from renderer_v2.native import gl, U, I, P
from renderer_v2.exteriors import material


def source_draw(scene,fr):
    """Draw all original building runs outside the near pass. No page or tier lookup."""
    ext = scene.exteriors
    near = ext.omit.difference(scene.queue)
    shader = ext.shader
    RL.rlEnableShader(shader.id)
    RL.rlSetUniform(ext.fade_loc,ext.fade,RL.RL_SHADER_UNIFORM_VEC4,1)
    RL.rlDisableShader()
    original = 0
    try:
        for key in ext.ids:
            if key in near:
                continue
            ch = scene.world.chunks[key]
            groups = defaultdict(list)
            for lo,hi,spans in ch["lod"]:
                center = [(x+y)*.5 for x,y in zip(lo,hi)]
                radius = sum((x-y)**2 for x,y in zip(lo,hi))**.5*.5
                if not fr.sphere(*center,radius+1.):
                    continue
                for m,start,count in spans:
                    if count:
                        groups[m].append((start,start+count))
            for m,runs in sorted(groups.items()):
                data = scene.world.mesh_arrays(*ch["m"][m])
                merged = []
                for start,stop in sorted(runs):
                    if merged and merged[-1].stop==start:
                        start=merged.pop().start
                    merged.append(slice(start,stop))
                streams = tuple(a[merged[0]] if len(merged)==1 else
                                np.concatenate([a[s] for s in merged]) for a in data)
                model = gl3d.make_model(*streams)
                material(model,scene.textures,m)
                original += model.meshes[0].triangleCount
                RL.DrawMesh(model.meshes[0],model.materials[0],scene.ident)
                gl3d.free_model(model)
    finally:
        RL.rlEnableShader(shader.id)
        RL.rlSetUniform(ext.fade_loc,ext.zero,RL.RL_SHADER_UNIFORM_VEC4,1)
        RL.rlDisableShader()
    return original


def compare(scene,fr,depth,draw,path):
    """Clone the live 3D framebuffer, including foreground occluders and camera jitter."""
    query = gl("glGetIntegerv",None,U,P)
    bind = gl("glBindFramebuffer",None,U,U)
    blit = gl("glBlitFramebuffer",None,*([I]*8),U,U)
    read = gl("glReadPixels",None,I,I,I,I,U,U,P)
    error = gl("glGetError",U)
    RL.rlDrawRenderBatchActive()
    vp = (I*4)()
    fb = U()
    query(0x0BA2,vp)
    query(0x8CA6,c.byref(fb))
    x,y,w,h = vp
    if (x,y,w,h)!=(0,0,1920,1080) or not fb.value or not scene.exteriors:
        raise RuntimeError(f"Expected 1080p resident scene, got {list(vp)}, target {fb.value}")

    def pixels():
        img = np.empty((h,w,3),np.uint8)
        read(0,0,w,h,0x1907,0x1401,img.ctypes.data)
        return img[::-1]

    before = pixels()
    target = RL.rlLoadFramebuffer()
    tex = RL.rlLoadTexture(RL.ffi.NULL,w,h,RL.PIXELFORMAT_UNCOMPRESSED_R16G16B16A16,1)
    z = RL.rlLoadTextureDepth(w,h,False)
    try:
        RL.rlFramebufferAttach(target,tex,0,RL.RL_ATTACHMENT_TEXTURE2D,0)
        RL.rlFramebufferAttach(target,z,RL.RL_ATTACHMENT_DEPTH,RL.RL_ATTACHMENT_TEXTURE2D,0)
        if not RL.rlFramebufferComplete(target):
            raise RuntimeError("reference framebuffer incomplete")
        bind(0x8CA8,fb.value)
        bind(0x8CA9,target)
        error()
        blit(0,0,w,h,0,0,w,h,0x4100,0x2600)
        code = error()
        if code:
            raise RuntimeError(f"reference colour/depth copy failed {code}")
        bind(0x8D40,target)
        original = source_draw(scene,fr)
        ref = pixels()
    finally:
        bind(0x8D40,fb.value)
        RL.rlUnloadFramebuffer(target)
        RL.rlUnloadTexture(tex)
        bind(0x8D40,fb.value)
    draw(scene,fr,depth)
    live = pixels()
    mask = np.any(ref!=before,axis=2) | np.any(live!=before,axis=2)
    if mask.sum()<1000:
        raise RuntimeError("too few visible building pixels")
    delta = np.abs(live[mask].astype(float)-ref[mask])
    result = dict(source_triangles=original,pixels=int(mask.sum()),mae=float(delta.mean()),
                  p95=float(np.percentile(delta.mean(1),95)),over20=float((delta.mean(1)>20).mean()))
    for name,p in (("live",live),("source",ref)):
        Image.fromarray(p).save(path+"_"+name+".png")
    Path(path+"_error.json").write_text(json.dumps(result,indent=2))
    print("[compare]",path,result,flush=True)
