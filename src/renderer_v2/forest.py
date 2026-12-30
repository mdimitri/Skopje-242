"""One resident tree instance per site. Near and outer tiles share the instance stream."""
import numpy as np
import pyray as rl
import gl3d
import treegen
from .submission import City, buffer, delete, SSBO, INDIRECT
from .native import gl,U

VS = """#version 330
in vec3 vertexPosition;
layout(location=7) in vec4 site;
layout(location=8) in vec4 shape;
layout(location=9) in float yaw;
uniform mat4 mvp;
uniform vec3 wetView;
out vec3 wp; out vec2 uv; out vec4 col;
void main(){
    vec3 center=site.xyz+vec3(0,shape.x*.5,0);
    vec3 right, up;
    vec2 tile = TILE_UV;
    float side = vertexPosition.z;
    if(yaw >= 0.){
        // Reproduce the streamed crossed cards, including their world-space rotation.
        float a = yaw+side*1.57079633;
        right = vec3(cos(a),0,sin(a));
        up = vec3(0,1,0);
        // Reject a whole card only if its most face-on point would also
        // fail edgeOnTree's 0.30 threshold. Keep the fragment fade at edges.
        vec2 delta = wetView.xz-center.xz;
        float along = max(0.,abs(dot(delta,right.xz))-site.w-.01);
        float across = abs(dot(delta,vec2(-right.z,right.x)))+.01;
        if(.91*across*across < .09*along*along){
            gl_Position=vec4(2.,2.,2.,1.);
            return;
        }
        tile = CAPTURE_UV;
    }else{
        if(side > .5){
            gl_Position = vec4(2.,2.,2.,1.);
            return;
        }
        vec3 view=normalize(wetView-center+vec3(.0001,0.,0.));
        right=normalize(vec3(view.z,0.,-view.x)+vec3(.00001,0.,0.));
        up=cross(view,right);
    }
    wp=center+right*vertexPosition.x*site.w+up*vertexPosition.y*shape.x;
    uv=shape.yz+vec2(vertexPosition.x*.5+.5+side,.5-vertexPosition.y)*tile;
    col=vec4(vec3(shape.w),0.);
    gl_Position=mvp*vec4(wp,1.);
}""".replace("TILE_UV", f"vec2(.25,{1/treegen.ATLAS_ROWS})")


VS = VS.replace("CAPTURE_UV", f"vec2({treegen.CAPTURE_N/(4*treegen.ATLAS_N)},{treegen.CAPTURE_N/(treegen.ATLAS_N*treegen.ATLAS_ROWS)})")


def pack(world, trees, cells, tile, pool=None, progress=None):
    import cityjobs
    import skyline
    # Adjacent children share one contiguous parent range. Keep a single copy.
    keys = sorted(cells,key=lambda k:(k[0]//tile,k[1]//tile,k))
    sites = trees[np.concatenate([cells[k] for k in keys])]
    x,z = sites[:,:2].T
    h = world.th_v(x,z)
    # Resolve mesh extents once from the already-warm tree models.
    shapes = {}
    if pool is not None:
        for sp in (*treegen.CAPTURE_SPECIES, "bush"):
            for v in range(treegen.BUSH_VARIANTS if sp == "bush" else treegen.VARIANTS):
                shapes[sp,v] = treegen.silhouette(sp,v)
    instances = np.empty((len(sites),9),np.float32)
    batch = 4096
    jobs = ((i, sites[i:i+batch], h[i:i+batch], shapes) for i in range(0,len(sites),batch))
    done = 0
    for first, rows in cityjobs.completed(pool, skyline.forest, jobs):
        instances[first:first+len(rows)] = rows
        done += len(rows)
        if progress:
            progress(done, len(sites))
    ranges = {}
    offset = 0
    for k in keys:
        n = len(cells[k])
        p = ("T",k[0]//tile,k[1]//tile)
        ranges[k] = (offset,n)
        ranges[p] = (ranges.get(p,(offset,0))[0],ranges.get(p,(0,0))[1]+n)
        offset += n
    bounds = np.empty((len(ranges),8),np.float32)
    for i,(k,(first,n)) in enumerate(ranges.items()):
        group = instances[first:first+n]
        center = group[:,:3].copy()
        center[:,1] += group[:,4]*.5
        ext = np.hypot(group[:,3:4],group[:,4:5]*.5)
        lo = (center-ext).min(0)
        hi = (center+ext).max(0)
        bounds[i] = (*lo,first,*hi,n if len(k)==2 else -n)
    return instances,dict(zip(ranges,range(len(ranges)))),bounds


class Forest(City):
    def __init__(self, data, fs, texture):
        self._init_kernel(True)
        self.record = False
        instances,self.index,self.bounds = data
        pos = np.array([[-1,-.5,0],[1,-.5,0],[1,.5,0],[-1,.5,0]])[[0,1,2,0,2,3]]
        pos = np.concatenate((pos, pos+[0,0,1]))
        self.model = gl3d.make_model(pos,np.zeros((12,2)),np.full((12,4),255))
        self.shader = rl.load_shader_from_memory(VS,fs)
        if self.shader.id in (0,rl.rl_get_shader_id_default()):
            raise RuntimeError("forest shader failed")
        self.fade = rl.get_shader_location(self.shader,"fade")
        gl3d._sun_register(self.shader)
        self.model.materials[0].shader = self.shader
        if texture is not None:
            gl3d.set_texture(self.model,texture)
        if gl3d.SHADOW_TEX is not None:
            self.model.materials[0].maps[3].texture = gl3d.SHADOW_TEX
        self.sites = buffer(0x8892,instances.nbytes,instances.ctypes.data,0x88E4)
        rl.rl_enable_vertex_array(self.model.meshes[0].vaoId)
        rl.rl_enable_vertex_buffer(self.sites)
        for location, offset, size in ((7,0,4),(8,16,4),(9,32,1)):
            rl.rl_set_vertex_attribute(location,size,rl.RL_FLOAT,False,36,offset)
            rl.rl_enable_vertex_attribute(location)
            gl("glVertexAttribDivisor",None,U,U)(location,1)
        rl.rl_disable_vertex_buffer()
        rl.rl_disable_vertex_array()
        self.input = buffer(SSBO,self.bounds.nbytes)
        self.output = buffer(INDIRECT,len(self.bounds)*16)

    def close(self):
        delete(self.sites)
        super().close()
