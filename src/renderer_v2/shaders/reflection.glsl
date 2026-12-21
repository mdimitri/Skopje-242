// Detached RGB + linear eye depth. Project the world ray into the last completed camera.
uniform sampler2D texture5;
uniform mat4 reflectionVP;
uniform vec4 reflectionEye; // w = valid
uniform vec4 probeCenter, oldProbe;
uniform float skyPitch;
uniform vec4 bounceSun;
vec4 fieldAt(vec2 uv,vec2 scale,float h,vec4 low){
    if(h<=2.) return low;
    vec4 mid=textureLod(texture5,(uv+vec2(0,800))*scale,0.);
    if(h<=12.) return mix(low,mid,smoothstep(2.,12.,h));
    return mix(mid,textureLod(texture5,(uv+vec2(0,1600))*scale,0.),smoothstep(12.,36.,h));
}
vec3 ambientField(vec3 p,vec3 n) {
    if(skyPitch<=0.) return vec3(1.);
    vec2 scale=1./vec2(textureSize(texture5,0));
    vec2 uv=clamp((p.xz+n.xz*skyPitch*.62)/skyPitch+400.,vec2(.5),vec2(799.5));
    uv.y+=700.;
    vec4 ground=textureLod(texture5,uv*scale,0.);
    float h=max(0.,p.y-ground.w);
    if(h>=80.) return vec3(1.);
    vec3 a=fieldAt(uv,scale,h,ground).xyz;
    vec2 bUV=uv+vec2(0,2400), cUV=uv+vec2(0,4800);
    vec4 b=fieldAt(bUV,scale,h,textureLod(texture5,bUV*scale,0.));
    vec3 c=fieldAt(cUV,scale,h,textureLod(texture5,cUV*scale,0.)).xyz;
    float sky=a.x+dot(a.yz,n.xz)+b.x*(n.y-1.)+dot(b.yzw,vec3(n.x*n.x,n.z*n.z,n.x*n.z))+dot(c.xy,n.xz)*n.y;
    float exposure=clamp(sky/max(.2,.5+.5*n.y),0.,1.);
    exposure=mix(exposure,a.x,smoothstep(.35,1.,-n.y));
    float blocked=(1.-exposure)*(1.-smoothstep(36.,80.,h));
    float sunWall=max(0.,dot(a.yz,bounceSun.xz))*bounceSun.y;
    vec3 bounce=vec3(.32,.23,.15)*sunWall*blocked+vec3(.29,.19,.085)*bounceSun.w*c.z;
    return vec3(1.)-blocked*vec3(.76,.72,.64)+bounce;
}
vec4 screenRay(vec2 st) {
    return texelFetch(texture5,clamp(ivec2(st*vec2(960.,540.)),ivec2(0),ivec2(959,539)),0);
}
vec4 probeRay(vec3 r,float row) {
    vec3 a=abs(r);
    float face;
    vec2 st;
    if(a.x>=a.y && a.x>=a.z) {
        face=r.x>0. ? 0. : 1.;
        st=vec2(sign(r.x)*r.z,r.y)/a.x;
    } else if(a.y>=a.z) {
        face=r.y>0. ? 2. : 3.;
        st=vec2(r.x,sign(r.y)*r.z)/a.y;
    } else {
        face=r.z>0. ? 4. : 5.;
        st=vec2(-sign(r.z)*r.x,r.y)/a.z;
    }
    vec2 pixel=vec2(face*160.,row)+clamp(st*80.+80.,vec2(.5),vec2(159.5));
    return textureLod(texture5,pixel/vec2(textureSize(texture5,0)),0.);
}
vec3 probeColor(vec3 env,vec3 local,vec3 R,float rough,float row){
    float range=length(local);
    if(range>=55.) return env;
    float radius=38.;
    if(rough<.72){
        float depth=probeRay(R,row).w;
        if(depth>1.) radius=depth;
    }
    vec4 hit=probeRay(normalize(local+R*max(radius-dot(local,R),1.)),row);
    float weight=(1.-smoothstep(20.,55.,range))*(1.-smoothstep(100.,230.,hit.w));
    return mix(env,hit.rgb,step(1.,hit.w)*weight*(.85-.5*rough));
}
vec3 environmentAt(vec3 env,vec3 p,vec3 R,float rough){
    if(probeCenter.w<.5) return env;
    vec3 current=probeColor(env,p-probeCenter.xyz,R,rough,540.);
    if(oldProbe.w<=0.) return current;
    float row=float(textureSize(texture5,0).y-160);
    return mix(current,probeColor(env,p-oldProbe.xyz,R,rough,row),oldProbe.w);
}
// Rough coats take one directional sample per cube, never a screen-space march.
vec3 rainFilm(vec3 c,vec3 n,vec3 p,vec3 eye,vec3 horizon,float wet){
    vec3 v=normalize(eye+vec3(1.e-6));
    float edge=1.-clamp(abs(dot(n,v)),0.,1.);
    vec3 r=reflect(-v,n);
    vec3 sky=horizon*mix(.32,1.,smoothstep(-.35,.35,r.y));
    if(wet>.08) sky=environmentAt(sky,p,r,.81);
    float fresnel=.14+.46*edge*edge*edge;
    return mix(c*(1.-.13*wet),sky*1.24,wet*fresnel);
}
vec3 reflectedScene(vec3 env,vec3 p,vec3 R,float rough) {
    if(rough<.72) env=environmentAt(env,p,R,rough);
    if(reflectionEye.w<0.5 || rough>0.72) return env;
    float dist=length(p-reflectionEye.xyz);
    if(dist>100.) return env;
    vec4 origin=reflectionVP*vec4(p,1.);
    vec4 delta=reflectionVP*vec4(R,0.);
    float a=0.16+0.006*dist;
    float old=-1.;
    for(int i=0;i<12;i++){
        float b=a*1.48+0.12;
        vec4 h=origin+b*delta;
        if(h.w<0.2) break;
        vec2 uv=h.xy/h.w*0.5+0.5;
        float edge=min(min(uv.x,uv.y),min(1.-uv.x,1.-uv.y));
        if(edge<0.003) break;
        float depth=screenRay(uv).a;
        float gap=h.w-depth;
        if(gap>0. && old<=0. && i>0){
            float left=a,right=b;
            for(int j=0;j<4;j++){
                float mid=0.5*(left+right);
                vec4 m=origin+mid*delta;
                vec2 st=m.xy/m.w*0.5+0.5;
                if(m.w>screenRay(st).a) right=mid;
                else left=mid;
            }
            vec4 hit=origin+right*delta;
            vec2 st=hit.xy/hit.w*0.5+0.5;
            vec4 rgbd=screenRay(st);
            float error=abs(hit.w-rgbd.a);
            float confidence=(1.-smoothstep(.06,.20+right*.022,error))*smoothstep(.004,.095,edge);
            confidence*=1.-smoothstep(54.,100.,dist);
            confidence*=1.-smoothstep(20.,48.,right);
            vec2 tc=clamp(st*vec2(960.,540.),vec2(.5),vec2(959.5));
            vec3 filtered=textureLod(texture5,tc/vec2(textureSize(texture5,0)),0.).rgb;
            return mix(env,min(filtered,vec3(3.)),confidence*(.9-rough*.75));
        }
        old=gap;
        a=b;
    }
    return env;
}
