const travel={
  '01':[.635,.8],'02':[.59,.78],'03':[.52,.75],'04':[.55,.79],
  '10':[.21,.48],'20':[.21,.48],'30':[.24,.56],'40':[.21,.61],
  '42':[.61,.78],'13':[.25,.775],'14':[.25,.775]
};
function setTravel(p,i){
  // The four branches from the tower share their first section.
  // Start past the forks so the packets stay distinguishable.
  [p.railStart,p.railEnd]=planName==='original'?(travel[''+p.from+p.to]||[.235,.765]):[.30,.70];

  // Only a matched job can drive a machine. A reply can also start
  // another job, e.g. BUILD leaving the mill for the two checks.
  const reply=p.from===p.e.r&&cycle().jobs.find(j=>j.end===p.e&&j.r===p.from);
  // Extra broadcast copies already have a window past the shared fork.
  if(!pairedPlan()&&!p.job&&(!reply||(p.to!==reply.from&&p.to!==0)))return;
  p.intake=motionOK();
  if(pairedPlan()||reply&&p.from===p.e.r)p.exit=railPort(p,2*i,false);
  if(pairedPlan()||p.job||p.to===0)p.entry=railPort(p,2*i+1,true);
  if(!p.entry&&!p.exit)return;
  const box=document.createElementNS(p.node.namespaceURI,'g');
  p.node.insertBefore(box,p.node.querySelector('circle'));
  box.append(p.node.querySelector('ellipse'),...p.node.querySelectorAll(':scope > g[stroke],:scope > path'));
  p.box=box;
  p.tag=p.node.querySelector('.parcel-label');
  if(pairedPlan()&&p.job&&p.entry){
    const marker=document.createElementNS(p.node.namespaceURI,'g');
    marker.setAttribute('class','processMark');
    marker.setAttribute('pointer-events','none');
    marker.innerHTML=`<rect x="-37" y="-20" width="74" height="21" rx="1.8" fill="var(--ink)"/><text text-anchor="middle" font-family="Mono" font-size="13" fill="var(--paper)" x="-18" y="-5">#${p.node.dataset.work}</text><path d="M4 -10H29" stroke="var(--paper)" opacity=".34" stroke-width="4"/><path d="M4 -10H29" stroke="var(--accent)" stroke-width="4" pathLength="1"/>`;
    p.node.append(marker);p.processMark=marker;
  }
  // Keep return labels apart from work going the other way on the two forks.
  if(!pairedPlan()&&p.exit&&p.to===0&&p.from!==3){
    p.tag.setAttribute('transform',p.from===4?'translate(54,-20)':'translate(0,-63)');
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
  if(!incoming&&!pairedPlan())p.railStart+=10*fraction/(length*edge);
  // A returning contract and the following request share one physical door.
  const prior=transfers.slice(0,Math.floor(k/2)).flatMap(q=>[q.entry,q.exit])
    .find(d=>d&&d.x===e&&d.y===f);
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
  const [ax,ay]=plane(dx,dy),near=ax>=0?14:-14,front=ay>0;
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
    housing.classList.add('rearIntake');housing.dataset.transfer=Math.floor(k/2);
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
  lightRollers(p.exit,1-at/.075);
  lightRollers(p.entry,(at-.78)/.12);
  const incoming=p.entry&&(!p.exit||at>=.5);
  const {clip,x,y,ax,ay}=incoming?p.entry:p.exit;
  const t=incoming?clamp((at-.74)/.16,0,1):0,pull=t*t*(3-2*t);
  const [px,py]=railPosition(p,at+(1-at)*pull);
  const dx=px-x,dy=py-y;
  const leaving=pairedPlan()&&!incoming?clamp(1-at/.09,0,1):0;
  const recess=24*pull+17*leaving*leaving;
  const u=ax*recess,v=ay*recess;
  p.tag.style.opacity=clamp(1-3*pull-.6*leaving,0,1);
  p.tag.style.pointerEvents=pull>=1/3?'none':'';
  p.box.setAttribute('transform',`translate(${-u},${-v})`);
  clip.setAttribute('transform',`translate(${u-dx},${v-dy})`);
  p.box.style.clipPath=Math.hypot(dx,dy)<58?`url(#${clip.id})`:'';
  p.box.style.opacity=clamp((1-pull)*12,0,1);
  if(p.processMark){
    const active=incoming&&at>.84;
    p.processMark.style.display=active?'':'none';
    if(active){
      const [cx,cy]=centers[p.to];
      p.processMark.setAttribute('transform',`translate(${cx-px},${cy-py-(p.to===0?124:91)*vertical()-8})`);
      p.processMark.lastElementChild.setAttribute('stroke-dasharray',clamp((at-.84)/.16,0,1)+' 1');
    }
  }
  return [px,py];
}

// One device per station, even when an older build is still awaiting a verdict.
function moveDevice(p,at){
  const el=p.device;
  if(!el)return;
  const sweep=clamp((at-.835)/.165,0,1);
  if(p.to===0){
    el.style.transform=`scale(${.25+2.15*sweep})`;
    el.style.opacity=sweep>0?1-sweep:0;
  }else{
    const lift=p.to===1?-12*Math.sin(Math.PI*sweep):-10+21*sweep;
    el.style.transform=`translateY(${lift*vertical()}px)`;
    el.style.opacity=sweep>0&&sweep<1?1:0;
  }
}
function moveTraffic(){
  if(mode!=='floor'||!$('factory'))return;
  const animate=motionOK();
  if(transfers.some(p=>p.intake!=null&&p.intake!==animate)){
    showTraffic(log[idx],true);paintParcel();
  }
  const narrow=innerWidth<590;
  labels.forEach(([name,j],i)=>{
    const label=name+(j&&!pairedPlan()&&(!narrow||camera.zoom>=1.45)?' '+elapsed(remaining(j)):'');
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
    let at=p.job?completed(p.job):progress;
    const dispatch=pairedPlan()&&p.job&&p.e.k==='OPEN';
    if(dispatch){
      const post=taskPosts.get(p.e);
      const sent=post?sec(post.at.slice(0,8)):p.e.time;
      const age=Math.max(0,clock-sent);
      const q=clamp(age/Math.max(1,p.job.end.time-sent),0,1);
      // Separate boxes leaving together. The meter above retains elapsed time.
      at=q+.30*(1-q)*(1-Math.exp(-age/25));
    }
    // A job's clock includes the processing interval. Keep the loading lip
    // free by easing away from it early. The progress meter keeps recorded time.
    if(pairedPlan()&&p.job&&!dispatch)at=at+.19*(1-at)*(1-Math.exp(-at*27));
    const [x,y]=p.box?atDock(p,at):railPosition(p,at);
    moveDevice(p,at);
    if(pairedPlan()&&p.tag&&p.exit&&dispatch){
      const far=Math.hypot(x-p.exit.x,y-p.exit.y);
      const clear=clamp((far-(p.to===1?11:22))/(p.to===1?14:30),0,1);
      p.tag.style.opacity=Number(p.tag.style.opacity)*clear;
      p.tag.style.pointerEvents=Number(p.tag.style.opacity)>.14?'':'none';
      p.tag.setAttribute('transform',p.to===1?'translate(-26,0)':p.to===4?'translate(-15,-1)':p.to===3?'translate(23,0)':'translate(0,-2)');
    }
    p.xy=[x,y];
    const top=p.box?y:y-p.offset;
    p.node.setAttribute('transform',`translate(${x.toFixed(2)},${top.toFixed(2)})`);
  }
  if(!editing)alignFloor();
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
  for(const old of all('.rearIntake'))old.remove();
  transfers.forEach(setTravel);
  for(const m of all('.machine')){
    const i=+m.dataset.seat,j=nextForStation(i),kind=j?operation(j).kind:i===0&&work.length?'coordinate':e.r===i?'report':'idle';
    m.dataset.process=kind;
    const device=m.querySelector('.scan,.press,.signal');
    if(device){
      device.removeAttribute('style');
      const owner=transfers.find(p=>p.entry&&p.to===i&&(i===0||p.job===j));
      if(owner||transfers.some(p=>p.exit&&p.from===i)){
        device.style.animation='none';
        device.style.opacity=0;
        if(owner){
          owner.device=device;
          if(i===0)device.style.display='block';
        }
      }
    }
    if(m.dataset.event!==String(idx)&&motionOK()&&run&&m.dataset.event!=null){
      const sent=i===e.r,receives=routes(e).includes(i);
      if(sent||receives){
        const ring=m.querySelector('.halo');
        ring.animate([{opacity:.18,strokeWidth:1},{opacity:1,strokeWidth:sent?4:3},{opacity:.40,strokeWidth:2}],{duration:sent?670:900,easing:'ease-out'});
      }
    }
    m.dataset.event=idx;
  }
}
