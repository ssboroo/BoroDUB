// Desktop-only 3D voice illustration; no audio recording or microphone.
const visual=document.querySelector('#voice-visual');
const art=visual?.parentElement;
const reduced=matchMedia('(prefers-reduced-motion: reduce)');
const desktop=matchMedia('(min-width: 751px)');
if(visual && desktop.matches && !reduced.matches && !navigator.connection?.saveData){
  init().catch(()=>{}); // CSS illustration remains visible if WebGL/CDN is unavailable.
}
async function init(){
 const THREE=await import('https://cdn.jsdelivr.net/npm/three@0.180.0/build/three.module.js');
 const renderer=new THREE.WebGLRenderer({canvas:visual,alpha:true,antialias:true,powerPreference:'low-power'});
 renderer.setPixelRatio(Math.min(devicePixelRatio,1.5));
 renderer.setClearColor(0x000000,0);
 const scene=new THREE.Scene();
 const camera=new THREE.PerspectiveCamera(35,1,.1,60);camera.position.set(0,3.7,15);camera.lookAt(0,0,0);
 const group=new THREE.Group();group.rotation.set(-.12,-.34,-.07);scene.add(group);
 scene.add(new THREE.AmbientLight(0xe6f0ff,2.3));
 const key=new THREE.DirectionalLight(0xffffff,3.2);key.position.set(-3,6,8);scene.add(key);
 const rim=new THREE.DirectionalLight(0x498cff,3);rim.position.set(5,-2,-3);scene.add(rim);
 const geometry=new THREE.CapsuleGeometry(.105,.8,5,12);
 const bars=[];
 for(let i=0;i<33;i++){
  const material=new THREE.MeshStandardMaterial({color:new THREE.Color().setHSL(.60+i*.0018,.82,.55),metalness:.38,roughness:.22});
  const mesh=new THREE.Mesh(geometry,material);mesh.position.x=(i-16)*.245;group.add(mesh);bars.push(mesh);
 }
 for(let i=0;i<2;i++){
  const ring=new THREE.Mesh(new THREE.TorusGeometry(3.4+i*.34,.012,5,100),new THREE.MeshBasicMaterial({color:0x83a9ed,opacity:.3,transparent:true}));
  ring.rotation.set(1.06,.14,.11);ring.position.z=-.6+i*.3;group.add(ring);
 }
 function resize(){const w=art.clientWidth,h=art.clientHeight;if(!w||!h)return;renderer.setSize(w,h,false);camera.aspect=w/h;camera.updateProjectionMatrix()}
 new ResizeObserver(resize).observe(art);resize();
 let visible=true,last=0,frame=0;
 new IntersectionObserver(([entry])=>{visible=entry.isIntersecting;if(visible&&!frame)frame=requestAnimationFrame(render)}).observe(art);
 function render(t){
  frame=0;if(!visible||document.hidden||reduced.matches||!desktop.matches){art.classList.remove('ready');return}
  if(t-last>=32){
   last=t;bars.forEach((bar,i)=>{const envelope=.25+.75*Math.sin(Math.PI*(i+1)/34);bar.scale.y=.18+envelope*(.4+1.8*Math.abs(Math.sin(i*.64+t*.0018)));});
   group.rotation.y=-.32+Math.sin(t*.00055)*.12;renderer.render(scene,camera);art.classList.add('ready');
  }
  frame=requestAnimationFrame(render);
 }
 document.addEventListener('visibilitychange',()=>{if(!document.hidden&&visible&&!frame)frame=requestAnimationFrame(render)});
 for(const query of [desktop,reduced])query.addEventListener('change',()=>{if(visible&&!frame)frame=requestAnimationFrame(render)});
 frame=requestAnimationFrame(render);
 // GSAP enhances entrance without hiding meaningful text when dependencies fail.
 const script=document.createElement('script');script.src='https://cdn.jsdelivr.net/npm/gsap@3.13.0/dist/gsap.min.js';script.async=true;
 script.onload=()=>{if(window.gsap&&!reduced.matches){window.gsap.fromTo('.hero-copy, .hero-intro>.offer',{y:15},{y:0,duration:.8,stagger:.09,ease:'power3.out',clearProps:'transform'});}};document.head.append(script);
}
