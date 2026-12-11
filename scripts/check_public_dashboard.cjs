const {visit,expand,privateKey,chooseCompanies}=require('./terminal_browser.cjs');
/* Actual fictional public-data acceptance: eight workspaces, no external traffic. */
const assert=require('node:assert/strict');const {chromium}=require('playwright');
(async()=>{const browser=await chromium.launch({headless:true});try{
 const page=await browser.newPage({viewport:{width:1280,height:900}}),errors=[],external=[];
 page.on('pageerror',e=>errors.push(e.message));page.on('request',r=>{if(!r.url().startsWith(process.env.TEST_BASE_URL))external.push(r.url());});
 await page.goto(process.env.TEST_BASE_URL+'/dashboard');await visit(page,'overview');
 await page.waitForFunction(()=>document.querySelector('#technical-status').textContent.includes('DEMO: ok'));
 await page.waitForFunction(()=>document.querySelector('#research-companies').options.length>=3);
 const text=await page.locator('body').innerText();assert.doesNotMatch(text,/\b(AAPL|MSFT|NVDA|AMZN|TSLA|SPY|QQQ)\b/);
 assert.doesNotMatch(await page.locator('#portfolio-targets').inputValue(),/AAPL|MSFT|NVDA/);
 const get=async path=>{const r=await page.request.get(process.env.TEST_BASE_URL+path);assert.equal(r.status(),200,path);return r.json();};
 assert.deepEqual((await get('/tickers')).tickers,['DEMO','DEMOL','EDUCO']);
 const stocks=await get('/stocks?limit=1000');assert.ok(stocks.length>100);assert.ok(stocks.every(s=>['DEMO','DEMOL','EDUCO'].includes(s.Ticker)));
 const benchmark=await get('/benchmarks');assert.deepEqual(benchmark.benchmarks.map(b=>b.ticker),['DEMO_BENCH','EDU_BENCH']);
 assert.equal((await get('/analytics')).benchmark,'DEMO_BENCH');
 const financial=await get('/fundamentals/DEMOL?period=annual');assert.equal(financial.synthetic,true);assert.equal(financial.metrics.net_margin.value,20);
 const screen=await page.request.post(process.env.TEST_BASE_URL+'/screening/search',{data:{columns:['technical.rsi_14'],universe:'watchlist'}});assert.equal(screen.status(),200);
 await page.waitForTimeout(61000); // Preserve public 30/minute quota across workflow phases.
 assert.equal(await page.locator('#page-title').innerText(),'Overview');
 assert.match(await page.locator('#overview-price').innerText(),/^\$[\d,.]+$/);
 await page.locator('#company-search').fill('DEMOL');await page.locator('#company-search').press('Tab');
 await page.waitForFunction(()=>document.querySelector('#overview-symbol').textContent==='DEMOL');
 await visit(page,'technical');await page.waitForFunction(()=>document.querySelector('#technical-status').textContent.includes('DEMOL: ok'));
 await visit(page,'fundamental');await page.waitForFunction(()=>document.querySelector('#fundamental-status').textContent.includes('DEMOL: stale') && document.querySelector('#fundamental-cards').textContent.includes('20%'));
 await visit(page,'compare');await chooseCompanies(page,'compare-companies',['DEMO','DEMOL']);await page.locator('#compare-run').click();
 await page.waitForSelector('#compare-result table');assert.match(await page.locator('#compare-result').innerText(),/DEMOL/);
 await page.locator('#company-search').fill('DEMO');await page.locator('#company-search').press('Tab');
 await visit(page,'screener');await page.locator('#screen-submit').click();await page.waitForFunction(()=>document.querySelector('#screen-status').textContent.includes('matched /'));
 await visit(page,'valuation');await page.locator('#val-demo').click();
 await page.locator('#val-form button').first().click();await page.waitForFunction(()=>Math.abs(JSON.parse(document.querySelector('#val-result pre')?.textContent||'{}').values?.value_per_share-95)<1e-8);
 await visit(page,'filings');await page.locator('#filing-load').click();
 await page.waitForFunction(()=>document.querySelectorAll('#filing-catalog article').length===3);
 await visit(page,'news');await page.getByText('Advanced sentiment settings',{exact:true}).click();await page.locator('#sentiment-example').click();await page.locator('#sentiment-form button[type=submit]').click();
 await page.waitForFunction(()=>document.querySelector('#sentiment-articles').children.length===5);
 await visit(page,'portfolio');await page.locator('#portfolio-demo').click();await page.waitForFunction(()=>document.querySelector('#portfolio-holdings').textContent.includes('DEMO'));
 await visit(page,'research');await page.getByRole('button',{name:'How has profitability changed?'}).click();await page.locator('#research-form button[type=submit]').click();
 await page.waitForFunction(()=>document.querySelector('#research-report').textContent.includes('DEMO'),{timeout:30000});
 assert.equal(await page.locator('#research-advanced').getAttribute('open'),null);
 await page.locator('#research-report .citation').first().click();assert.ok(await page.locator('#research-evidence details[open]').count()>0);
 await expand(page,'#research-diagnostics');assert.match(await page.locator('#research-stats').innerText(),/0 model attempt reservations.*0 news requests/);
 await visit(page,'settings');assert.equal(await page.locator('#private-access').isVisible(),false);await visit(page,'overview');
 assert.equal((await page.request.post(process.env.TEST_BASE_URL+'/portfolios',{data:{name:'Forbidden'}})).status(),403);
 if(process.env.TEST_DESKTOP_SCREENSHOT){await page.evaluate(()=>scrollTo(0,0));await page.screenshot({path:process.env.TEST_DESKTOP_SCREENSHOT});}
 await page.setViewportSize({width:390,height:844});assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),JSON.stringify(await page.evaluate(()=>[...document.querySelectorAll('body *')].filter(e=>e.getBoundingClientRect().right>innerWidth+1&&getComputedStyle(e).display!=='none').slice(0,15).map(e=>({id:e.id,tag:e.tagName,width:e.getBoundingClientRect().width,text:e.textContent.slice(0,70)})))));
 if(process.env.TEST_SCREENSHOT)await visit(page,'technical');if(process.env.TEST_SCREENSHOT)await page.locator('section[aria-labelledby="technical-heading"]').screenshot({path:process.env.TEST_SCREENSHOT});
 assert.deepEqual(errors,[]);assert.deepEqual(external,[]);
 console.log('Fictional public dashboard passed: three synthetic companies, fictional benchmarks, technical/fundamental/screening/news/portfolio/research, mobile and no external requests.');
}finally{await browser.close();}})().catch(e=>{console.error(e);process.exitCode=1;});
