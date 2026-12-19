/* Stored financial text tone. No search/inference request is triggered on load. */
(() => {
 const section=document.createElement('section');section.id='sentiment-workspace';section.className='panel full';
 section.innerHTML=`<h2>Financial news sentiment</h2><p>Classified tone describes the available text. It does not predict stock prices.</p>
 <form id="sentiment-form"><div class="news-controls"><label>Companies (up to four)<select id="sentiment-companies" multiple size="4"></select></label><label>Start UTC<input id="sentiment-start" type="datetime-local" required></label><label>Cutoff UTC<input id="sentiment-cutoff" type="datetime-local" required></label><label>Rolling calendar days<input id="sentiment-rolling" type="number" min="1" max="30" value="7"></label></div>
 <div class="legend"><label><input type="checkbox" id="sentiment-strict" checked> Strict first-observed and classification cutoff</label><label><input type="checkbox" id="sentiment-synthetic"> Fictional DEMO fixture classifications</label><button type="submit">Inspect stored sentiment</button><button type="button" id="sentiment-example">Load fictional timeline</button></div></form>
 <p id="sentiment-status" role="status">Choose stored coverage; missing news is not neutral sentiment.</p><button type="button" id="sentiment-ready">Check local model availability</button><p id="sentiment-model">Model availability not checked. Stored classifications do not require loading the model.</p>
 <div id="sentiment-trend" class="chart"></div><p id="sentiment-price-note"></p><div id="sentiment-price" class="chart"></div><div id="sentiment-counts" class="chart"></div><div id="sentiment-distribution" class="table-wrap"></div><div id="sentiment-articles" class="source-cards"></div>
 <p id="sentiment-limits" class="note"></p><button type="button" id="sentiment-research" disabled>Prepare News Agent research</button>`;
 document.getElementById('stock-news-panel').after(section);
 const style=document.createElement('style');style.textContent='#sentiment-workspace .news-controls label{min-width:0;max-width:100%;flex:1 1 190px}#sentiment-workspace select,#sentiment-workspace input{min-width:0;max-width:100%}#sentiment-workspace pre{white-space:pre-wrap;overflow-wrap:anywhere}#sentiment-workspace p,#sentiment-workspace summary,#sentiment-workspace blockquote{overflow-wrap:anywhere}';document.head.append(style);
 const $=id=>document.getElementById('sentiment-'+id),make=(tag,text)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;return n;};
 let result=null,requestID=0;
 $('companies').addEventListener('change',()=>{
   requestID++;result=null;$('research').disabled=true;
   for(const key of ['trend','price','price-note','counts','distribution','articles','limits'])$(key).replaceChildren();
   $('status').textContent='Inspect stored sentiment for this selection.';
 });
 function sync(){const selected=new Set([...$('companies').selectedOptions].map(o=>o.value));$('companies').replaceChildren();for(const option of document.getElementById('research-companies').options){const copy=new Option(option.textContent,option.value);copy.selected=selected.has(option.value);$('companies').add(copy);}}
 new MutationObserver(sync).observe(document.getElementById('research-companies'),{childList:true});sync();
 $('example').onclick=()=>{$('synthetic').checked=true;for(const o of $('companies').options)o.selected=o.value==='DEMO';$('start').value='2026-06-20T00:00';$('cutoff').value='2026-06-30T23:59';};
 $('ready').onclick=async()=>{try{const response=await fetch('/sentiment/readiness');const data=await response.json();if(!response.ok)throw Error(data.detail);$('model').textContent=`Pinned model ${data.model_version}. Assets ${data.assets_present?'present (explicit hash verification still required)':'unavailable'}. ${data.inference}`;}catch(error){$('model').textContent=error.message;}};
 $('form').onsubmit=async event=>{event.preventDefault();const id=++requestID;result=null;$('research').disabled=true;for(const key of ['trend','price','price-note','counts','distribution','articles'])$(key).replaceChildren();$('status').textContent='Reading stored observations…';
  try{const body={companies:[...$('companies').selectedOptions].map(o=>o.value),start:$('start').value+'Z',cutoff:$('cutoff').value+'Z',strict:$('strict').checked,rolling:Number($('rolling').value),synthetic:$('synthetic').checked};
   const response=await fetch('/sentiment/history',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}),data=await response.json();if(id!==requestID)return;if(!response.ok)throw Error(typeof data.detail==='string'?data.detail:JSON.stringify(data.detail));result=data;
   const recent=[...(data.articles||[])].sort((a,b)=>Date.parse(b.published_at)-Date.parse(a.published_at));
   if(body.strict&&body.companies.length===1&&(!body.synthetic||isPublic)&&
      (body.cutoff===snapshotDate+'T23:59Z'&&!isStored||isStored&&body.cutoff.slice(0,10)===new Date().toISOString().slice(0,10))){
    const top=recent[0];
    ObservatoryOverview.news(body.companies[0],top?top.published_at.slice(0,10)+' · '+top.title:'Coverage unavailable through '+body.cutoff.slice(0,10));
   }
   $('status').textContent=`${data.synthetic?'FICTIONAL LABEL FIXTURES — not actual model quality. ':''}${data.status}. ${data.strict?'Strict as-observed/classified history.':'RETROSPECTIVE PUBLICATION REPLAY — later observations may be used.'}`;
   if(isStored&&recent.length){
    $('status').textContent+=' '+recent.length+' stored articles. Latest publication '+recent[0].published_at.slice(0,10)+' UTC.';
    if((Date.parse(body.cutoff)-Date.parse(recent[0].published_at))>86400000)$('status').textContent+=' Coverage is over a day old.';
   }
   $('limits').textContent=(data.limitations||[]).join(' ')+(data.companies||[]).map(c=>` ${c.ticker}: latest publication ${c.latest_publication||'unavailable'}, observed ${c.latest_observation||'unavailable'}, coverage gap ${c.coverage_gap_days_to_cutoff??'unknown'} calendar days to cutoff.`).join('');const companies=data.companies||[],days=companies[0]?.days||[];
   if(days.length){chart('sentiment-trend',companies.map((c,i)=>({name:c.ticker+' signed tone index',color:colors[i],values:c.days.map(d=>d.rolling_signed_index)})),days.map(d=>d.date));
    chart('sentiment-counts',companies.map((c,i)=>({name:c.ticker+' available articles',color:colors[i],values:c.days.map(d=>d.coverage_articles)})),days.map(d=>d.date));
    const aligned=companies.filter(c=>c.days.filter(d=>d.coverage_articles>0&&c.stored_close_context?.[d.date]!=null).length>=3);
    $('price-note').textContent=aligned.length?'Aligned stored closing prices beside tone history; separate scales, current revised prices, gaps unfilled. Descriptive comparison does not imply causation or prediction.':'Price comparison unavailable: at least three coverage days with matching stored closes are required.';
    if(aligned.length)chart('sentiment-price',aligned.map((c,i)=>({name:c.ticker+' stored close',color:colors[i],values:c.days.map(d=>c.stored_close_context[d.date]??null)})),days.map(d=>d.date));}
   const table=make('table'),head=make('tr');for(const text of ['Company','UTC day','Positive','Neutral','Negative','Abstained','Unclassified','Articles','Unique events','Signed index'])head.append(make('th',text));table.append(head);
   for(const c of companies)for(const d of c.days){const row=make('tr');for(const value of [c.ticker,d.date,d.positive,d.neutral,d.negative,d.abstained,d.unclassified,d.coverage_articles,d.unique_events,d.signed_index==null?'Unavailable':d.signed_index.toFixed(3)])row.append(make('td',String(value)));table.append(row);}$('distribution').append(table);
   for(const article of recent){const card=make('article');card.className='source-card';const title=make('h3',article.title),classification=article.classification;card.append(title,make('p',`${article.publisher} · ${article.published_at.slice(0,10)} · ${humanLabel(classification?.label||'Tone unavailable')}`));
    if(article.excerpt)card.append(make('p',article.excerpt.slice(0,240)+(article.excerpt.length>240?'…':'')));
    if(article.duplicate_coverage)card.append(make('small','Duplicate coverage, excluded from the index.'));
    if(/^https?:\/\//.test(article.canonical_url)){const link=make('a','Inspect source');link.href=article.canonical_url;link.target='_blank';link.rel='noopener noreferrer';card.append(link);}
    card.append(make('small',article.attribution_warning),make('p',article.cluster_mixed?'Conflicting duplicate-cluster labels: aggregate abstains; individual classifier outputs remain shown.':''));
    const details=make('details'),summary=make('summary','Actual analyzed text, scores and keyword categories');details.append(summary,make('p',`${humanLabel(article.category)} · Published ${article.published_at} · First observed ${article.first_observed_at}`),make('p',classification?`${classification.scope} · Classified ${classification.classified_at} · Truncated ${classification.truncated}`:'Classification unavailable under this model/cutoff.'),make('blockquote',classification?.analyzed_text||article.title+'\n'+article.excerpt),make('pre',JSON.stringify(classification?{scores:classification.scores,events:classification.events,model:classification.model_version,input_hash:classification.input_hash}:{status:'unavailable'},null,2)));card.append(details);$('articles').append(card);}
   if(!data.articles?.length)$('articles').textContent='No eligible headlines for these companies and dates. Tone is unavailable.';
   $('research').disabled=!data.articles?.length;
  }catch(error){if(id===requestID)$('status').textContent=error.message;}
 };
 $('research').onclick=()=>{if(!result)return;document.getElementById('research-technical-demo').checked=false;valuationResearch=null;const companies=result.companies.map(c=>c.ticker);for(const option of document.getElementById('research-companies').options)option.selected=companies.includes(option.value);for(const option of document.getElementById('research-domains').options)option.selected=option.value==='news';document.getElementById('research-question').value='Analyze stored sentiment coverage for '+companies.join(', ')+', including mixed tone and missing coverage. Explain classifier limitations.';document.getElementById('research-cutoff').value=$('cutoff').value;document.getElementById('research-sentiment-demo').checked=result.synthetic;openWorkspace('research');};
})();
