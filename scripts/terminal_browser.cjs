/* Exercise visible navigation and disclosure controls. */
async function visit(page,route) {
  await page.waitForFunction(()=>document.body.dataset.route && (document.querySelector('#company-list option') || document.querySelector('#overview-company')?.textContent==='No stored companies'));
  if(['overview','technical','fundamental','news','settings'].includes(route)){
    await page.locator('#navigation a[href="#'+route+'"]').click();
  }else{
    await page.locator('#navigation a[href="#settings"]').click();
    await expand(page,'#advanced-tools');
    await page.locator('#advanced-tools a[href="#'+route+'"]').click();
  }
  if(route==='news')await expand(page,'#tone-details');
  await page.locator('#view-'+route).waitFor({state:'visible'});
}
async function expand(page,selector){
  const details=page.locator(selector);
  if(await details.getAttribute('open')===null)await details.locator(':scope > summary').click();
}
async function privateKey(page,id,value){
  await visit(page,'settings');await expand(page,'#private-access');await page.locator('#'+id).fill(value);
}
async function chooseCompanies(page,id,tickers){
  const picker=page.locator('label').filter({has:page.locator('#'+id)}).locator('+ .picker');
  const details=picker.locator('details');if(await details.getAttribute('open')===null)await details.locator('summary').click();
  for(const label of await picker.locator('.choices label').all()){
    const ticker=(await label.innerText()).split(' · ')[0];await label.locator('input').setChecked(tickers.includes(ticker));
  }
  await details.locator('summary').click();
}
module.exports={visit,expand,privateKey,chooseCompanies};

// Never log request bodies, headers, query strings or assertion values.
// Traces contain headers, so only record the keyless fictional CI container.
const fs=require('node:fs'), path=require('node:path');
async function runBrowser(test){
  const file=process.argv[1], name=path.basename(file,'.cjs');
  const dir=process.env.BROWSER_ARTIFACTS;
  const trace=dir && name==='check_public_dashboard' &&
    process.env.TEST_BASE_URL==='http://localhost:18002' && !process.env.TEST_RESEARCH_KEY && !process.env.TEST_PORTFOLIO_KEY;
  const requests=[], errors=[];
  let browser,page;
  try {
    browser=await require('playwright').chromium.launch({headless:true,executablePath:process.env.TEST_CHROMIUM_PATH});
    const viewport=name==='check_research_resume'?{width:390,height:844}:{width:1280,height:900};
    page=await browser.newPage({viewport});
    if(trace)await page.context().tracing.start({screenshots:true,snapshots:true});
    page.on('response',r=>{
      const endpoint=new URL(r.url()).pathname.split('/')[1];
      const safe=/^(technical|fundamentals|screening|research|filings|valuation|analytics|tickers|sentiment|portfolios|stocks|health|dashboard|assets|modules)$/;
      requests.push([r.request().method(),safe.test(endpoint)?endpoint:'other',r.status()]);
    });
    function record(message){
      errors.push(message.match(/\b(?:TypeError|SyntaxError|ReferenceError|RangeError|NetworkError|Failed to load resource|Error)\b/)?.[0]||'Console error');
    }
    page.on('pageerror',e=>record(e.message));
    page.on('console',m=>{if(m.type()==='error')record(m.text());});
    await test(page);
    if(trace)await page.context().tracing.stop();
  } catch(error) {
    const frame=error.stack?.split('\n').find(line=>line.includes(file+':'));
    const line=Number(frame?.split(file+':')[1]?.split(':')[0]);
    const source=line?fs.readFileSync(file,'utf8').split('\n')[line-1]?.trim():'';
    const route=await page?.evaluate(()=>document.body.dataset.route).catch(()=>null);
    const info={name,line,source,route,error:error.name,errors:errors.slice(-10),requests:requests.slice(-25)};
    console.error(JSON.stringify(info,null,2));
    process.exitCode=1;
    if(dir && page){
      fs.mkdirSync(dir,{recursive:true});
      const base=path.join(dir,name);
      fs.writeFileSync(base+'.json',JSON.stringify(info,null,2));
      const sensitive='input,textarea,#view-portfolio,#research-diagnostics,#private-access';
      const mask=page.locator(name==='check_portfolio_dashboard'
        ?sensitive+',#view-research,#view-screener,#company-list'
        :sensitive);
      await page.screenshot({path:base+'.png',mask:[mask]}).catch(()=>{});
      if(trace)await page.context().tracing.stop({path:base+'.zip'}).catch(()=>{});
    }
  } finally { await browser?.close(); }
}
module.exports.runBrowser=runBrowser;
