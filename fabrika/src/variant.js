/* One scale for the stage rail and the five request-to-response tracks. */
window.addEventListener('DOMContentLoaded', () => queueMicrotask(() => {
  const strip=document.getElementById('stagebar'), tracks=document.getElementById('bars');
  if(!strip || !tracks || typeof cycles==='undefined' || !cycles.length || tracks.querySelector('.intervals'))return;
  const origin=cycles[0].events[0].time;
  const span=cycles.at(-1).events.at(-1).time-origin;
  if(span<=0)return;
  const plot=document.createElement('div');
  plot.className='intervals';
  plot.setAttribute('aria-hidden','true');
  for(const stage of cycles){
    const button=strip.querySelector('[data-stage="'+stage.s+'"]');
    if(button){
      const stop=cycles[stage.s]?.events[0].time??origin+span;
      const seconds=stop-stage.events[0].time;
      button.style.setProperty('--duration',seconds/span);
      const time=document.createElement('time');
      time.textContent=Math.round(seconds/60)+' min';
      time.title='Recorded segment, including setup and handover';
      button.append(time);
    }
    for(const segment of stage.jobs){
      const width=(segment.end.time-segment.start.time)/span;
      if(width<=0)continue;
      const bar=document.createElement('i');
      bar.style.left=(segment.start.time-origin)/span*100+'%';
      bar.style.width=width*100+'%';
      bar.style.top=(segment.r*12+2)+'px';
      plot.append(bar);
    }
  }
  tracks.prepend(plot);
}));
