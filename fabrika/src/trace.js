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
function codeBlock(e){
  if(!e)return '';
  return `<div class="change" data-pin="git-${e.h}"><div class="row"><small>${actor(e)} · Git subject</small>
    ${sourceLink(e,e.h+' · '+e.t)}</div>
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
function reviewSource(e){
  const s=stages[e.s-1],failed=e===failureEvent;
  // The archive gives latency for the closing SHA and the one failed test only.
  const measured=failed||e.k==='PASS'&&e.h===s.sha;
  const section=measured&&!failed?s.req.find(r=>r.includes('latency'))?.split(':')[0]||'Requirements':'Decisions';
  // A decision can be committed later, or omitted from the published excerpts.
  const entry=ledgers().find(({book:{entry:line}})=>e.k==='CONTRACT'?
    line.startsWith('Received CONTRACTs')&&line.includes(actor(e)+' '+e.t+'Z'):
    line.includes(actor(e)+' '+e.k)&&line.includes(e.h.slice(0,7))&&line.includes(e.t+'Z'));
  const summary=e.k==='PASS'&&!measured?'This build passed. The ledger gives no latency figures for it.':receiptText(e);
  return `<section data-pin="source-${e.i}">
    <div class="row"><small>${measured?'Measurement':'Replay summary'} · ${esc(e.src)} · ${esc(section)}</small></div>
    ${measured?measure(s,failed):`<p>${summary}</p>`}
    ${e.h?revisionLink(e):''}
    ${entry?sourceLink(entry,actor(entry)+' · Ledger excerpt '+entry.h):''}
  </section>`;
}
function stationTrace(r){
  const c=cycle(),items=c.events.filter(e=>known(e)&&(e.r===r||routes(e).includes(r)));
  const pending=work.filter(j=>j.r===r),last=lastSeat(r);
  const commit=c.events.filter(e=>e.r===r&&e.files&&known(e)).at(-1);
  const assignment=pending.some(j=>j.start===c.open),opening=ledgers()[0];
  const review=last&&(r===3||r===4);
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
    ${r===0?bookBlock(ledgers().at(-1)):last?.k==='BUILD'&&last.h!==commit?.h?revisionLink(last):codeBlock(commit)}
    ${items.some(e=>e!==last&&!pending.some(j=>j.start===e))?`<p class="meta">Earlier records</p>${items.filter(e=>e!==last&&!pending.some(j=>j.start===e)).reverse().map(traceRow).join('')}`:''}`;
}
actions.trace=()=>{
  const c=cycle(),rows=c.events.filter(e=>seat<0||e.r===seat||routes(e).includes(seat));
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
