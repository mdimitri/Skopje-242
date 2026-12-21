#version 330
in vec2 fragTexCoord;
uniform vec4 flareSun; // screen UV, visible energy, aspect
uniform vec4 flareCol; // temperature and low-sun weight
out vec4 finalColor;

// Soft six-bladed iris with a thin dispersive outer edge.
vec3 ghost(vec2 p,float radius,vec3 coating){
    vec2 a=abs(p)/radius;
    float d=max(a.x,dot(a,vec2(.5,.8660254)));
    float iris=mix(d,length(a),.45);
    vec3 edge=abs(vec3(iris)-vec3(.93,.88,.84));
    vec3 fringe=1.-smoothstep(vec3(.015),vec3(.14),edge);
    return coating*(.32*(1.-smoothstep(.42,1.,iris))+.68*fringe);
}

void main(){
    vec2 scale=vec2(flareSun.w,1.);
    vec2 source=(flareSun.xy-.5)*scale;
    vec2 p=(fragTexCoord-.5)*scale;
    vec2 q=p-source;
    float r=length(q);
    float low=flareCol.w;
    vec3 warm=flareCol.rgb;
    vec3 hot=mix(vec3(1.,.99,.96),warm,.32+.33*low);
    float axis=length(source);
    float exposure=flareSun.z*(.66+.22*low);

    // Veiling glare falls away from the core without a hard radius.
    vec3 rgb=warm*(.115/(1.+r*r*65.)+.036/(1.+r*r*9.));
    if(r<.47){
        float core=2.8*exp(-r*r*3200.)+.92*exp(-38.*r);
        float angle=atan(q.y,q.x+1.e-7);
        float blade=abs(cos(3.*angle+.18));
        float fine=abs(sin(3.*angle+.18));
        float rays=pow(blade,34.+260.*r)*exp(-9.*r)
                  +.45*pow(fine,55.+325.*r)*exp(-16.*r);
        vec3 corona=vec3(r)-vec3(.085,.079,.074);
        rgb+=(hot*core+warm*rays*.56+.054*exp(-corona*corona*2100.))
             *(1.-smoothstep(.32,.47,r));
    }
    float streak=(.22*exp(-abs(q.y)*240.)+.045*exp(-abs(q.y)*36.))*exp(-abs(q.x)*4.);
    rgb+=mix(warm,vec3(.62,.82,1.),.36)*streak;
    if(axis>.025){
        vec2 dir=source/axis;
        vec2 iris=vec2(dot(p,dir),dot(p,vec2(-dir.y,dir.x)));
        if(abs(iris.y)<.19){
            float spread=.72+.35*min(axis,1.);
            vec3 ghosts=ghost(iris-vec2(.52*axis,0),.039*spread,vec3(.96,.54,.24));
            ghosts+=ghost(iris-vec2(.18*axis,0),.016,vec3(.62,.92,1.));
            ghosts+=ghost(iris+vec2(.32*axis,0),.064*spread,vec3(.34,.79,.64));
            ghosts+=ghost(iris+vec2(.82*axis,0),.145*spread,vec3(.80,.34,.15));
            rgb+=ghosts*mix(vec3(1.),warm,.38*low)*(.12+.05*low)*smoothstep(.025,.36,axis);
        }
    }
    // Both cockpit and third person use additive blending into the HDR scene.
    finalColor=vec4(rgb*exposure,0.);
}
