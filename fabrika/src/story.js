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
  // The reply packet links back to its input. Keep any new job's own reply link.
  const e=log[idx],job=nextForStation(seat);
  if(!job&&e.k==='CONTRACT'&&e.r===seat){
    const i=transfers.findIndex(t=>t.e===e&&t.from===seat&&!t.job);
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
  const e=log[idx];
  if(DATA.archive!=='05848bb'||e.s!==1||e.k!=='CONTRACT'||
     actor(e)!=='Evaluator'||e.t!==storyReplyTime.slice(0,8))return false;
  const cargo=ev.target.closest('[data-cargo]');
  if(cargo){
    const packet=transfers[+cargo.dataset.cargo];
    if(packet?.e!==e||packet.from!==e.r||packet.to!==0||packet.job)return false;
  }else{
    const link=ev.target.closest('#detail .trace-row, #packagePreview .link[data-go]');
    if(!link||+link.dataset.go!==idx)return false;
  }
  ev.preventDefault();
  ev.stopPropagation();
  // The standard dialog pauses the replay without changing the selected station.
  const text=esc(storyReplyText).replace(/^([A-Za-z ]+:) /gm,'<b style="display:inline-block;padding-top:.8em">$1</b> ');
  modal('BAND / Run 08 / Stage 1 / CONTRACT',`
    <div class="row"><h2>${esc(actor(e))}</h2><code>${storyReplyTime} UTC</code></div>
    <p class="meta">SHA hidden · Mentions shown as roles</p>
    <article id="storyReply" class="line" style="white-space:pre-wrap;line-height:1.55">${text}</article>`);
  return true;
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
  // The default record jump clears the seat. Use the player's focused
  // jump for links in the floor, station panel and its trace instead.
  function stationClick(ev){
    if(mode!=='floor'||editing)return;
    if(readStoryReply(ev)||seat<0)return;
    const jump=ev.target.closest('button[data-go]');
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

// Run 08, submission 51e9cfd, room.json. Only the public Stage 1 reply:
// SHA withheld and the four mention IDs replaced by role names.
const storyReplyTime='02:06:40.295336';
const storyReplyText=`CONTRACT stage=1 sha=[redacted]
@Builder @Optimizer @Verifier @Conductor

State: reset gives teams (team_id, token), deployments (deployment_id, team_id, criticality 1..5, windows subset of 0..6), feed/scanner/ops tokens; H=0 and no releases, advisories, scans, plans or exposures. Thereafter: releases (package, version, day) where a package exists once released; advisories (advisory_id, package, 1..10 ranges {introduced|fixed|null}, severity 0..100, likelihood 0..1000, published_day, exploited_day|null); per-deployment latest scan packages (package->version, replaces prior) and last_scan_day; deployment changes (criticality and/or windows effective from their day, keeping fix_by of already-open exposures); current caller tokens with retired tokens unknown and every token ever issued remembered; highest accepted day H (rises only on 200/201); open exposures keyed by (deployment_id, advisory_id) carrying package, version, opened_day, fix_by; at most one plan per day (day, slots, upgrades); completed idempotency responses scoped by caller.
Actions: the HTTP requests of stage-1 spec §4-§13 (health, reset, export/import, tokens, releases, advisories, exploited flag, scans, deployment changes and reads, exposures, summary, plans). One genuine decision: on POST /plans, choose the plan's upgrades list; every other endpoint's state transition is forced by the spec. Plan selection is from allowed upgrades: deployments whose windows contain day mod 7, packages the deployment currently runs, target a released version of that package strictly newer than the running one; at most slots upgrades and at most one per (deployment_id, package). Plan must not mutate what deployments run (only a later scan reports that).
Constraints: exact integer/version/range/name/id rules; validate in order token, permission, path ids, body, repeated key, stale_time, state; errors 401/403/404/409/422 as specified; idempotency-key 1..200 required on the seven POSTs, replay same status+body for same caller+key+path+body even after refusals/restart, 409 idempotency_key_reuse on mismatch, replay recognised before stale_time; state (including idempotency records and H) survives abrupt restart; 1 s per request (10 s reset/import), 50 concurrent, data volume up to 20 teams/300 deployments/100 packages/3000 releases/600 advisories/30 packages per deployment/180 days; plan rule 3 and rule 4 of §1: fewer than slots upgrades is legal only when no further upgrade allowed by rule 3 would close an open exposure; fix_by is opened_day + (7 if severity>=90, 30 if 70..89, 90 if 40..69, 180 below 40) and never changes; exposure opens/closes exactly when rule 2 holds and is reported truthfully.
Information at decision time: only what the service has been told up to the plan request: reset configuration, releases and advisories published so far, exploited flags told so far, latest scans per deployment, deployment changes accepted so far (effective from their day; by nondecreasing day all accepted changes with day\x3c=d apply), and the plan's day and slots. Not available: future releases/advisories/scans/deploys/changes, any exploitation not yet flagged, or any generator/seed knowledge. Weights use criticality in effect on day d and exploited_day\x3c=d for flags told; planning may use only this told state.
Objective: minimise quarter loss = sum over days d of sum of weights of exposures that hold after day d's plan is carried out, weight(d)=criticality(d)*severity*(10 if exploited_day\x3c=d else 1)*(5 if d>fix_by else 1). Scored against the starting policy §14: 0 at its loss, rising toward 100 at zero loss; 0 if worse than starting policy, any rule broken, any request over 1 s, or anything misreported. I measure paired on fresh held-out quarters drawn from the stage-1 simulator with my own private seeds, per variant; verdict also requires clean consistency audit, latency within budget at maximum volume, no differential gap against the reference switch, and no rule break or misreport.
`;
