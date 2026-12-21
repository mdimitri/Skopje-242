#version 330
in vec3 vertexPosition;
in vec3 vertexNormal;
in vec4 vertexColor;
in vec2 vertexTexCoord;
in vec2 vertexTexCoord2;
uniform mat4 mvp;
out vec3 position;
out vec3 normal;
out vec3 albedo;
flat out vec2 feature;
flat out vec2 surface;
void main(){
    gl_Position = mvp*vec4(vertexPosition,1.0);
    position = vertexPosition;
    normal = vertexNormal;
    albedo = vertexColor.rgb;
    feature = vertexTexCoord;
    surface = vertexTexCoord2;
}
