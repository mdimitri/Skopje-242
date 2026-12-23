// Scene-linear dielectric and conductor response, single-scattering GGX.
vec3 directBRDF(vec3 base, vec3 N, vec3 V, vec3 L, float rough, float metal) {
    vec3 H = normalize(V + L + vec3(1e-6));
    float nl = max(dot(N,L),0.0), nv = max(dot(N,V),0.001);
    float nh = max(dot(N,H),0.0), vh = clamp(dot(V,H),0.0,1.0);
    float a2 = pow(max(rough,0.08),4.0);
    float d = nh*nh*(a2-1.0)+1.0;
    float D = a2 / (3.141593*d*d);
    float vis = 0.5 / max(0.0001,nl*sqrt(nv*nv*(1.0-a2)+a2)+nv*sqrt(nl*nl*(1.0-a2)+a2));
    vec3 f0 = mix(vec3(0.04),base,metal);
    vec3 F = f0 + (1.0-f0)*pow(1.0-vh,5.0);
    return nl*((1.0-F)*(1.0-metal)*base/3.141593 + F*D*vis);
}

float roomSeed(float site, float opening) {
    uint n = uint(round(site))*1664525u + uint(round(opening))*1013904223u;
    n ^= n >> 16;
    n *= 2246822519u;
    return float(n >> 8)/16777216.0;
}

uniform vec2 windowPhase;
float roomOn(float seed, float occupied) {
    // A continuous triangle wave avoids sudden changes when a room wraps.
    float rate = fract(seed*37.)-.5;
    float rank = .01 + .98*abs(2.*fract(seed+windowPhase.x+rate*windowPhase.y)-1.);
    return smoothstep(rank-.01,rank+.01,occupied);
}

vec3 roomLight(float seed, float occupied, bool fixture) {
    float on = fixture ? 1.0 : roomOn(seed,occupied);
    vec3 bulb = mix(vec3(1.0,0.72,0.41),vec3(0.69,0.83,1.0),step(0.91,seed));
    return bulb*on*(0.34+0.46*fract(seed*17.0));
}

vec3 windowSurface(vec3 V, vec3 N, vec3 horizon, vec3 zenith, float seed) {
    vec3 R = reflect(-V,N);
    float f = 0.04+0.96*pow(1.0-clamp(dot(N,V),0.0,1.0),5.0);
    vec3 sky = mix(horizon,zenith,sqrt(max(R.y,0.0)));
    vec3 env = mix(horizon*0.17,sky,smoothstep(-0.15,0.22,R.y));
    return mix(vec3(0.028,0.041,0.052)*(0.5+seed),env,f);
}
