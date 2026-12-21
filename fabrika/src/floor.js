// Isometric drawing. Positions describe the five roles, never a physical measurement.
function drawFloor() {
  const paper='var(--paper)',ink='var(--ink)',edge='var(--sub)',light='var(--fog)',shadow='var(--shade)';
  const pt=(x,y,z=0)=>plane(x-y,x+y,z);
  centers=origins.map(ground);
  const path=(points,fill='none',width=1,color=ink,close=false)=>
    `<path d="M${points.map(p=>p.join(',')).join('L')}${close?'Z':''}" stroke="${color}" stroke-width="${width}" fill="${fill}"/>`;
  const face=(points,fill,w=1,c)=>path(points.map(p=>pt(...p)),fill,w,c,true);
  const line=(a,b,w,c)=>path([pt(...a),pt(...b)],'none',w,c);
  const many=(n,fn)=>Array.from({length:n},(_,i)=>fn(i)).join('');
  function box(x,y,z,u,v,h,top=paper,front=light,side=shadow,w=1.15){
    const a=x+u,b=y+v,k=z+h;
    return face([[x,b,z],[a,b,z],[a,b,k],[x,b,k]],front,w)
      +face([[a,y,z],[a,b,z],[a,b,k],[a,y,k]],side,w)
      +face([[x,y,k],[a,y,k],[a,b,k],[x,b,k]],top,w);
  }
  function tube(x,y,z,r,h,f=light){
    h*=vertical();const [a,b]=pt(x,y,z),t=b-h;
    return `<g transform="translate(${a},${t})" stroke="${ink}" stroke-width="1.2">
      <path d="M-${r} 0v${h}a${r} ${r*camera.tilt} 0 0 0 ${2*r} 0V0" fill="${f}"/>
      <path d="M${r*.45} 0v${h}" stroke="${edge}" stroke-width="${r*.55}" opacity=".25"/>
      <ellipse rx="${r}" ry="${r*camera.tilt}" fill="${paper}"/></g>`;
  }
  const neon='currentColor';
  const vent=(x,y,z,n,h)=>many(n,i=>line([x+4*i,y,z],[x+4*i,y,z+h],2.1,ink));
  const glass=(x,y,z,u,v,h)=>box(x,y,z,u,v,h,paper,ink,edge)+
    many(Math.floor(u/10),i=>line([x+i*10+4,y+v,z+1],[x+i*10+4,y+v,z+h-1],1.5,light))+
    many(Math.floor(v/10),i=>line([x+u,y+i*10+4,z+1],[x+u,y+i*10+4,z+h-1],1.5,light));
  const deck=()=>box(-55,-49,-11,110,98,7,shadow,ink,edge)+box(-55,-49,-4,110,98,5,paper,light,shadow)
    +face([[-50,-44,1],[50,-44,1],[50,44,1],[-50,44,1]],'url(#hatch)',.7,edge)
    +[-50,50].map(x=>[-44,44].map(y=>tube(x,y,1,2.2,1.4)).join('')).join('');
  function tower(){
    return box(-32,-31,1,64,62,9)+box(-21,-20,10,42,40,44)
      +vent(-15,20,16,5,31)+box(10,20,12,8,2,24,paper,ink)
      +box(-35,-34,54,70,68,6)+glass(-30,-29,60,60,58,20)
      +box(-34,-32,80,68,64,5)+box(-24,-22,85,48,44,3,light)
      +tube(0,0,88,11,5)+tube(0,0,93,4,12)+line([0,0,105],[0,0,123],2)
      +`<circle cy="-${123*vertical()}" r="4" fill="currentColor"/>`+box(25,32,55,7,2,4,neon,neon);
  }
  function mill(){
    let s=tube(-37,-27,0,8,83)+tube(-37,-27,79,9,6,neon)+tube(-37,-27,85,9,4)
      +tube(-17,-27,0,7,66)+tube(-17,-27,64,8,5,neon)+tube(-17,-27,69,8,3)
      +box(-42,-17,1,86,54,34,paper,paper,shadow);
    for(let i=0;i<3;i++){
      const x=-42+i*28.67,a=x+28.67;
      s+=face([[x,37,35],[a,37,35],[a,37,56]],light)
        +face([[a,-17,35],[a,37,35],[a,37,56],[a,-17,56]],edge)
        +many(6,j=>line([a,j*9-14,37],[a,j*9-14,54],1.5,light))
        +face([[x,37,35],[x,-17,35],[a,-17,56],[a,37,56]],paper)
        +many(4,j=>line([x,j*12-10,35],[a,j*12-10,56],.6,shadow));
    }
    return s+glass(-37,37,17,48,1,11)+box(18,37,2,21,1,26,paper,ink)
      +many(5,j=>line([19,38,7+j*4],[38,38,7+j*4],1,light))
      +box(44,-10,2,1,29,21,paper,neon,edge)+many(5,j=>line([45,-8+j*5,3],[45,-8+j*5,22],1,light));
  }
  function search(){
    return box(-43,-34,1,86,68,12)+box(-35,-28,13,70,55,13)
      +many(3,i=>tube(-28+i*27,-8,26,16,29+i*9)+many(4,j=>tube(-28+i*27,-8,27+j*(7+i*2.1),17,3,edge))
        +tube(-28+i*27,-8,55+i*9,17,4)+tube(-28+i*27,-8,59+i*9,9,3,neon))
      +box(-30,19,26,61,12,10,paper,edge)+vent(-24,34,4,13,6)
      +many(7,j=>line([-24+j*8,31,28],[-24+j*8,31,34],3,j===5?neon:paper));
  }
  function check(){
    let s=box(-41,-34,1,82,68,11)+box(-42,-20,12,84,40,5,edge);
    for(let i=0;i<13;i++)s+=line([-39+i*6.5,-19,18],[-39+i*6.5,19,18],3,light);
    s+=box(-20,-32,12,34,10,52)+box(-5,-13,18,29,26,23,paper,paper,shadow)
      +box(-20,22,12,34,10,52)+vent(-15,32,19,5,15)
      +box(-22,-34,64,38,68,10)+box(-17,-30,74,28,60,6,paper,edge,ink)
      +line([-11,32,53],[-4,32,45],3,neon)+line([-4,32,45],[8,32,61],3,neon)
      +box(21,24,12,13,8,7,neon);
    return s;
  }
  function bench(){
    return box(-44,-32,1,86,65,9)+box(-41,-26,10,57,42,55,paper,light,shadow)
      +box(-39,-23,65,53,36,4)+vent(-31,16,14,10,7)
      +face([[-35,16,27],[10,16,27],[10,16,59],[-35,16,59]],ink)
      +many(4,i=>line([-34,16,31+i*8],[9,16,31+i*8],.55,edge))
      +path([[-33,42],[-24,42],[-20,47],[-16,36],[-11,54],[-6,32],[-2,43],[8,43]].map(([x,z])=>pt(x,16,z)),'none',2.25,'var(--paper)')
      +tube(30,-16,10,11,32)+tube(30,-16,42,11,5,neon)+tube(30,-16,47,6,4)
      +tube(30,9,10,11,24)+tube(30,9,34,11,5,neon)
      +box(-33,18,10,50,13,8,paper,edge)+many(6,i=>tube(-27+i*7,25,18,2,1.5,i>3?neon:paper));
  }
  // seat order: conductor, builder, optimizer, verifier, evaluator
  const [towerAt,millAt,searchAt,checkAt,benchAt]=centers;
  const labels=[
    [towerAt[0]-303,towerAt[1]-89],
    [Math.max(millAt[0]+127,towerAt[0]+118),Math.min(millAt[1]-158,checkAt[1]-152)],
    [Math.max(14,searchAt[0]-184),searchAt[1]+71],
    [Math.min(812,checkAt[0]-20),checkAt[1]+71],
    [Math.min(812,benchAt[0]+183),benchAt[1]+1]
  ];
  const gap=labels[3][1]+72-labels[4][1];
  if(gap>0&&labels[4][0]+208>labels[3][0])labels[4][0]=labels[3][0]-210;
  const wires=labels.map(([x,y],i)=>{
    const [a,b]=centers[i];
    if(i===0)return `M${x+202} ${y+20}h16L${a-29} ${b-47}`;
    if(i===1)return `M${x-9} ${y+22}h-27L${a+36} ${b-76}`;
    if(i===4)return `M${x-8} ${y+17}h-43L${a+76} ${b+5}`;
    return `M${x+90} ${y-1}v-23L${a+(i===2?-62:46)} ${b+29}`;
  });
  const machines=[tower,mill,search,check,bench];
  const device=[
    `<g transform="translate(0,${-123*vertical()})"><circle class="signal" r="10" stroke="currentColor" fill="none" stroke-width="2"/></g>`,
    `<g class="press">${[-37,-17].map((x,i)=>line([x,-27,i?76:94],[x,-27,i?82:100],5,neon)).join('')}</g>`,
    `<g class="scan">${line([-31,12,55],[31,12,55],4,neon)}</g>`,
    `<g class="scan">${line([-17,33,46],[13,33,46],3,neon)}</g>`,
    `<g class="scan">${line([-35,16,44],[10,16,44],2,neon)}</g>`
  ];
  const plant=centers.map(([x,y],i)=>`<g class="machine" data-seat="${i}" data-pin="machine-${i}" role="button" tabindex="0" aria-label="Inspect ${DATA.roles[i].name}">
    <g transform="translate(${x},${y})"><path d="${chain([[-55,-55],[55,-55],[55,55],[-55,55]].map(([a,b])=>pt(a,b,-12)))}Z" fill="var(--shade)" opacity=".45"/>
    <path class="halo" d="${chain([[-60,-60],[60,-60],[60,60],[-60,60]].map(([a,b])=>pt(a,b,-4)))}Z" fill="none" stroke="currentColor" stroke-width="2.2" stroke-dasharray="6 4"/>
    <g transform="scale(.92)">${deck()}<g class="unit">${machines[i]()}${device[i]}</g></g></g>
    <path class="wire" d="${wires[i]}" fill="none" stroke="currentColor" stroke-width="1.3"/>
    <g class="caption" transform="translate(${labels[i].join(',')})">
      <rect x="-5" y="-5" width="201" height="67" fill="${paper}" opacity=".96"/>
      <rect width="23" height="23" fill="currentColor"/><text x="11.5" y="16.5" text-anchor="middle" fill="${paper}" font-size="13" font-family="Mono">0${i+1}</text>
      <text x="31" y="19" font-size="26" font-family="Head" fill="currentColor">${DATA.roles[i].name}</text>
      <text x="1" y="44" font-size="15" font-family="Mono" fill="currentColor" id="state${i}"></text>
      <rect class="waitbase" x="1" y="52" height="3" width="181" fill="var(--shade)"/><rect id="fill${i}" x="1" y="52" height="3" width="0" fill="currentColor"/>
    </g></g>`).join('');
  return `<svg id="factory" viewBox="${cameraBox()}" data-angle="${cameraKey()}" xmlns="http://www.w3.org/2000/svg" stroke-linejoin="round">
    <defs><pattern id="hatch" patternUnits="userSpaceOnUse" width="5" height="5"><path d="M0 5L5 0" stroke="var(--rim)" stroke-width=".8"/></pattern>
    <pattern id="iso" patternUnits="userSpaceOnUse" width="64" height="30.72"><path d="M0 0L64 30.72M64 0L0 30.72" stroke="var(--rim)" stroke-width=".65" opacity=".42"/></pattern></defs>
    <g transform="${cameraMatrix()}"><path d="M2 267L515 21L1028 267L515 513Z" fill="url(#iso)"/>
    <path d="M30 270L515 38L1000 270L515 502Z" fill="none" stroke="var(--sub)" stroke-dasharray="4 6" opacity=".6"/></g>
    <g fill="none">${beltNetwork()}</g>
    <g id="belts" fill="none" pointer-events="none"></g>
    ${plant}
    <g id="packages"></g></svg>`;
}
