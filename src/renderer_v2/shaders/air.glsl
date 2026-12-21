float transmission(vec3 p) {
    float path = max(0.0, length(p-wetView)-12.0);
    float height = max(0.0, (wetView.y+p.y)*0.5-8.0);
    float basin = exp(-height*0.008);
    float extinction = (0.0004+0.00046*basin)*(1.0-0.58*hazeInfo.z)
                     + 0.0026*hazeInfo.x*basin + 0.00115*hazeInfo.y;
    return exp(-path*extinction);
}

vec3 rainHaze(vec3 c, float dist) {
    vec3 dir = (wp-wetView)/max(0.001,dist);
    float sun = pow(max(dot(dir,SUNL),0.0),8.0)*(1.0-hazeInfo.z)*(1.0-hazeInfo.y);
    vec3 air = mix(wetSkyH, SUNCOL, 0.36*sun);
    air = mix(air,vec3(0.53,0.48,0.43),min(0.55,hazeInfo.x*0.24)*(1.0-hazeInfo.z));
    return mix(air,c,transmission(wp));
}

vec3 wetSheen(vec3 c, vec3 p, vec3 n, float puddle, float specK, float fade) {
    vec3 V=normalize(wetView-p);
    vec3 R=reflect(-V,n);
    float F=0.021+0.979*pow(1.0-clamp(dot(n,V),0.0,1.0),5.0);
    vec3 env=mix(wetSkyH,wetSkyZ,sqrt(max(R.y,0.0)));
    env *= mix(0.16,1.0,smoothstep(-0.15,0.12,R.y));
    float wet=clamp(specK*fade,0.0,1.0);
    float strength=mix(0.24,0.91,puddle)*wet;
    vec3 light=vec3(0.0);
    if(wetInfo.z>0.02) light=lampGlint(p,R,1.0-0.74*puddle);
    return mix(c,env,sqrt(F)*strength)+light*strength*(0.14+0.38*F);
}
