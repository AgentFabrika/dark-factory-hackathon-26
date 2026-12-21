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
  const rect=p.node.getBoundingClientRect(),art=$('art').getBoundingClientRect();
  const side=rect.x+rect.width/2>art.x+art.width/2?'left':'right';
  parcel={e:p.e,from:p.from,to:p.to,name:p.name,job:p.job,side};
  paintParcel();moveTraffic();keep();
}
function paintParcel(){
  const box=$('packagePreview');if(!box)return;
  if(parcel&&(parcel.e.s!==cycle().s||!known(parcel.e)))parcel=null;
  for(const t of transfers)t.node.classList.toggle('tracked',t.e===parcel?.e&&t.to===parcel?.to);
  box.hidden=!parcel;
  if(!parcel){box.dataset.key='';return}
  const {e,to,from,name,job,side}=parcel;
  const reply=job?.end,arrived=known(reply);
  const source=cycle().jobs.find(j=>j.end===e)?.start;
  const key=[e.i,to,arrived,side].join('-');
  if(box.dataset.key===key)return;
  box.dataset.key=key;box.dataset.side=side||'right';
  const task={
    'Spec check':'Check the service against the stage requirements.',
    'Load test':'Measure loss and latency under load for this revision.',
    'Contract':'Confirm the work assigned to this station.',
    'Integration':'Add the delivered policy to the service and post a new revision.',
    'Repair build':'Repair the service and send a new build to both checks.',
    'Policy search':'Choose upgrades to reduce loss within the available slots.',
    'Reference build':'Build the service with the starting policy.'
  }[name];
  box.innerHTML=`<div class="row"><small>${name} · ${e.t}</small><button id="closeParcel" aria-label="Close preview">×</button></div>
    <h3>${roles[from].name} → ${roles[to].name}</h3>
    <p>${task||explanation(e)}</p>
    <div class="row"><button class="link" data-go="${e.i}">${e.k} ${e.h||'· Stage '+e.s} ↗</button>
      <button class="link" data-seat="${to}">Inspect ${roles[to].name} ↗</button></div>
    ${reply?`<div class="outcome"><div class="row"><small>${arrived?outcome(reply):'Recorded reply'} · ${reply.t}</small>
      <code>${duration(reply.time-e.time)} total</code></div>
      ${arrived?`<p>${explanation(reply)}</p>`:`<div class="workmeter"><i data-bar="${reply.i}"></i></div>
      <div class="row"><code><span data-since="${e.i}"></span> elapsed</code><code><span data-remaining="${reply.i}"></span> left</code></div>`}
      <button class="solid" data-go="${reply.i}">Jump to reply →</button></div>`:source?`<button class="link" data-go="${source.i}">← Input · ${source.k} ${source.h||source.t}</button>`:''}`;
  $('closeParcel').onclick=dismissParcel;settle(box);
}
