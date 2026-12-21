// Detached RGB + linear eye depth. Project the world ray into the last completed camera.
uniform sampler2D texture5;
uniform mat4 reflectionVP;
uniform vec4 reflectionEye; // w = valid
uniform vec4 probeCenter;
uniform float skyPitch;
vec3 ambientField(vec3 p,vec3 n) {
    if(skyPitch<=0.) return vec3(1.);
    vec2 scale=1./vec2(textureSize(texture5,0));
    vec2 uv=clamp((p.xz+n.xz*skyPitch*.62)/skyPitch+480.,vec2(.5),vec2(959.5));
    uv.y+=700.;
    vec4 ground=textureLod(texture5,uv*scale,0.);
    float h=max(0.,p.y-ground.w);
    vec3 sky=ground.xyz;
    if(h>2.) sky=mix(sky,textureLod(texture5,(uv+vec2(0,960))*scale,0.).xyz,smoothstep(2.,12.,h));
    if(h>12.) sky=mix(sky,textureLod(texture5,(uv+vec2(0,1920))*scale,0.).xyz,smoothstep(12.,36.,h));
    float exposure=clamp(sky.x+.65*dot(n.xz,sky.yz),0.,1.);
    float blocked=(1.-exposure)*(1.-smoothstep(36.,80.,h));
    return vec3(1.)-blocked*vec3(.46,.43,.38);
}
vec4 screenRay(vec2 st) {
    return texelFetch(texture5,clamp(ivec2(st*vec2(960.,540.)),ivec2(0),ivec2(959,539)),0);
}
vec4 probeRay(vec3 r) {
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
    vec2 pixel=vec2(face*160.,540.)+clamp(st*80.+80.,vec2(.5),vec2(159.5));
    return textureLod(texture5,pixel/vec2(textureSize(texture5,0)),0.);
}
vec3 reflectedScene(vec3 env,vec3 p,vec3 R,float rough) {
    if(probeCenter.w>.5 && rough<.72) {
        vec3 local=p-probeCenter.xyz;
        float range=length(local);
        if(range<55.) {
            vec4 coarse=probeRay(R);
            float radius=coarse.w>1. ? coarse.w : 38.;
            vec4 hit=probeRay(normalize(local+R*max(radius-dot(local,R),1.)));
            float weight=(1.-smoothstep(20.,55.,range))*(1.-smoothstep(100.,230.,hit.w));
            if(hit.w>1.) env=mix(env,hit.rgb,weight*(.85-.5*rough));
        }
    }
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
            return mix(env, min(rgbd.rgb,vec3(3.)),confidence*(.9-rough*.75));
        }
        old=gap;
        a=b;
    }
    return env;
}
