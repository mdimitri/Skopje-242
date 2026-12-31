#version 330
in vec3 p,n;
in vec2 uv;
in vec4 dye;
uniform vec4 mode;
uniform vec3 eye;
uniform sampler2D texture0;
out vec4 color;

float hash(vec2 v){
    vec3 a=fract(vec3(v.xyx)*vec3(.1031,.103,.0973));
    a+=dot(a,a.yzx+33.33);
    return fract((a.x+a.y)*a.z);
}
void main(){
    if(mode.y>.5){ color=vec4(mix(vec3(.35,.30,.29),vec3(.23,.18,.21),mode.z)+.035*hash(floor(p.xz*185.)),1.);return; }
    vec3 N=normalize(n), V=normalize(eye-p);
    vec2 st=abs(N.y)>.7?p.xz:vec2(p.x+p.z,p.y);
    float grit=hash(floor(st*185.))-.5;
    float glass=step(.98,dye.a)*(1.-mode.x);
    vec3 albedo=dye.rgb;
    if(mode.x>.5){
        albedo*=texture(texture0,uv).rgb;
    }else{
        vec2 art=vec2(2.);
        if(N.y>.9 && p.y<.001) art=(p.xz-vec2(0.,.66))/vec2(2.1,-2.1)+.5;
        if(N.z>.9 && abs(p.z+4.825)<.014 && abs(p.x)>3.05)
            art=(vec2(abs(p.x),p.y)-vec2(3.94,.83))/1.66+.5;
        float chips=hash(floor(st*51.))*.3+hash(floor(st*137.))*.7;
        if(all(lessThan(abs(art-.5),vec2(.5)))){
            vec4 tag=texture(texture0,art);
            albedo=mix(albedo,tag.rgb,tag.a*smoothstep(.15,.43,chips)*.91);
        }
        float dirt=hash(floor(st*3.))+hash(floor(st*12.))+chips;
        albedo*=1.-.37*smoothstep(1.75,2.7,dirt);
        if(N.y<.3) albedo*=1.-.42*exp(-abs(p.y)*3.5)*dirt*.58;
        float stain=hash(floor(st*6.));
        if(N.y>.9 && p.y<.01){
            vec2 tile=fract(st*vec2(.85,1.7));
            float edge=min(min(tile.x,1.-tile.x),min(tile.y,1.-tile.y));
            albedo*=.74+.17*hash(floor(st*vec2(.85,1.7)))+.12*smoothstep(.001,.012,edge);
            albedo*=.88+.12*smoothstep(.0,.08,edge);
            albedo*=1.-.3*exp(-abs(length(p.xz)-2.15)*45.);
        }
        albedo*=.94+.08*stain+grit*.17;
    }
    N=normalize(N+vec3(grit,.03,-grit)*mix(.09,.008,glass));
    vec3 L=normalize(vec3(-.63,1.,.48));
    float diffuse=max(0.,dot(N,L));
    float gloss=pow(max(0.,dot(normalize(L+V),N)),mix(12.,80.,glass));
    float rim=pow(1.-abs(dot(N,V)),3.);
    vec3 sky=mix(vec3(.64,.77,.94),vec3(.12,.18,.38),mode.z);
    vec3 lit=pow(max(albedo,0.),vec3(2.2))*(sky*(.52+.22*N.y)+
        vec3(1.,.73,.49)*diffuse*(1.6-mode.z)+vec3(1.3,.52,.21)*mode.z*9./(3.+dot(p.xz,p.xz)));
    lit+=gloss*(.022+.38*glass)+rim*sky*(.045+.3*glass);
    if(glass>.5)lit+=mode.z*vec3(1.,.57,.18)*step(.56,hash(floor(st/2.)));
    lit=mix(lit,sky,smoothstep(7.,48.,distance(eye,p))*.6);
    color=vec4(pow(lit/(lit+.76),vec3(.455)),1.);
}
