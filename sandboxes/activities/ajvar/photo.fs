#version 330
in vec2 fragTexCoord;
uniform sampler2D texture0;
out vec4 finalColor;
void main(){
    vec2 p=fragTexCoord;
    vec3 c=vec3(0.);
    for(int i=0;i<24;i++){
        float a=float(i)*2.39996;
        vec2 d=vec2(cos(a),sin(a))*sqrt(float(i)/24.)*.008;
        c+=textureLod(texture0,clamp(p+d,.003,.997),3.).rgb;
    }
    c/=24.;
    float glow=exp(-length((p-vec2(.11,.88))*vec2(2.,2.8))*2.);
    c=mix(c*vec3(1.08,.94,.86),vec3(.31,.38,.42),.11)+vec3(.64,.37,.11)*glow;
    c*=1.02-.24*dot(p-.5,p-.5);
    finalColor=vec4(c,1.);
}
