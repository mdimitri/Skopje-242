// Paints the pigeon's texture atlas on the GPU: the mesh is drawn flat in UV space and every pixel is coloured from
// what it is (feather, row, position along the feather, place on the body). Outputs albedo+alpha, normal, and
// packed maps (ambient occlusion R, roughness G, neck shine B).
(() => {
const FX = PigeonWear.EFFECTS, defs = FX.map((e, i) => `#define W_${e[0]} uW[${i}]`).join('\n');
const VERT = `in vec3 position; in vec2 uv; in vec4 aA, aB; out vec4 A, B; out vec3 P; out vec2 UV;
void main(){ A=aA; B=aB; P=position; UV=uv; gl_Position=vec4(uv*2.-1.,0.,1.); }`;
const FRAG = `precision highp float; precision highp int;
in vec4 A,B; in vec3 P; in vec2 UV; layout(location=0) out vec4 o0; layout(location=1) out vec4 o1;
precision highp sampler3D; uniform sampler3D uN; uniform float uW[${FX.length}]; uniform float uCols[128]; uniform float uSeed,uWs;
uniform vec3 cHead,cNeck,cBreast,cBelly,cBack,cWing,cBar,cFlight,cTail,cBand,cRump,cIris,cBill,cCere,cFoot,cClaw,cRing,cCap;
uniform float uPattern,uBarFade,uGrizzle,uPied,uPiedSeed,uWhiteFl,uWhiteHead,uWhiteTail,uWhiteWing,uWhiteBelly,uCapOn,uCollar,uPatch,uStripes,uLace,uIr,uHue,uContrast,uBib,uBarred,uFace;
${defs}
float h1(float n){return fract(sin(n*12.9898+4.137)*43758.5453);}
float h2(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
float h3(vec3 p){return texelFetch(uN,ivec3(floor(p))&31,0).r;}
float n3(vec3 x){vec3 i=floor(x),f=x-i;f=f*f*(3.-2.*f);return texture(uN,(i+f+.5)/32.).r;}
float fb(vec3 p){return n3(p)*.5+n3(p*2.1+7.)*.27+n3(p*4.3+3.)*.15+n3(p*9.1)*.08;}
float ss(float a,float b,float x){return smoothstep(a,b,x);}
float lum(vec3 c){return dot(c,vec3(.3,.55,.15));}
// round spots scattered through space; sz in cm, keep = share of cells used
float spots(vec3 p,float cell,float sz,float keep,float sd){sd=floor(sd*7.);vec3 q=p/cell+sd*.37,i=floor(q-.5);float m=0.,wob=.35*sz*(n3(p*(2.2/sz)+sd)-.5);
 for(int k=0;k<8;k++){vec3 c=i+vec3(k&1,(k>>1)&1,k>>2);float r=h3(c+sd),t=h3(c+vec3(3.,1.,2.)+sd);vec3 o=c+.5+.3*(vec3(t,h3(c.yzx+5.+sd),h3(c.zxy+9.+sd))-.5);
 m=max(m,step(r,keep)*(1.-ss(sz*(.55+.5*t),sz*(.7+.5*t),length(q-o)*cell+wob)));}return m;}
bool big_(float g){return g>=2.&&g!=21.;}
float big_top(vec3 p,float g,float t){ return g<.5?1.-ss(.3,.62,t):g==1.||g==10.||g==13.||g==21.?0.:g>=2.&&g<=9.?1.-.55*ss(13.5,8.,p.y):1.; }
float side(float k){return h1(uWs*3.1+k)>.5?1.:-1.;}
void main(){
 float g=floor(A.x+.5),a=A.y,b=A.z,id=A.w,al=1.,r=.72,h=0.,ir=0.,ao=1.; vec3 c=vec3(.5),Pm=vec3(P.xy,abs(P.z));
 float feather=0.,fa=a,fb1=b,len=B.z,wid=abs(B.w),fid=0.,skin=0.,expo=1.,cut=0.; bool body=g<1.5||g==21.;
 // ---- plumage: find the small feather this pixel belongs to on the body, or use the quill feather itself
 id=floor(id+.5); fid=id; float idx=B.x,th=B.y;
 if(g<.5){ feather=1.; float row=B.z,ang=B.w; float R=0.,bb=0.,aa=0.,n=0.,cell=0.;
  for(int k=3;k>=1;k--){ R=floor(row)+float(k); n=uCols[int(clamp(R,0.,127.))]; float x=ang*n+.5*mod(R,2.),i=floor(x); cell=mod(i,n)+R*61.; float j=h1(cell)-.5; aa=(fract(x)-.5)*2.+.12*j; bb=(R-row)/2.5+.05*j; float w=bb<.6?1.:sqrt(max(0.,1.-pow((bb-.6)/.4,2.))); if(abs(aa)<w*(1.04-.30*n3(vec3(aa*3.,bb*15.,cell)))) break; }
  fa=aa; fb1=clamp(bb,0.,1.); fid=cell+300.; float fine=ss(9.,11.,idx); len=mix(2.4,.6,fine); wid=mix(1.4,.35,fine); }
 else if(g<1.5||g==21.){ feather=1.; vec2 q=vec2(a*7.,b*9.); float rr=floor(q.y); q.x+=.5*mod(rr,2.); fa=(fract(q.x)-.5)*2.; fb1=.4+.6*fract(q.y); fid=rr*13.+floor(q.x)+900.; len=1.4; wid=1.1; }
 else if(g<13.5||g==22.||g==23.) feather=1.;
 float rnd=h1(fid),rnd2=h1(fid*1.7+3.);
 if(feather>.5){
  // ---- pigment
  float white=0.,dark=0.; bool flight=g==2.||g==3.,wing=g>=2.&&g<=10.;
  if(g<.5){
   float neck=ss(5.5,7.3,idx-(th-.5)*1.1),head=ss(10.0,11.0,idx),rump=(1.-ss(1.9,2.9,idx))*(1.-ss(.3,.55,th));
   c=mix(mix(cBack,cWing,.8),cBreast,ss(.25,.5,th)); c=mix(c,cBelly,ss(.55,.95,th)*(1.-ss(3.6,5.4,idx))); c=mix(c,cRump,rump); c=mix(c,cNeck,neck); c=mix(c,cHead,head);
   ir=uIr*neck*(1.-ss(9.8,10.9,idx)); float hb=ss(6.6,9.4,idx+2.6*(fb(P*.45+3.)-.5)-1.2*abs(th-.5)+uHue*.8); vec3 sh=mix(vec3(.20,.07,.22),vec3(.035,.17,.12),hb); c=mix(c,c*.55+sh*.5,ir*.30);
   float cap=ss(11.9,12.3,idx+(.5-th)*1.6)*uCapOn; c=mix(c,cCap,cap);
   white=max(white,uWhiteHead*ss(11.0,11.6,idx+.5*(n3(P*1.4)-.5))); white=max(white,uWhiteBelly*ss(.42,.55,th)*(1.-ss(3.4,4.2,idx)));
   float col=uCollar*ss(8.85,8.95,idx-(th)*.55)*(1.-ss(9.3,9.42,idx-(th)*.55))*(1.-ss(.6,.68,th)); c=mix(c,vec3(.035),col); c=mix(c,vec3(.7),uCollar*ss(8.7,8.78,idx-th*.55)*(1.-ss(8.85,8.92,idx-th*.55))*(1.-ss(.6,.66,th))*.8);
   float pat=uPatch*(1.-ss(.75,1.,length(vec2((idx-8.7)/.85,(th-.45)/.17)+.25*(n3(P*1.3)-.5)))); white=max(white,pat);
   c=mix(c,vec3(.02,.018,.016),uBib*ss(7.6,8.1,idx)*(1.-ss(13.2,14.,idx))*ss(.70,.80,th+.10*(n3(P*2.)-.5)));
   c=mix(c,cBar,uBarred*step(.5,fract(B.z))*ss(.36,.5,th)*(1.-ss(9.,10.5,idx))*.8);
   if(uFace>.5){ // sparrows. 1 cock: grey crown, chestnut from the eye to the nape, pale cheek, black lores and bib; 2 hen: pale brow; 3 tree sparrow: brown cap, cheek spot
    float t=th+.05*(n3(P*3.)-.5),i=idx+.3*(n3(P*2.+5.)-.5),hd=ss(9.6,10.7,i); vec3 pale=mix(cBelly,vec3(.80,.77,.71),.5),f=pale,ink=vec3(.022,.019,.017);
    if(uFace<1.5){ f=mix(cHead,f,ss(.40,.47,t+.05*ss(11.6,13.,i))); f=mix(cCap,f,ss(.21,.27,t)); f=mix(f,ink,ss(13.45,13.75,i)*ss(.33,.38,t)); f=mix(f,ink,ss(.69,.75,t)); f=mix(f,pale*1.1,1.-ss(.7,1.,length(vec2((i-12.75)/.42,(t-.36)/.035)))); }
    else if(uFace<2.5){ f=mix(cHead,mix(cHead,pale,.55),ss(.44,.52,t)); f=mix(f,pale,(1.-ss(.035,.06,abs(t-.315)))*(1.-ss(13.6,14.2,i))); f=mix(f,pale,ss(.66,.76,t)); }
    else { f=mix(cHead,f,ss(.36,.42,t)); f=mix(f,ink,ss(13.45,13.75,i)*ss(.36,.41,t)); f=mix(f,ink,1.-ss(.75,1.,length(vec2((i-11.9)/.62,(t-.56)/.075)))); f=mix(f,ink,ss(.77,.82,t)); }
    c=mix(c,f,hd); if(uFace<1.5) c=mix(c,ink,ss(7.7,8.5,i)*(1.-hd)*ss(.72,.79,t)); }
   float st=uStripes*(1.-ss(.8,1.,length(vec2((idx-9.1)/.7,(th-.42)/.15)))); c=mix(c,mix(vec3(.03),vec3(.72,.76,.8),step(.5,fract(idx*3.2+th*3.))),st);
  } else if(g==1.||g==21.){ c=mix(cBelly,cBreast,.45); if(g==1.) white=max(white,uWhiteBelly); }
  else if(g==22.) c=mix(cHead,cNeck,.4)*.95; else if(g==23.) c=mix(cBelly,cFlight,.35);
  else if(g==10.) c=mix(vec3(.84),cBelly,.1)*(1.-.08*b);
  else if(g==11.){ c=mix(cTail,cTail*.86,b); float bd=ss(.76,.80,b)*(1.-ss(.93,.965,b)); c=mix(c,cBand,bd*uContrast); if(abs(B.x)>.85) c=mix(c,vec3(.72),ss(.35,.6,a*sign(B.x))*(1.-ss(.7,.8,b))*.75); }
  else if(g==12.) c=mix(cTail,cRump,B.y>1.5?.55:.15); else if(g==13.) c=mix(cTail,cBelly,.55);
  else if(g==9.) c=mix(cBack,cWing,.35);
  else { c=mix(cWing,cBack,g==6.?.10:0.);
   if(g==2.||g==7.||g==8.){ c=mix(mix(cWing,cFlight,.62),cFlight,ss(.25,.75,b+a*.15)); if(g==2.) c=mix(c,cWing,.35*ss(.1,.5,-a)*(1.-ss(.45,.62,b))); }
   if(g==3.) c=mix(cWing,mix(cWing,cFlight,.5),ss(.1,.55,B.x/.55)*.8);
   if(uPattern>.5){ float bar=0.; if(g==4.) bar=ss(.63,.68,b); if(g==3.) bar=ss(.79,.82,b); dark=bar;
    if(uPattern>1.5){ float notch=uPattern>2.5?.16:.42; if(g==4.||g==5.||g==6.){ float t=abs(a)-(1.-notch*2.3)-max(0.,.9-b)*1.1; dark=max(bar,(1.-ss(-.06,.06,t*(b>.5?1.:0.)-(b>.5?0.:1.)))*ss(.2,.4,b)); if(uPattern>2.5) dark=max(dark,.75); } if(g==9.) dark=max(dark,.55*ss(.3,.7,1.-abs(a)*.6)); }
    c=mix(c,cBar,clamp(dark*uContrast*(1.-uBarFade),0.,1.)); }
   if(uPatch>.5&&(g==7.||g==6.)&&B.x>.5) white=max(white,ss(.1,.4,-a+.5)*.9);
   if(uWhiteWing>.5) white=1.; if(g==2.&&uWhiteFl>.5){ float k=(B.x-.55)/.45*9.; if(k>9.5-uWhiteFl-1.5*h1(uPiedSeed+sign(P.z))) white=1.; }
   if(uLace>0.&&(g>=3.&&g<=6.||g==9.)) c=mix(mix(c,cBar,.55*uLace),mix(c*1.35,vec3(.62,.36,.2),.35),ss(.55,.9,max(abs(a),(b-.5)*2.)));
  }
  if((g==11.||g==12.)&&uWhiteTail>.5) white=1.;
  float pn=fb(vec3(Pm.xy,P.z)*.17+uPiedSeed); if(uPied>0.) white=max(white,step(1.-ss(0.,1.,uPied)*.74-.10,pn+.16*(rnd-.5)));
  c=mix(c,vec3(.80,.79,.765)*(.97+.05*rnd),clamp(white,0.,1.)); ir*=1.-white; dark*=1.-white;
  if(uGrizzle>0.) c=mix(c,vec3(.74,.73,.72),uGrizzle*ss(.35,.75,n3(vec3(fa*4.,fb1*7.,rnd*90.)))*(1.-dark*.6)*.85);
  // ---- feather structure
  float L0=lum(c),light=ss(.25,.7,L0); c*=big_(g)?.92+.16*rnd:.97+.06*rnd; c=mix(c,c*vec3(1.03,.99,.95),rnd2-.5);
  bool big=big_(g); float barb=fb1*len+abs(fa)*wid*.5*1.1; float br=n3(vec3(barb*16.,fid,1.))*.6+n3(vec3(barb*34.,fid*2.,5.))*.4; c*=.93+.14*br;
  float shaft=1.-ss(.0,big?.055:.03,abs(fa)); if(big){ shaft*=1.-ss(.9,1.,fb1); c=mix(c,mix(c*.55,vec3(.42,.38,.33),light),shaft*(flight||g==11.?.7:.35)); }
  h=(1.-fa*fa)*(big?.05:.010)*min(wid,1.6)+shaft*(big?.018:.004)+(br-.5)*.007; if(!big) h+=.008*fb1*min(len,1.6);
  float edge=ss(.62,1.,abs(fa)); if(!big){ edge=max(edge,ss(.82,1.,fb1)); c*=1.-.05*ss(.7,.0,fb1); ao=mix(.93,1.,ss(.12,.6,fb1)); } else { ao=mix(.62,1.,ss(.1,.55,b)); c=mix(c,c*1.10+.012,ss(.86,1.,b)*.6); }
  r=mix(.66,.52,ir)-(flight||g==11.?.08:0.); 
  // ---- wear on feathers
  float N=n3(vec3(fid*3.1,fb1*3.,uWs)),exposed=big?ss(.35,.8,b):1.,top=ss(.62,.2,big&&wing?.3:th);
  float gy=lum(c); c=mix(c,mix(vec3(gy),vec3(.34,.33,.32),.35),W_fade*.55); c=mix(c,c*vec3(1.05,.82,.62)+vec3(.075,.045,.02),W_bleach*(flight||g==11.||g==7.?.95:.25)*exposed*(.5+.5*rnd));
  c=mix(c,c*vec3(1.,.90,.64),W_yellow*light); ir*=1.-.92*W_gloss;
  c=mix(c,vec3(.52,.48,.43),W_fringe*.65*max(ss(.72,1.,abs(fa)),ss(.88,1.,fb1))*(.4+.6*N)*(1.-light*.5));
  c=mix(c,vec3(.62),W_grey*step(1.-.13*W_grey,h1(fid*5.3))*.75*(g<.5?ss(7.,11.,idx)*.6+.4:.4));
  if(big){
   float e=n3(vec3(barb*9.,fid,uWs+sign(a))),e2=n3(vec3(b*len*2.2,fid*2.,uWs+sign(a)*3.));
   cut=max(cut,step(1.-(.02+.30*W_fray*e*(.4+rnd)),abs(a))*step(.12,b)); cut=max(cut,step(1.-(.02+.2*W_fray*e),b));
   cut=max(cut,step(.80,e2+.12*W_split)*step(1.-.75*W_split,abs(a))*step(.2,b)*step(.25,W_split));
   float brk=1.-W_tips*step(.55,rnd2)*(.08+.28*rnd); cut=max(cut,step(brk+.05*(n3(vec3(a*7.,fid,2.))-.5),b)*step(.05,W_tips));
   float ho=length(vec2(fract(a*2.+rnd)-.5,(fract(b*len*1.3+rnd2)-.5)*1.2)); cut=max(cut,(1.-step(.13*W_mites,ho))*step(1.-.4*W_mites,h2(vec2(floor(a*2.+rnd),floor(b*len*1.3+rnd2))+fid)));
   float sb=ss(.75,.95,sin((b*len+rnd)*7.)); c*=1.-.4*W_stress*sb*(flight||g==11.?1.:.4); h-=.02*W_stress*sb;
  } else c=mix(c,c*.72,W_fray*.5*step(.7,N)*edge);
  float pin=step(1.-.22*W_pins,h1(fid*9.1+uWs))*(big&&!flight?1.:g<.5?ss(6.,8.,idx):0.); c=mix(c,mix(vec3(.36,.38,.45),vec3(.75,.70,.62),ss(.5,.9,fb1)),pin*(1.-ss(.25,.5,abs(fa)))); h+=pin*.05*(1.-fa*fa);
  float mat=W_greasy*ss(.45,.65,n3(P*.7+uWs)); c*=1.-.35*mat; r=mix(r,.38,mat); c*=1.-.25*mat*step(.6,n3(vec3(P.x*.5,P.y*3.,P.z*3.)));
  if(g<.5){ // skin showing through
   float bn=W_baldNeck*(1.-ss(.6,1.,length(vec2((idx-8.2)/1.1,(th-.45-.2*h1(uWs))/.24))+.5*(n3(P*1.6)-.5)))*step(0.,P.z*side(1.));
   float bh=W_baldHead*spots(P,1.3,.34,.42,uWs)*ss(10.6,11.4,idx)*(1.-ss(.35,.6,th)); float bc=W_baldChest*(1.-ss(.6,1.,length(vec2((idx-4.6)/1.4,(th-.92)/.2))+.5*(n3(P*1.1)-.5)));
   skin=clamp((bn+bh+bc)*1.5,0.,1.); vec3 sk=vec3(.56,.27,.22)*(.85+.3*n3(P*7.)); c=mix(c,sk,skin); h=mix(h,.02*spots(P,.35,.07,.7,3.),skin); ir*=1.-skin; r=mix(r,.55,skin); ao=mix(ao,.85,skin);
   float sc=W_scar*(1.-ss(.05,.12,abs((P.y-13.)-.5*(P.x-6.)+.25*sin(P.x*3.))))*ss(3.,4.2,idx)*(1.-ss(6.6,7.4,idx))*step(.2,P.z*side(5.))*step(P.z*side(5.),3.6); c=mix(c,vec3(.52,.25,.22),sc); h-=.06*sc; ir*=1.-sc;
  }
 } else if(g==14.||g==15.){ // legs, toes, claws
  if(g==15.){ c=mix(cClaw,cClaw*.6,b); r=.38; h=.004*n3(vec3(b*30.,a*2.,1.)); c=mix(c,c*1.4+.05,W_claws*step(.6,n3(vec3(b*24.,id,2.)))); }
  else { float rows=B.x>.5?15.:17.; vec2 q=vec2(a*(B.x>.5?3.:4.),b*rows); float under=0.;
   if(B.x<.5) under=ss(.1,.5,-sin((a*.5+.5)*6.2832)); if(B.x==1.) under=ss(.25,.7,-sin((a*.5+.5)*6.2832));
   float sr=floor(q.y),plate=fract(q.y),gap=ss(0.,.13,plate)*(1.-ss(.87,1.,plate)); float cobble=1.-ss(.25,.55,length(fract(vec2(q.x*1.6+.5*mod(floor(q.y*1.5),2.),q.y*1.5))-.5)*1.25);
   float s=mix(gap,cobble,under); c=cFoot*(.72+.36*s)*(.9+.2*h1(sr+id*7.)); c=mix(c,c*vec3(1.05,.9,.86)+.03,under*.6); h=.035*s; r=.52; ao=.7+.3*s;
   c=mix(c,vec3(.55,.38,.34),W_paleFeet*.6); float sl=W_scaly*ss(.35,.6,n3(vec3(q*1.3,id+uWs))); c=mix(c,vec3(.62,.55,.48)*(.75+.4*s),sl*.8); h+=sl*.05*n3(vec3(q*4.,2.)); r=mix(r,.85,sl);
   float ck=1.-ss(.0,.07,abs(n3(vec3(q*1.1,id*3.))-.5)); c=mix(c,vec3(.12,.04,.035),ck*W_cracks*.8); h-=.03*ck*W_cracks;
   float bf=W_bumble*step(0.,P.z*(h1(uWs)>.5?1.:-1.))*step(.5,B.x); c=mix(c,vec3(.60,.17,.15),bf*.6); r=mix(r,.35,bf*.5);
   float df=W_dirtyFeet*ss(.42,.62,fb(P*1.7+uWs)+.25*(1.-gap)+(B.x>.5?.12:0.)); c=mix(c,vec3(.13,.105,.08),df*.85); r=mix(r,.93,df); }
 } else if(g==16.){ c=cBill*(.85+.2*n3(vec3(b*5.,a*4.,2.))); c=mix(c,c*1.25+.03,ss(.7,1.,b)); float gape=B.x<.5?ss(.35,1.,-sin((a*.5+.5)*6.2832)):ss(.35,1.,sin((a*.5+.5)*6.2832)); c=mix(c,vec3(.45,.16,.14),gape*.8*(1.-ss(.75,.95,b))); r=.36; h=.004*n3(vec3(b*40.,a*3.,7.));
  c=mix(c,mix(vec3(.52,.42,.20),vec3(.30,.34,.20),ss(.4,.6,h1(uWs+4.))),W_beakStain*.75*ss(.3,.6,fb(vec3(b*4.,a*3.,uWs+8.))));
  float s=ss(.80,.9,n3(vec3(b*3.+a*22.,b*9.-a*9.,uWs)))*W_beakScratch; c=mix(c,vec3(.55,.5,.45),s*.7); h-=.01*s; r=mix(r,.6,W_beakScratch); c=mix(c,vec3(.36,.30,.22),W_crust*ss(.55,.7,fb(vec3(b*7.,a*5.,uWs)+3.))*(1.-ss(.6,.9,b))); h+=.03*W_crust*ss(.55,.7,fb(vec3(b*7.,a*5.,uWs)+3.));
  float chp=step(1.-.42*W_beakChip,n3(vec3(b*9.,2.,uWs)))*ss(.82,.98,abs(cos((a*.5+.5)*6.2832)))*step(.35,b); if(chp>.5) al=0.;
 } else if(g==17.){ float n=fb(vec3(a*5.,b*9.,id)); c=cCere*(.82+.3*n); c=mix(c,c*vec3(1.,.85,.8),.25); h=.025*n; r=.85; ao=.6+.4*ss(.1,.4,b); c=mix(c,vec3(.45,.40,.32),W_cere*ss(.45,.6,n)*.8); h+=W_cere*.05*step(.55,n); 
 } else if(g==18.){ float ang=a*6.2832; float ps=.40; c=mix(vec3(.004),cIris,ss(ps,ps+.03,b)); float ray=n3(vec3(cos(ang)*9.,sin(ang)*9.,b*3.)); c*=mix(1.,.72+.5*ray,ss(ps,ps+.05,b)); c=mix(c,cIris*vec3(1.4,1.5,1.2),(1.-ss(.0,.10,abs(b-ps-.13)))*.4*ss(ps,ps+.04,b)); c=mix(c,vec3(.02,.012,.01),ss(.78,.92,b)); r=.04;
  c=mix(c,vec3(lum(c)*.8),W_dullEye*.65); r=mix(r,.25,W_dullEye*.4); float cl=W_cloudy*step(0.,P.z*side(9.)); c=mix(c,vec3(.52,.58,.62)*(.8+.3*n3(P*9.)),cl*.85); r=mix(r,.22,cl);
 } else if(g==19.){ float n=fb(P*9.); c=B.x>.5?mix(cHead,vec3(.45,.42,.4),.45):mix(cCere*.85,vec3(.38,.25,.24),.30); c*=.75+.4*n; h=.012*n; r=.65; c=mix(c,vec3(.58,.10,.08),W_redEye*.7*(.5+n)); float wt=W_warts*spots(P,.22,.075,.55,uWs); c=mix(c,vec3(.50,.27,.2),wt); h+=.09*wt;
 } else if(g==20.){ c=vec3(.55,.20,.20); r=.25; }
 else if(g==24.){ c=cRing; r=.32; c=mix(c,c*.35,step(.45,fract(a*7.))*step(.3,fract(a*3.1))*step(abs(fract(b*2.)-.5),.12)); float ru=W_ringRust*ss(.4,.6,fb(P*6.+uWs)); c=mix(c,vec3(.30,.13,.05),ru*.9); r=mix(r,.9,ru); }
 else if(g==26.){ c=cCap*(.8+.35*b); r=.8; }
 else if(g==25.){ c=mix(vec3(.62,.56,.44),vec3(.2,.17,.13),.4*n3(P*8.)); h=.02*sin(a*400.+b*12.); r=.95; }
 // ---- dirt that lands on anything feathered, placed by position on the bird
 if(feather>.5){
  float up=big_top(P,g,th),low=1.-up; vec3 q=P+uWs*3.;
  float F=fb(q*.55),gr=W_grime*(.25+.75*ss(.35,.7,F+.25*low)); c=mix(c,c*vec3(.60,.55,.49),gr*.85); ir*=1.-gr*.5;
  float so=W_soot*ss(.30,.7,fb(q*.8+9.)+.2*up); c=mix(c,vec3(.035,.033,.034),so*.55); r=mix(r,.92,so*.6);
  float du=W_dust*up*ss(.25,.65,fb(q*1.3+4.)); c=mix(c,vec3(.44,.38,.30),du*.42); r=mix(r,.95,du);
  float mu=W_mud*spots(q,1.5,.42,.5,1.)*low+W_mud*.8*ss(.55,.75,fb(q*.9+2.)+.2*low)*(1.-ss(7.,11.,P.y)); mu=clamp(mu,0.,1.); c=mix(c,vec3(.115,.078,.05)*(.8+.5*n3(P*5.)),mu*.92); r=mix(r,.96,mu); h+=.05*mu; ir*=1.-mu;
  float we=W_wet*ss(.48,.62,fb(q*.4+13.)); c*=1.-.42*we; r=mix(r,.24,we*.8);
  float oi=W_oil*(1.-ss(.6,1.,length((P-vec3(2.,9.5,3.4*side(2.)))/vec3(4.2,2.6,2.6))+.6*(fb(q*.8)-.5))); c=mix(c,vec3(.014,.012,.011),oi*.94); r=mix(r,.13,oi); h*=1.-.6*oi; ir*=1.-oi;
  float po=W_poop*max(spots(q,4.2,.85,.6,4.),max(spots(q*vec3(1.,.38,1.)+2.,3.2,.34,.5,6.),0.))*up; float pc=ss(.3,.5,po); c=mix(c,mix(vec3(.72,.72,.68),vec3(.10,.11,.07),ss(.62,.72,n3(P*1.9+3.))),pc); h+=.06*pc; r=mix(r,.6,pc); ir*=1.-pc;
  float bu=W_burek*(spots(q,4.2,1.1,.32,8.)); c=mix(c,c*vec3(.72,.60,.36),bu*.85); r=mix(r,.20,bu*.8);
  float aj=W_ajvar*(1.-ss(.6,1.,length((P-vec3(7.6,15.+3.*h1(uWs),1.4*side(3.)))/vec3(1.7,1.4,1.4))+.8*(n3(q*1.5)-.5))); c=mix(c,vec3(.44,.055,.012)*(.75+.5*n3(P*4.)),aj*.92); r=mix(r,.28,aj); h+=.05*aj; ir*=1.-aj;
  float co=W_coffee*spots(q+20.,3.4,.75,.26,12.); float cr=co*(1.-.5*ss(.9,1.,co)); c=mix(c,c*vec3(.42,.27,.16),cr*.9);
  float pa=W_paint*spots(q+40.,3.0,.36,.34,15.)*mix(.4,1.,up); vec3 pcx=h1(uWs*2.)>.6?vec3(.62,.50,.10):h1(uWs*2.)>.3?vec3(.55,.20,.16):vec3(.16,.34,.42); c=mix(c,pcx,pa); r=mix(r,.42,pa); h+=.05*pa; ir*=1.-pa;
  float rs=W_rust*low*ss(.5,.66,fb(q*vec3(2.4,.5,2.4)+30.)); c=mix(c,vec3(.30,.115,.035),rs*.38);
  float gu=W_gum*(1.-ss(.42,.55,length(P-vec3(-1.5,14.2,3.6*side(7.)))+.25*(n3(P*4.)-.5))); c=mix(c,vec3(.68,.33,.42),gu); h+=.12*gu; r=mix(r,.35,gu);
  float bd=length(P-vec3(-5.,12.2,3.1*side(8.))),bn2=W_burn*(1.-ss(.45,.8,bd+.2*(n3(P*5.)-.5))); c=mix(c,vec3(.008),bn2); r=mix(r,1.,bn2); if(g>1.5) cut=max(cut,step(.75,W_burn)*(1.-step(.24,bd)));
  float mo=W_mould*low*ss(.45,.65,fb(q*1.1+50.)); c=mix(c,vec3(.10,.15,.055),mo*.32);
  float te=W_tears*step(.5,1.-step(.5,g))*(1.-ss(.0,.20,abs(P.x-8.9+.12*sin(P.y*6.))))*ss(22.6,23.2,P.y)*(1.-ss(24.4,24.7,P.y)); c*=1.-.6*te; r=mix(r,.2,te);
 }
 if(cut>.5) al=0.;
 o0=vec4(sqrt(clamp(c,0.,1.)),al); o1=vec4(h,clamp(r,.03,1.),clamp(ir,0.,1.),clamp(ao,.2,1.)); }`;
const QUAD = `in vec3 position; void main(){ gl_Position=vec4(position.xy,0.,1.); }`;
// second pass: height -> normal, and colour bled past the seams so mipmaps stay clean
const POST = `precision highp float; uniform sampler2D tA,tB; uniform float uCm,uRes; uniform int uMode; out vec4 o;
vec4 A(ivec2 p){return texelFetch(tA,p,0);} vec4 B(ivec2 p){return texelFetch(tB,p,0);}
void main(){ ivec2 p=ivec2(gl_FragCoord.xy); vec4 d=B(p); ivec2 s=p; if(d.a<.1){ float best=1e9; for(int y=-3;y<=3;y++)for(int x=-3;x<=3;x++){ ivec2 q=p+ivec2(x,y); if(q.x<0||q.y<0||q.x>=int(uRes)||q.y>=int(uRes))continue; float l=float(x*x+y*y); if(l<best&&B(q).a>.1){best=l;s=q;} } d=B(s); }
 if(uMode==0){ vec4 c=A(s); o=vec4(c.rgb*c.rgb,d.a<.1?0.:c.a); }
 else if(uMode==1){ float k=uRes/uCm; vec4 l=B(s-ivec2(1,0)),r=B(s+ivec2(1,0)),b=B(s-ivec2(0,1)),t=B(s+ivec2(0,1)); float dx=(r.a>.1&&l.a>.1)?(r.r-l.r)*.5*k:0.,dy=(t.a>.1&&b.a>.1)?(t.r-b.r)*.5*k:0.; vec3 n=normalize(vec3(-clamp(vec2(dx,dy),-1.4,1.4),1.)); o=vec4(n*.5+.5,1.); }
 else o=vec4(d.a<.1?1.:d.a,d.g,d.b,1.); }`;
function noise() { const d = new Uint8Array(32 ** 3); let a = 7; for (let i = 0; i < d.length; i++) { a = (Math.imul(a, 1664525) + 1013904223) >>> 0; d[i] = a >>> 24; }
  const t = new THREE.Data3DTexture(d, 32, 32, 32); t.format = THREE.RedFormat; t.wrapS = t.wrapT = t.wrapR = THREE.RepeatWrapping; t.minFilter = t.magFilter = THREE.LinearFilter; t.unpackAlignment = 1; t.needsUpdate = true; return t; }
class Painter {
  constructor(renderer, size) {
    const T = THREE; this.r = renderer; this.size = size; this.cam = new T.Camera(); this.scene = new T.Scene();
    this.raw = new T.WebGLRenderTarget(size, size, { count: 2, minFilter: T.NearestFilter, magFilter: T.NearestFilter, depthBuffer: false });
    this.raw.textures[1].type = T.HalfFloatType;
    const out = srgb => { const t = new T.WebGLRenderTarget(size, size, { depthBuffer: false, generateMipmaps: true, minFilter: T.LinearMipmapLinearFilter, magFilter: T.LinearFilter, colorSpace: srgb ? T.SRGBColorSpace : T.NoColorSpace }); t.texture.anisotropy = 8; return t; };
    this.out = [out(true), out(false), out(false)]; [this.map, this.normal, this.packed] = this.out.map(o => o.texture);
    this.u = { uW: { value: new Float32Array(FX.length) }, uCols: { value: new Float32Array(128) }, uN: { value: noise() }, uSeed: { value: 0 }, uWs: { value: 0 } };
    for (const k of ['Head', 'Neck', 'Breast', 'Belly', 'Back', 'Wing', 'Bar', 'Flight', 'Tail', 'Band', 'Rump', 'Iris', 'Bill', 'Cere', 'Foot', 'Claw', 'Ring', 'Cap']) this.u['c' + k] = { value: new T.Color() };
    for (const k of ['Pattern', 'BarFade', 'Grizzle', 'Pied', 'PiedSeed', 'WhiteFl', 'WhiteHead', 'WhiteTail', 'WhiteWing', 'WhiteBelly', 'CapOn', 'Collar', 'Patch', 'Stripes', 'Lace', 'Ir', 'Hue', 'Contrast', 'Bib', 'Barred', 'Face']) this.u['u' + k] = { value: 0 };
    const raw = (v, f, u) => new T.RawShaderMaterial({ glslVersion: T.GLSL3, vertexShader: v, fragmentShader: f, uniforms: u, depthTest: false, depthWrite: false, side: T.DoubleSide, blending: T.NoBlending });
    this.mat = raw('precision highp float;' + VERT, FRAG, this.u); this.mesh = new T.Mesh(new T.BufferGeometry(), this.mat); this.mesh.frustumCulled = false; this.scene.add(this.mesh);
    this.pu = { tA: { value: this.raw.textures[0] }, tB: { value: this.raw.textures[1] }, uCm: { value: 1 }, uRes: { value: size }, uMode: { value: 0 } };
    this.post = new T.Scene(); const q = new T.Mesh(new T.PlaneGeometry(2, 2), raw('precision highp float;' + QUAD, POST, this.pu)); q.frustumCulled = false; this.post.add(q);
  }
  set(look, info) { const u = this.u, p = look.pal; for (const k in p) if (k !== 'ir') u['c' + k[0].toUpperCase() + k.slice(1)].value.set(p[k]);
    for (const k of ['iris', 'bill', 'cere', 'foot', 'claw', 'ring']) u['c' + k[0].toUpperCase() + k.slice(1)].value.set(look[k]); u.cCap.value.set(look.capColor);
    const m = { Pattern: 'pattern', BarFade: 'barFade', Grizzle: 'grizzle', Pied: 'pied', PiedSeed: 'piedSeed', WhiteFl: 'whiteFlights', WhiteHead: 'whiteHead', WhiteTail: 'whiteTail', WhiteWing: 'whiteWing', WhiteBelly: 'whiteBelly', CapOn: 'cap', Collar: 'collar', Patch: 'patch', Stripes: 'stripes', Lace: 'lace', Ir: 'ir', Hue: 'irHue', Contrast: 'contrast', Bib: 'bib', Barred: 'barred', Face: 'face' };
    for (const k in m) u['u' + k].value = +look[m[k]] || 0; u.uSeed.value = look.seed; u.uCols.value.set(info.cols); this.pu.uCm.value = info.atlasCm; const g = this.mesh.geometry = new THREE.BufferGeometry(); for (const k of ['position', 'uv', 'aA', 'aB']) g.setAttribute(k, info.geometry.attributes[k]); g.setIndex(info.geometry.index); }
  paint(levels, wseed) { this.u.uW.value.set(levels); this.u.uWs.value = wseed; const r = this.r, old = r.getRenderTarget(), ac = r.autoClear, cc = r.getClearColor(new THREE.Color()), ca = r.getClearAlpha();
    r.autoClear = true; r.setClearColor(0, 0); r.setRenderTarget(this.raw); r.render(this.scene, this.cam);
    this.out.forEach((o, i) => { this.pu.uMode.value = i; r.setRenderTarget(o); r.render(this.post, this.cam); }); r.setRenderTarget(old); r.autoClear = ac; r.setClearColor(cc, ca); }
  // Reads one map back as a canvas (used by the GLB export). pick maps RGBA bytes in place.
  canvas(i, pick) { const n = this.size, buf = new Uint8Array(n * n * 4); this.r.readRenderTargetPixels(this.out[i], 0, 0, n, n, buf); const c = document.createElement('canvas'); c.width = c.height = n; const x = c.getContext('2d'), im = x.createImageData(n, n);
    for (let k = 0; k < buf.length; k += 4) { if (pick) pick(buf, k); else if (i) buf[k + 3] = 255; } im.data.set(buf); x.putImageData(im, 0, 0); return c; }
}
window.PigeonPaint = { Painter };
})();
