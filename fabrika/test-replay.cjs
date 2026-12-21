// Run after python3 build.py, with Playwright available to Node.
// Optional argument: the published URL of a view that uses this player.
const assert = require('node:assert/strict');
const {pathToFileURL} = require('node:url');
const playwright = require('playwright');
const base = process.argv[2] || pathToFileURL(__dirname + '/out/index.html').href;

async function test() {
  const browser = await playwright[process.env.ENGINE || 'chromium'].launch();
  try {
    const page = await browser.newPage({viewport:{width:1440,height:900}});
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    page.setDefaultTimeout(10000);
    page.setDefaultNavigationTimeout(35000);
    await page.goto(base+'#e=9&t=8300&c=9.3');
    await page.waitForSelector('#packagePreview:not([hidden])');
    assert.equal(await page.evaluate(()=>parcel.job.end.i),12);
    await page.selectOption('#speed','1');
    await page.click('#play');
    await page.click('[data-cam=rotate]');
    await page.waitForFunction(()=>camera.yaw===90);
    assert.equal(await page.evaluate(()=>parcel.job.end.i),12);
    await page.click('#packagePreview .solid');
    assert.deepEqual(await page.evaluate(()=>[idx,!!run,parcel?.e.i,parcel?.to]),[12,true,12,0]);
    await page.click('.machine[data-seat="3"] .caption');
    assert.deepEqual(await page.evaluate(()=>[seat,!!run]),[3,true]);
    await page.click('#play');
    await page.click('#cameraHome');
    await page.waitForFunction(()=>camera.yaw===0);

    await page.click('[data-cam=top]');
    await page.waitForFunction(()=>camera.tilt>.99);
    await page.keyboard.press('r');
    await page.waitForFunction(()=>camera.tilt===.48);
    await page.click('[data-cam=layout]');
    await page.click('[data-plan=short]');
    assert(await page.evaluate(()=>planCost({origins,bends})<planCost(originalPlan)));
    await page.click('[data-plan=original]');
    await page.click('[data-plan-close]');
    assert.equal(await page.evaluate(()=>new URLSearchParams(state()).get('l')),'original');
    await page.evaluate(()=>{restore('#e=18&t=10897&v=floor&r=1');render()});
    assert.equal(await page.evaluate(()=>planName),'split');
    assert.equal(await page.locator('#stageinfo, .plate-top > div > small').count(),0);
    await page.evaluate(()=>go(2,4));
    await page.click('#evidence > summary');
    assert.match(await page.innerText('#detail .stationWork'),/independent reference/);
    await page.click('#detail .archiveBody [data-job="3"]');
    assert.equal(await page.getAttribute('#packagePreview','data-pin'),'packet-2-4');
    assert.match(await page.innerText('#packagePreview'),/02:25:30/);
    assert.match(await page.innerText('#packagePreview'),/02:06:40/);
    assert.equal(await page.evaluate(()=>operation(parcel.job).observed),null);
    await page.evaluate(()=>seek(log[3].time));
    assert.match(await page.innerText('#packagePreview'),/full message is absent/);
    const checks=await page.evaluate(()=>{
      for(const c of cycles)for(const j of c.jobs){
        const a=operation(j);
        if(!a.guard||!a.rule||!a.recipients||!a.expected.split(' / ').includes(j.end.k))
          throw Error('Unsupported reply for '+j.name);
      }
      let previews=0;
      for(const e of log){
        go(e.i);
        if(!$('scene').textContent)throw Error('Missing title at '+e.i);
        if(all('#ports .port').length!==2*transfers.length)throw Error('Missing port at '+e.i);
        for(const [i,t] of transfers.entries()){
          cargoPanel(i);
          if(parcel.e!==t.e||$('packagePreview').hidden)throw Error('Missing package at '+e.i);
          if(t.node.getAttribute('transform').includes('NaN'))throw Error('Bad geometry at '+e.i);
          if(t.job&&t.e.k==='BUILD'&&t.e.h!==t.job.end.h)throw Error('Wrong verdict at '+e.i);
          previews++;
        }
        dismissParcel();
        if(e.i<log.length-1){storyStep(50);if(idx!==e.i+1)throw Error('Skipped event after '+e.i)}
      }
      return {events:log.length,ledgers:log.filter(e=>e.book).length,requests:cycles.flatMap(c=>c.jobs).length,previews};
    });
    assert.deepEqual(checks,{events:113,ledgers:28,requests:44,previews:291});
    await page.evaluate(()=>go(14));
    await page.click('#evidence > summary');
    assert.match(await page.innerText('.gate'),/28m 33s/);
    await page.click('.gate [data-go="16"]');
    assert.equal(await page.locator('.gain').count(),0);
    await page.evaluate(()=>go(21));
    await page.click('#evidence > summary');
    assert.match(await page.innerText('.output'),/52.45%/);
    await page.evaluate(()=>go(42));
    assert.equal(await page.locator('.receipt').count(),2);
    await page.evaluate(()=>go(98));
    assert.match(await page.innerText('.paperBody .reading'),/1,300.56/);
    await page.evaluate(()=>go(108));
    assert.match(await page.innerText('.paperBody .reading'),/443.38/);
    // Follow the repair without losing the tracked packet or the active station.
    await page.click('#showFailure');
    if(await page.locator('[data-layout="split"]').count())await page.click('[data-layout="split"]');
    assert.equal(await page.evaluate(()=>planName),'split');
    for(const [id,agent,to] of [[98,4,0],[100,1,1],[102,4,4],[108,4,0]]){
      if(id!==98)await page.click('#packagePreview .taskNav .solid');
      assert.deepEqual(await page.evaluate(()=>[idx,seat,parcel?.e.i,parcel?.to]),[id,agent,id,to]);
      assert(await page.isVisible('#packagePreview'));
    }
    await page.click('#closeParcel');
    await page.evaluate(()=>go(2,0));
    assert.equal(await page.locator('.paperBody .wip').count(),4);
    assert.deepEqual(await page.evaluate(()=>[taskPosts.size, all('#tracks .linePair').length]),[59,14]);
    if(/^https?:/.test(base)){
      await page.waitForFunction(()=>desk?.against());
      await page.click('#versions');
      if(await page.locator('[data-section=agents]').count()){
        await page.click('[data-section=agents]');
        assert.equal(await page.locator('#areaList [data-brief]').count(),6);
      }
      await page.click('#versions');
      await page.click('#quickCompare');
      await page.waitForSelector('#pair[open]');
      assert(await page.evaluate(()=>+$('pairTime').max===last));
      await page.evaluate(()=>{$('pairTime').value=8300;$('pairTime').oninput()});
      assert.deepEqual(await page.evaluate(()=>[clock,document.querySelector('iframe.front').contentWindow.snapshot().clock]),[8300,8300]);
      await page.keyboard.down('b');
      assert.equal(await page.getAttribute('#pairHold','aria-pressed'),'true');
      await page.keyboard.up('b');
      await page.click('#pairClose');
    }
    for(const width of [320,390,820,1280,1440]){
      await page.setViewportSize({width,height:800});
      assert.equal(await page.evaluate(()=>document.body.scrollWidth),width);
    }
    assert.deepEqual(errors,[]);
    console.log(checks);
  } finally { await browser.close() }
}
test().catch(error=>{console.error(error);process.exitCode=1});
