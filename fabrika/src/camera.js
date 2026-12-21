// Orthographic camera. Only the five stations and paths belong to this run.
// The x,y drawings are in the floor's original projection. Undo that projection
// before applying yaw and elevation. Captions stay in the screen plane.
const camera={x:515,y:261,zoom:1,yaw:0,tilt:.48};
const home={...camera};
const motionOK=()=>!matchMedia('(prefers-reduced-motion: reduce)').matches;
const nearX=()=>plane(1,1)[1]>=0?1:-1;
const nearY=()=>plane(-1,1)[1]>=0?1:-1;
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
  c.x=clamp(c.x,-110,1140);c.y=clamp(c.y,-200,760);
  c.yaw=((c.yaw+540)%360+360)%360-180;c.tilt=clamp(c.tilt,.36,.998);
}
// Store the point of interest in floor space while orbiting. A projected
// coordinate is only meaningful for the yaw and elevation that produced it.
function turnCamera(yaw,tilt,pivot=toFloor(camera.x,camera.y)){
  camera.yaw=yaw;camera.tilt=tilt;cameraBounds();
  [camera.x,camera.y]=ground(pivot);
  cameraBounds();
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
  const height=(562+Math.max(0,tilt-.48)*710+(exploded?56:0))/zoom,width=1120/zoom;
  return [x-width/2,y-height/2-(exploded?15:0),width,height].join(' ');
}
const cameraKey=()=>[camera.yaw,camera.tilt,planRevision].join('-');
let orbitMode=false,tracking=false,tracked=-1;
const camButtons=[
  ['in','Zoom in','+','M5 12H19M12 5V19'],
  ['out','Zoom out','−','M5 12H19'],
  ['rotate','Rotate 90°','C','M4 12a8 8 0 1 1 2.3 5.7M4 5v7h7'],
  ['top','Top view','T','M3 9V4h5M16 4h5v5M21 15v5h-5M8 20H3v-5M8 9h8v6H8z'],
  ['follow','Follow active station','V','M3 4h5l2 3h10v12H3zM10 10l5 3-5 3z'],
  ['pan','Pan','P','M7 13V6a1.5 1.5 0 0 1 3 0v5-7a1.5 1.5 0 0 1 3 0v7-6a1.5 1.5 0 0 1 3 0v7-4a1.5 1.5 0 0 1 3 0v7q0 6-6 6h-1q-3 0-5-3l-4-6q1-2 4 1z'],
  ['orbit','Orbit','O','M16 5C10 2 0 10 4 14c4 4 16-1 17-5q1-3-2-4M9 5C5 11 11 23 16 20q3-2 1-9M10.5 11a1.5 1.5 0 1 0 3 0a1.5 1.5 0 0 0-3 0'],
  ['focus','Focus station','F','M3 12h5m8 0h5M12 3v5m0 8v5M5 12a7 7 0 1 1 14 0a7 7 0 1 1-14 0M11 12h2'],
  ['home','Reset view','R','M3 4v6h6M3 10a9 9 0 1 1 2 8'],
  ['layout','Floor layout','L','M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z'],
  ['clean','Clean view','H','M3 5h18v14H3zM8 9h8v6H8z']
];
function cameraTools(){
  return `<div class="camera" role="group" aria-label="Camera">
    ${camButtons.map(([kind,label,key,icon])=>`<button data-cam="${kind}" aria-label="${label}" aria-keyshortcuts="${key}" ${kind==='home'?'id="cameraHome"':''}
      ${kind==='layout'?'aria-expanded="false"':''}><svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" stroke="currentColor" fill="none" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="${icon}"/></svg><span>${label}<kbd>${key}</kbd></span></button>`).join('')}
    <output id="camZoom" aria-live="off"></output>
  </div>`;
}
function camStatus(){
  for(const [key,value] of [['pan',!orbitMode],['orbit',orbitMode],['follow',tracking],['clean',$('app').classList.contains('clean')]]){
    document.querySelector('[data-cam="'+key+'"]')?.setAttribute('aria-pressed',String(value));
  }
  $('art').classList.toggle('orbit',orbitMode);
}
function paintCamera(){
  const svg=$('factory');if(!svg)return;
  if(svg.dataset.angle!==cameraKey()){
    svg.outerHTML=drawFloor();showTraffic(log[idx],true);paintParcel();moveTraffic();
  }
  if(moving)paintMove();
  $('factory').setAttribute('viewBox',cameraBox());
  $('factory').classList.toggle('near',camera.zoom>=1.45);
  if(!run)moveTraffic();else if(!editing)alignFloor();
  $('camZoom').textContent=Math.round(camera.zoom*100)+'%';camStatus();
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
  function stopTracking(){
    cancelAnimationFrame(tween);tracking=false;tracked=-1;camStatus();
  }
  function easeTo(next){
    cancelAnimationFrame(tween);
    const from={...camera},start=performance.now(),pivot='yaw' in next&&!('x' in next)?toFloor(camera.x,camera.y):null;
    if('yaw' in next)next={...next,yaw:from.yaw+(next.yaw-from.yaw+540)%360-180};
    function frame(now){
      const t=motionOK()?1-Math.pow(1-clamp((now-start)/245,0,1),3):1;
      for(const k in next)camera[k]=from[k]+(next[k]-from[k])*t;
      if(pivot)turnCamera(camera.yaw,camera.tilt,pivot);
      cameraBounds();paintCamera();
      if(t<1)tween=requestAnimationFrame(frame);else keep();
    }
    tween=requestAnimationFrame(frame);
  }
  function focus(i,zoom){
    const [x,y]=ground(origins[i]);easeTo({x,y,zoom});
  }
  hooks.follow=()=>{
    if(!tracking||mode!=='floor'||!$('factory')||drag||editing)return;
    const i=seat>=0?seat:Math.max(0,log[idx].r);
    if(tracked!==i){tracked=i;focus(i,1.65)}
  };
  function clean(enabled){
    if(enabled&&($('write').open||board||editing))return;
    if(enabled){
      togglePlans(false);closeVersions();
      if(!$('todo').hidden)$('progress').click();
      if(document.activeElement?.closest('#app'))document.activeElement.blur();
    }
    $('app').classList.toggle('clean',enabled);
    camStatus();
  }
  if(!inDesk&&!embedded&&options.get('clean')==='1'&&!location.hash.includes('review='))clean(true);
  function command(cmd){
    if(cmd==='clean'){clean(!$('app').classList.contains('clean'));return}
    if(cmd==='layout')return;
    if(cmd==='pan'||cmd==='orbit'){orbitMode=cmd==='orbit';camStatus();return}
    if(cmd==='follow'){
      tracking=!tracking;tracked=-1;camStatus();
      if(tracking)hooks.follow();else stopTracking();
      return;
    }
    stopTracking();
    if(cmd==='focus')focus(seat>=0?seat:Math.max(0,log[idx].r),2);
    if(cmd==='home')easeTo(home);
    if(cmd==='top')easeTo({...home,tilt:.998});
    if(cmd==='in'||cmd==='out')easeTo({zoom:camera.zoom*(cmd==='in'?1.35:1/1.35)});
    if(cmd==='rotate')easeTo({yaw:camera.yaw+90});
  }
  art.addEventListener('click',ev=>{
    if(suppress&&ev.target.closest('#factory')){suppress=false;ev.stopImmediatePropagation();ev.preventDefault();return}
    const cmd=ev.target.closest('[data-cam]')?.dataset.cam;
    if(cmd)command(cmd);
    if(editing&&ev.target.closest('#factory'))ev.stopImmediatePropagation();
  },true);
  const keys=new Set();let lastStep=0,frame=0;
  const blocked=()=>!!drag||mode!=='floor'||$('write').open||$('modal').open||$('pair')?.open||document.hidden||
    document.activeElement?.matches('input,textarea,select,[contenteditable]')||document.body.classList.contains('placing');
  const val=key=>Number(keys.has('Key'+key)||keys.has('Arrow'+({W:'Up',A:'Left',S:'Down',D:'Right'})[key]));
  function travel(now){
    frame=0;if(blocked())keys.clear();if(!keys.size)return;
    const dt=lastStep?Math.min(.06,(now-lastStep)/1000):1/60;lastStep=now;
    const dx=val('D')-val('A'),dy=val('S')-val('W');
    const speed=390*dt/camera.zoom;
    if(!orbitMode){camera.x+=dx*speed;camera.y+=dy*speed}
    turnCamera(camera.yaw-((orbitMode?dx:0)+val('E')-val('Q'))*88*dt,camera.tilt-(orbitMode?dy*.73*dt:0));
    cameraBounds();paintCamera();finish();frame=requestAnimationFrame(travel);
  }
  window.addEventListener('keydown',e=>{
    if(e.key==='Escape'&&!drag&&$('app').classList.contains('clean')&&!parcel&&seat<0&&
      !$('modal').open&&!$('write').open&&!$('pair')?.open&&$('planPanel')?.hidden){
      e.stopImmediatePropagation();clean(false);return;
    }
    if(blocked()||e.defaultPrevented||e.ctrlKey||e.altKey||e.metaKey||e.isComposing)return;
    if(/^(Key[WASDQE]|Arrow(Left|Right|Up|Down))$/.test(e.code)){
      e.preventDefault();e.stopImmediatePropagation();
      if(!keys.size){stopTracking();lastStep=0}
      keys.add(e.code);if(!frame)frame=requestAnimationFrame(travel);return;
    }
    const item=camButtons.find(b=>e.code==='Key'+b[2]);
    const cmd=item?.[0]||({'+':'in','=':'in','-':'out'})[e.key];
    if(cmd&&!e.repeat){
      e.preventDefault();
      if(cmd==='layout')togglePlans($('planPanel').hidden);else command(cmd);
    }
  },true);
  window.addEventListener('keyup',e=>keys.delete(e.code));
  window.addEventListener('blur',()=>{keys.clear();cancelDrag()});
  window.addEventListener('keydown',e=>{
    if(drag&&e.key==='Escape'){e.preventDefault();e.stopImmediatePropagation();cancelDrag()}
  },true);
  const onMap=e=>e.target.closest('#factory')&&!document.body.classList.contains('placing');
  art.addEventListener('wheel',e=>{
    if(!onMap(e))return;
    e.preventDefault();if(drag)return;stopTracking();
    const unit=e.deltaMode===1?16:e.deltaMode===2?110:1;
    const dx=e.deltaX*unit,dy=e.deltaY*unit;
    if(e.ctrlKey||e.metaKey||e.altKey){
      zoomAt(Math.exp(-clamp(dy*(e.ctrlKey?.007:.002),-.55,.55)),e.clientX,e.clientY);
    }else{
      const x=e.shiftKey&&!dx?dy:dx,y=e.shiftKey&&!dx?0:dy;
      if(orbitMode){const s=$('factory').getScreenCTM().a;camera.x+=x/s;camera.y+=y/s}
      else turnCamera(camera.yaw+x*.24,camera.tilt-y*.0021);
      cameraBounds();
    }
    queue();finish();
  },{passive:false});
  art.addEventListener('contextmenu',e=>{if(onMap(e))e.preventDefault()});
  function geometry(){
    const [a,b]=Array.from(points.values());
    return b?{x:(a.x+b.x)/2,y:(a.y+b.y)/2,d:Math.max(5,Math.hypot(b.x-a.x,b.y-a.y)),angle:Math.atan2(b.y-a.y,b.x-a.x)}:{...a,d:0};
  }
  function anchor(){
    const g=geometry(),m=$('factory').getScreenCTM();
    const point=new DOMPoint(g.x,g.y).matrixTransform(m.inverse());
    return {...g,scale:m.a,startX:camera.x,startY:camera.y,floor:toFloor(point.x,point.y),inverse:m.inverse()};
  }
  function cancelDrag(){
    if(drag?.edit)endMove(drag.edit,false);
    drag?.layer.classList.remove('dragging','turning');
    drag=null;points.clear();suppress=false;
  }
  art.addEventListener('pointerdown',e=>{
    if(!onMap(e)||points.size>=2)return;
    cancelAnimationFrame(tween);
    if(drag?.edit)endMove(drag.edit,false);
    points.set(e.pointerId,{x:e.clientX,y:e.clientY});
    suppress=points.size>1;
    drag={...anchor(),rotate:e.shiftKey||e.button!==0,layer:e.target.closest('.drawing'),
      edit:points.size===1&&!e.shiftKey&&e.button===0?editTarget(e.target):null};
    if(drag.edit||suppress)for(const id of points.keys())drag.layer.setPointerCapture(id);
  });
  art.addEventListener('pointermove',e=>{
    if(!drag||!points.has(e.pointerId))return;
    points.set(e.pointerId,{x:e.clientX,y:e.clientY});
    const g=geometry(),dx=g.x-drag.x,dy=g.y-drag.y;
    if(!suppress&&Math.hypot(dx,dy)<(drag.edit?1:4)&&Math.abs(drag.d-g.d)<4)return;
    if(!suppress||tracking)stopTracking();
    suppress=true;
    const layer=drag.layer;
    if(e.buttons&&!layer.hasPointerCapture(e.pointerId))layer.setPointerCapture(e.pointerId);
    layer.classList.add('dragging');
    if(drag.edit){
      const cursor=new DOMPoint(g.x,g.y).matrixTransform(drag.inverse);
      const p=toFloor(cursor.x,cursor.y);
      editMove(drag.edit,p[0]-drag.floor[0],p[1]-drag.floor[1]);
    }else if((!!g.d||drag.rotate)!==orbitMode){
      layer.classList.add('turning');
      const twist=g.d&&drag.d?(g.angle-drag.angle)*180/Math.PI:0;
      turnCamera(camera.yaw-dx*.25+twist,camera.tilt+dy*.0022);
      if(g.d&&drag.d)zoomAt(g.d/drag.d);
      Object.assign(drag,g);
    }else if(g.d&&drag.d){
      zoomAt(g.d/drag.d,drag.x,drag.y);
      camera.x-=dx/drag.scale;camera.y-=dy/drag.scale;
      Object.assign(drag,g);
    }else{
      camera.x=drag.startX-dx/drag.scale;camera.y=drag.startY-dy/drag.scale;
    }
    cameraBounds();queue();
  });
  function end(e){
    if(!drag||!points.delete(e.pointerId))return;
    if(points.size){Object.assign(drag,anchor());return}
    if(drag.edit)endMove(drag.edit,e.type==='pointerup');
    drag.layer.classList.remove('dragging','turning');drag=null;finish();
  }
  for(const event of ['pointerup','pointercancel'])window.addEventListener(event,end);
  art.addEventListener('lostpointercapture',e=>{if(e.target===drag?.layer)end(e)});
  art.addEventListener('pointerout',e=>{if(e.pointerType==='mouse'&&!suppress&&!e.relatedTarget)end(e)});
}
