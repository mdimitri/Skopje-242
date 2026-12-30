// RoadNet coverage and light response, shared by streamed and detailed faces.
vec3 binder(vec3 c, vec2 age){
    return mix(c,vec3(.385,.378,.360),.56+.16*age.x+.10*age.y);
}
vec3 verge(vec3 c){
    return c*vec3(.76,.74,.64)+vec3(.02,0.,0.);
}
vec3 lanePaint(float grime){
    return mix(vec3(.70,.69,.645),vec3(.56,.55,.51),grime);
}
vec3 streetLight(vec3 c, vec3 n, vec3 nb, float rough){
    c=groundLight(c,n,nb,rough);
    c*=1.+lampLight(wp,nb);
    vec3 beam=spotLight(wp,nb);
    return c*(1.+.9*beam)+beam*.38+lampPool(wp,nb,rough);
}

// Expected material once the individual repairs, tyre paths and blades
// occupy fractions of a pixel. Keep shade, lights and rain in world space.
vec4 streetAverage(vec3 rgb, float metresPerPixel){
    bool paint=rgb.r>.92;
    bool grass=rgb.g>rgb.r+.045;
    bool road=rgb.g<.30 || paint;
    float grain=_pnVal(wp.xz*.19)*.65+_pnVal(wp.xz*.71)*.35;
    if(road){
        rgb=binder(paint ? vec3(57.,61.,66.)/255. : rgb,vec2(.5));
        rgb*=1.+.15*(grain-.5);
        if(paint) rgb=mix(rgb,lanePaint(.5),.85*(1.-smoothstep(.30,2.,metresPerPixel)));
    }else if(grass) rgb=verge(rgb)*(.98+.24*(grain-.5));
    else rgb*=.87+.09*grain;
    rgb*=1.-wetInfo.x*(road ? .26 : .16);
    return vec4(rgb,grass ? .95 : mix(.95,.26,wetInfo.x));
}
