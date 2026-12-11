/* Navigation, shared company context and workspace disclosures. */
const researchRoutes=['technical','fundamental','valuation','filings','news','risk'];
const companyFields=['ticker','news-ticker','technical-ticker','fundamental-ticker','val-company','filing-company'];
const pickers=new Map();
const isPublic=document.body.dataset.public==='true';
let selectedCompany='', initialNews=false, initialPortfolio=false;

function openWorkspace(route) {
  if(location.hash!=='#'+route) location.hash=route;
  showWorkspace(route);
}

function selectCompany(symbol,{refresh=true}={}) {
  if(!symbol)return;
  const changed=selectedCompany!==symbol;
  selectedCompany=symbol;
  el('company-search').value=symbol;
  for(const id of companyFields){
    const field=el(id);
    if([...field.options].some(o=>o.value===symbol))field.value=symbol;
  }
  if(changed){
    for(const id of ['research-companies','sentiment-companies','compare-companies']){
      const field=el(id);
      for(const option of field.options)option.selected=option.value===symbol;
    }
    if(symbol!=='DEMO'){el('research-technical-demo').checked=false;el('research-sentiment-demo').checked=false;el('technical-synthetic').checked=false;}
    valuationResearch=null;filingValuationContext=null;
    initialNews=false;
    document.dispatchEvent(new Event('company-changed'));
    el('compare-result').replaceChildren();el('compare-status').textContent='';
    el('val-result').replaceChildren();el('val-chart').replaceChildren();
    el('val-status').textContent='';
    el('filing-results').replaceChildren();el('filing-catalog').replaceChildren();
    resetStockNews();
    el('ticker').onchange?.();
    if(refresh){
      if(el('technical-ticker').value===symbol)loadTechnical();
      if(el('fundamental-ticker').value===symbol)loadFundamentals();
      if(document.body.dataset.route==='filings')el('filing-load').click();
      if(document.body.dataset.route==='news'||(isPublic&&document.body.dataset.route==='overview'))loadNewsRange();
    }
  }
  for(const update of pickers.values())update();
  ObservatoryOverview.select(symbol);
}

function marketReady(){
  const options=[...new Map([...el('ticker').options,...el('fundamental-ticker').options].map(o=>[o.value,o])).values()];
  el('company-list').replaceChildren(...options.map(o=>new Option(companies[o.value]||o.value,o.value)));
  const symbol=options.some(o=>o.value===selectedCompany)?selectedCompany:el('ticker').value;
  selectCompany(symbol,{refresh:!selectedCompany&&el('fundamental-ticker').value!==symbol});
  el('company-search').value=symbol;
  el('app-mode').textContent=isPublic?'Fictional market · Offline':'Market research';
  if(isPublic)el('provider-status').textContent='Fictional dataset. External market, news and model providers are disabled.';
  if(!el('sentiment-cutoff').value)setNewsDates();
  if(!initialNews&&(document.body.dataset.route==='news'||isPublic&&document.body.dataset.route==='overview'))loadNewsRange();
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
  const date=new Date(snapshotDate+'T00:00:00Z');
  date.setUTCDate(date.getUTCDate()-Number(el('news-range').value)+1);
  el('sentiment-start').value=date.toISOString().slice(0,16);el('sentiment-cutoff').value=snapshotDate+'T23:59';
}
function loadNewsRange(){
  if(!snapshotDate||!el('sentiment-companies').selectedOptions.length)return;
  if(!initialNews){setNewsDates();el('sentiment-synthetic').checked=isPublic&&selectedCompany==='DEMO'&&el('sentiment-companies').selectedOptions.length===1;initialNews=true;}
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
  el('research-tabs').hidden=!stock;
  for(const a of document.querySelectorAll('#navigation a,#research-tabs a')){
    const active=a.hash==='#'+(stock&&a.closest('#navigation')?'technical':route);
    if(active)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current');
  }
  const nav=document.querySelector((stock?'#research-tabs':'#navigation')+' a[href="#'+route+'"]');
  el('page-title').textContent=nav?.textContent||'Overview';
  document.title=el('page-title').textContent+' · Market Observatory';
  for(const id of ['valuation-workspace','filing-workspace','comparison-workspace']){
    const details=el(id);if(details&&pane.contains(details))details.open=true;
  }
  if(route==='portfolio'&&isPublic&&!initialPortfolio){initialPortfolio=true;el('portfolio-demo').click();}
  if(route==='news'&&!initialNews)loadNewsRange();
  for(const update of pickers.values())update();
  if(changed){window.scrollTo(0,0);if(location.hash)el('page-title').focus({preventScroll:true});}
}
function configure(){
  el('view-portfolio').append(el('portfolio-workspace'));
  el('view-news').prepend(el('sentiment-workspace'));
  el('view-news').append(disclosure('News behind a price move',el('stock-news-panel')));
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
  const compareSettings=disclosure('Comparison period, currency and historical cutoff');
  el('compare-run').after(compareSettings);
  for(const id of ['val-period','val-currency','val-cutoff']){
    const original=el(id),label=original.closest('label').cloneNode(true),control=label.querySelector('input,select');
    control.id=id.replace('val-','compare-');compareSettings.append(label);
    control.oninput=()=>original.value=control.value;
    compareSettings.addEventListener('toggle',()=>control.value=original.value);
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
  el('view-news').querySelector('h2').textContent='Recent headlines';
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
  for(const b of document.querySelectorAll('.suggestions button'))b.onclick=()=>{el('research-question').value=b.textContent;el('research-question').focus();};
  document.addEventListener('click',event=>{if(event.target.id==='research-example'||event.target.id==='sentiment-example')for(const update of pickers.values())update();});
  window.addEventListener('hashchange',()=>showWorkspace(location.hash.slice(1)));
  if(snapshotDate)marketReady();
  showWorkspace(location.hash.slice(1));
}
configure();
