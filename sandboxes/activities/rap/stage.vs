#version 330
in vec3 vertexPosition;
in vec3 vertexNormal;
in vec4 vertexColor;
in vec2 vertexTexCoord;
in vec4 vertexTangent;
uniform mat4 mvp;
uniform vec4 bones[45];
uniform vec4 mode;
out vec3 p,n;
out vec2 uv;
out vec4 dye;

mat4x3 joint(int b){
    int i=b*3;
    return transpose(mat3x4(bones[i],bones[i+1],bones[i+2]));
}
void main(){
    p=vertexPosition;
    n=vertexNormal;
    dye=vertexColor;
    uv=vertexTexCoord;
    if(mode.x>0.5){
        // The dog's rigid sections carry a single joint index in UV.x.
        vec4 t=mode.x>1.5 ? vec4(uv.xx,0.,0.) : vertexTangent;
        if(mode.x>1.5) uv=vertexPosition.xy+vertexPosition.z*vec2(.18,.71);
        mat4x3 r=joint(int(t.x))*(1.-t.z)+joint(int(t.y))*t.z;
        p=r*vec4(p-vec3(0,t.w*mode.w,0),1.);
        n=r*vec4(n,0.);
        if(mode.y>0.5) p=vec3(p.x+p.y*.63,.005,p.z-p.y*.48);
    }
    gl_Position=mvp*vec4(p,1.);
}
