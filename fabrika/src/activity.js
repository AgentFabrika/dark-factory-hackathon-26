// Project only observed calls and results, sampled on the replay clock.
// There is no per-call command, private output, or inferred agent intent.
const toolNames=['Shell','Read','Edit','Write','Execute'];
function callRow(row){
  const [start,tool,end,error]=row;
  const result=end&&end<=clock*1000;
  const status=result?error?'Error':end-start<1000?'<1 s':elapsed((end-start)/1000):clock>=last?'No result':'Started';
  return `<div class="toolLine"><time>${stamp(start/1000)}</time><span>${toolNames[tool]}</span><code>${esc(status)}</code></div>`;
}
function refreshActivity(){
  const area=$('activity');if(!area||area.parentElement.closest('[hidden]'))return;
  const r=parcel?(parcel.job?parcel.to:parcel.from):+area.dataset.role,stage=cycle(),since=stage.events[0].time;
  const tm=Math.floor(clock*10)*10+r;
  if(area.sample===tm)return;
  area.sample=tm;
  const rows=callTimes[r].filter(x=>x[0]>=since*1000&&x[0]<=clock*1000);
  const msg=stage.events.findLast(e=>known(e)&&e.r===r&&taskPosts.has(e)&&sec(taskPosts.get(e).at)<=clock);
  const post=msg&&taskPosts.get(msg);
  const quote=post&&post.verb!=='ASSIGN'&&post.text.split('\n').slice(2).find(v=>/^[A-Za-z]/.test(v));
  const last=rows.slice(-2).reverse();
  const key=[r,rows.length,msg?.i,...last.map(row=>row[2]&&row[2]<=clock*1000)].join('/');
  if(key===area.activityKey)return;
  const first=!area.activityKey;
  area.activityKey=key;
  const target=area.querySelector('.latestCalls');
  const content=last.map(callRow).join('');
  if(content!==target.innerHTML){
    target.innerHTML=content;
    if(!first)settle(target.firstElementChild);
  }
  const total=area.querySelector('[data-tool-log]');
  area.querySelector('b').textContent=roles[r].name+' activity';
  area.dataset.pin='activity-'+r;
  total.dataset.toolLog=r;
  total.textContent=rows.length+' call'+(rows.length===1?'':'s')+' ↗';total.hidden=!rows.length;
  const speech=area.querySelector('.voice');
  if(quote){
    if(speech.dataset.letter!==String(msg.i)){
      speech.dataset.letter=msg.i;
      speech.innerHTML=`<time>${post.at.slice(0,8)}</time><span>${esc(quote)}</span>`;
      if(!first)settle(speech);
    }
  }
  speech.hidden=!quote;
  area.hidden=!quote&&!rows.length;
}
function activity(r){
  return `<section id="activity" data-role="${r}" data-pin="activity-${r}">
    <div><b>${roles[r].name} activity</b><button data-tool-log="${r}"></button></div>
    <div class="latestCalls"></div><button class="voice" hidden></button>
  </section>`;
}
document.addEventListener('click',ev=>{
  const b=ev.target.closest('[data-tool-log]');if(!b)return;
  const r=+b.dataset.toolLog;
  const rows=callTimes[r].filter(x=>x[0]>=cycle().events[0].time*1000&&x[0]<=clock*1000);
  modal(roles[r].name+' / Stage '+cycle().s,`<h2>Tool calls</h2>
    <p>Through ${stamp(clock)} UTC. Duration runs from the call to its recorded result. Commands and outputs are private.</p>
    <div class="toolLog">${rows.reverse().map(callRow).join('')}</div>`);
});
