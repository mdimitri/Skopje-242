#version 330
// Integrate only the heterogeneous component. The material shader handles
// the analytic height fog and distant horizon.
in vec2 fragTexCoord;
out vec4 finalColor;
uniform mat4 inverseVP, lightVP;
uniform vec4 primary, weather, bulbs[4];
uniform vec3 eye;
uniform vec2 slopes;
uniform vec4 apex[4], beam[4], tint[4];
uniform sampler2D depthTex, atlas;
uniform int hasAtlas, showAtlas;

float noise3(vec3 p){
    vec3 i=floor(p), f=fract(p);
    f=f*f*(3.-2.*f);
    vec4 k=dot(i,vec3(1.,57.,113.))+vec4(0.,1.,57.,58.);
    vec4 v=mix(fract(sin(k)*43758.54),fract(sin(k+113.)*43758.54),f.z);
    return mix(mix(v.x,v.y,f.x),mix(v.z,v.w,f.x),f.y);
}
float visibility(vec2 uv,float z){
    vec2 d=textureLod(atlas,uv,0.).rg;
    return step(z,d.x+d.y/255.);
}
void main(){
    if(showAtlas!=0){
        vec2 d=textureLod(atlas,fragTexCoord,0.).rg;
        finalColor=vec4(vec3(hasAtlas==1 ? d.x+d.y/255. : 0.),1.);
        return;
    }
    float depth=texture(depthTex,fragTexCoord).x;
    vec4 end=inverseVP*vec4(vec3(fragTexCoord,depth)*2.-1.,1.);
    vec3 ray=end.xyz/max(end.w,1.e-7)-eye;
    float dist=min(length(ray),195.);
    ray=normalize(ray);
    float mu=dot(ray,primary.xyz);
    float phase=.12+.34*pow(max(0.,mu),5.);
    float trans=1.;
    vec3 L=vec3(0.);
    float jitter=fract(52.982*fract(dot(gl_FragCoord.xy,vec2(.06711,.005837))));
    bool lamps=max(max(bulbs[0].w,bulbs[1].w),max(bulbs[2].w,bulbs[3].w))>0.;
    int steps=max(weather.x,weather.y)<.05 && !lamps && apex[0].w<=0. ? 8 : 16;
    for(int i=0;i<steps;++i){
        float t=(float(i)+jitter)/float(steps);
        float ds=dist*float(2*i+1)/float(steps*steps);
        vec3 p=eye+ray*(dist*t*t);
        float cloud=noise3(p*vec3(.034,.064,.034)+weather.w*vec3(.073,0.,.031));
        float rho=(.00014+weather.x*.0012+weather.y*.0018)*(.22+1.56*cloud*cloud);
        rho*=exp(-max(0.,p.y-12.)*.012);
        float absorb=1.-exp(-ds*rho);
        float lit=1.;
        vec3 q=(lightVP*vec4(p,1.)).xyz*.5+.5;
        if(hasAtlas!=0 && all(lessThan(abs(q-.5),vec3(.499))))
            lit=visibility(q.xy*.5+vec2(.5,0.),q.z-.00012);
        vec3 source=mix(vec3(.18,.22,.28),vec3(.009,.013,.024),weather.z)
                   +vec3(1.,.89,.72)*phase*lit*primary.w;
        if(lamps) for(int j=0;j<4;++j){
            vec3 d=bulbs[j].xyz-p;
            float d2=dot(d,d);
            if(bulbs[j].w<=0. || d2>=bulbs[j].w*bulbs[j].w || d.y<.1) continue;
            vec2 off=-d.xz*(.2/d.y);
            float light=1.;
            if(max(abs(off.x),abs(off.y))<.495)
                light=visibility(vec2(.578125)+.15625*(off+vec2(j%2,j/2)),1.01-.505/d.y);
            source+=vec3(1.,.67,.31)*light*(18./(d2+1.))*(1.-d2/(bulbs[j].w*bulbs[j].w));
        }
        for(int j=0;j<4;++j){
            if(apex[j].w<=0.) break;
            vec3 d=p-apex[j].xyz;
            float along=dot(d.xz,beam[j].xy);
            if(along<.56 || along>apex[j].w) continue;
            float side=dot(d.xz,vec2(beam[j].y,-beam[j].x));
            vec2 off=.5*vec2(side,d.y)/along;
            if(max(abs(off.x),abs(off.y))>.493) continue;
            float radial=abs(abs(side)-tint[j].w)/max(.01,along*beam[j].z);
            float fall=(1.-smoothstep(.05,1.,radial))*(1.-smoothstep(.02,.24,abs(d.y/along-(j==0 ? slopes.x : j==1 ? slopes.y : 0.))));
            if(fall<=0.) continue;
            vec2 st=vec2(.5625+.125*float(j),.9375)+.125*off;
            float litBeam=visibility(st,(128.-64./(along-.05))/127.5);
            source+=tint[j].rgb*fall*beam[j].w*litBeam*2.2*(1.-along/apex[j].w);
        }
        L+=trans*absorb*source;
        trans*=1.-absorb;
    }
    finalColor=vec4(L,trans);
}
