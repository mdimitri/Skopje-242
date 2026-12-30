// Exterior coverage for architectural triangle soups. The raster is transient.
// Only original corner references survive, with their original material and depth.
struct Projected { float x,y,z; };

static void sample_exterior(const float* p, unsigned faces, float angle, float tilt,
                            std::vector<unsigned char>& seen) {
    float ca=cosf(angle), sa=sinf(angle), ct=cosf(tilt), st=sinf(tilt);
    std::vector<Projected> v(faces*3);
    float x0=FLT_MAX,y0=FLT_MAX,x1=-FLT_MAX,y1=-FLT_MAX;
    for (auto& a : v) {
        float d=ca*p[0]+sa*p[2];
        a={ca*p[2]-sa*p[0],ct*p[1]-st*d,st*p[1]+ct*d};
        x0=std::min(x0,a.x); x1=std::max(x1,a.x);
        y0=std::min(y0,a.y); y1=std::max(y1,a.y);
        p+=3;
    }
    const float scale=std::min(5.f,768.f/std::max(.01f,std::max(x1-x0,y1-y0)));
    int w=int((x1-x0)*scale)+2, h=int((y1-y0)*scale)+2;
    std::vector<float> depth(w*h,-FLT_MAX);
    std::vector<unsigned> hit(w*h,faces);
    for (auto& a : v) {
        a.x=(a.x-x0)*scale+.37f;
        a.y=(a.y-y0)*scale+.61f;
    }
    for (unsigned i=0;i<faces;++i) {
        Projected a=v[i*3], b=v[i*3+1], c=v[i*3+2];
        float bx=b.x-a.x,by=b.y-a.y,cx=c.x-a.x,cy=c.y-a.y;
        float det=bx*cy-cx*by;
        if (fabsf(det)<.001f) continue;
        int left=int(ceilf(std::min({a.x,b.x,c.x}))), right=int(std::max({a.x,b.x,c.x}));
        int top=int(ceilf(std::min({a.y,b.y,c.y}))), bottom=int(std::max({a.y,b.y,c.y}));
        float inv=1.f/det;
        for (int y=top;y<=bottom;++y) for (int x=left;x<=right;++x) {
            float u=((x-a.x)*cy-(y-a.y)*cx)*inv;
            float t=((y-a.y)*bx-(x-a.x)*by)*inv;
            if (u<0 || t<0 || u+t>1.f) continue;
            float z=a.z+u*(b.z-a.z)+t*(c.z-a.z);
            int k=w*y+x;
            if (z>depth[k]) { depth[k]=z; hit[k]=i; }
        }
    }
    for (unsigned i : hit) seen[i]=1;
}

static Projected normal_area(const float* a) {
    float x=a[3]-a[0],y=a[4]-a[1],z=a[5]-a[2];
    float u=a[6]-a[0],v=a[7]-a[1],w=a[8]-a[2];
    return {y*w-z*v,z*u-x*w,x*v-y*u};
}

static float dot3(Projected a, Projected b) { return a.x*b.x+a.y*b.y+a.z*b.z; }

// Most architectural panels are two triangles. Keep both halves together,
// including opposite winding, without welding parallel trim on different planes.
static bool panel(const float* a, Projected n, Projected m) {
    float d=dot3(n,m);
    if (d*d<.99999f*dot3(n,n)*dot3(m,m)) return false;
    unsigned shared=0;
    for (int j=0;j<9;j+=3)
        for (int k=9;k<18;k+=3)
            if (memcmp(a+j,a+k,12)==0) { ++shared; break; }
    return shared==2;
}

EXPORT int exterior_levels(uint32_t faces, const float* p, const float* uv,
                            unsigned char* level, int sample) {
    if (!faces || !p || !uv || !level) return 0;
    try {
        bool test=sample && faces>=512;
        std::vector<unsigned char> seen(faces+1,!test);
        if (test) {
            for (int i=0;i<8;++i)
                sample_exterior(p,faces,i*.78539816f,i%2 ? .42f : .03f,seen);
            sample_exterior(p,faces,0.f,1.57079633f,seen);
        }
        for (unsigned i=0;i<faces;) {
            Projected n=normal_area(p+9*i);
            float area=.5f*sqrtf(dot3(n,n));
            if (area<1e-8f) { level[i++]=255; continue; }
            unsigned end=i+1;
            bool exposed=seen[i];
            if (end<faces) {
                Projected m=normal_area(p+9*end);
                if (dot3(m,m)>0 && panel(p+9*i,n,m)) {
                    area+=.5f*sqrtf(dot3(m,m));
                    exposed|=seen[end++];
                }
            }
            float v=uv[i*6+1];
            bool light=v<=-4097.f;
            bool bronze=v<-4096.f && floorf(v)-v+1.f>.8f;
            // Small hidden panels cost more than their contribution. Large
            // surfaces are retained even in concavities between sample views.
            float score=area*(exposed || area>=1.5f ? 1.f : .16f);
            if (light && exposed) score=std::max(.7f,score*2.f);
            if (bronze || faces<=32) score=16.f;
            int bin=score<.10f ? 255 : std::min(15,int(log2f(score*10.f)*2.f));
            while (i<end) level[i++]=static_cast<unsigned char>(bin);
        }
        return 1;
    } catch (...) { return 0; }
}
