// Read-only projection of factory5/mandates (You see / You do / You post).
// The ledger supplies times and observed outcomes. Nothing here can post to BAND.
const contractWork={
  Builder:['Set the service interface','Define what the policy receives, what it returns and how the fallback is selected.'],
  Optimizer:['Specify the policy inputs','List the facts the policy needs at decision time and the decisions it can return.'],
  Verifier:['Define acceptance checks','Turn each requirement into a testable condition before inspecting the implementation.'],
  Evaluator:['Define how to score a plan','Specify the state, allowed decisions, constraints and objective. The reference comes from the spec.']
};
const runWork={
  'Reference build':['Build the reference service','Use the starting policy so both reviewers can test the same revision.','BUILD','assemble'],
  'Integration':['Integrate the policy','Keep the delivered module intact, enable it and submit a new revision to both checks.','BUILD','assemble'],
  'Repair build':['Fix the failed build','Reproduce the failure, commit the repair and request two fresh verdicts.','BUILD','repair'],
  'Policy search':['Reduce the cost of delay','Test upgrade choices against the starting policy within the available maintenance slots.','HANDOFF','search'],
  'Spec check':['Verify the build','Check the requirements against this exact revision. A correct reference policy can pass.','ACCEPT / REJECT','verify'],
  'Load test':['Measure loss and latency','Run this revision on held-out workloads. Check the objective, consistency and the 1,000 ms request limit.','PASS / FAIL','measure']
};
// What the mandate permits is distinct from the recorded branch of that choice.
function workRule(j,kind){
  if(kind==='define')return [
    'Wait for the whole assignment. A partial brief requires no reply.',
    ['','The service owns the call, return type and fallback.',
      'Only request facts available when the service makes a decision.',
      'Derive checks from the spec before looking at code.',
      'Build an independent reference. Keep the test cases private.'][j.r],
    roles.filter((r,i)=>i!==j.r).map(r=>r.name).join(' · ')];
  if(kind==='verify'||kind==='measure')return [
    'Check an unjudged build once. A repeated SHA keeps its verdict.',
    kind==='verify'?'Judge compliance separately from optimization. A correct reference must pass.':
      'Compare the same revision with an independent reference on held-out workloads.',
    kind==='verify'?'Builder · Conductor':'Builder · Conductor · Optimizer on PASS or policy failure'];
  if(kind==='search')return ['Use the Builder’s interface and reconcile the objective with the Evaluator.',
    'Deliver the module and its tests at one revision. It must match or beat the reference on the search cases.','Builder · Conductor'];
  return [kind==='repair'?'The repair request names the Builder.':j.start.k==='HANDOFF'?
    'The policy must fit the agreed interface. Report a mismatch if it breaks.':'Start from the agreed interface and reference policy.',
    'Submit one revision to both checks. Previous approvals do not transfer.','Verifier · Evaluator · Conductor'];
}
function operation(j){
  const recipient=roles[j.r].name,assignment=j.start.k==='OPEN';
  const [title,brief,expected,kind]=assignment?
    [...(contractWork[recipient]||[recipient,roles[j.r].desc]),'CONTRACT','define']:
    runWork[j.name]||[j.name,roles[j.r].desc,'Reply','work'];
  const [guard,rule,recipients]=workRule(j,kind);
  const due=assignment?j.start.time+20*60:kind==='search'?j.start.time+75*60:null;
  return {
    title,brief,expected,kind,due,guard,rule,recipients,
    input:assignment?'ASSIGN':j.start.k,revision:j.start.h,
    basis:assignment?'Stage '+j.start.s+' brief':j.start.h||'Stage '+j.start.s,
    observed:known(j.end)?j.end:null,
    receivedBy:recipient,recordedAt:j.end.time
  };
}
function contractTiming(j,a){
  const due=a.due?`<span>Window ends <code>${stamp(a.due)}</code></span>`:'';
  return `<div class="timing">${due}<span>Recorded reply <code>${j.end.t}</code></span></div>`;
}
function receiptText(e){
  if(e.k==='CONTRACT')return 'The ledger records the contract. Its full message is absent from this archive.';
  return explanation(e);
}
function nextForStation(r){
  return work.filter(j=>j.r===r).at(0);
}
function stationSummary(r){
  const j=nextForStation(r),last=lastSeat(r);
  if(j){
    const a=operation(j);
    return {title:a.title,brief:a.brief,output:a.expected,kind:a.kind,j};
  }
  if(r===0&&work.length){
    const gate=policyGate();
    if(gate&&!known(gate.end))return {title:'Wait for the optimized policy',brief:'Both checks passed on the reference build. Integration needs the policy file.',output:'HANDOFF',kind:'wait',j:work[0]};
    const assignees=work.filter(t=>t.start.k==='OPEN');
    if(assignees.length)return {title:'Collect '+assignees.length+' contract'+(assignees.length===1?'':'s'),brief:assignees.map(j=>roles[j.r].name).join(' · '),output:'CONTRACT',kind:'coordinate',j:assignees[0]};
    return {title:labels[r][0],brief:'Next reply from '+roles[work[0].r].name+'. The ledger records decisions as they arrive.',output:operation(work[0]).expected,kind:'coordinate',j:work[0]};
  }
  return {title:labels[r][0],brief:last&&last.k!=='COMMIT'?receiptText(last)||roles[r].desc:roles[r].desc,kind:'idle',last};
}
function stationHint(r){
  const a=stationSummary(r);
  return `<small>${roles[r].name} · Stage ${cycle().s}</small><b>${a.title}</b><span>${a.brief}</span>
    ${a.j?`<div class="row"><code>→ ${a.output}</code><code data-remaining="${a.j.end.i}">${elapsed(remaining(a.j))}</code></div>`:
      a.last?`<code>${a.last.t} · ${phaseLabel(a.last)}</code>`:''}
    <div class="hintLinks"><button data-seat="${r}">Inspect ↗</button>${a.j?`<button data-go="${a.j.end.i}">Jump to reply →</button>`:''}</div>`;
}
function stationWork(j){
  const a=operation(j);
  return `<section class="stationWork" data-pin="reply-${j.end.i}">
    <div class="row"><button class="link" data-go="${j.start.i}">${a.input} · ${a.basis} ↗</button><code>${j.start.bound?'≤ ':''}${j.start.t}</code></div>
    <h3>${a.title}</h3>
    <small>Start condition</small><p>${a.guard}</p>
    <small>Mandate</small><p>${a.rule}</p>
    <div class="row"><small>Send ${a.expected} to</small></div>
    <p>${a.recipients}</p>
    ${a.input==='ASSIGN'?'<button class="link" data-action="req">Read stage requirements ↗</button>':''}
    ${a.due?`<div class="row"><small>Window ends</small><code>${stamp(a.due)} UTC</code></div>`:''}
    <div class="workmeter"><i data-bar="${j.end.i}"></i></div>
    <div class="row"><button class="link" data-job="${j.end.i}">Inspect packet</button>
      <button class="skip" data-go="${j.end.i}" title="Jump to reply">Reply in <span data-remaining="${j.end.i}"></span> →</button></div>
  </section>`;
}
// Intersect the inbound rail with each station's deck in the plan plane.
// The little chevrons indicate direction. No network timestamp is inferred.
function port(p,arrive){
  const [origin,adjacent]=arrive?p.points.slice(-2).reverse():p.points;
  const dx=adjacent[0]-origin[0],dy=(adjacent[1]-origin[1])/.48;
  const d=Math.max(Math.abs(dx+dy)/112,Math.abs(dy-dx)/102,.001);
  const pos=ground([origin[0]+dx/d,origin[1]+.48*dy/d]);
  const center=ground(origin),theta=Math.atan2(pos[1]-center[1],pos[0]-center[0])*180/Math.PI+(arrive?180:0);
  return `<g class="port" transform="translate(${pos}) rotate(${theta})">
    <rect x="-8" y="-7" width="16" height="14" fill="var(--paper)" stroke="var(--ink)"/>
    <path d="M-3 -4L3 0L-3 4" fill="none" stroke="var(--accent)" stroke-width="3"/></g>`;
}
