uniform mat4 nearVP, farVP;
uniform vec4 skyLayer;
uniform vec3 ambientTint;
uniform int shadowLightLimit;
uniform vec4 shadowLamps[16];

// Coordinates from the installed mall plan: origin XZ, storey height, first floor.
uniform vec4 mallGrid;

uniform vec4 hallRect[5];   // a lamp-lit hall (gtchall.py) as rectangles along its axes: middle, half sizes
uniform vec4 hallSide;      // direction of its axis, floor, ceiling (0 = no hall)

bool lampLit(vec3 p) {
    if(hallSide.w<=hallSide.z || p.y<hallSide.z || p.y>hallSide.w) return false;
    vec2 q=vec2(dot(p.xz,hallSide.xy),dot(p.xz,vec2(-hallSide.y,hallSide.x)));
    for(int i=0;i<5;i++){
        vec2 d=abs(q-hallRect[i].xy)-hallRect[i].zw;
        if(max(d.x,d.y)<0.0) return true;
    }
    return false;
}
vec3 lampLevel(vec3 tint) {   // of those lamps, so that they look alike by day and under the night tint
    float night=mallGrid.z>0. ? .77 : .42;
    return mix(vec3(1.),vec3(night),clamp(wetInfo.z,0.,1.))/max(mix(vec3(dot(tint,vec3(.3333))),tint,.15),vec3(.08));
}
float skyFill(){ return skyLayer.w>0. ? skyLayer.w : 1.; }
float atlasTest(vec2 uv, float z) {
    vec2 d=textureLod(texture3,uv,0.0).rg;
    return step(d.x+d.y/255.0,z);
}
float filterShadow(vec2 uv, float depth, bool fine) {
    vec2 a=vec2(0.39,0.93)/4096.0;
    vec2 b=vec2(-a.y,a.x);
    float s=atlasTest(uv+a,depth)+atlasTest(uv-a,depth)+atlasTest(uv+b,depth)+atlasTest(uv-b,depth);
    if(!fine || s==0.0 || s==4.0) return s*0.25;
    return (s+atlasTest(uv,depth)*2.0+atlasTest(uv+a+b,depth)+atlasTest(uv+a-b,depth)
             +atlasTest(uv-a+b,depth)+atlasTest(uv-a-b,depth))*0.1;
}
float sunShadow(vec3 p, vec3 n) {
    float nl=clamp(dot(n,SUNL),0.0,1.0);
    if(shd.x<=0.0 || nl<0.015 || shd.w<=0.0 || lampLit(p)) return 0.0;
    float remaining=1.0, sum=0.0;
    for(int i=0;i<3;i++){
        float r=i==0 ? 48.0 : i==1 ? 195.0 : shd.w;
        float texel=r/1024.0;
        vec4 v=vec4(p+n*texel*(0.62+1.4*(1.0-nl)),1.0);
        vec3 q=(i==0 ? nearVP*v : i==1 ? lightVP*v : farVP*v).xyz*0.5+0.5;
        float edge=min(min(q.x,1.0-q.x),min(q.y,1.0-q.y));
        if(edge<0.002 || q.z<=0.0 || q.z>=1.0) continue;
        float weight=remaining*smoothstep(0.002,0.065,edge);
        vec2 uv=0.5*q.xy+vec2(i==1 ? 0.5 : 0.0,i==2 ? 0.5 : 0.0);
        float bias=(0.018+texel*(0.54+0.72*(1.0-nl)))/(2.0*r+719.0);
        sum+=weight*filterShadow(uv,q.z-bias,i==0)*(i==2 ? 0.66 : 1.0);
        remaining-=weight;
        if(remaining<0.001) break;
    }
    if(skyLayer.z>.0 && SUNL.y>.07 && p.y<625.){
        vec3 hit=p+SUNL*((625.-p.y)/SUNL.y);
        float cloud=cloudBase(cloudUV(hit,skyLayer.x),skyLayer.x);
        float mask=smoothstep(.51-.34*skyLayer.y,.77-.29*skyLayer.y,cloud);
        sum+=.42*mask*skyLayer.z*(1.-sum);
    }
    // Soften high-sun occlusion without dimming the unoccluded key light.
    float contrast=1.-.30*smoothstep(.32,.90,SUNL.y);
    return shd.x*contrast*smoothstep(.015,.10,nl)*sum;
}
bool headShadowed(int i){ return shd.w>0. && i<shadowLightLimit; }
float headVisibility(int i,float side,float height,float along){
    if(i>=shadowLightLimit || shd.w<=0. || along<.56) return 1.;
    vec2 off=.5*vec2(side,height)/along;
    if(max(abs(off.x),abs(off.y))>.493) return 1.;
    vec2 uv=i<4 ? vec2(.5625+.125*float(i),.9375)+.125*off :
        (vec2(3712.,2048.)+192.*(vec2(i%2,(i-4)/2)+.5+off))/4096.;
    float depth=(128.-64./(along-.045-.0018*along))/127.5;
    return 1.-.94*filterShadow(uv,depth,i<4);
}
float lampVisibility(vec3 p,vec3 bulb) {
    if(shd.w<=0.0) return 1.0;
    vec3 d=bulb-p;
    if(d.y<=0.65 || d.y>49.0) return 1.0;
    vec2 offset=-d.xz*(0.2/d.y);
    float edge=max(abs(offset.x),abs(offset.y));
    if(edge>=0.495) return 1.0;
    for(int i=0;i<shadowLightLimit;i++){
        vec4 light=shadowLamps[i];
        vec3 diff=light.xyz-bulb;
        if(light.w<=0.0 || dot(diff,diff)>0.01) continue;
        vec2 uv=i<4 ? vec2(.578125)+.15625*(offset+vec2(i%2,i/2)) :
            (vec2(3328.,2048.)+192.*(vec2(i%2,(i-4)/2)+.5+offset))/4096.;
        float z=1.01-0.505/(d.y-0.055);
        return 1.0-0.88*(1.0-smoothstep(0.41,0.495,edge))*filterShadow(uv,z,false);
    }
    return 1.0;
}
