// Two wind-advected layers on a sky dome. The same ray maps to the same cloud in a mirror.
    vec2 p=d.xz/(max(d.y,0.0)+0.16)*1.25+vec2(proj.z*.007,proj.z*.002);
    float large=vnoise(p);
    float density=0.53*large+0.26*vnoise(p*2.14+7.0)+0.14*vnoise(p*4.31)+0.07*vnoise(p*9.0);
    float opacity=smoothstep(.55-.35*cover,.74-.23*cover,density)*smoothstep(-.02,.16,d.y);
    // March through the cloud layer toward the light for a soft directional rim.
    vec2 stepSun=s.xz*.078/(.35+max(s.y,0.));
    float optical=0.;
    for(int k=1;k<=4;k++){
        vec2 q=p+stepSun*float(k);
        float dSun=.7*vnoise(q)+.3*vnoise(q*2.14+7.);
        optical+=max(0.,dSun-.44+cover*.19);
    }
    float rim=exp(-2.6*optical);
    rim+=.32*pow(max(mu,0.),12.)*(1.-opacity)*rim;
    vec3 cloudColor=mix(vec3(.028,.04,.075),mix(vec3(.48,.57,.70),vec3(1.24,1.21,1.15),rim),day);
    cloudColor=mix(cloudColor,burn,twi*(.18+.45*sunSide));
    col=mix(col,cloudColor*(1.0-.54*cover),opacity);
