const assert=require('node:assert/strict');
const {chromium}=require('playwright');
(async()=>{const browser=await chromium.launch({headless:true});try{
 const base=process.env.TEST_BASE_URL,page=await browser.newPage({viewport:{width:1280,height:900}}),errors=[],external=[];
 await page.route('**/*',route=>{if(route.request().url().startsWith(base))return route.continue();external.push(route.request().url());return route.abort();});
 page.on('pageerror',error=>errors.push(error.message));await page.goto(base+'/dashboard');
 await page.waitForFunction(()=>document.querySelector('#fundamental-ticker').options.length>0);
 await page.locator('#filing-workspace > summary').click();
 await page.locator('#filing-key').fill(process.env.TEST_RESEARCH_KEY||'');await page.locator('#filing-load').click();
 await page.waitForFunction(()=>document.querySelector('#filing-catalog').textContent.includes('SYNTHETIC'));
 assert.equal(await page.locator('#filing-catalog article').count(),3);
 await page.locator('#filing-catalog button').first().click();await page.waitForSelector('#filing-results blockquote');
 await page.getByRole('navigation',{name:'Available filing sections'}).getByRole('button',{name:'Risk Factors',exact:true}).click();
 await page.waitForFunction(()=>[...document.querySelectorAll('#filing-results article h3')].every(node=>node.textContent.includes('Risk Factors')));
 assert.match(await page.locator('#filing-results').innerText(),/filing:[0-9a-f]{64}/);
 for(const strategy of ['keyword','semantic','hybrid']){await page.locator('#filing-strategy').selectOption(strategy);await page.locator('#filing-query').fill('supplier risk');await page.locator('#filing-search').click();await page.waitForFunction(()=>!document.querySelector('#filing-search').disabled);assert.ok(await page.locator('#filing-results blockquote').count()>0);}
 await page.locator('#filing-results button').first().click();await page.waitForSelector('#filing-results details[open]');
 assert.match(await page.locator('#filing-results details').first().innerText(),/source_hash/);
 await page.locator('#filing-compare').click();await page.waitForFunction(()=>document.querySelector('#filing-comparison').textContent.includes('text_differs'));
 assert.match(await page.locator('#filing-comparison').innerText(),/text_identical/);
 await page.locator('#filing-cutoff').fill('2025-06-01T00:00');await page.locator('#filing-load').click();await page.waitForFunction(()=>document.querySelectorAll('#filing-catalog article').length===1);
 await page.locator('#filing-section').selectOption('1a');await page.locator('#filing-search').click();await page.waitForFunction(()=>!document.querySelector('#filing-search').disabled);
 assert.ok(await page.locator('#filing-results blockquote').count()>0);
 await page.locator('#filing-to-research').click();assert.match(await page.locator('#research-question').inputValue(),/DEMO.*supplier/);
 await page.locator('#research-submit').click();await page.waitForFunction(()=>!document.querySelector('#research-submit').disabled&&document.querySelector('#research-stats').textContent.includes('tool calls'));
 assert.match(await page.locator('#research-report').innerText(),/attributed filing excerpt/);
 assert.match(await page.locator('#research-stats').innerText(),/0 model attempt reservations.*0 news requests/);
 const before=await page.locator('#val-cashflow').inputValue();await page.locator('#filing-to-valuation').click();assert.equal(await page.locator('#val-cashflow').inputValue(),before);
 assert.match(await page.locator('#research-question').inputValue(),/explicit valuation assumptions/);
 await page.locator('#valuation-workspace > summary').click();await page.locator('#val-demo').click();await page.locator('#val-research').click();
 assert.match(await page.locator('#research-question').inputValue(),/DCF.*filing disclosures/);
 assert.equal(await page.locator('#val-cashflow').inputValue(),'100');
 await page.setViewportSize({width:390,height:844});const overflow=await page.evaluate(()=>({width:document.documentElement.scrollWidth,viewport:window.innerWidth,
  elements:[...document.querySelectorAll('body *')].filter(e=>e.getBoundingClientRect().right>window.innerWidth+2).slice(0,12).map(e=>({id:e.id,parent:e.parentElement?.id,tag:e.tagName,width:e.getBoundingClientRect().width}))}));
 assert.ok(overflow.width<=overflow.viewport+2,JSON.stringify(overflow));
 await page.locator('#filing-query').focus();await page.keyboard.press('Tab');assert.equal(await page.evaluate(()=>document.activeElement.id),'filing-strategy');
 assert.deepEqual(errors,[]);assert.deepEqual(external,[]);
 console.log('Financial filings: explorer, sections, keyword/semantic/hybrid fixtures, exact sources, historical/amendment comparison, agent research, valuation transfer, mobile and keyboard passed');
}finally{await browser.close();}})().catch(error=>{console.error(error);process.exitCode=1;});
