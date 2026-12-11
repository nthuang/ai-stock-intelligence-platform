/* Exercise visible navigation and disclosure controls. */
async function visit(page,route) {
  await page.waitForFunction(()=>document.querySelector('#overview-symbol')?.textContent!=='Company' && document.querySelector('#company-list option'));
  const research=['technical','fundamental','valuation','filings','news','risk'];
  if(research.includes(route)){
    await page.locator('#navigation a[href="#technical"]').click();
    await page.locator('#research-tabs a[href="#'+route+'"]').click();
  }else await page.locator('#navigation a[href="#'+route+'"]').click();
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
