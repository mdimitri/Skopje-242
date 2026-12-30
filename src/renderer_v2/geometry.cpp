// Meshoptimizer 1.3, MIT. See meshoptimizer-LICENSE.txt and tools/build_geometry.py.
#include "meshoptimizer.h"
#define CLUSTERLOD_IMPLEMENTATION
#include "clusterlod.h"
#include <cstdint>
#include <memory>

#ifdef _WIN32
#define EXPORT extern "C" __declspec(dllexport)
#else
#define EXPORT extern "C" __attribute__((visibility("default")))
#endif

#include "exterior.h"

struct Sphere { float x, y, z, radius; };
struct Node {
    Sphere bounds, group, refined;
    float group_error, refined_error;
    uint32_t first, count;
};
static_assert(sizeof(Node) == 64, "std430 cluster stride");

struct Hierarchy {
    std::vector<clodBounds> groups;
    std::vector<Node> nodes;
    std::vector<uint32_t> indices;
};

static Sphere sphere(clodBounds b) {
    return {b.center[0], b.center[1], b.center[2], b.radius};
}

static int emit(void* context, clodGroup group, const clodCluster* clusters, size_t count) {
    Hierarchy& h = *static_cast<Hierarchy*>(context);
    int id = int(h.groups.size());
    h.groups.push_back(group.simplified);
    for (size_t i = 0; i < count; ++i) {
        const clodCluster& c = clusters[i];
        clodBounds child = c.refined < 0 ? clodBounds{} : h.groups[c.refined];
        h.nodes.push_back({sphere(c.bounds), sphere(group.simplified), sphere(child),
                           group.simplified.error, c.refined < 0 ? -1.f : child.error,
                           uint32_t(h.indices.size()), uint32_t(c.index_count)});
        h.indices.insert(h.indices.end(), c.indices, c.indices + c.index_count);
    }
    return id;
}

// Modular city assets and market props often consist of closed boxes with
// a discontinuity at every edge. If no simplification was possible, keep
// source draw order and remove only subpixel *connected components*.
// Shared positions (including those across attribute seams) share one test.
static unsigned root(std::vector<unsigned>& parent, unsigned i) {
    while (i != parent[i]) {
        parent[i] = parent[parent[i]];
        i = parent[i];
    }
    return i;
}

static void ordered(Hierarchy& h, const clodMesh& mesh, const unsigned char* locks) {
    const unsigned n = unsigned(mesh.index_count);
    std::vector<unsigned> weld(n), parent(n);
    meshopt_generatePositionRemap(weld.data(),mesh.vertex_positions,n,12);
    for (unsigned i=0; i<n; ++i) parent[i]=i;
    for (unsigned i=0; i<n; i+=3) {
        unsigned a=root(parent,weld[i]);
        parent[root(parent,weld[i+1])]=a;
        parent[root(parent,weld[i+2])]=a;
    }
    struct Box {
        float lo[3]={FLT_MAX,FLT_MAX,FLT_MAX}, hi[3]={-FLT_MAX,-FLT_MAX,-FLT_MAX};
        bool locked=false;
    };
    std::vector<Box> boxes(n);
    for (unsigned i=0; i<n; ++i) {
        unsigned a=weld[i]=root(parent,weld[i]);
        Box& b=boxes[a];
        b.locked|=locks[i]!=0;
        for (int j=0; j<3; ++j) {
            b.lo[j]=std::min(b.lo[j],mesh.vertex_positions[i*3+j]);
            b.hi[j]=std::max(b.hi[j],mesh.vertex_positions[i*3+j]);
        }
    }
    h.nodes.clear();
    h.indices.assign(mesh.indices,mesh.indices+n);
    for (unsigned i=0; i<n;) {
        const Box& b=boxes[weld[i]];
        float x=b.hi[0]-b.lo[0], y=b.hi[1]-b.lo[1], z=b.hi[2]-b.lo[2];
        float diameter=sqrtf(x*x+y*y+z*z);
        Sphere s={b.lo[0]+x*.5f,b.lo[1]+y*.5f,b.lo[2]+z*.5f,diameter*.5f};
        unsigned end=i+3;
        while (end<n && weld[end]==weld[i]) end+=3;
        h.nodes.push_back({s,s,{},b.locked?FLT_MAX:diameter,-1.f,i,end-i});
        i=end;
    }
}

EXPORT Hierarchy* build_geometry(uint32_t n, const float* position, const float* uv,
                                 const uint8_t* color, const float* normal,
                                 Node** nodes, uint32_t* nc, uint32_t** ids, uint32_t* ic) {
    if (!n || n % 3 || n > 4194304 || !position || !uv || !color) return nullptr;
    try {
        // Weld only identical complete vertices, referring back to original corners.
        // Motion, shadow and collision streams stay in their original order.
        meshopt_Stream streams[] = {{position,12,12}, {uv,8,8}, {color,4,4}, {normal,12,12}};
        std::vector<unsigned> index(n), first(n);
        meshopt_generateVertexRemapMulti(index.data(), nullptr, n, n, streams, normal ? 4 : 3);
        for (size_t i = n; i-- > 0;) first[index[i]] = unsigned(i);
        for (unsigned& i : index) i = first[i];

        // Numbered openings start at 4097. Fractional values between
        // 4096 and 4097 describe ordinary surface finishes (opening.glsl).
        // On authored facades keep the original decal/material ordering.
        bool authored = false;
        std::vector<unsigned char> locks(n);
        for (size_t i = 0; i < n; ++i) {
            float v=uv[2*i+1];
            authored |= v < -4096.f;
            locks[i] = (v<=-4097.f || v>4096.f) ? meshopt_SimplifyVertex_Lock : 0;
        }
        const unsigned width = normal ? 9 : 6;
        std::vector<float> attributes(authored ? 0 : n*width);
        for (size_t i = 0; !authored && i < n; ++i) {
            float* dst = &attributes[i*width];
            dst[0] = uv[2*i];
            dst[1] = uv[2*i+1];
            for (size_t j=0; j<4; ++j) dst[2+j] = color[4*i+j] / 255.f;
            if (normal) memcpy(dst+6,normal+3*i,12);
        }
        const float weights[] = {1,1,1,1,1,1,.05f,.05f,.05f};
        clodMesh mesh = {index.data(), n, n, position, 12, attributes.data(),
                         width*sizeof(float), locks.data(), weights, width, 0};
        clodConfig config = clodDefaultConfig(128);
        config.optimize_bounds = true;
        config.simplify_permissive = false;
        config.simplify_fallback_sloppy = false;
        config.simplify_error_clamped = true;
        config.partition_size = 5;
        config.simplify_ratio = .68f;
        config.simplify_threshold = .93f;
        config.simplify_preserve_folds = true;
        config.simplify_regularize = normal != nullptr;
        config.simplify_error_merge_additive = .1f;
        std::unique_ptr<Hierarchy> result(new Hierarchy);
        if (!authored) clodBuild(config, mesh, result.get(), emit);
        if (authored || result->indices.size()==n) ordered(*result,mesh,locks.data());
        *nodes = result->nodes.data();
        *nc = uint32_t(result->nodes.size());
        *ids = result->indices.data();
        *ic = uint32_t(result->indices.size());
        return result.release();
    } catch (...) {
        return nullptr;
    }
}

EXPORT void free_geometry(Hierarchy* geometry) { delete geometry; }

// Borrowed raylib 6.x ABI. The Python loader verifies layout and locations.
struct Matrix { float f[16]; };
struct Shader { unsigned id; int* loc; };
struct Map { unsigned texture; int info[4]; uint8_t rgba[4]; float value; };
struct Material { Shader shader; Map* maps; float params[4]; };
static_assert(sizeof(Material)==40 && sizeof(Map)==28, "raylib 64 bit layout");

struct Mesh {
    int vertices, triangles;
    void* arrays[6];
    void* indices;
    int bones;
    void* animation[4];
    unsigned vao;
    unsigned* vbo;
};
static_assert(sizeof(Mesh)==120 && offsetof(Mesh,vao)==104, "raylib mesh layout");

struct Api {
    void (*program)(unsigned);
    void (*unprogram)();
    void (*matrix)(int,Matrix);
    void (*uniform)(int,const void*,int,int);
    Matrix (*view)();
    Matrix (*projection)();
    Matrix (*mul)(Matrix,Matrix);
    bool (*vao)(unsigned);
    void (*unvao)();
    void (*slot)(int);
    void (*texture)(unsigned);
    void (*untexture)();
    void (*base)(unsigned,unsigned,unsigned);
    void (*bind)(unsigned,unsigned);
    void (*dispatch)(unsigned,unsigned,unsigned);
    void (*barrier)(unsigned);
    void (*multi)(unsigned,unsigned,void*,int,int);
    void (*ranges)(unsigned,const int*,unsigned,const void* const*,int);
    void (*arrays)(int,int);
    void (*source)(Mesh,Material,Matrix);
    Matrix (*transform)();
    bool (*stereo)();
};

struct Pipeline {
    unsigned program, commands;
    int vp, limits, height;
};

struct Resident { unsigned vao, nodes, indices, count, corners; const Node* cpu; };


// Resident architecture has a single shader and per-material VAOs. The GPU
// writes the number of visible owners next to each material's command base.
struct ExteriorBatch {
    unsigned vao, first, capacity, pad;
    const Material* material;
};
static_assert(sizeof(ExteriorBatch)==24, "exterior batch layout");
using DrawCount = void(*)(unsigned,const void*,intptr_t,int,int);

EXPORT void draw_exteriors(const Api& api, DrawCount draw, const ExteriorBatch* batches,
                            unsigned count, unsigned commands, unsigned counters) {
    constexpr unsigned indirect=0x8f3f, parameter=0x80ee;
    const Shader& shader=batches[0].material->shader;
    const int* loc=shader.loc;
    Matrix projection=api.projection();
    api.program(shader.id);
    api.matrix(loc[6],api.mul(api.view(),projection));
    if (loc[8]>=0) api.matrix(loc[8],projection);
    float white[4]={1.f,1.f,1.f,1.f};
    if (loc[12]>=0) api.uniform(loc[12],white,3,1);
    api.bind(indirect,commands);
    api.bind(parameter,counters);
    unsigned textures[11]={};
    for (unsigned j=0;j<count;++j) {
        const ExteriorBatch& b=batches[j];
        const Map* maps=b.material->maps;
        if (loc[13]>=0) {
            float rgba[4];
            for (int k=0;k<4;++k) rgba[k]=maps[1].rgba[k]/255.f;
            api.uniform(loc[13],rgba,3,1);
        }
        for (int i : {0,1,3,4,5,6,10}) {
            if (j && textures[i]==maps[i].texture) continue;
            api.slot(i);
            textures[i]=maps[i].texture;
            if (textures[i]) api.texture(textures[i]);
            else api.untexture();
        }
        api.vao(b.vao);
        draw(4,reinterpret_cast<const void*>(uintptr_t(b.first)*16),intptr_t(j*8+4),b.capacity,16);
    }
    api.unvao();
    api.bind(parameter,0);
    api.bind(indirect,0);
    for (int i=10;i>=0;--i) if (textures[i]) {
        api.slot(i);
        api.untexture();
    }
    api.slot(0);
    api.unprogram();
}

// Small batches spend more time on compute barriers than rasterization.
// Evaluate precisely the same group tests and coalesce adjacent ranges.
static unsigned cut(const Resident& mesh, const Matrix& vp, const float* limits,
                    int* counts, const void** offsets, unsigned& total) {
    const float* w = vp.f+12;
    auto length=[](const float* r) {
        return sqrtf(r[0]*r[0]+r[1]*r[1]+r[2]*r[2]);
    };
    float lengthW=length(w);
    auto dot=[](const float* r, Sphere s) {
        return r[0]*s.x+r[1]*s.y+r[2]*s.z+r[3];
    };
    auto refine=[&](Sphere s, float error) {
        float depth=dot(w,s)-s.radius*lengthW;
        return error>1e30f || depth<=.01f || error*limits[0]>limits[2]*depth;
    };
    float planes[6][4], lengths[6];
    for (int i=0;i<6;++i) {
        for (int j=0;j<4;++j)
            planes[i][j]=w[j]+(i%2?-1:1)*vp.f[i/2*4+j];
        lengths[i]=length(planes[i]);
    }
    unsigned runs=0, end=0;
    for (unsigned i=0;i<mesh.count;++i) {
        const Node& n=mesh.cpu[i];
        if (!refine(n.group,n.group_error) || (n.refined_error>=0 && refine(n.refined,n.refined_error)))
            continue;
        bool visible=true;
        for (int k=0;k<6;++k)
            if (dot(planes[k],n.bounds)<-(n.bounds.radius+.025f)*lengths[k]) {
                visible=false;
                break;
            }
        if (!visible) continue;
        if (runs && n.first==end) counts[runs-1]+=n.count;
        else {
            offsets[runs]=reinterpret_cast<const void*>(uintptr_t(n.first)*4);
            counts[runs++]=int(n.count);
        }
        total+=n.count;
        end=n.first+n.count;
    }
    return runs;
}


EXPORT bool draw_geometry(const Api& api, const Pipeline& pass, const Resident& mesh,
                          const Material& material, const Matrix& model) {
    Matrix projection = api.projection();
    if (projection.f[14] != -1.f) return false; // orthographic pass
    const int* loc = material.shader.loc;
    if (!loc || loc[6]<0 || loc[10]>=0 || !material.maps ||
        material.maps[7].texture || material.maps[8].texture || material.maps[9].texture) return false;
    Matrix view = api.view();
    Matrix vp = api.mul(api.mul(model,view),projection);
    // The operator norm is bounded by the largest absolute row sum of M^T M.
    float scale2 = 0;
    for (int i=0; i<3; ++i) {
        float sum=0;
        for (int j=0; j<3; ++j) {
            float dot=0;
            for (int r=0; r<3; ++r) dot+=model.f[r*4+i]*model.f[r*4+j];
            sum+=fabsf(dot);
        }
        scale2=std::max(scale2,sum);
    }
    float tx=1.f/projection.f[0], ty=1.f/projection.f[5];
    float scale = sqrtf(scale2);
    float limits[] = {scale * .5f * pass.height * fabsf(projection.f[5]) * sqrtf(1+tx*tx+ty*ty),
                      float(mesh.count), .35f, 0.f};
    constexpr unsigned storage=0x90d2, indirect=0x8f3f, elements=0x8893;
    int counts[512];
    const void* offsets[512];
    unsigned runs=0, total=0;
    if (mesh.cpu) {
        if (mesh.count>512) return false;
        runs=cut(mesh,vp,limits,counts,offsets,total);
        if (total==mesh.corners) return false;
        if (!runs) return true;
    } else {
        api.base(storage,0,mesh.nodes);
        api.base(storage,1,pass.commands);
        api.program(pass.program);
        api.matrix(pass.vp,vp);
        api.uniform(pass.limits,limits,3,1);
        api.dispatch((mesh.count+63)/64,1,1);
        api.barrier(0x2040);
        api.base(storage,0,0);
        api.base(storage,1,0);
    }

    api.program(material.shader.id);
    api.matrix(loc[6],vp);
    if (loc[7] >= 0) api.matrix(loc[7],view);
    if (loc[8] >= 0) api.matrix(loc[8],projection);
    if (loc[9] >= 0) api.matrix(loc[9],model);
    for (int i=0; i<2; ++i) {
        if (loc[12+i]<0) continue;
        float rgba[4];
        for (int j=0; j<4; ++j) rgba[j]=material.maps[i].rgba[j]/255.f;
        api.uniform(loc[12+i],rgba,3,1);
    }
    for (int i=0; i<=10; ++i) {
        if (!material.maps[i].texture) continue;
        api.slot(i);
        api.texture(material.maps[i].texture);
        if (loc[15+i]>=0) api.uniform(loc[15+i],&i,4,1);
    }
    api.vao(mesh.vao);
    api.bind(elements,mesh.indices);
    if (mesh.cpu) {
        api.ranges(4,counts,0x1405,offsets,runs);
    } else {
        api.bind(indirect,pass.commands);
        api.multi(4,0x1405,nullptr,mesh.count,20);
        api.bind(indirect,0);
    }
    api.bind(elements,0);
    api.unvao();
    for (int i=10; i>=0; --i) {
        if (!material.maps[i].texture) continue;
        api.slot(i);
        api.untexture();
    }
    api.slot(0);
    api.unprogram();
    return true;
}

// Meshes in a packet range share camera, transform, framebuffer and polygon state.
// No GL resources survive this call. The game retains ownership of every mesh.
struct Packet {
    const Mesh* mesh;
    const Material* material;
    const Resident* resident;
};

EXPORT int draw_packets(const Api& api, const Pipeline& pass, const Packet* items,
                        int count, const Matrix& model) {
    constexpr int units = 11;
    unsigned bound[units] = {};
    uint32_t colors[2] = {};
    unsigned shader = 0;
    int adaptive = 0;
    if (api.stereo()) {
        for (int i=0; i<count; ++i) api.source(*items[i].mesh,*items[i].material,model);
        return 0;
    }
    const Matrix view = api.view(), projection = api.projection();
    const Matrix world = api.mul(model,api.transform());
    const Matrix vp = api.mul(api.mul(world,view),projection);
    auto finish = [&]() {
        if (!shader) return;
        api.unvao();
        for (int j=units-1; j>=0; --j) {
            if (bound[j]) {
                api.slot(j);
                api.untexture();
                bound[j] = 0;
            }
        }
        api.slot(0);
        api.unprogram();
        shader = 0;
    };
    for (int i=0; i<count; ++i) {
        const Packet& item = items[i];
        const Mesh& mesh = *item.mesh;
        const Material& mat = *item.material;
        const int* loc = mat.shader.loc;
        // Raylib owns the special paths for indexed meshes, skinning, normal
        // matrices, cubemaps and the default attributes of incomplete VAOs.
        if (!mesh.vao || mesh.indices || mesh.bones || !mesh.vbo || !mesh.vbo[3] ||
            !mat.shader.id || !mat.maps || !loc || loc[6]<0 || loc[10]>=0 ||
            mat.maps[7].texture || mat.maps[8].texture || mat.maps[9].texture) {
            finish();
            api.source(mesh,mat,model);
            continue;
        }
        if (item.resident) {
            finish();
            if (draw_geometry(api,pass,*item.resident,mat,world)) {
                ++adaptive;
                continue;
            }
        }
        bool fresh = shader != mat.shader.id;
        if (fresh) {
            shader = mat.shader.id;
            api.program(shader);
            api.matrix(loc[6],vp);
            if (loc[7]>=0) api.matrix(loc[7],view);
            if (loc[8]>=0) api.matrix(loc[8],projection);
            if (loc[9]>=0) api.matrix(loc[9],world);
        }
        for (int j=0; j<2; ++j) {
            if (loc[12+j]<0) continue;
            uint32_t color;
            memcpy(&color, mat.maps[j].rgba, sizeof(color));
            if (!fresh && colors[j]==color) continue;
            colors[j]=color;
            float rgba[4];
            for (int k=0; k<4; ++k) rgba[k] = mat.maps[j].rgba[k]/255.f;
            api.uniform(loc[12+j],rgba,3,1);
        }
        for (int j=0; j<units; ++j) {
            unsigned tex = mat.maps[j].texture;
            if (tex != bound[j]) {
                api.slot(j);
                if (tex) api.texture(tex);
                else api.untexture();
            }
            if (tex && (fresh || !bound[j]) && loc[15+j]>=0)
                api.uniform(loc[15+j], &j, 4, 1);
            bound[j] = tex;
        }
        api.vao(mesh.vao);
        api.arrays(0,mesh.vertices);
    }
    finish();
    return adaptive;
}

// All boxes and ranges live in one immutable city table. A query contains
// only visible cell indices and the two state bits that vary by frame.
struct Site { double x, z, cost, regular; unsigned first, end; };
struct Query { unsigned index, flags; };
struct Score { double priority, coverage; };

EXPORT void project_sites(const Site* sites, const double* boxes, const Query* query,
                          unsigned count, const double* fr, Score* scores) {
    const double *f=fr+3, *r=fr+6, *u=fr+9;
    const double th=fr[12], tv=fr[13], kh=fr[14], kv=fr[15];
    for (unsigned i=0; i<count; ++i) {
        const Site& s=sites[query[i].index];
        bool nearView=query[i].flags & 1, retained=query[i].flags & 2;
        scores[i]={0.,0.};
        if (s.regular && nearView) continue;
        double dx=s.x-fr[0], dz=s.z-fr[2], dist2=dx*dx+dz*dz;
        if (dist2>fr[18]*fr[18] || (nearView && dist2<fr[19]*fr[19])) continue;
        double threshold=s.regular ? (retained ? 44. : 64.) : (retained ? 14. : 20.);
        double best=0., coverage=0.;
        for (unsigned j=s.first; j<s.end; ++j) {
            const double* p=boxes+4*j;
            double x=p[0]-fr[0], y=p[1]-fr[1], z=p[2]-fr[2], size=p[3], radius=size*.87;
            double d=x*f[0]+y*f[1]+z*f[2];
            if (d < -radius || d > fr[16]+radius) continue;
            double a=x*r[0]+z*r[2], b=x*u[0]+y*u[1]+z*u[2];
            if (fabs(a)-d*th > radius*kh || fabs(b)-d*tv > radius*kv) continue;
            d=std::max(.25,d);
            double pixels=size*fr[17]/std::max(1.,d-size*.5);
            if (pixels<threshold) continue;
            a/=th*d;
            b/=tv*d;
            double span=pixels/(1.+8.*(a*a+b*b));
            best=std::max(best,span);
            coverage+=span*span;
        }
        scores[i]={best*((retained ? 1.15 : 1.)/sqrt(s.cost+60000.)),coverage};
    }
}
