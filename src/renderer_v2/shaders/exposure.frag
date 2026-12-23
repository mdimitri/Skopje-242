#version 330
in vec2 fragTexCoord;
uniform sampler2D texture0, previous;
uniform float elapsed;
uniform int stage;
out vec4 finalColor;
void main(){
    if(stage == 0){
        // Parallel 8x6 reduction: 48 threads each sample a 4x3 block of the 32x18 grid.
        ivec2 tile = ivec2(gl_FragCoord.xy);
        float logSum=0., weights=0., glare=0., peak=0.;
        for(int dy=0;dy<3;dy++) for(int dx=0;dx<4;dx++){
            vec2 st=(vec2(tile.x*4+dx, tile.y*3+dy)+.5)/vec2(32.,18.);
            vec3 c=textureLod(texture0,st,0.).rgb;
            float lum=dot(c*c,vec3(.2126,.7152,.0722));
            vec2 d=st-.5;
            float w=1./(1.+7.*dot(d,d));
            logSum+=w*log2(.025+min(lum,4.));
            weights+=w;
            glare+=w*smoothstep(.63,1.55,lum);
            peak=max(peak,w*smoothstep(.92,3.,lum));
        }
        finalColor=vec4(logSum,weights,glare,peak);
        return;
    }
    // Stage 1: reduce 8x6 partial sums in 48 L1-cached fetches.
    float logSum=0., weights=0., glare=0., peak=0.;
    for(int y=0;y<6;y++) for(int x=0;x<8;x++){
        vec4 s=texelFetch(texture0,ivec2(x,y),0);
        logSum+=s.r;
        weights+=s.g;
        glare+=s.b;
        peak=max(peak,s.a);
    }
    float avg=exp2(logSum/max(weights,1e-5));
    float bright=max(peak,glare/(glare+4.));
    float target=clamp(pow(.19/avg,.36)*mix(1.,.34,bright),.24,1.45);
    float last=texelFetch(previous,ivec2(0),0).r;
    float speed=target<last ? 1.75 : .58;
    float gain=mix(last,target,1.-exp(-elapsed*speed));
    finalColor=vec4(gain,avg,bright,1.);
}
