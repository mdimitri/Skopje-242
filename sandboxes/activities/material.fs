#version 330
// Orthographic bench. Reconstruct surface normals from the actual mesh.
in vec4 tint;
in vec3 P;
uniform vec4 scene; // time, riverbank, rain, night
out vec4 result;
float hash(vec2 p){
    vec3 a=fract(p.xyx*vec3(.1031,.1030,.0973));
    a+=dot(a,a.yzx+33.33);
    return fract((a.x+a.y)*a.z);
}
float noise(vec2 p){
    vec2 k=floor(p),u=fract(p);
    u=u*u*(3.-2.*u);
    return mix(mix(hash(k),hash(k+vec2(1,0)),u.x),mix(hash(k+vec2(0,1)),hash(k+1.),u.x),u.y);
}
void main(){
    vec3 c=tint.rgb;
    vec3 n=normalize(cross(dFdx(P),dFdy(P)));
    vec2 uv=P.xy+P.zz*vec2(.33,.56);
    float dirt=.52*noise(uv*.041)+.31*noise(uv*.14)+.17*noise(uv*.46);
    float pits=noise(uv*.67);
    float grain=hash(floor(uv*1.1));
    float rubber=1.-smoothstep(.15,.26,c.g);
    float metal=smoothstep(.35,.68,c.b)*(1.-smoothstep(.18,.37,abs(c.r-c.b)));
    float wood=step(c.g+.06,c.r)*step(.25,c.g)*step(.5,scene.y)*step(P.z,-10.);
    float streak=noise(vec2(uv.x*.019,uv.y*.92)+dirt);
    float relief=dirt*.55+.21*pits+.12*grain+wood*streak*.6;
    n=normalize(n+vec3(-dFdx(relief),-dFdy(relief),0.)*(.44+rubber*.95+wood*.45));
    float chip=smoothstep(.76,.94,dirt+.066*grain);
    c*=.81+.29*dirt+.082*grain+.05*streak;
    c=mix(c,c*vec3(.57,.46,.39),chip*(1.-scene.y)*.54);
    c*=1.+wood*(streak-.55)*.76;
    float rough=clamp(.26+.21*dirt+.36*rubber+.32*chip-.11*metal,.14,.95);
    vec3 key=normalize(mix(vec3(-.72,.83,.44),vec3(.81,.55,.13),scene.y));
    float ndl=max(0.,dot(n,key));
    vec3 r=reflect(vec3(0,0,-1),n);
    vec3 light=mix(vec3(.21,.22,.26),vec3(.66,.79,.92),.5+.5*n.y);
    light+=vec3(1.,.79,.51)*ndl*1.5;
    float fresnel=pow(1.-clamp(n.z,0.,1.),4.);
    float lamp=pow(max(0.,dot(key,r)),mix(120.,6.,rough));
    float boxlight=exp(-abs(r.y-.55)*24.)*smoothstep(.24,.56,abs(r.x));
    float window=exp(-abs(r.x+.75)*10.)*step(-.15,r.y);
    vec3 energy=pow(c,vec3(2.2))*light;
    energy+=vec3(1.,.86,.68)*(lamp*2.7+window*.46+boxlight*.75)*(.045+.72*metal+.19*scene.y)*(1.-rough);
    energy+=vec3(.22,.31,.4)*fresnel*(.14+metal);
    energy*=1.-scene.w*.52;
    // Compress highlights in linear light while preserving the toe on rubber.
    energy=energy*(1.+energy*.09)/(1.+energy*.83);
    result=vec4(pow(max(energy,vec3(0)),vec3(1./2.2)),tint.a);
}
