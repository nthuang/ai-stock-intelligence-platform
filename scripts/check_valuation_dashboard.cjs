const {visit,expand,privateKey,chooseCompanies}=require('./terminal_browser.cjs');
/* Offline demo only; real API calculations, no external browser requests. */
const assert=require('node:assert/strict');
const {runBrowser}=require('./terminal_browser.cjs');
runBrowser(async page=>{
 const errors=[];
 const base=process.env.TEST_BASE_URL||'http://127.0.0.1:18061';
 await page.route('**/*',route=>route.request().url().startsWith(base)?route.continue():route.abort());
 page.on('pageerror',e=>errors.push(e.message));await page.goto(base+'/dashboard');await visit(page,'valuation');
 await visit(page,'valuation');await page.locator('#val-demo').click();
 await page.locator('#val-form button').first().click();await page.waitForFunction(()=>Math.abs(JSON.parse(document.querySelector('#val-result pre')?.textContent||'{}').values?.value_per_share-95)<1e-8);
 await page.locator('#val-method').selectOption('fcfe');await page.locator('#val-form button').first().click();await page.waitForFunction(()=>Math.abs(JSON.parse(document.querySelector('#val-result pre')?.textContent||'{}').values?.value_per_share-100)<1e-8);
 await page.locator('#val-demo').click();
 await page.locator('summary').filter({hasText:'Scenarios, sensitivity, reverse DCF and relative valuation'}).click();
 await page.locator('#val-operation').selectOption('sensitivity');await page.locator('#calc-axis').selectOption('terminal_growth');await page.locator('#calc-growth-values').fill('0,0.1');await page.locator('#calc-rates').fill('0.1,0.2');await page.locator('#val-financial-run').click();await page.waitForSelector('#valuation-heatmap');
 assert.match(await page.locator('#valuation-heatmap').innerText(),/Base case/);assert.match(await page.locator('#valuation-heatmap').innerText(),/invalid/);
 await page.locator('#val-operation').selectOption('scenarios');await page.locator('#val-financial-run').click();await page.waitForFunction(()=>document.querySelector('#val-result').textContent.includes('Scenario (not probability)'));
 await page.locator('#val-operation').selectOption('reverse-dcf');await page.locator('#calc-lower').fill('-0.5');await page.locator('#calc-upper').fill('1');await page.locator('#val-financial-run').click();await page.waitForFunction(()=>document.querySelector('#val-result').textContent.includes('implied_growth'));
 await page.locator('#val-inputs').click();await page.waitForFunction(()=>document.querySelector('#val-candidates').textContent.includes('observation_ids'));
 assert.match(await page.locator('#val-evidence').textContent(),/Operating cash flow minus capex/);
 await page.locator('#val-period').evaluate(field=>{field.value='quarterly';field.dispatchEvent(new Event('input'));});
 assert.equal(await page.locator('#val-evidence').textContent(),'');
 assert.equal(await page.locator('#val-candidates').textContent(),'No observations loaded.');
 await page.locator('#val-research').click();assert.equal(await page.locator('#research-question').inputValue(),'Analyze DCF valuation under these explicit hypothetical assumptions');
 const submitted=page.waitForRequest(r=>r.url().endsWith('/research/stream')&&r.method()==='POST');
 await page.locator('#research-submit').click();const request=(await submitted).postDataJSON();assert.equal(request.valuation.method,'fcff');assert.equal(request.valuation.starting_cash_flow,100);assert.equal(request.cutoff,request.valuation.valuation_date);
 await page.waitForFunction(()=>!document.querySelector('#research-submit').disabled&&document.querySelector('#research-stats').textContent.includes('tool calls'));
 assert.match(await page.locator('#research-report').innerText(),/Hypothetical valuation/);await expand(page,'#research-diagnostics');assert.match(await page.locator('#research-stats').innerText(),/0 model attempt reservations.*0 news requests/);
 await visit(page,'valuation');
 for(const [op,fields,result] of [['multiples',{metric:'5',multiple:'20'},'value_per_share'],['dividend-discount',{dividend:'2','dividend-growth':'0','equity-rate':'0.1'},'value_per_share'],['margin-of-safety',{intrinsic:'100',margin:'0.2',market:'70'},'threshold']]){
  await page.locator('#val-operation').selectOption(op);for(const [name,value]of Object.entries(fields))await page.locator('#calc-'+name).fill(value);
  const response=page.waitForResponse(r=>r.url().endsWith('/valuation/'+op));await page.locator('#val-financial-run').click();assert.equal((await response).status(),200);
 }
 await visit(page,'compare');await chooseCompanies(page,'compare-companies',['DEMO','AAPL']);await page.locator('#compare-run').click();await page.getByText('Comparison charts — separate scales for each metric').click();await page.waitForSelector('#compare-result svg');assert.match(await page.locator('#compare-result').innerText(),/Unavailable/);
 await page.setViewportSize({width:390,height:844});await visit(page,'valuation');assert.ok(await page.locator('#valuation-workspace').isVisible());await page.locator('#val-demo').focus();await page.keyboard.press('Enter');assert.equal(await page.locator('#val-cashflow').inputValue(),'100');assert.deepEqual(errors,[]);
 console.log('Valuation/comparison browser checks passed');
});
