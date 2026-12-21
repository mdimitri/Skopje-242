#version 330
uniform sampler2D texture0, previous;
uniform float elapsed;
out vec4 finalColor;
void main(){
    // One output pixel. Meter the resolved scene before UI and tone mapping.
    float logSum=0., weights=0., glare=0., peak=0.;
    for(int y=0;y<18;y++) for(int x=0;x<32;x++){
        vec2 st=(vec2(x,y)+.5)/vec2(32.,18.);
        vec3 c=textureLod(texture0,st,0.).rgb;
        float lum=dot(c*c,vec3(.2126,.7152,.0722));
        vec2 d=st-.5;
        float w=1./(1.+7.*dot(d,d));
        logSum+=w*log2(.025+min(lum,4.));
        weights+=w;
        glare+=w*smoothstep(.63,1.55,lum);
        peak=max(peak,w*smoothstep(.92,3.,lum));
    }
    float avg=exp2(logSum/weights);
    float bright=max(peak,glare/(glare+4.));
    float target=clamp(pow(.19/avg,.36)*mix(1.,.34,bright),.24,1.45);
    float last=texelFetch(previous,ivec2(0),0).r;
    float speed=target<last ? 1.75 : .58;
    float gain=mix(last,target,1.-exp(-elapsed*speed));
    finalColor=vec4(gain,avg,bright,1.);
}
