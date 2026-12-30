float stoneNoise(vec2 p){
    vec2 i=floor(p), f=fract(p);
    f=f*f*(3.-2.*f);
    vec4 h=mod(vec4(i.x+i.y*57.)+vec4(0.,1.,57.,58.),289.);
    h=fract(h*(h*34.+1.)/289.);
    return mix(mix(h.x,h.y,f.x),mix(h.z,h.w,f.x),f.y);
}

// Cast bronze of the monuments: worn bright on the ridges, dull and green where rain stands, with the grain of the mould.
float bronzeNoise(vec3 p){
    return (stoneNoise(p.xy+p.z*.37)+stoneNoise(p.yz+p.x*.41+19.)+stoneNoise(p.zx+p.y*.33+7.))/3.;
}
vec3 bronzeLight(vec3 p,vec3 n,vec3 V,float tone,float green,float dist,float sun){
    float near=1.-smoothstep(25.,90.,dist);
    float cloud=bronzeNoise(p*1.3), spots=bronzeNoise(p*7.), grain=bronzeNoise(p*38.);
    float runs=stoneNoise(vec2((p.x+p.z)*5.+3.*cloud,(p.y+p.x-p.z)*.35));       // rain has washed streaks down the sides
    float old=clamp(green*1.5+.75*(cloud-.42)+.55*(runs-.5)+.35*(spots-.5)+.22*max(n.y,0.),0.,1.);
    n=surfaceNormal(p,n,.7*spots+.3*grain*near,.012*near+.004);
    n=normalize(n+V*max(0.,.06-dot(n,V)));                                     // no sky from behind the outline
    vec3 fresh=tone*vec3(1.,.70,.40), skin=tone*vec3(.72,.82,.68);
    vec3 paint=mix(fresh,skin,.75*old)*(.86+.28*spots);
    vec3 base=pow(clamp(paint,0.,1.),vec3(2.2));
    float rough=clamp(.27+.33*old+.22*(spots-.5)+.30*(grain-.5)*near,.16,.72);
    vec3 f0=clamp(base*2.5,vec3(.02),vec3(.92));
    vec3 R=reflect(-V,n);
    float rim=pow(1.-clamp(dot(n,V),0.,1.),5.);
    vec3 env=mix(wetSkyH*.42*vec3(1.,.93,.82),mix(wetSkyH,wetSkyZ,sqrt(max(R.y,0.))),smoothstep(-.25-rough*.4,.12+rough*.4,R.y));
    env=reflectedScene(env,p+n*.08,R,rough);
    vec3 F=f0+(1.-f0)*rim*(1.-rough);
    vec3 hemi=mix(vec3(.25,.22,.19),vec3(.52,.59,.72),n.y*.5+.5)*skyFill()*ambientTint;
    vec3 lit=base*hemi*(.55+.35*old)+env*env*F*(1.05-.55*rough);
    lit+=(directBRDF(f0,n,V,SUNL,rough,1.)+base*max(dot(n,SUNL),0.)*(.10+.16*old))*SUNCOL*2.4*sun;
    vec3 c=pow(max(lit,vec3(0.)),vec3(1./2.2))*(1.-.20*moonFill);
    vec3 lamps=lampLight(p,n)+.8*spotLight(p,n);
    c*=1.+.8*mix(lamps,vec3(dot(lamps,vec3(.3333))),.65);                      // the metal is warm enough by itself
    return c+lampPool(p,n,rough)*sqrt(f0)*1.6;                                  // the lamps glint on it at night
}

// Distance to the closest actual ceiling strip in local metres.
vec2 stripOffset(vec2 q,bool biser,float level){
    if(mallGrid.z<0.) return q-round(q/vec2(2.25,4.))*vec2(2.25,4.);
    // GTC has a narrower third floor. The light grid begins two metres inside each plan.
    if(abs(mallGrid.z-4.5)<.01){
        vec2 start=level>1.5 ? vec2(-96.,-18.) : vec2(-124.48,-75.38);
        vec2 stepM=vec2(4.4,3.1);
        vec2 centre=start+round((q-start)/stepM)*stepM;
        if(abs(centre.y)<3.6 && ((centre.x>-88. && centre.x<-30.) ||
           (centre.x>-10. && centre.x<55.)) && level<1.5) return vec2(5.);
        return q-centre;
    }
    if(mallGrid.z>4.6) return mod(q+vec2(2.5,2.),vec2(5.,4.))-vec2(2.5,2.);
    if(biser){
        vec2 c=clamp(round((q-vec2(-1,10))/vec2(5,4)),vec2(-2,0),vec2(2,5))*vec2(5,4)+vec2(-1,10);
        if(c.x>-9. && c.x<6.6 && c.y>=14. && c.y<=29.) c.y=q.y<20. ? 10. : 30.;
        return q-c;
    }
    vec2 a=q-vec2(q.x<10.5 ? 7. : 14.,q.y<8.475 ? 5.5 : 11.45);
    vec2 b=q-vec2(3.45,q.y<6.475 ? 1.35 : 11.6);
    return dot(a,a)<dot(b,b) ? a : b;
}

vec3 mallSurface(vec3 base,vec3 N,vec3 V,bool glass,bool metal,float dist){
    mat2 local=mat2(hallSide.x,-hallSide.y,hallSide.y,hallSide.x);
    vec2 q=local*(wp.xz-mallGrid.xy);
    bool biser=abs(mallGrid.z-4.2)<.01;
    bool shop=mallGrid.z<0.;
    float level=shop ? 0. : round((wp.y-mallGrid.w)/mallGrid.z);
    float h=wp.y-mallGrid.w-level*mallGrid.z;
    float ceiling=biser ? (level<.5 ? 3.85 : 3.59) : mallGrid.z-(mallGrid.z>4.6 ? .47 : .35);
    if(shop) ceiling=-mallGrid.z;
    float above=shop ? h : mod(wp.y-mallGrid.w+.12,mallGrid.z)-.12;
    vec2 offset=stripOffset(q,biser,level);
    float pool=exp(-dot(offset,offset)*.29);
    vec2 atrium=biser ? (q-vec2(-2.9,22.))/vec2(6.,8.) : (q-vec2(10.5,8.5))/vec2(4.,3.);
    if(mallGrid.z>4.4) atrium=vec2(q.x/70.,q.y/8.);
    float sky=shop ? 0. : exp(-dot(atrium,atrium))*(1.-clamp(wetInfo.z,0.,1.));
    float ndv=clamp(dot(N,V),0.,1.);
    float rim=pow(1.-ndv,4.);
    vec3 R=reflect(-V,N);
    float up=max(N.y,0.);
    float bounce=.44+.18*up+.10*dot(N,vec3(.6,.0,-.8))+.28*pool;
    vec3 lit=base*(vec3(1.,.945,.84)*bounce+vec3(.67,.81,1.)*(.06+.47*sky));
    if(abs(N.y)<.6) lit*=.68+.32*smoothstep(0.,.48,above);
    if(N.y<-.9 && above>ceiling-.23 && above<ceiling-.035 && base.r>.76 && base.g>.63)
        lit=vec3(2.1,1.88,1.52);
    if(up>.995 && abs(h)<.025 && dist<48.){
        // Half-metre cuts subdivide Biser's original two-metre checkerboard.
        vec2 uv=q*(biser ? 2. : 1.666667);
        vec2 edge=.5-abs(fract(uv)-.5);
        float seam=min(edge.x,edge.y);
        float aa=clamp(dist*.0014,.0015,.09);
        float joint=(1.-smoothstep(.003,.006+aa,seam))*.006/(.006+aa);
        float grain=stoneNoise(q*31.);
        float patina=stoneNoise(q*1.6)*.6+stoneNoise(q*6.)*.4;
        float tile=stoneNoise(floor(uv));
        vec2 axis=normalize(vec2(tile-.5,.29));
        vec2 stroke=mat2(axis.x,-axis.y,axis.y,axis.x)*q;
        float scuff=smoothstep(.69,.93,stoneNoise(stroke*vec2(10.,48.)))*smoothstep(.42,.8,patina);
        float wear=(.5*patina+.24*grain+.26*scuff)*(1.-smoothstep(8.,25.,dist));
        lit*=1.08+.085*(tile-.5)-.2*wear-.36*joint-.085*scuff*(1.-smoothstep(3.,9.,dist));
        vec2 hit=q+local*R.xz*(ceiling-.09)/max(R.y,.08);
        vec2 extent=shop ? vec2(.07,1.47) : vec2(biser ? .74 : .57,.14);
        vec2 strip=max(abs(stripOffset(hit,biser,level))-extent,0.);
        float blur=.12+.7*wear+.018*dist;
        float shine=exp(-dot(strip,strip)/(blur*blur));
        vec2 windowBox=max(abs(hit-vec2(-2.9,22.))-vec2(4.8,6.8),0.);
        float windowLight=biser && level>.5 ? exp(-dot(windowBox,windowBox)*.8)*sky : 0.;
        vec3 env=vec3(.48,.46,.43);
        vec3 reflected=reflectedScene(env,wp+N*.04,R,.24+.35*wear);
        float polish=(1.-.83*wear)*(1.-.9*joint)*(1.-smoothstep(26.,48.,dist));
        lit=mix(lit,reflected*reflected,(.21+.46*rim)*polish);
        lit+=polish*(vec3(.57,.49,.35)*shine+vec3(.24,.32,.4)*windowLight);
    }else if(glass || metal){
        vec3 env=reflectedScene(vec3(.48,.47,.44),wp+N*.05,R,metal ? .29 : .13);
        lit=mix(lit,env*env,(glass ? .24 : .13)+.38*rim);
        lit+=vec3(.25,.22,.18)*pow(max(R.y,0.),10.)*(.3+pool);
    }
    return pow(max(lit,vec3(0.)),vec3(1./2.2))*lampLevel(lampTint);
}

// The resident exterior batch uses the same shading and the city's outer fade.
uniform vec4 exteriorFade;
void main(){
    if(exteriorFade.w>0.) {
        float grain=fract(52.9829189*fract(dot(floor(gl_FragCoord.xy),vec2(.06711056,.00583715))));
        if(length(wp.xz-exteriorFade.xy)>mix(exteriorFade.z,exteriorFade.w,grain)) discard;
    }
    vec3 N=normalize(cross(dFdx(wp),dFdy(wp)));
    vec3 V=normalize(wetView-wp);
    bool wall=abs(N.y)<0.6;
    bool authored=fragTexCoord.y < -4096.0;
    float opening=authored ? floor(-fragTexCoord.y)-4096.0 : 0.0;
    bool fixture=authored && fragTexCoord.x>=0.8;
    // Ultra V carries a window ID, never a texture coordinate. Its RGB was
    // normalised against the .88 paint swatch by ultrabld._bake_file.
    vec3 tx=authored ? vec3(.88) : texture(texture0,fragTexCoord).rgb;
    float lum=dot(tx,vec3(0.333333));
    vec2 uv=surfaceProjection(wp,N);
    vec3 data=openingData(wp,N,fragTexCoord,lum);
    float seed=data.g/max(data.r,.0001);
    float finish=authored ? fract(-fragTexCoord.y) : .5;
    bool glazing=finish<.375;
    bool metal=finish>.625;
    if(finish>.8){
        lodClip(wp);
        facadeSample=vec4(0.,0.,-2.-1./gl_FragCoord.w,1.);
        vec3 smoothed=normalize(fragColor.rgb*2.-1.+vec3(1e-5));
        float range=length(wp-wetView);
        vec3 metalC=bronzeLight(wp,smoothed,V,fragColor.a,fragTexCoord.x/.6,range,clamp((shd.x-sunShadow(wp,smoothed))/.92,0.,1.));
        finalColor=vec4(rainHaze(metalC,range),1.);
        return;
    }
    float pane=glazing ? 1. : (fixture || metal ? 0. : data.r);
    float dist=length(wp-wetView);
    float detail=1.0-smoothstep(12.,74.,dist);
    float baked=0.52+0.55*max(dot(N,vec3(-0.4494,0.799,-0.3995)),0.0);
    vec3 color=tx*fragColor.rgb*colDiffuse.rgb/max(baked,0.5);
    float family=round((generatedSurfaces==2 ? colSpecular.g : colSpecular.r)*255.0);
    // A single, stable tile keeps mortar lines intact. Never use the
    // reserved opening coordinate for derivatives or as a wall UV.
    float site=round(fragTexCoord.x*10000.);
    if(authored){
        // GLB masonry includes painted panels, render and trim. Only clay
        // tones on vertical faces warrant a running bond. Keep slabs neutral.
        bool clay=color.r>.32 && color.g>.35*color.r && color.g<.72*color.r
                  && color.b>.56*color.g && color.b<1.02*color.g;
        bool pitched=N.y>.6 && N.y<.98;
        family=metal ? 7. : wall ? (clay ? 5. : 4.) :
               (pitched || (clay && N.y>.98)) ? 6. : (generatedSurfaces==2 ? 23. : 4.);
    }else if(colSpecular.r>.999 && round(colSpecular.g*255.)==7.){
        family=wall ? 4. : 6.;
    }
    float repeatM=family==5. ? 1.16 : family==6. ? 2.8 : 2.1;
    vec2 tile=uv/repeatM;
    vec2 dx=dFdx(tile),dy=dFdy(tile);
    bool room=authored && lampLit(wp);
    float amount=room ? 0. : detail*(1.-pane);
    if(authored && (metal || max(color.r,max(color.g,color.b))<.32)) amount*=.15;
    vec3 nb=N;
    if(generatedSurfaces!=0 && family<255. && opening==0. && amount>0.){
        float variant=authored ? site : family;
        variant=mod(variant,generatedSurfaces==2 ? 20. : 8.);
        if(generatedSurfaces==2 && family==5.) variant=0.; // masonry_01, five bricks across
        vec4 pack=surfaceTile(tile,dx,dy,family,variant);
        vec3 grain=pack.rgb-.5;
        float value=dot(grain,vec3(.2126,.7152,.0722));
        // Preserve the GLB paint as the average colour at every distance.
        vec3 relief=clamp(mix(vec3(value),grain,.14)*(family==4. ? 1.95 : .82),-.23,.22);
        color*=1.+relief*amount;
        float height=generatedSurfaces==2 ? pack.a : dot(pack.rgb,vec3(.33333));
        nb=surfaceNormal(wp,N,height,min(.006,surfaceAmplitude(family))*amount);
    }else if(generatedSurfaces==0 && amount>0.){
        float grain=textureGrad(texture1,tile,dx,dy).r;
        nb=bumpN(wp,N,grain,.05*amount);
    }
    vec3 base=pow(clamp(color,0.0,1.0),vec3(2.2));
    float rain=wetInfo.x;
    float rough=mix(0.82,0.38,rain*(wall?0.25:1.0));
    lodClip(wp);
    // Only the jittered detail pass enables attachment 1. Negative depth
    // distinguishes static facades from actor motion and its -1 reset code.
    facadeSample=vec4(0.,0.,-2.-1./gl_FragCoord.w,1.);
    if(room && mallGrid.z!=0.){
        finalColor=vec4(mallSurface(base,N,V,glazing,metal,dist),1.);
        return;
    }
    if(room){                                               // the same lamps day and night
        bool lamp=min(color.r,min(color.g,color.b))>.95 && N.y<.5;
        vec3 seen=base*(lamp ? 1.15 : .57+.20*nb.y+.06*nb.x)*vec3(1.,.975,.93);
        finalColor=vec4(pow(seen,vec3(1./2.2))*lampLevel(lampTint),1.);
        return;
    }
    float shadow=sunShadow(wp,N);
    float daylight=clamp((shd.x-shadow)/0.92,0.0,1.0);
    vec3 hemi=mix(vec3(0.25,0.22,0.19),vec3(0.52,0.59,0.72),nb.y*0.5+0.5);
    vec3 lit=base*hemi*skyFill()*ambientTint*ambientField(wp,N)*(1.0-0.12*rain);
    lit+=directBRDF(base,nb,V,SUNL,rough,0.0)*SUNCOL*2.4*daylight;
    vec3 glass=windowSurface(V,N,wetSkyH*wetSkyH,wetSkyZ*wetSkyZ,seed);
    if(authored && pane>.12){
        vec3 ray=reflect(-V,N);
        vec3 sky=mix(wetSkyH,wetSkyZ,sqrt(max(ray.y,0.)));
        float facing=smoothstep(-.12,.34,ray.y);
        glass=mix(glass,lit,.36);
        glass=mix(glass,sky*sky,(.035+.15*facing)*(.68+.5*seed));
    }
    if(pane>.12 && dist<100.){
        vec3 hit=reflectedScene(sqrt(glass),wp+N*.08,reflect(-V,N),.11);
        glass=mix(glass,hit*hit,.18+.57*pow(1.-clamp(dot(N,V),0.,1.),3.));
    }
    vec3 c=pow(max(mix(lit,glass,pane),vec3(0.0)),vec3(1.0/2.2));
    c*=1.-.20*moonFill;
    vec3 spots=spotLight(wp,nb);
    c*=1.0+lampLight(wp,nb)+spots*0.8;
    c+=spots*0.24;
    if(rain>.005 && detail>0.) c=rainFilm(c,nb,wp,wetView-wp,wetSkyH,rain*detail*(1.-pane)*(wall?.82:1.));
    if(authored ? opening>0.0 : pane>0.0){
        float mask=authored ? 1.0 : pane;
        vec3 bulb=roomLight(seed,hazeInfo.w,fixture);
        if(fixture){
            // Coloured letters and tubes glow in their own paint, white lanterns in the colour of the bulb.
            float top=max(color.r,max(color.g,color.b)), low=min(color.r,min(color.g,color.b));
            bulb=mix(bulb,color/max(top,.01)*dot(bulb,vec3(.33333)),smoothstep(.45,.7,1.-low/max(top,.01)));
        }
        c+=bulb*mask*min(1.0,wetInfo.z*1.4)/max(lampTint,vec3(0.08));
    }
    finalColor=vec4(rainHaze(c,dist),1.0);
}
