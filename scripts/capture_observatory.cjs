/* Capture the same offline workspaces at three viewport sizes. */
const { chromium } = require('playwright');
const { mkdirSync } = require('node:fs');
const assert = require('node:assert/strict');

const views = {
  overview: 'main', technical: '#technical-heading', fundamental: '#fundamental-heading',
  valuation: '#valuation-workspace', filings: '#filing-workspace', news: '#sentiment-workspace',
  screener: '#screening-workspace', research: '#research-heading', portfolio: '#portfolio-workspace',
  compare: '#compare-companies', risk: '#quant-heading'
};

(async () => {
  const phase = process.argv[2] || 'after';
  const url = process.env.TEST_BASE_URL || 'http://127.0.0.1:18002';
  const dir = 'docs/ux-review/' + phase;
  mkdirSync(dir, { recursive: true });
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage();
    page.on('pageerror',e=>console.error(e.message));
    assert.equal((await (await page.request.get(url + '/health')).json()).public_dataset, 'fictional-public-v1');
    await page.goto(url + '/dashboard');
    await page.waitForFunction(() => document.querySelector('#technical-price svg'));
    for (const [name, width, height] of [['desktop',1440,900], ['laptop',1024,768], ['mobile',390,844]]) {
      await page.setViewportSize({width,height});
      for (const [route,selector] of Object.entries(views)) {
        if (phase === 'before') {
          await page.locator(selector).evaluate(e => {
            for (let n=e;n;n=n.parentElement) if(n.tagName==='DETAILS') n.open=true;
            e.scrollIntoView({block:'start'});
          });
        } else {
          await page.evaluate(route => location.hash=route, route);
          await page.waitForFunction(route=>document.body.dataset.route===route,route);
          await page.evaluate(()=>scrollTo(0,0));
          assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1), name+' '+route);
        }
        await page.screenshot({path:dir+'/'+name+'-'+route+'.png', animations:'disabled'});
      }
    }
  } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1;});
