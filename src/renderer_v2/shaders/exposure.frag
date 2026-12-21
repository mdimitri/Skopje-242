#version 330
uniform sampler2D texture0, previous;
uniform float elapsed;
out vec4 finalColor;
void main(){
    // One output pixel. Meter the resolved scene before UI and tone mapping.
    float logSum=0., weights=0., glare=0.;
    for(int y=0;y<18;y++) for(int x=0;x<32;x++){
        vec2 st=(vec2(x,y)+.5)/vec2(32.,18.);
        vec3 c=textureLod(texture0,st,0.).rgb;
        float lum=dot(c*c,vec3(.2126,.7152,.0722));
        vec2 d=st-.5;
        float w=1./(1.+7.*dot(d,d));
        logSum+=w*log2(.025+min(lum,4.));
        weights+=w;
        glare+=w*smoothstep(.88,2.,lum);
    }
    float avg=exp2(logSum/weights);
    float target=clamp(pow(.22/avg,.28)/(1.+.95*glare/(glare+3.)),.43,1.32);
    float last=texelFetch(previous,ivec2(0),0).r;
    float speed=target<last ? 1.35 : .65;
    float gain=mix(last,target,1.-exp(-elapsed*speed));
    finalColor=vec4(gain,avg,glare,1.);
}
