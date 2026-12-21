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
    page.setDefaultTimeout(6000);
    await page.goto(base+'#e=9&t=8300&c=9.3');
    await page.waitForSelector('#packagePreview:not([hidden])');
    assert.equal(await page.evaluate(()=>parcel.job.end.i),12);
    await page.selectOption('#speed','1');
    await page.click('#play');
    await page.click('[data-cam=right]');
    await page.waitForFunction(()=>camera.yaw===10);
    assert.equal(await page.evaluate(()=>parcel.job.end.i),12);
    await page.click('#packagePreview .solid');
    assert.deepEqual(await page.evaluate(()=>[idx,!!run,parcel]),[12,true,null]);
    await page.click('.machine[data-seat="3"] .caption');
    assert.deepEqual(await page.evaluate(()=>[seat,!!run]),[3,true]);
    await page.click('#play');
    await page.click('#cameraHome');
    await page.waitForFunction(()=>camera.yaw===0);

    const checks=await page.evaluate(()=>{
      let previews=0;
      for(const e of log){
        go(e.i);
        if(!$('scene').textContent)throw Error('Missing title at '+e.i);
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
    assert.match(await page.innerText('.gate'),/28m 33s/);
    await page.click('.gate [data-go="16"]');
    assert.equal(await page.locator('.gain').count(),0);
    await page.evaluate(()=>go(21));
    assert.match(await page.innerText('.output'),/52.45%/);
    await page.evaluate(()=>go(42));
    assert.equal(await page.locator('.receipt').count(),2);
    await page.evaluate(()=>go(98));
    assert.match(await page.innerText('.reading'),/1,300.56/);
    await page.evaluate(()=>go(108));
    assert.match(await page.innerText('.reading'),/443.38/);
    for(const width of [320,390,820,1280,1440]){
      await page.setViewportSize({width,height:800});
      assert.equal(await page.evaluate(()=>document.body.scrollWidth),width);
    }
    assert.deepEqual(errors,[]);
    console.log(checks);
  } finally { await browser.close() }
}
test().catch(error=>{console.error(error);process.exitCode=1});
