// Two wind-advected layers on a sky dome. The same ray maps to the same cloud in a mirror.
    vec3 palette=mix(skyBand.rgb,skyTop.rgb,pow(y,.52));
    float veil=exp(-y*4.)*skyBand.w;
    // Keep stars and the discs above the graded background.
    float tint=(.36*day+.62*veil+.22*twi)*(1.-.78*cover);
    col=mix(col,palette,min(.78,tint)*(1.-max(sd,moonDisc)));
    vec2 p=d.xz/(max(d.y,0.)+.16)*1.25+cloudUV(vec3(skyEye.x,625.,skyEye.z),proj.z);
    float large=cloudNoise2(p);
    float density=0.53*large+0.26*cloudNoise2(p*2.14+7.0)+0.14*vnoise(p*4.31+proj.z*vec2(.007,.002))+0.07*vnoise(p*9.0);
    // Thin, broken wisps stay visible on clear nights without hiding the stars.
    float nightMist=(1.-day)*(1.-cover);
    float opacity=smoothstep(.55-.35*cover-.065*nightMist,.74-.23*cover-.035*nightMist,density)
                  *smoothstep(-.02,.16,d.y);
    // March through the cloud layer toward the light for a soft directional rim.
    vec3 key=mix(moonD,s,day);
    vec2 stepSun=key.xz*.078/(.35+max(key.y,0.));
    float optical=0.;
    for(int k=1;k<=4;k++){
        vec2 q=p+stepSun*float(k);
        float dSun=.7*vnoise(q)+.3*vnoise(q*2.14+7.);
        optical+=max(0.,dSun-.44+cover*.19);
    }
    float rim=exp(-2.6*optical);
    rim+=.32*pow(max(mu,0.),12.)*(1.-opacity)*rim;
    float toward=pow(max(mm,0.),4.);
    float silver=toward*(.3+.7*rim)*(1.-.78*opacity);
    // Warm up the lit side before the city-wide blue multiply. The optical
    // depth taps above already follow the moon, so no extra taps are needed.
    vec3 moonlight=vec3(.042,.056,.092)+vec3(.19,.225,.21)*rim
                  +vec3(.84,.88,.72)*silver;
    vec3 cloudColor=mix(moonlight,mix(vec3(.48,.57,.70),vec3(1.24,1.21,1.15),rim),day);
    cloudColor=mix(cloudColor,skyBand.rgb,twi*(.18+.45*sunSide));
    col=mix(col,cloudColor*(1.0-.54*cover),opacity);
