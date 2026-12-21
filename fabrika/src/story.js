function startPlaying(replay){
  return (!location.hash||['repair','run','resume'].includes(replay))&&!embedded&&motionOK()&&!options.has('agents');
}
function headline(e){
  if(policyGate()&&!known(cycle().handoff))return 'Waiting for the optimized policy';
  const current=currentBuild();
  return {
    OPEN:'Conductor assigns the work',
    CONTRACT:actor(e)+' sets its terms',HANDOFF:'Optimizer delivers the policy',
    BUILD:e.i===current?.e.i?'One build, two checks':'Builder adds the repair note',
    ACCEPT:'Spec passed. Load test pending.',
    FAIL:'Load test exceeds 1 second',FIX:'Conductor sends it back',
    PASS:e.h===stages[e.s-1].sha?'Both checks passed':current?.e.h!==e.h?'Earlier build passed':'Waiting for the new policy',
    CLOSE:'Stage '+e.s+' sealed',END:'Four stages delivered',
    NUDGED:'Conductor requests an update',
    COMMIT:e.book?'Conductor updates the ledger':e.r===0?'The next stage inherits the code':e.h==='3c8e37e8'?'Builder commits the repair':actor(e)+' commits changes'
  }[e.k];
}
// Run 08 starts with a dispatch, a ledger commit and the first assignment.
// The commit and OPEN share a timestamp, so follow record order, not the clock.
function openingBrief(e){
  const next=log[e.i+1],goal=$('goal');
  const brief={
    DISPATCH:'Build a service to pick upgrades for today’s limited maintenance slots.',
    COMMIT:'<b>Conductor</b> opens the ledger for the daily patch plan.',
    OPEN:'Maintenance time is limited. Conductor sends the same brief to four stations.'
  }[e.k];
  const action={COMMIT:'opens the ledger',OPEN:'assigns four tasks',CONTRACT:'sets scoring rules'}[next.k];
  const copy=brief+'<br><code>NEXT '+esc(next.t)+'</code> · <b>'+esc(actor(next))+'</b> '+action+'.';
  setCopy($('scene'),'Which patches cut the most risk?');
  if(goal.innerHTML!==copy){goal.innerHTML=copy;settle(goal)}
}
function storyTitle(e){
  if(e.i<=cycles[0].open.i)return openingBrief(e);
  if(e.s===1&&e.k==='CONTRACT'&&actor(e)==='Evaluator'){
    setCopy($('scene'),'Evaluator sets scoring rules');
    if(seat===e.r)return setCopy($('goal'),'The contract defines what the planner knows, which upgrades it can choose and how to score a plan. Load testing comes later.');
    return setCopy($('goal'),'The first reply defines how to judge a patch plan. Load testing waits for a build.');
  }
  setCopy($('scene'),headline(e));
  setCopy($('goal'),['Pick the upgrades that reduce risk within today’s maintenance slots.',
    'Group shared upgrades and show fleet status in a browser.',
    'Resolve dependencies and reconstruct earlier exposure.',
    'Reconcile late reports, corrections and missed upgrades.'][e.s-1]);
}
// Reuse the player's station selection. Each camera turn also rebuilds the
// transfers and their SVG elements, even when the record hasn't changed.
function storyFocus(){
  const focus=editing?-1:seat;
  const connected=new Set([focus]);
  const belts=$('belts').children,ports=$('ports').children;
  if(focus>=0)transfers.forEach(({from,to,node},i)=>{
    if(from===focus||to===focus){
      connected.add(from);connected.add(to);
      return;
    }
    // Keep the original transfer indices for motion and packet inspection.
    for(const part of [belts[i],ports[2*i],ports[2*i+1],node]){
      if(part)part.style.display='none';
    }
  });
  for(const dock of all('.rearIntake'))dock.style.display=transfers[+dock.dataset.transfer]?.node.style.display||'';
  const opening=log[idx]===cycles[0].open;
  const tasks=['','Interface','Inputs','Checks','Scoring'];
  for(const machine of all('#factory .machine')){
    const r=+machine.dataset.seat;
    machine.style.transition=motionOK()?'opacity .24s ease, color .24s ease':'none';
    machine.style.opacity='';
    machine.classList.toggle('muted',focus>=0&&!connected.has(r));
    machine.classList.toggle('context',focus>=0&&focus!==r);
    if(opening&&labels[r][1]?.start===log[idx]){
      labels[r][0]=tasks[r];
      machine.setAttribute('aria-label','Inspect '+roles[r].name+' · '+tasks[r]);
    }
  }
  moveTraffic();
  if(seat<0||$('sequence').querySelector('[data-action="follow"]'))return;
  $('sequence').innerHTML='<button class="link" data-action="follow">← All stations</button>';
  // Show the return at its own record. The station panel keeps the next job.
  const e=log[idx],job=nextForStation(seat);
  if(e.k==='CONTRACT'&&e.r===seat&&(!job||!!taskPosts.get(e))){
    const i=transfers.findIndex(t=>t.e===e&&t.from===seat&&t.to===0&&!t.job);
    if(i>=0){
      $('waiting').innerHTML=`<button class="response" data-cargo="${i}"><span>${esc(actor(e))} → ${esc(roles[transfers[i].to].name)}</span>
        <code>${esc(e.k)} ${esc(e.t)} ↗</code></button>`;
      return;
    }
  }
  $('waiting').innerHTML=job?
    `<button class="response" data-go="${job.end.i}"><span>${esc(roles[job.from].name)} → ${esc(roles[seat].name)}</span>
      <code>Reply ${esc(job.end.t)} →</code></button>`:
    `<button class="response" data-action="trace">${esc(roles[seat].name)} · Stage trace ↗</button>`;
}
function readStoryReply(ev){
  const cargo=ev.target.closest('[data-cargo]');
  let e;
  if(cargo){
    const packet=transfers[+cargo.dataset.cargo];
    // Builder and Optimizer start new work on the same record. Only
    // the outgoing packet carries their answer to Conductor.
    if(!packet||packet.job||packet.from!==packet.e.r||packet.to!==0)return false;
    e=packet.e;
  }else if(ev.target.closest('#sequence .packet')){
    e=log[idx];
  }else{
    const link=ev.target.closest('#detail .trace-row, #detail .stationWork .link[data-go], #packagePreview .link[data-go]');
    if(!link)return false;
    e=log[+link.dataset.go];
  }
  if(e?.k!=='CONTRACT'||!taskPosts.get(e))return false;
  ev.preventDefault();ev.stopPropagation();
  readTaskPost(e,{e,to:0});
  return true;
}
window.addEventListener('DOMContentLoaded',()=>{
  const previousRender=hooks.render,main=$('main'),detail=$('detail');
  let painted;
  function update(){
    const floor=mode==='floor';
    const wide=floor&&idx<cycles[0].open.i&&seat<0&&!board;
    if(detail.hidden!==wide){
      main.style.transition=painted&&motionOK()?'grid-template-columns .42s cubic-bezier(.22,.76,.22,1)':'';
      main.style.gridTemplateColumns=wide?'minmax(0,1fr) 0px':'';
      detail.hidden=wide;
    }
    if(!floor||painted===transfers)return;
    painted=transfers;
    storyFocus();
  }
  hooks.render=()=>{previousRender?.();update()};
  // The default record jump clears the seat. Use the player's focused
  // jump for links in the floor, station panel and its trace instead.
  function stationClick(ev){
    if(mode!=='floor'||editing)return;
    if(readStoryReply(ev)||seat<0)return;
    const jump=ev.target.closest('button[data-go]');
    if(jump?.dataset.packet)return;
    if(jump){
      ev.stopPropagation();
      const playing=!!run;
      keep();try{history.pushState(null,'',location.hash)}catch{}
      go(+jump.dataset.go,seat);
      // On a narrow screen the reply button can sit a full screen below the route.
      const art=$('art'),record=log[idx];
      if(art.getBoundingClientRect().top<0&&cycle().jobs.some(j=>j.r===seat&&(j.end===record||j.start===record))){
        art.scrollIntoView({block:'start'});
      }
      if(playing&&idx<log.length-1)togglePlay();
      return;
    }
    const station=ev.target.closest('.machine[data-seat]');
    if(!station||+station.dataset.seat!==seat)return;
    ev.stopPropagation();
    actions.follow();
  }
  // SVG packets also have a keyboard shortcut handled in document capture.
  window.addEventListener('keydown',ev=>{
    if(!editing&&ev.target.matches?.('.cargo')&&['Enter',' '].includes(ev.key))readStoryReply(ev);
  },true);
  main.addEventListener('click',stationClick);
  $('dialogbody').addEventListener('click',stationClick);
  update();
},{once:true});
function storyTime(e){
  const next=log[e.i+1];if(!next)return 0;
  const dt=next.time-e.time;
  if(!dt)return e.book?3.8:2.4;
  return clamp(dt/54,['ACCEPT','FAIL','PASS','FIX','BUILD','OPEN','HANDOFF'].includes(e.k)?8:5,22);
}
function storyStep(dt){
  const e=log[idx],next=log[idx+1];
  if(!next)return;
  progress+=dt/storyTime(e);
  if(progress>=1){
    progress=0;idx++;clock=next.time;render();
  }else{clock=e.time+progress*(next.time-e.time);drawTime()}
}
function replayAt(i){
  go(i);togglePlay();
}


// A single notice in the headline's reserved space. It cannot cover the floor.
let storyNoticeTimer;
function recordNotice(e){
  const spot=$('storyNotice');if(!spot||spot.dataset.record===String(idx))return;
  spot.dataset.record=idx;clearTimeout(storyNoticeTimer);
  const c=cycle(),s=stages[e.s-1],peak=e===failureEvent?failure.peak:e.h===s.sha?s.peak:null;
  const copy={
    OPEN:'Conductor → 4 stations',
    CONTRACT:actor(e)+' → Conductor',
    HANDOFF:'policy.py → Builder · '+e.h,
    BUILD:e.h+' → Verifier & Evaluator',
    FAIL:e.h+' · '+Number(peak).toLocaleString('en-US')+' ms',
    PASS:e.h+(peak?' · '+Number(peak).toFixed(2)+' ms under load':' · Load test passed'),
    FIX:'Conductor → Builder · '+e.h,
    ACCEPT:e.h+' · Verifier accepted the build',
    NUDGED:'Conductor → '+roles[routes(e)[0]??4].name,
    CLOSE:'Stage '+c.s+' · '+e.h
  }[e.k];
  const hide=()=>{
    if(!spot.isConnected||spot.dataset.record!==String(e.i))return;
    spot.hidden=true;$('goal').hidden=false;
  };
  if(!copy){hide();return}
  spot.innerHTML=`<button class="openNotice" title="Inspect this event"><b>${e.k==='OPEN'?'ASSIGN':e.k}</b><span>${esc(copy)} ↗</span></button><button class="dismissNotice" aria-label="Dismiss event">×</button>`;
  $('goal').hidden=true;spot.hidden=false;
  spot.querySelector('.dismissNotice').onclick=hide;
  spot.querySelector('.openNotice').onclick=()=>{
    const i=transfers.findIndex(p=>p.e===e&&p.from===e.r&&(seat<0||p.from===seat||p.to===seat)&&(!p.job||p.e.k!=='CONTRACT'));
    if(e.k==='OPEN'||i<0){
      if(seat!==e.r){dismissParcel();seat=e.r;render()}
      if(e.k==='OPEN')return;
    }
    const k=i>=0?i:transfers.findIndex(p=>p.e===e&&p.from===e.r&&!p.job);
    if(k>=0)cargoPanel(k);
    else if(taskPosts.has(e))readTaskPost(e,{e,to:0});
    else actions.trace();
  };
  if(motionOK())spot.animate([{opacity:.1,transform:'translateY(4px)'},{opacity:1,transform:'none'}],{duration:260,easing:'ease-out'});
  if(run)storyNoticeTimer=setTimeout(()=>{
    if(!run||spot.matches(':focus-within,:hover')||!spot.isConnected||spot.dataset.record!==String(e.i))return;
    if(!motionOK())return hide();
    spot.animate([{opacity:1},{opacity:0}],{duration:210}).onfinish=()=>{hide();settle($('goal'))};
  },6000);
}
