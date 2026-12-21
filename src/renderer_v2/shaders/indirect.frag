#version 330
// Half-resolution local irradiance and contact field. RGB = multiplier; A = positive view depth.
in vec2 fragTexCoord;
out vec4 finalColor;
uniform mat4 inverseVP, viewProjection;
uniform vec4 clipInfo;
uniform vec4 primary;
uniform vec4 bulbs[4];
uniform vec2 pixel;
uniform sampler2D texture0, depthTex;

float depthAt(vec2 uv) {
    float z=texture(depthTex,uv).r;
    float n=clipInfo.x,f=clipInfo.y;
    return clipInfo.z>.5 ? mix(n,f,z) : n*f/(f-z*(f-n));
}
vec3 worldAt(vec2 uv) {
    vec4 p=inverseVP*vec4(vec3(uv,texture(depthTex,uv).r)*2.-1.,1.);
    return p.xyz/p.w;
}
vec3 tangentAt(vec3 p,vec2 uv,vec2 off) {
    vec3 a=worldAt(uv+off)-p;
    vec3 b=p-worldAt(uv-off);
    return dot(a,a)<dot(b,b) ? a : b;
}
float contact(vec3 p,vec3 n,vec3 light,float gain) {
    if(gain<.03 || dot(n,light)<=.03 || clipInfo.z>.5) return 0.;
    vec4 origin=viewProjection*vec4(p+n*.025,1.);
    vec4 ray=viewProjection*vec4(light,0.);
    float result=0.;
    for(int i=1;i<=6;i++){
        float t=float(i)*.12;
        vec4 v=origin+ray*t;
        if(v.w<clipInfo.x) break;
        vec2 st=v.xy/v.w*.5+.5;
        if(any(lessThan(st,vec2(0.))) || any(greaterThan(st,vec2(1.)))) break;
        float dz=v.w-depthAt(st);
        result=max(result,smoothstep(.03,.085,dz)*(1.-smoothstep(.15,.37,dz))*(1.-t));
    }
    return result*gain;
}
void main() {
    vec2 uv=fragTexCoord;
    float z=depthAt(uv);
    finalColor=vec4(1.,1.,1.,z);
    if(z>65. || z>clipInfo.y*.995) return;
    vec3 p=worldAt(uv);
    vec3 tx=tangentAt(p,uv,vec2(pixel.x,0.));
    vec3 ty=tangentAt(p,uv,vec2(0.,pixel.y));
    vec3 normal=cross(tx,ty);
    if(dot(normal,normal)<1.e-16) return;
    vec3 n=normalize(normal);
    float radius=clamp(.85/max(length(ty),.001),2.,48.);
    vec3 bounce=vec3(0.);
    float occ=0.;
    for(int i=0;i<6;i++) {
        float a=float(i)*1.04719755+.19;
        vec2 axis=vec2(cos(a),sin(a))*pixel*radius;
        float horizon=0.;
        for(int j=0;j<2;j++) {
            vec2 st=uv+axis*(j==0 ? .29 : .91);
            if(any(lessThan(st,vec2(0.))) || any(greaterThan(st,vec2(1.)))) continue;
            vec3 delta=worldAt(st)-p;
            float d=length(delta);
            float h=max(0.,dot(n,delta)/max(d,.001)-.08)*(1.-smoothstep(.24,1.25,d));
            if(h>horizon) {
                vec3 rgb=min(vec3(1.),texture(texture0,st).rgb);
                bounce+=rgb*rgb*(h-horizon);
                horizon=h;
            }
        }
        occ+=horizon;
    }
    vec3 L=primary.xyz;
    float gain=primary.w;
    for(int i=0;i<4;i++){
        if(bulbs[i].w<=0.) continue;
        vec3 d=bulbs[i].xyz-p;
        float f=1.-length(d)/max(.01,bulbs[i].w);
        if(f>gain && f<1.) { L=normalize(d); gain=f; }
    }
    float shade=contact(p,n,L,gain);
    vec3 factor=vec3(1.-.092*occ-.25*shade)+.067*bounce;
    finalColor=vec4(mix(factor,vec3(1.),smoothstep(36.,65.,z)),z);
}
