/* Navigation, shared company context and workspace disclosures. */
const researchRoutes=['technical','fundamental','valuation','filings','news','risk'];
const companyFields=['ticker','news-ticker','technical-ticker','fundamental-ticker','val-company','filing-company'];
const pickers=new Map();
const isStored=document.body.dataset.stored==='true';
const isPublic=document.body.dataset.public==='true';
let selectedCompany='', initialNews=false, initialPortfolio=false;

function openWorkspace(route) {
  if(location.hash!=='#'+route) location.hash=route;
  showWorkspace(route);
}

// Single-company fields follow the active company. A comparison is its own
// selection. Explicit research and news groups follow only while single.
function refreshWorkspace(route){
  if(!selectedCompany)return;
  const symbol=selectedCompany;
  if(route==='overview'){
    // Historical filters belong to the detail pages. Fetch the latest snapshot
    // independently if those filters are active, without overwriting the form.
    for(const key of ['technical','fundamental']){
      const financial=key==='fundamental';
      if(financial?ObservatoryOverview.hasFinancial(symbol):ObservatoryOverview.hasTechnical(symbol))continue;
      if(el(key+'-ticker').value!==symbol)continue;
      const filtered=el(key+'-cutoff').value||(financial?el('fundamental-period').value!=='annual':
        el('technical-market-mode').value==='strict'||el('technical-start').value||el('technical-end').value||el('technical-synthetic').checked);
      if(!filtered){
        if(needsLoad.has(key))financial?loadFundamentals():loadTechnical();
      }else if(isPublic||symbol!=='DEMO'||financial){
        const params=new URLSearchParams(financial?{period:'annual',limit:'8'}:{});
        get((financial?'/fundamentals/':'/technical/')+encodeURIComponent(symbol)+'?'+params)
          .then(data=>financial?ObservatoryOverview.financial(data,params):ObservatoryOverview.technical(data,params))
          .catch(()=>{}); // Missing summaries retain explicit unavailable states.
      }
    }
  }
  if(needsLoad.has(route)){
    if(route==='technical'&&el('technical-ticker').value===symbol)loadTechnical();
    if(route==='fundamental'&&el('fundamental-ticker').value===symbol)loadFundamentals();
    if(route==='filings'&&el('filing-company').value===symbol){needsLoad.delete(route);el('filing-load').click();}
  }
  if(!initialNews&&route==='news'&&el('tone-details').open)loadNewsRange();
}

function selectCompany(symbol,{refresh=true}={}) {
  if(!symbol)return;
  const previous=selectedCompany;
  selectedCompany=symbol;
  el('company-search').value=symbol;
  for(const id of companyFields){
    const field=el(id);
    if([...field.options].some(o=>o.value===symbol)){
      field.value=symbol;
      if(id==='technical-ticker'&&symbol==='DEMO'&&!isPublic)el('technical-synthetic').checked=true;
    }
    else if(id==='technical-ticker'&&symbol==='DEMO'){
      field.add(new Option('DEMO — fictional','DEMO'));field.value=symbol;
      el('technical-synthetic').checked=true;
    }
  }
  if(previous!==symbol){
    for(const id of ['research-companies','sentiment-companies','compare-companies']){
      const field=el(id);
      if(previous&&(id==='compare-companies'||field.selectedOptions.length>1))continue;
      field.value=symbol;
      if(id==='sentiment-companies'){initialNews=false;field.dispatchEvent(new Event('change'));}
    }
    if(symbol!=='DEMO'){el('research-technical-demo').checked=false;el('research-sentiment-demo').checked=false;el('technical-synthetic').checked=false;}
    valuationResearch=null;filingValuationContext=null;
    if(previous){
      invalidateAnalysis();
      if(el('filing-company').options.length)needsLoad.add('filings');
      document.dispatchEvent(new Event('company-changed'));
      for(const id of ['val-result','val-chart','val-status','filing-status'])el(id).replaceChildren();
    }
    resetStockNews();
    el('ticker').onchange?.();
    if(refresh)refreshWorkspace(document.body.dataset.route);
  }
  for(const update of pickers.values())update();
  ObservatoryOverview.select(symbol);
  if(previous!==symbol)document.dispatchEvent(new Event('stock-selected'));
}
function marketReady(){
  const options=[...new Map([...el('ticker').options,...el('fundamental-ticker').options].map(o=>[o.value,o])).values()];
  el('company-list').replaceChildren(...options.map(o=>new Option(companies[o.value]||o.value,o.value)));
  const symbol=options.some(o=>o.value===selectedCompany)?selectedCompany:el('ticker').value;
  selectCompany(symbol);
  el('company-search').value=symbol;
  el('app-mode').textContent=isPublic?'Fictional market · Offline':'Market research';
  if(isPublic)el('provider-status').textContent='Fictional dataset. External market, news and model providers are disabled.';
  if(!el('sentiment-cutoff').value)setNewsDates();
  if(!initialNews&&el('tone-details').open)loadNewsRange();
}
document.addEventListener('market-ready',marketReady);

function groupControls(title,nodes,parent){
  const details=disclosure(title),group=uiNode('div',null,'news-controls');
  group.append(...nodes);details.append(group);parent.append(details);return details;
}
function labels(ids){return ids.map(id=>el(id).closest('label'));}

function makePicker(id,title,limit=4) {
  const select=el(id),label=select.closest('label');
  const picker=disclosure('Choose companies'),search=uiNode('input'),choices=uiNode('div',null,'choices'),chips=uiNode('div',null,'chips');
  const container=uiNode('div',null,'picker');
  search.type='search';search.placeholder='Find ticker or company';search.setAttribute('aria-label',title+' search');
  picker.append(search,choices);container.append(uiNode('small',title),chips,picker);
  label.after(container);label.hidden=true;
  function update(){
    const selected=[...select.selectedOptions],term=search.value.toLowerCase();
    if(id==='compare-companies')picker.querySelector('summary').textContent=selected.length<2?'Add another company':'Choose companies';
    const toggle=(o,on)=>{o.selected=on;select.dispatchEvent(new Event('change',{bubbles:true}));};
    chips.replaceChildren();choices.replaceChildren();
    for(const o of selected){
      const remove=uiNode('button',o.value+' ×');remove.type='button';remove.setAttribute('aria-label','Remove '+o.value+' from '+title);remove.onclick=()=>toggle(o,false);chips.append(remove);
    }
    for(const o of select.options){
      const name=companies[o.value]||o.textContent;
      if(!(o.value+' '+name).toLowerCase().includes(term))continue;
      const box=uiNode('input');box.type='checkbox';box.checked=o.selected;box.disabled=!o.selected&&selected.length>=limit;
      const row=uiNode('label');row.append(box,document.createTextNode(o.value+' · '+name));
      box.onchange=()=>{toggle(o,box.checked);const next=[...choices.querySelectorAll('input')].find(i=>i.parentElement.textContent===row.textContent);next?.focus();};
      choices.append(row);
    }
    if(!choices.children.length)choices.append(uiNode('p','No matching companies.'));
  }
  new MutationObserver(()=>{if(!select.selectedOptions.length&&selectedCompany)select.value=selectedCompany;update();}).observe(select,{childList:true});
  search.oninput=update;select.addEventListener('change',update);pickers.set(id,update);update();
}

function setNewsDates(){
  if(!snapshotDate)return;
  // New headlines can be observed on weekends after the last price bar.
  const end=isStored?new Date().toISOString().slice(0,16):snapshotDate+'T23:59';
  const date=new Date(end.slice(0,10)+'T00:00:00Z');
  date.setUTCDate(date.getUTCDate()-Number(el('news-range').value)+1);
  el('sentiment-start').value=date.toISOString().slice(0,16);el('sentiment-cutoff').value=end;
}
function loadNewsRange(){
  if(!snapshotDate||!el('sentiment-companies').selectedOptions.length)return;
  if(!initialNews){if(!el('sentiment-cutoff').value)setNewsDates();el('sentiment-synthetic').checked=isPublic&&selectedCompany==='DEMO'&&el('sentiment-companies').selectedOptions.length===1;initialNews=true;}
  el('sentiment-form').requestSubmit();
}
function showWorkspace(target){
  const old=document.getElementById(target);
  const route=old?.closest('[data-view]')?.dataset.view||target||'overview';
  const pane=el('view-'+route);
  if(!pane){if(route!=='overview')showWorkspace('overview');return;}
  const changed=document.body.dataset.route!==route;
  for(const view of document.querySelectorAll('[data-view]'))view.hidden=view!==pane;
  document.body.dataset.route=route;
  const stock=researchRoutes.includes(route);

  for(const a of document.querySelectorAll('#navigation a,#advanced-tools a')){
    const active=a.hash==='#'+route;
    if(active)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current');
  }
  const nav=document.querySelector('nav a[href="#'+route+'"]');
  el('page-title').textContent=nav?.textContent||'Overview';
  document.title=el('page-title').textContent+' · Market Observatory';
  for(const id of ['valuation-workspace','filing-workspace','comparison-workspace']){
    const details=el(id);if(details&&pane.contains(details))details.open=true;
  }
  if(route==='portfolio'&&isPublic&&!initialPortfolio){initialPortfolio=true;el('portfolio-demo').click();}
  if(changed)refreshWorkspace(route);
  for(const update of pickers.values())update();
  if(changed){window.scrollTo(0,0);if(location.hash)el('page-title').focus({preventScroll:true});}
}
function configure(){
  el('view-portfolio').append(el('portfolio-workspace'));
  el('view-news').append(disclosure('Headline tone and historical coverage',el('sentiment-workspace')));
  el('view-news').append(disclosure('News behind a price move',el('stock-news-panel')));
  el('sentiment-workspace').parentElement.id='tone-details';
  el('tone-details').ontoggle=()=>{if(!initialNews&&el('tone-details').open)loadNewsRange();};
  el('access-fields').append(...labels(['research-key','filing-key','portfolio-key','watchlist-key']));
  el('default-fields').append(...['research-benchmark','research-period'].map(id=>{
    const label=el(id).closest('label').cloneNode(true),copy=label.querySelector('select'),source=el(id);
    copy.id=id+'-default';copy.onchange=()=>source.value=copy.value;source.addEventListener('change',()=>copy.value=source.value);return label;
  }));
  const advanced=el('research-advanced').querySelector('div');
  advanced.append(...labels(['research-sentiment-demo','research-technical-demo']),el('research-example'));
  const diagnostics=disclosure('Developer diagnostics',el('research-execution'),el('research-stats'),el('research-events').closest('details'));
  el('view-research').append(diagnostics);diagnostics.id='research-diagnostics';
  el('research-gaps').previousElementSibling.textContent='Risks, conflicting observations and data limitations';
  el('research-evidence').previousElementSibling.textContent='Supporting evidence';
  el('tech-settings').querySelector('div').append(el('technical-synthetic').closest('label'));
  const overlays=disclosure('Chart overlays and annotations',el('technical-overlays'),el('technical-annotations'));el('technical-form').after(overlays);
  const structure=el('technical-structure');structure.before(disclosure('Chart patterns and confirmed pivots'));structure.previousElementSibling.append(structure);
  const values=el('technical-values'), readings=disclosure('Indicator readings');values.before(readings);readings.append(values);
  groupControls('Advanced search options',labels(['filing-strategy','filing-top-k','filing-cutoff']),el('filing-form'));
  groupControls('Valuation period and historical cutoff',labels(['val-period','val-cutoff']),el('val-company').closest('.legend'));
  const valuation=el('val-form'), bridge=groupControls('Cash, debt and other bridge amounts',labels(['val-cash','val-debt','val-assets','val-claims']),valuation);
  const basis=groupControls('Valuation date, units and reference price',labels(['val-currency','val-date','val-end','val-price','val-price-date']),valuation);
  valuation.querySelector('button').before(bridge,basis);
  valuation.before(el('val-demo'));
  el('val-demo').textContent='Use hypothetical example';
  el('val-method').addEventListener('change',()=>{bridge.hidden=el('val-method').value==='fcfe';});
  el('val-demo').addEventListener('click',()=>bridge.hidden=false);
  el('filing-workspace').querySelector('summary').textContent='Filing explorer';
  const filingForm=el('filing-form');el('filing-status').after(filingForm);
  const align=el('filing-compare').parentElement;
  const compareFilings=disclosure('Compare filing periods and amendments');align.before(compareFilings);compareFilings.append(align,el('filing-comparison'));
  function clearComparison(){
    comparisonRequest++;
    el('compare-result').replaceChildren();
    el('compare-status').textContent=el('compare-companies').selectedOptions.length<2?'Choose another company to compare.':'';
  }
  el('compare-companies').addEventListener('change',clearComparison);
  el('research-companies').addEventListener('change',()=>{
    valuationResearch=null;
    if(el('research-companies').selectedOptions.length!==1||el('research-companies').value!=='DEMO'){
      el('research-technical-demo').checked=false;el('research-sentiment-demo').checked=false;
    }
  });
  const compareSettings=disclosure('Comparison period, currency and historical cutoff');
  el('compare-run').after(compareSettings);
  compareSettings.append(el('compare-market-mode').closest('label'));
  el('compare-market-mode').onchange=clearComparison;
  for(const id of ['val-period','val-currency','val-cutoff']){
    const original=el(id),label=original.closest('label').cloneNode(true),control=label.querySelector('input,select');
    control.id=id.replace('val-','compare-');compareSettings.append(label);
    control.oninput=clearComparison;
  }
  if(isPublic){
    for(const id of ['val-company','filing-company','fundamental-ticker','technical-ticker']){
      const label=el(id).closest('label');
      if(id==='technical-ticker')el('tech-settings').querySelector('div').prepend(label);
      else label.hidden=true;
    }
  }
  const news=el('sentiment-form');
  el('sentiment-companies').addEventListener('change',()=>{if(el('sentiment-companies').selectedOptions.length!==1||el('sentiment-companies').value!=='DEMO')el('sentiment-synthetic').checked=false;});
  const advancedNews=groupControls('Advanced sentiment settings',labels(['sentiment-start','sentiment-cutoff','sentiment-rolling','sentiment-strict','sentiment-synthetic']),news);
  advancedNews.append(el('sentiment-example'));
  const range=uiNode('label','Coverage period '),select=uiNode('select');select.id='news-range';
  for(const n of [7,30,90])select.add(new Option(n+' days',n));select.value='30';select.onchange=()=>{setNewsDates();loadNewsRange();};range.append(select);news.firstElementChild.append(range);
  el('model-settings').append(disclosure('Local sentiment model availability',el('sentiment-ready'),el('sentiment-model')));
  el('sentiment-status').after(el('sentiment-articles'));
  const distribution=el('sentiment-distribution');distribution.before(disclosure('Daily coverage and tone counts'));distribution.previousElementSibling.append(distribution);
  el('sentiment-trend').before(uiNode('h3','Historical headline tone'));
  el('sentiment-workspace').querySelector('h2').textContent='Recent headlines';
  for(const [id,title] of [['research-companies','Research companies'],['sentiment-companies','News companies'],['compare-companies','Compare companies']])makePicker(id,title);
  const privateNodes=[el('private-access'),el('research-recover').closest('details'),el('watchlist-form'),el('portfolio-create'),el('portfolio-load').parentElement,el('portfolio-tx').closest('details'),el('portfolio-targets').closest('details'),el('portfolio-lock'),el('portfolio-unlock')];
  if(isPublic){for(const node of privateNodes)node.hidden=true;el('portfolio-status').textContent='Opening fictional sample account…';}
  for(const id of companyFields){
    el(id).addEventListener('change',()=>{if(el(id).value!==selectedCompany)selectCompany(el(id).value);});
  }
  el('company-search').onchange=()=>{
    const field=el('company-search'),term=field.value.trim().toLowerCase();
    const o=[...el('company-list').options].find(o=>o.value.toLowerCase()===term||o.label.toLowerCase()===term);
    if(o){field.setCustomValidity('');selectCompany(o.value);}else{field.setCustomValidity('Choose a company in the monitored universe.');field.reportValidity();}
  };
  el('company-search').oninput=()=>el('company-search').setCustomValidity('');
  for(const b of document.querySelectorAll('[data-range]'))b.onclick=()=>{for(const other of b.parentElement.children)other.setAttribute('aria-pressed',String(other===b));ObservatoryOverview.range(Number(b.dataset.range));};
  for(const link of document.querySelectorAll('.actions [data-question]'))link.onclick=()=>{
    el('research-companies').value=selectedCompany;
    el('research-companies').dispatchEvent(new Event('change'));
    el('research-question').value=link.dataset.question+' '+selectedCompany+'.';
    openWorkspace('research');el('research-question').focus();
  };
  el('compare-current').onclick=()=>{
    const select=el('compare-companies'), option=[...select.options].find(o=>o.value===selectedCompany);
    if(option&&!option.selected&&select.selectedOptions.length<4){
      option.selected=true;select.dispatchEvent(new Event('change'));
    }else if(!option?.selected)el('compare-status').textContent='Remove a company to add '+selectedCompany+'.';
  };
  for(const b of document.querySelectorAll('.suggestions button'))b.onclick=()=>{el('research-question').value=b.textContent;el('research-question').focus();};
  document.addEventListener('click',event=>{if(event.target.id==='research-example'||event.target.id==='sentiment-example')for(const update of pickers.values())update();});
  window.addEventListener('hashchange',()=>showWorkspace(location.hash.slice(1)));
  if(snapshotDate)marketReady();
  showWorkspace(location.hash.slice(1));
}
configure();
