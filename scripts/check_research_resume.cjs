const {visit,expand,privateKey,chooseCompanies}=require('./terminal_browser.cjs');
/* Run only against an isolated local demo with a test-created durable checkpoint. */
const assert=require('node:assert/strict');
const {chromium}=require('playwright');
(async()=>{
 const browser=await chromium.launch({headless:true});
 try{
  const page=await browser.newPage({viewport:{width:390,height:844}}),errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  // Only allowlisted status fields are logged; never headers, keys or report text.
  page.on('response',async response=>{
   if(!response.url().endsWith('/checkpoint'))return;
   const data=await response.json().catch(()=>({}));
   const safe=Object.fromEntries(['research_id','resumable','completed','expired','compatible','detail']
    .filter(key=>key in data).map(key=>[key,data[key]]));
   console.log('Checkpoint lookup',response.status(),JSON.stringify(safe));
  });
  await page.goto(process.env.TEST_BASE_URL+'/dashboard');await visit(page,'research');
  await privateKey(page,'research-key',process.env.TEST_RESEARCH_KEY);await visit(page,'research');await expand(page,'#research-diagnostics');
  await page.getByText('Recover a private saved execution',{exact:true}).click();
  await page.locator('#research-resume-id').fill(process.env.TEST_RESEARCH_ID);
  await page.locator('#research-recover').click();
  try{
   await page.waitForFunction(()=>document.querySelector('#research-status').textContent==='Saved checkpoint available');
  }catch(error){
   console.error('Recovery frontend status:',await page.locator('#research-status').textContent());
   console.error('Browser execution errors:',JSON.stringify(errors));
   throw error;
  }
  await page.locator('#research-resume').click();
  await page.waitForFunction(()=>!document.querySelector('#research-submit').disabled && document.querySelector('#research-stats').textContent.includes('tool calls'));
  assert.match(await page.locator('#research-execution').innerText(),new RegExp(process.env.TEST_RESEARCH_ID));
  assert.match(await page.locator('#research-stats').innerText(),/0 model attempt reservations.*0 news requests/);
  assert.match(await page.locator('#research-progress').innerText(),/technical: (Completed|unavailable|Unavailable)/);
  await page.locator('#research-recover').click();
  await page.waitForFunction(()=>document.querySelector('#research-status').textContent==='Completed report available');
  await page.locator('#research-resume').click();
  await page.waitForFunction(()=>!document.querySelector('#research-submit').disabled && document.querySelector('#research-status').textContent.includes('Rule-based analysis'));
  assert.deepEqual(errors,[]);
  console.log('Research resume: private checkpoint lookup, real SSE recovery, stable ID, completed replay and mobile viewport passed');
 }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
