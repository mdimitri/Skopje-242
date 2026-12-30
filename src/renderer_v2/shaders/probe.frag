#version 330
in vec3 wp;
in vec2 uv;
in vec4 col;
out vec4 finalColor;
uniform vec3 origin;
uniform vec4 light;
uniform vec4 weather;
uniform sampler2D texture0;
vec4 shellTile(sampler2D source,vec2 uv,float tag);
void main(){
    vec3 n=normalize(cross(dFdx(wp),dFdy(wp)));
    float d=distance(wp,origin);
    vec3 tx=weather.y>.5 ? shellTile(texture0,uv,col.a).rgb : texture(texture0,uv).rgb;
    float sun=max(dot(n,light.xyz),0.)*light.w;
    vec3 tint=mix(vec3(.77,.82,.92)+sun*vec3(.36,.31,.24),vec3(.14,.18,.27),weather.x);
    vec3 c=col.rgb*tx*tint;
    // Store radial depth for a second, parallax-corrected lookup.
    finalColor=vec4(c,d);
}
