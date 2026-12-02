/* Offline research UI: real deterministic execution, no invented LLM steps. */
const assert=require('node:assert/strict');
const {chromium}=require('playwright');
(async()=>{
 const browser=await chromium.launch({headless:true});
 try{
  const page=await browser.newPage({viewport:{width:1280,height:900}}),errors=[];
  page.on('pageerror',error=>errors.push(error.message));
  await page.goto((process.env.TEST_BASE_URL||'http://127.0.0.1:18049')+'/dashboard');
  await page.waitForSelector('#research-companies option[value="DEMO"]');
  assert.match(await page.locator('#research-mode-note').innerText(),/Offline demonstration/);
  await page.locator('#research-question').fill('Analyze DEMO profitability and technical momentum');
  await page.locator('#research-companies').selectOption(['DEMO']);
  await page.locator('#research-period').selectOption('annual');
  await page.locator('#research-submit').click();
  await page.waitForFunction(()=>!document.querySelector('#research-submit').disabled && document.querySelector('#research-stats').textContent.includes('tool calls'));
  assert.match(await page.locator('#research-stats').innerText(),/0 model attempt reservations.*0 news requests/);
  assert.match(await page.locator('#research-report').innerText(),/fundamental/);
  assert.ok(await page.locator('#research-evidence details').count()>0);
  assert.match(await page.locator('#research-status').innerText(),/partial/);
  await page.getByText('Actual execution events',{exact:true}).click();
  assert.match(await page.locator('#research-events').innerText(),/node_started.*technical_evidence/s);
  assert.match(await page.locator('#research-execution').innerText(),/Execution .*cache/);
  assert.match(await page.locator('#research-progress').innerText(),/fundamental: Completed/);
  assert.equal(await page.locator('#research-resume').isVisible(),false);
  await page.locator('#research-example').click();
  assert.equal(await page.locator('#research-cutoff').inputValue(),'2026-04-24T23:00');
  await page.locator('#research-submit').click();
  await page.waitForFunction(()=>!document.querySelector('#research-submit').disabled && document.querySelector('#research-stats').textContent.includes('tool calls'));
  assert.match(await page.locator('#research-report').innerText(),/risk/);
  assert.match(await page.locator('#research-stats').innerText(),/0 model attempt reservations.*0 news requests/);
  await page.route('**/research/stream',route=>route.fulfill({status:503,contentType:'application/json',body:'{"detail":"Test research unavailable"}'}));
  await page.locator('#research-submit').click();
  await page.waitForFunction(()=>document.querySelector('#research-status').textContent==='Test research unavailable');
  assert.equal(await page.locator('#research-report').innerText(),'');
  assert.deepEqual(errors,[]);
  console.log('Research dashboard: offline labels, actual metrics, evidence, partial results and failure state passed');
 }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
