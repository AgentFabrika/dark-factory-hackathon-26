function sourceLink(e,label){
  return seat<0&&e.i===idx?`<b>${esc(label)}</b>`:
    `<button class="link" data-go="${e.i}">${esc(label)} ↗</button>`;
}
function bookBlock(b){
  if(!b)return '<p class="meta">The first ledger commit is pending.</p>';
  return `<section class="book" data-pin="book-${b.h}"><div class="row">${sourceLink(b,`ledger-${b.s}.md`)}<code>${b.t} · ${b.h}</code></div>
  <div class="paperdoc"><small>${actor(b)} · Ledger excerpt</small><p>${excerpt(b.book.entry)}</p>
    <small>Expected next record</small><p>${esc(b.book.wait)}</p>
    <div class="row"><code>${b.book.checks.length} / ${stages[b.s-1].req.length} checked</code>
    <button class="link" data-action="ledger">Read revisions ↗</button></div></div></section>`;
}
function excerpt(text){
  return esc(text).replace(/\x60([^\x60]+)\x60/g,'<code>$1</code>').replaceAll('\n','<br>');
}
function codeBlock(e,inline=false){
  if(!e)return '';
  return `<div class="change" data-pin="git-${e.h}"><div class="row"><small>${actor(e)} · Git subject</small>
    ${inline?`<code>${e.h}</code>`:sourceLink(e,e.h+' · '+e.t)}</div>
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
function revisionLink(e){
  const git=previousCommit(e);
  if(!git||git.s!==e.s)return '';
  const files=git.files.length===1?git.files[0][2]:git.files.length+' files changed';
  return `<div class="row">${sourceLink(git,'Git '+git.h+' · '+actor(git))}<code>${esc(files)}</code></div>`;
}
function ledgerFor(e){
  // A decision can be committed later, or omitted from the published excerpts.
  return ledgers().find(({book:{entry:line}})=>e.k==='CONTRACT'?
    line.startsWith('Received CONTRACTs')&&line.includes(actor(e)+' '+e.t+'Z'):
    line.includes(actor(e)+' '+e.k)&&line.includes(e.h.slice(0,7))&&line.includes(e.t+'Z'));
}
function reviewSource(e,inline=false){
  const entry=ledgerFor(e);
  const s=stages[e.s-1],failed=e===failureEvent;
  // The archive gives latency for the closing SHA and the one failed test only.
  const measured=failed||e.k==='PASS'&&e.h===s.sha;
  const section=measured&&!failed?s.req.find(r=>r.includes('latency'))?.split(':')[0]||'Requirements':'Decisions';
  const summary=e.k==='PASS'&&!measured?'This build passed. The ledger gives no latency figures for it.':receiptText(e);
  return `<section data-pin="source-${e.i}">
    <div class="row"><small>${measured?'Measurement':'Replay summary'} · ${esc(e.src)} · ${esc(section)}</small></div>
    ${measured?measure(s,failed):`<p>${summary}</p>`}
    ${!inline&&e.h?revisionLink(e):''}
    ${entry?inline?`<details><summary class="traceBar">${actor(entry)} · Ledger excerpt ${entry.h}</summary><div class="paperdoc">${excerpt(entry.book.entry)}</div></details>`:sourceLink(entry,actor(entry)+' · Ledger excerpt '+entry.h):''}
  </section>`;
}
// Only show full line numbers where the archived hunk agrees with Git's numstat.
function recordedPatch(e,file){
  const [plus,minus,path]=file,hunks=traceHunks[e.full]?.[path];
  if(!hunks)return;
  let added=0,removed=0;
  for(const [,,lines] of hunks)for(const l of lines){
    if(l[0]==='+')added++;
    if(l[0]==='-')removed++;
  }
  return added===+plus&&removed===+minus?hunks:null;
}
function patchRows(hunks,compact=false){
  return hunks.map(([old,next,lines])=>{
    const start=`<div class="patchGap">@@ −${old} +${next} @@</div>`;
    const rows=lines.map(line=>{
      const sign=line[0],a=sign==='+'?'':old++,b=sign==='-'?'':next++;
      if(compact&&sign===' ')return '';
      return `<div class="patchRow" data-op="${sign}"><span>${a}</span><span>${b}</span><span>${sign}</span><code>${esc(line.slice(1))}</code></div>`;
    });
    return (compact?'':start)+rows.join('');
  }).join('');
}
function traceFile(e,file,i){
  const [a,d,path]=file,cut=path.lastIndexOf('/')+1;
  const name=`<code>${esc(path.slice(0,cut))}<b>${esc(path.slice(cut))}</b></code>`;
  const label=name+`<code>${a==='-'?'Binary':`+${a} −${d}`}</code>`;
  const hunks=recordedPatch(e,file);
  if(hunks&&Number(a)+Number(d)<=6)return `<details class="traceSmall" open><summary class="tracePath">${label}</summary>${patchRows(hunks,true)}</details>`;
  if(hunks)return `<button class="tracePath" data-patch="${e.i}.${i}" aria-expanded="false">${label}<span>↗</span></button>`;
  const sample=e.samples?.find(([p])=>p===path);
  if(!sample)return `<div class="tracePath">${label}</div>`;
  return `<details><summary class="tracePath">${label}</summary><small>Selected definitions · excerpt</small><pre>${esc(sample[1].join('\n'))}</pre></details>`;
}
function traceCommit(e){
  const partial=e.files.some(f=>!recordedPatch(e,f));
  return `<section class="traceCommit" data-pin="git-${e.h}">
    <details><summary class="traceBar"><code>${e.t} · ${e.h}</code><span>Git subject</span></summary>
      <p class="paperdoc">${esc(e.d)}</p></details>
    ${partial?'<small>File counts and available excerpts</small>':''}
    ${e.files.map((f,i)=>traceFile(e,f,i)).join('')}</section>`;
}
function openPatch(button){
  const [index,n]=button.dataset.patch.split('.').map(Number),e=log[index];
  if(!known(e)||e.s!==cycle().s||e.r!==seat)return;
  const file=e.files[n],hunks=recordedPatch(e,file);
  if(!hunks)return;
  const existing=$('traceReader'),same=button.getAttribute('aria-expanded')==='true';
  if(existing)closePatch();
  if(same)return;
  const [a,d,path]=file;
  button.setAttribute('aria-expanded','true');
  const box=document.createElement('section');
  box.id='traceReader';
  box.setAttribute('aria-label','Git diff · '+path);
  box.innerHTML=`<div class="patchHead">
    <div class="row"><button class="link" data-close-patch>← Back to ${actor(e)}</button><code>${e.h} · ${e.t} UTC</code></div>
    <div class="row"><b>${esc(path)}</b><code>+${a} −${d}</code></div>
    <small>Old　New　　 − Removed　 + Added</small></div>
    <div class="patchScroll" tabindex="0" role="region" aria-label="Changed lines">${patchRows(hunks)}</div>`;
  $('detail').arrival?.cancel();
  $('detail').append(box);
  box.querySelector('.patchScroll').focus({preventScroll:true});
}
function closePatch(){
  $('traceReader')?.remove();
  const b=document.querySelector('#detail [data-patch][aria-expanded=true]');
  b?.setAttribute('aria-expanded','false');
  b?.focus({preventScroll:true});
}
function traceVersionLink(e){
  return `<button class="link traceRevision" data-revision="${e.i}">Build ${e.h} ↗</button>`;
}
function taskRecord(j){
  const a=operation(j),e=j.start,end=a.observed;
  const build=e.k==='BUILD'?e:end?.k==='BUILD'?end:null;
  const input=build?traceVersionLink(build):`<code>${a.input} · ${a.revision||a.basis}</code>`;
  const opening=e.k==='OPEN'&&ledgers()[0];
  const desc=a.kind==='define'?a.rule:a.brief;
  const commits=cycle().events.filter(t=>t.r===j.r&&t.files&&e.i<t.i&&t.i<j.end.i&&known(t));
  return `<section class="stationWork traceTask" data-pin="reply-${j.end.i}">
    <div class="row"><small>${end?'Last task':'Open task'}</small><code>${roles[j.from].name} · ${e.bound?'≤ ':''}${e.t}</code></div>
    <h3>${a.title}</h3><p>${desc}</p>
    <div class="row">${input}<b>${end?end.k+' · '+end.t:'Awaiting '+a.expected}</b></div>
    <div class="traceOperations">${end?'':`<button class="link" data-job="${j.end.i}">Inspect packet ↗</button>`}
    <details ${parcel?.job===j?'open':''}><summary class="traceBar">Task history</summary>
      <div class="paperdoc">
        <small>Recorded input · ${e.bound?'by ':''}${e.t}</small>
        <p>${a.input} · ${a.basis}</p>
        ${opening?`<small>${actor(opening)} · Ledger excerpt · ${opening.h}</small><p>${excerpt(opening.book.entry)}</p>`:''}
        ${e.k==='OPEN'?'<p>Original BAND message unavailable.</p>':''}
        <small>Start condition</small><p>${a.guard}</p>
        ${a.rule!==desc?`<small>Mandate</small><p>${a.rule}</p>`:''}
        <small>Send ${a.expected} to</small><p>${a.recipients}</p>
        ${a.due?`<p>Window ends · ${stamp(a.due)} UTC</p>`:''}
        ${commits.map(t=>`<small>${actor(t)} · Git subject · ${t.t}</small><p><code>${t.h}</code> ${esc(t.d)}</p>`).join('')}
        ${end?`<small>Recorded reply · ${end.t}</small><p>${end.k} ${end.h}</p>`:''}
      </div>
    </details></div>
    ${end?'':`<button class="solid traceBar" data-go="${j.end.i}" data-seat="${j.r}"><span>Jump to reply</span><code>${j.end.t} →</code></button>`}
  </section>`;
}
function traceVerdict(e,open=false){
  return `<details class="traceVerdict" data-pin="trace-${e.i}" ${open?'open':''}>
    <summary class="traceBar"><code>${e.t}</code><b>${e.k} ${e.h}</b></summary>
    ${reviewSource(e,true)}
    ${e.h?traceVersionLink(e):''}
  </details>`;
}
function workTrace(r,c,pending,last){
  const own=c.events.filter(e=>known(e)&&e.r===r).reverse();
  const latest=c.jobs.filter(j=>j.r===r&&known(j.end)).sort((a,b)=>b.end.i-a.end.i)[0];
  const tasks=pending.length?pending:latest?[latest]:[];
  const changes=own.filter(e=>e.files);
  const outputs=r===1?
    changes.slice(0,2).map(traceCommit).join(''):
    own.map(e=>traceVerdict(e,e===last&&(!pending.length||e.k!=='CONTRACT'))).join('');
  const previous=r===1?own.filter(e=>!changes.slice(0,2).includes(e)):[];
  return `<div class="traceStation" data-event="${idx}">
    <div class="row"><h2><span>${two(r+1)}</span>${roles[r].name}</h2><button class="link" data-action="follow">← Follow flow</button></div>
    ${tasks.length?tasks.map(taskRecord).join(''):`<p>${roles[r].desc}</p>`}
    ${r===1&&policyGate()&&!known(c.handoff)?gateNote():''}
    <div class="row traceLabel"><b>${roles[r].name}’s ${r===1?'changes':'outputs'}</b><small>Stage ${c.s}${r===1&&changes.length?' · last '+Math.min(changes.length,2):''}</small></div>
    ${outputs||`<p class="line">No ${r===1?'commit':'reply'} recorded yet.</p>`}
    ${previous.length?`<details><summary class="traceBar">Other Builder records</summary>${previous.map(traceRow).join('')}</details>`:''}
    <div class="row"><button class="link" data-action="mandate">Read mandate ↗</button><button class="link" data-action="trace">Station trace ↗</button></div>
    <button class="link" data-action="req">Stage requirements ↗</button>
  </div>`;
}
// A measured build is a separate scope. An earlier PASS must never follow HEAD.
function showTraceVersion(button){
  const e=log[+button.dataset.revision],c=cycle();
  const v=c.versions.find(x=>x.e.h===e.h);
  if(!v||!known(v.e)||e.s!==c.s)return;
  const git=previousCommit(v.e),s=stages[c.s-1];
  const handoff=e.h===s.sha&&known(c.handoff)?previousCommit(c.handoff):null;
  const rows=c.events.filter(a=>known(a)&&(a===git||a===handoff||
    a.h===e.h&&['BUILD','ACCEPT','PASS','FAIL'].includes(a.k)));
  const receipt=known(v.test)&&ledgerFor(v.test);
  if(receipt)rows.push(receipt);
  const home=document.querySelector('#detail .traceStation');
  const panel=document.createElement('div');
  panel.className='traceVersion';
  panel.innerHTML=`<div class="row"><button class="link" data-close-version>← ${roles[seat].name}</button><small>Build history</small></div>
    <h2>${e.h}</h2>
    ${handoff?`<p>policy.py matches the handoff · Git blob <code>${s.blob}</code></p>`:''}
    ${rows.map(a=>`<details ${a===git&&a.samples?'open':''}>
      <summary class="traceBar"><code>${a.t}</code><b>${actor(a)} · ${a===handoff?'Policy input':a.book?'Ledger':a.k}</b></summary>
      ${a.book?`<div class="paperdoc"><small>Ledger excerpt · ${a.h}</small><p>${excerpt(a.book.entry)}</p></div>`:
        a.files?codeBlock(a,true):a===v.test||a===v.check?reviewSource(a,true):`<small>Replay summary</small><p>${explanation(a)}</p>`}
    </details>`).join('')}`;
  const scroll=$('detail').scrollTop;
  home.hidden=true;
  $('detail').append(panel);
  $('detail').scrollTop=0;
  const back=panel.querySelector('[data-close-version]');
  back.onclick=()=>{
    panel.remove();home.hidden=false;$('detail').scrollTop=scroll;
    button.focus({preventScroll:true});
  };
  back.focus({preventScroll:true});
}
// The reader belongs to the current station DOM. A seek to a new event
// replaces it with the rest of the inspector, without changing camera state.
$('detail').addEventListener('click',ev=>{
  const b=ev.target.closest('button,summary');
  if(!b||!onScreen||!b.closest('.traceStation,.traceVersion,#traceReader'))return;
  if(run&&b.matches('[data-patch],[data-revision],[data-job],[data-go],summary'))pause();
  if(b.hasAttribute('data-patch'))openPatch(b);
  if(b.hasAttribute('data-close-patch'))closePatch();
  if(b.hasAttribute('data-revision')){
    if($('traceReader'))closePatch();
    showTraceVersion(b);
  }
});
window.addEventListener('keydown',ev=>{
  if(!onScreen||$('modal').open||$('write').open||$('pair')?.open)return;
  const reader=$('traceReader'),back=document.querySelector('#detail [data-close-version]');
  if(ev.key==='Escape'&&(reader||back)){
    ev.preventDefault();ev.stopImmediatePropagation();
    if(reader)closePatch();else back.click();
  }else if(reader&&ev.target instanceof Node&&reader.contains(ev.target)||ev.target.matches?.('#detail summary')&&ev.key===' '){
    ev.stopImmediatePropagation();
  }
},true);
function stationTrace(r){
  const c=cycle(),items=c.events.filter(e=>known(e)&&(e.r===r||routes(e).includes(r)));
  const pending=work.filter(j=>j.r===r),last=lastSeat(r);
  if(r===1||r===4)return workTrace(r,c,pending,last);
  const commit=c.events.filter(e=>e.r===r&&e.files&&known(e)).at(-1);
  const assignment=pending.some(j=>j.start===c.open),opening=ledgers()[0];
  const review=last&&r===3;
  const output=last?`<p class="meta">Last output</p>${traceRow(last)}${review?reviewSource(last):''}`:'';
  const showFirst=review&&(!pending.length||last.k!=='CONTRACT');
  return `<div class="row"><small>Station ${two(r+1)} · stage ${c.s}</small><button class="link" data-action="follow">← Follow flow</button></div>
    <div class="row"><h2>${roles[r].name}</h2>
      ${assignment?`<div>${opening?sourceLink(opening,actor(opening)+' · ledger-'+c.s+'.md'):'Ledger pending'}<br><small>BAND text unavailable</small></div>`:''}
    </div>
    ${showFirst?output:''}
    ${pending.map(j=>stationWork(j)+(j.start.k==='BUILD'?revisionLink(j.start):'')).join('')}
    ${!pending.length&&!review?`<p>${roles[r].desc}</p>`:''}
    ${r===0&&work.length&&!policyGate()?`<div class="line"><b>${stationSummary(0).title}</b><p>${stationSummary(0).brief}</p>${work.map(waitLine).join('')}</div>`:''}
    <div class="row"><button class="link" data-action="mandate">Read mandate ↗</button><button class="link" data-action="trace">Full stage trace ↗</button></div>
    ${r<=2&&policyGate()&&!known(c.handoff)?gateNote():''}
    ${!pending.length&&!work.some(j=>r===0)?`<div class="row line"><small>At this point</small><b>${labels[r][0]}</b></div>`:''}
    ${[0,1,2,4].includes(r)?stageOutput():''}
    ${showFirst?'':output}
    ${r===0?bookBlock(ledgers().at(-1)):codeBlock(commit)}
    ${items.some(e=>e!==last&&!pending.some(j=>j.start===e))?`<p class="meta">Earlier records</p>${items.filter(e=>e!==last&&!pending.some(j=>j.start===e)).reverse().map(traceRow).join('')}`:''}`;
}
actions.trace=()=>{
  const c=cycle(),rows=c.events.filter(e=>seat<0||e.r===seat||seat!==1&&seat!==4&&routes(e).includes(seat));
  modal('Stage '+c.s+' / '+(seat<0?'All stations':roles[seat].name)+' / '+rows.length+' records',
    `<p>Git rows show commit subjects. Other rows summarize the archive. Routes follow the role contracts. Select a record to visit its moment in the run.</p>`+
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

// Reviewed Run 08 hunks from agent-history.bundle (git show -U1). Only these
// three source files are included. Match on the full Git object ID and path.
const traceHunks={
  'f8c30c4359423fd188e57a8609693e9c0c5f24fc':{
    'stage-1/INTERFACE.md':[
      [10,10,[
        " # stage-1/policy.py",
        "-def build_plan(snapshot: dict) -> list[dict]: ...",
        "+def plan_upgrades(snapshot: dict) -> list[dict]: ...",
        "+# `build_plan(snapshot)` is also accepted.",
        " ```"
      ]],
      [17,18,[
        " ",
        "-## Input snapshot (deep copy, JSON-serialisable)",
        "+## Input snapshot (fresh copy, JSON-serialisable)",
        " "
      ]],
      [23,24,[
        "   \"slots\": 12,",
        "+  \"last_day\": 7,",
        "   \"highest_day\": 7,",
        "   \"budget_ms\": 400,",
        "+  \"teams\": [\"t1\"],",
        "   \"deployments\": ["
      ]],
      [31,34,[
        "   ],",
        "-  \"releases\": {\"libz\": [\"1.0.0\", \"1.2.0\"]},",
        "+  \"releases\": [{\"package\": \"libz\", \"version\": \"1.0.0\", \"day\": 0}],",
        "+  \"releases_by_package\": {\"libz\": [{\"version\": \"1.0.0\", \"day\": 0}]},",
        "   \"advisories\": ["
      ]],
      [42,46,[
        "      \"exploited\": false, \"overdue\": false}",
        "-  ]",
        "+  ],",
        "+  \"scan_summary\": {\"scan_count\": 3,",
        "+    \"by_deployment\": {\"d1\": {\"count\": 1, \"first_day\": 4, \"last_day\": 4,",
        "+                             \"change_days\": [4]}}},",
        "+  \"changes\": [{\"deployment_id\": \"d1\", \"day\": 5, \"criticality\": 5}],",
        "+  \"change_summary\": {\"count\": 1, \"last_day\": 5,",
        "+    \"by_deployment\": {\"d1\": {\"count\": 1, \"last_day\": 5}}},",
        "+  \"plans\": [],",
        "+  \"plan_summary\": {\"count\": 0, \"days\": [], \"slots_by_day\": {},",
        "+    \"upgrades_by_day\": {}, \"upgrades_by_deployment\": {}},",
        "+  \"exposure_summary\": {\"opened_count\": 1, \"closed_count\": 0,",
        "+    \"opened_by_day\": {\"4\": 1}, \"closed_by_day\": {},",
        "+    \"by_deployment\": {\"d1\": {\"opened\": 1, \"closed\": 0, \"open_days\": 4}}}",
        " }"
      ]],
      [49,65,[
        "   the values in force on plan day `day` (a change applies from its day on).",
        "-- `releases`: every released package, versions ascending (semver order).",
        "-- `advisories`: sorted by `advisory_id`, all published advisories.",
        "-- `open_exposures`: all open exposures on `highest_day` (which equals `day` for a valid new",
        "-  plan), sorted by `deployment_id` then `advisory_id`.",
        "+- Full histories: `releases`, `releases_by_package`, `advisories`, `changes`, `plans`.",
        "+- Bounded summaries: `scan_summary`, `exposure_summary` (and `change_summary`,",
        "+  `plan_summary` alongside the full lists).",
        "+- `open_exposures`: all open exposures, sorted by `deployment_id` then `advisory_id`.",
        " - Every field the service knows about the state needed to evaluate rules 3 and 4 is present.",
        "-  If Optimizer needs any additional derived field that the service can know, ask in CONTRACT",
        "-  and Builder will add it.",
        " "
      ]],
      [59,73,[
        " ",
        "-A JSON-serialisable list of upgrades, each a dict:",
        "+A JSON-serialisable list of upgrades, each a dict (contract: deterministic `deployment_id`",
        "+then `package` order):",
        " "
      ]],
    ],
    'stage-1/app/policy_runner.py':[
      [69,69,[
        " ",
        "+def _scan_summary(svc):",
        "+    by_dep = {}",
        "+    for scan in svc.scans:",
        "+        dep_id = scan[\"deployment_id\"]",
        "+        day = scan[\"day\"]",
        "+        entry = by_dep.get(dep_id)",
        "+        if entry is None:",
        "+            entry = {\"count\": 0, \"first_day\": day, \"last_day\": day, \"change_days\": []}",
        "+            by_dep[dep_id] = entry",
        "+        entry[\"count\"] += 1",
        "+        if day < entry[\"first_day\"]:",
        "+            entry[\"first_day\"] = day",
        "+        if day > entry[\"last_day\"]:",
        "+            entry[\"last_day\"] = day",
        "+        if not entry[\"change_days\"] or entry[\"change_days\"][-1] != day:",
        "+            entry[\"change_days\"].append(day)",
        "+    return {\"scan_count\": len(svc.scans), \"by_deployment\": by_dep}",
        "+",
        "+",
        "+def _change_summary(svc):",
        "+    by_dep = {}",
        "+    last_day = None",
        "+    for change in svc.changes:",
        "+        dep_id = change[\"deployment_id\"]",
        "+        day = change[\"day\"]",
        "+        entry = by_dep.get(dep_id)",
        "+        if entry is None:",
        "+            entry = {\"count\": 0, \"last_day\": day}",
        "+            by_dep[dep_id] = entry",
        "+        entry[\"count\"] += 1",
        "+        if day > entry[\"last_day\"]:",
        "+            entry[\"last_day\"] = day",
        "+        if last_day is None or day > last_day:",
        "+            last_day = day",
        "+    return {\"count\": len(svc.changes), \"last_day\": last_day, \"by_deployment\": by_dep}",
        "+",
        "+",
        "+def _plan_summary(svc):",
        "+    days = []",
        "+    slots_by_day = {}",
        "+    upgrades_by_day = {}",
        "+    upgrades_by_deployment = {}",
        "+    for plan in svc.plans_list:",
        "+        day_text = str(plan[\"day\"])",
        "+        days.append(plan[\"day\"])",
        "+        slots_by_day[day_text] = plan[\"slots\"]",
        "+        upgrades_by_day[day_text] = len(plan[\"upgrades\"])",
        "+        for upgrade in plan[\"upgrades\"]:",
        "+            dep_id = upgrade[\"deployment_id\"]",
        "+            upgrades_by_deployment[dep_id] = upgrades_by_deployment.get(dep_id, 0) + 1",
        "+    return {",
        "+        \"count\": len(svc.plans_list),",
        "+        \"days\": sorted(days),",
        "+        \"slots_by_day\": slots_by_day,",
        "+        \"upgrades_by_day\": upgrades_by_day,",
        "+        \"upgrades_by_deployment\": upgrades_by_deployment,",
        "+    }",
        "+",
        "+",
        "+def _exposure_summary(svc, day):",
        "+    by_dep = {dep_id: {\"opened\": 0, \"closed\": 0, \"open_days\": 0}",
        "+              for dep_id in svc.deployments}",
        "+    opened_by_day = {}",
        "+    closed_by_day = {}",
        "+    closed_count = 0",
        "+    current_day = max(day, svc.accepted_day)",
        "+    for exp in svc.exposures_all:",
        "+        dep_id = exp[\"deployment_id\"]",
        "+        entry = by_dep.get(dep_id)",
        "+        if entry is None:",
        "+            entry = {\"opened\": 0, \"closed\": 0, \"open_days\": 0}",
        "+            by_dep[dep_id] = entry",
        "+        entry[\"opened\"] += 1",
        "+        opened_text = str(exp[\"opened_day\"])",
        "+        opened_by_day[opened_text] = opened_by_day.get(opened_text, 0) + 1",
        "+        if exp[\"closed_day\"] is not None:",
        "+            closed = exp[\"closed_day\"]",
        "+            closed_count += 1",
        "+            entry[\"closed\"] += 1",
        "+            closed_text = str(closed)",
        "+            closed_by_day[closed_text] = closed_by_day.get(closed_text, 0) + 1",
        "+            held = max(0, closed - exp[\"opened_day\"])",
        "+        else:",
        "+            held = max(0, current_day - exp[\"opened_day\"] + 1)",
        "+        entry[\"open_days\"] += held",
        "+    return {",
        "+        \"opened_count\": len(svc.exposures_all),",
        "+        \"closed_count\": closed_count,",
        "+        \"opened_by_day\": opened_by_day,",
        "+        \"closed_by_day\": closed_by_day,",
        "+        \"by_deployment\": by_dep,",
        "+    }",
        "+",
        "+",
        " def build_snapshot(svc, day, slots):",
        "-    \"\"\"Deep-copied JSON-serialisable snapshot handed to the policy module.\"\"\"",
        "+    \"\"\"Deep-copied JSON-serialisable snapshot handed to the policy module.",
        "+",
        "+    Includes the full histories of releases, advisories, changes and plans and bounded",
        "+    summaries for scans and exposure lifetimes, matching the Optimizer's CONTRACT.",
        "+    \"\"\"",
        "     deployments = []"
      ]],
      [83,181,[
        "         })",
        "-    releases = {}",
        "-    for package in sorted(svc.versions_sorted):",
        "-        releases[package] = [text for _tuple, text in svc.versions_sorted[package]]",
        "+    releases = [{\"package\": row[\"package\"], \"version\": row[\"version\"], \"day\": row[\"day\"]}",
        "+                for row in svc.releases]",
        "+    releases_by_package = {}",
        "+    for row in svc.releases:",
        "+        releases_by_package.setdefault(row[\"package\"], []).append(",
        "+            {\"version\": row[\"version\"], \"day\": row[\"day\"]})",
        "     advisories = [_advisory_view(svc.advisories[a]) for a in sorted(svc.advisories)]"
      ]],
      [101,202,[
        "         })",
        "+    changes = [copy.deepcopy(row) for row in svc.changes]",
        "+    plans = [{\"day\": plan[\"day\"], \"slots\": plan[\"slots\"],",
        "+              \"upgrades\": [dict(u) for u in plan[\"upgrades\"]]}",
        "+             for plan in svc.plans_list]",
        "     return {"
      ]],
      [104,209,[
        "         \"slots\": slots,",
        "+        \"last_day\": svc.accepted_day,",
        "         \"highest_day\": day if day >= svc.accepted_day else svc.accepted_day,",
        "         \"budget_ms\": POLICY_BUDGET_MS,",
        "+        \"teams\": sorted(svc.teams.keys()),",
        "         \"deployments\": deployments,",
        "         \"releases\": releases,",
        "+        \"releases_by_package\": releases_by_package,",
        "         \"advisories\": advisories,",
        "         \"open_exposures\": exposures,",
        "+        \"scan_summary\": _scan_summary(svc),",
        "+        \"changes\": changes,",
        "+        \"change_summary\": _change_summary(svc),",
        "+        \"plans\": plans,",
        "+        \"plan_summary\": _plan_summary(svc),",
        "+        \"exposure_summary\": _exposure_summary(svc, day),",
        "     }"
      ]],
      [213,327,[
        "         self._module = None",
        "+        self._function = None",
        "         self._load_error = None"
      ]],
      [228,343,[
        "             spec.loader.exec_module(module)",
        "-            if not callable(getattr(module, \"build_plan\", None)):",
        "-                self._load_error = \"policy module has no build_plan\"",
        "+            function = getattr(module, \"build_plan\", None)",
        "+            if not callable(function):",
        "+                function = getattr(module, \"plan_upgrades\", None)",
        "+            if not callable(function):",
        "+                self._load_error = \"policy module has no build_plan or plan_upgrades\"",
        "                 return",
        "             self._module = module",
        "+            self._function = function",
        "         except Exception as exc:  # noqa: BLE001"
      ]],
      [238,357,[
        "         self._load()",
        "-        if self._module is None:",
        "+        if self._module is None or self._function is None:",
        "             raise RuntimeError(self._load_error or \"policy module unavailable\")",
        "+        function = self._function",
        "         holder = {}"
      ]],
      [244,364,[
        "             try:",
        "-                holder[\"value\"] = self._module.build_plan(copy.deepcopy(snapshot))",
        "+                # `snapshot` is a fresh copy owned by this call; the module may keep or",
        "+                # mutate it without touching service state.",
        "+                holder[\"value\"] = function(snapshot)",
        "             except BaseException as exc:  # noqa: BLE001"
      ]],
    ],
  },
  'cf1e5c01613bdb2399be9b9a2b8d39b5675eac5c':{
    'stage-1/app/config.py':[
      [7,7,[
        " ",
        "-POLICY_SWITCH = \"reference\"",
        "+POLICY_SWITCH = \"optimized\""
      ]],
    ],
  },
};
