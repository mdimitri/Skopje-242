// Average exponential density over the entire sight line. The horizontal limit
// is continuous and the result is symmetric when the camera and point swap.
vec3 opticalDepth(vec3 p) {
    float hk=hazeTune.y>0. ? hazeTune.x : 1.;
    float path=max(0.,length(p-wetView)-5.);
    // Scale height ~360 m so valley haze rises smoothly up Vodno's slopes instead of cutting off at the base.
    vec2 h=max(vec2(0.),vec2(wetView.y,p.y)-8.)*.0028;
    float delta=abs(h.y-h.x);
    float density=exp(-min(h.x,h.y))*(delta<.002 ? 1.-.5*delta : (1.-exp(-delta))/delta);
    vec3 clear=vec3(.00015,.00026,.00046)+vec3(.00025*density);
    vec3 aerosol=vec3(.00165,.00172,.00182)*hazeInfo.x*density;
    return path*(clear*(1.-.52*hazeInfo.z)+aerosol+vec3(.00115*hazeInfo.y))*hk;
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
    vec3 air=mix(wetSkyH,wetSkyZ,pow(max(dir.y,0.),.55)*.52);
    // On the anti-solar side at twilight/low sun, cool the horizon haze toward the zenith earth-shadow belt.
    float anti=smoothstep(.25,-.85,mu);
    float warmH=clamp((wetSkyH.r-wetSkyH.b)*1.6,0.,1.);
    air=mix(air,mix(wetSkyZ,air,.56),anti*warmH*.48*(1.-hazeInfo.y));
    air*=.92+.08*rayleigh;
    air=mix(air,wetSkyH,min(.50,hazeInfo.x*.42)*(1.-hazeInfo.z));
    // A backlit building or ridge blocks direct sunlight from lighting the air column in front of it.
    float sh=clamp(airShadow,0.,1.)*(1.-hazeInfo.y);
    air+=SUNCOL*(mie/(10.+mie))*.52*daylight*(1.-.90*sh);
    // Subtle silver-blue lunar atmospheric scatter around the Moon on clear nights.
    if(moonFill>.001){
        float nightClear=hazeInfo.z*(1.-hazeInfo.y)*moonFill;
        air*=1.+.32*nightClear;
        air+=vec3(.45,.56,.82)*(mie/(14.+mie))*.22*nightClear*(1.-.6*clamp(airShadow,0.,1.));
    }
    air=mix(air,mix(wetSkyZ,air*vec3(.36,.44,.64),.38),.78*sh);
    float hg=hazeTune.y>0. ? hazeTune.y : 1.;
    vec3 haze=pow(clamp(1.-exp(-opticalDepth(point)),0.,1.),vec3(hg));
    haze*=1.-.14*sh;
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
