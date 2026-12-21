const $=id=>document.getElementById(id), all=sel=>Array.from(document.querySelectorAll(sel));
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const {roles,stages,events:log,failure}=DATA;
const hosted=location.protocol.startsWith('http');
const sec=t=>t.split(':').reduce((a,n,i)=>a+Number(n)*[3600,60,1][i],0);
const two=n=>String(n).padStart(2,'0');
const stamp=t=>[Math.floor(t/3600),Math.floor(t%3600/60),Math.floor(t%60)].map(two).join(':');
const tone=k=>['FAIL','FIX'].includes(k)?'red':['ACCEPT','PASS','CLOSE','HANDOFF'].includes(k)?'ok':'';
const actor=e=>roles[e.r]?.name||(e.k==='DISPATCH'?'Human':'Archive');
const first=sec(log[0].t),last=sec(log.at(-1).t);
log.forEach((e,i)=>{e.i=i;e.time=sec(e.t)});
const failureEvent=log.find(e=>e.k==='FAIL');
const closeOf=s=>log.find(e=>e.s===s&&e.k==='CLOSE');
const milestones=log.filter(e=>e.s===failureEvent.s&&['BUILD','ACCEPT','FAIL','FIX','PASS','CLOSE'].includes(e.k))
  .filter((e,i,a)=>a.findIndex(f=>f.h===e.h&&f.k===e.k)===i);
const clamp=(n,a,b)=>Math.max(a,Math.min(n,b));
let idx=failureEvent.i,clock=log[idx].time,seat=-1,mode='floor',speed=120,run=0,previous=0;
let noticeTimer,board='',tasks=null,exploded=false,panel='';
const hooks={};
function toast(s){
  $('toast').textContent=s;$('toast').hidden=false;clearTimeout(noticeTimer);
  noticeTimer=setTimeout(()=>$('toast').hidden=true,3500);
}
function modal(title,html,key=''){
  panel=key;hooks.panel?.();
  pause();$('cap').textContent=title;$('dialogbody').innerHTML=html;
  if(!$('modal').open)$('modal').showModal();$('modal').scrollTop=0;
}
function state(){
  return new URLSearchParams({e:idx,t:Math.floor(clock),v:mode,...(exploded&&mode==='floor'?{x:1}:{}),...(seat>=0?{r:seat}:{})}).toString();
}
function keep(){
  const hash='#'+state()+(panel?'&p='+panel:'')+(board?'&review='+board:'');
  if(location.hash!==hash)try{history.replaceState(null,'',hash)}catch{}
}
function restore(h){
  const q=new URLSearchParams(h.replace(/^#/,''));
  idx=q.has('e')&&log[+q.get('e')]?+q.get('e'):failureEvent.i;
  const e=log[idx];clock=clamp(+q.get('t')||e.time,e.time,Math.max(e.time,(log[idx+1]?.time??last+1)-1));
  seat=q.has('r')&&roles[+q.get('r')]?+q.get('r'):-1;
  exploded=q.get('x')==='1';
  mode=q.get('v')==='overview'?'overview':'floor';
}
const clickTo=(e,label)=>`<button class="jump" data-go="${e.i}" data-pin="jump-${e.i}"><code>${e.bound?'≤ ':''}${e.t}</code><b>${label||actor(e)}</b><span class="tag ${tone(e.k)}">${e.k} ↗</span></button>`;
const fields=rows=>rows.map(([l,v])=>`<div class="row line"><span>${l}</span><code>${v}</code></div>`).join('');
const fileList=files=>files.map(([a,b,p])=>`<div class="line file"><code>${esc(p)}</code><code><span class="ok">+${a}</span> <span class="red">−${b}</span></code></div>`).join('');
function explanation(e){
  if(e.d)return esc(e.d);
  switch(e.k){
    case 'CONTRACT':return actor(e)+' records its part of the stage contract. '+roles[e.r].desc;
    case 'HANDOFF':return 'The Optimizer hands policy.py to the Builder. Its contents match the file in the closing build.';
    case 'BUILD':return e.h===stages[e.s-1].sha?'The Builder posts the optimized service for both checks.':'The Builder posts the service with the reference policy for both checks.';
    case 'ACCEPT':return 'The Verifier confirms the build meets the specification. The Evaluator checks the objective and load limits separately.';
    case 'FAIL':return 'The Verifier accepted this build. On a 180-day workload, the Evaluator found that GET /exposures took longer than one second.';
    case 'PASS':return 'The Evaluator passes the build on the objective, latency and consistency checks.';
    case 'NUDGED':return 'The Conductor asks for the overdue '+(e.h.startsWith('202ab30')?'build from the Builder.':'verdict from the Evaluator.');
    default:return '';
  }
}
function bars(){
  const stagesHTML=stages.map((s,i)=>`<button data-stage="${i+1}" data-pin="stage-${i+1}"><code>${two(i+1)}</code>${s.title}<small></small></button>`).join('');
  $('stagebar').innerHTML=stagesHTML;
  $('time').min=first;$('time').max=last;
  const pos=t=>100*(t-first)/(last-first);
  $('bars').innerHTML=stages.map((s,i)=>{
    const left=i?pos(log.find(e=>e.s===i+1).time):0;
    const right=i===stages.length-1?100:pos(log.find(e=>e.s===i+2).time);
    return `<span style="left:${left}%;width:${right-left}%"></span><small style="left:${left}%">${i?s.start.slice(0,5):log[0].t.slice(0,5)}</small>`;
  }).join('')+log.map(e=>`<i style="left:${pos(e.time)}%;top:${e.r<0?0:2+e.r*8}px;background:${e.k==='FAIL'||e.k==='FIX'?'var(--coral)':e.k==='COMMIT'?'#71908a':'var(--ink)'};${e.r<0?'height:40px':e.k==='FAIL'?'width:6px':''}"></i>`).join('')+
    `<small style="right:0">${log.at(-1).t.slice(0,5)}</small><div class="cursor" id="cursor"></div>`;
}
function floor(){
  return `<div class="plate-top"><div><small>Exposure &nbsp; / &nbsp; BAND RUN 08</small><h1>Factory floor</h1></div>
    <button id="spread" class="hollow" aria-pressed="false">⤢ &nbsp; Explode</button></div>
    <div class="drawing">${drawFloor()}</div>
    <div class="plate-bottom"><small>FIG. 01 &nbsp; / &nbsp; Select a station to inspect</small><code>5 seats &nbsp;·&nbsp; 52 commits</code></div>`;
}
function overview(){
  return `<div id="diagram" data-pin="brief"><small>Memory Leak &nbsp; / &nbsp; EXPOSURE &nbsp; / &nbsp; RUN 08</small>
  <h1>What gets patched<br>today?</h1><p class="lead">A fleet has more vulnerable packages than maintenance slots. Every day an upgrade waits, the cost grows. Five agents built a service to decide which upgrades go first.</p>
  <div class="row"><button class="solid" data-go="0">Start at dispatch &nbsp; →</button>
  <button class="hollow" data-go="${failureEvent.i}">See the failed load test &nbsp; ↗</button></div>
  <div class="facts">${fields([['BAND · Exposure-10','1 dispatch / 5 agents'],['OpenCode Go','DeepSeek V4.1 Flash · high'],['Service','Python 3.12 · Docker'],['First to last agent message','5 h 08 m 49 s']])}</div></div>`;
}
function summary(){
  return `<small>Run 08 &nbsp; / &nbsp; 21 Dec 2026</small><h2>Four stages closed</h2><p>Each closing revision passed both checks. Select a stage to see the measured result.</p>`+
    stages.map((s,i)=>clickTo(closeOf(i+1),s.title)).join('')+
    `<p class="meta">Evaluator measurements · team archive</p><button class="link" data-action="diff">Compare the two stage 4 builds ↗</button>`;
}
function seatPanel(e){
  const r=roles[seat],items=log.filter(a=>a.r===seat&&a.s===e.s),recent=items.filter(a=>a.i<=idx).at(-1);
  return `<div class="row"><small>Station ${two(seat+1)} / ${r.job}</small><button class="link" data-action="follow">← Event</button></div>
    <h2>${r.name}</h2><p class="lead">${r.desc}</p>
    <button class="hollow" data-action="mandate" data-pin="mandate-${seat}">Read mandate ↗</button>
    <p class="meta">Entire run · ${r.calls} tool calls · ${log.filter(a=>a.r===seat&&a.k==='COMMIT').length} commits</p>
    <div class="line"><small>Stage ${two(e.s)} · latest by ${stamp(clock)}</small></div>
    ${recent?clickTo(recent)+`<p>${explanation(recent)}</p>`:'<p>No record from this station yet.</p>'}
    <p class="meta">All stage records</p>${items.map(a=>clickTo(a,a.h||'—')).join('')}`;
}
function measure(s,failed=false){
  const data=failed?failure:s;
  return `<div class="reading" data-pin="latency-${failed?'fail':s.sha}"><div class="row"><small>Peak request</small><small>Limit · 1,000 ms</small></div>
    <div class="big ${failed?'red':'ok'}">${Number(data.peak).toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2})} <em>ms</em></div>
    <div class="meter ${failed?'red':'ok'}"><div style="width:${100*data.peak/1400}%"></div><i></i></div>
    <div class="row"><code>p99 &nbsp;${data.p99} ms</code><code>2 CPUs · 3 GB</code></div></div>`;
}
function eventPanel(e){
  const s=stages[e.s-1],failed=e.k==='FAIL',final=e.h===s.sha&&['PASS','CLOSE','END'].includes(e.k);
  const commit=log.find(a=>a.k==='COMMIT'&&a.h===e.h);
  const linked=milestones.filter(a=>a.i>idx)[0];
  const title=failed?'Too slow under load':e.k==='CLOSE'?s.title:e.k==='END'?'All stages closed':e.k==='FIX'?'One repair round':e.k==='DISPATCH'?'A single dispatch':actor(e);
  return `<div class="row"><small>Stage ${two(e.s)} &nbsp; / &nbsp; ${e.bound?'by ':''}${e.t} UTC</small>
    <span class="verdict ${tone(e.k)}">${e.k}</span></div>
    <h2>${title}</h2><p class="lead">${explanation(e)}</p>
    ${failed||final?measure(s,failed):''}
    ${e.files?fileList(e.files):''}
    ${e.k==='HANDOFF'?fields([['policy.py · Git blob',s.blob]]):''}
    ${e.r>=0?`<button class="jump" data-seat="${e.r}" data-pin="station-link"><small>Station</small><span>${actor(e)} ↗</span></button>`:''}
    ${commit?`<button class="jump" data-go="${commit.i}" data-pin="revision-link"><small>Git commit</small><span><code>${e.h}</code> ↗</span></button>`:''}
    ${e.s===failureEvent.s&&linked?`<button class="solid advance" data-go="${linked.i}">Next &nbsp; / &nbsp; ${actor(linked)} · ${linked.k} &nbsp; →</button>`:''}
    ${e.s===failureEvent.s?'<button class="link" data-action="diff">Compare builds ↗</button>':''}
    ${final?`<p class="meta">Mean loss reduction vs. starting policy</p>${fields(s.gains.map(([k,v])=>[k.replace('_',' '),v+'%']))}<p>${s.checks} shipped checks passed.</p>`:''}
    <button class="link" data-action="req">Stage requirements ↗</button>
    <p class="meta source">${esc(e.src)}${e.bound?' · FIX recorded by this time':''}${e.k==='NUDGED'?' · minute precision':''}</p>`;
}
function drawTime(){
  $('time').value=Math.floor(clock);$('stamp').textContent=stamp(clock)+' UTC';
  $('cursor').style.left=100*(clock-first)/(last-first)+'%';
}
function render(){
  const e=log[idx],art=$('art');
  if(art.dataset.mode!==mode){
    art.classList.remove('explode');
    art.dataset.mode=mode;art.innerHTML=mode==='floor'?floor():overview();
  }
  art.classList.toggle('explode',exploded);
  if($('spread'))$('spread').setAttribute('aria-pressed',String(exploded));
  all('[data-mode]').forEach(b=>b.classList.toggle('on',b.dataset.mode===mode));
  $('inspect').classList.toggle('on',mode==='floor'&&seat>=0);
  all('#stagebar button').forEach((b,i)=>{
    const current=e.s===i+1;b.classList.toggle('on',current);
    b.querySelector('small').textContent=idx>=closeOf(i+1).i?'✓ Closed':current?'In progress':'';
  });
  all('.machine').forEach((g,i)=>{
    const recent=log.slice(0,idx+1).reverse().find(a=>a.r===i&&a.s===e.s);
    g.classList.toggle('selected',i===(seat<0?e.r:seat));
    g.classList.toggle('alarm',recent?.k==='FAIL'||recent?.k==='FIX');
    g.setAttribute('aria-pressed',String(i===seat));
    $('state'+i).textContent=recent?recent.k+(innerWidth<590?'':' · '+recent.t.slice(0,5)):'—';
  });
  $('detail').innerHTML=mode==='overview'?summary():seat>=0?seatPanel(e):eventPanel(e);
  $('detail').scrollTop=0;
  $('trail').textContent=`${idx+1} / ${log.length}   ·   ${actor(e)}  /  ${e.k}  ${e.h}`;
  $('prev').disabled=!idx;$('next').disabled=idx===log.length-1;
  drawTime();keep();hooks.render?.();
}
function pause(){
  cancelAnimationFrame(run);run=0;previous=0;$('play').textContent='▶';
  $('play').setAttribute('aria-label','Play replay');keep();
}
function openPanel(key){
  if(key==='events')showLog();
  if(key==='sources')$('sources').click();
  if(['diff','req'].includes(key)||key==='mandate'&&seat>=0)actions[key]();
}
function go(i,r=-1,v='floor'){
  pause();if($('modal').open)$('modal').close();panel='';
  idx=clamp(i,0,log.length-1);clock=log[idx].time;seat=r;mode=v;render();
}
function seek(t){
  clock=clamp(t,first,last);
  const i=log.findLastIndex(e=>e.time<=clock);
  if(i!==idx||mode!=='floor'){idx=i;mode='floor';render()}else drawTime();
}
function tick(now){
  if(previous)seek(clock+Math.min(now-previous,300)*speed/1000);
  previous=now;
  if(clock>=last)return pause();
  run=requestAnimationFrame(tick);
}
function togglePlay(){
  if(run)return pause();
  if(clock>=last)go(0);
  if(mode!=='floor'){mode='floor';render()}
  $('play').textContent='Ⅱ';$('play').setAttribute('aria-label','Pause replay');run=requestAnimationFrame(tick);
}
function worklist(data){
  if(!data)return;
  tasks=data;
  $('progress').textContent='Worklist · '+data.done.length+'/'+Object.values(data).flat().length;
  $('todo').innerHTML=`<div class="row"><small>Fabrika v0</small><code>${VER}</code></div>`+
    [['doing','In progress','●'],['next','Next','○'],['done','Done','✓']].map(([k,title,mark])=>
    data[k].length?`<h3>${title}</h3>`+data[k].map(a=>`<div class="line"><i class="${k==='done'?'ok':'red'}">${mark}</i>${esc(a)}</div>`).join(''):'').join('');
}
async function refresh(){
  if(!hosted||document.hidden)return;
  try{
    const response=await fetch('/revision',{cache:'no-store'});
    if(!response.ok)return;
    const v=await response.json();
    if(v.build!==VER&&/^[a-f0-9]{10}$/.test(v.build)){
      keep();if(hooks.save&&!hooks.save())return;
      location.reload();return;
    }
    if(JSON.stringify(v.tasks)!==JSON.stringify(tasks))worklist(v.tasks);
  }catch{}
}
function showLog(){
  modal('Run 08 / '+log.length+' records · UTC',log.map(e=>`<button class="ev ${idx===e.i?'here':''}" data-go="${e.i}">
    <code>${e.bound?'≤':''}${e.t}</code><small>${two(e.s)}</small><b>${actor(e)}</b><div class="tag ${tone(e.k)}">${e.k}</div>
    <span>${e.h||esc(e.src)}</span></button>`).join(''),'events');
  $('modal').scrollTop=Math.max(0,document.querySelector('.here').offsetTop-$('modal').clientHeight/2);
}
const actions={
  follow(){pause();seat=-1;render()},
  mandate(){
    const r=roles[seat];
    modal(r.name+' / mandate excerpts',`<p class="lead">${esc(r.intro)}</p>`+
      r.mandate.map(([h,b])=>`<h3>${esc(h)}</h3><p class="bodytext">${esc(b)}</p>`).join('')+
      `<small>factory5 / mandates / ${r.name.toLowerCase()}.md</small>`,'mandate');
  },
  req(){
    const s=stages[log[idx].s-1];
    modal('Stage '+log[idx].s+' / '+s.title,`<p class="lead">${s.desc}</p>`+s.req.map(a=>`<p class="line">${esc(a)}</p>`).join(''),'req');
  },
  diff(){
    const s=stages[failureEvent.s-1];
    modal('Stage 04 / Repair history',`<h2>Same checks, different questions</h2>
      <p class="lead">The Verifier checked the specification. The Evaluator ran the service at maximum volume for 180 simulated days. A single request over 1,000 ms failed the load test.</p>
      <div class="compare"><div><code>${failureEvent.h} · FAIL</code>${measure(s,true)}</div><div><code>${s.sha} · PASS</code>${measure(s)}</div></div>
      <h3>Three files changed</h3>${fileList(DATA.delta)}
      <p>History replay became incremental, the service cached past results and the active policy switched from reference to optimized. These measurements cannot isolate the gain from any one change. The policy module itself was identical in both trees.</p>
      <p>17 simulations in the final evaluation. The times below come from the ledger. The ledger commit gives the latest possible time for the FIX request.</p>`+
      milestones.map(a=>clickTo(a,actor(a)+' · '+a.h)).join(''),'diff');
  }
};
function bind(){
  $('modes').innerHTML='<button data-mode="overview">Overview</button><button data-mode="floor">Factory</button><button id="inspect">Inspect</button>';
  $('inspect').onclick=()=>{pause();mode='floor';seat=seat<0?Math.max(log[idx].r,0):-1;render()};
  $('brand').onclick=()=>{pause();mode='overview';seat=-1;render()};
  $('prev').onclick=()=>go(idx-1,seat);$('next').onclick=()=>go(idx+1,seat);
  $('time').oninput=()=>{pause();seek(+$('time').value);keep()};
  $('speed').onclick=()=>{speed=({30:60,60:120,120:300,300:600,600:30})[speed];$('speed').textContent=speed+'×'};
  $('play').onclick=togglePlay;$('events').onclick=showLog;
  $('modal').addEventListener('close',()=>{
    if(!$('modal').open){panel='';keep();hooks.render?.()}
  });
  $('x').onclick=()=>$('modal').close();
  $('progress').onclick=()=>{$('todo').hidden=!$('todo').hidden;$('progress').setAttribute('aria-expanded',String(!$('todo').hidden))};
  $('sources').onclick=()=>modal('Sources / '+VER,`<h2>Exposure · BAND Run 08</h2><p class="lead">One human dispatch, five agents and four stages. A reconstruction of the run on 21 December 2026.</p>
    <h3>What the clock shows</h3><p>${log.length} records from the four stage ledgers, the archive summary and 52 agent commits. The full BAND room is absent from the source revision. Nudge times are precise to the minute. The FIX timestamp is an upper bound from Git. The final sender is unknown.</p>
    <p>Each lane is one station in number order. Pale ticks indicate commits and dark ticks indicate records. Red marks the failed check and repair. The floor is a schematic. Each station shows its most recent record in this stage.</p>
    <h3>What can be verified</h3><p>All four closing trees match the archived stage folders. Policy files match their handoffs. Every performance number here comes from the team’s Evaluator. Official scores are unknown.</p>
    <p><code>factory5 · archive ${DATA.archive} · band-run8-2026-12-21<br>README.md · agent-history.bundle · ledger-1…4.md</code></p>
    ${hosted?'<a class="hollow" href="/Fabrika.html" download="Fabrika.html">Download offline replay ↓</a>':''}`,'sources');
  document.addEventListener('click',ev=>{
    const el=ev.target.closest('button,[data-seat]');
    if(!ev.target.closest('#progress,#todo')&&!$('todo').hidden)$('progress').click();
    if(!el)return;
    const d=el.dataset;
    if(d.go!=null)go(+d.go);
    if(d.mode){pause();mode=d.mode;seat=-1;render()}
    if(d.stage)go(closeOf(+d.stage).i);
    if(d.seat!=null){pause();mode='floor';seat=+d.seat;render()}
    if(d.action)actions[d.action]?.();
    if(el.id==='spread'){exploded=!exploded;render()}
  });
  document.addEventListener('keydown',ev=>{
    if($('modal').open||$('write').open||ev.target.closest('input,textarea,select,[contenteditable]')||ev.altKey||ev.metaKey||ev.ctrlKey)return;
    if(ev.target.matches('.machine')&&['Enter',' '].includes(ev.key)){
      ev.preventDefault();ev.target.dispatchEvent(new MouseEvent('click',{bubbles:true}));return;
    }
    if(ev.key==='Escape'){if(!$('todo').hidden)$('progress').click();else if(seat>=0)actions.follow()}
    if(ev.key==='ArrowRight'||ev.key==='ArrowLeft'){ev.preventDefault();go(idx+(ev.key==='ArrowLeft'?-1:1),seat)}
    if(ev.key===' '&&!ev.target.closest('button,a')){ev.preventDefault();togglePlay()}
  });
}
function start(){
  restore(location.hash);bars();bind();
  if(hosted){$('progress').textContent='Worklist';refresh();setInterval(refresh,9000)}
  else $('progress').hidden=true;
  const key=new URLSearchParams(location.hash.slice(1)).get('p');
  hooks.start?.();render();openPanel(key);hooks.ready?.();
}
window.addEventListener('DOMContentLoaded',start);
window.addEventListener('hashchange',()=>{pauseBeforeHash()});
matchMedia('(max-width:589px)').addEventListener('change',render);
function pauseBeforeHash(){
  const h=location.hash;pause();if($('modal').open)$('modal').close();panel='';restore(h);hooks.hash?.(h);render();openPanel(new URLSearchParams(h.slice(1)).get('p'));
}
