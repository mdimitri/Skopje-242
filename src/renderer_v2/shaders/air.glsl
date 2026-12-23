// Average exponential density over the entire sight line. The horizontal limit
// is continuous and the result is symmetric when the camera and point swap.
vec3 opticalDepth(vec3 p) {
    float hk=hazeTune.y>0. ? hazeTune.x : 1.;
    float path=max(0.,length(p-wetView)-5.);
    vec2 h=max(vec2(0.),vec2(wetView.y,p.y)-8.)*.008;
    float delta=abs(h.y-h.x);
    float density=exp(-min(h.x,h.y))*(delta<.002 ? 1.-.5*delta : (1.-exp(-delta))/delta);
    vec3 clear=vec3(.00022,.00036,.00060)+vec3(.00046*density);
    vec3 aerosol=vec3(.00255,.00263,.00276)*hazeInfo.x*density;
    return path*(clear*(1.-.58*hazeInfo.z)+aerosol+vec3(.00115*hazeInfo.y))*hk;
}

float transmission(vec3 p) {
    float hg=hazeTune.y>0. ? hazeTune.y : 1.;
    return 1.-pow(clamp(1.-exp(-opticalDepth(p).g),0.,1.),hg);
}

vec3 airAtShadowed(vec3 c, float dist, vec3 point, float airShadow) {
    vec3 dir=(point-wetView)/max(.001,dist);
    float mu=clamp(dot(dir,SUNL),-1.,1.);
    float g=mix(.72,.58,hazeInfo.y);
    float mie=(1.-g*g)/pow(1.+g*g-2.*g*mu,1.5);
    float rayleigh=.75*(1.+mu*mu);
    float daylight=(1.-hazeInfo.z)*(1.-hazeInfo.y);
    vec3 air=mix(wetSkyH,wetSkyZ,sqrt(max(dir.y,0.))*.44);
    air*=.91+.09*rayleigh;
    air=mix(air,wetSkyH,min(.65,hazeInfo.x*.54)*(1.-hazeInfo.z));
    // A backlit building blocks direct sunlight from lighting the air column in front of it:
    // suppress forward-scattered solar Mie glare and cool-darken the shadowed air veil.
    float sh=clamp(airShadow,0.,1.)*daylight;
    air+=SUNCOL*(mie/(10.+mie))*.63*daylight*(1.-.86*sh);
    air*=mix(vec3(1.),vec3(.44,.50,.64),.58*sh);
    float hg=hazeTune.y>0. ? hazeTune.y : 1.;
    vec3 haze=pow(clamp(1.-exp(-opticalDepth(point)),0.,1.),vec3(hg));
    haze*=1.-.16*sh;
    return mix(c,air,haze);
}

vec3 airAt(vec3 c, float dist, vec3 point) {
    return airAtShadowed(c, dist, point, 0.);
}

#ifndef SKY_AIR_ONLY
vec3 groundLight(vec3 c,vec3 geo,vec3 normal,float rough) {
    vec3 base=pow(max(c,vec3(0.)),vec3(2.2));
    vec3 view=normalize(wetView-wp);
    float sun=clamp((shd.x-sunShadow(wp,geo))/.92,0.,1.);
    vec3 ambient=mix(vec3(.32,.27,.22),vec3(.51,.58,.72),normal.y*.5+.5);
    ambient*=ambientField(wp,normal)*skyFill()*ambientTint*(1.+.55*moonFill);
    vec3 direct=directBRDF(base,normal,view,SUNL,max(.32,rough),0.)*SUNCOL*2.35*sun;
    // Keep headlamps, emissive lighting and reflected sky out of the sun occlusion.
    return pow(max(base*ambient+direct/(1.+direct*.32),vec3(0.)),vec3(1./2.2));
}

vec3 wetSheen(vec3 c, vec3 p, vec3 n, float puddle, float specK, float fade) {
    vec3 V=normalize(wetView-p);
    vec3 R=reflect(-V,n);
    float F=0.021+0.979*pow(1.0-clamp(dot(n,V),0.0,1.0),5.0);
    vec3 env=mix(wetSkyH,wetSkyZ,sqrt(max(R.y,0.0)));
    env *= mix(0.16,1.0,smoothstep(-0.15,0.12,R.y));
    float wet=clamp(specK*fade,0.0,1.0);
    float night=wetInfo.z;
    float strength=mix(.58,1.,puddle)*wet;
    float reflection=min(.96,(sqrt(F)+puddle*(.09+.29*night))*strength);
    if(puddle>.12 && strength>.08) env=reflectedScene(env,p+n*.045,R,.38-.27*puddle);
    vec3 light=vec3(0.0);
    if(wetInfo.z>0.02) light=lampGlint(p,R,1.0-0.74*puddle);
    vec3 coat=rainFilm(c,n,p,wetView-p,wetSkyH,wet*(1.-puddle));
    return mix(coat,env,reflection)+light*strength*(.39+.60*F+.42*puddle*night);
}

#endif
