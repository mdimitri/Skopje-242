#version 330
in vec3 vertexPosition;
in vec3 vertexNormal;
in vec2 vertexTexCoord;
in vec4 vertexColor;
uniform mat4 mvp;
uniform vec4 rows[3];
uniform vec4 fx,view;
uniform sampler2D texture0;
out vec3 N,P,q;
out vec4 tint;
out vec2 uv;
void main(){
    vec3 a=vertexPosition;
    int m=int(vertexColor.a*255.+.5);
    uv=vertexTexCoord;
    if(m==5){
        vec4 field=texture(texture0,uv);
        a.y+=(field.g-.5)*.24*fx.x;
    }
    if(m==6 && fx.x!=0.)a.y+=smoothstep(.65,1.,a.y)*a.x*fx.x*.001;
    if(m==12 && uv.y>.5)a.y+=4.*texture(texture0,a.xz/vec2(360.,240.)+.5).r;
    if(m==19)a.x+=.052*sin(a.z*4.+a.y*3.+view.z*2.);
    if(m==3 && fx.w>0.){
        float slit=length(vec2((uv.x-.29)/.243,sin(uv.y*.5)/.37));
        a.y*=.19+.81*smoothstep(.71,1.,slit);
    }
    mat3 M=transpose(mat3(rows[0].xyz, rows[1].xyz, rows[2].xyz));
    P=M*a+vec3(rows[0].w,rows[1].w,rows[2].w);
    q=vertexPosition;
    N=normalize(vec3(.000001)+M*(vertexNormal/max(vec3(1e-7),vec3(dot(M[0],M[0]),dot(M[1],M[1]),dot(M[2],M[2])))));
    tint=vertexColor;
    gl_Position=mvp*vec4(P,1.);
}
