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
    return (p.xz+vec2(5.2,1.8)*t)/710.+vec2(.17,-.12)*((p.y-625.)/270.);
}
float cloudBase(vec2 uv){
    return .68*cloudNoise2(uv)+.32*cloudNoise2(uv*2.14+7.);
}
