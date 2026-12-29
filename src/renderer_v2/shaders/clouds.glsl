// Two wind-advected layers on a sky dome. The same ray maps to the same cloud in a mirror.
    vec3 palette=mix(skyBand.rgb,skyTop.rgb,pow(y,.52));
    float veil=exp(-y*4.)*skyBand.w;
    // Keep stars and the discs above the graded background.
    float tint=(.52*day+1.5*(.62*veil+.22*twi))*(1.-.78*cover);
    float paletteMix=min(.90,tint)*(1.-max(sd,moonDisc));
    col=mix(col,palette,paletteMix);
    // Project the same world layer as the ground shadow. Bound the horizon
    // footprint before the ray becomes parallel to the cloud sheet.
    float travel=max(35.,625.-skyEye.y)/max(d.y,.065);
    vec3 hit=skyEye.xyz+d*travel;
    vec2 p=cloudUV(hit,proj.z);
    // Keep fine edges round even along long streaks.
    vec2 detail=hit.xz/710.+vec2(7.28,2.52)*(proj.z/710.);
    float density=.79*cloudBase(p,proj.z)
                 +.14*vnoise(detail*4.31+proj.z*vec2(.013,-.009))
                 +.07*vnoise(detail*9.+proj.z*vec2(-.019,.015));
    // Thin, broken wisps stay visible on clear nights without hiding the stars.
    float nightMist=(1.-day)*(1.-cover);
    float opacity=smoothstep(.55-.35*cover-.065*nightMist,.74-.23*cover-.035*nightMist,density)
                  *smoothstep(-.02,.16,d.y);
    // March through the cloud layer toward the light for a soft directional rim.
    vec3 key=mix(moonD,s,max(cloudSun.a,smoothstep(-.20,-.035,el)));
    vec2 stepSun=key.xz*cloudShape.xy*.078/(.35+max(key.y,0.));
    float optical=0.;
    for(int k=1;k<=4;k++){
        vec2 q=p+stepSun*float(k);
        float dSun=cloudBase(q,proj.z);
        optical+=max(0.,dSun-.44+cover*.19);
    }
    float rim=exp(-2.6*optical);
    float forward=pow(max(mu,0.),12.);
    rim+=.46*forward*(1.-opacity)*rim;
    float toward=lunar*pow(max(mm,0.),4.);
    float silver=toward*(.3+.7*rim)*(1.-.78*opacity);
    // Warm up the lit side before the city-wide blue multiply. The optical
    // depth taps above already follow the moon, so no extra taps are needed.
    vec3 moonlight=vec3(.042,.056,.092)+vec3(.19,.225,.21)*rim*lunar
                  +vec3(.84,.88,.72)*silver;
    float warmth=(1.-smoothstep(.04,.48,skyTop.w))*smoothstep(-.21,-.04,el)*(1.-.75*cover);
    vec3 litCloud=vec3(1.24,1.21,1.15)*mix(vec3(1.),sunC.rgb,.72*warmth);
    vec3 shade=mix(vec3(.48,.57,.70),skyTop.rgb,.54*warmth);
    vec3 cloudColor=mix(moonlight,mix(shade,litCloud,rim),day);
    float facing=clamp(sunSide*.6+.4*forward,0.,1.);
    cloudColor=mix(cloudColor,skyBand.rgb,twi*(.22+.53*facing)*(1.-.65*cover));
    cloudColor+=sunC.rgb*rim*(.12+.55*twi)*facing*smoothstep(-.16,.02,el);
    // Thin edges catch light first and last. Dense cores stay in cool skylight.
    float sunlit=0.;
    if(cloudSun.a>0.){
        float edge=clamp(.85*rim+.42*(1.-opacity)+.21*(.6-density),0.,1.);
        float reach=smoothstep(-.028-.045*edge,.006-.024*edge,s.y);
        float light=reach*(.36+.64*facing)*(.24+.76*edge);
        sunlit=cloudSun.a*light;
        vec3 base=mix(vec3(.085,.045,.115),vec3(.31,.24,.36),day);
        vec3 glow=cloudSun.rgb*light*(1.4+.9*forward);
        glow+=vec3(.55,.35,.08)*light*edge*edge;
        cloudColor=mix(cloudColor,base*(1.-.86*light)+glow,.87*cloudSun.a);
    }
    moonLight*=(1.-paletteMix)*(1.-opacity);
    col=mix(col,cloudColor*(1.0-.54*cover),opacity);
