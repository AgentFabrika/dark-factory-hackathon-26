// Orthographic camera. Only the five stations and paths belong to this run.
// The x,y drawings are in the floor's original projection. Undo that projection
// before applying yaw and elevation. Captions stay in the screen plane.
const camera={x:515,y:261,zoom:1,yaw:0,tilt:.48};
const home={...camera};
const motionOK=()=>!matchMedia('(prefers-reduced-motion: reduce)').matches;
const vertical=()=>Math.sqrt((1-camera.tilt**2)/(1-.48**2));
function plane(x,y,z=0){
  const a=camera.yaw*Math.PI/180,c=Math.cos(a),s=Math.sin(a);
  return [x*c-y*s,(x*s+y*c)*camera.tilt-z*vertical()];
}
function ground([x,y]){
  const p=plane(x-515,(y-281)/.48);
  return [515+p[0],281+p[1]];
}
function cameraMatrix(){
  const [a,b]=plane(1,0),[c,d]=plane(0,1/.48),[e,f]=ground([0,0]);
  return `matrix(${a} ${b} ${c} ${d} ${e} ${f})`;
}
function cameraBounds(){
  const c=camera;
  c.zoom=clamp(c.zoom,.75,3.75);
  c.x=clamp(c.x,55,975);c.y=clamp(c.y,40,480);
  c.yaw=clamp(c.yaw,-20,20);c.tilt=clamp(c.tilt,.405,.585);
}
function cameraState(){
  const c=camera;
  if(Object.keys(home).every(k=>Math.abs(home[k]-c[k])<.0001))return {};
  return {q:[Math.round(c.x),Math.round(c.y),Math.round(c.zoom*100),Math.round(c.yaw*10),Math.round(c.tilt*1000)].join(',')};
}
function loadCamera(value){
  Object.assign(camera,home);
  if(!value||!/^-?\d{1,5}(,-?\d{1,5}){4}$/.test(value))return;
  const [x,y,z,a,t]=value.split(',').map(Number);
  Object.assign(camera,{x,y,zoom:z/100,yaw:a/10,tilt:t/1000});cameraBounds();
}
function cameraBox(){
  const {x,y,zoom,tilt}=camera;
  const height=(550+Math.max(0,tilt-.48)*650+(exploded?56:0))/zoom,width=1046/zoom;
  return [x-width/2,y-height/2-(exploded?15:0),width,height].join(' ');
}
const cameraKey=()=>camera.yaw+'-'+camera.tilt;
function cameraTools(){
  return `<div class="camera" role="group" aria-label="Camera" data-pin="camera">
    <button data-cam="left" aria-label="Turn left" title="Orbit left · Shift-drag or right-drag to orbit and tilt">↶</button>
    <button data-cam="right" aria-label="Turn right" title="Orbit right · Shift-drag or right-drag to orbit and tilt">↷</button>
    <button data-cam="out" aria-label="Zoom out" title="Zoom out">−</button>
    <button data-cam="home" title="Reset camera · drag to pan, scroll or pinch to zoom" aria-label="Reset camera" id="cameraHome"></button>
    <button data-cam="in" aria-label="Zoom in" title="Zoom in">+</button>
  </div>`;
}
function paintCamera(){
  const svg=$('factory');if(!svg)return;
  if(svg.dataset.angle!==cameraKey()){
    svg.outerHTML=drawFloor();showTraffic(log[idx],true);paintParcel();moveTraffic();
  }
  $('factory').setAttribute('viewBox',cameraBox());
  $('factory').classList.toggle('near',camera.zoom>=1.45);
  if(!run)moveTraffic();
  const button=$('cameraHome');button.textContent=Math.round(camera.zoom*100)+'%';
  hooks.render?.();
}
function zoomAt(ratio,x,y){
  const svg=$('factory'),m=svg.getScreenCTM();if(!m)return;
  const c=camera,z=c.zoom;c.zoom=clamp(z*ratio,.75,3.75);
  if(x!==undefined){
    const pt=new DOMPoint(x,y).matrixTransform(m.inverse());
    c.x+=(pt.x-c.x)*(1-z/c.zoom);c.y+=(pt.y-c.y)*(1-z/c.zoom);
  }
  cameraBounds();
}
function bindCamera(){
  const art=$('art'),points=new Map();
  let drag=null,dirty=0,suppress=false,timer=0,tween=0;
  const queue=()=>{if(!dirty)dirty=requestAnimationFrame(()=>{dirty=0;paintCamera()})};
  function finish(){clearTimeout(timer);timer=setTimeout(keep,100)}
  function easeTo(next){
    cancelAnimationFrame(tween);
    const from={...camera},start=performance.now();
    function frame(now){
      const t=motionOK()?1-Math.pow(1-clamp((now-start)/245,0,1),3):1;
      for(const k in next)camera[k]=from[k]+(next[k]-from[k])*t;
      cameraBounds();paintCamera();
      if(t<1)tween=requestAnimationFrame(frame);else keep();
    }
    tween=requestAnimationFrame(frame);
  }
  art.addEventListener('click',ev=>{
    if(suppress&&ev.target.closest('.drawing')){suppress=false;ev.stopImmediatePropagation();ev.preventDefault();return}
    const cmd=ev.target.closest('[data-cam]')?.dataset.cam;
    if(!cmd)return;
    if(cmd==='home')easeTo(home);
    else if(cmd==='in'||cmd==='out')easeTo({zoom:camera.zoom*(cmd==='in'?1.35:1/1.35)});
    else easeTo({yaw:camera.yaw+(cmd==='left'?-10:10)});
  },true);
  const onMap=e=>e.target.closest('#factory')&&!document.body.classList.contains('placing');
  art.addEventListener('wheel',e=>{
    if(!onMap(e)||e.ctrlKey&&e.deltaMode!==0)return;
    e.preventDefault();cancelAnimationFrame(tween);
    zoomAt(Math.exp(-clamp(e.deltaY*(e.deltaMode===1?16:1),-150,150)*.002),e.clientX,e.clientY);
    queue();finish();
  },{passive:false});
  art.addEventListener('contextmenu',e=>{if(onMap(e))e.preventDefault()});
  function geometry(){
    const [a,b]=Array.from(points.values());
    return b?{x:(a.x+b.x)/2,y:(a.y+b.y)/2,d:Math.hypot(b.x-a.x,b.y-a.y)}:{...a,d:0};
  }
  art.addEventListener('pointerdown',e=>{
    if(!onMap(e)||points.size>=2)return;
    cancelAnimationFrame(tween);
    points.set(e.pointerId,{x:e.clientX,y:e.clientY});
    suppress=false;
    drag={...geometry(),rotate:e.shiftKey||e.button===2,layer:e.target.closest('.drawing')};
  });
  art.addEventListener('pointermove',e=>{
    if(!drag||!points.has(e.pointerId))return;
    points.set(e.pointerId,{x:e.clientX,y:e.clientY});
    const g=geometry(),dx=g.x-drag.x,dy=g.y-drag.y;
    if(!suppress&&Math.hypot(dx,dy)<4&&Math.abs(drag.d-g.d)<4)return;
    suppress=true;
    const layer=drag.layer;
    if(e.buttons&&!layer.hasPointerCapture(e.pointerId))layer.setPointerCapture(e.pointerId);
    layer.classList.add('dragging');
    if(drag.rotate&&!g.d){
      camera.yaw+=dx*.135;camera.tilt-=dy*.001;
    }else{
      const scale=$('factory').getScreenCTM().a;
      if(g.d&&drag.d)zoomAt(g.d/drag.d,g.x,g.y);
      camera.x-=dx/scale;camera.y-=dy/scale;
    }
    Object.assign(drag,g);cameraBounds();queue();
  });
  function end(e){
    if(!drag||!points.delete(e.pointerId))return;
    if(points.size){Object.assign(drag,geometry());return}
    drag.layer.classList.remove('dragging');drag=null;finish();
  }
  for(const event of ['pointerup','pointercancel'])window.addEventListener(event,end);
  art.addEventListener('lostpointercapture',e=>{if(e.target===drag?.layer)end(e)});
  art.addEventListener('pointerout',e=>{if(e.pointerType==='mouse'&&!suppress&&!e.relatedTarget)end(e)});
}
