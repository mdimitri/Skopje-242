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
    float pane=fixture ? 0. : data.r;
    float dist=length(wp-wetView);
    float detail=1.0-smoothstep(32.,92.,dist);
    float baked=0.52+0.55*max(dot(N,vec3(-0.4494,0.799,-0.3995)),0.0);
    vec3 color=tx*fragColor.rgb*colDiffuse.rgb/max(baked,0.5);
    float family=round((generatedSurfaces==2 ? colSpecular.g : colSpecular.r)*255.0);
    // A single, stable tile keeps mortar lines intact. Never use the
    // reserved opening coordinate for derivatives or as a wall UV.
    float site=round(fragTexCoord.x*10000.);
    if(authored){
        family=wall ? 5. : 6.;
    }else if(colSpecular.r>.999 && round(colSpecular.g*255.)==7.){
        family=wall ? 4. : 6.;
    }
    float repeatM=family==5. ? 3.2 : family==6. ? 4.8 : 2.8;
    vec2 tile=uv/repeatM;
    vec2 dx=dFdx(tile),dy=dFdy(tile);
    float amount=detail*(1.-pane);
    vec3 nb=N;
    if(generatedSurfaces!=0 && family<255. && opening==0. && amount>0.){
        float variant=authored ? site : family;
        variant=mod(variant,generatedSurfaces==2 ? 20. : 8.);
        vec4 pack=surfaceTile(tile,dx,dy,family,variant);
        vec3 relief=clamp(1.+(pack.rgb-.5)*3.1,.24,1.85);
        color*=mix(vec3(1.),relief,amount*(authored ? .94 : .68));
        float height=generatedSurfaces==2 ? pack.a : dot(pack.rgb,vec3(.33333));
        nb=surfaceNormal(wp,N,height,surfaceAmplitude(family)*amount);
    }else if(generatedSurfaces==0 && amount>0.){
        float grain=textureGrad(texture1,tile,dx,dy).r;
        nb=bumpN(wp,N,grain,.05*amount);
    }
    vec3 base=pow(clamp(color,0.0,1.0),vec3(2.2));
    float rain=wetInfo.x;
    float rough=mix(0.82,0.38,rain*(wall?0.25:1.0));
    float shadow=sunShadow(wp,N);
    float daylight=clamp(shd.x/0.92,0.0,1.0)*(1.0-wetInfo.z);
    vec3 hemi=mix(vec3(0.25,0.22,0.19),vec3(0.52,0.59,0.72),nb.y*0.5+0.5);
    vec3 lit=base*hemi*skyFill()*ambientTint*ambientField(wp,N)*(1.0-0.12*rain);
    lit+=directBRDF(base,nb,V,SUNL,rough,0.0)*SUNCOL*2.4*daylight*(1.0-shadow);
    vec3 glass=windowSurface(V,N,wetSkyH*wetSkyH,wetSkyZ*wetSkyZ,seed);
    if(authored) glass=mix(glass,lit,.44);
    if(pane>.12 && dist<100.){
        vec3 hit=reflectedScene(sqrt(glass),wp+N*.08,reflect(-V,N),.11);
        glass=mix(glass,hit*hit,.18+.57*pow(1.-clamp(dot(N,V),0.,1.),3.));
    }
    vec3 c=pow(max(mix(lit,glass,pane),vec3(0.0)),vec3(1.0/2.2));
    vec3 spots=spotLight(wp,nb);
    c*=1.0+lampLight(wp,nb)+spots*0.8;
    c+=spots*0.24;
    if(rain>.005 && detail>0.) c=rainFilm(c,nb,wp,wetView-wp,wetSkyH,rain*detail*(1.-pane)*(wall?.82:1.));
    if(opening>0.0 || pane>0.0){
        float mask=authored ? 1.0 : pane;
        c+=roomLight(seed,hazeInfo.w,fixture)*mask*min(1.0,wetInfo.z*1.4)/max(lampTint,vec3(0.08));
    }
    finalColor=vec4(rainHaze(c,dist),1.0);
}
