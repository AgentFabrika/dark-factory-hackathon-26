// Isometric drawing. Positions describe the five roles, never a physical measurement.
function drawFloor() {
  const paper='var(--paper)',ink='var(--ink)',edge='var(--sub)',light='var(--fog)',shadow='var(--shade)';
  const pt=(x,y,z=0)=>plane(x-y,x+y,z);
  centers=origins.map(ground);
  const sx=nearX(),sy=nearY();
  const path=(points,fill='none',width=1,color=ink,close=false)=>
    `<path d="M${points.map(p=>p.join(',')).join('L')}${close?'Z':''}" stroke="${color}" stroke-width="${width}" fill="${fill}"/>`;
  const face=(points,fill,w=1,c)=>path(points.map(p=>pt(...p)),fill,w,c,true);
  const line=(a,b,w,c)=>path([pt(...a),pt(...b)],'none',w,c);
  const many=(n,fn)=>Array.from({length:n},(_,i)=>fn(i)).join('');
  function box(x,y,z,u,v,h,top=paper,front=light,side=shadow,w=1.15){
    const a=x+u,b=y+v,k=z+h,l=sx>0?a:x,m=sy>0?b:y;
    return face([[x,m,z],[a,m,z],[a,m,k],[x,m,k]],front,w)
      +face([[l,y,z],[l,b,z],[l,b,k],[l,y,k]],side,w)
      +face([[x,y,k],[a,y,k],[a,b,k],[x,b,k]],top,w);
  }
  function tube(x,y,z,r,h,f=light){
    h*=vertical();const [a,b]=pt(x,y,z),t=b-h;
    return `<g transform="translate(${a},${t})" stroke="${ink}" stroke-width="1.2">
      <path d="M-${r} 0v${h}a${r} ${r*camera.tilt} 0 0 0 ${2*r} 0V0" fill="${f}"/>
      <path d="M${r*.45} 0v${h}" stroke="${edge}" stroke-width="${r*.55}" opacity=".25"/>
      <ellipse rx="${r}" ry="${r*camera.tilt}" fill="${paper}"/></g>`;
  }
  const neon='currentColor';
  const vent=(x,y,z,n,h)=>sy<0?'':many(n,i=>line([x+4*i,y,z],[x+4*i,y,z+h],2.1,ink));
  const glass=(x,y,z,u,v,h)=>box(x,y,z,u,v,h,paper,ink,edge)+
    many(Math.floor(u/10),i=>line([x+i*10+4,y+(sy>0?v:0),z+1],[x+i*10+4,y+(sy>0?v:0),z+h-1],1.5,light))+
    many(Math.floor(v/10),i=>line([x+(sx>0?u:0),y+i*10+4,z+1],[x+(sx>0?u:0),y+i*10+4,z+h-1],1.5,light));
  const deck=()=>box(-55,-49,-11,110,98,7,shadow,ink,edge)+box(-55,-49,-4,110,98,5,paper,light,shadow)
    +face([[-50,-44,1],[50,-44,1],[50,44,1],[-50,44,1]],'url(#hatch)',.7,edge)
    +[-50,50].map(x=>[-44,44].map(y=>tube(x,y,1,2.2,1.4)).join('')).join('');
  function tower(){
    return box(-32,-31,1,64,62,9)+box(-21,-20,10,42,40,44)
      +vent(-15,20,16,5,31)+(sy>0?box(10,20,12,8,2,24,paper,ink):'')
      +box(-35,-34,54,70,68,6)+glass(-30,-29,60,60,58,20)
      +box(-34,-32,80,68,64,5)+box(-24,-22,85,48,44,3,light)
      +tube(0,0,88,11,5)+tube(0,0,93,4,12)+line([0,0,105],[0,0,123],2)
      +`<circle cy="-${123*vertical()}" r="4" fill="currentColor"/>`+(sy>0?box(25,32,55,7,2,4,neon,neon):'');
  }
  function mill(){
    const stacks=tube(-37,-27,0,8,83)+tube(-37,-27,79,9,6,neon)+tube(-37,-27,85,9,4)
      +tube(-17,-27,0,7,66)+tube(-17,-27,64,8,5,neon)+tube(-17,-27,69,8,3)
    ;let s=(sy>0?stacks:'')+box(-42,-17,1,86,54,34,paper,paper,shadow);
    for(let i=0;i<3;i++){
      const x=-42+(sx>0?i:2-i)*28.67,a=x+28.67,m=sy>0?37:-17;
      s+=face([[x,m,35],[a,m,35],[a,m,56]],light)
        +(sx>0?face([[a,-17,35],[a,37,35],[a,37,56],[a,-17,56]],edge)
        +many(6,j=>line([a,j*9-14,37],[a,j*9-14,54],1.5,light)):'')
        +face([[x,37,35],[x,-17,35],[a,-17,56],[a,37,56]],paper)
        +many(4,j=>line([x,j*12-10,35],[a,j*12-10,56],.6,shadow));
    }
    return s+(sy<0?stacks:'')+(sy>0?glass(-37,37,17,48,1,11)+box(18,37,2,21,1,26,paper,ink)
      +many(5,j=>line([19,38,7+j*4],[38,38,7+j*4],1,light)):'')
      +(sx>0?box(44,-10,2,1,29,21,paper,neon,edge)+many(5,j=>line([45,-8+j*5,3],[45,-8+j*5,22],1,light)):'');
  }
  function search(){
    return box(-43,-34,1,86,68,12)+box(-35,-28,13,70,55,13)
      +many(3,n=>{const i=sx>0?n:2-n;return tube(-28+i*27,-8,26,16,29+i*9)+many(4,j=>tube(-28+i*27,-8,27+j*(7+i*2.1),17,3,edge))
        +tube(-28+i*27,-8,55+i*9,17,4)+tube(-28+i*27,-8,59+i*9,9,3,neon)})
      +(sy>0?box(-30,19,26,61,12,10,paper,edge)+vent(-24,34,4,13,6)
      +many(7,j=>line([-24+j*8,31,28],[-24+j*8,31,34],3,j===5?neon:paper)):'');
  }
  function check(){
    let s=box(-41,-34,1,82,68,11)+box(-42,-20,12,84,40,5,edge);
    for(let i=0;i<13;i++)s+=line([-39+i*6.5,-19,18],[-39+i*6.5,19,18],3,light);
    s+=box(-20,sy>0?-32:22,12,34,10,52)+box(-5,-13,18,29,26,23,paper,paper,shadow)
      +box(-20,sy>0?22:-32,12,34,10,52)+vent(-15,32,19,5,15)
      +box(-22,-34,64,38,68,10)+box(-17,-30,74,28,60,6,paper,edge,ink)
      +(sy>0?line([-11,32,53],[-4,32,45],3,neon)+line([-4,32,45],[8,32,61],3,neon)
      +box(21,24,12,13,8,7,neon):'');
    return s;
  }
  function bench(){
    const tanks=tube(30,-16,10,11,32)+tube(30,-16,42,11,5,neon)+tube(30,-16,47,6,4)
      +tube(30,9,10,11,24)+tube(30,9,34,11,5,neon);
    return box(-44,-32,1,86,65,9)+(sx<0?tanks:'')+box(-41,-26,10,57,42,55,paper,light,shadow)
      +box(-39,-23,65,53,36,4)+vent(-31,16,14,10,7)
      +(sy>0?face([[-35,16,27],[10,16,27],[10,16,59],[-35,16,59]],ink)
      +many(4,i=>line([-34,16,31+i*8],[9,16,31+i*8],.55,edge))
      +path([[-33,42],[-24,42],[-20,47],[-16,36],[-11,54],[-6,32],[-2,43],[8,43]].map(([x,z])=>pt(x,16,z)),'none',2.25,'var(--paper)')
      : '')+(sx>0?tanks:'')
      +(sy>0?box(-33,18,10,50,13,8,paper,edge)+many(6,i=>tube(-27+i*7,25,18,2,1.5,i>3?neon:paper)):'');
  }
  // seat order: conductor, builder, optimizer, verifier, evaluator
  const [towerAt,millAt,searchAt,checkAt,benchAt]=centers;
  let labels=[
    [towerAt[0]-303,towerAt[1]-89],
    [Math.max(millAt[0]+127,towerAt[0]+118),Math.min(millAt[1]-158,checkAt[1]-152)],
    [Math.max(14,searchAt[0]-184),searchAt[1]+71],
    [Math.min(812,checkAt[0]-20),checkAt[1]+71],
    [Math.min(812,benchAt[0]+183),benchAt[1]+1]
  ];
  const gap=labels[3][1]+72-labels[4][1];
  if(gap>0&&labels[4][0]+208>labels[3][0])labels[4][0]=labels[3][0]-210;
  const adjusted=planName!=='original'||Math.abs(camera.yaw)>19||camera.tilt>.59||camera.tilt<.40;
  if(editing)labels=centers.map(([x,y],i)=>[x-[61,42,55,46,55][i],y+camera.tilt*99+14]);
  else if(planName==='split'&&Math.abs(camera.yaw)<.1&&Math.abs(camera.tilt-.48)<.0001)
    labels=[[94,8],[614,370],[211,446],[848,35],[35,370]];
  else if(planName==='lanes'&&Math.abs(camera.yaw)<.1&&Math.abs(camera.tilt-.48)<.0001)
    labels=[[184,33],[653,350],[69,357],[801,43],[180,448]];
  else if(adjusted)labels=placeLabels(centers);
  const wires=labels.map(([x,y],i)=>{
    const [a,b]=centers[i];
    if(adjusted){
      const u=clamp(a,x,x+187),v=clamp(b,y+3,y+45);
      return `M${u} ${v} L${a+(u-a)*.40} ${b+(v-b)*.40}`;
    }
    if(i===0)return `M${x+202} ${y+20}h16L${a-29} ${b-47}`;
    if(i===1)return `M${x-9} ${y+22}h-27L${a+36} ${b-76}`;
    if(i===4)return `M${x-8} ${y+17}h-43L${a+76} ${b+5}`;
    return `M${x+90} ${y-1}v-23L${a+(i===2?-62:46)} ${b+29}`;
  });
  const machines=[tower,mill,search,check,bench];
  const device=[
    `<g transform="translate(0,${-123*vertical()})"><circle class="signal" r="10" stroke="currentColor" fill="none" stroke-width="2"/></g>`,
    `<g class="press">${[-37,-17].map((x,i)=>line([x,-27,i?76:94],[x,-27,i?82:100],5,neon)).join('')}</g>`,
    `<g class="scan">${line([-31,12,55],[31,12,55],4,neon)}</g>`,
    `<g class="scan">${line([-17,33,46],[13,33,46],3,neon)}</g>`,
    `<g class="scan">${line([-35,16,44],[10,16,44],2,neon)}</g>`
  ];
  const plant=centers.map((p,i)=>[...p,i]).sort((a,b)=>a[1]-b[1]).map(([x,y,i])=>`<g class="machine" data-seat="${i}" data-pin="machine-${i}" role="button" tabindex="0" aria-label="Inspect ${DATA.roles[i].name}">
    <g transform="translate(${x},${y})"><path d="${chain([[-55,-55],[55,-55],[55,55],[-55,55]].map(([a,b])=>pt(a,b,-12)))}Z" fill="var(--shade)" opacity=".45"/>
    <path class="halo" d="${chain([[-60,-60],[60,-60],[60,60],[-60,60]].map(([a,b])=>pt(a,b,-4)))}Z" fill="none" stroke="currentColor" stroke-width="2.2" stroke-dasharray="6 4"/>
    <g transform="scale(.92)">${deck()}<g class="unit">${machines[i]()}${sy>0||i<2?device[i]:''}</g></g></g>
    <path class="wire" d="${wires[i]}" fill="none" stroke="currentColor" stroke-width="1.3"/>
    <g class="caption" transform="translate(${labels[i].join(',')})">
      <rect x="-5" y="-5" width="201" height="67" fill="${paper}" opacity=".96"/>
      <rect width="23" height="23" fill="currentColor"/><text x="11.5" y="16.5" text-anchor="middle" fill="${paper}" font-size="13" font-family="Mono">0${i+1}</text>
      <text x="31" y="19" font-size="26" font-family="Head" fill="currentColor">${DATA.roles[i].name}</text>
      <text x="1" y="44" font-size="15" font-family="Mono" fill="currentColor" id="state${i}"></text>
      <rect class="waitbase" x="1" y="52" height="3" width="181" fill="var(--shade)"/><rect id="fill${i}" x="1" y="52" height="3" width="0" fill="currentColor"/>
    </g></g>`).join('');
  return `<svg id="factory" viewBox="${cameraBox()}" data-angle="${cameraKey()}" xmlns="http://www.w3.org/2000/svg" stroke-linejoin="round">
    <defs><pattern id="hatch" patternUnits="userSpaceOnUse" width="5" height="5"><path d="M0 5L5 0" stroke="var(--rim)" stroke-width=".8"/></pattern>
    <pattern id="iso" patternUnits="userSpaceOnUse" width="64" height="30.72" x="3" y="4.52">
      <path d="M0 0L64 30.72M64 0L0 30.72" stroke="var(--ink)" stroke-width=".7" opacity=".13"/>
      <circle cx="32" cy="15.36" r="1.05" fill="var(--ink)" opacity=".20"/></pattern></defs>
    <g transform="${cameraMatrix()}"><rect x="-4096" y="-4096" width="8192" height="8192" fill="url(#iso)"/></g>
    <g id="tracks" fill="none">${beltNetwork()}</g>
    <g id="belts" fill="none" pointer-events="none"></g>
    ${plant}
    <g id="ports" pointer-events="none"></g><g id="packages"></g>${editHandles()}</svg>`;
}
// Place screen-facing captions outside projected roofs. Use the same tie-breaks
// while replaying, so a new record never moves a label.
function placeLabels(points){
  const labels=[],used=[],tilt=camera.tilt;
  const margin=Math.max(0,tilt-.48)*330+(planName==='original'?0:22);
  const roofs=points.map(([x,y],i)=>[x-92,y-Math.max(tilt*93,(i===0?119:91)*vertical()),x+92,y+tilt*93]);
  const overlap=([l,t,r,b],[a,c,d,e])=>Math.max(0,Math.min(r,d)-Math.max(l,a))*Math.max(0,Math.min(b,e)-Math.max(t,c));
  const order=points.map((_,i)=>i).sort((a,b)=>Math.abs(points[b][0]-515)-Math.abs(points[a][0]-515));
  for(const i of order){
    const [x,y]=points[i],candidates=[];
    const left=x<515;
    for(const factor of [1,1.45,2]){
      for(let j=0;j<16;j++){
        const theta=Math.PI*j/8;
        const a=clamp(x-95+(left?-1:1)*Math.cos(theta)*220*factor,24,829);
        const b=clamp(y-37+Math.sin(theta)*149*factor,-3-margin,459+margin);
        const bounds=[a-10,b-9,a+200,b+66];
        const covers=roofs.reduce((n,r)=>n+overlap(bounds,r),0);
        const collision=used.reduce((n,r)=>n+overlap(bounds,r),0);
        const score=collision*5+covers+factor*12+j*.16+Math.hypot(a+95-x,b+30-y)*.32;
        candidates.push([score,a,b,bounds]);
      }
    }
    const [,u,v,occupied]=candidates.sort((a,b)=>a[0]-b[0])[0];
    labels[i]=[u,v];used.push(occupied);
  }
  return labels;
}

const railEnds=p=>[gatePoint(p,false),...p.points.slice(1,-1),gatePoint(p,true)];
const intersects=(a,b)=>a[0]<b[2]&&a[2]>b[0]&&a[1]<b[3]&&a[3]>b[1];
const inside=(a,b)=>a[0]>=b[0]&&a[2]<=b[2]&&a[1]>=b[1]&&a[3]<=b[3];
function captionLayout(svg,machines){
  const {x,y,width,height}=svg.viewBox.baseVal;
  const w=svg.clientWidth,h=svg.clientHeight;
  if(!w||!h)return;
  const scale=Math.min(w/width,h/height);
  const padX=(width-w/scale)/2,padY=(height-h/scale)/2;
  const bounds=[x+padX+6/scale,y+padY+5/scale,x+width-padX-6/scale,y+height-padY-6/scale];
  const compact=innerWidth<=800,controls=document.querySelector('.drawing .camera');
  const occupied=[];
  if(controls){
    const bb=controls.getBoundingClientRect(),frame=svg.getBoundingClientRect();
    occupied.push([x+padX+(bb.left-frame.left-5)/scale,y+padY+(bb.top-frame.top-4)/scale,
      x+padX+(bb.right-frame.left+5)/scale,y+padY+(bb.bottom-frame.top+4)/scale]);
  }
  const roofs=centers.map(([u,v],r)=>{
    const box=machines.find(m=>+m.dataset.seat===r).querySelector('.unit').getBBox();
    const edge=Math.max(97,Math.abs(Math.sin(camera.yaw*Math.PI/180))*98);
    return [u-edge-3,v+Math.min(box.y*.92-3-(exploded?34:0),-camera.tilt*100),u+edge+3,v+camera.tilt*100+9];
  });
  const order=[...machines].sort((a,b)=>+b.classList.contains('selected')-a.classList.contains('selected'));
  for(const node of order){
    const r=+node.dataset.seat,cap=node.querySelector('.caption'),wire=node.querySelector('.wire');
    const [u,v]=centers[r],roof=roofs[r],chosen=node.classList.contains('selected');
    const full=(r!==1||camera.zoom>1.35)&&(chosen||!node.classList.contains('muted')&&labels[r][1])&&(!compact||camera.zoom>1.35);
    const size=compact?clamp(scale*24,11,16):clamp(scale*24,14,21);
    const z=size/(26*scale),width=(full?195:[134,104,128,111,129][r])*z,height=(full?64:31)*z;
    const dy=roof[3]+12,above=roof[1]-height-12,side=roof[1]+(roof[3]-roof[1]-height)/2;
    const ideal=[[u-width-140,v-113],[u+123,v+61],[u-width-147,v+17],[u-25,v-200],[u-width*.46,v+79]][r];
    const candidates=[];
    if(pairedPlan()&&Math.abs(camera.yaw)<.1&&camera.zoom<1.2&&camera.tilt<.56)candidates.push(ideal);
    candidates.push([u-width/2,dy],[u-width/2,above],[roof[2]+12,side],[roof[0]-width-12,side]);
    for(const a of [-1,1])for(const b of [-1,1]){
      candidates.push([u+65*a-(a===1?0:width),b===1?dy:above]);
      candidates.push([u+112*a-(a===1?0:width),b===1?v+9:roof[1]-10]);
    }
    const boxes=candidates.map(([a,b])=>{
      a=clamp(a,bounds[0]+6*z,bounds[2]-width-4*z);b=clamp(b,bounds[1]+6*z,bounds[3]-height-3*z);
      return [a-5*z,b-5*z,a+width,b+height];
    });
    const fit=boxes.find(rect=>inside(rect,bounds)&&!occupied.concat(roofs).some(b=>intersects(b,rect))&&Math.hypot(clamp(u,rect[0],rect[2])-u,clamp(v,rect[1],rect[3])-v)<225);
    const on=intersects(roof,bounds)&&fit;
    cap._rect=on?fit:null;
    cap.style.display=on?'':'none';wire.style.display=on&&!compact?'':'none';
    if(!on)continue;
    occupied.push(fit);
    cap.classList.toggle('minimal',!full);
    cap.firstElementChild.style.width=(width/z+5)+'px';cap.firstElementChild.style.height=(height/z+2)+'px';
    cap.setAttribute('transform',`translate(${fit[0]+5*z},${fit[1]+5*z}) scale(${z})`);
    const a=clamp(u,fit[0],fit[2]),b=clamp(v-18,fit[1],fit[3]);
    wire.setAttribute('d',`M${a} ${b}L${u+(a-u)*.56} ${v-18+(b-v+18)*.56}`);
  }
  return {bounds,occupied,roofs,scale};
}
// Each package is a sibling of the machines. Its ground contact, not its roof,
// determines the draw order. Leave the same DOM node in place while travelling.
function alignFloor(){
  const svg=$('factory');if(!svg||!centers||!labels.length||mode!=='floor')return;
  watchFloor();
  const key=[svg.getAttribute('viewBox'),seat,idx,exploded,svg.floorSize].join('/');
  if(key!==svg.labelKey){
    svg.plants=[...svg.querySelectorAll('.machine')];
    svg.arrangement=captionLayout(svg,svg.plants);
    if(!svg.arrangement)return;
    svg.labelKey=key;
    for(const g of svg.querySelectorAll('.linePair'))g.classList.toggle('remote',seat>=0&&+g.dataset.a!==seat&&+g.dataset.b!==seat);
  }
  const {bounds,occupied,roofs,scale}=svg.arrangement;
  // Restore a caption after the packet that passed in front of it clears.
  for(const n of svg.plants){
    const cap=n.querySelector('.caption'),leader=n.querySelector('.wire');
    if(!cap._rect)continue;
    const collision=transfers.some(p=>p.xy&&p.node.style.display!=='none'&&p.box?.style.opacity!=='0'&&intersects(cap._rect,[p.xy[0]-16,p.xy[1]-26,p.xy[0]+16,p.xy[1]+6]));
    cap.style.visibility=leader.style.visibility=collision?'hidden':'';
  }
  const used=occupied.concat(roofs);
  const depth=[];
  for(const p of transfers){
    if(!p.xy||p.node.style.display==='none')continue;
    const [x,y]=p.xy;
    const next=svg.plants.find(m=>centers[+m.dataset.seat][1]>y+1);
    const before=next||$('ports');
    if(p.node.depth!==before){
      const active=p.node===document.activeElement;
      svg.insertBefore(p.node,before);p.node.depth=before;
      if(active)p.node.focus({preventScroll:true});
    }
    if(!p.tag)p.tag=p.node.querySelector('.parcel-label');
    if(p.processMark){
      const [a,b]=centers[p.to],top=b-(p.to===0?124:91)*vertical()-8;
      const mark=[a-37,top-20,a+37,top+1];
      const canShow=inside(mark,bounds)&&!used.some(t=>intersects(mark,t));
      p.processMark.style.visibility=canShow?'':'hidden';
      if(canShow&&p.processMark.style.display!=='none')used.push(mark);
    }
    if(p.box?.style.opacity==='0'){p.tag.style.visibility='hidden';continue}
    const rect=[x-19,y-29,x+19,y+9];
    const behind=svg.plants.some(m=>{const r=+m.dataset.seat;return centers[r][1]>y&&Math.abs(x-centers[r][0])<70&&intersects(rect,roofs[r])});
    used.push(rect);
    if(behind||Number(p.tag.style.opacity||1)<.35){p.tag.style.visibility='hidden';continue}
    depth.push(p);
  }
  // A broadcast has one serial. Show that label on just one of its copies.
  const seen=new Set();
  depth.sort((a,b)=>Number(b.node.classList.contains('tracked'))-Number(a.node.classList.contains('tracked')));
  for(const p of depth){
    const [x,y]=p.xy,w=p.tag.firstElementChild.width.baseVal.value;
    const key=p.job||p.e;
    const opts=[[0,4],[0,-65],[w/2+24,-30],[-w/2-24,-30],[29,4],[-29,4],[29,-65],[-29,-65],[42,7],[-42,7]];
    const best=!seen.has(key)&&opts.find(([a,b])=>{
      const rect=[x+a-w/2-2,y+b+9,x+a+w/2+2,y+b+33];
      if(!inside(rect,bounds)||used.some(r=>intersects(r,rect)))return false;
      used.push(rect);return true;
    });
    p.tag.style.visibility=best?'':'hidden';
    if(best){
      seen.add(key);
      p.tag.setAttribute('transform',`translate(${best})`);
    }
  }
}
let watchedFloor;
const observeFloor=new ResizeObserver(()=>{
  const svg=$('factory');if(!svg||mode!=='floor'||editing)return;
  svg.floorSize=(svg.floorSize||0)+1;alignFloor();
});
function watchFloor(){
  const floor=$('factory');if(!floor||floor===watchedFloor)return;
  observeFloor.disconnect();observeFloor.observe(floor);watchedFloor=floor;
}
