/* Local read-only pilot only. All network destinations except loopback denied. */
const {visit,privateKey,expand,chooseCompanies}=require('./terminal_browser.cjs');
const assert=require('node:assert/strict');
const fs=require('node:fs');
(async()=>{
  const base='http://127.0.0.1:18094';
  const browser=await require('playwright').chromium.launch({headless:true});
  const p=await browser.newPage({viewport:{width:1440,height:1060}});
  let external=0,errors=0;
  await p.route('**/*',r=>{
    if(r.request().url().startsWith(base+'/'))return r.continue();
    external++;
    return r.abort();
  });
  p.on('pageerror',()=>errors++);
  const dir='docs/review-packets/everyday-private';
  fs.mkdirSync(dir,{recursive:true});
  const snap=async name=>p.screenshot({path:dir+'/'+name+'.png',fullPage:true});
  try{
    await p.goto(base+'/dashboard');
    await visit(p,'overview');
    await p.waitForFunction(()=>document.querySelector('#overview-quote').textContent.includes('Last-known'));
    assert.match(await p.innerText('#overview-quote'),/Stale quote/);
    await snap('overview');
    await visit(p,'fundamental');
    await p.waitForFunction(()=>document.querySelector('#fundamental-quote').textContent.includes('Last-known'));
    await snap('fundamentals');
    await visit(p,'risk');
    await p.waitForFunction(()=>document.querySelector('#quant-status').textContent.includes('independently unverified'));
    assert.match(await p.innerText('#quant-status'),/Diagnostic only/);
    await snap('risk');
    await p.setViewportSize({width:390,height:844});
    await visit(p,'overview');
    assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
    await snap('overview-mobile');
    await p.setViewportSize({width:1440,height:1060});
    await privateKey(p,'research-key',fs.readFileSync(process.env.ROOT+'/research-key.private','utf8').trim());
    await visit(p,'research');
    await p.fill('#research-question',"Analyze Microsoft's annual revenue growth and profitability. How have margins changed?");
    await chooseCompanies(p,'research-companies',['MSFT']);
    await expand(p,'#research-advanced');
    await p.selectOption('#research-period','annual');
    await p.fill('#research-cutoff','2026-12-19T16:24');
    await p.click('#research-advanced > summary');
    const done=p.waitForResponse(r=>r.url().endsWith('/research/stream'));
    await p.click('#research-submit');
    const events=(await (await done).text()).split('\n').filter(s=>s.startsWith('data: ')).map(s=>JSON.parse(s.slice(6)));
    const report=events.at(-1).report;
    assert(!report.usage.llm_calls&&!report.usage.news_calls);
    await p.waitForFunction(()=>!document.querySelector('#research-submit').disabled);
    const body=await p.locator('#research-report').innerText();
    assert(body.includes('36.15')&&body.includes('40.31'));
    await snap('research');
    assert(!errors&&!external);
    console.log('Stored overview, fiscal snapshot, risk sensitivity, mobile and two-period research SSE passed. Zero external requests.');
  }finally{await browser.close()}
})().catch(()=>{console.error('Stored dashboard verification failed');process.exitCode=1});
