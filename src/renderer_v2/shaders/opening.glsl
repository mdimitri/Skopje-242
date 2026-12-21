// Shared by the full mesh and each orthographic capture. Stable across changes
// in distance, look direction, and time of day.
vec3 openingData(vec3 p,vec3 n,vec2 uv,float luminance) {
    if(uv.y < -4096.) {
        float id=floor(-uv.y)-4096.;
        float mask=float(id>0.);
        return vec3(mask,mask*roomSeed(uv.x*10000.,id),mask*float(uv.x>=.8));
    }
    vec2 axis=normalize(vec2(n.z,-n.x)+vec2(.000001));
    if(axis.x<0. || (abs(axis.x)<.00001 && axis.y<0.)) axis=-axis;
    vec2 bay=floor(vec2(dot(p.xz,axis),p.y)/vec2(3.4,3.0));
    // The procedural glass swatch is .24–.28. Photo facades also have
    // bright glazing that only stands out against the average of its bay.
    float avg=dot(textureLod(texture0,uv,3.).rgb,vec3(.333333));
    float glass=max(1.-smoothstep(.18,.36,luminance),clamp((avg-luminance)*7.-.1,0.,1.)*(1.-smoothstep(.42,.64,luminance)));
    float mask=float(abs(n.y)<.6)*glass;
    return vec3(mask,mask*roomSeed(bay.x+10000.,bay.y+10000.),0.);
}
