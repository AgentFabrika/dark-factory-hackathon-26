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
    OPEN:'<b>Builder</b> sets the interface. <b>Optimizer</b> lists inputs. <b>Verifier</b> defines checks.'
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
