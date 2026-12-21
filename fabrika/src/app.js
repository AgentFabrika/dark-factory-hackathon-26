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
  return new URLSearchParams({e:idx,t:Math.floor(clock),v:mode,...cameraState(),l:planName,...previewState(),...(exploded&&mode==='floor'?{x:1}:{}),...(seat>=0?{r:seat}:{})}).toString();
}
function keep(){
  if(!onScreen)return;
  const hash='#'+state()+(panel?'&p='+panel:'')+(board?'&review='+board:'');
  if(location.hash!==hash)try{history.replaceState(null,'',hash)}catch{}
  if(inDesk)desk.syncAddress(window,hash);
}
function restore(h){
  const q=new URLSearchParams(h.replace(/^#/,''));
  if(!h){q.set('t','7565');q.set('r','0')}
  idx=q.has('e')&&log[+q.get('e')]?+q.get('e'):q.get('play')==='repair'?intro.i:cycles[0].open.i;
  // The main view omits its default layout when mirroring or switching sources.
  // The shared belt is the default here. Preserve explicit layout choices on reload.
  usePlan(q.get('l')||'split',false);loadCamera(q.get('q'));readParcel(q.get('c'));
  const e=log[idx];clock=clamp(+q.get('t')||e.time,e.time,Math.max(e.time,(log[idx+1]?.time??last+1)-1));
  seat=q.has('r')&&roles[+q.get('r')]?+q.get('r'):-1;
  progress=clamp((clock-e.time)/Math.max(1,(log[idx+1]?.time??clock)-e.time),0,1);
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
  const stagesHTML=stages.map((s,i)=>`<button data-stage="${i+1}" data-pin="stage-${i+1}"><code>Stage ${i+1}</code><span>${cycleNames[i]}</span><small></small></button>`).join('');
  $('stagebar').innerHTML=stagesHTML;
  $('laneNames').innerHTML=roles.map((r,i)=>`<button data-seat="${i}" aria-label="Inspect ${r.name}">${r.name}</button>`).join('');
  $('time').min=first;$('time').max=last;
  const pos=t=>100*(t-first)/(last-first);
  $('bars').innerHTML=stages.map((s,i)=>{
    const left=i?pos(log.find(e=>e.s===i+1).time):0;
    const right=i===stages.length-1?100:pos(log.find(e=>e.s===i+2).time);
    return `<span style="left:${left}%;width:${right-left}%"></span><small style="left:${left}%">${i?s.start.slice(0,5):log[0].t.slice(0,5)}</small>`;
  }).join('')+log.map(e=>`<i style="left:${pos(e.time)}%;top:${e.r<0?0:3+e.r*12}px;background:${e.k==='FAIL'||e.k==='FIX'?'var(--coral)':e.k==='COMMIT'?'var(--sub)':'var(--ink)'};${e.r<0?'height:58px':e.k==='FAIL'?'width:6px':''}"></i>`).join('')+
    `<small style="right:0">${log.at(-1).t.slice(0,5)}</small><div class="cursor" id="cursor"></div>`;
}
function floor(){
  return `<div class="plate-top"><div><h1 id="scene"></h1><div id="goal"></div><div id="storyNotice" role="status" aria-live="polite" hidden></div></div>
    <div class="floor-actions"><button id="runTransfer" title="Replay the first assignment and its reply">↺ Dispatch</button><button data-replay="0">Start run</button>
    <button id="showFailure" title="Open the failed load test and follow the fix">Jump to FAIL</button><button id="spread" aria-pressed="false">⤢ Explode</button></div></div>
    <div class="drawing">${drawFloor()}${cameraTools()}</div>
    ${planPanel()}
    <div class="shipping" data-pin="handoff"><aside id="cargoHint" hidden></aside><div id="sequence"></div><div id="waiting"></div></div>`;
}
function overview(){
  return `<div id="diagram" data-pin="brief">
  <h1>What gets patched<br>today?</h1><p class="lead">A fleet has more vulnerable packages than maintenance slots. Every day an upgrade waits, the cost grows. Five agents built a service to decide which upgrades go first.</p>
  <div class="row"><button class="solid" data-replay="0">Start at dispatch &nbsp; →</button>
  <button class="hollow" data-replay="${intro.i}">Watch the repair &nbsp; ↗</button></div>
  <div class="facts">${fields([['BAND · Exposure-10','1 dispatch / 5 agents'],['OpenCode Go','DeepSeek V4.1 Flash · high'],['Service','Python 3.12 · Docker'],['First to last agent message','5 h 08 m 49 s']])}</div></div>`;
}
function summary(){
  return `<h2>Four stages closed</h2><p>Each closing revision passed both checks. Select a stage to see the measured result.</p>`+
    stages.map((s,i)=>clickTo(closeOf(i+1),s.title)).join('')+
    `<button class="link" data-action="diff">Compare the two stage 4 builds ↗</button>`;
}
function measure(s,failed=false){
  const data=failed?failure:s;
  return `<div class="reading" data-pin="latency-${failed?'fail':s.sha}"><div class="row"><small>Peak request</small><small>Limit · 1,000 ms</small></div>
    <div class="big ${failed?'red':'ok'}">${Number(data.peak).toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2})} <em>ms</em></div>
    <div class="meter ${failed?'red':'ok'}"><div style="width:${100*data.peak/1400}%"></div><i></i></div>
    <div class="row"><code>p99 &nbsp;${data.p99} ms</code><code>2 CPUs · 3 GB</code></div></div>`;
}
function drawTime(){
  moveTraffic();
  $('time').value=Math.floor(clock);$('stamp').textContent=stamp(clock)+' UTC';
  $('cursor').style.left=100*(clock-first)/(last-first)+'%';
}
function render(){
  const e=log[idx],art=$('art');
  if(art.dataset.mode!==mode){
    editing=false;
    art.classList.remove('explode');
    art.dataset.mode=mode;art.innerHTML=mode==='floor'?floor():overview();
  }
  art.classList.toggle('explode',exploded);
  if($('spread'))$('spread').setAttribute('aria-pressed',String(exploded));
  all('#laneNames button').forEach((b,i)=>b.classList.toggle('active',i===(seat<0?e.r:seat)));
  all('[data-mode]').forEach(b=>b.classList.toggle('on',b.dataset.mode===mode));
  $('inspect').classList.toggle('on',mode==='floor'&&seat>=0);
  if(seat>=0)document.querySelector('[data-mode=floor]').classList.remove('on');
  all('#stagebar button').forEach((b,i)=>{
    const current=e.s===i+1;b.classList.toggle('on',current);
    b.querySelector('small').textContent=idx>=closeOf(i+1).i?'✓ Closed':current?'In progress':'';
  });
  if(mode==='floor'){
    if($('factory').dataset.angle!==cameraKey())$('factory').outerHTML=drawFloor();
    showTraffic(e);paintCamera();paintParcel();planStatus();hooks.follow?.();recordNotice(e);
  }else{parcel=null;$('packagePreview').hidden=true}
  const detail=$('detail'),same=detail.dataset.station===String(seat)&&detail.dataset.mode===mode;
  const scroll=same?detail.scrollTop:0;
  const html=mode==='overview'?summary():inspectWork(e,seat);
  if(detail.source!==html){
    const focus=detail.contains(document.activeElement)?document.activeElement.dataset:null;
    // Keep the line being read in place when an earlier section grows.
    const top=detail.getBoundingClientRect().top;
    const anchor=scroll&&run&&all('#detail [data-pin]').find(n=>n.getBoundingClientRect().bottom>top+6);
    const before=anchor&&anchor.getBoundingClientRect().top;
    const open=all('#stationSheet details[open][id]').map(n=>n.id);
    const last=detail.dataset.event;
    $('traceReader')?.remove();detail.querySelector('.traceVersion')?.remove();
    $('stationSheet').innerHTML=detail.source=html;
    if(same&&detail.dataset.stage===String(e.s))for(const id of open){if($(id))$(id).open=true}
    if(run&&last!=null&&e.i===Number(last)+1&&motionOK()){
      for(const n of all('.ledgerDone[data-arrival="'+idx+'"]'))n.classList.add('justDone');
    }
    detail.dataset.event=idx;detail.dataset.stage=e.s;
    if(focus){
      const next=all('#detail button').find(b=>['action','seat','go'].some(k=>focus[k]!=null&&b.dataset[k]===focus[k]));
      if(next)next.focus({preventScroll:true});
    }
    if(!scroll&&(!same||last!==String(idx)))settle(document.querySelector('#detail .paperBody'));
    detail.scrollTop=scroll;
    if(anchor){
      const after=all('#detail [data-pin]').find(n=>n.dataset.pin===anchor.dataset.pin);
      if(after)detail.scrollTop+=after.getBoundingClientRect().top-before;
    }
  }
  detail.dataset.station=seat;detail.dataset.mode=mode;
  $('trail').textContent=`${idx+1} / ${log.length}   ·   ${actor(e)}  /  ${e.k}  ${e.h}`;
  $('prev').disabled=!idx;$('next').disabled=idx===log.length-1;
  drawTime();keep();hooks.render?.();
}
function pause(){
  cancelAnimationFrame(run);run=0;previous=0;
  setPlaying(false);keep();hooks.render?.();
}
function openPanel(key){
  if(key==='events')showLog();
  if(key==='sources')$('sources').click();
  if(/^cargo[0-9]+$/.test(key))cargoPanel(+key.slice(5));
  if(['diff','req','trace','ledger'].includes(key)||key==='mandate'&&seat>=0)actions[key]();
}
function go(i,r=-1,v='floor'){
  pause();if($('modal').open)$('modal').close();panel='';
  parcel=null;$('detail').scrollTop=0;
  idx=clamp(i,0,log.length-1);clock=log[idx].time;progress=0;seat=r;mode=v;render();
}
function seek(t){
  clock=clamp(t,first,last);
  const i=log.findLastIndex(e=>e.time<=clock);
  progress=clamp((clock-log[i].time)/Math.max(1,(log[i+1]?.time??clock)-log[i].time),0,1);
  if(i!==idx||mode!=='floor'){idx=i;mode='floor';render()}else drawTime();
}
function tick(now){
  if(previous){
    const dt=Math.min(now-previous,300)/1000;
    if(pace==='story')storyStep(dt);else seek(clock+dt*speed);
  }
  previous=now;
  if(clock>=last)return pause();
  run=requestAnimationFrame(tick);
}
function togglePlay(){
  if(run)return pause();
  if(clock>=last)go(0,0);
  if(mode!=='floor'){mode='floor';render()}
  setPlaying(true);run=requestAnimationFrame(tick);hooks.render?.();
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
  if(!hosted||!onScreen||embedded||document.hidden)return;
  try{
    const response=await fetch('/revision',{cache:'no-store'});
    if(!response.ok||!onScreen)return;
    const v=await response.json();
    if(v.views&&Object.keys(v.views).length)versionsLoaded(v.views);
    else if(v.build!==VER&&/^[a-f0-9]{10}$/.test(v.build)){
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
  follow(){dismissParcel();seat=-1;render()},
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
  $('inspect').onclick=()=>{dismissParcel();mode='floor';seat=seat<0?Math.max(log[idx].r,0):-1;render()};
  $('brand').onclick=()=>{pause();mode='overview';seat=-1;render()};
  $('prev').onclick=()=>go(idx-1,seat);$('next').onclick=()=>go(idx+1,seat);
  $('time').oninput=()=>{pause();dismissParcel();seek(+$('time').value);keep()};
  hooksForFloor();bindCamera();bindLayout();bindHover();
  $('art').addEventListener('click',event=>{
    if(event.target.closest('#showFailure')){
      go(failureEvent.i,4);
      cargoPanel(transfers.findIndex(p=>p.to===0&&p.e===failureEvent));
      return;
    }
    if(!event.target.closest('#runTransfer'))return;
    const opening=cycles[0].open;
    go(opening.i,0);seek(Math.floor(sec(taskPosts.get(opening).at)));keep();
    if(motionOK())togglePlay();
  });
  $('play').onclick=togglePlay;$('events').onclick=showLog;
  $('modal').addEventListener('close',()=>{
    if(!$('modal').open){panel='';keep();hooks.render?.()}
  });
  $('x').onclick=()=>$('modal').close();
  $('progress').onclick=()=>{$('todo').hidden=!$('todo').hidden;$('progress').setAttribute('aria-expanded',String(!$('todo').hidden))};
  $('sources').onclick=()=>modal('Sources / '+VER,`<h2>Exposure · BAND Run 08</h2><p class="lead">One human dispatch, five agents and four stages. A reconstruction of the run on 21 December 2026.</p>
    <h3>What the clock shows</h3><p>${log.length} records from the four stage ledgers, the archive summary and 52 agent commits. Activity shows 1,794 tool calls from the same room, with result times for 1,793 matches. The public view contains only tool categories, times and error flags. Packet details include 59 redacted agent messages from the separate Exposure-10 export. The clock starts at the ledger opening, which precedes the first assignment by 7 seconds. Numbers on boxes identify paired work in the replay. On the shared belt, orange boxes are requests and carbon boxes with orange tape are replies. The four assignment copies leave in sequence for readability. Movement and intake are illustrative. A recorded contract can start work inside a station without a new dispatch. Nudge times are precise to the minute. The FIX timestamp is an upper bound from Git. The final sender is unknown.</p>
    <p>The five lanes run from Conductor to Evaluator in station number order. Story playback compresses long intervals and holds short events. The timer counts down to the recorded reply and includes waiting. SPEC and LOAD carry the build number. The Conductor’s ledger can lag behind the reply until its next commit. The belts show selected handoffs from the role contracts. Package movement illustrates routing. The recorded times come from the archive. Pale ticks indicate commits and dark ticks indicate records. The accent marks activity, the failed check and the repair. Select a station for its trace or a package to inspect its destination. Ledger excerpts are selected from the recorded Git revisions.</p>
    <h3>What can be verified</h3><p>All four closing trees match the archived stage folders. Policy files match their handoffs. Every performance number here comes from the team’s Evaluator. Official scores are unknown.</p>
    <p><code>factory5 · archive ${DATA.archive} · band-run8-2026-12-21<br>README.md · agent-history.bundle · ledger-1…4.md</code></p>
    ${hosted?`<a class="hollow" href="${esc(location.pathname+location.search)}" download="Fabrika.html">Download offline replay ↓</a>`:''}`,'sources');
  document.addEventListener('click',ev=>{
    const el=ev.target.closest('button,[data-seat]');
    if(el?.matches('[data-go],[data-seat],[data-stage],[data-mode],[data-replay]')&&!el.matches('#play')){
      keep();try{history.pushState(null,'',location.hash)}catch{}
    }
    if(!ev.target.closest('#progress,#todo')&&!$('todo').hidden)$('progress').click();
    if(!el)return;
    const d=el.dataset;
    if(d.go!=null){
      const playing=!!run;
      const dest=log[+d.go],recipient=Number(d.packet?.split('.')[1]);
      const focus=d.packet && seat>=0 ?
        (cycle().jobs.find(j=>j.start===dest&&j.r===recipient)?.r??dest.r):-1;
      go(+d.go,focus);
      if(playing&&idx<log.length-1)togglePlay();
    }
    if(d.mode){pause();mode=d.mode;seat=-1;render()}
    if(d.stage){const start=cycles[+d.stage-1].open.i;if(run)replayAt(start);else go(start,0)}
    if(d.seat!=null){dismissParcel();mode='floor';seat=+d.seat;$('detail').scrollTop=0;render()}
    if(d.action)actions[d.action]?.();
    if(el.id==='spread'){exploded=!exploded;render()}
  });
  document.addEventListener('keydown',ev=>{
    if($('pair')?.open||$('modal').open||$('write').open||ev.target.closest('input,textarea,select,[contenteditable]')||ev.altKey||ev.metaKey||ev.ctrlKey)return;
    if(ev.target.matches('.machine')&&['Enter',' '].includes(ev.key)){
      ev.preventDefault();ev.target.dispatchEvent(new MouseEvent('click',{bubbles:true}));return;
    }
    if(ev.key==='Escape'){if(parcel)dismissParcel();else if($('evidence')?.open)$('evidence').open=false;else if(!$('todo').hidden)$('progress').click();else if(seat>=0)actions.follow()}
    if(ev.key==='ArrowRight'||ev.key==='ArrowLeft'){ev.preventDefault();go(idx+(ev.key==='ArrowLeft'?-1:1),seat)}
    if(ev.key===' '&&!ev.target.closest('button,a')){ev.preventDefault();togglePlay()}
  });
}
function start(){
  const replay=new URLSearchParams(location.hash.slice(1)).get('play');
  const auto=!!location.hash&&startPlaying(replay);
  restore(location.hash);bars();bind();
  bindVersions();
  if(hosted&&!embedded){$('progress').textContent='Worklist';refresh();setInterval(refresh,4200)}
  else $('progress').hidden=true;
  const key=new URLSearchParams(location.hash.slice(1)).get('p');
  if(!embedded)hooks.start?.();render();openPanel(key);if(!embedded)hooks.ready?.();
  if(auto&&!panel&&!$('write').open){if(replay==='run')go(0,0);togglePlay()}
}
window.addEventListener('DOMContentLoaded',start);
window.addEventListener('hashchange',()=>{pauseBeforeHash()});
matchMedia('(max-width:589px)').addEventListener('change',render);
function pauseBeforeHash(){
  if(!onScreen)return;
  const h=location.hash;pause();if($('modal').open)$('modal').close();panel='';restore(h);hooks.hash?.(h);render();openPanel(new URLSearchParams(h.slice(1)).get('p'));
  const replay=new URLSearchParams(h.slice(1)).get('play');
  if(replay==='repair'||replay==='run')replayAt(replay==='repair'?intro.i:0);
  else if(replay==='resume'&&!panel&&!run)togglePlay();
}
