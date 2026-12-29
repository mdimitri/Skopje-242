// Shared by the sky ray and the sun-facing column over each receiver.
uniform vec4 cloudShape; // inverse widths, fine noise weight, density offset
float cloudHash(vec2 p){
    p=fract(p*vec2(123.34,456.21));
    p+=dot(p,p+45.32);
    return fract(p.x*p.y);
}
float cloudNoise2(vec2 p){
    vec2 i=floor(p), f=fract(p);
    f=f*f*(3.-2.*f);
    return mix(mix(cloudHash(i),cloudHash(i+vec2(1,0)),f.x),
               mix(cloudHash(i+vec2(0,1)),cloudHash(i+vec2(1,1)),f.x),f.y);
}
vec2 cloudUV(vec3 p,float t){
    // Scale world coordinates before adding drift so long sessions never amplify a morph.
    return (p.xz*cloudShape.xy+vec2(7.28,2.52)*t)/710.;
}
// Differential flow changes the outline even in a wind-following frame.
float cloudBase(vec2 uv,float t){
    return mix(cloudNoise2(uv),cloudNoise2(uv*2.14+7.+t*vec2(-.004,.006)),
               cloudShape.z)+cloudShape.w;
}
