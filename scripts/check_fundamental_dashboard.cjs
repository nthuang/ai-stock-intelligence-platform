const {visit,expand,privateKey,chooseCompanies}=require('./terminal_browser.cjs');
/* Optional Playwright regression harness; uses the isolated synthetic demo. */
const assert = require('node:assert/strict');
const {runBrowser}=require('./terminal_browser.cjs');
runBrowser(async page=>{
 const errors=[];
  page.on('pageerror',error=>errors.push(error.message));
  await page.goto((process.env.TEST_BASE_URL||'http://127.0.0.1:18049')+'/dashboard');await visit(page,'fundamental');
  await page.locator('#fundamental-ticker').selectOption('DEMO');await page.locator('#fundamental-form button').click();await page.waitForSelector('#fundamental-income svg');
  assert.match(await page.locator('#fundamental-identity').innerText(),/SYNTHETIC/);
  assert.equal(await page.locator('#fundamental-cards .metric').count(),17);
  for(const key of ['income','fcf','margin','health'])assert.equal(await page.locator('#fundamental-'+key+' svg').count(),1);
  // Standalone quarterly cash flows surrounded by missing observations remain visible.
  await page.evaluate(()=>chart('fundamental-fcf',[{name:'FCF',values:[null,2,null,4],color:'blue'}],
    ['2024-03-31','2024-06-30','2024-09-30','2024-12-31']));
  assert.equal(await page.locator('#fundamental-fcf circle').count(),2);
  assert.doesNotMatch(await page.locator('#fundamental-fcf path').getAttribute('d'),/L/);
  await page.locator('#fundamental-period').selectOption('quarterly');
  await page.locator('#fundamental-form button').click();
  await page.waitForFunction(()=>document.querySelector('#fundamental-status').textContent.includes('Period 2025-10-01'));
  await page.getByText('Financial statement explorer',{exact:true}).click();
  await page.locator('#fundamental-statement').selectOption('cash');
  assert.match(await page.locator('#fundamental-statements').innerText(),/Operating cash flow/i);
  await page.locator('#fundamental-statement').selectOption('balance');
  assert.match(await page.locator('#fundamental-statements').innerText(),/Current debt/i);
  await page.locator('#fundamental-learn summary').focus();
  await page.keyboard.press('Enter');
  assert.ok(await page.locator('#fundamental-learn').getAttribute('open')!==null);
  await page.getByText('Historical research',{exact:true}).click();await page.locator('#fundamental-cutoff').fill('2025-05-01T12:00');
  await page.locator('#fundamental-form button').click();
  await page.waitForFunction(()=>document.querySelector('#fundamental-status').textContent.includes('to 2025-03-31'));
  assert.equal(await page.locator('#fundamental-sources a').count(),0); // never fake SEC links for synthetic data
  await page.locator('#fundamental-ticker').selectOption('AAPL');
  await page.locator('#fundamental-form button').click();
  await page.waitForFunction(()=>document.querySelector('#fundamental-status').textContent.includes('AAPL: unavailable'));
  assert.equal(await page.locator('#fundamental-income svg').count(),0);
  // Local mocked transport failure: no external provider or live company facts.
  await page.route('**/fundamentals/DEMO?**',route=>route.fulfill({status:503,contentType:'application/json',body:JSON.stringify({detail:'Test provider unavailable'})}));
  await page.locator('#fundamental-ticker').selectOption('DEMO');
  await page.locator('#fundamental-form button').click();
  await page.waitForFunction(()=>document.querySelector('#fundamental-status').textContent.includes('Test provider unavailable'));
  await page.unroute('**/fundamentals/DEMO?**');
  await page.locator('#fundamental-form button').click();
  await page.waitForSelector('#fundamental-income svg');
  // Verify safe filing-link rendering with an explicitly test-only intercepted payload.
  const linkFixture=await page.evaluate(()=>structuredClone(fundamentalData));
  linkFixture.company.name='TEST-ONLY source link fixture';
  linkFixture.sources=linkFixture.sources.slice(0,2);
  linkFixture.sources[0].synthetic=false;
  linkFixture.sources[0].source_url='https://www.sec.gov/Archives/edgar/data/1/000000000125000001/0000000001-25-000001-index.html';
  linkFixture.sources[1].synthetic=false;
  linkFixture.sources[1].source_url='javascript:alert(1)';
  await page.route('**/fundamentals/DEMO?**',route=>route.fulfill({status:200,contentType:'application/json',body:JSON.stringify(linkFixture)}));
  await page.locator('#fundamental-form button').click();
  await page.waitForFunction(()=>document.querySelector('#fundamental-identity').textContent.includes('TEST-ONLY'));
  assert.equal(await page.locator('#fundamental-sources a').count(),1);
  assert.equal(await page.locator('#fundamental-sources a').getAttribute('rel'),'noopener noreferrer');
  assert.ok((await page.locator('#fundamental-sources a').getAttribute('href')).startsWith('https://www.sec.gov/Archives/'));
  await page.unroute('**/fundamentals/DEMO?**');
  await page.setViewportSize({width:390,height:844});
  await page.locator('#fundamental-heading').scrollIntoViewIfNeeded();
  assert.ok(await page.locator('#fundamental-income svg').isVisible());
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),true);
  assert.deepEqual(errors,[]);
  console.log('Fundamental browser checks passed: selection, periods, cutoff, cards/charts, statements, education, missing/error states, synthetic labeling, keyboard and mobile');
 });
