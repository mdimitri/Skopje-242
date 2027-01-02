#version 330
in vec3 P, N;
in vec4 color;
in vec2 uv;
uniform vec4 eye; // camera position and dusk
uniform vec4 cars; // bumper positions, burnout length, nitro
uniform vec4 sizes; // overall lengths, driven axle, finish view
uniform sampler2D texture0;
out vec4 frag;

float hash(vec2 p){
    vec3 q=fract(p.xyx*vec3(.1031,.1030,.0973));
    q+=dot(q,q.yzx+33.33);
    return fract((q.x+q.y)*q.z);
}
float noise(vec2 p){
    vec2 i=floor(p), u=fract(p);
    u=u*u*(3.-2.*u);
    return mix(mix(hash(i),hash(i+vec2(1,0)),u.x),
               mix(hash(i+vec2(0,1)),hash(i+1.),u.x),u.y);
}
vec3 sky(vec3 d){
    float h=max(0.,d.y);
    vec3 zen=mix(vec3(.09,.32,.72),vec3(.012,.018,.08),eye.w);
    vec3 rim=mix(vec3(1.,1.16,1.3),vec3(.89,.26,.13),eye.w);
    vec3 s=mix(zen,rim,exp(-h*5.));
    float l=max(0.,dot(d,normalize(vec3(.94,.24,-.25))));
    return s+vec3(1.,.59,.23)*(.46*pow(l,12.)+3.*pow(l,650.));
}
vec3 display(vec3 c){
    c=max(c,vec3(0));
    return sqrt(clamp(c*(2.51*c+.03)/(c*(2.43*c+.59)+.14),0.,1.));
}
float boxShadow(vec2 d, float len){
    float width=len>6.?1.:.59;
    d.x+=.5*len;
    vec2 halfSize=vec2(.5*len-.34,width);
    float contact=1.-smoothstep(0.,.54,length(max(abs(d)-halfSize,vec2(0))));
    vec2 cast=abs(d+vec2(.96,-.62)*(len>6.?1.9:1.))-halfSize;
    return max(.93*contact,.56*(1.-smoothstep(.0,.32,length(max(cast,vec2(0))))));
}
void main(){
    vec3 v=normalize(eye.xyz-P);
    float t=uv.x, dusk=eye.w, dist=length(eye.xyz-P);
    vec3 skyCol=sky(-v);
    if(t < -5.5){
        if(sizes.w>.5 || (sizes.x>6. && abs(P.x-eye.x)<6.)) discard;
        t=0.;
    } else if(t < -4.5){
        float a=atan(-v.z,-v.x);
        float ridge=.056+.066*cos(3.*a)+.028*noise(vec2(a*27.,1.))+.009*noise(vec2(a*190.,1.));
        if(-v.y<ridge) skyCol=mix(vec3(.16,.24,.31),vec3(.043,.04,.085),dusk)*(.9+.12*noise(P.xz*.19));
        else skyCol+=.13*noise(vec2(a*6.,v.y*34.))*smoothstep(.02,.23,-v.y);
        frag=vec4(display(skyCol),1.);
        return;
    }
    bool hill=sizes.x>6.;
    if(eye.z>7. && P.z>5.2 && P.z<11. && (hill ? t>-.5 || abs(t+3.)<.1 : P.y>0.)) discard;
    vec3 n=length(N)>.2?normalize(N):normalize(cross(dFdx(P),dFdy(P)));
    if(dot(n,v)<0.) n=-n;
    vec3 c=color.rgb;
    vec2 q=vec2(P.x+P.z,P.y);
    float ao=1., gloss=.012, rough=.74;
    float lampX=mod(P.x+12.,24.)-12.;
    vec3 lamp=vec3(-lampX,6.-P.y,sign(P.z)*6.5-P.z);
    float pool=42./(24.+dot(lamp,lamp));
    if(hill) pool=0.;
    vec3 emit=vec3(0.);
    if(t < -3.5){
        float soil=noise(P.xz*1.3)+.4*noise(P.xz*29.);
        c=mix(vec3(.24,.17,.10),c,smoothstep(.15,.83,soil))*(.62+.48*soil);
    } else if(t < -2.5) emit=c*3.;
    else if(t < -1.5){
        vec2 cell=q/vec2(1.86,3.);
        vec2 pane=fract(cell);
        float wear=noise(q*4.);
        c*=.81+.22*wear;
        if(pane.x>.12 && pane.x<.88 && pane.y>.24 && pane.y<.85 && abs(n.y)<.2){
            c=vec3(.12,.2,.26)*(.7+.5*wear);
            if(hash(floor(cell))>.74) emit=vec3(1.,.54,.22)*dusk;
            if(abs(pane.x-.5)<.023 || pane.y>.81) c=vec3(.44);
            gloss=.24;
        }
    } else if(t < -.5){
        vec2 st=P.xz;
        float grit=mix(noise(st*56.),.5,smoothstep(4.,20.,dist));
        float patch=noise(st*.65);
        float rut=abs(abs(abs(P.z)-2.)-(sizes.x>6.?1.05:.71));
        c*=.67+.26*patch+.39*grit-.14*exp(-rut*6.);
        if(hill){
            float breakUp=noise(st*9.);
            float seam=abs(mod(P.x+4.5,17.)-8.5+.43*(abs(P.z)-2.)+.19*(breakUp-.5));
            float repair=length(vec2((mod(P.x+6.5,31.)-15.5)*.64,abs(P.z)-3.03))+.23*breakUp;
            c*=1.-.39*(1.-smoothstep(.017,.062,seam))-.28*(1.-smoothstep(.78,.89,repair));
            c*=.92+uv.y*1.5+.16*breakUp;
        }
        if(P.z>0. && P.x>sizes.z && P.x<sizes.z+cars.z && rut<.11) c*=.45;
        if(abs(P.z)<.043 || abs(abs(P.z)-4.5)<.09 || abs(P.x)<.072)
            c=mix(c,vec3(.93,.88,.69),smoothstep(.08,.38,grit));
        if(P.x>=242. && P.x<243.2)
            c=mod(floor((P.x-242.)/.3)+floor(P.z/.3),2.)<.5?vec3(.93):vec3(.11);
        n=normalize(n+vec3(grit-.5,0,noise(st.yx*62.)-.5)*.11);
        gloss=.055+.035*patch;
        ao-=.87*max(boxShadow(st-vec2(cars.x,2.),sizes.x),boxShadow(st-vec2(cars.y,-2.),sizes.y));
        ao*=.52+.48*smoothstep(0.,1.1,abs(abs(P.z)-5.35));
        emit+=vec3(.04,.44,1.)*cars.w*exp(-2.*length(st-vec2(cars.x-sizes.x,2.)));
    } else if(t>11.5){
        if(sizes.w>.5 || (eye.z>7. && P.z>4.) || (P.z>-5. && P.z<6. && dist<15.)) discard;
        vec4 leaf=texture(texture0,vec2(t-12.,uv.y));
        if(leaf.a<.36) discard;
        c*=leaf.rgb;
        gloss=0.;
        n=normalize(n+vec3(0.,1.4,0.));
    } else if(t>7.){
        c*=texture(texture0,vec2(t-10.,uv.y)).rgb;
    } else if(t>.5 && t<3.){
        gloss=t>1.8?.56:.24;
        rough=t>1.8?.08:.18;
        c*=.84+.16*smoothstep(0.,.48,P.y-(hill?.1*P.x:0.));
    } else {
        c*=.87+.22*noise(q*22.);
    }
    vec3 sun=normalize(vec3(.84,.72,-.55));
    float diff=max(0.,dot(n,sun));
    vec3 ambient=mix(vec3(.51,.6,.77),vec3(.25,.28,.54),dusk)*(.77+.23*n.y);
    vec3 light=ambient+mix(vec3(1.46,1.18,.92),vec3(.63,.24,.13),dusk)*diff;
    if(hill){
        vec2 canopy=P.xz+vec2(-1.16,.76)*P.y;
        float shade=noise(canopy*.29)+.32*noise(canopy*2.7);
        light*=.58+.52*smoothstep(.35,.76,shade);
        light+=vec3(.10,.12,.08);
    }
    light+=vec3(.94,.88,.77)*pool*dusk*max(0.,dot(n,normalize(lamp)));
    vec3 r=reflect(-v,n);
    float f=pow(1.-clamp(dot(n,v),0.,1.),4.);
    vec3 env=sky(r)*smoothstep(-.2,.15,r.y)+vec3(.04);
    float spec=pow(max(0.,dot(r,sun)),mix(350.,9.,rough));
    spec+=pool*dusk*pow(max(0.,dot(r,normalize(lamp))),mix(160.,12.,rough));
    vec3 rgb=ao*(c*c*light+gloss*((.16+.7*f)*env+vec3(2.5,2.,1.6)*spec))+emit;
    frag=vec4(display(mix(rgb,skyCol,min(.74,dist*.0026))),1.);
}
