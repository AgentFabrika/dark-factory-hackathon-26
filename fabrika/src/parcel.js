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
  if($('traceReader'))closePatch();
  document.querySelector('#detail [data-close-version]')?.click();
  parcel={e:p.e,from:p.from,to:p.to,name:p.name,job:p.job};
  paintParcel();moveTraffic();keep();
  if(innerWidth<=800)$('packagePreview').scrollIntoView({block:'nearest'});
}
// A packet has a fixed reading position. The map tracks its serial and route.
function taskNav(e,to,job){
  const next=job?.end.i===idx&&packetNext(job.end,replyTarget(job,cycle()));
  const back=packetPrevious(e,to);
  return `<div class="taskNav">${back||''}${next||packetNext(e,to,job)}</div>`;
}
function packetBody(e,to,job){
  const a=job&&operation(job),end=job?.end,answer=a?.observed;
  const source=job?e:cycle().jobs.find(j=>j.end===e)?.start;
  const msg=(x,label)=>x&&known(x)&&taskPosts.has(x)?`<button data-post="${x.i}">${label} ↗</button>`:'';
  const description=a?a.brief:receiptText(e);
  const name=a?a.title:{ACCEPT:'Requirements met',PASS:'Load test passed',FAIL:'Load test failed',CONTRACT:'Terms returned',BUILD:'Build submitted',HANDOFF:'Policy delivered',CLOSE:'Stage closed',FIX:'Repair requested',NUDGED:'Reminder sent'}[e.k]||outcome(e);
  const lead=a?msg(e,e.k==='OPEN'?'Read brief':'Read '+outcome(e).toLowerCase()):msg(e,'Read message');
  const other=job?msg(answer,'Read reply'):msg(source,'Read request');
  return `<h3>${esc(name)}</h3>
    ${job?`<div class="workmeter" aria-hidden="true"><i data-bar="${end.i}"></i></div>`:''}
    ${taskNav(e,to,job)}
    <div class="packetActions"><button id="taskToggle" aria-controls="taskInfo" aria-expanded="false">Details</button>${lead}${other}</div>
    <div id="taskInfo" hidden>
      <p>${description}</p>
      ${e.h?`<div class="row">Revision <code>${e.h}</code></div>`:''}
      <div class="row">${e.k==='OPEN'?'Stage opened':'Recorded'} <code>${e.bound?'≤ ':''}${e.t}</code></div>
      ${job&&e.k==='OPEN'&&taskPosts.has(e)?`<div class="row">Brief sent <code>${taskPosts.get(e).at.slice(0,8)}</code></div>`:''}
      ${job?`<div class="row">Recorded reply <code>${end.t}</code></div>
        ${a.due?`<div class="row">Deadline <code>${stamp(a.due)}</code></div>`:''}
        <button data-action="taskRule">What counts as a reply? ↗</button>`:''}
    </div>`;
}
function expandTask(open){
  if(!parcel)return;
  parcel.expanded=open;
  $('taskInfo').hidden=!open;
  $('taskToggle').setAttribute('aria-expanded',String(open));
}
function paintParcel(){
  const box=$('packagePreview');if(!box)return;
  if(parcel&&(parcel.e.s!==cycle().s||!known(parcel.e)))parcel=null;
  const jobInFocus=seat>0&&nextForStation(seat);
  const tracked=parcel||jobInFocus&&{e:jobInFocus.start,to:jobInFocus.r};
  for(const t of transfers){
    const match=t.e===tracked?.e&&t.to===tracked.to;
    t.node.classList.toggle('tracked',match);
    t.belt.classList.toggle('tracked',match);
  }
  box.hidden=!parcel;
  $('inspect').classList.toggle('on',mode==='floor'&&(seat>=0||!!parcel));
  refreshActivity();
  if(!parcel){box.source='';return}
  const {e,to,from,job}=parcel;
  const linked=job||cycle().jobs.find(j=>j.end===e&&j.r===from);
  const number=linked?'#'+workNumber(linked)+'  ':'';
  const heading=number+(job&&e.r===to?roles[to].name+' · In station':roles[from].name+' → '+roles[to].name);
  const html=`<div class="taskRoute">
    <button data-seat="${job?to:from}" title="Inspect ${roles[job?to:from].name}">${heading}</button>
    <button id="closeParcel" aria-label="Close preview">×</button></div>`+packetBody(e,to,job);
  const pin='packet-'+e.i+'-'+to,changed=box.dataset.pin!==pin||!box.source;
  box.dataset.pin=pin;
  if(box.source!==html){
    const focused=box.contains(document.activeElement)?document.activeElement.id:'';
    box.innerHTML=box.source=html;
    $('closeParcel').onclick=dismissParcel;
    bindTaskPosts(box);
    $('taskToggle').onclick=()=>expandTask(!parcel.expanded);
    if(changed){$('detail').scrollTop=0;if(motionOK())box.animate([{opacity:.55},{opacity:1}],{duration:180})}
    else if(focused)$(focused)?.focus({preventScroll:true});
  }
  if($('taskInfo').hidden===!!parcel.expanded)expandTask(!!parcel.expanded);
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
    if(!node||innerWidth<=800||ev.pointerType==='touch'||editing||ev.buttons||parcel||document.body.classList.contains('placing'))return;
    clearTimeout(hide);if(current===node&&(!$('cargoHint').hidden||timer))return;
    clear();current=node;
    timer=setTimeout(()=>{
      if(!node.isConnected||editing||parcel||!$('cargoHint')||node.style.visibility==='hidden')return clear();
      const hint=$('cargoHint'),station=node.matches('.machine');
      hint.dataset.event=idx;
      hint.dataset.pin=station?'hint-station-'+node.dataset.seat:'hint-'+node.dataset.pin;
      if(station){
        hint.innerHTML=stationHint(+node.dataset.seat);
      }else{
        const p=transfers[+node.dataset.cargo];if(!p||p.node!==node)return clear();
        const a=p.job&&operation(p.job);
        hint.innerHTML=`<small>${p.job&&p.e.r===p.to?roles[p.to].name+' · after contract':roles[p.from].name+' → '+roles[p.to].name}</small><b>${a?a.title:p.name}</b>`;
      }
      hint.classList.toggle('stationHint',station);
      hint.hidden=false;
      settle(hint);
    },235);
  });
  art.addEventListener('pointerout',e=>{
    if(!current||current.contains(e.relatedTarget)||e.relatedTarget?.closest?.('#cargoHint'))return;
    clearTimeout(timer);clearTimeout(hide);hide=setTimeout(clear,480);
  });
  for(const name of ['pointerdown','wheel','pointerleave'])art.addEventListener(name,e=>{if(!e.target.closest('#cargoHint'))clear()},{passive:true});
  document.addEventListener('click',e=>{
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
