// Separate Git branches, same player. No agent runs when a view is opened.
const workspaces={
  'lab-tasks':{
    name:'Task objects',desc:'Packet contents, contracts and replies',files:'operations.js · parcel.js',
    aim:'Önce Conductor → Evaluator görevinde paketin ne taşıdığını, neden çıktığını, hangi koşulda işleneceğini ve nasıl cevaplandığını tek bakışta anlaşılır kıl. Kayıt ile beklentiyi ayır.'},
  'lab-story':{
    name:'Run opening',desc:'First scene, headlines and timing',files:'story.js',
    aim:'İlk açılışta izleyicinin amacı, ilk iş bölünmesini ve sıradaki olayı anlamasını sağla. Zamanı ve doğrudan açılan kayıt bağlantılarını koru.'},
  'lab-trace':{
    name:'Agent trace',desc:'Station history, files and evidence',files:'trace.js',
    aim:'İstasyonda kimin ne yazdığına, değişen dosyaya ve ölçüme kaynağından ulaşılmasını tasarla. Gerçek alıntıyı özetten ayır. Eksik BAND metni veya araç çağrısı uydurma.'},
  'lab-motion':{
    name:'Motion',desc:'Handoffs and machine reactions',files:'motion.js',
    aim:'Giriş, işleme ve çıkış hareketini kamera ve oynatıcı saatine bağlı tut. Hareketi azalt ayarını koru. Kayıttan bilinmeyen gerçek teslim veya işlem anı üretme.'},
  'lab-sound':{
    name:'Sound',desc:'Optional cues for selected events',files:'sound.js',
    aim:'Sesin gerekli olup olmadığını küçük bir deneyle sına. Varsayılan sessiz olsun. Yalnızca kullanıcı açarsa, görünen ve oynatılan kayıtta ses üret. Karşılaştırma, arka plan ve ileri geri sarma çift tetiklemesin.'},
  'lab-map':{
    name:'Floor & camera',desc:'Buildings, routes and navigation',files:'floor.js · plan.js · camera.js',
    aim:'Stage 1 binaları, görüş açıları ve ray yerleşimini dene. İstek, cevap ve sürüm eşleşmelerini koru. Taşınan bir bina geçmişi değiştirmesin.'}
};
function workspaceRows(keys){
  const head=releases.ata?.[0];
  return keys.map(k=>{
    const a=workspaces[k],r=releases[k][0],same=head?.build===r.build;
    return `<div class="area">
      <button class="areaTitle" data-visit="${k}" aria-pressed="${k===viewKey}">
        <b>${a.name}${unread.has(k)?' ●':''}</b><span>${a.desc}</span></button>
      <button class="copyBrief" data-brief="${k}">Copy brief</button>
      <div><code>${same?'Same as Ata':r.sha.slice(0,8)}</code>
      ${k===viewKey?'<button class="link" data-compare="ata">Compare with Ata</button>':
        `<button class="link" data-visit="${k}">Open ↗</button>${!same||viewKey!=='ata'?`<button class="link" data-compare="${k}">Compare</button>`:''}`}</div>
    </div>`;
  }).join('');
}
async function copyWorkspace(k){
  const a=workspaces[k],name=k.slice(4),branch='fabrika-'+k;
  const scene=new URLSearchParams(state());
  const personal=scene.get('l')==='custom';
  if(personal)scene.delete('l');
  const text=[
    `Fabrika / ${a.name}. Bu konuşmada benimle yalnızca bu alanı geliştir.`,
    `Çalışma makinesinde ~/fabrika-work/${name}/fabrika dizinini kullan. Dal ${branch}. Önce git status -sb ile doğrula. Yerel çalışma yoksa bağlı dark-factory reposunun bu dalını ayrı bir çalışma dizinine al.`,
    `fabrika/AGENTS.md ile FACTORY-MODEL.md dosyalarını oku. src içinde kendi alanında çalış (${a.files}).`,
    a.aim,
    `Bu bir Run 08 tekrarı. Önce mevcut durumu incele, benim yönlendirmemle tek bir değişikliği dene. Başlangıç sahnem\n${location.origin}${routeTo(k)}#${scene}`,
    ...(personal?['Özel bina konumları tarayıcıda saklı. Bağlantı standart yerleşimi açar.']:[]),
    `Yayın istediğimde test et, yalnızca ${branch} dalına pushla. Canlı SHA’yı doğrula. Bana karşılaştırma bağlantısı, commit, test sonucu ve açık kalan riski ver. Ana dala veya diğer denemelere birleştirme.`
  ].join('\n');
  try{await navigator.clipboard.writeText(text);toast('Brief copied · '+a.name)}
  catch{
    closeVersions();modal(a.name+' / Copy brief','<textarea id="briefText" readonly rows="12" aria-label="Agent brief"></textarea>');
    $('briefText').value=text;$('briefText').select();
  }
}
