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
  const labels=centers.map(([x,y],i)=>[x-[61,42,55,46,55][i],y+camera.tilt*99+14]);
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

    <g class="caption" transform="translate(${labels[i].join(',')})">
      <rect x="-5" y="-5" width="201" height="67" fill="${paper}" opacity=".96"/>
      <rect width="23" height="23" fill="currentColor"/><text x="11.5" y="16.5" text-anchor="middle" fill="${paper}" font-size="13" font-family="Mono">0${i+1}</text>
      <text x="31" y="19" font-size="26" font-family="Head" fill="currentColor">${DATA.roles[i].name}</text>
      <text visibility="hidden" x="1" y="44" font-size="15" font-family="Mono" fill="currentColor" id="state${i}"></text>
      <rect id="fill${i}" height="0" width="0"/>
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
const railEnds=p=>[gatePoint(p,false),...p.points.slice(1,-1),gatePoint(p,true)];
const intersects=(a,b)=>a[0]<b[2]&&a[2]>b[0]&&a[1]<b[3]&&a[3]>b[1];
const inside=(a,b)=>a[0]>=b[0]&&a[2]<=b[2]&&a[1]>=b[1]&&a[3]<=b[3];
// Clip against each projected centreline inflated by the belt width. Stations
// and moving parcel labels share this test at every yaw and tilt.
function crossing([l,t,r,b],segments){
  for(const [x,y,dx,dy] of segments){
    let low=0,high=1;
    if(!dx){if(x<l||x>r)continue}
    else{
      const a=(l-x)/dx,c=(r-x)/dx;
      low=Math.max(low,Math.min(a,c));high=Math.min(high,Math.max(a,c));
    }
    if(high<low)continue;
    if(!dy){if(y>=t&&y<=b)return true}
    else{
      const a=(t-y)/dy,c=(b-y)/dy;
      if(Math.max(low,Math.min(a,c))<=Math.min(high,Math.max(a,c)))return true;
    }
  }
  return false;
}
function captionLayout(svg,machines){
  const {x,y,width,height}=svg.viewBox.baseVal;
  const w=svg.clientWidth,h=svg.clientHeight;
  if(!w||!h)return;
  const scale=Math.min(w/width,h/height);
  const padX=(width-w/scale)/2,padY=(height-h/scale)/2;
  const bounds=[x+padX+5/scale,y+padY+4/scale,x+width-padX-5/scale,y+height-padY-4/scale];
  const compact=innerWidth<=800,controls=document.querySelector('.drawing .camera');
  const occupied=[];
  if(controls){
    const bb=controls.getBoundingClientRect(),frame=svg.getBoundingClientRect();
    occupied.push([x+padX+(bb.left-frame.left-5)/scale,y+padY+(bb.top-frame.top-4)/scale,
      x+padX+(bb.right-frame.left+5)/scale,y+padY+(bb.bottom-frame.top+4)/scale]);
  }
  const lines=pairedPlan()?loopSections():drawnPaths({bends}).map(k=>trackPoints(+k[0],+k[1]));
  const segments=lines.flatMap(pts=>{
    const line=pts.map(ground);
    return line.slice(1).map(([a,b],i)=>[...line[i],a-line[i][0],b-line[i][1]]);
  });
  const dx=pairedPlan()?21:10,dy=pairedPlan()?19*camera.tilt+3:10;
  const onTrack=([l,t,r,b])=>crossing([l-dx,t-dy,r+dx,b+dy],segments);
  const roofs=centers.map(([u,v],r)=>{
    const box=machines.find(m=>+m.dataset.seat===r).querySelector('.unit').getBBox();
    return [u-100,v+Math.min(box.y*.92-5-(exploded?37:0),-camera.tilt*100),u+100,v+camera.tilt*100+10];
  });
  // Keep positions stable on changes of record, focus and panel contents.
  for(const node of machines){
    const r=+node.dataset.seat,cap=node.querySelector('.caption');
    const [u,v]=centers[r],roof=roofs[r];
    const size=clamp(scale*23,compact?11:14,20),z=size/(25*scale);
    const width=([136,109,131,112,127][r]+3)*z,height=30*z;
    const below=roof[3]+6,above=roof[1]-height-6,side=roof[1]+(roof[3]-roof[1]-height)/2;
    const outward=u<515?-1:1;
    const candidates=[];
    const flank=(dir,h=side)=>[u+(dir<0?-110-width:110),h];
    if(pairedPlan()&&Math.abs(camera.yaw)<18){
      if(r===0)candidates.push(flank(-1,v-90));
      if(r===3||r===4)candidates.push(flank(outward,v+12));
    }
    candidates.push([u-width/2,below],[u-width/2,above],flank(outward),flank(-outward));
    for(const dir of [outward,-outward]){
      candidates.push(flank(dir,v+5),flank(dir,v-height-42));
      for(const h of [above,below])candidates.push([u+56*dir-(dir===1?0:width),h]);
    }
    const boxes=candidates.map(([a,b])=>[a-4*z,b-4*z,a+width,b+height]);
    const clear=rect=>inside(rect,bounds)&&!onTrack(rect)&&!occupied.some(t=>intersects(rect,t))&&!roofs.some(t=>intersects(rect,t));
    const fit=intersects(roof,bounds)&&boxes.find(clear);
    cap._rect=fit||null;
    cap.style.display=fit?'':'none';
    if(!fit)continue;
    occupied.push(fit);
    cap.firstElementChild.style.width=(width/z+4)+'px';cap.firstElementChild.style.height='34px';
    cap.setAttribute('transform',`translate(${fit[0]+4*z},${fit[1]+4*z}) scale(${z})`);
  }
  return {bounds,occupied,roofs,scale,onTrack};
}
function alignFloor(){
  const svg=$('factory');if(!svg||!centers||!labels.length||mode!=='floor')return;
  watchFloor();
  const key=[svg.getAttribute('viewBox'),exploded,svg.floorSize].join('/');
  if(key!==svg.labelKey){
    svg.plants=[...svg.querySelectorAll('.machine')];
    svg.arrangement=captionLayout(svg,svg.plants);
    if(!svg.arrangement)return;
    svg.labelKey=key;
  }
  const {bounds,occupied,roofs,scale,onTrack}=svg.arrangement;
  const used=occupied.concat(roofs),show=[];
  for(const p of transfers){
    if(!p.visible)continue;
    const [x,y]=p.xy;
    const next=svg.plants.find(m=>centers[+m.dataset.seat][1]>y+1)||$('ports');
    if(p.node.depth!==next){
      const active=p.node===document.activeElement;
      svg.insertBefore(p.node,next);p.node.depth=next;
      if(active)p.node.focus({preventScroll:true});
    }
    const rect=[x-20,y-33,x+20,y+12];
    used.push(rect);
    const behind=svg.plants.some(m=>{
      const r=+m.dataset.seat;
      return centers[r][1]>y&&Math.abs(x-centers[r][0])<74&&intersects(rect,roofs[r]);
    });
    if(behind||Number(p.tag.style.opacity||1)<.45)p.tag.style.visibility='hidden';
    else show.push(p);
  }
  show.sort((a,b)=>Number(b.node.classList.contains('tracked'))-Number(a.node.classList.contains('tracked')));
  const seen=new Set();
  for(const p of show){
    const [x,y]=p.xy,tag=p.tag,key=p.job||p.e;
    const z=clamp(1/scale,.72,1.25),w=tag.firstElementChild.width.baseVal.value*z,h=20*z;
    const opts=[[0,-41-h],[0,22],[w/2+26,-18],[-w/2-26,-18],[w/2+29,-35-h],[-w/2-29,-35-h],[w/2+29,21],[-w/2-29,21]];
    const order=opts.map((_,i)=>i);
    if(p.slot!=null)order.unshift(p.slot);
    const slot=seen.has(key)?undefined:order.find(i=>{
      const [a,b]=opts[i],rect=[x+a-w/2-3,y+b-3,x+a+w/2+3,y+b+h+3];
      if(!inside(rect,bounds)||onTrack(rect)||used.some(r=>intersects(r,rect)))return false;
      used.push(rect);return true;
    });
    tag.style.visibility=slot!=null?'':'hidden';
    if(slot!=null){
      seen.add(key);p.slot=slot;
      const [a,b]=opts[slot];
      tag.setAttribute('transform',`translate(${a},${b-11*z}) scale(${z})`);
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
