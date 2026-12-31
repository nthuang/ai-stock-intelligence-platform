/* Daily company view. No provider requests on navigation. */
(()=>{
  const link=(text,url)=>{
    if(isPublic)return uiNode('span',text);
    const a=uiNode('a',text);
    try{
      const u=new URL(url);
      if(!['http:','https:'].includes(u.protocol))throw Error();
      a.href=u.href;a.target='_blank';a.rel='noopener noreferrer';
      return a;
    }catch{return uiNode('span',text);}
  };
  let selection=0;
  async function headlines(){
    const id=++selection, symbol=selectedCompany;
    const small=el('quick-news'),list=el('headline-list');
    el('headline-title').textContent=symbol+' headlines';
    small.replaceChildren();list.replaceChildren();
    try{
      const {articles}=await get('/news/recent/'+encodeURIComponent(symbol));
      if(id!==selection)return;
      if(!articles.length){
        small.textContent=list.textContent=isPublic?'Select DEMO for fictional news.':'No saved headlines for '+symbol+'.';
        return;
      }
      for(const [i,item] of articles.entries()){
        const meta=isPublic?'Fictional news · '+item.published_at.slice(0,10):[item.publisher,item.published_at.slice(0,10),item.provider].join(' · ');
        const card=uiNode('article');
        // Avoid repeating a markdown headline at the start of a provider excerpt.
        const raw=(item.excerpt||'').replace(/^#+\s*/, '');
        const rest=raw.startsWith(item.title)?raw.slice(item.title.length).trim():raw;
        item.excerpt=rest||raw;
        card.append(uiNode('small',meta),uiNode('h3'));
        card.lastChild.append(link(item.title,item.url));
        if(item.excerpt)card.append(uiNode('p',item.excerpt.slice(0,280)+(item.excerpt.length>280?'…':'')));
        list.append(card);
        if(i<4){
          const row=uiNode('div');
          row.append(link(item.title,item.url),uiNode('small',meta));
          if(item.excerpt)row.append(uiNode('p',item.excerpt.slice(0,140)+(item.excerpt.length>140?'…':''),'note'));
          small.append(row);
        }
      }
    }catch{if(id===selection)small.textContent=list.textContent='Saved headlines unavailable.';}
  }
  function watch(){
    const group=el('quick-watch');group.replaceChildren();
    for(const o of el('company-list').options){
      const b=uiNode('button',o.value);
      b.title=o.label;b.setAttribute('aria-pressed',String(o.value===selectedCompany));
      b.onclick=()=>selectCompany(o.value);group.append(b);
    }
  }
  let generation=0;
  function change(){
    generation++;el('quick-answer').replaceChildren();el('quick-question').value='';
    el('news-note').textContent='';watch();headlines();
  }
  document.addEventListener('stock-selected',change);
  document.addEventListener('market-ready',watch);
  if(selectedCompany)change();
  for(const text of ['Analyze this stock','Explain its technical trend','How healthy is this business?',
    'Is its valuation high relative to earnings?','Summarize recent company news','What risks does the company disclose?']){
    const b=uiNode('button',text);b.type='button';
    b.onclick=()=>{el('quick-question').value=text;el('quick-question').focus();};
    el('quick-prompts').append(b);
  }
  async function post(url,body){
    const response=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json',
      'X-Research-Key':el('research-key').value},body:JSON.stringify(body)});
    if(!response.ok)throw Error(response.status===403?'Enter your research key in Settings → Private access.':
      response.status===409?'Update unavailable or already running.':'Request unavailable. Check Settings.');
    return response.json();
  }
  el('quick-form').onsubmit=async event=>{
    event.preventDefault();
    const output=el('quick-answer'),button=event.target.querySelector('button'),id=++generation;
    const question=el('quick-question').value.trim();
    if(!selectedCompany||!question)return;
    output.textContent='Checking evidence for '+selectedCompany+'…';button.disabled=true;
    try{
      const req={companies:[selectedCompany],question,mode:'learning'};
      if(isPublic&&snapshotDate)req.cutoff=snapshotDate+'T23:59:59Z';
      const data=await post('/research/analyze',req);
      if(id!==generation)return;
      const findings=Object.values(data.report?.sections||{}).flat();
      function readable(f){
        const e=data.evidence.find(x=>x.id===f?.evidence_ids?.[0]);
        if(e?.metric==='reported_event'&&e.provenance.observation_id){
          return e.value+' ('+e.provenance.publisher+', '+e.period.slice(0,10)+')';
        }
        if(e?.domain==='fundamental'&&!e.available){
          return humanLabel(e.metric)+' unavailable for '+e.period+'. '+(e.reason||'');
        }
        if(e?.domain!=='fundamental'||!e.available||!f.text.startsWith(e.company+' '+e.metric+': '))return f?.text;
        const marker='Period/session: '+e.period+'. ';
        if(!f.text.includes(marker))return f.text;
        return humanLabel(e.metric)+' · '+displayValue(e.value,e.unit)+' · '+e.period+'. '+f.text.split(marker)[1];
      }
      const answer=data.direct_answer?.answer||readable(findings[0]);
      output.replaceChildren(uiNode('p',answer||'No verified answer is available.'),
        uiNode('small',selectedCompany+' · '+data.analysis_cutoff.slice(0,10)+
          (isPublic?' · Offline fictional evidence':data.cache_hit?' · Cached answer':data.generation_mode==='groq_selected_server_rendered'?' · Groq':' · Stored evidence')));
      const cited=new Set(data.direct_answer?.evidence_ids||findings[0]?.evidence_ids||[]);
      for(const f of findings.filter(f=>readable(f)!==answer).slice(0,3)){
        output.append(uiNode('p',readable(f)));for(const ref of f.evidence_ids)cited.add(ref);
      }
      const stale=data.results.some(r=>r.name==='fundamental_summary'&&r.data[selectedCompany]?.status==='stale');
      const missingNews=data.analysts.some(a=>a.domain==='news'&&!a.findings.some(f=>f.origin==='groq'));
      if(missingNews){
        for(const e of data.evidence.filter(x=>x.metric==='reported_event'&&x.available&&x.provenance.observation_id).reverse().slice(0,2)){
          output.append(link(e.value,e.provenance.url),uiNode('small',e.provenance.publisher+' · '+e.period.slice(0,10)));
          cited.add(e.id);
        }
      }
      const gaps=[...(data.warnings||[]).filter(w=>/^(AI request|Live AI|Previous AI)/.test(w)),stale?'Stored financial statements are stale. Check the reporting period.':'',
        missingNews&&!isPublic?'No news interpretation passed validation. Review the dated sources in News.':'',
        ...(data.warnings||[]).filter(w=>!/^(Model-selected|Deadline checks|AI request|Live AI|Previous AI)/.test(w)),
        ...data.analysts.flatMap(a=>a.warnings)].filter(Boolean).map(w=>
          isPublic&&w==='Specialist generation unavailable (BudgetExceeded); deterministic fallback used'
            ?'Offline demo uses calculated findings with no live model calls.':w);
      if(gaps.length||data.status==='partial')output.append(uiNode('p','Limitations · '+(gaps.slice(0,2).join(' ')||'Partial coverage.')));
      for(const e of data.evidence.filter(e=>cited.has(e.id))){
        const card=disclosure(humanLabel(e.metric)+' · '+e.period,uiNode('p',e.definition));
        if(e.metric==='reported_event'&&e.provenance.content){
          card.append(uiNode('p',e.provenance.content.slice(0,300)));
        }
        for(const s of [...(e.provenance.sources||[]),e.provenance]){
          if(s.source_url||s.url){
            const a=link(s.publisher||[s.form,s.filed].filter(Boolean).join(' ')||'Original source',s.source_url||s.url);
            if(![...card.querySelectorAll('a')].some(x=>x.href===a.href))card.append(a,uiNode('br'));
          }
        }
        output.append(card);
      }
    }catch(error){if(id===generation)output.textContent=error.message;}
    finally{button.disabled=false;}
  };
  el('fundamental-period').onchange=()=>loadFundamentals();
  el('quick-disclosure').onsubmit=e=>{
    e.preventDefault();
    el('filing-query').value=el('disclosure-question').value;
    el('filing-cutoff').value=el('fundamental-cutoff').value;
    el('filing-strategy').value='hybrid';
    for(const id of ['filing-form-filter','filing-section'])el(id).value='';
    document.dispatchEvent(new Event('company-changed'));
    el('filing-search').disabled=true;
    openWorkspace('filings');
    el('filing-workspace').dispatchEvent(new Event('toggle'));
    el('filing-search').disabled=false;
    el('filing-company').value=selectedCompany;
    el('filing-form').requestSubmit();
  };
  for(const b of document.querySelectorAll('[data-lines]')){
    const boxes=b.dataset.lines.split(',').map(k=>document.querySelector('#technical-overlays input[value="'+k+'"]'));
    b.onclick=()=>{const on=!boxes.every(x=>x.checked);for(const box of boxes)box.checked=on;
      b.setAttribute('aria-pressed',String(on));renderTechnical();};
    for(const box of boxes)box.addEventListener('change',()=>b.setAttribute('aria-pressed',String(boxes.every(x=>x.checked))));
  }
  if(isPublic){el('updates').hidden=true;el('update-details').hidden=true;el('recent-news').querySelector('button').hidden=true;return;}
  let lastSuccess;
  async function status(){
    const s=await get('/updates');
    const finished=s.last_completed||s.last_success;
    if(lastSuccess!==undefined&&finished&&finished!==lastSuccess){
      ObservatoryOverview.invalidate();
      invalidateAnalysis();
      await reload();
      refreshWorkspace(document.body.dataset.route);
      headlines();
    }
    lastSuccess=finished;
    const localTime=value=>new Date(value).toLocaleString('en-US',{timeZone:'America/Los_Angeles',
      month:'short',day:'numeric',hour:'numeric',minute:'2-digit',timeZoneName:'short'});
    el('last-update').textContent='Last successful update · '+(s.last_success?localTime(s.last_success):'None yet')+
      (s.next?' · Next update · '+localTime(s.next):'');
    const problems=Object.keys(s.errors||{}).map(source=>source==='prices'?
      'Some prices could not be verified. Earlier observations were kept.':
      humanLabel(source)+' update incomplete. Check Advanced Tools.');
    const note=s.progress||problems.join(' ')||s.error||(s.enabled?'':'Updates disabled.');
    el('update-note').textContent=note;el('news-note').textContent=s.errors?.news||(!s.news?'Showing saved headlines. Live news refresh is off.':s.progress||'');
    el('update-usage').replaceChildren();
    if(s.error)el('update-usage').append(uiNode('p',s.error));
    for(const [name,periods] of Object.entries(s.usage)){
      if(name==='tavily'&&periods.monthly.credit_limit){
        const m=periods.monthly;
        el('update-usage').append(uiNode('p','Tavily this month · '+m.credits+'/'+m.credit_limit+
          ' credits · '+m.basic+' basic, '+m.advanced+' advanced searches'));
      }
      const line=Object.entries(periods).map(([period,p])=>period+' '+p.http+'/'+p.limit+
        ' HTTP attempts, '+p.responses+' responses, '+p.logical+' logical, '+p.hits+' cached').join(' · ');
      el('update-usage').append(uiNode('p',name+' · '+line));
    }
    for(const [source,stamp] of Object.entries(s.freshness))el('update-usage').append(uiNode('p',source+' · '+stamp));
    for(const b of document.querySelectorAll('[data-refresh]'))b.disabled=!s[b.dataset.refresh]||s.running;
    const auto=el('auto-update');
    auto.disabled=!s.scheduling;auto.textContent='Automatic updates '+(s.auto?'on':'off');
    auto.onclick=()=>update(s.auto?'disable':'enable');
    el('stop-updates').disabled=!s.writer;
    el('stop-updates').textContent=s.killed?'Allow approved updates':'Stop all updates';
    el('stop-updates').onclick=()=>update(s.killed?'reset':'stop');
    return s;
  }
  async function update(action){
    try{
      for(const b of document.querySelectorAll('[data-refresh]'))b.disabled=true;
      const poll=setInterval(()=>status().catch(()=>{}),1500);
      try{await post('/updates/'+action,{});}finally{clearInterval(poll);}
      await status();
    }catch(error){await status().catch(()=>{});el('news-note').textContent=el('update-note').textContent=error.message;}
  }
  for(const b of document.querySelectorAll('[data-refresh]'))b.onclick=()=>update(b.dataset.refresh);
  status().then(s=>{
    if(s.writer)setInterval(()=>status().catch(()=>{}),60000);
  }).catch(()=>el('update-note').textContent='Updates unavailable.');
})();
