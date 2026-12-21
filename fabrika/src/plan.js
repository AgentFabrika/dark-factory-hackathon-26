// Run 08's roles and directed work are fixed. These controls edit the drawing only.
const originalPlan={origins,bends};
const drawnPaths=plan=>Object.keys(plan.bends).filter(k=>k!=='23');
const planNames={split:'Shared belt',original:'Run 08',lanes:'Clear lanes',short:'Short routes',open:'Open centre',custom:'My layout'};
let planName='original',editing=false,planRevision=0,customPlan=null;
const copyPlan=p=>JSON.parse(JSON.stringify(p));
let moving=null,undoPlan=null;
const floorDistance=(a,b)=>Math.hypot(a[0]-b[0],(a[1]-b[1])/.48);
const floorLinks=Object.fromEntries(drawnPaths(originalPlan).map(k=>[k,0]));
for(const e of cycles[0].events){
  const links=routes(e).map(to=>[e.r,to]);
  for(const j of cycles[0].jobs)if(j.start===e&&!links.some(([a,b])=>a===j.from&&b===j.r))links.push([j.from,j.r]);
  for(const [a,b] of links){
    const k=[a,b].sort().join('');if(k in floorLinks)floorLinks[k]++;
  }
}
function planCost(p){
  let total=0;
  for(const k of drawnPaths(p)){
    const line=[p.origins[k[0]],...p.bends[k],p.origins[k[1]]];
    for(let i=1;i<line.length;i++)total+=floorDistance(line[i],line[i-1])*floorLinks[k];
  }
  return total;
}
// Split keeps the existing B URL. The plan now joins each station to the same loop.
const suggestions={original:originalPlan,split:{
  origins:[[515,136.6],[915,264],[115,264],[664,446],[366,446]],
  bends:{'01':[], '02':[], '03':[], '04':[], '12':[], '13':[], '14':[], '24':[]}
},lanes:{
  origins:[[500,125],[500,281],[175,281],[825,281],[500,437]],
  bends:{
    '01':[[500,172],[386,226.5]],'02':[],'03':[],
    '04':[[650,53],[996,219],[996,344],[670,500],[500,500]],
    '12':[],'13':[],'14':[[500,333],[608,385]],'24':[]
  }
}};
function suggested(name){
  if(name==='custom')return customPlan;
  if(suggestions[name])return suggestions[name];
  // Evaluate every assignment of the five roles to these five fixed sites.
  const sockets=name==='open'?[[515,113],[832,237],[704,416],[326,416],[198,237]]:
    [[515,130],[291,237],[739,237],[385,382],[645,382]];
  let best,low=Infinity;
  function assign(order,rest){
    if(rest.length){for(const i of rest)assign([...order,i],rest.filter(j=>j!==i));return}
    const p={origins:order.map(i=>sockets[i]),bends:Object.fromEntries(Object.keys(originalPlan.bends).map(k=>[k,[]]))};
    const cost=planCost(p);
    if(cost<low){low=cost;best=p}
  }
  assign([],[0,1,2,3,4]);
  return suggestions[name]=best;
}
function loadCustom(){
  try{
    const p=JSON.parse(localStorage.getItem('fabrika:layout:run8'));
    const point=a=>Array.isArray(a)&&a.length===2&&a.every(x=>Number.isFinite(x)&&Math.abs(x)<=1400);
    if(p&&p.origins.length===5&&p.origins.every(point)&&
      Object.keys(suggestions.lanes.bends).every(k=>Object.hasOwn(p.bends,k))&&
      Object.keys(p.bends).every(k=>Object.hasOwn(originalPlan.bends,k)&&Array.isArray(p.bends[k])&&p.bends[k].length<=6&&p.bends[k].every(point)))customPlan=p;
  }catch{}
}
loadCustom();
function usePlan(key,draw=true){
  if(!Object.hasOwn(planNames,key)||key==='custom'&&!customPlan)key='original';
  if(key!==planName){
    ({origins,bends}=suggested(key));planName=key;planRevision++;undoPlan=null;
  }
  if(draw){paintCamera();planStatus();keep()}
}
function planPanel(){
  return `<aside id="planPanel" hidden data-pin="layout">
    <div class="row"><small>Floor layout</small><button data-plan-close aria-label="Close layout">×</button></div>
    <div id="plans">${Object.entries(planNames).map(([k,s])=>`<button data-plan="${k}">${s}</button>`).join('')}</div>
    <p id="planCost"></p><button id="undoMove" disabled>Undo</button><button id="editFloor" aria-pressed="false">Edit layout</button>
    <p id="planHint"></p></aside>`;
}
function planStatus(){
  const picker=$('flowCompare');
  if(picker)for(const b of picker.children)b.setAttribute('aria-pressed',String(planName===b.dataset.layout));
  if(!$('planPanel'))return;
  all('[data-plan]').forEach(b=>{
    b.setAttribute('aria-pressed',b.dataset.plan===planName);
    b.hidden=b.dataset.plan==='custom'&&!customPlan;
  });
  $('editFloor').textContent=editing?'Done':'Edit layout';
  $('undoMove').disabled=!undoPlan;
  $('editFloor').setAttribute('aria-pressed',String(editing));
  $('planHint').textContent=editing?pairedPlan()?'Drag a station. Its two gates stay connected to the loop.':'Drag a building or an orange joint. Changes stay in My layout on this device.':
    pairedPlan()?'Orange carries work in. A carbon case carries the reply. Follow the same number through both gates.':planName==='lanes'?'Eight connected pairs. The outer lane separates Evaluator traffic from Verifier traffic.':
    ['open','short'].includes(planName)?'Shortest weighted path across 120 assignments to these five sites. Based on Stage 1 handoffs.':
    'Positions and rail bends only. Recorded work stays unchanged.';
  const delta=Math.round(100*planCost({origins,bends})/planCost(originalPlan))-100;
  $('planCost').textContent=editing?(moving?.reason||'Move buildings or orange joints'):`Stage 1 travel · ${delta===0?'Run 08 baseline':(delta>0?'+':'')+delta+'% vs Run 08'}`;
  if(pairedPlan()&&!editing)$('planCost').textContent='One loop · one entrance and one exit per station';
  $('planCost').title='Drawn length × number of Stage 1 packets. This does not measure run time.';
  $('art').classList.toggle('editing',editing);
}
function editSetting(flag){
  if(moving)endMove(moving,false);
  editing=flag;planRevision++;dismissParcel();paintCamera();planStatus();
}
function togglePlans(on){
  if(!$('planPanel'))return;
  $('planPanel').hidden=!on;
  document.querySelector('[data-cam=layout]').setAttribute('aria-expanded',String(on));
  if(!on&&editing)editSetting(false);
  planStatus();
}
function editHandles(){
  if(!editing||pairedPlan())return '';
  return `<g class="joints">${drawnPaths({bends}).map(k=>{
    const b=bends[k],pts=b.length?b:[segment(trackPoints(+k[0],+k[1]),.5)];
    return pts.map((p,i)=>{
      const [x,y]=ground(p);
      return `<g transform="translate(${x} ${y})" data-joint="${k}-${i}"><title>${roles[k[0]].name} ↔ ${roles[k[1]].name}</title>
        <circle r="16" fill="transparent"/><circle r="8" fill="var(--paper)" stroke="var(--ink)" stroke-width="1.5"/>
        <circle r="5" fill="var(--accent)"/></g>`;
    }).join('');
  }).join('')}</g>`;
}
function toFloor(x,y){
  const a=-camera.yaw*Math.PI/180,cos=Math.cos(a),sin=Math.sin(a);
  const u=x-515,v=(y-281)/camera.tilt;
  return [515+u*cos-v*sin,281+(u*sin+v*cos)*.48];
}
function editTarget(el){
  if(!editing)return;
  const node=el.closest('[data-joint],.machine');if(!node)return;
  if(node.dataset.seat!=null){
    const index=+node.dataset.seat;return {index,start:[...origins[index]]};
  }
  const [k,j]=node.dataset.joint.split('-');
  return {k,j:+j,start:bends[k][j]||segment(trackPoints(+k[0],+k[1]),.5)};
}
// Work on a provisional copy. No snapping or collision clamp during the gesture.
// The original plan, camera scale and unrelated stations stay still until drop.
function editMove(hit,dx,dy){
  if(!editing)return;
  if(!moving){
    hit.before={origins,bends,name:planName,customPlan};
    ({origins,bends}=copyPlan({origins,bends}));
    moving=hit;
    if(hit.index!=null){
      const m=document.querySelector('.machine[data-seat="'+hit.index+'"]');
      $('factory').insertBefore(m,$('ports'));
      m.classList.add('moving');
    }
  }
  const p=[hit.start[0]+dx,hit.start[1]+dy];
  if(hit.k)bends[hit.k][hit.j]=p;else origins[hit.index]=p;
  const outside=pairedPlan()&&[true,false].some(d=>floorDistance(p,lead(hit.index,d)[0])<122)||p[0]<0||p[0]>1030||p[1]<10||p[1]>552;
  const overlap=hit.k?[...hit.k].some(i=>floorDistance(origins[i],p)<80):
    origins.some((a,i)=>i!==hit.index&&floorDistance(a,p)<182);
  const reason=outside?'Outside floor':overlap?'Too close to station':'';
  if(reason!==hit.reason){
    hit.reason=reason;
    $('planPanel').classList.toggle('invalid',!!reason);
    planStatus();
  }
  hit.dirty=true;
}
function paintMove(){
  const hit=moving;
  if(!hit?.dirty)return;
  hit.dirty=false;
  if(hit.index!=null){
    const [x,y]=ground(origins[hit.index]),[sx,sy]=centers[hit.index];
    const m=document.querySelector('.machine[data-seat="'+hit.index+'"]');
    m.setAttribute('transform',`translate(${x-sx} ${y-sy})`);
  }
  // Reuse the buildings and the running packages. Reproject only changed rails.
  const affected=k=>hit.k?k===hit.k:k.includes(String(hit.index));
  if(pairedPlan())$('tracks').innerHTML=pairedTracks();
  else{
    const bed=$('tracks').children;
    drawnPaths({bends}).forEach((k,i)=>{
      if(!affected(k))return;
      const d=chain(trackPoints(+k[0],+k[1]).map(ground));
      for(let j=i*3;j<i*3+3;j++)bed[j].setAttribute('d',d);
    });
  }
  transfers.forEach((t,i)=>{
    if(!affected([t.from,t.to].sort().join('')))return;
    t.points=trackPoints(t.from,t.to);
    if(!pairedPlan())t.belt.setAttribute('d',chain(t.points.map(ground)));
  });
  const joints=$('factory').querySelector('.joints');
  if(joints)joints.outerHTML=editHandles();
  moveTraffic();
}
function restorePlan(p){
  ({origins,bends,name:planName,customPlan}=p);
}
function endMove(hit,commit){
  if(!moving||moving!==hit)return;
  moving=null;
  const point=hit.k?bends[hit.k][hit.j]:origins[hit.index];
  if(commit&&!hit.reason&&floorDistance(point,hit.start)>.01){
    undoPlan=hit.before;
    customPlan={origins,bends,loop:!!pairedPlan()};planName='custom';
    savePlan();
  }else restorePlan(hit.before);
  $('planPanel')?.classList.remove('invalid');
  planRevision++;paintCamera();planStatus();
}
function undoMove(){
  if(!undoPlan||moving)return;
  restorePlan(undoPlan);undoPlan=null;planRevision++;
  if(customPlan)try{localStorage.setItem('fabrika:layout:run8',JSON.stringify(customPlan))}catch{}
  else try{localStorage.removeItem('fabrika:layout:run8')}catch{}
  paintCamera();planStatus();keep();
}
function savePlan(){
  if(planName!=='custom')return;
  try{localStorage.setItem('fabrika:layout:run8',JSON.stringify(customPlan))}catch{toast('Layout kept for this tab only')}
  keep();
}
function bindLayout(){
  $('art').addEventListener('click',e=>{
    const b=e.target.closest('button');if(!b)return;
    if(b.dataset.cam==='layout')togglePlans($('planPanel').hidden);
    if('planClose' in b.dataset)togglePlans(false);
    if(b.id==='editFloor')editSetting(!editing);
    if(b.id==='undoMove')undoMove();
    if(b.dataset.plan){
      if(b.dataset.plan==='custom')loadCustom();
      usePlan(b.dataset.plan);
    }
  });
  document.addEventListener('keydown',e=>{
    if(editing&&!$('write').open&&!$('modal').open&&(e.ctrlKey||e.metaKey)&&e.code==='KeyZ'){
      e.preventDefault();undoMove();return;
    }
    if(e.key==='Escape'&&$('planPanel')&&!$('planPanel').hidden){
      e.stopImmediatePropagation();togglePlans(false)
    }
  },true);
}

window.addEventListener('DOMContentLoaded',()=>{
  const pick=$('flowCompare');
  // The hosted desk already has source comparison. Keep the layout switch
  // on the standalone file. Both plans stay available via Floor layout.
  if(hosted){pick.remove();return}
  pick.onclick=ev=>{
    const b=ev.target.closest('button[data-layout]');if(!b)return;
    if(mode!=='floor'){mode='floor';render()}
    if(editing)editSetting(false);
    usePlan(b.dataset.layout);render();
  };
  planStatus();
},{once:true});
