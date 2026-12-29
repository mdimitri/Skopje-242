#version 330
in vec2 fragTexCoord;
uniform sampler2D texture0;
uniform sampler2D depthTex;
uniform sampler2D historyTex;
uniform sampler2D motionTex;
uniform int useMotion, useVolume;
uniform sampler2D indirectTex;
uniform mat4 previousFromCurrent, inverseVP;
uniform int diagnostic;
uniform vec4 clipInfo; // near, far, orthographic, history valid
uniform vec2 pixel;
uniform vec2 jitter;
uniform vec4 plumes[4]; // centre UV, eye depth, radius
uniform float heatTime;
out vec4 finalColor;

float distanceAt(float z) {
    float n=clipInfo.x, f=clipInfo.y;
    return clipInfo.z>0.5 ? mix(n,f,z) : n*f/(f-z*(f-n));
}
vec3 linearAt(vec2 uv) {
    vec3 c=max(texture(texture0,uv).rgb,vec3(0.0));
    return c*c;
}
vec2 refractHeat(vec2 uv, float depth) {
    if(plumes[0].w==0. || diagnostic!=0) return uv;
    float aspect=pixel.y/pixel.x;
    for(int i=0;i<4;i++) {
        vec4 h=plumes[i];
        if(h.w==0.) break;
        if(depth<=h.z) continue;
        vec2 p=(fragTexCoord-h.xy)*vec2(aspect,.67)/h.w;
        float r2=dot(p,p);
        if(r2>=1.) continue;
        float k=(1.-smoothstep(.04,1.,r2))*smoothstep(0.,.55,depth-h.z)*smoothstep(.012,.12,h.w);
        float a=sin(13.*p.x+19.*p.y-7.*heatTime);
        float b=sin(38.*p.y-10.*heatTime+2.*a);
        vec2 shift=vec2((b+.5*a)/aspect,.42*sin(16.*p.x-4.*heatTime+b));
        vec2 sampleUV=clamp(uv+.0023*k*shift,pixel*.5,1.-pixel*.5);
        // Keep nearby silhouettes out of the refracted background.
        if(distanceAt(texture(depthTex,sampleUV).r)>h.z) return sampleUV;
    }
    return uv;
}
void main() {
    vec2 uv=clamp(fragTexCoord+jitter,pixel*.5,1.-pixel*.5);
    float z=texture(depthTex,uv).r;
    float depth=distanceAt(z);
    vec2 colourUV=refractHeat(uv,depth);
    vec3 c=linearAt(colourUV);
    vec3 lo=c, hi=c;
    vec3 factor=vec3(1.);
    if(depth<65.) {
        vec2 size=vec2(textureSize(indirectTex,0))*vec2(1.,2./3.);
        vec2 base=floor(uv*size-.5)+.5;
        vec2 f=uv*size-base;
        vec3 sum=vec3(0.);
        float weight=0.;
        for(int i=0;i<4;i++) {
            vec2 off=vec2(i%2,i/2);
            vec4 field=texelFetch(indirectTex,ivec2(clamp(base+off,vec2(0.),size-1.)),0);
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
        vec3 tap=linearAt(colourUV+offset);
        lo=min(lo,tap);
        hi=max(hi,tap);
    }
    vec4 air=vec4(0.,0.,0.,1.);
    if(useVolume==1){
        vec2 dims=vec2(textureSize(indirectTex,0));
        vec2 grid=dims*vec2(.5,1./3.);
        vec2 st=clamp(uv*grid,vec2(.5),grid-.5);
        air=texture(indirectTex,(st+vec2(0.,2.*grid.y))/dims);
    }
    if(diagnostic==1) c=vec3(log2(1.+depth)/log2(1.+clipInfo.y));
    if(diagnostic==2){
        vec4 pt=inverseVP*vec4(vec3(uv,z)*2.-1.,1.);
        vec3 p=pt.xyz/pt.w;
        vec3 normal=normalize(cross(dFdx(p),dFdy(p)));
        c=z>=1. ? vec3(0.) : .5+.5*normal;
    }
    if(diagnostic==4) c=clamp(.5+(factor-1.)*3.,0.,1.);
    if(diagnostic==5) c=air.rgb*5.+vec3(.3*(1.-air.a));
    if(diagnostic==7) c=air.rgb;
    if(diagnostic>0 && diagnostic!=3 && diagnostic!=6){
        finalColor=vec4(c,depth);
        return;
    }
    factor*=air.a;
    c=c*factor+air.rgb;
    lo=lo*factor+air.rgb;
    hi=hi*factor+air.rgb;
    vec4 old=previousFromCurrent*vec4(vec3(fragTexCoord,z)*2.0-1.0,1.0);
    vec3 q=old.xyz/max(old.w,.000001)*.5+.5;
    float expected=distanceAt(q.z);
    bool facade=false;
    if(useMotion==1 && clipInfo.z<.5) {
        vec4 object=texture(motionTex,uv);
        if(object.b < -2.){
            // Later opaque draws may have covered the facade without writing motion.
            facade=abs(depth+object.b+2.) < max(.02,.003*depth);
        }else if(object.a>.5){
            q.xy=object.xy;
            expected=object.b;
        }
    }
    if(diagnostic==3){
        finalColor=vec4(expected<=0. ? vec3(1.,0.,0.) : vec3(.5+12.*(q.xy-uv),.5),depth);
        return;
    }
    float confidence=0.;
    if(clipInfo.w>.5 && expected>0. && old.w>0.0 && z<1.0 && all(greaterThan(q,vec3(0))) && all(lessThan(q,vec3(1)))) {
        vec2 travel=(q.xy-fragTexCoord)/pixel;
        bool still=facade && dot(travel,travel)<.0225;
        // Avoid repeatedly filtering the same history through round-off
        // in the inverse view projection when the camera is stationary.
        vec4 prior=texture(historyTex,still ? fragTexCoord : q.xy);
        float valid=1.0-smoothstep(0.006,0.023,abs(prior.a-expected)/max(expected,1.0));
        vec3 history=prior.rgb*prior.rgb;
        confidence=valid;
        if(still){
            // A thin groove may miss all five current taps. Clipping the
            // history to their range would erase its accumulated coverage.
            c=mix(c,history,valid*(15./16.));
        }else{
            float delta=length(c-history)/(0.08+length(c)+length(history));
            float trust=valid*(1.0-smoothstep(.08,.38,delta));
            float reuse=dot(jitter,jitter)>0. ? .82 : .67;
            if(facade){
                float moving=smoothstep(.15,3.,length(travel));
                trust=mix(valid,trust,moving);
                reuse=mix(15./16.,.60,moving);
            }
            c=mix(c,clamp(history,lo,hi),trust*reuse);
        }
    }
    finalColor=vec4(diagnostic==6 ? vec3(1.-confidence,confidence,0.) : sqrt(c),depth);
}
