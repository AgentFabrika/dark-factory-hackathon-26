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
// A gate opens only after both verdicts on the same reference build.
// Distinguish this interval from the full policy search or time spent computing.
function policyGate(c=cycle()){
  const v=c.versions[0];
  const start=v.check.i>v.test.i?v.check:v.test;
  return v.test.k==='PASS'&&known(start)&&start.i<c.handoff.i?{start,end:c.handoff,sha:v.e.h}:null;
}
function gateNote(){
  const gate=policyGate();if(!gate)return '';
  const {start,end,sha}=gate,waiting=!known(end);
  return `<section class="gate" data-pin="gate-${start.i}">
    <div class="row"><small>${waiting?'Waiting for policy':'Policy delivered'}</small><b>${duration(end.time-start.time)}</b></div>
    <p>Both checks passed on <code>${sha}</code>. The Builder needed the Optimizer’s policy for the next build.</p>
    <div class="row"><button class="link" data-go="${start.i}">${start.t} · Passed</button>
      <button class="link" data-go="${end.i}">${waiting?'Jump to handoff':end.t+' · Handoff'} →</button></div>
    ${waiting?`<div class="row"><code><span data-since="${start.i}"></span> elapsed</code><code><span data-remaining="${end.i}"></span> left</code></div>`:''}
  </section>`;
}
function roleState(r,c,jobs){
  const active=jobs.filter(j=>j.r===r),a=lastSeat(r),v=currentBuild(c);
  if(idx>=c.close.i)return ['Closed',false];
  if(idx<c.open.i)return ['Ready',false];
  if(active.length){
    const j=active[0];
    return [active.length>1?active.length+' replies due':j.name,j];
  }
  if((r===0||r===1)&&policyGate(c)&&!known(c.handoff))return ['Awaiting policy',false];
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
let centers;
let origins=[[515,126],[515,281],[198,275],[832,275],[515,446]];
let bends={
 '01':[[351,204]],'02':[],'03':[],'04':[[665,199],[720,226],[720,347]],
 '12':[[350,350]],'13':[[680,350]],'14':[[345,364]],
 '23':[[350,350],[515,281],[680,350]],'24':[],'34':[]
};
function trackPoints(from,to){
  const [a,b]=[from,to].sort((x,y)=>x-y);
  const pts=[origins[a],...bends[''+a+b],origins[b]];
  if(pairedPlan()&&a===0&&b===1){
    const left=from===0;
    const road=left?[[558,127],[408,199],[408,216],[558,288]]:[[460,288],[610,216],[610,199],[460,127]];
    return road;
  }
  if(pairedPlan()&&from===4&&to===0)return [origins[4],[54,288],[54,202],[348,61],[372,61],origins[0]];
  if(pairedPlan()&&from===0&&to===4)return splitRail(pts,11);
  const road=from===a?pts:pts.reverse();
  return pairedPlan()&&!['12','24'].includes(''+a+b)?splitRail(road,a===0&&b===3?(from===0?-4:39):a===1?30:25):road;
}
const chain=pts=>'M'+pts.map(p=>p.join(',')).join('L');
function beltNetwork(){
  if(pairedPlan())return pairedTracks();
  return Object.keys(bends).filter(k=>k!=='23').map(k=>{
    const d=chain(trackPoints(+k[0],+k[1]).map(ground));
    return `<path d="${d}" stroke="var(--ink)" stroke-width="16"/><path d="${d}" stroke="var(--paper)" stroke-width="13"/><path d="${d}" stroke="var(--sub)" stroke-width="9" stroke-dasharray="1.6 4"/>`;
  }).join('');
}
function segment(pts,t){
  const lengths=pts.slice(1).map(([x,y],i)=>Math.hypot(x-pts[i][0],y-pts[i][1]));
  let offset=lengths.reduce((a,b)=>a+b,0)*t;
  for(let i=0;i<lengths.length;i++){
    if(lengths[i]===0)continue;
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
  const ended=cycle().jobs.find(j=>j.end===e&&j.r===from);
  const serial=route.job||ended;
  const emitted=pairedPlan()&&!route.job&&!!ended;
  const ticket=pairedPlan()&&serial?two(cycles.flatMap(c=>c.jobs).indexOf(serial)+1):'';
  const tag=emitted&&e.k==='CONTRACT'?'TERMS':payload;
  const width=tag.length*8.2+13+(ticket?33:0);
  const color=emitted?'var(--ink)':'var(--accent)';
  const at=(x,y,z)=>{x*=nearX();y*=nearY();return plane(x-y,x+y,z)};
  const poly=(...p)=>chain(p.map(v=>at(...v)))+'Z';
  const box=(z)=>[[-8,-8,z],[8,-8,z],[8,8,z],[-8,8,z]];
  const [a,b,c,d]=box(16),[,f,g,h]=box(0);
  return `<g class="cargo" data-work="${ticket}" data-output="${emitted}" data-cargo="${i}" data-pin="cargo-${e.i}-${to}" role="button" tabindex="0" aria-label="${name} to ${roles[to].name}" style="color:${color}">
    <title>${roles[from].name} → ${roles[to].name} · ${name} ${e.h}</title>
    <ellipse cy="6" rx="20" ry="9" fill="var(--ink)" opacity=".16"/>
    <g stroke="var(--ink)" stroke-width="1.3">
      <path d="${poly(d,c,g,h)}" fill="currentColor"/>
      <path d="${poly(b,c,g,f)}" fill="color-mix(in srgb,currentColor 68%,var(--ink))"/>
      <path d="${poly(a,b,c,d)}" fill="${emitted?`var(--ink)`:`var(--paper)`}"/>
    </g>
    <path d="${chain([at(-8,0,16),at(8,0,16),at(8,0,10)])}" stroke="var(--accent)" stroke-width="4.7" fill="none"/>
    <path d="${chain([at(-5,8,10),at(2,8,10)])} ${chain([at(-5,8,6),at(0,8,6)])}" stroke="var(--paper)" stroke-width="1.8"/>
    ${emitted?`<path d="${chain([at(-6,3,17),at(-6,-3,17),at(6,-3,17)])}" stroke="var(--paper)" fill="none" stroke-width="2.8"/>`:''}
    <circle r="22" cy="-7"  fill="transparent"/>
    <g class="parcel-label">
      <rect y="11" x="${-width/2}" width="${width}" height="19" rx="2" fill="${emitted?`var(--ink)`:`var(--paper)`}" stroke="currentColor" stroke-width="1.25"/>
      ${ticket?`<rect x="${-width/2}" y="11" width="33" height="19" rx="1.5" style="fill:var(--accent);stroke:none"/>
        <text x="${16.5-width/2}" y="25" text-anchor="middle" font-family="Mono" font-size="13" font-weight="bold" style="fill:var(--ink)">#${ticket}</text>`:''}
      <text x="${ticket?16.5:0}" y="25" text-anchor="middle" font-family="Mono" font-size="13" style="fill:${emitted?'var(--paper)':'var(--ink)'}">${tag}</text>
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
function showTraffic(e,reproject=false){
  work=nowJobs();transfers=activeTraffic(e);
  if(!reproject){
    storyTitle(e);
    const lastRecord=$('sequence').dataset.event;
    $('sequence').dataset.event=e.i;
    $('sequence').innerHTML=`<button class="packet" data-action="trace"><span class="tag ${tone(e.k)}">${phaseLabel(e)}</span>
      <span>${actor(e)}${routes(e).length?' → '+routes(e).map(r=>roles[r].name).join(' + '):e.k==='COMMIT'?' → Git':''}</span></button>`;
    $('waiting').innerHTML=work.length?`<button class="response" data-seat="${work[0].r}"><span>Next reply · ${roles[work[0].r].name}</span>
      <code data-remaining="${work[0].end.i}"></code></button>`:idx<log.length-1?`<button class="response" data-go="${idx+1}">Next record <code data-remaining="${idx+1}"></code></button>`:'<button class="link" data-go="0">Back to dispatch ↺</button>';
    if(lastRecord!==String(e.i)){settle($('sequence'));settle($('waiting'))}
  }
  $('belts').innerHTML=transfers.map(p=>`<path d="${chain((pairedPlan()?railEnds(p):p.points).map(ground))}" stroke="${pairedPlan()&&!p.job?`var(--ink)`:`var(--accent)`}" stroke-width="5" stroke-dasharray="10 10" class="runningbelt"/>`).join('');
  $('ports').innerHTML=editing?'':transfers.map(p=>port(p,false)+port(p,true)).join('');
  for(const node of all('#factory > .cargo'))node.remove();
  $('packages').innerHTML=transfers.map(cargo).join('');
  labels=roles.map((r,i)=>roleState(i,cycle(),work));
  all('.machine').forEach(g=>{
    const i=Number(g.dataset.seat);
    const active=labels[i][1];
    g.classList.toggle('working',!!active||i===e.r);
    g.classList.toggle('alarm',lit(e)&&(i===4||i===0||i===1&&known(cycle().fix)));
    g.classList.toggle('selected',i===(seat<0?e.r:seat));
    g.setAttribute('aria-pressed',String(i===seat));
    g.setAttribute('aria-label','Inspect '+roles[i].name+' · '+labels[i][0]);
  });
  transfers.forEach((t,i)=>t.node=$('packages').children[i]);
  reactToRecord(e);
  if($('cargoHint')&&$('cargoHint').dataset.event!==String(idx))$('cargoHint').hidden=true;
}
function waitLine(j){
  const incoming=j.start.k==='BUILD'?j.start.h:j.start.k==='CONTRACT'?'contract':outcome(j.start);
  return `<div class="reply" data-pin="reply-${j.end.i}">
    <div class="row"><button class="agent" data-seat="${j.r}">${roles[j.r].name} ↗</button><button class="jobLink" data-job="${j.end.i}" title="Preview packet">${j.name} ↗</button></div>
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
function stageOutput(c=cycle()){
  if(!known(c.handoff))return '';
  const s=stages[c.s-1],v=c.versions[1],built=known(v.e),measured=known(v.test);
  if(!built&&c.fix)return '';
  const status=known(c.close)?'Stage closed':measured?'Both checks passed':built?'In review':'Handed off';
  return `<section class="output" data-pin="policy-${c.s}">
    <div class="row"><small>policy.py</small><strong>${status}</strong></div>
    <div class="row"><button class="link" data-go="${c.handoff.i}">Optimizer · ${c.handoff.h}</button> →
      ${built?`<button class="link" data-go="${v.e.i}">Builder · ${v.e.h}</button>`:`<button class="link" data-go="${v.e.i}">Jump to build</button>`}</div>
    ${built?`<code>Identical file · Git blob ${s.blob}</code>`:''}
    ${measured?`<p>Mean loss reduction against the starting policy</p>
      ${s.gains.map(([label,n])=>`<div class="gain"><span>${esc(label.replaceAll('_',' '))}</span>
        <span><i style="width:${clamp(+n,0,100)}%"></i></span><b>${Number(n).toFixed(2)}%</b></div>`).join('')}
      <div class="row"><small>${s.checks} shipped checks passed</small><button class="link" data-go="${v.test.i}">Evaluator ↗</button></div>`:''}
    </section>`;
}
function journal(e){
  const c=cycle(),v=currentBuild(c),b=ledgers().at(-1);
  const before=v&&c.versions.filter(x=>x.e.i<v.e.i&&x.test.i>=idx);
  const test=v&&known(v.test)&&v.test,failed=test?.k==='FAIL';
  const final=test&&v===c.versions[1],s=stages[c.s-1];
  const focus=e.k==='COMMIT'&&!e.book;
  const pending=work.filter(j=>j.start.k!=='BUILD');
  return `<div class="row dochead"><code>${e.bound?'by ':''}${e.t} UTC</code><span class="verdict ${tone(e.k)}">${e.k}</span></div>
    <h2>${e.book?'Stage ledger':e.k==='END'?'Exposure delivered':e.k==='DISPATCH'?'The request':actor(e)}</h2>
    <p class="storycopy" data-pin="description">${describe(e)}</p>
    ${policyGate()&&idx<=c.handoff.i?gateNote():''}
    ${e.book&&!final?bookBlock(e):''}
    ${e.k==='HANDOFF'||e.k==='BUILD'||final?stageOutput(c):''}
    ${focus?codeBlock(e):''}
    ${pending.map(waitLine).join('')}
    ${v?versionBlock(v):''}
    ${before?before.map(versionBlock).join(''):''}
    ${failed||final?measure(s,failed):''}
    ${e.k==='HANDOFF'?codeBlock(previousCommit(e)):''}
    ${e.s===4&&known(failureEvent)?'<button class="link" data-action="diff">Compare builds ↗</button>':''}
    <button class="link" data-action="req">Stage requirements ↗</button>
    ${e.book&&final?bookBlock(e):''}
    ${policyGate()&&idx>c.handoff.i?gateNote():''}
    ${!e.book?bookBlock(b):''}
    <div class="row"><small>Stage trace · newest first</small><button class="link" data-action="trace">Inspect all ↗</button></div>
    ${c.events.filter(known).reverse().slice(0,6).map(traceRow).join('')}
    <p class="meta source">${esc(e.src)} · Git + ledger replay</p>`;
}
function setPlaying(on){
  document.body.classList.toggle('rolling',on);
  $('play').textContent=on?'Ⅱ':'▶';$('play').setAttribute('aria-label',on?'Pause replay':'Play replay');
}
function hooksForFloor(){
  $('speed').onchange=()=>{
    const value=$('speed').value;
    pace=value==='story'?'story':Number(value);
    if(pace!=='story')speed=pace;
    previous=0;
  };
  document.addEventListener('click',ev=>{
    const el=ev.target.closest('[data-cargo],[data-replay],[data-job]');
    if(!el&&ev.target.closest('#factory')&&!ev.target.closest('.machine'))dismissParcel();
    if(!el)return;
    if(el.dataset.replay)replayAt(+el.dataset.replay);
    if(el.dataset.cargo!=null){
      cargoPanel(+el.dataset.cargo);
      if(el.closest('#waiting')&&parcel&&!parcel.job&&taskPosts.get(parcel.e))readTaskPost(parcel.e);
    }
    if(el.dataset.job!=null){
      const i=transfers.findIndex(t=>t.job?.end.i===+el.dataset.job),p=transfers[i];
      if(p&&seat>=0&&seat!==p.from&&seat!==p.to){seat=p.to;render()}
      cargoPanel(i)
    }
  });
  document.addEventListener('keydown',ev=>{
    if(ev.target.matches('.cargo')&&['Enter',' '].includes(ev.key)){
      ev.preventDefault();ev.stopImmediatePropagation();cargoPanel(+ev.target.dataset.cargo);
    }
  },true);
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

// Run 08. The stations occupy the same floor plane at every camera angle.
// An opposing movement uses the other half of the connection. One-way
// links (policy handoff, measured feedback) need only one rail.
function pairedPlan(){return planName==='split'&&!editing}
function splitRail(points,amount){
  const axes=points.slice(1).map(([x,y],i)=>{
    const dx=x-points[i][0],dy=(y-points[i][1])/.48;
    const L=Math.hypot(dx,dy)||1;
    return [-dy/L,dx/L];
  });
  return points.map(([x,y],i)=>{
    const [a,b]=axes[Math.max(0,i-1)], [c,d]=axes[Math.min(i,axes.length-1)];
    const shift=amount/Math.max(.3,1+a*c+b*d);
    return [x+(a+c)*shift,y+.48*(b+d)*shift];
  });
}
// Clip the offset line to the same diamond used by the station deck.
// This happens before projection so docking is invariant under orbit.
function gatePoint(p,arrive){
  const [a,b]=arrive?p.points.slice(-2).reverse():p.points;
  const c=origins[arrive?p.to:p.from];
  const x=a[0]-c[0],y=(a[1]-c[1])/.48,u=b[0]-a[0],v=(b[1]-a[1])/.48;
  let t=1;
  for(const [pos,vel,h] of [[x+y,u+v,112],[y-x,v-u,102]]){
    if(Math.abs(vel)>1e-7)t=Math.min(t,(Math.sign(vel)*h-pos)/vel);
  }
  return [a[0]+t*u,a[1]+.48*t*v];
}
function pairedTracks(){
  let html='';
  for(const k of Object.keys(bends)){
    const a=+k[0],b=+k[1];
    const directions=k==='12'||k==='24'?[[b,a]]:[[a,b],[b,a]];
    for(const [from,to] of directions){
      const points=trackPoints(from,to);
      const r={from,to,points};
      const line=railEnds(r).map(ground);
      const d=chain(line);
      html+=`<g class="linePair" data-a="${from}" data-b="${to}">
        <path d="${d}" stroke="var(--ink)" stroke-width="11"/>
        <path d="${d}" stroke="var(--paper)" stroke-width="8.5"/>
        <path d="${d}" stroke="var(--sub)" stroke-width="6.5" opacity=".7" stroke-dasharray="1 5.3"/>
      </g>`;
    }
  }
  return html;
}
