// Retain the request, not its array position. New packets may use the same slot.
let parcel=null;
const previewState=()=>parcel?{c:parcel.e.i+'.'+parcel.to}:{};
function settle(el){
  if(!motionOK()||!el?.animate)return;
  el.arrival?.cancel();
  el.arrival=el.animate([{opacity:.56,transform:'translateY(2px)'},{opacity:1,transform:'translateY(0)'}],
    {duration:210,easing:'cubic-bezier(.22,.61,.36,1)'});
}
function setCopy(el,value){
  if(el.textContent===value)return;
  el.textContent=value;settle(el);
}
function readParcel(value){
  parcel=null;
  if(!value||!/^\d{1,3}\.[0-4]$/.test(value))return;
  const [event,to]=value.split('.').map(Number),e=log[event];
  if(!e||!known(e)||e.s!==cycle().s)return;
  const job=cycle().jobs.find(j=>j.start===e&&j.r===to);
  if(job||routes(e).includes(to))parcel={e,from:job?.from??e.r,to,job,name:job?.name??outcome(e)};
}
function dismissParcel(){
  if(!parcel)return;
  parcel=null;paintParcel();keep();
}
function cargoPanel(i){
  const p=transfers[i];if(!p)return;
  parcel={e:p.e,from:p.from,to:p.to,name:p.name,job:p.job};
  paintParcel();moveTraffic();keep();
}
function taskNav(e,to,job){
  // A pinned request can still be open when its answer arrives.
  const next=job?.end.i===idx&&packetNext(job.end,replyTarget(job,cycle()));
  return `<div class="taskNav">
    <button id="taskToggle" aria-controls="taskInfo" aria-expanded="false">Details</button>
    ${next||packetNext(e,to,job)}
  </div>`;
}
function receiptPreview(e,to){
  const input=cycle().jobs.find(j=>j.end===e);
  return `<h3>${e.k} · ${e.h||'Stage '+e.s}</h3>
    ${taskNav(e,to)}
    <div id="taskInfo" hidden>
      <p>${receiptText(e)}</p>
      ${taskArchive(e)}
      <div class="row"><button data-go="${e.i}">${e.k} · ${e.t} UTC</button>
        ${input?packetLink(input.start,input.r,'← Input · '+input.start.k,false):''}</div>
    </div>`;
}
function taskPreview(j,a){
  const e=j.start,reply=j.end,gap=reply.time-e.time;
  const interval=(e.bound?'≥ ':'')+(gap<120?gap+' s':duration(gap));
  return `<h3>${a.title}${a.observed?' · '+reply.k:''}</h3>
    <div class="workmeter" aria-hidden="true"><i data-bar="${reply.i}"></i></div>
    ${taskNav(e,j.r,j)}
    <div id="taskInfo" hidden>
      <p>${a.brief}</p>
      ${taskArchive(e,j)}
      ${taskInputs(j,a)}
      <div class="row"><button data-action="taskRule">Reply rule</button><code>${a.expected}</code></div>
      ${taskWindow(j,a)}
      <div class="row">${packetLink(e,j.r,(e.k==='BUILD'?'Sent':e.k)+' · '+(e.bound?'≤ ':'')+e.t,false)}<code>${interval} gap</code></div>
      <div class="row">Reply time<code>${reply.t} UTC</code></div>
      ${a.observed?`<p>${receiptText(a.observed)}</p>`:''}
    </div>`;
}

// The rail owns the motion. Read the projected box only while a task is open.
function placeTask(){
  const box=$('packagePreview');
  if(!box||!parcel){taskMove.disconnect();taskSize.disconnect();return}
  if(innerWidth<=800)return;
  const art=$('art').getBoundingClientRect();
  const target=document.querySelector('.cargo.tracked > circle')||document.querySelector(`.machine[data-seat="${parcel.to}"] .unit`);
  if(!target)return;
  const r=target.getBoundingClientRect(),w=box.offsetWidth;
  if(!r.width || r.right<art.left||r.left>art.right||r.top>art.bottom-40||r.bottom<art.top+48){
    box.style.setProperty('--px',Math.max(6,art.width-w-16)+'px');
    box.style.setProperty('--py',Math.max(6,art.height-box.offsetHeight-60)+'px');
    delete box.dataset.tip;return;
  }
  const mid=r.left+r.width/2-art.left,below=r.bottom-art.top+10;
  const left=r.left-art.left-64,right=art.right-r.right-24;
  // If neither side fits, scroll the details in the larger vertical space.
  if(Math.max(left,right)<w){
    const room=Math.max(146,r.top-art.top-20,art.height-below-62);
    box.style.setProperty('--task-space',Math.floor(room)+'px');
  }else box.style.removeProperty('--task-space');
  const h=box.offsetHeight,above=r.top-art.top-h-10,limit=art.height-h-62;
  const up=below>limit&&above>=10,beside=below>limit&&!up;
  const side=left>right?r.left-art.left-w-12:r.right-art.left+12;
  const x=clamp(beside?side:mid-w/2,52,art.width-w-12);
  const y=clamp(beside?below-h/2:up?above:below,10,limit);
  box.style.setProperty('--px',Math.round(x)+'px');
  box.style.setProperty('--py',Math.round(y)+'px');
  if($('taskInfo').hidden&&mid>x+12&&mid<x+w-12&&(up||y===below)){
    box.dataset.tip=up?'above':'below';box.style.setProperty('--tip',Math.round(mid-x-6)+'px');
  }else delete box.dataset.tip;
}
const taskMove=new MutationObserver(placeTask),taskSize=new ResizeObserver(placeTask);
function expandTask(open){
  parcel.expanded=open;
  $('taskInfo').hidden=!open;
  $('taskToggle').setAttribute('aria-expanded',String(open));
  if(open&&innerWidth<=800)$('packagePreview').scrollIntoView({block:'nearest'});
}
// The station’s explicit Inspect packet command goes straight to the details.
actions.inspectPacket=()=>{if(parcel?.job)expandTask(true)};
function paintParcel(){
  const box=$('packagePreview');if(!box)return;
  if(parcel&&(parcel.e.s!==cycle().s||!known(parcel.e)))parcel=null;
  for(const t of transfers)t.node.classList.toggle('tracked',t.e===parcel?.e&&t.to===parcel?.to);
  taskMove.disconnect();taskSize.disconnect();
  box.hidden=!parcel;
  if(!parcel){box.source='';return}
  const {e,to,from,job}=parcel;
  const linked=job||cycle().jobs.find(j=>j.end===e&&j.r===from);
  const number=pairedPlan()&&linked?'#'+two(cycles.flatMap(c=>c.jobs).indexOf(linked)+1)+' · ':'';
  const heading=number+(job&&e.r===to?roles[to].name:roles[from].name+' → '+roles[to].name);
  const html=`<div class="taskRoute">
    <button data-seat="${to}" aria-label="Inspect ${roles[to].name}">${heading}</button>
    <button id="closeParcel" aria-label="Close preview">×</button></div>`+
    (job?taskPreview(job,operation(job)):receiptPreview(e,to));
  const pin='packet-'+e.i+'-'+to,changed=box.dataset.pin!==pin||!box.source;
  box.dataset.pin=pin;
  box.classList.add('taskCard');
  if(box.source!==html){
    const focused=box.contains(document.activeElement)?document.activeElement.id:'';
    box.innerHTML=box.source=html;
    $('closeParcel').onclick=dismissParcel;
    bindTaskPosts(box);
    $('taskToggle').onclick=()=>expandTask(!parcel.expanded);
    if(changed){box.scrollTop=0;settle(box)}
    else if(focused)$(focused)?.focus({preventScroll:true});
  }
  const selected=document.querySelector('.cargo.tracked');
  if($('taskInfo').hidden===!!parcel.expanded)expandTask(!!parcel.expanded);
  if(selected)taskMove.observe(selected,{attributes:true,attributeFilter:['transform']});
  taskMove.observe($('factory'),{attributes:true,attributeFilter:['viewBox']});
  taskSize.observe(box);taskSize.observe($('art'));
  placeTask();
}

function bindHover(){
  const art=$('art');
  let timer=0,hide=0,current=null,cardClick=null;
  function clear(){
    clearTimeout(timer);clearTimeout(hide);current=null;
    if($('cargoHint'))$('cargoHint').hidden=true;
  }
  art.addEventListener('pointerover',ev=>{
    // Removing a task under a still pointer isn't a request for another preview.
    if(cardClick&&ev.clientX===cardClick.x&&ev.clientY===cardClick.y)return;
    cardClick=null;
    if(ev.target.closest('#cargoHint')){clearTimeout(hide);return}
    const node=ev.target.closest('.cargo,.machine');
    if(!node||ev.pointerType==='touch'||editing||ev.buttons||parcel||document.body.classList.contains('placing'))return;
    clearTimeout(hide);if(current===node&&(!$('cargoHint').hidden||timer))return;
    clear();current=node;
    const {clientX,clientY}=ev;
    timer=setTimeout(()=>{
      if(!node.isConnected||editing||parcel||!$('cargoHint'))return clear();
      const hint=$('cargoHint'),station=node.matches('.machine');
      hint.dataset.event=idx;
      hint.dataset.pin=station?'hint-station-'+node.dataset.seat:'hint-'+node.dataset.pin;
      if(station){
        hint.innerHTML=stationHint(+node.dataset.seat);
      }else{
        const p=transfers[+node.dataset.cargo];if(!p||p.node!==node)return clear();
        const a=p.job&&operation(p.job);
        hint.innerHTML=`<small>${p.job&&p.e.r===p.to?roles[p.to].name+' · after contract':roles[p.from].name+' → '+roles[p.to].name}</small><b>${a?a.title:p.name}</b>
          ${a?'':`<span>${receiptText(p.e)}</span>`}`;
      }
      hint.classList.toggle('stationHint',station);
      hint.hidden=false;
      const r=art.getBoundingClientRect(),x=clientX-r.left,y=clientY-r.top;
      const w=hint.offsetWidth,h=hint.offsetHeight;
      hint.style.left=clamp(x+w+28<r.width?x+14:x-w-14,4,r.width-w-10)+'px';
      hint.style.top=clamp(y-h/2,6,r.height-h-6)+'px';
      settle(hint);
    },235);
  });
  art.addEventListener('pointerout',e=>{
    if(!current||current.contains(e.relatedTarget)||e.relatedTarget?.closest?.('#cargoHint'))return;
    clearTimeout(timer);clearTimeout(hide);hide=setTimeout(clear,480);
  });
  for(const name of ['pointerdown','wheel','pointerleave'])art.addEventListener(name,e=>{if(!e.target.closest('#cargoHint'))clear()},{passive:true});
  art.addEventListener('click',e=>{
    if(e.target.closest('#cargoHint'))clear();
    if(e.target.closest('#packagePreview.taskCard')&&e.detail)cardClick={x:e.clientX,y:e.clientY};
  });
  window.addEventListener('keydown',clear);
  // The document's data-go handler moves the clock and saves history first.
  window.addEventListener('click',ev=>{
    const key=ev.target.closest('[data-packet]')?.dataset.packet;
    if(!key)return;
    readParcel(key);
    paintParcel();moveTraffic();keep();
    if(!ev.detail)($('packagePreview').querySelector('.taskNav [data-packet]')||$('taskToggle'))?.focus();
  });
}
