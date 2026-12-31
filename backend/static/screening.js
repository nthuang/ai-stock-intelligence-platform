/* Stored-data screening, with request-owned conditions and safe DOM rendering. */
(() => {
 const $=id=>document.getElementById('screen-'+id);
 let registry={},presets=[],offset=0,current=null,sequence=0;
 const label=key=>humanLabel(key.split('.').at(-1));
 const operators={gt:'greater than',gte:'at least',lt:'less than',lte:'at most',eq:'equals',between:'between'};
 const node=(tag,text)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;return n;};
 async function api(path,body){const response=await fetch('/screening/'+path,body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});const data=await response.json();if(!response.ok)throw Error(typeof data.detail==='string'?data.detail:JSON.stringify(data.detail));return data;}
 function options(select){for(const domain of ['fundamental','technical','risk']){const group=node('optgroup');group.label=domain;for(const [key,m] of Object.entries(registry))if(m.domain===domain){const option=node('option',label(key)+' · '+m.unit);option.value=key;group.append(option);}select.append(group);}}
 function conditionRow(condition={metric:'technical.rsi_14',op:'lt',value:30}){
  const row=node('div');row.className='news-controls';row.style.margin='12px 0';
  function control(title,element){const l=node('label',title);l.append(element);row.append(l);return element;}
  const metric=control('Metric',node('select'));metric.className='condition-metric';options(metric);metric.value=condition.metric;
  const op=control('Operator',node('select'));op.className='condition-op';for(const value of ['gt','gte','lt','lte','eq','between']){const option=node('option',operators[value]);option.value=value;op.append(option);}op.value=condition.op;
  const value=control('Value (boolean: true / false)',node('input'));value.className='condition-value';value.value=String(condition.value);value.required=true;
  const upper=control('Upper bound for between',node('input'));upper.className='condition-upper';upper.type='number';upper.step='any';upper.value=condition.upper??'';
  const upperField=upper.closest('label');op.onchange=()=>upperField.hidden=op.value!=='between';op.onchange();
  const remove=node('button','Remove condition');remove.type='button';remove.onclick=()=>row.remove();row.append(remove);
  const definition=node('p');definition.className='note';definition.style.width='100%';const explain=()=>{definition.textContent=registry[metric.value]?.definition||'';};metric.onchange=explain;explain();row.append(definition);$('conditions').append(row);
 }
 function numeric(raw){if(!raw.trim())throw Error('Enter a filter value');const n=Number(raw);if(!Number.isFinite(n))throw Error('Finite filter values are required');return n;}
 function body(){
  const advanced=$('groups').value.trim();let groups;
  if(advanced)groups=JSON.parse(advanced);else{const conditions=[...$('conditions').children].map(row=>{const metric=row.querySelector('.condition-metric').value,op=row.querySelector('.condition-op').value,raw=row.querySelector('.condition-value').value;let value;
   if(registry[metric].type==='boolean'){if(!['true','false'].includes(raw.trim()))throw Error('Use true or false for boolean filters');value=raw.trim()==='true';}else value=numeric(raw);
   return {metric,op,value,...(op==='between'?{upper:numeric(row.querySelector('.condition-upper').value)}:{})};});groups=conditions.length?[{combine:$('combine').value,conditions}]:[];}
  const spec={universe:$('universe').value,groups,combine:advanced?$('group-combine').value:'and',period:$('period').value,currency:$('currency').value,benchmark:$('benchmark').value,sessions:Number($('sessions').value),window:Number($('window').value),columns:[...$('columns').querySelectorAll('input:checked')].map(n=>n.value),sort:$('sort').value,descending:$('direction').value==='desc',offset,limit:Number($('limit').value)};
  if(spec.universe==='custom')spec.tickers=$('tickers').value.split(',').map(v=>v.trim()).filter(Boolean);
  spec.market_mode=$('market-mode').value;
  if($('cutoff').value)spec.cutoff=$('cutoff').value+'Z';else if(document.body.dataset.public&&snapshotDate)spec.cutoff=snapshotDate+'T23:59:59Z';return spec;
 }
 function choose(id,ticker,multiple=false){const select=document.getElementById(id);if(![...select.options].some(o=>o.value===ticker))select.add(new Option(ticker,ticker));if(multiple){const chosen=[...select.selectedOptions].map(o=>o.value);if(!chosen.includes(ticker)&&chosen.length>=4)throw Error('Comparison supports at most four companies');for(const o of select.options)if(o.value===ticker)o.selected=true;}else select.value=ticker;}
 function transfer(action,row){
  if(['Technical','Research','Compare'].includes(action))document.getElementById(action.toLowerCase()+'-market-mode').value=current.request.market_mode;
  const ticker=row.ticker,synthetic=current.universe.synthetic,cutoff=current.request.cutoff;const stamp=cutoff?cutoff.replace(/Z|\+00:00$/,'').slice(0,16):'';
  try{
   if(action!=='Compare')selectCompany(ticker,{refresh:false});
   if(action==='Technical'){choose('technical-ticker',ticker);document.getElementById('technical-synthetic').checked=synthetic;document.getElementById('technical-cutoff').value=stamp;openWorkspace('technical');document.getElementById('technical-form').requestSubmit();}
   if(action==='Fundamental'){choose('fundamental-ticker',ticker);document.getElementById('fundamental-cutoff').value=stamp;document.getElementById('fundamental-period').value=current.request.period;openWorkspace('fundamental');document.getElementById('fundamental-form').requestSubmit();}
   if(action==='Valuation'||action==='Compare'){document.getElementById('valuation-workspace').open=true;choose(action==='Compare'?'compare-companies':'val-company',ticker,action==='Compare');if(action==='Compare')document.getElementById('compare-companies').dispatchEvent(new Event('change'));
    document.getElementById(action==='Compare'?'compare-cutoff':'val-cutoff').value=stamp;openWorkspace(action==='Compare'?'compare':'valuation');$('status').textContent=action==='Compare'?ticker+' added to comparison. Select at least two companies, then compare.':'Inspect stored candidates and enter valuation assumptions explicitly.';}
   if(action==='Research'){
    document.getElementById('research-sentiment-demo').checked=false;valuationResearch=null;
    choose('research-companies',ticker);for(const option of document.getElementById('research-companies').options)option.selected=option.value===ticker;
    document.getElementById('research-cutoff').value=stamp;document.getElementById('research-technical-demo').checked=synthetic;
    const domains=new Set(Object.keys(row.values).map(k=>k.split('.')[0]));for(const option of document.getElementById('research-domains').options)option.selected=domains.has(option.value);
    document.getElementById('research-question').value='Investigate '+ticker+' across the selected domains, including limitations of these stored screen observations: '+row.conditions.map(c=>`${c.metric} ${c.op} ${c.value}; observed ${c.actual}`).join('; ').slice(0,650);
    openWorkspace('research');$('status').textContent='Research selection prepared. Review the question and submit in the Research Terminal.';
   }
  }catch(error){$('status').textContent=error.message;}
 }
 function table(target,rows,actions){
  target.replaceChildren();if(!rows.length){target.textContent='No companies in this group.';return;}
  const table=node('table'),head=node('tr');table.append(head);for(const title of ['Company',...current.request.columns,'Match explanation / provenance',...(actions?['Continue research']:[])]){const th=node('th');if(title.includes('.')&&registry[title]){const b=node('button',label(title));b.type='button';b.onclick=()=>{$('sort').value=title;$('direction').value=$('direction').value==='asc'?'desc':'asc';offset=0;run();};th.append(b);}else th.textContent=title;head.append(th);}
  for(const row of rows){const tr=node('tr');tr.append(node('td',row.ticker+(current.universe.synthetic?' · FICTIONAL':'')));for(const key of current.request.columns){const v=row.values[key];const td=node('td',v?.value==null?'Unavailable':typeof v.value==='boolean'?String(v.value):displayValue(Number(v.value),['%','percent','USD','USD/share','multiple'].includes(v.unit)?v.unit:''));td.title=v?.reason||v?.unit||'';tr.append(td);}
   const detail=node('details'),summary=node('summary','Conditions, dates, sources and warnings');detail.append(summary);for(const c of row.conditions)detail.append(node('p',`${c.passed?'PASS':'EXCLUDED'}: ${c.metric} ${c.op} ${c.value}${c.upper!=null?' to '+c.upper:''}; observed ${c.actual??'Unavailable'}. ${c.reason||''}`));for(const warning of row.warnings)detail.append(node('p',warning));const pre=node('pre',JSON.stringify(row.values,null,2));pre.style.cssText='white-space:pre-wrap;overflow-wrap:anywhere;max-width:600px';detail.append(pre);const td=node('td');td.append(detail);tr.append(td);
   if(actions){const controls=node('td');for(const action of ['Technical','Fundamental','Valuation','Compare','Research']){const b=node('button',action);b.type='button';b.onclick=()=>transfer(action,row);controls.append(b);}tr.append(controls);}
   [...tr.cells].forEach((cell,i)=>cell.dataset.label=head.cells[i].textContent);
   table.append(tr);
  }target.append(table);
 }
 async function run(){const token=++sequence;$('submit').disabled=true;$('status').textContent='Calculating stored observations…';try{const result=await api('search',body());if(token!==sequence)return;current=result;
 const chips=document.getElementById('filter-chips');chips.replaceChildren();
 for(const group of result.request.groups)for(const c of group.conditions)chips.append(node('span',label(c.metric)+' '+operators[c.op]+' '+c.value+(c.upper!=null?' – '+c.upper:'')));
 table($('results'),result.rows,true);table($('excluded'),result.excluded,false);$('status').textContent=`${result.total_matches} matched / ${result.total_candidates} candidates; ${result.total_candidates-result.total_matches} excluded. Page ${Math.floor(offset/result.request.limit)+1}. Cutoff ${result.analysis_cutoff}. ${result.universe.synthetic?'FICTIONAL DEMO.':''}`;$('limitations').textContent=result.limitations.join(' ');$('snapshot').textContent=JSON.stringify({id:result.snapshot_id,version:result.methodology_version,universe:result.universe,request:result.request},null,2);$('prev').disabled=offset===0;$('next').disabled=offset+result.request.limit>=result.total_matches;}
 catch(error){if(token===sequence){current=null;$('results').replaceChildren();$('excluded').replaceChildren();$('snapshot').textContent='';$('prev').disabled=true;$('next').disabled=true;$('status').textContent=error.message;}}finally{if(token===sequence)$('submit').disabled=false;}}
 $('form').onsubmit=event=>{event.preventDefault();offset=0;run();};$('add').onclick=()=>conditionRow();$('prev').onclick=()=>{offset=Math.max(0,offset-Number($('limit').value));run();};$('next').onclick=()=>{offset+=Number($('limit').value);run();};
 $('apply').onclick=()=>{const preset=presets.find(p=>p.id===$('preset').value);if(!preset)return;$('groups').value='';$('conditions').replaceChildren();for(const group of preset.screen.groups)for(const c of group.conditions)conditionRow(c);for(const box of $('columns').querySelectorAll('input'))box.checked=preset.screen.columns.includes(box.value);$('combine').value='and';$('status').textContent=preset.description;};
 $('history-run').onclick=async()=>{const button=$('history-run');button.disabled=true;$('history-status').textContent='Inspecting bounded historical snapshots…';$('history').replaceChildren();try{const spec=body();spec.offset=0;spec.limit=20;const cutoffs=$('history-dates').value.split('\n').map(v=>v.trim()).filter(Boolean);const data=await api('history',{screen:spec,cutoffs});for(const snapshot of data.snapshots){const details=node('details'),summary=node('summary',`${snapshot.analysis_cutoff}: ${snapshot.total_matches} / ${snapshot.total_candidates} matched`);details.append(summary,node('p',snapshot.rows.map(r=>r.ticker).join(', ')||'No matches'));const pre=node('pre',JSON.stringify(snapshot,null,2));pre.style.cssText='white-space:pre-wrap;overflow-wrap:anywhere';details.append(pre);$('history').append(details);}$('history-status').textContent=data.limitation;}catch(error){$('history-status').textContent=error.message;}finally{button.disabled=false;}};
 Promise.all([api('metrics'),api('presets'),api('universes')]).then(([metrics,data,coverage])=>{
  registry=metrics.metrics;presets=data.presets;for(const u of coverage.universes){const option=node('option',u.id+(u.id==='demo'?' — fictional':''));option.value=u.id;$('universe').append(option);}
  const customSelect=node('select');customSelect.id='screen-symbols';customSelect.multiple=true;
  const customLabel=node('label','Custom companies');customLabel.append(customSelect);$('tickers').closest('label').after(customLabel);
  for(const ticker of new Set(coverage.universes.flatMap(u=>u.tickers||[])))customSelect.add(new Option(ticker,ticker));
  makePicker('screen-symbols','Screen companies',Number.MAX_SAFE_INTEGER);
  const customPicker=customLabel.nextElementSibling;
  customSelect.onchange=()=>$('tickers').value=[...customSelect.selectedOptions].map(o=>o.value).join(',');
  const coverageNote=()=>{const u=coverage.universes.find(u=>u.id===$('universe').value);$('coverage').textContent=(u?.source||'')+' Available: '+(u?.tickers.join(', ')||'none')+'. '+coverage.limitations.join(' ');$('tickers').disabled=$('universe').value!=='custom';$('tickers').closest('label').hidden=true;customPicker.hidden=$('universe').value!=='custom';};$('universe').onchange=coverageNote;coverageNote();
  for(const preset of presets){const option=node('option',preset.name);option.value=preset.id;$('preset').append(option);}options($('sort'));
  for(const domain of ['fundamental','technical','risk']){const group=node('details'),summary=node('summary',domain+' metrics');group.append(summary);for(const [key,m] of Object.entries(registry))if(m.domain===domain){const l=node('label');l.style.cssText='display:block;white-space:normal';l.title=m.definition;const box=node('input');box.type='checkbox';box.value=key;box.checked=['technical.rsi_14','fundamental.revenue_growth_yoy','risk.beta'].includes(key);l.append(box,document.createTextNode(label(key)+' · '+m.unit+' — '+m.definition));group.append(l);}$('columns').append(group);}conditionRow();
 }).catch(error=>{$('status').textContent=error.message;});
})();
