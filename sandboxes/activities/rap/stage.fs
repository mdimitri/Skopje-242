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
    if(mode.x>1.5){
        float hair=hash(floor(uv*vec2(180.,560.)));
        albedo*=mix(.91+.17*hair,1.,dye.a);
        glass=.42*dye.a;
    }else if(mode.x>.5){
        if(dye.a>.5) albedo*=texture(texture0,uv).rgb;
        else {
            // Print follows the jersey as the torso bends. The other panels use zero.
            float kit=round(dye.a*255.)-1.;
            vec2 chest=vec2((.25-uv.x)*6.28,uv.y-.64);
            vec3 printInk=dot(albedo,vec3(.3,.6,.1))>.53?vec3(.075,.066,.15):vec3(.98,.88,.66);
            if(kit>=0.){
                if(mod(kit,3.)==1.){
                    float slash=chest.y+chest.x*.37;
                    if(abs(slash)<.095 || abs(slash+.15)<.018)albedo=mix(albedo,printInk,.87);
                }else if(mod(kit,3.)==2.){
                    if(abs(chest.x)<.024) albedo=printInk;
                    if(abs(chest.x)>.12 && abs(chest.x)<.62 && abs(chest.y)<.064)
                        albedo=mix(albedo,printInk,mod(floor(uv.x*72.)+floor(uv.y*15.),2.));
                }else if(abs(chest.x)<.45 && abs(chest.y)<.095){
                    vec2 mark=vec2(fract(chest.x/.3+.5)-.5,chest.y/.19);
                    bool four=abs(chest.x)<.15;
                    bool horizontal=abs(mark.y)<.08||(!four&&abs(mark.y)>.36);
                    bool vertical=(mark.x>.23&&(four||mark.y>0.))||(mark.x<-.23&&(four?mark.y>0.:mark.y<0.));
                    if(abs(mark.x)<.38&&(horizontal||vertical)) albedo=printInk;
                }
            }
            float stitch=abs(fract(uv.x*2.)-.5);
            albedo*=.97+.08*grit-.26*smoothstep(.48,.5,stitch);
        }
    }else{
        vec2 art=vec2(2.);
        float panel=0.;
        bool pavement=N.y>.9 && p.y<.001;
        if(pavement) art=(p.xz-vec2(0.,.66))/vec2(2.52,-2.52)+.5;
        if(N.z>.9 && abs(p.z+4.825)<.014 && abs(p.x)>3.05){
            panel=p.x<0.?1.:2.;
            art=vec2(p.x-sign(p.x)*3.94,p.y-.83)/vec2(1.76,1.66)+.5;
        }
        float chips=hash(floor(st*51.))*.3+hash(floor(st*137.))*.7;
        if(all(lessThan(abs(art-.5),vec2(.5)))){
            vec2 size=vec2(textureSize(texture0,0));
            vec2 stamp=vec2((art.x+panel)*size.y/size.x,art.y);
            vec4 tag=texture(texture0,stamp);
            // Bare concrete shows through chipped paint, especially along slab joints.
            vec2 q=st+vec2(.007,-.009)*grit;
            float fleck=hash(floor(q*11.))*.44+hash(floor(q*31.))*.56;
            float erosion=.54*chips+.46*fleck;
            vec2 seam=abs(fract(st*vec2(.85,1.7)+.5)-.5);
            float joint=pavement ? 1.-smoothstep(.0,.055,min(seam.x,seam.y)) : 0.;
            float scrape=hash(floor(vec2(q.x+q.y*.37,q.y-q.x*.37)*vec2(4.,144.)));
            float coat=smoothstep(.285,.456,erosion-.16*joint-.16*smoothstep(.88,.99,scrape));
            coat*=1.-smoothstep(.443,.493,max(abs(art.x-.5),abs(art.y-.5)));
            float soot=hash(floor(q*vec2(25.,3.)))*.5+hash(floor(q*vec2(52.,5.)))*.5;
            vec3 pigment=mix(tag.rgb,vec3(.36,.30,.24),.08+.31*smoothstep(.55,.89,soot));
            albedo=mix(albedo,pigment*1.14,tag.a*coat*.94);
        }
        float dirt=hash(floor(st*3.))+hash(floor(st*12.))+chips;
        albedo*=1.-.37*smoothstep(1.75,2.7,dirt);
        if(N.y<.3) albedo*=1.-.42*exp(-abs(p.y)*3.5)*dirt*.58;
        float stain=hash(floor(st*6.));
        // Rain streaks under joints, uneven wet patches and ingrained paving dirt.
        vec2 plane=vec2(st.x,p.y);
        float runoff=hash(floor(plane*vec2(19.,.8)))*.65+hash(floor(plane*vec2(73.,2.)))*.35;
        float soil=exp(-max(0.,p.y)*2.3)*smoothstep(.38,.94,runoff);
        if(abs(N.y)<.45 && dye.a<.8)
            albedo*=1.-.33*soil-.13*smoothstep(.72,.94,runoff);
        if(N.y>.9 && p.y<.01){
            float wet=sin(p.x*3.+sin(p.z*4.))+cos(p.z*3.+sin(p.x*2.))+grit*.75;
            float oil=smoothstep(.7,1.8,wet);
            albedo*=1.-.23*oil;
            glass=max(glass,.21*oil);
            for(int side=-1;side<=1;side+=2){
                vec2 d=p.xz-vec2(float(side)*6.82,-1.03);
                albedo*=.43+.57*smoothstep(.48,1.25,length(d*vec2(.46,.93)));
            }
        }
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
    vec3 lit=pow(max(albedo,0.),vec3(2.2))*(sky*(.35+.17*N.y)+
        vec3(1.,.75,.49)*diffuse*(2.15-1.6*mode.z)+vec3(1.3,.52,.21)*mode.z*9./(3.+dot(p.xz,p.xz)));
    lit+=vec3(.11,.35,.68)*rim*rim*(.19+.44*mode.z)*smoothstep(.05,.95,N.x);
    lit+=gloss*(.022+.38*glass)+rim*sky*(.045+.3*glass);
    if(glass>.5)lit+=mode.z*vec3(1.,.57,.18)*step(.56,hash(floor(st/2.)));
    lit=mix(lit,sky,smoothstep(7.,48.,distance(eye,p))*.6);
    color=vec4(pow(lit/(lit+.76),vec3(.455)),1.);
}
