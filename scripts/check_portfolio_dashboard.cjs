const {visit,expand,privateKey,chooseCompanies}=require('./terminal_browser.cjs');
const assert=require('node:assert/strict');const {chromium}=require('playwright');
(async()=>{const browser=await chromium.launch({headless:true});try{
 const page=await browser.newPage({viewport:{width:1280,height:900}}),errors=[],external=[];
 page.on('pageerror',e=>errors.push(e.message));page.on('request',r=>{if(!r.url().startsWith(process.env.TEST_BASE_URL))external.push(r.url());});
 await page.goto(process.env.TEST_BASE_URL+'/dashboard');await visit(page,'portfolio');await page.waitForSelector('#portfolio-demo');
 assert.equal((await page.request.get(process.env.TEST_BASE_URL+'/portfolios')).status(),403);
 await page.locator('#portfolio-demo').click();await page.waitForFunction(()=>document.querySelector('#portfolio-status').textContent.includes('FICTIONAL READ-ONLY DEMO'));
 assert.match(await page.locator('#portfolio-holdings').innerText(),/DEMO/);assert.equal(await page.locator('#portfolio-value svg').count(),1);
 assert.match(await page.locator('#portfolio-risk').innerText(),/DEMO_BENCH/);
 await page.locator('#portfolio-research').click();
 await page.waitForFunction(()=>document.querySelector('#research-report').textContent.includes('portfolio_total_value'));
 await page.waitForFunction(()=>document.querySelector('#research-evidence').textContent.includes('fictional-demo-owner'));
 if(process.env.DEPLOYMENT_MODE!=='public_demo'){
  await privateKey(page,'portfolio-key',process.env.TEST_PORTFOLIO_KEY);await visit(page,'portfolio');await page.locator('#portfolio-unlock').click();
  await page.waitForFunction(()=>document.querySelector('#portfolio-status').textContent.includes('unlocked'));
  await page.locator('#portfolio-name').fill('Browser private account');await page.selectOption('#portfolio-flow','start_of_day');await page.locator('#portfolio-create button').click();
  await page.waitForFunction(()=>document.querySelector('#portfolio-status').textContent.includes('Browser private account:'));
  await page.getByText('Append an immutable transaction',{exact:true}).click();
  await page.locator('#portfolio-timestamp').fill('2026-04-01T00:00');await page.locator('#portfolio-amount').fill('1000');await page.locator('#portfolio-preview').click();
  await page.waitForFunction(()=>!document.querySelector('#portfolio-record').disabled);
  assert.match(await page.locator('#portfolio-preview-result').innerText(),/1000/);
  await page.locator('#portfolio-record').click();await page.waitForFunction(()=>document.querySelector('#portfolio-overview').textContent.includes('$1,000'));
  await page.selectOption('#portfolio-kind','buy');await page.locator('#portfolio-timestamp').fill('2026-04-02T14:00');await page.locator('#portfolio-ticker').fill('AAPL');await page.locator('#portfolio-quantity').fill('1');await page.locator('#portfolio-price').fill('100');await page.locator('#portfolio-amount').fill('0');await page.locator('#portfolio-fees').fill('1');
  await page.locator('#portfolio-preview').click();await page.waitForFunction(()=>!document.querySelector('#portfolio-record').disabled);await page.locator('#portfolio-record').click();
  await page.waitForFunction(()=>document.querySelector('#portfolio-holdings').textContent.includes('AAPL'));
  await page.locator('#portfolio-cutoff').fill('2026-04-24T23:00');await page.locator('#portfolio-load').click();
  await page.waitForFunction(()=>document.querySelector('#portfolio-status').textContent.includes('2026-04-24T23:00'));
  await page.locator('#portfolio-research').click();await page.waitForFunction(()=>document.querySelector('#research-evidence').textContent.includes('local-owner'));
  assert.match(await page.locator('#research-report').innerText(),/portfolio/i);
  await visit(page,'portfolio');await page.locator('#portfolio-lock').click();assert.equal(await page.locator('#portfolio-key').inputValue(),'');assert.equal(await page.locator('#research-evidence').innerText(),'');
  assert.equal(await page.evaluate(()=>localStorage.getItem('portfolio-key')),null);
 } else {
  const response=await page.request.post(process.env.TEST_BASE_URL+'/portfolios',{headers:{'X-Portfolio-Key':process.env.TEST_PORTFOLIO_KEY},data:{name:'Must not persist'}});assert.equal(response.status(),403);
 }
 await page.setViewportSize({width:390,height:844});await page.locator('#portfolio-workspace').scrollIntoViewIfNeeded();
 assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),JSON.stringify(await page.evaluate(()=>[...document.querySelectorAll('[id],.metric')].filter(e=>e.getBoundingClientRect().right>innerWidth+1).map(e=>({id:e.id,class:e.className,width:e.getBoundingClientRect().width})))));assert.deepEqual(errors,[]);assert.deepEqual(external,[]);
 console.log('Portfolio browser passed: fictional isolation, holdings/value/risk, real Quantitative SSE, private preview/append/clear or public write rejection, mobile, zero external requests.');
}finally{await browser.close();}})().catch(e=>{console.error(e);process.exitCode=1;});
