#version 330
in vec3 N,P,q;
in vec2 uv;
in vec4 tint;
uniform sampler2D texture0;
uniform vec4 fx,view,recipe;
uniform vec4 skin[20];
out vec4 finalColor;
float hash(vec2 p){
    vec3 v=fract(p.xyx*vec3(.1031,.103,.0973));
    v+=dot(v,v.yzx+33.33);
    return fract((v.x+v.y)*v.z);
}
float noise(vec2 p){
    vec2 i=floor(p),f=fract(p);
    f=f*f*(3.-2.*f);
    return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+1.),f.x),f.y);
}
float bell(float x,float w){return exp(-x*x/(w*w));}
vec3 daylight(vec3 position,vec3 normal,vec3 key){
    vec2 p=position.xz-key.xz*position.y/key.y;
    float g=noise(p*1.32+view.z*.03)+.42*noise(p*6.2)+.18*noise(p*20.);
    float sun=.17+.83*smoothstep(.53,.81,g);
    vec3 sky=vec3(.48,.53,.63)*(.85+.15*normal.y);
    return sky+sun*vec3(.86,.74,.57)*max(0.,dot(normal,key));
}
vec3 floral(vec3 enamel,vec3 p){
    vec2 st=vec2(atan(p.x,p.z)*1.91,(p.y+42.)*.014);
    vec2 v=vec2(fract(st.x+.5)-.5,st.y);
    vec3 paint=enamel;
    if(abs(v.y)<.46 && abs(v.x+.11*sin(v.y*7.))<.014)paint=vec3(.19,.35,.15);
    for(int i=-1;i<=1;i+=2){
        float s=float(i);
        vec2 leaf=v-vec2(.21*s,-.12+.05*s);
        leaf.y-=s*.66*leaf.x;
        if(length(leaf*vec2(6.6,14.))<1.)paint=vec3(.14,.37,.19);
        vec2 bud=v-vec2(.36*s,.15+.04*s);
        if(length(bud)<.078+.018*cos(5.*atan(bud.y,bud.x)))paint=vec3(.16,.33,.62);
    }
    vec2 rose=v-vec2(-.08,.145);
    float a=atan(rose.y,rose.x);
    if(length(rose)<.18+.039*sin(6.*a))paint=mix(vec3(.57,.043,.052),vec3(.99,.31,.26),.5+.5*cos(6.*a));
    if(length(rose)<.059)paint=vec3(.98,.64,.12);
    if(abs(st.y+.419)<.016)paint=vec3(.1,.24,.46);
    return paint;
}
// Skin, seeds and browning follow the batch onto the bread and into saved jars.
vec3 seasoning(vec3 base,vec2 p){
    base*=mix(vec3(1.),vec3(.40,.48,.34),recipe.z*.01);
    base+=recipe.z*.00036*vec3(.32,.54,.08);
    vec2 st=p*.068+.37*vec2(noise(p*.049),noise(p.yx*.038+11.));
    st.x+=hash(vec2(floor(st.y),1.));
    vec2 cell=floor(st);
    vec2 d=fract(st)-.5-.37*(vec2(hash(cell+17.),hash(cell+56.))-.5);
    float h=hash(cell+7.);
    float a=6.28*hash(cell+83.);
    d=mat2(cos(a),-sin(a),sin(a),cos(a))*d*(.89+.48*hash(cell+37.));
    if(h<recipe.x*.014){
        d.y+=.07*sin(8.*d.x);
        float flake=length(d*vec2(2.4,5.6))+.43*noise(p*.53);
        base=mix(base,vec3(.092,.028,.016),1.-smoothstep(.97,1.18,flake));
    }
    if(hash(cell+32.)<recipe.y*.009){
        vec2 seed=(d-vec2(.07,-.04))*vec2(4.7,6.6);
        float r=length(seed);
        vec3 gold=mix(vec3(1.,.86,.51),vec3(.67,.36,.065),smoothstep(.48,1.,r));
        base=mix(base,gold,1.-smoothstep(.86,1.12,r));
    }
    return base;
}
void main(){
    int m=int(tint.a*255.+.5);
    vec3 eye=abs(view.w)>1.?normalize(vec3(view.xy,view.w)-P):vec3(0,view.x,view.y);
    vec3 n=normalize(N);
    if(dot(n,eye)<0.)n=-n;
    vec3 key=normalize(vec3(-.57,.82,.16));
    vec3 c=tint.rgb;
    float shine=.08,alpha=1.;
    vec2 b=P.xz+P.yy*.67;
    float speck=hash(floor(b*1.6));
    if(view.w==-1.){
        eye=normalize(vec3(view.xy,0)-P);
        if(dot(n,eye)<0.)n=-n;
        if(m==25 && abs(n.y)<.6){
            vec2 tile=P.xy*3.;
            c*=.81+.16*hash(floor(tile))+.1*noise(tile*11.);
            if(P.y<1.6){
                c*=vec3(.69,.94,.87);
                if(min(fract(tile.x),fract(tile.y))<.021)c*=.58;
            }
        }
        if(m==16){
            vec2 w=fract(uv);
            if(abs(n.y)<.6){
                float j=hash(floor(uv)+floor(P.xz*.08));
                if(abs(w.x-.5)<.31 && abs(w.y-.5)<.34){
                    c=vec3(.86,.82,.72);
                    if(abs(w.x-.5)<.273 && abs(w.y-.5)<.298 && abs(w.x-.5)>.02)
                        c=mix(vec3(.12,.17,.22),vec3(.57,.63,.64),j);
                    if(w.y<.27 && j>.61)c=vec3(.84,.34,.12);
                }else c=c*1.35*(.95+.12*noise(P.xy*5.))-.16*bell(w.y,.082);
            }
        }
        if(m==17){
            vec2 tile=P.xz*1.58;
            vec2 edge=abs(fract(tile+noise(tile*38.)*.012)-.5);
            c*=.81+.22*hash(floor(tile))+.15*hash(floor(tile*112.))+.096*noise(tile*9.);
            c*=1.-.6*smoothstep(.488,.5,max(edge.x,edge.y));
            if(hash(floor(tile*9.))>.976 && length(fract(tile*9.)-.5)<.29)c*=vec3(.76,.55,.16);
        }
        if(m==18)c*=.65+.65*noise(vec2(P.x*42.,P.y*9.));
        if(m==20 && noise(uv*vec2(12.,6.))>.58)c*=.12;
        c*=daylight(P,n,key);
        if(m==11)c=vec3(.13,.07,.06);
        finalColor=vec4(mix(c,vec3(.96,.88,.77),min(.68,-P.z*.007)),
                        m==11?(1.-smoothstep(.2,1.,length(q.xz)))*fx.x:1.);
        return;
    }
    if(m==30){
        // Woven linen, counted-thread diamonds and paired red selvedges.
        vec2 st=q.xz;
        float border=214.-abs(st.x);
        float stitch=fract(st.x*1.41)*fract(st.y*1.2);
        float weave=.85+.055*sin(st.x*6.)+.053*sin(st.y*5.7)+.095*hash(floor(st*3.2));
        c=vec3(.95,.88,.72);
        vec3 dye=vec3(.67,.065,.044);
        if(border<6. || abs(border-14.)<1.6 || abs(border-55.)<2. || abs(border-60.)<.85)c=dye;
        vec2 cell=floor(vec2(border-34.,mod(st.y+20.,40.)-20.)/1.55+.5);
        float diamond=abs(cell.x)+abs(cell.y);
        if((diamond<12. && diamond>=9.) || diamond<3. || (diamond<7. && min(abs(cell.x),abs(cell.y))<1.))c=dye;
        if(diamond>=6. && diamond<8.)c=vec3(.12,.22,.28);
        if(abs(mod(st.y+12.,80.)-6.)<.82)c*=.76;
        c*=weave;
        shine=.03;
    }
    if(m==31){
        c*=.81+.14*noise(vec2(uv.x*70.,uv.y*4.))+.11*speck;
        c+=vec3(.09,.008,.055)*sin(uv.x*85.+noise(q.xy));
    }
    if(m==28){
        vec2 st=q.xz*2.9+vec2(fx.y,fx.z*1.5);
        float cloud=noise(st)+.47*noise(st*2.35)+.17*noise(st*5.);
        float density=1.-smoothstep(.08,1.08,length(q.xz)+.49*(.94-cloud));
        finalColor=vec4(c*(.91+.1*cloud),density*fx.x);return;
    }
    if(m==29){
        finalColor=vec4(c,fx.x*.41*(1.-smoothstep(0.,.99,length(q.xz))));return;
    }
    if(m==27){
        float dist=length(q.xz)+.23*noise(b*.068+fx.x);
        if(dist>1.)discard;
        finalColor=vec4(c+.31*bell(dist-.94,.037),.53);return;
    }
    if(m==2 || m==4 || m==14){
        vec2 st=(q.xz+q.yy*vec2(.31,1.2));
        if(length(st)<3.)st=b;
        float p=noise(st*.064)+.47*noise(st*.24)+.34*noise(st*.9);
        float pits=hash(floor(st*1.9));
        float rust=smoothstep(1.40,1.54,p+.22*pits);
        if(m==2)rust*=.18;
        n=normalize(n+vec3(dFdx(p),dFdy(p),pits-.5)*(.08+.45*rust));
        c=mix(c,vec3(.21,.12,.064)+vec3(.31,.14,.054)*pits,rust);
        c*=.85+.14*noise(st*.028)+.1*pits;
    }
    if(m==1 || m==9){
        float row=floor(b.y*.011);
        float y=b.y+noise(b*.011)*11.+21.*row;
        float g=noise(vec2(b.x*.018,y*.53))+.5*noise(vec2(b.x*.003,y*.14));
        c*=.77+.34*g+.05*speck;
        if(m==1)c*=.88+.22*hash(vec2(row))-.45*bell(mod(b.y,91.),2.);
        if(m==1 && fx.x>0.){
            float grain=noise(vec2(.013*P.x,.084*P.z));
            c*=.78+.22*grain+.17*sin(P.z*.49+grain*17.+4.*noise(P.xz*.011));
        }
        c*=.83+.14*noise(b*.012);
        shine=.035;
    }else if(m==2){
        vec3 r=reflect(-eye,n);
        c*=.64+.47*noise(vec2(5.*r.x+2.*r.y,r.z*2.))+.18*speck;
        c+=.28*bell(r.y+.04,.16)+.14*bell(r.x-.54,.08);
        shine=.62;
    }else if(m==3){
        // Baked blisters rise and burst in broken, longitudinal patches.
        float t=uv.x, a=uv.y;
        vec2 st=vec2(24.*t+fx.z,3.8*a);
        float h=mix(fx.x,fx.y,smoothstep(-.46,.46,cos(a)));
        float g=noise(st*.62)+.4*noise(st*1.8)+.12*noise(st*6.);
        float nearest=100., removed=0.;
        for(int i=0;i<20;i++){
            vec2 delta=vec2(6.*(t-skin[i].x)+.12*(g-.5),sin(.5*(a-skin[i].y))*1.65);
            float ds=dot(delta,delta)/(.12+skin[i].z);
            if(ds<nearest){nearest=ds;removed=skin[i].w;}
        }
        float f=noise(vec2(7.*t+fx.z,a*3.))+.29*noise(vec2(28.*t,9.*a))+.18*noise(st*3.);
        float scorch=smoothstep(.81,1.01,h*.73+.81*(f-.43)+.15*(g-.74)-.23*(1.-abs(cos(a))));
        float peel=step(.5,removed);
        if(fx.w>0.)scorch=max(.23,scorch);
        scorch*=1.-peel;
        float split=sin(28.*a+5.*sin(t*16.+fx.z)+g*3.);
        n=normalize(n+vec3(.085*cos(g*31.),.06*sin(90.*t+g),.12*split)*smoothstep(.2,.82,h));
        c=mix(c,vec3(.86,.119,.024),smoothstep(.38,1.04,h));
        c=mix(c,vec3(.052,.026,.037)+vec3(.058,.024,.016)*g,scorch);
        c=mix(c,vec3(.94,.24,.055)*(.85+.16*f+.052*split),peel);
        c*=mix(vec3(1.),vec3(.47,.51,.36),smoothstep(1.04,1.48,h));
        if(fx.w>1.5 && fx.w!=3. && peel<.5)c=mix(c,vec3(1.,.72,.09),.55);
        if(removed<-.5)c+=vec3(.3,.18,.04);
        float wrinkle=sin(121.*t+15.*a+9.*f+4.*sin(18.*a+15.*t));
        float cooked=smoothstep(.38,.93,h);
        n=normalize(n+vec3(.15*wrinkle,.09*sin(8.*g),.11*cos(16.*f))*cooked);
        c*=.84+.16*g+.067*wrinkle*cooked;
        c*=.81+.21*smoothstep(-.4,.4,n.y);
        float sheen=bell(n.x+.34,.24)*bell(n.z-.38,.34);
        c+=vec3(.31,.18,.13)*sheen*(.34+.65*f);
        shine=.87-.29*peel-.26*scorch;
        if(fx.w>0.){
            float slit=length(vec2((t-.29)/.243,sin(a*.5)/.37));
            if(slit<1.){
                c=vec3(.54,.075,.025)*(.8+.41*g)+vec3(.40,.18,.05)*bell(slit-.93,.092);
                if(fx.w<3. && t<.46)c+=vec3(.44,.24,.093)*bell(abs(sin(a))-.35+.4*t,.072);
                shine=.12;
            }
        }
    }else if(m==4){
        c*=.56+.21*speck+.36*noise(b*.07)+.15*noise(b*.24);
        if(dot(q.xz,q.xz)>35000.)c+=.051*sin(length(q.xz)*3.);
        shine=.035;
    }else if(m==5 || m==6){
        vec4 field=texture(texture0,uv);
        vec2 st=m==5?uv*32.+(field.ba-.5)*1.6:(P.xz+P.yy*vec2(.56,1.1))*.132;
        if(m==6 && abs(n.y)<.68)st=vec2(P.x+P.z*.21,P.y)*.135;
        float pulp=noise(st)+.6*noise(st*2.5)+.2*noise(st*6.);
        c=mix(vec3(.36,.028,.012),vec3(.99,.23,.038),pulp*.77);
        c+=vec3(.35,.25,.07)*smoothstep(.82,.93,noise(st*1.7));
        if(m==5){
            float oil=smoothstep(.38,.93,field.r);
            c=mix(c,vec3(1.,.71,.105),oil*.85);
            vec2 g=vec2(dFdx(field.g),dFdy(field.g));
            n=normalize(n+vec3(-g.x*5.,0.,-g.y*5.));
            c*=.53+.47*smoothstep(.15,.5,field.g);
            c+=vec3(.18,.09,.04)*smoothstep(.52,.77,field.g);
            vec2 w=fract(st*.58)-.5;
            float bubble=max(0.,sin(view.z*3.+hash(floor(st*.58))*32.))*.19*fx.z;
            if(length(w)<bubble)c*=.68+.72*abs(w.x)/bubble;
        }
        vec2 food=m==5?uv*354.+(field.ba-.5)*17.:P.xz+P.yy*vec2(.47,.75);
        c=seasoning(c,food);
        n=normalize(n+vec3(.12*sin(pulp*10.),0.,.16*cos(pulp*12.)));
        shine=.23;
    }else if(m==7){
        c=texture(texture0,uv).rgb;
        shine=.035;
    }else if(m==8){
        c*=texture(texture0,uv).rgb;
    }else if(m==10){
        float fres=pow(1.-abs(dot(n,eye)),3.);
        float spec=bell(dot(n,normalize(vec3(-.76,.1,.64)))-1.,.035);
        c=vec3(.93,.98,.92);
        alpha=.078+.56*fres+.44*spec+.41*bell(n.x+.62,.031)+.31*bell(n.x-.8,.052);
        shine=.7;
    }else if(m==11){
        c=vec3(.12,.049,.026);
        alpha=(1.-smoothstep(.24,1.,length(q.xz)))*fx.x;
        shine=0.;
    }else if(m==12){
        vec2 st=q.xz+.22*q.yy;
        float fibre=noise(st*.23)+.46*noise(st*.79)+.27*hash(floor(st*1.7));
        if(uv.y>.5){
            float holes=0.;
            for(int i=0;i<2;i++){
                vec2 cell=st*vec2(.082,.107)*float(1+2*i);
                vec2 seed=floor(cell);
                vec2 d=fract(cell)-.25-.5*vec2(hash(seed),hash(seed+14.));
                float radius=.04+.21*hash(seed+2.);
                holes+=1.-smoothstep(.41,1.3,length(d)/radius+.36*(fibre-.8));
            }
            c=mix(vec3(.64,.42,.26),vec3(.87,.75,.55),.81*fibre);
            c*=1.-.39*min(1.3,holes);
            c=mix(c,vec3(.55,.28,.10),smoothstep(.87,.998,uv.x)*.59);
            n=normalize(n+vec3(dFdx(holes-fibre),0.,dFdy(holes-fibre))*.38);
        }else{
            c=mix(vec3(.26,.09,.032),vec3(.72,.37,.11),.65*fibre);
            c*=.62+.42*bell(uv.x-.52,.4);
        }
        if(uv.y>.5 && uv.y<1.5){
            vec2 coords=q.xz/vec2(360.,240.)+.5;
            float amount=texture(texture0,coords).r;
            float edge=smoothstep(.15,.55,amount-.38*noise(st*.24));
            float pulp=noise(q.xz*.168)+.5*noise(q.xz*.52)+.22*hash(floor(q.xz));
            float ridges=sin(.77*q.z+4.*noise(q.xz*.034));
            vec3 ajvar=mix(vec3(.44,.037,.017),vec3(.98,.28,.05),pulp*.75+.06*ridges);
            ajvar=seasoning(ajvar,q.xz);
            c=mix(c,ajvar,edge);
            n=normalize(n+edge*vec3(.17*sin(15.*pulp),0.,.16*cos(12.*pulp)));
        }
        shine=.013;
    }else if(m==13){
        c=texture(texture0,uv).rgb;
        finalColor=vec4(c,1.);return;
    }else if(m==33){
        vec2 st=vec2(uv.x+fx.y,uv.y);
        float fibre=noise(st*vec2(9.,6.))+.38*noise(st*28.);
        float film=fx.x*(.68+.46*noise(st*vec2(2.,11.))+.56*fx.z);
        float layer=film+.48*fibre-.39-.66*abs(uv.y-.64)-.15*(1.-fx.w);
        if(layer<0.)discard;
        c=mix(vec3(.99,.50,.056),vec3(.69,.083,.01),smoothstep(.0,.27,layer));
        c*=.64+.48*fibre;
        n=normalize(n+vec3(dFdx(fibre),0.,dFdy(fibre))*.55);
        shine=.61;
    }else if(m==32){
        // Dark enamel with a hand-painted rose garland between two ivory pinstripes.
        if(length(q.xz)>187.+.16*q.y && q.y< -6.){
            vec3 paint=floral(c,vec3(q.x,q.y+15.,q.z));
            if(any(notEqual(c,paint)))c=paint*1.23+vec3(.12,.10,.045);
            float band=abs(q.y+57.);
            if(abs(band-37.)<1.6 || abs(band-42.)<.85)c=vec3(.99,.83,.56);
            if(abs(band-32.)<1.6 && cos(atan(q.x,q.z)*84.)>.44)c=vec3(.99,.49,.21);
        }
        c*=.93+.09*speck;
        shine=.45;
    }else if(m==14){
        c*=.84+.16*noise(b*.02);
        c+=.17*bell(dot(n,eye)-.49,.18);
        c+=.16*bell(n.x+.55,.09);shine=.42;
    }
    if(m==26){
        vec2 weave=fract(uv*vec2(8.,13.));
        float check=step(.73,weave.x)+step(.73,weave.y);
        c=mix(c,vec3(.69,.092,.04),.47*check);
        c*=.84+.16*speck;
    }
    if(m==21){
        float flame=noise(uv*vec2(8.,3.)+vec2(0.,view.z*4.));
        finalColor=vec4((vec3(1.,.26,.012)+flame*vec3(.16,.54,.04))*(.21+fx.x*(.4+flame)),1.);
        return;
    }else if(m==22){
        float grain=noise(vec2(uv.x*37.,uv.y*3.))+noise(q.xy*1.6);
        c*=.53+.46*grain;
        n=normalize(n+vec3(.26*grain-.23,0.,0.));
    }else if(m==23){
        c*=.89+.15*sin(length(q.xy+vec2(0.,17.))*1.67)+.1*speck;
    }else if(m==24){
        if(length(q.xz)>89. && q.y>-76. && q.y<-7.)c=floral(c,q);
        c*=.89+.085*speck+.05*noise(b*.09);
        shine=.47;
    }
    // Local grain under varnish, crazed enamel, glass dimples. Keep labels and food clean.
    if(m==1 || m==9 || m==24 || m==32 || m==10){
        vec2 st=q.xz+q.yy*vec2(.73,.41);
        float wood=(m==1 || m==9)?1.:0.;
        float relief=noise(st*vec2(.25-.22*wood,.57))+.25*noise(st*1.1);
        vec3 bump=vec3(dFdx(relief),dFdy(relief),0.);
        n=normalize(n+bump*(m==10?.041:.24));
        if(m==24 || m==32){
            float lip=abs(n.y);
            float wear=smoothstep(.87,1.08,relief)*smoothstep(.21,.89,lip);
            c=mix(c,vec3(.22,.19,.15),wear*.61);
            shine+=.11*(1.-wear);
        }
    }
    float light=max(0.,dot(n,key));
    float spec=pow(max(0.,dot(n,normalize(eye+key))),52.);
    float rim=pow(1.-max(0.,dot(n,eye)),3.);
    vec3 color=c*(.60+.56*light+.11*n.y)+shine*(spec+.43*rim);
    color+=vec3(.14,.07,.012)*max(0.,dot(n,vec3(.6,.4,-.7)));
    if(m==12)color=c*(.48+.44*light);
    if(m==7)color=mix(color,c,.48);
    if(m==11)color=c;
    if(view.w!=-1. && m!=7 && m!=8 && m!=10 && m!=11){
        vec3 point=P*.0027+vec3(0.,.6588,-1.65);
        color=c*daylight(point,n,key)+shine*(spec*.81+.29*rim);
    }
    if(view.w>800. && m!=11){
        float edge=pow(1.-clamp(dot(n,eye),0.,1.),2.);
        float warm=clamp(dot(n,normalize(vec3(-.84,.6,-.26))),0.,1.);
        color=color*vec3(1.09,1.,.92)+vec3(.15,.077,.029)*warm;
        if(m==7)color=mix(color,c,.38)*(.84+.18*n.z);
        if(m==10){
            float reflection=bell(n.x+.74,.056)+.56*bell(n.x-.8,.03);
            color=vec3(1.,.91,.73)+.5*reflection;
            alpha=clamp(.05+.56*reflection+.51*edge,.0,1.);
        }
        if(m==2)color*=vec3(.94,.82,.67);
        if(m==1||m==30){
            vec2 v=P.xz;
            float contact=length(v/vec2(144.,146.));
            float shadowRadius=length((v-vec2(105.,-20.))/vec2(235.,157.));
            color*=.57+.43*smoothstep(.78,1.27,shadowRadius);
            color*=.58+.42*smoothstep(.92,1.1,contact);
        }
    }
    if(m==2 || m==4 || m==10 || m==14 || m==24 || m==32){
        vec3 refl=reflect(-eye,n);
        float sky=bell(refl.y-.32,.18)+.54*bell(refl.x+.62,.086);
        color+=shine*vec3(.31,.38,.43)*sky*(.34+rim);
        vec3 highlights=max(color-.81,vec3(0.));
        color=min(color,vec3(.81))+.19*highlights/(highlights+.19);
    }
    finalColor=vec4(color,alpha);
}
