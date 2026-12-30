vec4 shellTile(sampler2D source,vec2 uv,float tag){
    // Use unwrapped derivatives. Taking a derivative of fract(uv) causes
    // dark grid seams wherever a window tile repeats.
    float id = floor(255.*(1.-tag)+.5);
    vec2 tile = vec2(mod(id,4.),floor(id*.25));
    vec2 a=dFdx(uv), b=dFdy(uv);
    float mip=clamp(8.+.5*log2(max(1.e-10,max(dot(a,a),dot(b,b)))),0.,8.);
    return textureLod(source,(tile+.25+.5*fract(uv))*.25,mip);
}
