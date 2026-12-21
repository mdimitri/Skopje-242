#version 330
in vec2 fragTexCoord;
uniform sampler2D texture0;
uniform sampler2D depthTex;
uniform sampler2D historyTex;
uniform sampler2D motionTex;
uniform int useMotion;
uniform sampler2D indirectTex;
uniform mat4 previousFromCurrent;
uniform vec4 clipInfo; // near, far, orthographic, history valid
uniform vec2 pixel;
uniform vec2 jitter;
out vec4 finalColor;

float distanceAt(float z) {
    float n=clipInfo.x, f=clipInfo.y;
    return clipInfo.z>0.5 ? mix(n,f,z) : n*f/(f-z*(f-n));
}
vec3 linearAt(vec2 uv) {
    vec3 c=max(texture(texture0,uv).rgb,vec3(0.0));
    return c*c;
}
void main() {
    vec2 uv=clamp(fragTexCoord+jitter,pixel*.5,1.-pixel*.5);
    float z=texture(depthTex,uv).r;
    float depth=distanceAt(z);
    vec3 c=linearAt(uv);
    vec3 lo=c, hi=c;
    vec3 factor=vec3(1.);
    if(depth<65.) {
        vec2 size=vec2(textureSize(indirectTex,0));
        vec2 base=floor(uv*size-.5)+.5;
        vec2 f=uv*size-base;
        vec3 sum=vec3(0.);
        float weight=0.;
        for(int i=0;i<4;i++) {
            vec2 off=vec2(i%2,i/2);
            vec4 field=texture(indirectTex,(base+off)/size);
            vec2 w=mix(1.-f,f,off);
            float k=w.x*w.y*(1.-smoothstep(.03,.12+.008*depth,abs(field.a-depth)));
            sum+=field.rgb*k;
            weight+=k;
        }
        factor=(sum+.015)/(weight+.015);
    }
    for(int i=0;i<4;i++) {
        vec2 axis=i<2 ? vec2(1,0) : vec2(0,1);
        vec2 offset=axis*pixel*((i%2)==0 ? -1.0 : 1.0);
        vec3 tap=linearAt(uv+offset);
        lo=min(lo,tap);
        hi=max(hi,tap);
    }
    c*=factor;
    lo*=factor;
    hi*=factor;
    vec4 old=previousFromCurrent*vec4(vec3(fragTexCoord,z)*2.0-1.0,1.0);
    vec3 q=old.xyz/max(old.w,.000001)*.5+.5;
    float expected=distanceAt(q.z);
    if(useMotion==1 && clipInfo.z<.5) {
        vec4 object=texture(motionTex,uv);
        if(object.a>.5){
            q.xy=object.xy;
            expected=object.b;
        }
    }
    if(clipInfo.w>.5 && expected>0. && old.w>0.0 && z<1.0 && all(greaterThan(q,vec3(0))) && all(lessThan(q,vec3(1)))) {
        vec4 prior=texture(historyTex,q.xy);
        float valid=1.0-smoothstep(0.006,0.023,abs(prior.a-expected)/max(expected,1.0));
        vec3 history=prior.rgb*prior.rgb;
        float delta=length(c-history)/(0.08+length(c)+length(history));
        float trust=valid*(1.0-smoothstep(.08,.38,delta));
        float reuse=dot(jitter,jitter)>0. ? .82 : .67;
        c=mix(c,clamp(history,lo,hi),trust*reuse);
    }
    finalColor=vec4(sqrt(c),depth);
}
