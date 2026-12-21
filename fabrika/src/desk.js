// One clock owns the screen. The other document is a real, preloaded build,
// so a new branch can change its scripts as well as its styling.
let onScreen=true,desk=null,explicitRevision=false;
function snapshot(){
  return {hash:state(),idx,clock,progress,pace,run:!!run,tracking,orbitMode,
    scroll:$('detail').scrollTop,windowY:scrollY,theme:activeColor};
}
function present(s,interactive=false,key=''){
  const position=s.hash.replace(/(^|&)t=\d+/,'');
  const redraw=interactive||idx!==s.idx||document.body.dataset.mirror!==position||!document.body.classList.contains('mirroring');
  document.body.dataset.mirror=position;
  if(redraw){
    if(s.hash.includes('l=custom')){loadCustom();if(planName==='custom')usePlan('original',false)}
    restore(s.hash);tracking=false;orbitMode=s.orbitMode;
    if(interactive)hooks.hash?.('#'+s.hash+(key?'&review='+key:''));
    $('speed').value=String(s.pace);$('speed').onchange();
    palette(s.theme,false);
  }
  clock=s.clock;progress=s.progress;
  if(redraw)render();else drawTime();
  document.body.classList.toggle('mirroring',!interactive);
  $('detail').scrollTop=s.scroll;
  if(Math.abs(scrollY-s.windowY)>1)scrollTo(0,s.windowY);
  if(interactive){
    tracking=s.tracking;tracked=seat<0?Math.max(0,log[idx].r):seat;camStatus();
    if(s.run&&!run)togglePlay();else setPlaying(!!run);
    keep();
  }else setPlaying(s.run);
}
function deferUpdate(){
  return editing||document.body.classList.contains('placing')||$('write').open||$('modal').open;
}
function screenEnabled(enabled,pin=false){
  onScreen=enabled;explicitRevision=pin;
  if(!enabled){
    if(run)pause();closeVersions();$('arrival').hidden=true;
    if(board)hooks.hash?.('');
  }
}
function createDesk(){
  const native={win:window,key:viewKey,node:$('app'),frame:null,build:VER,sha:options.get('rev'),pin:options.has('rev')};
  let live=native,other=null,epoch=0,peeking=false,paired=false,full=false,serial=0,lastSync=0,raf=0;
  const cache=[],box=$('pair'),badge=$('peekLabel');
  const entry=(k,sha)=>sha?releases[k]?.find(x=>x.sha===sha):releases[k]?.[0];
  function identify(){
    if(!native.sha)native.sha=releases[native.key]?.find(x=>x.build===native.build)?.sha;
  }
  function syncAddress(w,hash){
    if(live.win!==w)return;
    const url=routeTo(live.key)+(live.pin?'?rev='+live.sha:'')+hash;
    if(url!==location.pathname+location.search+location.hash)history.replaceState(null,'',url);
  }
  function defaultB(){
    const name=live.key==='lab-japan-time'||workspaces[live.key]?'ata':'lab-japan-time';
    return releases[name]?name:Object.keys(releases).find(k=>k!==live.key);
  }
  function warm(k,sha){
    identify();
    const e=entry(k,sha);
    if(!e)return Promise.reject(Error('Build is unavailable'));
    if(k===native.key&&e.sha===native.sha)return Promise.resolve(native);
    const old=cache.find(s=>s.key===k&&s.sha===e.sha);
    if(old)return old.ready;
    const frame=document.createElement('iframe');
    frame.title=viewName(k)+' · Fabrika';frame.className='stageFrame';frame.tabIndex=-1;
    const item={key:k,node:frame,frame,sha:e.sha,build:e.build};
    const ready=new Promise((resolve,reject)=>{
      const timeout=setTimeout(()=>reject(Error('Build did not respond')),15000);
      frame.onload=()=>{
        clearTimeout(timeout);
        const w=item.win=frame.contentWindow;
        if(!w?.document.getElementById('factory')||typeof w.state!=='function'||typeof w.render!=='function'){
          reject(Error('Build did not start'));return;
        }
        if(!w.snapshot)connectOlder(item);
        w.screenEnabled(false);
        resolve(item);
      };
    });
    frame.src=routeTo(k)+'?slot=1&rev='+e.sha+'#e=2';
    item.ready=ready.catch(error=>{
      frame.remove();const i=cache.indexOf(item);if(i>=0)cache.splice(i,1);throw error;
    });
    cache.push(item);document.body.append(frame);
    return item.ready;
  }
  // Keep pre-camera releases, including İrem's original branch, usable as-is.
  function connectOlder(item){
    const w=item.win,d=w.document;
    w.snapshot=()=>({hash:w.state(),idx:+new URLSearchParams(w.state()).get('e'),clock:+d.getElementById('time').value,
      progress:0,pace:'story',run:d.body.classList.contains('rolling'),theme:activeColor,scroll:d.getElementById('detail').scrollTop,windowY:w.scrollY});
    w.screenEnabled=flag=>{if(!flag){w.pause();w.closeVersions()}};
    w.present=(s,active,key)=>{
      if(!active&&d.body.classList.contains('mirroring')){
        w.postMessage({kind:'fabrika-time',...s,rolling:s.run},location.origin);
        if(w.snapshot().idx===s.idx&&Math.abs(+d.getElementById('time').value-s.clock)<.9)return;
      }
      w.restore('#'+s.hash);w.render();w.palette(s.theme,false);
      d.body.classList.toggle('mirroring',!active);
      d.body.classList.toggle('rolling',s.run);
      if(active&&s.run)w.togglePlay();
      if(active&&key)w.location.hash=s.hash+'&review='+key;
    };
    w.visit=(k,h)=>switchTo(k,h);w.compareBuilds=(k,h)=>compare(k,h);
    const btn=d.createElement('button');btn.textContent='Compare';btn.onclick=()=>compare();
    d.getElementById('versions').after(btn);
    installHold(w);
    const keep=w.keep;
    w.keep=()=>{keep();syncAddress(w,w.location.hash)};
  }
  function trim(){
    while(cache.length>3){
      const index=cache.findIndex(s=>s!==live&&s!==other&&s.win);
      if(index<0)return;cache.splice(index,1)[0].frame.remove();
    }
  }
  function show(){
    const split=paired&&!full&&!peeking;
    document.body.classList.toggle('split',split);
    document.body.classList.toggle('comparing',paired);
    for(const s of [native,...cache]){
      const left=s===live,right=s===other;
      const visible=split?(left||right):(peeking?right:left);
      s.node.classList.toggle('front',visible);
      s.node.classList.toggle('rightSide',split&&right);
      s.node.classList.toggle('leftSide',split&&left);
      if(s.frame){
        s.node.style.pointerEvents=left&&!paired?'auto':'none';
        s.node.setAttribute('aria-hidden',String(!left||paired));
      }
    }
    badge.hidden=!peeking||paired;
    if(peeking)badge.textContent='B  ·  '+viewName(other.key);
    if(paired){
      $('modeSplit').setAttribute('aria-pressed',String(!full));
      $('modeFlip').setAttribute('aria-pressed',String(full));
      $('pairHold').setAttribute('aria-pressed',String(peeking));
      $('pairRead').textContent=peeking?'B · '+viewName(other.key):full?'A · '+viewName(live.key):'';
      $('sides').hidden=!split;
    }
  }
  function mirror(force=false){
    if(!(peeking||paired)||!other)return;
    const time=performance.now();
    if(force||time-lastSync>=32){
      lastSync=time;
      const s=live.win.snapshot();other.win.present(s);
      if(paired){
        $('pairTime').value=Math.floor(s.clock);$('pairStamp').textContent=stamp(s.clock);
        $('pairPlay').textContent=s.run?'Pause':'Play';
      }
    }
  }
  function loop(){mirror();if(peeking||paired)raf=requestAnimationFrame(loop)}
  function animate(){cancelAnimationFrame(raf);mirror(true);show();if(peeking||paired)raf=requestAnimationFrame(loop)}
  function report(error){live.win.toast(error.message||'Could not open build')}
  function remember(item){
    other=item;
    other.win.document.body.classList.remove('mirroring');
    if(item!==live&&tasks)item.win.worklist?.(tasks);
    if(live.win.document.getElementById('holdB'))live.win.document.getElementById('holdB').title='Hold B for '+viewName(other.key);
    trim();
  }
  function prime(k,sha){
    const seq=++serial;
    return warm(k,sha).then(item=>{
      if(seq!==serial||item===live)return;
      remember(item);if(paired)fillSides();animate();
    }).catch(report);
  }
  function prepare(){
    identify();
    if(!other&&!paired&&defaultB())prime(defaultB());
  }
  function hold(on){
    if(on===peeking)return;
    if(on&&!other){prepare();return}
    peeking=!!on;
    if(peeking)other.win.document.body.classList.remove('mirroring');
    animate();
  }
  function close(){
    paired=peeking=full=false;if(box.open)box.close();animate();
    live.win.focus();
  }
  async function switchTo(k,sha='',automatic=false){
    if(!k||live.win.document.getElementById('write')?.open)return;
    const ticket=++epoch;++serial;
    try{
      const next=await warm(k,sha);
      if(ticket!==epoch||next===live)return;
      const prev=live,w=prev.win,d=w.document;
      if(d.getElementById('write')?.open||d.body.classList.contains('placing')||d.getElementById('modal')?.open||automatic&&(paired||w.deferUpdate?.()))return;
      const s=w.snapshot(),key=new URLSearchParams(w.location.hash.slice(1)).get('review')||'';
      if(paired)close();
      peeking=false;
      const data=cloneViews();
      prev.win.screenEnabled(false);live=next;next.pin=!!sha;
      next.win.screenEnabled(true,next.pin);
      if(next.win.acceptVersions)next.win.acceptVersions(data);
      next.win.present(s,true,key);
      remember(prev);animate();
      syncAddress(next.win,next.win.location.hash);
      next.win.focus();
      if(automatic)next.win.toast('Updated · '+entry(k)?.title);
      next.win.refresh?.();
    }catch(error){report(error)}
  }
  function cloneViews(){return {views:releases,tasks}}
  function fillSides(){
    $('sides').innerHTML=[live,other].map(({key,sha},i)=>`<div><b>${i?'B':'A'} · ${esc(viewName(key))}</b>
      <code>${sha?.slice(0,7)||''}</code><span>${esc(viewDescription(key))}</span></div>`).join('');
    $('pairChoice').value=other.key;
    $('pairUse').textContent='Use B ↗';$('pairUse').disabled=false;
  }
  async function compare(k,sha){
    const ticket=++epoch;++serial;
    k=k||other?.key||defaultB();
    if(!k)return;
    try{
      const next=await warm(k,sha||(!arguments.length&&other?.sha));
      if(ticket!==epoch||next===live)return;
      live.win.closeVersions();remember(next);peeking=false;paired=true;
      next.win.document.body.classList.remove('mirroring');
      const choices=Object.keys(releases).filter(key=>key!==live.key||other.key===live.key);
      box.innerHTML=`<div class="compareControls"><b>A · ${esc(viewName(live.key))}</b><span>↔</span>
        <select id="pairChoice" aria-label="Compare with">${choices.map(key=>`<option value="${key}">B · ${esc(viewName(key))}</option>`).join('')}</select>
        <button id="modeSplit">Side by side</button><button id="modeFlip">A / B</button>
        <button id="pairHold" data-hold>Hold B</button><button id="pairUse"></button>
        <button id="pairClose" aria-label="Close comparison">×</button></div>
        <div id="sides"></div><div id="pairRead"></div>
        <div class="compareTransport"><button id="pairPlay"></button><input id="pairTime" aria-label="Comparison time" type="range" min="${first}" max="${last}"><code id="pairStamp"></code></div>`;
      fillSides();box.showModal();
      $('pairChoice').onchange=()=>{$('pairUse').disabled=true;prime($('pairChoice').value)};
      $('pairClose').onclick=close;
      $('pairUse').onclick=()=>switchTo(other.key,other.sha===entry(other.key)?.sha?'':other.sha);
      $('modeSplit').onclick=()=>{full=false;show()};
      $('modeFlip').onclick=()=>{full=true;show()};
      $('pairPlay').onclick=()=>{live.win.togglePlay();mirror(true)};
      $('pairTime').oninput=()=>{live.win.pause();live.win.seek(+$('pairTime').value);mirror(true)};
      animate();
    }catch(error){report(error)}
  }
  box.oncancel=e=>{e.preventDefault();close()};
  document.body.classList.add('desk');native.node.classList.add('front');
  return {switchTo,prime,prepare,compare,hold,syncAddress,
    preload(key){if(key!==live.key)warm(key).then(trim).catch(()=>{})},
    update(data){releases=data.views;tasks=data.tasks;identify()},
    isComparing:()=>paired,against:()=>other?.key};
}
