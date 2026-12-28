#version 330
in vec2 fragTexCoord;
uniform sampler2D texture0;
uniform vec4 scene;
uniform vec4 event;
out vec4 result;
float h(vec2 p){
    vec3 k=fract(p.xyx*.1031);
    k+=dot(k,k.yzx+33.33);
    return fract((k.x+k.y)*k.z);
}
float noise(vec2 p){
    vec2 k=floor(p),a=fract(p);
    a*=a*(3.-2.*a);
    return mix(mix(h(k),h(k+vec2(1,0)),a.x),mix(h(k+vec2(0,1)),h(k+1.),a.x),a.y);
}
void main(){
    vec2 uv=fragTexCoord;
    vec2 q=uv*vec2(1280,720);
    vec3 c=texture(texture0,uv).rgb;
    float time=scene.x;
    if(scene.y>.5){
        float depth=smoothstep(.394,.72,uv.y);
        vec2 st=vec2(uv.x*38.,log(max(.04,uv.y-.314))*44.);
        float r=length((q-event.xy)*vec2(.57,1.));
        float waves=noise(st+vec2(-time*1.4,time*.45))+
                    .53*noise(st*2.54+vec2(time*.67,time*.81));
        float wake=event.z*sin(.57*r-time*7.)*exp(-r*.027);
        float height=waves+.62*wake;
        vec3 n=normalize(vec3(-dFdx(height)*2.,1.,dFdy(height)));
        vec3 view=normalize(vec3((.5-uv.x)*.75,.11+.53*depth,1.));
        vec3 refl=reflect(-view,n);
        float spec=pow(max(0.,dot(refl,normalize(vec3(.42,.27,-1)))),115.);
        vec3 env=texture(texture0,vec2(clamp(uv.x+.14*refl.x,0.,1.),clamp(.38-.46*refl.y,0.,.39))).rgb;
        vec3 water=mix(vec3(.044,.179,.182),env,.17+.39*pow(1.-max(0.,dot(n,view)),3.));
        water+=vec3(.79,.68,.44)*spec+.12*waves+.16*wake;
        c=mix(c,water,.81*depth);
        c=mix(c,c.bgr*vec3(.62,.82,.96),scene.z*.85);
        c*=mix(vec3(1.),vec3(.21,.31,.45),scene.w);
    }else{
        vec2 d=(q-event.xy)/event.zw;
        c*=1.-.84*exp(-dot(d,d)*1.46);
        c+=.015*noise(.05*q+vec2(time*.062,0.));
    }
    vec2 v=uv-.5;
    result=vec4(c*(1.04-.62*dot(v,v)),1.);
}
