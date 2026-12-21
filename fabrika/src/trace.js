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
    <h2>${roles[r].name}</h2>
    ${pending.length?'':`<p>${roles[r].desc}</p>`}
    ${pending.map(stationWork).join('')}
    ${r===0&&work.length&&!policyGate()?`<div class="line"><b>${stationSummary(0).title}</b><p>${stationSummary(0).brief}</p>${work.map(waitLine).join('')}</div>`:''}
    <div class="row"><button class="link" data-action="mandate">Read mandate ↗</button><button class="link" data-action="trace">Full stage trace ↗</button></div>
    ${r<=2&&policyGate()&&!known(c.handoff)?gateNote():''}
    ${!pending.length&&!work.some(j=>r===0)?`<div class="row line"><small>At this point</small><b>${labels[r][0]}</b></div>`:''}
    ${[0,1,2,4].includes(r)?stageOutput():''}
    ${last?`<p class="meta">Last output</p>${traceRow(last)}`:''}
    ${r===0?bookBlock(ledgers().at(-1)):r===1||r===2?codeBlock(commit):last?`<p>${explanation(last)}</p>`:''}
    ${items.some(e=>e!==last&&!pending.some(j=>j.start===e))?`<p class="meta">Earlier records</p>${items.filter(e=>e!==last&&!pending.some(j=>j.start===e)).reverse().map(traceRow).join('')}`:''}`;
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
