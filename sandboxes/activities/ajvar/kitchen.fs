#version 330
// Orthographic workbench. Surface coordinates use the same 800 x 500 units as input.
in vec2 fragTexCoord;
out vec4 finalColor;
uniform sampler2D texture0;
uniform vec4 state; // stage, seconds, rotation, fill
uniform vec4 pan;   // stirred phase, temperature, browning, guided peel
uniform vec4 mixing; // oil, stirring momentum, reduction, wood remaining
uniform vec4 peppers[5]; // visible heat, previous heat, roll, off the stove
uniform vec4 peel; // face mask, face number, pepper number, turn
const vec3 steel=vec3(.39,.385,.36);
const vec3 black=vec3(.078,.056,.045);
float hash(vec2 p) {
    vec3 v=fract(p.xyx*vec3(.1031,.103,.0973));
    v+=dot(v,v.yzx+33.33);
    return fract((v.x+v.y)*v.z);
}
float noise(vec2 p){
    vec2 i=floor(p),f=fract(p);
    f=f*f*(3.-2.*f);
    return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+1.),f.x),f.y);
}
float bell(float x, float width){return exp(-x*x/(width*width));}
vec3 wood(vec2 p){
    float row=floor(p.y/104.);
    float y=p.y+13.*noise(p*vec2(.004,.012))+31.*row;
    float grain=noise(vec2(p.x*.018,y*.59))+.5*noise(vec2(.003*p.x,y*.14));
    return vec3(.34,.155,.069)*(.78+.46*grain+.3*hash(vec2(row)))+
        .048*hash(floor(p))-.11*bell(mod(p.y,104.),2.);
}
vec3 pepper(vec3 p,float hot,float phase,int index,bool peeling){
    float angle=atan(p.x,p.z)+phase;
    vec2 uv=vec2(7.*angle+float(index)*31.,p.y*.095);
    float spots=noise(uv)+.38*noise(uv*2.7)+.13*noise(uv*8.);
    float burn=smoothstep(.86,1.14,hot*.92+.76*(spots-.55));
    float bubbles=smoothstep(.4,.96,hot)*sin(21.*spots);
    vec3 n=normalize(vec3(p.x+.075*sin(angle*4.)+.095*bubbles,p.y*.28+.095*cos(angle)+.07*bubbles,p.z));
    float light=max(0.,dot(n,normalize(vec3(-.57,-.42,.82))));
    float shine=pow(max(0.,dot(n,normalize(vec3(-.43,-.14,1)))),42.);
    vec3 flesh=mix(vec3(.86,.06,.018),vec3(.98,.22,.02),.26*spots);
    if(peeling){
        int strip=clamp(int((p.y+1.)*6.),0,11);
        bool bare=(int(peel.x)&(1<<strip))!=0;
        burn=bare ? 0. : max(.52,burn);
        if(bare) flesh=vec3(1.,.28,.045)*(.93+.13*sin(angle*24.+p.y*2.));
        if(!bare && pan.w>.5) return vec3(1.,.65,.18);
    }
    vec3 skin=mix(flesh,vec3(.13,.064,.026)*spots,burn);
    skin+=.048*sin(38.*p.y+spots*4.)*hot*min(1.,1.-burn);
    return skin*(.36+.84*light)+(.12+.47*shine)*(.48+.48*spots)*(1.-burn*.8)*vec3(1.,.78,.53);
}
vec3 roast(vec2 xy,vec3 col,bool peeling){
    int i=peeling ? int(peel.z) : clamp(int((xy.x-25.)/150.),0,4);
    vec4 h=peppers[i];
    float y=(xy.y-253.)/(peeling?204.:144.);
    float x=(xy.x-(peeling ? 400. : 100.+150.*float(i)))/(peeling?145.:53.);
    float k=float(i);
    x+=.19*sin(3.*y+k)*y+.25*y*y;
    float r=pow(max(0.,1.-y*y),.37)*(.88-.39*y+.048*sin(y*8.+k)+.015*sin(y*32.));
    float a=peeling ? peel.w : h.z;
    r*=1.+.045*cos(3.*a+5.*y);
    col*=1.-.56*smoothstep(-.4,.15,r-abs(x-.17))*(1.-smoothstep(.91,1.13,abs(y-.07)));
    if(y<-.82 && y> -1.26 && abs(x-.17*sin(6.*y))<.064+.36*smoothstep(-1.06,-.84,y))
        col=vec3(.38,.47,.105)*(.77+.24*sin(x*40.));
    if(abs(x)<r){
        float u=x/r,z=sqrt(max(0.,1.-u*u));
        float hot=min(1.7,mix(h.x,h.y,smoothstep(.0,.32,-cos(atan(u,z)+a))));
        col=pepper(vec3(u,y,z),hot,a,i,peeling);
    }
    return col;
}
vec3 jar(vec2 p,vec3 col){
    // Frontal ray intersection with a turned glass profile and a cylindrical paper label.
    float x=p.x, y=p.y;
    col*=1.-.82*bell(x,182.)*bell(y-195.,18.);
    float radius=151.-20.*smoothstep(125.,172.,-y)-7.*smoothstep(178.,195.,y);
    float u=clamp(x/radius,-1.,1.);
    float z=sqrt(max(0.,1.-u*u)),a=asin(u);
    y-=z*9.;
    float spec=bell(u+.78,.04)+.35*bell(u+.61,.11)+.85*bell(u-.91,.025);
    if(abs(x)<radius && y> -175. && y<191.){
        vec2 uv=vec2(a*137.+state.z*137.,y);
        float pulp=noise(uv*.21)+.53*noise(uv*.55)+.35*noise(uv*.041);
        vec3 food=mix(vec3(.36,.027,.009),vec3(1.,.28,.025),clamp(pulp*.86-.18,.0,1.));
        food+=vec3(.56,.36,.065)*smoothstep(.85,.96,noise(uv*.32));
        float level=172.-state.w*340.+4.*noise(vec2(x*.1,5.));
        vec3 body=mix(col*.66+vec3(.1,.085,.055),food,smoothstep(level-1.,level+1.,y));
        body*=.45+.53*z-.24*u;
        body+=spec*.55+bell(y-level,2.)*.26+bell(y+151.,3.)*.28;
        body+=vec3(.52,.46,.31)*(bell(abs(x)-radius+3.,2.)+bell(y-186.,2.));
        if(y>174.) body=mix(body,vec3(.48,.38,.22),.5+.23*sin(y*2.+7.*u));
        float arc=mod(a+state.z+3.141593,6.283186)-3.141593;
        if(state.x>=5. && abs(arc)<1.53 && abs(y-14.)<109.){
            vec2 t=vec2(.5+arc/3.06,.5+(y-14.)/218.);
            body=texture(texture0,t).rgb*(.45+.59*z-.18*u)+spec*.062;
        }
        col=body;
    }
    if(state.x<5.){
        float rim=length(vec2(x,(p.y+168.)*5.));
        if(rim<133.) col=vec3(.15,.077,.032)+bell(rim-127.,3.)*.52+bell(rim-131.,1.);
    }
    if(abs(x)<140. && y> -206. && y< -169. && state.x>=5.){
        float shine=.65+.26*cos(x*.058)+.1*sin(x*1.95)+.32*sin(y*.48);
        col=vec3(.94,.58,.15)*shine+spec*.5;
    }
    float d=length(vec2(x,(p.y+201.)*6.));
    if(state.x>=5. && d<140.) col=vec3(.81,.47,.115)*(.94+.26*sin(x*.016)+.36*bell(d-128.,2.));
    return col;
}
void main(){
    vec2 xy=fragTexCoord*vec2(800.,500.),p=xy-vec2(400.,250.);
    vec3 c=wood(xy);
    int s=int(state.x);
    float t=state.y;
    if(s==0){
        vec2 b=abs(p);
        if(b.x<379. && b.y<209.){
            float g=mod(xy.x,18.);
            c=steel*(.32+.17*hash(floor(xy))+.16*noise(xy*.04));
            c+=vec3(.56,.097,.012)*(.66+.34*sin(t*4.+noise(xy*.012)*24.))*smoothstep(144.,212.,b.y);
            c*=.53+.47*smoothstep(1.,5.,g);
            c+=.12*bell(g-5.,1.2);
            if(b.y>198. || b.x>369.) c=steel*(.66+.23*sin(xy.y*.6));
        }
        int slot=clamp(int((xy.x-25.)/150.),0,4);
        if(peppers[slot].w<.5) c=roast(xy,c,false);
    }else if(s==1){
        if(abs(p.x)<310. && abs(p.y)<229.) c=wood(xy.yx)*1.62+vec3(.17,.13,.057);
        c=roast(xy,c,true);
    }else if(s==3){
        float d=length(p),a=atan(p.y,p.x);
        c*=1.-.65*bell(d-206.,37.);
        if(d<225.) c=steel*(.98+.44*cos(a*3.)+.18*sin(d*1.7))+.22*bell(d-219.,2.);
        if(d<206.){
            float w=pan.x*.28*exp(-d*.004)+.15*sin(t*2.+d*.06);
            vec2 v=vec2(cos(a+w),sin(a+w))*d;
            float f=noise(v*.04)+.4*noise(v*.29)+.15*noise(v*.7);
            c=mix(vec3(.43,.025,.004),vec3(1.,.31,.04),f*.79);
            c+=.35*pow(max(0.,sin(d*.29+f*7.)),12.);
            float trail=length(p-128.*vec2(cos(pan.x),sin(pan.x)));
            c*=1.-.52*bell(trail,47.)*smoothstep(0.,2.,mixing.y);
            c+=vec3(.48,.26,.03)*smoothstep(.48,.84,mixing.x)*smoothstep(.81,1.08,f);
            c*=1.-.12*mixing.z;
            c*=1.-.55*pan.z-.38*smoothstep(188.,206.,d);
            vec2 q=fract(v/33.)-.5;
            float r=.21*max(0.,sin(3.*t+40.*hash(floor(v/33.))))*smoothstep(40.,85.,pan.y);
            if(length(q)<r) c*=.72+.65*abs(q.y)/r;
        }
    }else if(s>=4) c=jar(p,c);
    c*=1.08-.32*dot(p/vec2(540.,360.),p/vec2(540.,360.));
    finalColor=vec4(c,1.);
}
