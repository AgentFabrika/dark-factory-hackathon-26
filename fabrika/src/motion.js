const travel={
  '01':[.635,.8],'02':[.59,.78],'03':[.52,.75],'04':[.55,.79],
  '10':[.21,.48],'20':[.21,.48],'30':[.24,.56],'40':[.21,.61],
  '42':[.61,.78],'13':[.25,.775],'14':[.25,.775]
};
function moveTraffic(){
  if(mode!=='floor'||!$('factory'))return;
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
    // The four branches out of the tower share their first section.
    // Stagger the visible windows past the forks, so packages never teleport.
    const [start,end]=planName==='original'?(travel[''+p.from+p.to]||[.235,.765]):[.30,.70];
    const [x,y]=ground(segment(p.points,start+(end-start)*at));
    const top=y-p.offset;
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
  for(const m of all('.machine')){
    const i=+m.dataset.seat,j=nextForStation(i),kind=j?operation(j).kind:i===0&&work.length?'coordinate':e.r===i?'report':'idle';
    m.dataset.process=kind;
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
