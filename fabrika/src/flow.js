// Turn the archive into outstanding requests. A repeated BUILD on one SHA
// updates its record, without creating new work or resetting an earlier verdict.
const cycleNames=['Plan upgrades','Add the dashboard','Resolve dependencies','Handle late reports'];
const cycles=stages.map((s,i)=>{
  const events=log.filter(e=>e.s===i+1),first=k=>events.find(e=>e.k===k);
  const open=first('OPEN'),close=first('CLOSE'),handoff=first('HANDOFF'),fix=first('FIX');
  const builds=events.filter((e,j)=>e.k==='BUILD'&&events.find(a=>a.k==='BUILD'&&a.h===e.h)===e);
  const jobs=[];
  function job(from,r,start,end,name){
    if(!start||!end||start.i>=end.i)throw Error('Bad reply interval '+name);
    jobs.push({from,r,start,end,name});
  }
  for(const contract of events.filter(e=>e.k==='CONTRACT')){
    job(0,contract.r,open,contract,'Contract');
    if(contract.r===1)job(0,1,contract,builds[0],'Reference build');
    if(contract.r===2)job(0,2,contract,handoff,'Policy search');
  }
  job(fix?0:2,1,fix||handoff,builds[1],fix?'Repair build':'Integration');
  const versions=builds.map((e,j)=>{
    const check=events.find(a=>a.k==='ACCEPT'&&a.h===e.h);
    const test=events.find(a=>['FAIL','PASS'].includes(a.k)&&a.h===e.h);
    job(1,3,e,check,'Spec check');job(1,4,e,test,'Load test');
    return {e,check,test,name:j?'Optimized':'Reference'};
  });
  return {s:i+1,events,open,close,handoff,fix,jobs,versions};
});
const cycle=()=>cycles[log[idx].s-1];
const currentBuild=(c=cycle())=>c.versions.filter(v=>v.e.i<=idx).at(-1);
const remaining=job=>Math.max(0,job.end.time-clock);
const completed=job=>clamp((clock-job.start.time)/(job.end.time-job.start.time),0,1);
const elapsed=t=>{const n=Math.max(0,Math.ceil(t));return n>=3600?stamp(n):two(Math.floor(n/60))+':'+two(n%60)};
const duration=t=>{const n=Math.round(t);return (n>=3600?Math.floor(n/3600)+'h ':'')+(n>=60?Math.floor(n%3600/60)+'m ':'')+(n%60)+'s'};
const nowJobs=(c=cycle())=>c.jobs.filter(j=>j.start.i<=idx&&idx<j.end.i).sort((a,b)=>a.end.i-b.end.i);
const known=e=>e&&e.i<=idx;
const ledgers=()=>cycle().events.filter(e=>e.book&&known(e));
const lastSeat=r=>cycle().events.filter(e=>e.r===r&&known(e)).at(-1);
const previousCommit=e=>log.find(a=>a.k==='COMMIT'&&a.h===e.h&&a.i<=e.i);
function outcome(e){
  return {BUILD:'Build',CONTRACT:'Contract',HANDOFF:'Policy',ACCEPT:'Accepted',FAIL:'Failed',PASS:'Passed',CLOSE:'Closed',FIX:'Repair',COMMIT:'Commit',NUDGED:'Reminder',OPEN:'Open',END:'Done',DISPATCH:'Request'}[e.k]||e.k;
}
function routes(e){
  // Selected paths from factory5 role contracts. Directed traffic is schematic.
  switch(e.k){
    case 'OPEN':case 'CLOSE':return [1,2,3,4];
    case 'BUILD':return [3,4,0];
    case 'CONTRACT':return [0];
    case 'HANDOFF':return [1,0];
    case 'ACCEPT':case 'FAIL':return [0,1];
    case 'PASS':return [0,1,2];
    case 'NUDGED':return [e.h.startsWith('202ab30')?1:4];
    case 'FIX':return [1];
    default:return [];
  }
}
function headline(e){
  const current=currentBuild();
  return {
    DISPATCH:'One request, five agents',OPEN:'Conductor assigns the work',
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
function roleState(r,c,jobs){
  const active=jobs.filter(j=>j.r===r),a=lastSeat(r),v=currentBuild(c);
  if(idx>=c.close.i)return ['Closed',false];
  if(idx<c.open.i)return ['Ready',false];
  if(active.length){
    const j=active[0];
    return [active.length>1?active.length+' replies due':j.name,j];
  }
  if(r===0){
    if(c.fix&&idx>=c.fix.i&&!known(c.versions[1].e))return ['Fix sent',false];
    if(v&&known(v.test)&&v.test.k==='FAIL')return ['Repair due',false];
    if(v&&known(v.test)&&known(v.check)&&v===c.versions[1])return ['Ready to close',false];
    return [jobs.some(j=>j.r>=3&&j.start.k==='BUILD')?'Awaiting tests':known(c.handoff)?'Awaiting build':'Coordinating',false];
  }
  if(r===1&&v&&known(v.test)&&v.test.k==='FAIL')return ['Load test failed',false];
  if(r===2&&a?.k==='HANDOFF')return ['Policy sent',false];
  if(r===1&&a?.k==='BUILD')return ['Sent to test',false];
  if(a?.k==='CONTRACT')return ['Awaiting build',false];
  return [a?.k==='COMMIT'?'Committed':a?outcome(a):'Ready',false];
}
function lit(e){
  const v=currentBuild();
  return e.k==='FAIL'||e.k==='FIX'||Boolean(v&&known(v.test)&&v.test.k==='FAIL');
}
// Timed positions encode the interval between records. They do not claim
// the station was computing, or the network was in use, for this duration.
const centers=[[515,126],[515,281],[198,275],[832,275],[515,446]];
const bends={
 '01':[[351,204]],'02':[],'03':[],'04':[[665,199],[720,226],[720,347]],
 '12':[[350,350]],'13':[[680,350]],'14':[[345,364]],
 '23':[[350,350],[515,281],[680,350]],'24':[],'34':[]
};
function trackPoints(from,to){
  const [a,b]=[from,to].sort((x,y)=>x-y);
  const pts=[centers[a],...bends[''+a+b],centers[b]];
  return from===a?pts:pts.reverse();
}
const chain=pts=>'M'+pts.map(p=>p.join(',')).join('L');
function beltNetwork(){
  return Object.keys(bends).filter(k=>k!=='23').map(k=>{
    const d=chain(trackPoints(+k[0],+k[1]));
    return `<path d="${d}" stroke="#37534f" stroke-width="16"/><path d="${d}" stroke="#fbf8ed" stroke-width="13"/><path d="${d}" stroke="#77938b" stroke-width="9" stroke-dasharray="1.6 4"/>`;
  }).join('');
}
function segment(pts,t){
  const lengths=pts.slice(1).map(([x,y],i)=>Math.hypot(x-pts[i][0],y-pts[i][1]));
  let offset=lengths.reduce((a,b)=>a+b,0)*t;
  for(let i=0;i<lengths.length;i++){
    if(offset<=lengths[i]||i===lengths.length-1){
      const r=offset/lengths[i];
      return pts[i].map((x,j)=>x+(pts[i+1][j]-x)*r);
    }
    offset-=lengths[i];
  }
}
function cargo(route,i){
  const {from,to,e,name}=route;
  const v=cycle().versions.findIndex(b=>b.e.h===e.h);
  const payload=route.job&&e.k==='BUILD'?(to===3?'SPEC':'LOAD')+' '+(v+1):
    ({OPEN:'TASK',CONTRACT:route.job?(to===2?'POLICY':'BUILD'):'TERMS',HANDOFF:'POLICY',NUDGED:'NUDGE',
      ACCEPT:'ACCEPT',FAIL:'FAIL',FIX:'FIX',PASS:'PASS',BUILD:'BUILD '+(v+1),CLOSE:'CLOSE'}[e.k]||e.k);
  const width=payload.length*8.2+12;
  const color=['FAIL','FIX'].includes(e.k)?'#c13a1d':e.k==='PASS'||e.k==='ACCEPT'?'#006859':'#a95216';
  return `<g class="cargo" data-cargo="${i}" data-pin="cargo-${e.i}-${to}" role="button" tabindex="0" aria-label="${name} to ${roles[to].name}" style="color:${color}">
    <title>${roles[from].name} → ${roles[to].name} · ${name} ${e.h}</title>
    <ellipse cy="6" rx="20" ry="9" fill="#132f35" opacity=".16"/>
    <path d="M-16 -16L0 -24L16 -16V0L0 8L-16 0Z" fill="currentColor" stroke="#102d35" stroke-width="1.5"/>
    <path d="M-16 -16L0 -24L16 -16L0 -8Z" fill="#fff6dd" stroke="#102d35"/>
    <path d="M0 -8L16 -16V0L0 8Z" fill="#102d35" opacity=".36"/>
    <path d="M-8 -20L8 -12V-5" stroke="currentColor" stroke-width="5" fill="none"/>
    <path d="M-11 -8L-4 -5M-11 -4L-6 -2" stroke="white" stroke-width="2"/>
    <circle r="22" cy="-7" fill="transparent"/>
    <g class="parcel-label">
      <rect y="11" x="${-width/2}" width="${width}" height="19" rx="2" fill="#fcfaf3" stroke="currentColor" stroke-width="1.25"/>
      <text y="25" text-anchor="middle" font-family="Mono" font-size="13" fill="currentColor">${payload}</text>
    </g>
  </g>`;
}
let transfers=[],work=[],labels=[],pace='story',progress=0;
const intro=cycles.at(-1).versions[0].e;
function phaseLabel(e){
  if(e.k==='COMMIT')return e.book?'Ledger · '+e.h:(e.files.length+' file'+(e.files.length===1?'':'s')+' · '+e.h);
  if(e.k==='END')return 'Archive • 4 stages';
  if(e.k==='DISPATCH')return 'Human → Conductor';
  return (e.k==='OPEN'?'Assignment':e.k)+(e.h?' · '+e.h:'');
}
function activeTraffic(e){
  const paths=work.map(j=>({from:j.from,to:j.r,e:j.start,name:j.name,job:j}));
  for(const to of routes(e)){
    if(paths.some(p=>p.to===to&&p.from===e.r))continue;
    paths.push({from:e.r,to,e,name:outcome(e)});
  }
  return paths.map((p,i)=>{
    const other=paths.findIndex(q=>q.from===p.from&&q.to===p.to);
    return {...p,points:trackPoints(p.from,p.to),offset:i===other?0:33};
  });
}
function showTraffic(e){
  work=nowJobs();transfers=activeTraffic(e);
  $('scene').textContent=headline(e);
  $('stageinfo').textContent='Exposure · Patch planner  /  Run 08 replay  /  Stage '+e.s+' of 4';
  $('sequence').innerHTML=`<button class="packet" data-action="trace"><span class="tag ${tone(e.k)}">${phaseLabel(e)}</span>
    <span>${actor(e)}${routes(e).length?' → '+routes(e).map(r=>roles[r].name).join(' + '):e.k==='COMMIT'?' → Git':''}</span></button>`;
  $('waiting').innerHTML=work.length?`<button class="response" data-seat="${work[0].r}"><span>Next reply · ${roles[work[0].r].name}</span>
    <code data-remaining="${work[0].end.i}"></code></button>`:idx<log.length-1?`<button class="response" data-go="${idx+1}">Next record <code data-remaining="${idx+1}"></code></button>`:'<button class="link" data-go="0">Back to dispatch ↺</button>';
  $('belts').innerHTML=transfers.map(p=>`<path d="${chain(p.points)}" stroke="${['FAIL','FIX'].includes(p.e.k)?'#be421e':p.job?'#9b5c26':'#006859'}" stroke-width="5" stroke-dasharray="10 10" class="runningbelt"/>`).join('');
  $('packages').innerHTML=transfers.map(cargo).join('');
  labels=roles.map((r,i)=>roleState(i,cycle(),work));
  all('.machine').forEach((g,i)=>{
    const active=labels[i][1];
    g.classList.toggle('working',!!active||i===e.r);
    g.classList.toggle('alarm',lit(e)&&(i===4||i===0||i===1&&known(cycle().fix)));
    g.classList.toggle('selected',i===(seat<0?e.r:seat));
    g.setAttribute('aria-pressed',String(i===seat));
    g.setAttribute('aria-label','Inspect '+roles[i].name+' · '+labels[i][0]);
  });
  transfers.forEach((t,i)=>t.node=$('packages').children[i]);
}
const travel={
  '01':[.635,.8],'02':[.59,.78],'03':[.52,.75],'04':[.55,.79],
  '10':[.21,.48],'20':[.21,.48],'30':[.24,.56],'40':[.21,.61],
  '42':[.61,.78],'13':[.25,.775],'14':[.25,.775]
};
function moveTraffic(){
  if(mode!=='floor'||!$('factory'))return;
  const narrow=innerWidth<590;
  labels.forEach(([name,j],i)=>{
    const label=name+(j&&!narrow?' '+elapsed(remaining(j)):'');
    if($('state'+i).textContent!==label)$('state'+i).textContent=label;
    $('fill'+i).setAttribute('width',j?181*completed(j):0);
  });
  for(const p of transfers){
    // Persistent work moves once across the belt. Immediate notices use the
    // display time until the next record, without inventing a delivery timestamp.
    const at=p.job?completed(p.job):progress;
    // The four branches out of the tower share their first section.
    // Stagger the visible windows past the forks, so packages never teleport.
    const [start,end]=travel[''+p.from+p.to]||[.235,.765];
    const [x,y]=segment(p.points,start+(end-start)*at);
    const top=y-p.offset;
    p.node.setAttribute('transform',`translate(${x.toFixed(2)},${top.toFixed(2)})`);
  }
  for(const el of all('[data-remaining]')){
    const d=log[+el.dataset.remaining].time-clock;
    const text=d<=0?'now':elapsed(d);
    if(el.textContent!==text)el.textContent=text;
  }
  for(const el of all('[data-since]')){
    const text=elapsed(Math.floor(clock-log[+el.dataset.since].time));
    if(el.textContent!==text)el.textContent=text;
  }
  for(const el of all('[data-bar]')){
    const job=cycle().jobs.find(j=>j.end.i===+el.dataset.bar);
    if(job)el.style.transform='scaleX('+completed(job)+')';
  }
}
function waitLine(j){
  const incoming=j.start.k==='BUILD'?j.start.h:j.start.k==='CONTRACT'?'contract':outcome(j.start);
  return `<div class="reply" data-pin="reply-${j.end.i}">
    <div class="row"><button class="agent" data-seat="${j.r}">${roles[j.r].name} ↗</button><small>${j.name}</small></div>
    <div class="workmeter"><i data-bar="${j.end.i}"></i></div>
    <div class="row"><code>${incoming} · <span data-since="${j.start.i}"></span> elapsed</code>
    <button class="skip" data-go="${j.end.i}" title="Jump to reply">in <span data-remaining="${j.end.i}"></span> →</button></div></div>`;
}
function versionBlock(v){
  const row=(r,a)=>known(a)?`<button class="reply complete" data-go="${a.i}" data-pin="reply-${a.i}"><b>${roles[r].name}</b>
    <code>${duration(a.time-v.e.time)}</code><span class="tag ${tone(a.k)}">${a.k} ↗</span></button>`:
    waitLine(cycle().jobs.find(j=>j.end===a));
  return `<section class="receipt" data-pin="build-${v.e.h}">
    <button class="version" data-go="${v.e.i}"><span>Build ${cycle().versions.indexOf(v)+1} &nbsp; / &nbsp; ${v.name}</span><code>${v.e.h} ↗</code></button>
    ${row(3,v.check)}${row(4,v.test)}</section>`;
}
function bookBlock(b){
  if(!b)return '<p class="meta">The first ledger commit is pending.</p>';
  return `<section class="book" data-pin="book-${b.h}"><div class="row"><b>ledger-${b.s}.md</b><code>${b.t} · ${b.h}</code></div>
  <div class="paperdoc"><small>Conductor wrote</small><p>${excerpt(b.book.entry)}</p>
    <small>Expected next record</small><p>${esc(b.book.wait)}</p>
    <div class="row"><code>${b.book.checks.length} / ${stages[b.s-1].req.length} checked</code>
    <button class="link" data-action="ledger">Read revisions ↗</button></div></div></section>`;
}
function excerpt(text){
  return esc(text).replace(/\x60([^\x60]+)\x60/g,'<code>$1</code>').replaceAll('\n','<br>');
}
function codeBlock(e){
  if(!e)return '';
  return `<div class="change" data-pin="git-${e.h}"><small>${actor(e)} · Git ${e.h} · ${e.t}</small>
  <p class="subject">${esc(e.d)}</p>${fileList(e.files)}
  ${e.samples?`<p class="meta">Changed definitions · excerpts</p>`+e.samples.map(([path,lines])=>
   `<code>${esc(path)}</code><pre>${lines.map(l=>`<span class="${l.startsWith('+')?'ok':'red'}">${esc(l)}</span>`).join('\n')}</pre>`).join(''):''}</div>`;
}
function traceRow(e){
  return `<button class="trace-row" data-go="${e.i}" data-pin="trace-${e.i}">
    <span><code>${e.bound?'≤':''}${e.t}</code><b>${actor(e)}</b><span class="tag ${tone(e.k)}">${e.k}</span></span>
    <span>${e.k==='COMMIT'?esc(e.d):phaseLabel(e)+(routes(e).length?' → '+routes(e).map(n=>roles[n].name).join(', '):'')}</span>
  </button>`;
}
function stationTrace(r){
  const c=cycle(),items=c.events.filter(e=>known(e)&&(e.r===r||routes(e).includes(r)));
  const pending=work.filter(j=>j.r===r),last=lastSeat(r);
  const commit=c.events.filter(e=>e.r===r&&e.files&&known(e)).at(-1);
  return `<div class="row"><small>Station ${two(r+1)} · stage ${c.s}</small><button class="link" data-action="follow">← Follow flow</button></div>
    <h2>${roles[r].name}</h2><p>${roles[r].desc}</p>
    <div class="row"><button class="link" data-action="mandate">Read mandate ↗</button><button class="link" data-action="trace">Full stage trace ↗</button></div>
    ${pending.map(waitLine).join('')}
    ${!pending.length?`<div class="row line"><small>At this point</small><b>${labels[r][0]}</b></div>`:''}
    ${last?`<p class="meta">Last output</p>${traceRow(last)}`:'<p>No output from this station yet.</p>'}
    ${r===0?bookBlock(ledgers().at(-1)):r===1||r===2?codeBlock(commit):last?`<p>${explanation(last)}</p>`:''}
    <p class="meta">Inbound and outbound · through this time</p>${items.reverse().map(traceRow).join('')}
    <p class="meta">${roles[r].calls} tool calls in the full run · totals only</p>`;
}
function describe(e){
  const c=cycle(),v=currentBuild(c);
  if(e.k==='DISPATCH')return 'A fleet has more vulnerable packages than maintenance slots. Which upgrades should go first? Five agents will build one service in four stages.';
  if(e.book)return 'The stage ledger changed. Its next expected record is shown below.';
  if(e.k==='ACCEPT')return 'The specification checks passed for '+e.h+'. The same build still needs a separate load test.';
  if(e.k==='PASS'&&v.e.h!==e.h)return 'This answer belongs to '+e.h+'. The newer build '+v.e.h+' still needs its own verdict.';
  if(e.k==='PASS'&&v!==c.versions[1])return 'The reference build passed. The stage stays open for the Optimizer’s policy.';
  if(e.k==='BUILD'&&v.e.i!==idx)return 'The Builder reposted the same build with its own timing note. The Evaluator’s clock did not restart.';
  if(e.k==='BUILD')return 'The Verifier checks behavior. The Evaluator tests performance under load. Both answers must name this exact revision.';
  if(e.k==='COMMIT')return e.r===0?'The Conductor copies the previous stage forward. Closed files stay frozen.':'This commit changes '+e.files.length+' file'+(e.files.length===1?'':'s')+'. The recorded changes are below.';
  if(e.k==='FIX')return 'The Conductor records a repair request for the Builder. The timestamp is the ledger commit, the latest possible time for this request.';
  return explanation(e);
}
function journal(e){
  const c=cycle(),v=currentBuild(c),b=ledgers().at(-1);
  const before=v&&c.versions.filter(x=>x.e.i<v.e.i&&x.test.i>=idx);
  const test=v&&known(v.test)&&v.test,failed=test?.k==='FAIL';
  const final=test&&v===c.versions[1],s=stages[c.s-1];
  const focus=e.k==='COMMIT'&&!e.book;
  const pending=work.filter(j=>j.start.k!=='BUILD');
  return `<div class="row dochead"><small>Stage ${c.s} &nbsp; / &nbsp; ${e.bound?'by ':''}${e.t} UTC</small><span class="verdict ${tone(e.k)}">${e.k}</span></div>
    <h2>${e.book?'Stage ledger':e.k==='END'?'Exposure delivered':e.k==='DISPATCH'?'The request':actor(e)}</h2>
    <p class="storycopy" data-pin="description">${describe(e)}</p>
    ${e.book?bookBlock(e):''}
    ${focus?codeBlock(e):''}
    ${pending.map(waitLine).join('')}
    ${v?versionBlock(v):''}
    ${before?before.map(versionBlock).join(''):''}
    ${failed||final?measure(s,failed):''}
    ${e.k==='HANDOFF'?codeBlock(previousCommit(e)):''}
    ${e.s===4&&known(failureEvent)?'<button class="link" data-action="diff">Compare builds ↗</button>':''}
    <button class="link" data-action="req">Stage requirements ↗</button>
    ${final?`<p class="meta">Mean loss reduction vs. starting policy</p>${fields(s.gains.map(([k,a])=>[k.replace('_',' '),a+'%']))}<p>${s.checks} shipped checks passed.</p>`:''}
    ${!e.book?bookBlock(b):''}
    <div class="row"><small>Stage trace · newest first</small><button class="link" data-action="trace">Inspect all ↗</button></div>
    ${c.events.filter(known).reverse().slice(0,6).map(traceRow).join('')}
    <p class="meta source">${esc(e.src)} · Git + ledger replay</p>`;
}
function cargoPanel(i){
  const p=transfers[i];if(!p)return;
  const e=p.e,commit=previousCommit(e);
  const response=p.job?.end;
  modal('Follow the work / '+p.name,`<h2>${roles[p.from].name} → ${roles[p.to].name}</h2>
    <p class="lead">${explanation(e)}</p>
    ${fields([['Source record',e.k+' · '+e.t],['Revision',e.h||'Stage '+e.s],['Destination',roles[p.to].job]])}
    <button class="link" data-focus-seat="${p.to}">Inspect ${roles[p.to].name} ↗</button>
    ${response?`<div class="line"><small>Recorded response · ${duration(response.time-e.time)} after the input</small>
      <p>${elapsed(remaining(p.job))} remaining at this point in the replay.</p>
      <button class="solid" data-go="${response.i}">Jump to reply →</button></div>`:''}
    <p class="meta">Origin</p>${traceRow(e)}
    ${commit?.book?bookBlock(commit):codeBlock(commit)}
    <small>Routing follows the role contracts. Travel is schematic.</small>`,'cargo'+i);
}
actions.trace=()=>{
  const c=cycle(),rows=c.events.filter(e=>seat<0||e.r===seat||routes(e).includes(seat));
  modal('Stage '+c.s+' / '+(seat<0?'All stations':roles[seat].name)+' / '+rows.length+' records',
    `<p>Recorded commits and ledger events. Routes follow the role contracts. Select a record to visit its moment in the run.</p>`+
    rows.map(e=>(e===rows.find(x=>x.i>idx)?'<p class="meta">Later in the recording</p>':'')+traceRow(e)).join(''),'trace');
};
actions.ledger=()=>{
  const entries=ledgers().reverse(),c=cycle(),latest=entries[0];
  modal('Conductor / ledger-'+c.s+'.md',`<h2>${entries.length} recorded revisions</h2>
    <p>Selected lines from each commit through ${stamp(clock)} UTC. Long commit IDs are shortened.</p>`+
    (latest?stages[c.s-1].req.map((a,i)=>`<div class="checkline"><code>${latest.book.checks.includes(i)?'✓':'□'}</code><span>${excerpt(a)}</span></div>`).join(''):'')+
    entries.map(b=>`<section class="entry" data-pin="entry-${b.h}"><button class="jump" data-go="${b.i}"><b>${b.t} · ${b.h}</b><span>Go to revision ↗</span></button>
    <p>${excerpt(b.book.entry)}</p><small>Expected next record</small><p>${esc(b.book.wait)}</p>
    <code>${esc(b.book.outcome)} · ${b.book.fixes} repairs · ${b.book.checks.length} checked</code></section>`).join(''),'ledger');
};
function setPlaying(on){
  document.body.classList.toggle('rolling',on);
  $('play').textContent=on?'Ⅱ':'▶';$('play').setAttribute('aria-label',on?'Pause replay':'Play replay');
}
function storyTime(e){
  const next=log[e.i+1];if(!next)return 0;
  const dt=next.time-e.time;
  if(!dt)return e.book?2.5:.8;
  return clamp(dt/95,['ACCEPT','FAIL','PASS','FIX','BUILD'].includes(e.k)?5:e.k==='COMMIT'?3:3.5,9);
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
  go(i);pace='story';$('speed').textContent='Story';togglePlay();
}
function hooksForFloor(){
  $('speed').textContent='Story';
  $('speed').title='Story holds each record long enough to read. Click for a fixed speed.';
  $('speed').onclick=()=>{
    const options=['story',30,60,120,300,600];
    pace=options[(options.indexOf(pace)+1)%options.length];
    if(pace!=='story')speed=pace;
    $('speed').textContent=pace==='story'?'Story':speed+'×';
  };
  document.addEventListener('click',ev=>{
    const el=ev.target.closest('[data-cargo],[data-replay],[data-focus-seat]');
    if(!el)return;
    if(el.dataset.replay)replayAt(+el.dataset.replay);
    if(el.dataset.cargo!=null)cargoPanel(+el.dataset.cargo);
    if(el.dataset.focusSeat!=null){
      $('modal').close();panel='';seat=+el.dataset.focusSeat;render();
    }
  });
  document.addEventListener('keydown',ev=>{
    if(ev.target.matches('.cargo')&&['Enter',' '].includes(ev.key)){
      ev.preventDefault();ev.stopImmediatePropagation();cargoPanel(+ev.target.dataset.cargo);
    }
  },true);
  // A deliberate scroll in the work document pauses the clock before the next rewrite.
  for(const name of ['wheel','touchmove']){
    $('detail').addEventListener(name,()=>{if(run)pause()},{passive:true});
  }
  $('time').addEventListener('pointermove',event=>{
    const b=$('time').getBoundingClientRect();
    const x=clamp(event.clientX-b.left,0,b.width);
    const t=first+x/b.width*(last-first),nearest=log.findLast(e=>e.time<=t);
    $('peek').textContent=stamp(t)+' · '+actor(nearest)+' / '+nearest.k;
    $('peek').style.left=clamp(x,118,b.width-118)+'px';
    $('peek').hidden=false;
  });
  for(const name of ['pointerleave','pointerup','blur'])$('time').addEventListener(name,()=>$('peek').hidden=true);
  document.addEventListener('visibilitychange',()=>{previous=0});
}
