/* Optional Playwright regression harness; uses the isolated synthetic demo. */
const assert = require('node:assert/strict');
const {chromium} = require('playwright');
(async () => {
 const browser=await chromium.launch({headless:true});
 try {
  const page=await browser.newPage({viewport:{width:1280,height:900}}),errors=[];
  page.on('pageerror',error=>errors.push(error.message));
  await page.goto((process.env.TEST_BASE_URL||'http://127.0.0.1:18049')+'/dashboard');
  await page.waitForSelector('#fundamental-income svg');
  assert.match(await page.locator('#fundamental-identity').innerText(),/SYNTHETIC/);
  assert.equal(await page.locator('#fundamental-cards .metric').count(),6);
  for(const key of ['income','fcf','margin','health'])assert.equal(await page.locator('#fundamental-'+key+' svg').count(),1);
  await page.locator('#fundamental-period').selectOption('quarterly');
  await page.locator('#fundamental-form button').click();
  await page.waitForFunction(()=>document.querySelector('#fundamental-status').textContent.includes('Period 2025-10-01'));
  await page.locator('#fundamental-statement').selectOption('cash');
  assert.match(await page.locator('#fundamental-statements').innerText(),/Operating Cash Flow/);
  await page.locator('#fundamental-statement').selectOption('balance');
  assert.match(await page.locator('#fundamental-statements').innerText(),/Current Debt/);
  await page.locator('#fundamental-learn summary').focus();
  await page.keyboard.press('Enter');
  assert.ok(await page.locator('#fundamental-learn').getAttribute('open')!==null);
  await page.locator('#fundamental-cutoff').fill('2025-05-01T12:00');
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
  await page.setViewportSize({width:390,height:844});
  await page.locator('#fundamental-heading').scrollIntoViewIfNeeded();
  assert.ok(await page.locator('#fundamental-income svg').isVisible());
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),true);
  assert.deepEqual(errors,[]);
  console.log('Fundamental browser checks passed: selection, periods, cutoff, cards/charts, statements, education, missing/error states, synthetic labeling, keyboard and mobile');
 } finally {await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
