const viewKey=location.pathname.split('/').filter(Boolean)[0]?.replace(/^(index|Fabrika)\.html$/,'')||'ata';
const options=new URLSearchParams(location.search),embedded=options.get('embed')==='1'&&parent!==window;
const inDesk=options.get('slot')==='1'&&parent!==window&&!!parent.fabrikaDesk;
onScreen=!inDesk;explicitRevision=options.has('rev')&&!inDesk;
const viewNames={ata:'Ata','lab-integration':'Integration',irem:'İrem','lab-japan-time':'Japan × Time','lab-swiss':'Swiss','lab-bauhaus':'Bauhaus',
  'lab-japan':'Japanese Industrial','lab-brutalist':'Brutalist Industrial','lab-computational':'Computational','lab-retro':'Retro-futurism'};
const viewName=k=>viewNames[k]||workspaces[k]?.name||k.replace(/^lab-/,'');
function viewDescription(k){
  return workspaces[k]?.desc||({ata:'Original floor and ledger',irem:'İrem’s working branch','lab-japan-time':'Japanese Industrial · timed lanes · orange',
    'lab-japan':'Technical drawing · side index','lab-swiss':'Type grid · strong selection','lab-bauhaus':'Geometric markers · circular floor',
    'lab-brutalist':'Industrial lettering · carbon header','lab-computational':'Stage lengths · response intervals',
    'lab-retro':'Dark console · round controls'})[k]||releases[k]?.[0]?.title||'';
}
const routeTo=k=>k==='ata'?'/':'/'+k+'/';
let releases={},firstFetch=true,selectedView=viewKey,unread=new Set(),activeColor='auto',hot=true;
const palettes={orange:['Orange','#fe4c06'],blue:['Cobalt','#1b50c2'],sky:['Azure','#1573da']};
function palette(id,remember){
  activeColor=id;
  if(remember)try{localStorage.setItem('fabrika:palette',id)}catch{}
  const color=palettes[id];
  if(color)document.documentElement.style.setProperty('--accent',color[1]);
  else document.documentElement.style.removeProperty('--accent');
  all('[data-color]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.color===id)));
}
function visit(key,sha=''){
  if(!releases[key]||$('write').open||hooks.save&&!hooks.save())return;
  closeVersions();desk.switchTo(key,sha);
}
function acceptVersions(data){
  releases=data.views;firstFetch=false;worklist(data.tasks);
  try{hot=localStorage.getItem('fabrika:hot')!=='off'}catch{}
}
function versionsLoaded(views){
  if(!views||!Object.keys(views).length||!onScreen)return;
  const changed=Object.keys(views).filter(k=>!firstFetch&&views[k][0].sha!==releases[k]?.[0].sha);
  const initial=firstFetch;
  releases=views;
  if(initial&&views[viewKey]?.[0].build!==VER&&!explicitRevision&&views[viewKey])changed.push(viewKey);
  firstFetch=false;
  desk.update({views,tasks});
  if(initial){
    const comparison=options.get('compare');
    if(comparison&&comparison!==viewKey&&Object.hasOwn(views,comparison))desk.compare(comparison);
    else desk.prepare();
    if(options.has('agents')&&!comparison)showVersions(viewKey,true);
  }
  if(!changed.length){
    if(initial&&!options.has('agents')&&!$('releasePanel').hidden)showVersions(selectedView);
    return;
  }
  changed.forEach(k=>unread.add(k));
  $('versions').classList.add('news');
  const k=changed.includes(viewKey)?viewKey:changed.at(-1),r=views[k][0];
  $('arrival').innerHTML=`<div class="row"><b>${esc(viewName(k))} · new version</b>
    <button data-dismiss aria-label="Dismiss update">×</button></div><p>${esc(r.title)}</p>
    ${r.changes.map(s=>`<div class="bullet">· ${esc(s)}</div>`).join('')}
    <div class="row"><button class="link" data-list="${k}">See updates (${unread.size})</button>
    <button class="solid" data-visit="${k}">${k===viewKey?'Load update':'Open view'} ↗</button></div>`;
  $('arrival').hidden=false;settle($('arrival'));
  if(!$('releasePanel').hidden)showVersions(selectedView,!$('areaList').hidden);
  if(!desk.isComparing()&&changed.includes(desk.against()))desk.prime(desk.against());
  if(changed.includes(viewKey)&&hot&&!explicitRevision&&!deferUpdate()&&!desk.isComparing())desk.switchTo(viewKey,'',true);
}
function showVersions(key=viewKey,areas=!!workspaces[key]){
  const el=$('releasePanel');el.hidden=false;$('arrival').hidden=true;
  if(!$('todo').hidden)$('progress').click();
  selectedView=key;
  unread.delete(key);$('versions').classList.toggle('news',unread.size>0);
  const items=releases[key]||[],head=items[0],active=key===viewKey;
  const chosen=releases[viewKey]?.find(r=>r.build===VER)?.sha;
  const order=['ata','lab-integration','lab-japan-time','irem',...Object.keys(viewNames)];
  const rank=k=>order.includes(k)?order.indexOf(k):order.length;
  const keys=Object.keys(releases).sort((a,b)=>rank(a)-rank(b));
  const projects=Object.keys(workspaces).filter(k=>releases[k]),studies=keys.filter(k=>!workspaces[k]);
  areas=!!areas&&!!projects.length;
  el.innerHTML=`<div class="row"><div class="areaTabs">
    <button data-section="views" aria-pressed="${!areas}">Versions</button>
    ${projects.length?`<button data-section="agents" aria-pressed="${areas}">Agent workspaces · ${projects.length}</button>`:''}
    </div><button data-close-views aria-label="Close versions">×</button></div>
    <div id="areaList" ${areas?'':'hidden'}>${workspaceRows(projects)}</div>
    <div id="studies" ${areas?'hidden':''}>
    <div class="viewgrid choices">${studies.map(k=>`<button data-visit="${k}" aria-pressed="${viewKey===k}" title="${esc(viewDescription(k))}">${esc(viewName(k))}${unread.has(k)?' ●':''}</button>`).join('')}</div>
    <div class="viewgrid colors">${Object.entries({auto:['Default'],...palettes}).map(([id,[name]])=>`<button data-color="${id}">${name}</button>`).join('')}</div>
    <div class="small-tools"><button data-mobile="sources">Sources</button><button data-mobile="progress">Worklist</button></div></div>
    <div class="row"><span>Live reload</span><button class="reload" data-hot aria-pressed="${hot}">${hot?'On':'Off'}</button></div>
    <div class="line"><div class="row"><small>Published commits</small>
      <select id="sourceSelect" aria-label="Commit history">${keys.map(k=>`<option value="${k}" ${key===k?'selected':''}>${esc(viewName(k))}</option>`).join('')}</select></div></div>
    ${!head?'<p>Checking for builds…</p>':`<div class="row"><p>${esc(viewDescription(key))}</p>
    ${!active||chosen!==head.sha?`<div><button class="link" data-compare="${key}" data-sha="${head.sha}">Compare</button>
    <button class="solid" data-visit="${key}">Open ↗</button></div>`:''}</div>
    ${items.map(r=>`<div class="release line"><div class="row"><code>${r.sha.slice(0,8)}</code><small>${new Date(r.at).toLocaleString(undefined,{dateStyle:'short',timeStyle:'short'})}</small></div>
      <b>${esc(r.title)}</b>${r.changes.map(s=>`<div class="bullet">· ${esc(s)}</div>`).join('')}
      ${active&&chosen===r.sha?'<p class="meta">On screen</p>':`<div><button class="link" data-compare="${key}" data-sha="${r.sha}">Compare</button><button class="link" data-visit="${key}" data-sha="${r.sha}">View revision ↗</button></div>`}</div>`).join('')}`}`;
  $('sourceSelect').onchange=e=>showVersions(e.target.value);
  palette(activeColor,false);$('versions').setAttribute('aria-expanded','true');el.scrollTop=0;
}
function closeVersions(){
  if(!$('releasePanel'))return;
  $('releasePanel').hidden=true;$('versions').setAttribute('aria-expanded','false');
}
function installHold(w){
  const d=w.document;
  const available=()=>!d.querySelector('#write[open],#modal[open],body.placing');
  const release=()=>desk.hold(false);
  d.addEventListener('pointerdown',e=>{
    const target=e.target.closest('[data-hold]');if(!target||!available())return;
    target.setPointerCapture(e.pointerId);e.preventDefault();desk.hold(true)
  });
  for(const ev of ['pointerup','pointercancel','lostpointercapture'])d.addEventListener(ev,e=>{
    if(e.target.closest?.('[data-hold]'))release();
  });
  w.addEventListener('blur',release);
  w.addEventListener('keydown',e=>{
    if((e.code==='KeyB'||e.target.closest?.('[data-hold]')&&[' ','Enter'].includes(e.key))&&!e.ctrlKey&&!e.metaKey&&!e.altKey&&available()
      &&!e.target.closest?.('textarea,input:not([type=range]),[contenteditable]')){
      e.preventDefault();e.stopImmediatePropagation();if(!e.repeat)desk.hold(true)
    }
  },true);
  w.addEventListener('keyup',e=>{if(e.code==='KeyB'||[' ','Enter'].includes(e.key))release()},true);
}
function bindVersions(){
  if(!hosted)return;
  try{activeColor=localStorage.getItem('fabrika:palette')||'auto';hot=localStorage.getItem('fabrika:hot')!=='off'}catch{}
  palette(activeColor);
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
  $('progress').insertAdjacentHTML('beforebegin',`<button id="versions" aria-expanded="false" title="Versions and accent">${esc(viewName(viewKey))} ▾</button>
    <button id="quickCompare" title="Compare two full views">Compare</button><button id="holdB" data-hold title="Hold B to compare" aria-label="Hold B to compare">Hold B</button>`);
  document.body.insertAdjacentHTML('beforeend','<section id="releasePanel" class="popup" hidden></section><section id="arrival" class="popup" role="status" hidden></section><dialog id="pair"></dialog><output id="peekLabel" hidden></output>');
  desk=inDesk?parent.fabrikaDesk:(window.fabrikaDesk=createDesk());installHold(window);
  $('quickCompare').onclick=()=>desk.compare();
  let warmTimer;
  $('releasePanel').addEventListener('pointerover',ev=>{
    const k=ev.target.closest('.choices button')?.dataset.visit;
    clearTimeout(warmTimer);
    if(k)warmTimer=setTimeout(()=>desk.preload(k),100);
  });
  $('versions').onclick=()=>$('releasePanel').hidden?showVersions():closeVersions();
  document.addEventListener('click',ev=>{
    if(!ev.target.closest('#versions,#releasePanel,#arrival'))closeVersions();
    const d=ev.target.closest('button')?.dataset;if(!d)return;
    if(d.list)showVersions(d.list);
    if(d.section)showVersions(selectedView,d.section==='agents');
    if(d.brief)copyWorkspace(d.brief);
    if(d.mobile){closeVersions();$(d.mobile).click()}
    if(d.color)palette(d.color,true);
    if(d.visit)visit(d.visit,d.sha);
    if(d.compare)desk.compare(d.compare,d.sha);
    if('hot' in d){
      hot=!hot;try{localStorage.setItem('fabrika:hot',hot?'on':'off')}catch{}
      showVersions(selectedView,!$('areaList').hidden);
    }
    if('dismiss' in d)$('arrival').hidden=true;
    if('closeViews' in d)closeVersions();
  });
  document.addEventListener('keydown',ev=>{if(ev.key==='Escape'&&!$('releasePanel').hidden){ev.stopImmediatePropagation();closeVersions()}},true);
}
