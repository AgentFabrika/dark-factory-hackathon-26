// A private board is selected solely by its URL fragment. Never include it in a note.
if(hosted){
  let placing=false,notes=[],draft=null,loading=false,showingNotes=false;
  let pinnedFrame=0,request=0,saving=false,received=false;
  function noteScene(n){
    const q=new URLSearchParams(n.view);q.delete('src');return q.toString();
  }
  function noteSource(n){
    const source=new URLSearchParams(n.view).get('src');
    if(source&&/^(ata|irem|lab-[a-z0-9-]{1,28})$/.test(source))return viewName(source);
    const views=Object.keys(releases).filter(k=>releases[k].some(r=>r.build===n.v));
    return views.length===1?viewName(views[0]):'Build '+n.v;
  }
  const random=n=>Array.from(crypto.getRandomValues(new Uint8Array(n)),b=>b.toString(16).padStart(2,'0')).join('');
  const view=()=>state()+(panel?'&p='+panel:'');
  const keyOf=hash=>new URLSearchParams(hash.slice(1)).get('review')||'';
  const storageKey='fabrika:draft';
  const targetFor=n=>all('[data-pin]').find(el=>(el.dataset.pin===n.target||n.target==='parcel'&&el.id==='packagePreview')&&el.getClientRects().length&&(!$("modal").open||$("modal").contains(el)));
  function sceneLabel(target){
    if(target.id==='packagePreview'&&parcel)return roles[parcel.from].name+' → '+roles[parcel.to].name+' · '+parcel.name;
    if(target.matches('.cargo'))return target.getAttribute('aria-label');
    if(target.id==='cargoHint')return target.querySelector('small')?.textContent||'Preview';
    const el=target.closest('[data-seat]'),e=log[idx];
    return el?roles[+el.dataset.seat].name:panel?$('cap').textContent:
      target.matches('.reading')?'Peak request · '+target.querySelector('.big').textContent:
      target.getAttribute('aria-label')||target.querySelector('h2,h1')?.textContent||
      (target.matches('button')?target.textContent:target.dataset.pin.replace(/-/g,' '))||actor(e);
  }
  function setPlace(flag){
    placing=Boolean(flag);if(placing)pause();
    document.body.classList.toggle('placing',placing);
    $('place').textContent=placing?'Cancel pin':'+ Place pin';
    $('place').setAttribute('aria-pressed',String(placing));
    $('modalpin').textContent=placing?'Cancel pin':'+ Annotate';
    $('hint').textContent=placing?'Select a point on the page. Esc to cancel.':'Anyone with this link can read and add notes.';
    $('annotate').classList.toggle('on',placing);
    schedule();
  }
  function switchBoard(k){
    request++;loading=false;received=false;notes=[];draft=null;
    board=/^[a-f0-9]{48}$/.test(k)?k:'';
    $('review').hidden=!board;
    $('notes').textContent='Notes (0)';setPlace(false);
    if(board)sync();
  }
  function begin(){
    if(!board)switchBoard(random(24));
    setPlace(!placing);keep();
  }
  function schedule(){
    if(!pinnedFrame)pinnedFrame=requestAnimationFrame(paint);
  }
  function paint(){
    pinnedFrame=0;
    const overlay=$('pins'),inside=$('modal').open;
    const parent=inside?$('modal'):document.body;
    if(overlay.parentNode!==parent)parent.append(overlay);
    overlay.replaceChildren();
    if(!board||placing||run||showingNotes)return;
    const v=view();
    const draw=(n,i)=>{
      if(noteScene(n)!==v)return;
      const el=targetFor(n);if(!el)return;
      const rect=el.getBoundingClientRect();
      const x=rect.left+n.x*rect.width,y=rect.top+n.y*rect.height;
      if(x<0||x>innerWidth||y<0||y>innerHeight)return;
      const hit=document.elementFromPoint(x,y);
      if(!hit||!(el.contains(hit)||hit.contains(el)||el.matches('.machine,.cargo')&&hit.closest('#factory')))return;
      const pin=document.createElement('button');
      pin.className='pin';pin.style.left=x+'px';pin.style.top=y+'px';
      pin.textContent=i<0?'+':String(i+1);pin.title=n.note||'New annotation';
      pin.setAttribute('aria-label','Note '+(i+1)+', '+n.label);
      pin.onclick=()=>showNotes(i);
      overlay.append(pin);
    };
    notes.forEach(draw);if(draft)draw(draft,-1);
  }
  function edit(){
    $('target').textContent=draft.label;$('message').value=draft.note;
    $('author').value=draft.by;$('error').textContent='';
    $('context').textContent=viewName(viewKey)+' · Stage '+log[idx].s+' · '+stamp(clock)+' UTC · '+draft.target;
    if(!$('write').open)$('write').showModal();
    $('message').focus();
  }
  function capture(ev){
    if(!placing||ev.target.closest('#review,#annotate,#write,#modalpin,#x,.pin,#toast'))return;
    ev.preventDefault();ev.stopImmediatePropagation();
    const el=ev.target.closest('[data-pin]')||ev.target.closest('#modal,main')||document.body;
    const rect=el.getBoundingClientRect();
    let by='';try{by=localStorage.getItem('fabrika:by')||''}catch{}
    // Same player build can back several independent branches.
    const scene=view().replaceAll('%2C',','),source=scene+'&src='+viewKey;
    draft={id:random(12),by,note:'',v:VER,view:source.length<=100?source:scene,label:sceneLabel(el).trim().slice(0,110),
      target:el.dataset.pin,x:clamp((ev.clientX-rect.left)/rect.width,0,1),y:clamp((ev.clientY-rect.top)/rect.height,0,1)};
    setPlace(false);edit();
  }
  function saveDraft(){
    if(!draft)return true;
    draft.by=$('author').value;draft.note=$('message').value;
    try{sessionStorage.setItem(storageKey,JSON.stringify({board,draft}));return true}catch{return false}
  }
  function clearDraft(){
    draft=null;try{sessionStorage.removeItem(storageKey)}catch{}
    $('write').close();schedule();
  }
  async function submit(){
    if(saving||!draft)return;
    saveDraft();
    if(!draft.note.trim()){$('message').focus();return}
    saving=true;$('send').disabled=true;$('discard').disabled=true;
    const k=board;
    try{
      const res=await fetch('/notes',{method:'POST',headers:{'X-Fabrika-Review':k,'Content-Type':'application/json'},
        body:JSON.stringify(draft),signal:AbortSignal.timeout(10000)});
      if(!res.ok)throw Error(res.status===429?'Too many notes. Try again later.':res.status===413?'Please shorten this note.':'Could not save. Try again.');
      if(board!==k)return;
      try{localStorage.setItem('fabrika:by',draft.by)}catch{}
      const subject=draft.label;
      clearDraft();toast('Note saved · '+viewName(viewKey)+' / '+subject);await sync(true);
    }catch(e){$('error').textContent=e.message}
    finally{saving=false;$('send').disabled=false;$('discard').disabled=false}
  }
  async function sync(force=false){
    if(!board||document.hidden||(loading&&!force))return;
    const n=++request;loading=true;
    try{
      const response=await fetch('/notes',{headers:{'X-Fabrika-Review':board},cache:'no-store',signal:AbortSignal.timeout(8000)});
      if(!response.ok)throw Error();
      const fresh=await response.json();
      if(n!==request)return;
      $('notes').textContent='Notes ('+fresh.length+')';
      const notify=received&&!force&&fresh.length>notes.length;
      received=true;
      if(notes.length===fresh.length)return;
      if(notify){
        const note=fresh.at(-1);
        toast('New note · '+noteSource(note)+' / '+note.label);
      }
      notes=fresh;schedule();
      if(showingNotes)list();
    }catch{if(n===request)$('notes').textContent='Notes · offline'}
    finally{if(n===request)loading=false}
  }
  function jump(n){
    pause();$('modal').close();showingNotes=false;panel='';
    restore(n.view);render();
    openPanel(new URLSearchParams(n.view).get('p'));
    reveal(n);
  }
  function reveal(n){
    const el=targetFor(n);
    if(el)el.scrollIntoView({block:'center',inline:'nearest',behavior:'instant'});
    schedule();
    if(!el)toast('This target has changed since build '+n.v);
  }
  function list(){
    const container=$('notelist');if(!container)return;
    container.replaceChildren();
    if(!notes.length){container.textContent='No notes yet. Select “Place pin”, then click a station, a measurement or any other part of the page.';return}
    notes.forEach((n,i)=>{
      const el=document.createElement('button');el.className='note';
      const data=new URLSearchParams(n.view),e=log[+data.get('e')];
      const seatName=roles[+data.get('r')]?.name;
      const parts=[n.label,n.by||'Guest'];
      const caption=['#'+(i+1),noteSource(n),n.target,e?'S'+e.s:'',stamp(+data.get('t')||first)+' UTC',n.v===VER?'':'build '+n.v];
      for(const [tag,value] of [['small',caption.filter(Boolean).join(' · ')],['b',parts.join(' / ')],['span',n.note]]){
        const child=document.createElement(tag);child.textContent=value;el.append(child);
      }
      if(data.has('r')&&seatName&&!n.label.includes(seatName)){
        const panel=document.createElement('small');panel.textContent='Inspector open · '+seatName;el.append(panel);
      }
      el.onclick=()=>jump(n);container.append(el);
    });
  }
  function showNotes(i=-1){
    setPlace(false);showingNotes=true;
    modal('Review notes',`<div class="row"><small>Anyone with the link can read and add notes.</small>
      <button class="hollow" id="export">Export JSON ↓</button></div><div id="notelist"></div>`);
    list();sync();
    $('export').onclick=()=>{
      const contents=JSON.stringify({build:VER,run:'BAND Run 08',notes},null,2);
      const url=URL.createObjectURL(new Blob([contents],{type:'application/json'}));
      const a=document.createElement('a');a.href=url;a.download='Fabrika-notes.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
    };
    if(i>=0){
      const active=$('notelist').children[i];active.classList.add('chosen');active.scrollIntoView({block:'center'});
    }
  }
hooks.start=()=>{
    $('modes').insertAdjacentHTML('beforeend','<button id="annotate">Annotate</button>');
    document.body.dataset.pin='page';$('app').dataset.pin='app';$('modal').dataset.pin='modal';
    $('annotate').onclick=$('modalpin').onclick=begin;$('place').onclick=begin;
    $('leave').onclick=()=>{switchBoard('');keep();toast('Review closed. Reopen it with the saved link.')};
    $('notes').onclick=()=>showNotes();
    $('share').onclick=async()=>{
      keep();
      try{await navigator.clipboard.writeText(inDesk?parent.location.href:location.href);toast('Review link copied · anyone with the link can add notes')}
      catch{modal('Copy this private link','<input readonly id="copyurl" aria-label="Review link">');$('copyurl').value=inDesk?parent.location.href:location.href;$('copyurl').select()}
    };
    $('send').onclick=submit;$('discard').onclick=clearDraft;
    $('write').oncancel=ev=>{ev.preventDefault();if(!saving)clearDraft()};
    $('write').oninput=saveDraft;
    $('write').onkeydown=ev=>{if((ev.metaKey||ev.ctrlKey)&&ev.key==='Enter')submit()};
    document.addEventListener('keydown',ev=>{
      if(ev.key==='Escape'&&placing){ev.preventDefault();ev.stopImmediatePropagation();setPlace(false)}
    },true);
    document.addEventListener('click',capture,true);
    $('modal').addEventListener('close',()=>{if(!$('modal').open){showingNotes=false;setPlace(false)}});
    window.addEventListener('scroll',schedule,true);
    window.addEventListener('resize',schedule);
    window.addEventListener('transitionend',schedule);
    window.addEventListener('pagehide',saveDraft);
    document.addEventListener('visibilitychange',()=>{if(!document.hidden){sync();refresh()}});
    switchBoard(keyOf(location.hash));setInterval(()=>sync(),5000);
  };
  hooks.ready=()=>{
    if(!board)return;
    try{
      const d=JSON.parse(sessionStorage.getItem(storageKey));
      if(d&&d.board===board&&d.draft){
        draft=d.draft;
        if(noteScene(draft)!==view())jump(draft);
        reveal(draft);edit();
      }
    }catch{}
  };
  hooks.hash=hash=>{const k=keyOf(hash);if(k!==board)switchBoard(k)};
  hooks.panel=()=>{
    showingNotes=showingNotes&&!panel;
    $('modalpin').hidden=showingNotes||!panel;
    schedule();
  };
  hooks.render=schedule;
  hooks.save=()=>!saving&&saveDraft();
}
