/* Capture the same offline workspaces at three viewport sizes. */
const { chromium } = require('playwright');
const {visit,chooseCompanies}=require('./terminal_browser.cjs');
const { mkdirSync,readFileSync } = require('node:fs');
const assert = require('node:assert/strict');

const views = {
  overview: 'main', technical: '#technical-heading', fundamental: '#fundamental-heading',
  valuation: '#valuation-workspace', filings: '#filing-workspace', news: '#sentiment-workspace',
  screener: '#screening-workspace', research: '#research-heading', portfolio: '#portfolio-workspace',
  compare: '#compare-companies', risk: '#quant-heading', settings:'#view-settings'
};

(async () => {
  const phase = process.argv[2] || 'verified';
  const url = process.env.TEST_BASE_URL || 'http://127.0.0.1:18002';
  const dir = 'docs/ux-review/' + phase;
  mkdirSync(dir, { recursive: true });
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage();
    const errors=[];
    page.on('pageerror',e=>errors.push(e.name));
    page.on('response',r=>{if(r.status()>=400)errors.push(r.status());});
    await page.route('**/*',route=>{
      if(new URL(route.request().url()).origin===new URL(url).origin)return route.continue();
      errors.push('external');return route.abort();
    });
    assert.equal((await (await page.request.get(url + '/health')).json()).public_dataset, 'fictional-public-v1');
    await page.goto(url + '/dashboard');
    await page.waitForFunction(() => document.querySelector('#technical-price svg'));
    const results={valuation:'#val-result table',filings:'#filing-results blockquote',screener:'#screen-results table',research:'#research-report .citation',compare:'#compare-result table',portfolio:'#portfolio-holdings table'};
    if(phase!=='before'){
      await visit(page,'valuation');await page.click('#val-demo');await page.click('#val-form button');
      await page.waitForSelector('#val-result table');
      await visit(page,'filings');await page.waitForSelector('#filing-catalog article');
      await page.fill('#filing-query','supplier risk');await page.click('#filing-search');
      await page.waitForSelector('#filing-results blockquote');
      await visit(page,'screener');await page.selectOption('.condition-op','gte');
      await page.fill('.condition-value','0');await page.click('#screen-submit');await page.waitForSelector('#screen-results button');
      await visit(page,'compare');await chooseCompanies(page,'compare-companies',['DEMO','DEMOL']);await page.click('#compare-run');
      await page.waitForSelector('#compare-result table');
      await visit(page,'portfolio');await page.waitForSelector('#portfolio-holdings table');
      await visit(page,'research');await page.getByText('How has profitability changed?',{exact:true}).click();
      await page.click('#research-submit');await page.waitForSelector('#research-report .citation');
      await page.waitForFunction(()=>document.querySelector('#research-stats').textContent.includes('0 news requests'));
      await page.waitForSelector('#sentiment-articles article',{state:'attached'});
      await page.waitForSelector('#fundamental-income svg',{state:'attached'});
      await page.waitForSelector('#relative-chart svg',{state:'attached'});
      await page.locator('#research-advanced summary').focus();await page.keyboard.press('Enter');
      assert.ok(await page.locator('#research-advanced').evaluate(d=>d.open));
      await page.keyboard.press('Enter');
      assert.equal(await page.locator('#research-advanced summary').evaluate(n=>getComputedStyle(n).outlineStyle),'solid');
      console.log(await page.locator('#research-report').innerText());
    }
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
          await page.evaluate(()=>{document.activeElement.blur();scrollTo(0,0);});
          if(route==='portfolio'){
            assert.ok(await page.locator('#portfolio-overview .metric strong').evaluateAll(values=>
              values.length>0&&values.every(n=>n.offsetHeight<=Math.ceil(parseFloat(getComputedStyle(n).lineHeight))+1)
            ),name+' wrapped account amount');
          }
          if(route==='technical'){
            const chart=page.locator('#technical-price svg');
            assert.ok(await chart.isVisible());
            const rect=await chart.boundingBox();
            assert.ok(rect.y+rect.height<=height,name+' chart below fold');
          }
          const overlaps=await page.evaluate(()=>{
            const nodes=[...document.querySelectorAll('button,input,select,textarea,summary,#navigation a,#research-tabs a')]
              .filter(n=>n.checkVisibility({visibilityProperty:true}))
              .map(n=>({name:n.id||n.innerText.slice(0,32),rect:n.getBoundingClientRect()}));
            const pairs=[];
            nodes.forEach(({name,rect:a},i)=>nodes.slice(i+1).forEach(({name:other,rect:b})=>{
              if(Math.min(a.right,b.right)-Math.max(a.left,b.left)>2&&Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)>2)pairs.push([name,other]);
            }));
            return pairs;
          });
          assert.deepEqual(overlaps,[],name+' overlapping controls on '+route+' '+JSON.stringify(overlaps.slice(0,3)));
          if(results[route]){
            await page.locator(results[route]).first().evaluate(n=>n.scrollIntoView({block:'center'}));
            await page.screenshot({path:dir+'/'+name+'-'+route+'-result.png',animations:'disabled'});
            await page.evaluate(()=>scrollTo(0,0));
          }
          assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1), name+' '+route);
        }
        await page.screenshot({path:dir+'/'+name+'-'+route+'.png', animations:'disabled'});
      }
      if(phase!=='before'){
        const review=await browser.newPage({viewport:{width:1200,height:900}});
        const cards=Object.keys(views).flatMap(r=>results[r]?[r,r+'-result']:[r]);
        const tags=cards.map(r=>'<div>'+r+'<img style="display:block;width:100%" src="data:image/png;base64,'+readFileSync(dir+'/'+name+'-'+r+'.png').toString('base64')+'"></div>');
        await review.setContent('<body style="background:#273430;color:white;display:grid;gap:6px;grid-template-columns:repeat('+(width<500?6:3)+',1fr)">'+tags.join(''));
        await review.screenshot({path:dir+'/'+name+'.jpg',fullPage:true,quality:90});await review.close();
      }
    }
    assert.deepEqual(errors,[]);
  } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1;});
