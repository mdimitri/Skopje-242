// Adapter for live city pages. Convert V1's legacy fields once at the shader boundary.
void main(){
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
    if(room){                                               // the same lamps day and night
        bool lamp=min(color.r,min(color.g,color.b))>.95 && N.y<.5;
        vec3 seen=base*(lamp ? 1.15 : .57+.20*nb.y+.06*nb.x)*vec3(1.,.975,.93);
        finalColor=vec4(pow(seen,vec3(1./2.2))/max(lampTint,vec3(.08)),1.);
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
