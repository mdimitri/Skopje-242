in vec3 position;
in vec3 normal;
in vec3 albedo;
flat in vec2 feature;
flat in vec2 surface;
uniform vec3 eye;
uniform vec4 sun;
uniform vec4 settings;
out vec4 finalColor;
void main(){
    vec3 N = normalize(normal);
    vec3 V = normalize(eye-position);
    if(dot(N,V)<0.0) N=-N;
    vec3 L = normalize(sun.xyz);
    float daylight = sun.w;
    float wet = settings.x;
    float seed = roomSeed(settings.y,feature.x);
    vec3 horizon = mix(vec3(0.024,0.034,0.065),vec3(0.62,0.74,0.92),daylight);
    vec3 zenith = horizon*vec3(0.28,0.48,0.82);
    vec3 base = albedo*(1.0-wet*0.20);
    vec3 ambient = mix(horizon*0.18,zenith,0.5+0.5*N.y);
    vec3 c = ambient*base + directBRDF(base,N,V,L,mix(surface.x,0.29,wet),surface.y)
             *daylight*vec3(3.0,2.85,2.58);
    if(feature.x>0.0){
        if(feature.y<0.5) c = windowSurface(V,N,horizon,zenith,seed);
        c += roomLight(seed,0.68,feature.y>0.5)*(1.0-daylight);
    }
    if(settings.z==1.0) c=albedo;
    if(settings.z==2.0) c=0.5+0.5*N;
    if(settings.z==3.0) c=feature.x>0.0 ? vec3(seed,fract(seed*7.0),fract(seed*19.0)) : vec3(0.0);
    if(settings.z==4.0) c=vec3(length(eye-position)/150.0);
    if(settings.z==0.0) c=c/(1.0+c);
    finalColor=vec4(mix(12.92*c,1.055*pow(max(c,vec3(0.0)),vec3(1.0/2.4))-0.055,step(vec3(0.0031308),c)),1.0);
}
