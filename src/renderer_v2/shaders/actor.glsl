// Authored vertex colours already carry a daylight term. Correct its direction
// before adding independently shadowed local irradiance.
vec3 actorLight(vec3 base, vec3 p, vec3 n, vec3 sun, vec3 tint, float visibility) {
    if(lampLit(p)) return base*(.96+.22*n.y+.08*n.x)*vec3(1.,.985,.96)/max(tint,vec3(.08));
    float daylight=clamp(shd.x/.92,0.,1.);
    // Remove the residual key-light highlight inside an opaque shadow.
    float clear=clamp(1.-(1.-visibility)/max(shd.x,.001),0.,1.);
    float direct=max(dot(n,sun),0.)*clear;
    float baked=max(dot(n,vec3(-.4494,.799,-.3995)),0.);
    vec3 ambient=ambientField(p,n)*sqrt(skyFill()*ambientTint);
    vec3 directColor=vec3(.61,.57,.55)*SUNCOL*direct;
    vec3 gain=mix(ambient,(vec3(.54,.59,.67)*ambient+directColor)/(.58+.48*baked),daylight);
    vec3 local=vec3(0.);
    for(int i=0;i<16;++i){
        if(float(i)>=lampInfo.x) break;
        vec4 l=lampP[i];
        vec3 delta=l.xyz-p;
        float d2=dot(delta,delta);
        if(d2>=l.w*l.w) continue;
        float fall=1.-d2/(l.w*l.w);
        float diffuse=.09+.91*max(0.,dot(n,delta*inversesqrt(d2+.001)));
        local+=vec3(1.,.76,.42)*lampGain[i]*diffuse*fall*fall*lampVisibility(p+n*.04,l.xyz);
    }
    local*=lampInfo.y;
    return base*gain+(base+.06)*local/(1.+.38*local)/max(tint,vec3(.06));
}
