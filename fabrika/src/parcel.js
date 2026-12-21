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
  box.dataset.key=key;box.dataset.side=side||(ground(origins[to])[0]>camera.x?'left':'right');
  const a=job&&operation(job),own=job&&e.r===to;
  box.dataset.pin='packet-'+e.i+'-'+to;
  box.innerHTML=`<div class="row"><small>${own?roles[to].name+' · after contract':roles[from].name+' → '+roles[to].name}</small><button id="closeParcel" aria-label="Close preview">×</button></div>
    <h3>${a?a.title:outcome(e)}</h3><p>${a?a.brief:receiptText(e)}</p>
    <div class="row"><button class="link" data-go="${e.i}">${a?a.input:e.k} · ${a?a.basis:e.h||'Stage '+e.s} ↗</button>
      <button class="link" data-seat="${to}">Inspect ${roles[to].name} ↗</button></div>
    ${reply?`<div class="outcome"><div class="row"><small>${arrived?'Output':'Expected output'}</small>
      <b>${arrived?a.observed.k:a.expected}</b></div>
      ${arrived?`<p>${receiptText(reply)}</p><code>${reply.t} UTC · ${e.bound?'≥ ':''}${duration(reply.time-e.time)} total</code>`:
        `${contractTiming(job,a)}<div class="workmeter"><i data-bar="${reply.i}"></i></div>
        <div class="row"><code><span data-since="${e.i}"></span> ${e.bound?'since log':'elapsed'}</code><code><span data-remaining="${reply.i}"></span> left</code></div>`}
      <button class="solid" data-go="${reply.i}">Jump to reply →</button></div>`:source?`<button class="link" data-go="${source.i}">← Input · ${source.k} ${source.h||source.t}</button>`:''}`;
  $('closeParcel').onclick=dismissParcel;settle(box);
}

function bindHover(){
  const art=$('art');
  let timer=0,hide=0,current=null;
  function clear(){
    clearTimeout(timer);clearTimeout(hide);current=null;
    if($('cargoHint'))$('cargoHint').hidden=true;
  }
  art.addEventListener('pointerover',ev=>{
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
          <span>${a?a.brief:receiptText(p.e)}</span>${a?`<code>${a.input} → ${a.expected} · ${p.job.end.t}</code>`:''}`;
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
  art.addEventListener('click',e=>{if(e.target.closest('#cargoHint'))clear()});
  window.addEventListener('keydown',clear);
}
