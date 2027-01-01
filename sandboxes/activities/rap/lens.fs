#version 330
// World pass only. Captions, choices and speaker pointers are composited later.
in vec2 fragTexCoord;
uniform sampler2D texture0;
uniform sampler2D sceneDepth;
uniform vec4 lens;    // clip planes, last sharp metre, width of the far transition
uniform float aperture;
uniform float cutFX;
out vec4 finalColor;

float depthAt(vec2 uv) {
    float z=texture(sceneDepth,uv).r;
    return lens.x*lens.y / (lens.y-z*(lens.y-lens.x));
}
vec4 finishCut(vec3 c,vec2 uv) {
    if (cutFX<=0.) return vec4(c,1.);
    vec2 ray=(uv-.5)*cutFX*.085;
    vec3 streak=c;
    for(int i=1;i<=5;i++) streak+=texture(texture0,uv-ray*(float(i)/5.)).rgb;
    c=mix(c,streak/6.,min(1.,cutFX));
    float l=dot(c,vec3(.2126,.7152,.0722));
    c=mix(vec3(l),c,1.14)+mix(vec3(-.018,.003,.026),vec3(.05,.018,-.012),l);
    return vec4(c*(1.+.085*cutFX),1.);
}
void main() {
    vec2 uv=fragTexCoord;
    float z=depthAt(uv);
    float blur=smoothstep(lens.z,lens.z+lens.w,z);
    vec3 col=texture(texture0,uv).rgb;
    if (blur<.04) {
        finalColor=finishCut(col,uv);
        return;
    }
    // A small disc with depth rejection keeps a foreground face out of the
    // background gather, even where an arm crosses a bright apartment window.
    vec2 d=vec2(1.,0.);
    vec2 texel=aperture*blur/vec2(textureSize(texture0,0));
    vec3 sum=col*col;
    float total=1.;
    for (int i=0;i<20;i++) {
        vec2 p=uv+d*texel*sqrt((float(i)+.5)/20.);
        float weight=smoothstep(lens.z,lens.z+lens.w*.45,depthAt(p));
        vec3 c=texture(texture0,p).rgb;
        sum+=weight*c*c;
        total+=weight;
        d=mat2(-.73737,.67549,-.67549,-.73737)*d;
    }
    finalColor=finishCut(sqrt(sum/total),uv);
}
