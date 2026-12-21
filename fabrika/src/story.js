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
  setCopy($('stageinfo'),'Exposure   /   Run 08 replay   /   Stage '+e.s+' of 4');
  if(e.i<=cycles[0].open.i)return openingBrief(e);
  if(e.s===1&&e.k==='CONTRACT'&&actor(e)==='Evaluator'){
    setCopy($('scene'),'Evaluator sets scoring rules');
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
  const opening=log[idx]===cycles[0].open;
  const tasks=['','Interface','Inputs','Checks','Scoring'];
  for(const machine of all('#factory .machine')){
    const r=+machine.dataset.seat;
    machine.style.transition=motionOK()?'opacity .24s ease, color .24s ease':'none';
    machine.style.opacity=focus>=0&&!connected.has(r)?'.36':'';
    if(opening&&labels[r][1]?.start===log[idx]){
      labels[r][0]=tasks[r];
      machine.setAttribute('aria-label','Inspect '+roles[r].name+' · '+tasks[r]);
    }
  }
  if(opening)moveTraffic();
  if(seat<0||$('sequence').querySelector('[data-action="follow"]'))return;
  $('sequence').innerHTML='<button class="link" data-action="follow">← All stations</button>';
  const job=nextForStation(seat);
  $('waiting').innerHTML=job?
    `<button class="response" data-go="${job.end.i}"><span>${esc(roles[job.from].name)} → ${esc(roles[seat].name)}</span>
      <code>Reply ${esc(job.end.t)} →</code></button>`:
    `<button class="response" data-action="trace">${esc(roles[seat].name)} · Stage trace ↗</button>`;
}
window.addEventListener('DOMContentLoaded',()=>{
  const previousRender=hooks.render,main=$('main'),detail=$('detail');
  let painted;
  function update(){
    const floor=mode==='floor';
    const wide=floor&&idx<=cycles[0].open.i&&seat<0&&!board;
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
  // Handle only a second station click. The player handles the first click
  // and Escape. Capture handlers already consume drags and annotation clicks.
  $('art').addEventListener('click',ev=>{
    const station=ev.target.closest('.machine[data-seat]');
    if(!station||+station.dataset.seat!==seat||editing)return;
    ev.stopPropagation();
    actions.follow();
  });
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
