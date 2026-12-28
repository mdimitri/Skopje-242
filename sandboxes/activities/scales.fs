#version 330
in vec2 fragTexCoord;
in vec4 fragColor;
out vec4 result;
void main(){
    float u=fragTexCoord.x,v=fragTexCoord.y;
    float h=cos(v);
    vec2 grid=vec2(36.*u,39.*v);
    grid.x+=.5*mod(floor(grid.y),2.);
    vec2 cell=fract(grid)-.5;
    float scale=length(cell*vec2(.95,.74));
    float cheek=smoothstep(.57,.61,u-.12*h*h);
    float grain=fract(52.982*fract(dot(floor(grid),vec2(.06711,.005837))));
    float height=(1.-cheek)*(.7*(1.-smoothstep(.36,.52,scale))+.15*grain);
    vec3 n=normalize(vec3(.32*u*u*u,h,sin(v))+vec3(-dFdx(height)*.27,-dFdy(height)*.25,0.));
    vec3 c=fragColor.rgb*(.62+.31*height+.14*grain);
    c=mix(c,vec3(.85,.78,.62),.82*smoothstep(.05,.81,-h));
    c*=1.-.62*smoothstep(.19,.94,h);
    c=mix(c,fragColor.rgb*(.71-.37*h),cheek);
    float gill=u-.12*h*h-.58;
    c*=1.-.45*exp(-abs(gill)*138.);
    c*=1.-.19*exp(-abs(h-.06)*46.)*(1.-cheek);
    float sun=pow(max(0.,dot(n,normalize(vec3(.4,.58,1.)))),43.);
    float wet=pow(max(0.,dot(n,normalize(vec3(-.2,.12,1.)))),67.);
    c+=vec3(.72,.60,.36)*sun+vec3(.21,.32,.39)*wet+.15*pow(1.-abs(n.z),2.);
    result=vec4(c,1.);
}
