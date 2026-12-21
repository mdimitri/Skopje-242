// Shared by the sky ray and the sun-facing column over each receiver.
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
    return (p.xz+vec2(7.28,2.52)*t)/710.+vec2(.17,-.12)*((p.y-625.)/270.);
}
// Differential flow changes the outline even in a wind-following frame.
float cloudBase(vec2 uv,float t){
    return .68*cloudNoise2(uv)+.32*cloudNoise2(uv*2.14+7.+t*vec2(-.004,.006));
}
