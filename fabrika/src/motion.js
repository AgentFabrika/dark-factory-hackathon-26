const travel={
  '01':[.635,.8],'02':[.59,.78],'03':[.52,.75],'04':[.55,.79],
  '10':[.21,.48],'20':[.21,.48],'30':[.24,.56],'40':[.21,.61],
  '42':[.61,.78],'13':[.25,.775],'14':[.25,.775]
};
// All endpoints and segments come from the current floor. Only the
// packaging changes. Keep the same tape and two marks through each press.
function shapeParcel(p){
  const build=p.e.k==='BUILD';
  if(!build&&!p.reply)return;
  const [left,right,lid]=p.node.querySelector('g[stroke]').children;
  const [tape,mark]=p.node.querySelectorAll(':scope > path');
  const h=build?14:11;
  const v=(a,b,z)=>plane(a*nearX()-b*nearY(),a*nearX()+b*nearY(),z);
  const [a,b,c,d]=[v(-8,-8,h),v(8,-8,h),v(8,8,h),v(-8,8,h)];
  left.setAttribute('d',chain([d,c,v(8,8,0),v(-8,8,0)])+'Z');
  right.setAttribute('d',chain([b,c,v(8,8,0),v(8,-8,0)])+'Z');
  lid.setAttribute('d',chain([a,b,c,d])+'Z');
  left.setAttribute('fill',build?'var(--accent)':'var(--ink)');
  right.setAttribute('fill','var(--sub)');
  lid.setAttribute('fill',build?'var(--ink)':'var(--paper)');
  tape.setAttribute('d',chain([v(-8,0,h),v(8,0,h),v(8,0,2)]));
  tape.setAttribute('stroke-width',6);
  mark.setAttribute('transform',`translate(0,${(16-h)*.6*vertical()})`);

  // Never consult a future result. Both recipient copies belong to the
  // recorded verdict, even when the Builder has a newer version in flight.
  const fail=p.e.k==='FAIL';
  if(fail||p.e.k==='PASS'){
    const rect=p.tag.querySelector('rect'),text=p.tag.querySelector('text');
    const bg=fail?'var(--accent)':'var(--ink)',fg=fail?'var(--ink)':'var(--paper)';
    rect.setAttribute('fill',bg);rect.setAttribute('stroke',bg);
    rect.setAttribute('x',-29);rect.setAttribute('width',58);
    text.setAttribute('fill',fg);text.setAttribute('x',7);
    const icon=document.createElementNS(p.node.namespaceURI,'path');
    icon.setAttribute('d',fail?'M-23 17l7 7m0-7l-7 7':'M-24 20l3 4 6-8');
    icon.setAttribute('fill','none');icon.setAttribute('stroke',fg);
    icon.setAttribute('stroke-width',2.2);p.tag.append(icon);
  }
}

function setTravel(p,i){
  // Keep the existing fallback when layout editing hides a port.
  [p.railStart,p.railEnd]=planName==='original'?(travel[''+p.from+p.to]||[.235,.765]):[.30,.70];
  p.intake=motionOK();
  p.tag=p.node.querySelector('.parcel-label');
  p.reply=p.from===p.e.r&&cycle().jobs.some(j=>j.end===p.e&&j.r===p.from);
  p.copy=p.reply&&!p.job&&p.to!==0;
  // Let simultaneous copies clear a shared mouth in recipient order.
  p.delay=p.copy ? .16+.38*routes(p.e).filter(to=>to!==0).indexOf(p.to) : 0;
  shapeParcel(p);
  p.exit=railPort(p,2*i,false);
  p.entry=railPort(p,2*i+1,true);
  if(!p.entry&&!p.exit)return;
  const box=document.createElementNS(p.node.namespaceURI,'g');
  p.node.insertBefore(box,p.node.querySelector('circle'));
  box.append(p.node.querySelector('ellipse'),...p.node.querySelectorAll(':scope > g[stroke],:scope > path'));
  p.box=box;
  if(p.exit&&!p.reply)p.sibling=transfers.slice(0,i).find(q=>q.exit&&q.e===p.e&&q.from===p.from&&
    Math.hypot(q.exit.x-p.exit.x,q.exit.y-p.exit.y)<6);
  if(p.copy){
    p.tag.setAttribute('transform',p.delay>.2?'scale(.78)':'translate(0,-48) scale(.78)');
  }else if(p.to===0&&p.from!==3){
    p.tag.setAttribute('transform',p.from===4?'translate(50,-20)':'translate(0,-63)');
  }
}

function railPort(p,k,incoming){
  const port=$('ports').children[k];
  if(!port)return; // Layout editing hides the ports.
  const points=incoming?p.points.slice().reverse():p.points;
  const [x,y]=ground(points[0]),[u,v]=ground(points[1]);
  const {e,f}=port.transform.baseVal.getItem(0).matrix;
  // Projection preserves the fraction along a straight edge. Convert it
  // to segment()'s distance along the unprojected route, once per redraw.
  const edge=Math.hypot(e-x,f-y)/Math.hypot(u-x,v-y);
  if(!(edge>0&&edge<=1))return;
  const lengths=points.slice(1).map(([a,b],j)=>Math.hypot(a-points[j][0],b-points[j][1]));
  const fraction=edge*lengths[0]/lengths.reduce((a,b)=>a+b,0);
  if(incoming)p.railEnd=1-fraction;
  else p.railStart=fraction;

  if(!p.intake)return;
  const length=floorDistance(points[0],points[1]);
  if(length*(1-edge)<10)return; // A custom bend may be too close to the port.
  if(!incoming)p.railStart+=10*fraction/(length*edge);
  // Separate clips let two packages use one physical door.
  const prior=transfers.slice(0,Math.floor(k/2)).flatMap(q=>[q.entry,q.exit])
    .find(d=>d&&Math.hypot(d.x-e,d.y-f)<.01);
  if(prior){
    port.replaceChildren();
    const clip=prior.clip.cloneNode(true);
    clip.id='mouth-'+k;
    port.append(clip);
    return {...prior,clip,shared:true};
  }
  return mountIntake(incoming?p.to:p.from,port,points,length,e,f,k);
}

// Draw the intake along the last rail. Its lip hides the crate, but the
// original package button stays on the floor and can still be inspected.
function mountIntake(role,port,points,length,x,y,k){
  const [[a,b],[c,d]]=points;
  const dx=(c-a)/length,dy=(d-b)/(.48*length);
  const [ax,ay]=plane(dx,dy),near=ax>=0?16:-16,front=ay>0;
  const pt=(s,w,z)=>plane(dx*s-dy*w,dy*s+dx*w,z);
  const face=(pts,color)=>`<path d="${chain(pts)}Z" fill="${color}"/>`;
  const l=pt(10,-near,22),r=pt(10,near,22),base=pt(10,near,0);
  const wall=front?10:-19;
  port.setAttribute('transform',`translate(${x},${y})`);
  port.innerHTML=`<g stroke="var(--ink)" stroke-width="1.3">
    ${face([pt(wall,-near,0),pt(wall,-near,22),pt(wall,near,22),pt(wall,near,0)],front?'var(--ink)':'var(--fog)')}
    ${face([base,r,pt(-19,near,22),pt(-19,near,0)],'var(--shade)')}
    ${face([l,r,pt(-19,near,22),pt(-19,-near,22)],'var(--paper)')}
    ${[5,-4,-13].map(s=>`<path class="roller" d="${chain([pt(s,-near*.82,22),pt(s,near*.82,22)])}" stroke-width="4"/>`).join('')}
  </g>`;
  const station=document.querySelector(`.machine[data-seat="${role}"]`),housing=port.firstElementChild;
  if(!front){
    // Behind the unit, above the platform outline.
    const [cx,cy]=centers[role];
    housing.classList.add('rearIntake');
    housing.setAttribute('pointer-events','none');
    housing.setAttribute('transform',`translate(${x-cx},${y-cy})`);
    station.querySelector('.halo').after(housing);
  }
  const rim=front?[base,r,l]:[l,r,base];
  const extend=([u,v])=>[u+ax*200,v+ay*200];
  const clip=document.createElementNS(port.namespaceURI,'clipPath');
  clip.id='mouth-'+k;
  clip.innerHTML=`<path d="${chain([...rim,extend(rim[2]),extend(rim[0])])}Z"/>`;
  port.append(clip);
  return {clip,x,y,ax,ay,rollers:housing.querySelectorAll('.roller')};
}

function lightRollers(dock,t){
  dock?.rollers.forEach((el,i)=>{
    const lit=t>i/4&&t<i/4+.52;
    if(lit||!dock.shared)el.setAttribute('stroke',lit?'var(--accent)':'var(--sub)');
  });
}

const railPosition=(p,at)=>ground(segment(p.points,p.railStart+(p.railEnd-p.railStart)*at));

// The door's movement is schematic. A notice uses the existing display
// interval and never creates work or advances a reply.
function atDock(p,at){
  // A second addressee gets a smaller copy, on its own recorded route.
  // Separate it from the main reply as they clear their respective doors.
  const pos=clamp((at-p.delay)/(1-p.delay),0,1);
  lightRollers(p.exit,1-pos/.13);
  lightRollers(p.entry,(pos-.67)/.14);
  const incoming=p.entry&&(!p.exit||pos>=.5);
  const {clip,x,y,ax,ay}=incoming?p.entry:p.exit;
  const t=incoming?clamp((pos-.65)/.17,0,1):0,pull=t*t*(3-2*t);
  const [px,py]=railPosition(p,pos+(1-pos)*pull);
  const dx=px-x,dy=py-y;
  const slide=incoming?24*pull:9*Math.max(0,1-pos/.09);
  const u=ax*slide,v=ay*slide;
  const show=p.copy?clamp(pos/.04,0,1):1;
  const label=show*clamp(1-2.2*pull,0,1);
  p.node.style.pointerEvents=show?'':'none';
  p.tag.style.opacity=label;
  p.tag.style.pointerEvents=label?'':'none';
  const size=p.copy ? .76 : 1;
  p.box.setAttribute('transform',`translate(${-u},${-v}) scale(${size})`);
  clip.setAttribute('transform',`translate(${(u-dx)/size},${(v-dy)/size})`);
  p.box.style.clipPath=Math.hypot(dx,dy)<58?`url(#${clip.id})`:'';
  p.box.style.opacity=show*clamp((1-pull)*12,0,1);
  return [px,py];
}

// Only tint the existing machine faces. Keep outlines, type, the rails
// and deck untouched, including in a rotated or exploded view.
function warmUnit(m){
  const unit=m.querySelector('.unit');
  unit.classList.add('motionHot');
  for(const face of unit.querySelectorAll('[fill^="var("]')){
    const base=face.getAttribute('fill');
    const weight=base==='var(--ink)'?96:base==='var(--sub)'?78:base==='var(--paper)'?24:51;
    face.style.fill=`color-mix(in srgb,var(--accent) calc(var(--load,0) * ${weight}%),${base})`;
  }
  return unit;
}

// Echo the machine's stroke along its existing footprint, even when the
// camera hides the front. Everything is sampled from the same work interval.
function machineStroke(p,phase){
  const wave=Math.sin(Math.PI*phase);
  if(p.rim){
    p.rim.setAttribute('opacity',Math.min(1,wave*3));
    p.rim.setAttribute('stroke-dashoffset',-phase*100);
  }
  if(p.roof){
    p.roof.forEach((faces,i)=>{
      const local=clamp((phase-i*.18)/.64,0,1);
      const heat=phase?Math.max(.5*phase,Math.sin(Math.PI*local)):0;
      for(const panel of faces){
        panel.style.fill=heat>.01?`color-mix(in srgb,var(--accent) ${heat*100}%,${panel.getAttribute('fill')})`:'';
      }
    });
  }
  const el=p.device;
  if(!el)return;
  if(p.to===0){
    el.style.transform=`scale(${.3+3*phase})`;
    el.style.opacity=phase>0?1-phase:0;
  }else{
    const lift=p.to===1?5-12*wave:-12+24*phase;
    el.style.transform=`translateY(${lift*vertical()}px)`;
    el.style.opacity=Math.min(1,5*wave);
  }
}
function setStroke(p,m){
  p.unit=warmUnit(m);
  if(p.to===0)return;
  const rim=m.querySelector('.halo').cloneNode(false);
  rim.setAttribute('class','motionRim');
  rim.setAttribute('pathLength','100');
  rim.setAttribute('stroke-width','4.8');
  rim.setAttribute('stroke-linecap','round');
  rim.setAttribute('stroke-dasharray','42 8');
  rim.setAttribute('opacity','0');
  m.querySelector('.halo').after(rim);
  p.rim=rim;
  if(p.to===1){
    // Pair the three pitched panels with their visible louvres. The
    // drawing omits the louvres when the camera looks from behind.
    const faces=(fill,line)=>[...m.querySelectorAll(`.unit > path[fill="var(--${fill})"]`)]
      .filter(el=>el.nextElementSibling?.getAttribute('stroke')===`var(--${line})`);
    const panels=faces('paper','shade'),vents=faces('sub','fog');
    if(panels.length!==3)return;
    p.roof=panels.map((panel,i)=>vents.length===3?[panel,vents[i]]:[panel]);
    if(nearX()<0)p.roof.reverse();
  }
}
function moveTraffic(){
  if(mode!=='floor'||!$('factory'))return;
  motionAudio();
  const animate=motionOK();
  if(transfers.some(p=>p.intake!=null&&p.intake!==animate)){
    showTraffic(log[idx],true);paintParcel();
  }
  const narrow=innerWidth<590;
  labels.forEach(([name,j],i)=>{
    const label=name+(j&&(!narrow||camera.zoom>=1.45)?' '+elapsed(remaining(j)):'');
    const text=$('state'+i);
    if(text.textContent!==label){
      text.textContent=label;
      if(text.dataset.status!==name){text.dataset.status=name;settle(text)}
    }
    $('fill'+i).setAttribute('width',j?181*completed(j):0);
  });
  for(const p of transfers){
    // Persistent work moves once across the belt. Immediate notices use the
    // display time until the next record, without inventing a delivery timestamp.
    const at=p.job?completed(p.job):progress;
    const [x,y]=p.box?atDock(p,at):railPosition(p,at);
    if(p.sibling){
      // One assignment can have two recipients on the same initial rail.
      // Reveal the second copy as the projections separate at the fork.
      const a=p.sibling.node.transform.baseVal[0].matrix;
      const apart=Math.hypot(a.e-x,a.f-y);
      p.node.style.opacity=clamp((apart-14)/12,0,1);
      p.tag.style.opacity*=clamp((apart-50)/14,0,1);
      if(apart<=50)p.tag.style.pointerEvents='none';
      if(apart<=14)p.node.style.pointerEvents='none';
    }
    if(p.unit){
      const phase=clamp((at-.735)/.265,0,1);
      p.unit.style.setProperty('--load',Math.min(1,phase*3.5));
      machineStroke(p,phase);
    }
    if(p.release)p.release.style.setProperty('--load',Math.max(0,1-progress/.16));
    const top=p.box?y:y-p.offset;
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
function reactToRecord(e){
  for(const old of all('.rearIntake,.motionRim'))old.remove();
  for(const unit of all('.motionHot')){
    unit.style.removeProperty('--load');unit.classList.remove('motionHot');
    for(const face of unit.querySelectorAll('[fill^="var("]'))face.style.fill='';
  }
  transfers.forEach(setTravel);
  for(const m of all('.machine')){
    const i=+m.dataset.seat,j=nextForStation(i),kind=j?operation(j).kind:i===0&&work.length?'coordinate':e.r===i?'report':'idle';
    m.dataset.process=kind;
    const owner=transfers.find(p=>p.entry&&p.to===i&&(i===0?p.reply:j&&p.job===j));
    // No simulated work for reminders, rebroadcasts or courtesy copies.
    const sent=transfers.find(p=>p.exit&&p.from===i&&p.reply&&p.e===e);
    if(owner)setStroke(owner,m);
    else if(sent)sent.release=warmUnit(m);
    const device=m.querySelector('.scan,.press,.signal');
    if(device){
      device.removeAttribute('style');
      for(const line of device.children)line.style.strokeWidth='';

      if(motionOK()){
        device.style.animation='none';
        device.style.opacity=0;
        if(owner){
          owner.device=device;
          if(i===0)device.style.display='block';
          else{
            if(i===4)device.style.filter='drop-shadow(0 1px 0 var(--ink))';
            for(const line of device.children)line.style.strokeWidth=i===1?'10':'5';
          }
        }
      }
    }
  }
}

// The preview's five short, deterministic sounds use no remote assets.
// No AudioContext until a user gesture, and no preference saved across loads.
function motionSounds(sr=48000){
  const bank={};
  let seed=4213;
  const rand=()=>{seed=(1664525*seed+1013904223)>>>0;return seed/2147483648-1};
  const sound=(name,duration,build)=>{
    const z=new Float32Array(Math.ceil(duration*sr));
    const tap=(at,f,vol,decay=.035,ring=0)=>{
      const i0=Math.round(sr*at);
      let a=0,b=0;
      for(let i=i0;i<z.length;i++){
        const t=(i-i0)/sr;
        const q=2*Math.PI*f*(t+.0016*(1-Math.exp(-t/.009))*(1-ring));
        const noise=rand();a+=.26*(noise-a);b+=.052*(noise-b);
        const pickup=1-Math.exp(-t/(.0016+ring*.0026));
        const env=Math.exp(-t/decay);
        const body=Math.sin(q)+(.58-ring*.32)*Math.sin(1.83*q)*env+.25*Math.sin(3.17*q)*env*env+.12*Math.sin(5.32*q)*env**3;
        z[i]+=vol*pickup*(body*env+(a-b)*(1.1-.7*ring)*Math.exp(-t/.012));
      }
    };
    const slide=(at,length,level)=>{
      let l=0,h=0;const j0=Math.round(sr*at);
      for(let i=j0;i<Math.min(z.length,j0+length*sr);i++){
        const t=(i-j0)/sr,u=t/length,noise=rand();
        l+=(noise-l)*.044;h+=(noise-h)*(.22-.12*u);
        z[i]+=level*(h-l)*Math.sin(Math.PI*u)**1.5*(.9+.1*Math.sin(Math.PI*2*28*t));
      }
    };
    build(tap,slide);
    const echo=Math.floor(.019*sr);
    for(let i=echo;i<z.length;i++)z[i]+=.055*z[i-echo];
    for(let i=0;i<Math.round(.018*sr);i++)z[z.length-1-i]*=i/(.018*sr);
    bank[name]=z;
  };
  sound('in',.38,(tap,slide)=>{slide(0,.21,.095);tap(.095,317,.078,.029);tap(.133,221,.035,.04)});
  sound('press',.59,(tap,slide)=>{slide(.002,.105,.073);tap(.057,139,.172,.066);tap(.102,269,.045,.038)});
  sound('out',.35,(tap,slide)=>{tap(.002,442,.072,.026);tap(.039,654,.044,.025);slide(0,.165,.060)});
  sound('FAIL',.76,(tap,slide)=>{slide(0,.14,.048);tap(.012,330,.097,.063,.65);tap(.142,196,.128,.085,.7);tap(.173,112,.044,.056)});
  sound('PASS',.96,(tap,slide)=>{slide(0,.145,.044);tap(.012,392,.083,.089,.9);tap(.137,587.33,.091,.131,.93);tap(.166,784,.022,.118,.94)});
  return bank;
}

const motionAudio=(()=>{
  let ctx,bank,enabled=false,pending=false,normal,paired,screen;
  let lastIndex=-1,lastTime=0,armed=false;
  const voices=new Set();
  const active=()=>onScreen&&!document.hidden&&(!desk||screen.classList.contains('front'));
  function silence(){
    for(const voice of voices)voice.stop();
    voices.clear();
  }
  function draw(){
    for(const button of [normal,paired]){
      if(!button)continue;
      button.title=enabled?'Turn sound off':'Turn sound on';
      button.setAttribute('aria-pressed',String(enabled));
      button.style.background=enabled?'var(--accent)':'var(--paper)';
      button.innerHTML=`<svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
        <path d="M3 9h4l5-4v14l-5-4H3z"/><path d="${enabled?'M16 8q4 4 0 8M19 5q7 7 0 14':'M16 10l5 5m0-5-5 5'}"/></svg>`;
    }
  }
  async function toggle(){
    if(pending||!active())return;
    if(enabled){enabled=false;silence();draw();return}
    pending=true;
    try{
      ctx??=new AudioContext();
      await ctx.resume();
      if(!active()||ctx.state!=='running')return;
      if(!bank){
        bank={};
        for(const [name,samples] of Object.entries(motionSounds())){
          const buffer=ctx.createBuffer(1,samples.length,48000);
          buffer.copyToChannel(samples,0);bank[name]=buffer;
        }
      }
      lastIndex=idx;lastTime=clock;armed=!run&&progress===0;
      enabled=true;draw();
    }catch{toast('Sound unavailable in this browser.')}
    finally{pending=false}
  }
  function control(doc,id){
    const button=doc.createElement('button');
    button.type='button';button.id=id;button.setAttribute('aria-label','Sound');
    button.style.cssText='display:grid;place-items:center;flex:none;width:32px;height:32px;padding:0;border:1px solid var(--rim);color:var(--ink)';
    button.onclick=toggle;
    return button;
  }
  window.addEventListener('DOMContentLoaded',()=>{
    if(embedded)return;
    screen=inDesk?frameElement:$('app');
    normal=control(document,'motionSound');
    $('controls').append(normal);draw();
    // The comparison dialog replaces its own transport on each opening.
    // Only its active, clock-owning view may supply the button.
    const host=inDesk?parent.document:document,pair=host.getElementById('pair');
    const observer=new MutationObserver(()=>{
      if(!onScreen)return;
      const play=host.getElementById('pairPlay');
      if(!play)return;
      paired=control(host,'pairSound');
      play.after(paired);draw();
    });
    if(pair)observer.observe(pair,{childList:true});
    const stop=()=>{if(!run||!active())silence()};
    const state=new MutationObserver(stop);
    for(const el of [document.body,screen])state.observe(el,{attributes:true,attributeFilter:['class']});
    document.addEventListener('visibilitychange',stop);
    window.addEventListener('pagehide',ev=>{
      silence();
      if(!ev.persisted){observer.disconnect();state.disconnect();ctx?.close()}
    });
  });
  function play(name){
    const voice=ctx.createBufferSource();
    voice.buffer=bank[name];voice.connect(ctx.destination);
    voice.onended=()=>voices.delete(voice);
    voices.add(voice);voice.start();
  }
  return ()=>{
    if(!enabled)return;
    const i=lastIndex,t=lastTime;
    lastIndex=idx;lastTime=clock;
    // Scrubbing pauses the real player. Redraws, mirrors and camera changes
    // never advance this clock. A direct link can start on an exact event.
    if(!run){armed=progress===0;return}
    if(!active()||!previous||clock<t||idx<i){armed=false;return}
    if(idx===i&&clock===t)return;
    const launch=idx!==i||armed;
    armed=false;
    const e=log[idx];
    if(launch&&routes(e).length){
      if(e.k==='FAIL'||e.k==='PASS')return play(e.k);
      if(e.k!=='BUILD'||work.some(j=>j.start===e))return play('out');
    }
    for(const j of work){
      const span=j.end.time-j.start.time;
      const crosses=r=>t<j.start.time+r*span&&clock>=j.start.time+r*span;
      if(crosses(.74))return play('in');
      if(j.r===1&&crosses(.91))return play('press');
    }
  };
})();
