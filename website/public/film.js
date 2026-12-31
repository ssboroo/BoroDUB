// Film coordinates are measured in frames. Each knot defines the two edges
// in the 1672 x 941 composition and the perspective distance from the lens.
const $ = s => document.querySelector(s);
const pages = ['editor','transcript','batch','multilang','empty'];
const art = $('.art canvas'), slider = $('.levels input'), play = $('.play');
const reduced = matchMedia('(prefers-reduced-motion: reduce)');
let running = !reduced.matches, visible = false, frame = 0, draw, last = 0, timer;
const path = [
 [310,699,268,738,4],[465,590,362,732,2.6],[567,453,480,706,1.9],
 [735,336,686,668,1.1],[1020,227,1030,602,.91],
 [1340,216,1412,543,1],[1521,211,1595,448,1.45],
 [1630,172,1653,340,2],[1585,127,1605,262,2.6],
 [1342,97,1345,203,3.4],[1141,57,1148,161,4],
 [1230,27,1240,95,5],[1440,-22,1450,45,6],[1410,-100,1440,-36,7]
];
function spline(i){
 const k=Math.floor(i), t=i-k;
 const at=n=>path[Math.min(path.length-1,Math.max(0,k+n))];
 return at(0).map((b,j)=>{
  const a=at(-1)[j], c=at(1)[j], d=at(2)[j];
  return b+.5*t*(c-a+t*(2*a-5*b+4*c-d+t*(3*(b-c)+d-a)));
 });
}
async function renderer(){
 const gl=art.getContext('webgl2',{antialias:true,alpha:false});
 if(!gl) throw Error('WebGL2 unavailable');
 function shader(kind,source){
  const id=gl.createShader(kind);
  gl.shaderSource(id,'#version 300 es\nprecision highp float;\n'+source);
  gl.compileShader(id);
  if(!gl.getShaderParameter(id,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(id));
  return id;
 }
 const program=gl.createProgram();
 gl.attachShader(program,shader(gl.VERTEX_SHADER,`
 layout(location=0) in vec3 pos;
 layout(location=1) in vec2 uv;
 uniform float time;
 uniform highp int mode;
 out vec2 v;
 out float depth;
 out float height;
 void main(){
  v=uv; vec3 p=pos;
  height=0.;
  if(mode==1){
   float sway=sin(time*6.2831853+uv.x*3.);
   p.y+=sway*7.;p.x+=sway*4.;
  }else if(mode>=2){
   float x=uv.x, a=uv.y;
   float f=x*55.+time*25.132741;
   float pulse=pow(.5+.5*cos(f+.32*sin(f*.5)),3.);
   float h=(8.+(48.+33.*cos(f*.5+1.2))*pulse+11.*pow(.5+.5*sin(f*2.),4.))*smoothstep(0.,.19,x);
   float taper=1.-.52*x;
   height=h;
   p.x=330.+1320.*x+cos(a)*h*.075;
   p.y=730.-60.*x-255.*pow(x,5.)+sin(a)*h*taper*1.43;
   p.z=.62+.12*x-cos(a)*h*.001;
   if(mode==3){p.y=750.-60.*x-244.*pow(x,5.)+sin(a)*h*.50;p.x+=46.;p.z=12.;}
  }
  depth=p.z;
  gl_Position=vec4((p.x/836.-1.)*p.z,(1.-p.y/470.5)*p.z,p.z-.4,p.z);
 }`));
 gl.attachShader(program,shader(gl.FRAGMENT_SHADER,`
 in vec2 v;
 in float depth;
 in float height;
 uniform float time;
 uniform highp int mode;
 uniform highp sampler2DArray screens;
 out vec4 color;
 void main(){
  vec3 c;
  if(mode==0){
   vec2 s=v;
   float floorShadow=exp(-pow(abs((s.y-.795+.065*s.x+.28*pow(s.x,8.))*13.),2.))*smoothstep(.08,.41,s.x);
   c=vec3(.984,.966,.944)-vec3(.20,.19,.125)*floorShadow;
   c+=vec3(.045,.042,.038)*sin(3.14*s.x)*sin(4.*s.y);
   c-=.035*length(s-.5);
  }else if(mode==1){
   float x=v.x+time;
   vec2 q=vec2(fract(x),v.y);
   float edge=min(q.y,1.-q.y);
   if(abs(edge-.063)<.030 && abs(fract(x*16.)-.5)<.235)discard;
   float shine=pow(max(0.,cos(v.x*10.-time*6.283)),20.);
   c=vec3(.103,.075,.065)+.047*sin(v.x*6.)+vec3(.41,.24,.09)*shine;
   if(edge<.009)c+=vec3(.63,.47,.27);
   if(edge>.115 && abs(q.x-.5)<.484){
    vec2 st=(q-vec2(.016,.115))/vec2(.968,.77);
    c=texture(screens,vec3(st,mod(floor(x),5.))).rgb;
    c=mix(c,vec3(.97,.83,.66),.045+.12*shine);
   }
   c=mix(c,vec3(.978,.951,.923),smoothstep(2.,7.,depth)*.72);
  }else{
   float n=cos(v.y),y=sin(v.y);
   float rim=pow(1.-abs(n),.45);
   float stripe=pow(.5+.5*sin(17.*y+height*.082+sin(v.x*60.)),6.);
   c=mix(vec3(.005,.035,.61),vec3(.018,.42,1.),rim);
   c+=vec3(.10,.56,.72)*stripe;
   float slope=abs(dFdx(height));
   float glint=pow(.5+.5*cos(7.*slope+2.*y),9.);
   c+=vec3(.56,.65,.72)*glint*min(1.,slope);
   c*=.76+.25*abs(sin(slope*3.));
   c+=vec3(.3,.53,.65)*pow(max(0.,sin(height*.24+3.*y)),10.);
   c+=vec3(.85,.92,1.)*(pow(max(0.,-y),15.)+pow(max(0.,y),20.)+.72*pow(max(0.,cos(9.*y+height*.03)),30.));
   if(mode==3)c=mix(c,vec3(.93,.91,.93),.76);
  }
  color=vec4(c,1.);
 }`));
 gl.linkProgram(program);
 if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(program));
 gl.useProgram(program);
 const images=await Promise.all(pages.map(async name=>{
  const img=new Image();img.src=name+'-preview.webp';await img.decode();return img;
 }));
 gl.bindTexture(gl.TEXTURE_2D_ARRAY,gl.createTexture());
 gl.texStorage3D(gl.TEXTURE_2D_ARRAY,11,gl.RGBA8,1440,860,pages.length);
 images.forEach((img,i)=>gl.texSubImage3D(gl.TEXTURE_2D_ARRAY,0,0,0,i,1440,860,1,gl.RGBA,gl.UNSIGNED_BYTE,img));
 gl.generateMipmap(gl.TEXTURE_2D_ARRAY);
 for(const axis of [gl.TEXTURE_WRAP_S,gl.TEXTURE_WRAP_T])gl.texParameteri(gl.TEXTURE_2D_ARRAY,axis,gl.CLAMP_TO_EDGE);
 gl.enable(gl.DEPTH_TEST);
 const mode=gl.getUniformLocation(program,'mode'),time=gl.getUniformLocation(program,'time');
 function mesh(cols,rows,vertex){
  const verts=[],indices=[],vao=gl.createVertexArray();
  for(let i=0;i<=cols;i++)for(let j=0;j<=rows;j++){
   verts.push(...vertex(i/cols,j/rows));
   if(i<cols&&j<rows){
    const a=i*(rows+1)+j,b=a+rows+1;
    indices.push(a,a+1,b,b,a+1,b+1);
   }
  }
  gl.bindVertexArray(vao);
  gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer());
  gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(verts),gl.STATIC_DRAW);
  for(let i=0;i<2;i++){gl.enableVertexAttribArray(i);gl.vertexAttribPointer(i,3-i,gl.FLOAT,false,20,i*12)}
  gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,gl.createBuffer());
  gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,new Uint16Array(indices),gl.STATIC_DRAW);
  return m=>{gl.uniform1i(mode,m);gl.bindVertexArray(vao);gl.drawElements(gl.TRIANGLES,indices.length,gl.UNSIGNED_SHORT,0)};
 }
 const floor=mesh(1,1,(x,y)=>[1672*x,941*y,16,x,y]);
 const roll=mesh(390,1,(u,v)=>{
  const i=u*(path.length-1),[x,y,b,c,z]=spline(i);
  return [v?b:x,v?c:y,z,(i-3)*.5,v];
 });
 const wave=mesh(460,30,(x,y)=>[0,0,0,x,y*2*Math.PI]);
 return ()=>{
  const w=Math.min(2100,Math.round(art.clientWidth*Math.min(devicePixelRatio,1.5)));
  if(w!==art.width){art.width=w;art.height=Math.round(w*941/1672)}
  gl.viewport(0,0,art.width,art.height);
  gl.clear(gl.DEPTH_BUFFER_BIT);
  gl.uniform1f(time,frame);
  floor(0);wave(3);roll(1);wave(2);
 };
}
function levels(){
 const el=$('.levels canvas'), ctx=el.getContext('2d');
 el.width=1500;el.height=120;
 for(let row=0;row<2;row++){
  ctx.fillStyle=row?'#003fec':'#00bace';
  for(let x=0;x<1500;x+=6){
   const a=x*.043+row*6;
   const h=3+18*Math.abs(Math.sin(a*.27)*Math.sin(a*.071)*Math.cos(9*a));
   ctx.fillRect(x,30+row*60-h,5,2*h);
  }
 }
}
function update(){
 slider.value=Math.round((frame+.5)%5*1000);
 draw?.();
}
function tick(now){
 if(now-last>=32){
  frame=(frame+Math.min(80,now-last)/12500)%5;
  last=now;update();
 }
 timer=requestAnimationFrame(tick);
}
function sync(){
 cancelAnimationFrame(timer);
 play.classList.toggle('paused',!running);play.textContent=running?'Ⅱ':'';
 play.setAttribute('aria-label',running?'Хөдөлгөөн зогсоох':'Хөдөлгөөн эхлүүлэх');
 if(visible && running && draw && !document.hidden && !$('dialog').open){
  last=performance.now();timer=requestAnimationFrame(tick);
 }
}
play.onclick=()=>{running=!running;sync()};
slider.oninput=()=>{running=false;frame=(slider.value/1000+4.5)%5;sync();draw?.()};
// Invert the front curve at the pointer so a passing cut selects the right shot.
$('.frame').onclick=e=>{
 let offset=.5;
 if(e.detail && draw){
  const rect=art.getBoundingClientRect();
  const x=(e.clientX-rect.left)*1672/rect.width;
  const y=(e.clientY-rect.top)*941/rect.height;
  let lo=3,hi=5;
  for(let step=0;step<12;step++){
   const mid=(lo+hi)/2;
   const [a,b,c,d]=spline(mid);
   const sway=Math.sin(frame*2*Math.PI+(mid-3)*1.5);
   if(a+(c-a)*(y-b-sway*7)/(d-b)+sway*4<x)lo=mid;
   else hi=mid;
  }
  offset=(lo-3)/2;
 }
 const page=pages[Math.floor(frame+offset)%5];
 $('[data-page="'+page+'"]').click();
 $('.monitor').click();sync();
};
$('dialog').addEventListener('close',sync);
new IntersectionObserver(([entry])=>{visible=entry.isIntersecting;sync()}).observe(art);
document.addEventListener('visibilitychange',sync);
reduced.onchange=()=>{running=!reduced.matches;sync()};
window.addEventListener('resize',()=>draw?.());
function fallback(){
 cancelAnimationFrame(timer);draw=null;art.hidden=true;frame=0;
 $('.tracks').hidden=true;
}
art.addEventListener('webglcontextlost',fallback);
levels();
renderer().then(render=>{draw=render;update();art.style.visibility='visible';sync()}).catch(e=>{console.warn(e);fallback()});

// The language switch covers the introduction. The product and its guide are Mongolian.
const labels=['nav a:nth-child(1)','nav a:nth-child(2)','nav a:nth-child(3)','h1','.actions .cta span','.demo span','.tracks span:first-child','.tracks span:last-child'].map($);
const mn=labels.map(n=>n.innerHTML);
const en=['Features','Guide (MN)','Help (MN)','Dub your film<br>in Mongolian.','Download','View demo','Speaker 1','Speaker 2'];
document.querySelectorAll('.lang button').forEach(b=>b.onclick=()=>{
 labels.forEach((node,i)=>{node.innerHTML=(b.lang==='en'?en:mn)[i];node.lang=b.lang});
 document.querySelectorAll('.lang button').forEach(el=>el.setAttribute('aria-pressed',String(el===b)));
});
