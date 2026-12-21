// View names are URL paths. A snapshot can be compared without sharing its review token.
const viewKey=location.pathname.split('/').filter(Boolean)[0]?.replace(/^(index|Fabrika)\.html$/,'')||'ata';
const options=new URLSearchParams(location.search),embedded=options.get('embed')==='1'&&parent!==window;
const viewNames={ata:'Ata',irem:'İrem','lab-swiss':'Swiss','lab-bauhaus':'Bauhaus','lab-japan':'Japanese Industrial',
  'lab-brutalist':'Brutalist Industrial','lab-computational':'Computational','lab-retro':'Retro-futurism'};
const viewName=k=>viewNames[k]||k.replace(/^lab-/,'');
const routeTo=k=>k==='ata'?'/':'/'+k+'/';
let releases={},firstFetch=true,selectedView=viewKey,unread=new Set(),paired=null;
const palettes={orange:['Orange','#fe4c06'],blue:['Cobalt','#1b50c2'],sky:['Azure','#1573da']};
function palette(id,remember){
  if(remember)try{localStorage.setItem('fabrika:palette',id)}catch{}
  const color=palettes[id];
  if(color)document.documentElement.style.setProperty('--accent',color[1]);
  else document.documentElement.style.removeProperty('--accent');
  all('[data-color]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.color===id)));
}
function urlFor(key,revision='',compare=false){
  const u=new URL(routeTo(key),location.origin);
  if(revision)u.searchParams.set('rev',revision);
  if(compare)u.searchParams.set('embed','1');
  u.hash=state()+(compare?'':(panel?'&p='+panel:'')+(board?'&review='+board:'')+(run?'&play=resume':''));
  return u.href;
}
function visit(key,sha=''){
  if(!releases[key]||$('write').open)return;
  if(hooks.save&&!hooks.save())return;
  const url=urlFor(key,sha);
  if(new URL(url).pathname===location.pathname&&new URL(url).search===location.search){
    history.replaceState(null,'',url);location.reload();
  }else location.assign(url);
}
function versionsLoaded(views){
  if(!views||!Object.keys(views).length)return;
  const changed=Object.keys(views).filter(k=>!firstFetch&&views[k][0].sha!==releases[k]?.[0].sha);
  releases=views;
  if(firstFetch&&views[viewKey]?.[0].build!==VER&&!options.has('rev')&&views[viewKey])changed.push(viewKey);
  const loaded=firstFetch;firstFetch=false;
  if(!changed.length){
    if(loaded&&!$('releasePanel').hidden)showVersions(selectedView);
    return;
  }
  for(const k of changed)unread.add(k);
  $('versions').classList.add('news');
  const k=changed.at(-1),r=views[k][0];
  $('arrival').innerHTML=`<div class="row"><b>${esc(viewName(k))} · new version</b>
    <button data-dismiss aria-label="Dismiss update">×</button></div><p>${esc(r.title)}</p>
    ${r.changes.map(s=>`<div class="bullet">· ${esc(s)}</div>`).join('')}
    <div class="row"><button class="link" data-list="${k}">See updates (${unread.size})</button>
    <button class="solid" data-visit="${k}">${k===viewKey?'Load update':'Open view'} ↗</button></div>`;
  $('arrival').hidden=false;settle($('arrival'));
  if(!$('releasePanel').hidden)showVersions(selectedView);
}
function showVersions(key=viewKey){
  const el=$('releasePanel');el.hidden=false;$('arrival').hidden=true;
  if(!$('todo').hidden)$('progress').click();
  selectedView=key;
  unread.delete(key);$('versions').classList.toggle('news',unread.size>0);
  const items=releases[key]||[],head=items[0],active=key===viewKey;
  const loadedVersion=releases[viewKey]?.find(r=>r.build===VER)?.sha;
  const chosen=options.get('rev')||loadedVersion;
  el.innerHTML=`<div class="row"><small>Fabrika / Versions</small><button data-close-views aria-label="Close versions">×</button></div>
    <div class="viewgrid">${Object.keys(releases).map(k=>`<button data-list="${k}" aria-pressed="${key===k}">${esc(viewName(k))}${unread.has(k)?' ●':''}</button>`).join('')}</div>
    ${!head?'<p>Checking for builds…</p>':`<div class="row"><h3>${esc(viewName(key))}</h3>
    ${!active||chosen!==head.sha?`<div><button class="link" data-compare="${key}" data-sha="${head.sha}">Compare</button>
    <button class="solid" data-visit="${key}">Open ↗</button></div>`:'<small>Current view</small>'}</div>
    <p class="meta">Published commits</p>
    ${items.map(r=>`<div class="release line"><div class="row"><code>${r.sha.slice(0,8)}</code><small>${new Date(r.at).toLocaleString(undefined,{dateStyle:'short',timeStyle:'short'})}</small></div>
      <b>${esc(r.title)}</b>${r.changes.map(s=>`<div class="bullet">· ${esc(s)}</div>`).join('')}
      ${active&&chosen===r.sha?'<p class="meta">On screen</p>':`<div><button class="link" data-compare="${key}" data-sha="${r.sha}">Compare</button><button class="link" data-visit="${key}" data-sha="${r.sha}">View revision ↗</button></div>`}</div>`).join('')}`}
    <div class="line"><small>Accent</small><div class="viewgrid colors">${Object.entries({auto:['Default'],...palettes}).map(([id,[name]])=>`<button data-color="${id}">${name}</button>`).join('')}</div></div>`;
  let theme='auto';try{theme=localStorage.getItem('fabrika:palette')||'auto'}catch{}
  palette(theme);$('versions').setAttribute('aria-expanded','true');
}
function closeVersions(){
  $('releasePanel').hidden=true;$('versions').setAttribute('aria-expanded','false');
}
function compareBuilds(key,sha){
  closeVersions();
  const origin=options.get('rev')||releases[viewKey]?.find(r=>r.build===VER)?.sha||'';
  const slots=[[viewKey,origin],[key,sha]];
  const box=$('pair');
  box.innerHTML=`<div class="cap"><button id="pairPlay">${run?'Pause':'Play'}</button><input id="pairTime" type="range" min="${first}" max="${last}" value="${Math.floor(clock)}" aria-label="Compare replay time"><code id="pairStamp"></code><button data-close-pair>Close ×</button></div>
  <div class="pairGrid">${slots.map(([k,h])=>`<section><div class="row"><b>${esc(viewName(k))} &nbsp; <code>${h.slice(0,8)}</code></b>
   <button class="link" data-visit="${k}" data-sha="${h}">Open ↗</button></div><iframe title="${esc(viewName(k))} preview"></iframe></section>`).join('')}</div>`;
  paired=all('#pair iframe');
  paired.forEach((f,i)=>{f.onload=()=>syncPair(true);f.src=urlFor(...slots[i],true)});
  box.showModal();$('pairTime').oninput=()=>{pause();seek(+$('pairTime').value);syncPair(true)};
  $('pairPlay').onclick=()=>{togglePlay();syncPair(true)};syncPair(true);
}
let pairFrame=0;
function syncPair(force=false){
  if(!paired)return;
  const now=performance.now();if(!force&&now-pairFrame<55)return;
  pairFrame=now;
  $('pairTime').value=Math.floor(clock);$('pairStamp').textContent=stamp(clock);
  $('pairPlay').textContent=run?'Pause':'Play';
  for(const f of paired)f.contentWindow?.postMessage({kind:'fabrika-time',idx,clock,progress,rolling:!!run},location.origin);
}
function bindVersions(){
  if(!hosted)return;
  let theme='auto';try{theme=localStorage.getItem('fabrika:palette')||'auto'}catch{}
  palette(theme);
  if(embedded){
    document.body.classList.add('embedded');
    window.addEventListener('message',ev=>{
      const m=ev.data;
      if(ev.source!==parent||ev.origin!==location.origin||m?.kind!=='fabrika-time'||!log[m.idx]||!Number.isFinite(m.clock))return;
      const change=idx!==m.idx;idx=m.idx;clock=m.clock;progress=m.progress;mode='floor';
      document.body.classList.toggle('rolling',m.rolling);
      if(change)render();else drawTime();
    });return;
  }
  $('progress').insertAdjacentHTML('beforebegin',`<button id="versions" aria-expanded="false" title="Versions and accent">${esc(viewName(viewKey))} ▾</button>`);
  document.body.insertAdjacentHTML('beforeend','<section id="releasePanel" class="popup" hidden></section><section id="arrival" class="popup" role="status" hidden></section><dialog id="pair"></dialog>');
  $('pair').onclose=()=>{paired=null;$('pair').replaceChildren()};
  $('versions').onclick=()=>$('releasePanel').hidden?showVersions():closeVersions();
  document.addEventListener('click',ev=>{
    if(!ev.target.closest('#versions,#releasePanel,#arrival'))closeVersions();
    const d=ev.target.closest('button')?.dataset;if(!d)return;
    if(d.list)showVersions(d.list);
    if(d.color)palette(d.color,true);
    if(d.visit)visit(d.visit,d.sha);
    if(d.compare)compareBuilds(d.compare,d.sha);
    if('dismiss' in d)$('arrival').hidden=true;
    if('closeViews' in d)closeVersions();
    if('closePair' in d)$('pair').close();
  });
  document.addEventListener('keydown',ev=>{if(ev.key==='Escape'&&!$('releasePanel').hidden){ev.stopImmediatePropagation();closeVersions()}},true);
}
