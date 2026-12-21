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
    vec2 axis=normalize(vec2(N.z,-N.x)+vec2(0.000001));
    vec2 uv=wall ? vec2(dot(wp.xz,axis),wp.y) : wp.xz;
    vec3 data=openingData(wp,N,fragTexCoord,lum);
    float seed=data.g/max(data.r,.0001);
    float pane=fixture ? 0. : data.r;
    float dist=length(wp-wetView);
    float detail=1.0-smoothstep(45.0,165.0,dist);
    float baked=0.52+0.55*max(dot(N,vec3(-0.4494,0.799,-0.3995)),0.0);
    vec3 color=tx*fragColor.rgb*colDiffuse.rgb/max(baked,0.5);
    float family=round((generatedSurfaces==2 ? colSpecular.g : colSpecular.r)*255.0);
    float grit=texture(texture1,uv/2.1).r;
    if(authored){
        family=wall ? 4. : 6.;
        float plaster=texture(texture1,uv/6.7).g;
        color*=1.+detail*(1.-pane)*(.13*(grit-.5)+.22*(plaster-.5));
    }
    if(generatedSurfaces!=0 && family<255.0 && opening==0.0){
        vec4 pack=surfaceSample(uv/4.0,wp.xz,family,detail*(1.0-pane));
        color*=mix(vec3(1.0),pack.rgb*2.0,authored?.58:.35);
        grit=pack.a;
    }
    vec3 nb=bumpN(wp,N,grit,0.05*detail*(1.0-pane));
    vec3 base=pow(clamp(color,0.0,1.0),vec3(2.2));
    float rain=wetInfo.x;
    float rough=mix(0.82,0.38,rain*(wall?0.25:1.0));
    float shadow=sunShadow(wp,N);
    float daylight=clamp(shd.x/0.92,0.0,1.0)*(1.0-wetInfo.z);
    vec3 hemi=mix(vec3(0.25,0.22,0.19),vec3(0.52,0.59,0.72),nb.y*0.5+0.5);
    vec3 lit=base*hemi*skyFill()*ambientField(wp,N)*(1.0-0.12*rain);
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
