/* Only validated report sections and the existing direct answer supply report prose. */
function presentReport(data) {
  const report=el('research-report'), evidenceRoot=el('research-evidence');
  const sources=new Map(data.evidence.map((e,i)=>[e.id,i+1]));
  const sections=Object.entries(data.report?.sections||{}).filter(([domain])=>data.plan.domains.includes(domain));
  const findings=sections.flatMap(([,items])=>items);
  function readable(finding) {
    const record=data.evidence.find(e=>e.id===finding.evidence_ids[0]);
    if(!record||record.kind==='filing_disclosure')return finding.text;
    const prefix=record.company+' '+record.metric+': ',start=finding.text.indexOf(prefix);
    if(start<0)return finding.text;
    const end=finding.text.indexOf('. Period/session:',start);
    if(end<0)return finding.text.replace(prefix,record.company+' · '+humanLabel(record.metric)+' · ');
    const observation=record.available?displayValue(record.value,record.unit):'Unavailable · '+(record.reason||'No eligible observation');
    return finding.text.slice(0,start)+record.company+' · '+humanLabel(record.metric)+' · '+observation+finding.text.slice(end).replace('Period/session:','Period').replace('(ttm)','(trailing 12 months)');
  }
  function citation(id) {
    const number=sources.get(id);
    const button=uiNode('button','Source '+(number||'unavailable'),'citation');
    button.type='button';button.disabled=!number;
    button.onclick=()=>{
      const card=document.getElementById('report-source-'+number);
      evidenceRoot.closest('details').open=true;card.open=true;card.querySelector('summary').focus();
    };
    return button;
  }
  const first=findings[0],direct=data.direct_answer?.answer;
  const context=[...new Set(data.evidence.map(e=>e.company).filter(Boolean))].join(', ');
  if(data.request?.question)report.append(uiNode('p',data.request.question));
  report.append(uiNode('h2','Direct answer'),uiNode('small',[context,'Evidence through '+data.analysis_cutoff.slice(0,10)].filter(Boolean).join(' · ')));
  const answer=uiNode('p',direct||(first?readable(first):'No validated findings were available for this question.'));
  for(const id of (direct?data.direct_answer.evidence_ids:first?.evidence_ids)||[])answer.append(citation(id));
  report.append(answer);
  const shown=new Set();
  if(!direct&&data.plan.domains.includes('fundamental')&&!data.request?.valuation&&first?.category!=='quotation'){
    // Keep both comparable periods visible even when just one is already
    // selected in a collapsed specialist section.
    for(const company of data.plan.companies){
      for(const metric of ['net_margin','operating_margin']){
        const values=data.evidence.filter(e=>e.company===company&&e.available&&e.metric===metric)
          .sort((a,b)=>a.period.localeCompare(b.period)).slice(-2);
        if(!values.length)continue;
        const p=uiNode('p',company+' · '+humanLabel(metric)+' ');
        for(const e of values){
          shown.add(e.id);
          p.append(document.createTextNode(' · '+displayValue(e.value,e.unit)+' ('+e.period.replace('(ttm)','trailing 12 months')+') '),citation(e.id));
        }
        report.append(p);
      }
    }
  }
  const verified=(data.report?.verified_details||[]).filter(f=>!shown.has(f.evidence_ids[0]));
  if(verified.length){
    report.append(uiNode('h3','Additional verified evidence'),uiNode('small','Selected by the application from the requested measures and sources.'));
    for(const item of verified){
      const row=uiNode('p',readable(item));
      for(const id of item.evidence_ids)row.append(citation(id));
      report.append(row);
    }
  }
  for(const item of data.report?.mixed_observations||[]){
    const row=uiNode('p',item.text);
    for(const id of item.evidence_ids)row.append(citation(id));
    report.append(row);
  }
  const takeaways=sections.map(([,items])=>items.find(f=>f!==first||direct)).filter(Boolean);
  if(takeaways.length){
    report.append(uiNode('h3','Key takeaways'));const ul=uiNode('ul');
    for(const item of takeaways){
      const li=uiNode('li',readable(item));
      for(const id of item.evidence_ids)li.append(citation(id));
      ul.append(li);
    }
    report.append(ul);
  }
  for(const [domain,items] of sections) {
    const body=uiNode('div');
    if(!items.length)body.append(uiNode('p','No validated findings available for this domain.'));
    for(const finding of items){
      const p=uiNode('p',(finding.origin==='groq'?'Model selection · ':'Rule-based · ')+readable(finding));body.append(p);
      for(const id of finding.evidence_ids)body.append(citation(id));
    }
    const section=disclosure(humanLabel(domain)+' analysis',body);
    section.className='report-domain';section.open=el('research-style').value==='research';report.append(section);
  }
  const exact=developerDetails({report:data.report,direct_answer:data.direct_answer,warnings:data.warnings,analysts:data.analysts,usage:data.usage,generation_mode:data.generation_mode});exact.querySelector('summary').textContent='Developer details · validated report';report.append(exact);
  const gaps=[...data.warnings,...(data.report?.uncertainties||[]),...(data.report?.conflicting_observations||[]).map(c=>c.text),
    ...data.analysts.flatMap(a=>[...a.warnings,...a.rejected.map(r=>humanLabel(a.domain)+' · rejected finding — '+r)]),
    ...data.evidence.filter(e=>!e.available).map(e=>e.company+' '+humanLabel(e.metric)+' · '+(e.reason||'Unavailable'))];
  // Keep execution-method notes in exact details, apart from financial risks.
  const clean=gaps.filter(g=>!/^Model-selected findings are predicate-validated|^Deadline checks are cooperative/.test(g)).map(g=>String(g).replace(/\s*\(\w*(?:Error|Exception)\)/g,'')
    .replaceAll('deterministic fallback','rule-based analysis').trim());
  const warnings=[...new Set(clean.filter(Boolean))];
  researchList('research-gaps',warnings);
  const limits=el('research-gaps').closest('details');
  limits.hidden=!warnings.length;
  limits.querySelector('summary').textContent='Risks and limitations ('+warnings.length+')';
  limits.open=warnings.length>0&&warnings.length<4;
  if(warnings.length>=4)report.append(uiNode('p',warnings[0]));
  for(const [i,e] of data.evidence.entries()){
    const card=disclosure('Source '+(i+1)+' · '+e.company+' · '+humanLabel(e.metric));
    card.className='source-card';card.id='report-source-'+(i+1);
    card.append(uiNode('strong',e.available?displayValue(e.value,e.unit):'Unavailable'),uiNode('p','Reporting period · '+e.period),
      uiNode('p',e.definition),uiNode('p','Source · '+humanLabel(e.provenance.provider||e.provenance.source||e.kind)),
      uiNode('p',e.available?'Available at the research cutoff':e.reason||'Unavailable at the research cutoff'));
    for(const source of [...(e.provenance.sources||[]),e.provenance]){
      try{const url=new URL(source.source_url||source.url);if(!['http:','https:'].includes(url.protocol))continue;
        const a=uiNode('a',source.publisher||'Open original source');a.href=url.href;a.target='_blank';a.rel='noopener noreferrer';card.append(a);}catch{}
    }
    card.append(developerDetails(e));evidenceRoot.append(card);
  }

}
