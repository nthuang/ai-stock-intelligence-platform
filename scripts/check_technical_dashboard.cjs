const {visit,expand,privateKey,chooseCompanies}=require('./terminal_browser.cjs');
/* Optional browser verification: NODE_PATH must resolve a Playwright installation. */
const assert = require('node:assert/strict');
const {chromium} = require('playwright');
(async () => {
  const browser = await chromium.launch({headless: true});
  try {
    const page = await browser.newPage({viewport: {width: 1280, height: 900}});
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.goto((process.env.TEST_BASE_URL || 'http://127.0.0.1:18039') + '/dashboard');await visit(page,'technical');
    await page.waitForSelector('#technical-price svg rect', {timeout: 30000});
    assert.match(await page.locator('#technical-status').innerText(), /AAPL: ok/);
    for (const panel of ['volume', 'rsi', 'macd']) {
      assert.equal(await page.locator('#technical-' + panel + ' svg').count(), 1);
    }
    const count = await page.locator('#technical-price svg rect').count();
    assert.ok(count >= 100);
    if (process.env.TEST_DESKTOP_SCREENSHOT) {
      await page.evaluate(() => scrollTo(0, 0));
      await page.screenshot({path: process.env.TEST_DESKTOP_SCREENSHOT});
    }
    await page.getByText('Chart overlays and annotations',{exact:true}).click();await expand(page,'#tech-settings');
    await page.locator('#technical-overlays input[value="bb_upper"]').check();
    await page.locator('#technical-start').fill('2026-04-01');
    await page.locator('#technical-form button').click();
    await page.waitForFunction(() => document.querySelectorAll('#technical-price svg rect').length < 30);
    await page.locator('#technical-price svg rect').first().focus();
    assert.ok(await page.locator('#technical-price svg rect').first().getAttribute('aria-label'));
    await page.locator('#technical-cutoff').fill('2026-04-10T12:00');
    await page.locator('#technical-form button').click();
    await page.waitForFunction(() => document.querySelector('#technical-status').textContent.includes('Latest 2026-04-09'));
    await page.setViewportSize({width: 390, height: 844});
    await page.locator('#technical-heading').scrollIntoViewIfNeeded();
    assert.ok(await page.locator('#technical-price svg').isVisible());
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), true);
    assert.deepEqual(errors, []);
    if (process.env.TEST_SCREENSHOT) await page.locator('section[aria-labelledby="technical-heading"]').screenshot({path: process.env.TEST_SCREENSHOT});
    console.log('Technical browser checks passed: charts, overlays, range, cutoff, keyboard labels, mobile layout, no JS errors');
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
