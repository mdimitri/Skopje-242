"""One resident tree instance per site. Near and outer tiles share the instance stream."""
import numpy as np
import pyray as rl
import gl3d
from .submission import City, buffer, delete, SSBO, INDIRECT
from .native import gl,U

VS = """#version 330
in vec3 vertexPosition;
layout(location=7) in vec4 site;
uniform mat4 mvp;
out vec3 wp; out vec2 uv; out vec4 col;
void main(){
    float angle=mod(dot(site.xz,vec2(7.3,3.1)),6.283185);
    vec3 v=vertexPosition*site.w;
    v.xz=mat2(cos(angle),sin(angle),-sin(angle),cos(angle))*v.xz;
    wp=v+site.xyz;
    uv=vec2(.08,.06);
    col=vec4(.27,.44,.23,1.)*(.74+.26*clamp(vertexPosition.y*.5,0.,1.));
    col.a=1.;
    gl_Position=mvp*vec4(wp,1.);
}"""


def pack(world, trees, cells, tile):
    # Adjacent children share one contiguous parent range. Keep a single copy.
    keys = sorted(cells,key=lambda k:(k[0]//tile,k[1]//tile,k))
    sites = trees[np.concatenate([cells[k] for k in keys])]
    x,z,r = sites[:,:3].T
    h = world.th_v(x,z)
    instances = np.column_stack((x,h+1.2,z,np.maximum(r,1.6))).astype(np.float32)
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
        ext = group[:,3:]*np.array([[1.,2.4,1.]])
        lo = (group[:,:3]-ext).min(0)
        hi = (group[:,:3]+ext).max(0)
        bounds[i] = (*lo,first,*hi,n if len(k)==2 else -n)
    return instances,dict(zip(ranges,range(len(ranges)))),bounds


class Forest(City):
    def __init__(self, data, crown, fs, texture):
        self._init_kernel(True)
        self.record = False
        instances,self.index,self.bounds = data
        points = np.array([[0,0,0],[1,1,0],[0,1,1],[-1,1,0],[0,1,-1],[0,2.4,0]])
        coarse = points[[0,1,2,0,2,3,0,3,4,0,4,1,5,2,1,5,3,2,5,4,3,5,1,4]]
        pos = np.concatenate((crown,coarse))
        self.model = gl3d.make_model(pos,np.zeros((96,2)),np.full((96,4),255))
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
        rl.rl_set_vertex_attribute(7,4,rl.RL_FLOAT,False,16,0)
        rl.rl_enable_vertex_attribute(7)
        gl("glVertexAttribDivisor",None,U,U)(7,1)
        rl.rl_disable_vertex_buffer()
        rl.rl_disable_vertex_array()
        self.input = buffer(SSBO,self.bounds.nbytes)
        self.output = buffer(INDIRECT,len(self.bounds)*16)

    def close(self):
        delete(self.sites)
        super().close()
