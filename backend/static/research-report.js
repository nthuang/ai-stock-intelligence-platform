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
    return finding.text.slice(0,start)+record.company+' · '+humanLabel(record.metric)+' · '+observation+finding.text.slice(end).replace('Period/session:','Period');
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
  report.append(uiNode('h2','Executive summary'));
  if(data.direct_answer?.answer)report.append(uiNode('p',data.direct_answer.answer));
  else report.append(uiNode('p',findings.length?readable(findings[0]):'No validated findings were available for this question.'));
  if(findings.length){report.append(uiNode('h3','Key takeaways'));const ul=uiNode('ul');
    for(const [,items] of sections){if(!items.length)continue;const li=uiNode('li',readable(items[0]));for(const id of items[0].evidence_ids)li.append(citation(id));ul.append(li);}report.append(ul);}
  for(const [domain,items] of sections) {
    const body=uiNode('div');
    if(!items.length)body.append(uiNode('p','No validated findings available for this domain.'));
    for(const finding of items){
      const p=uiNode('p',readable(finding));body.append(p);
      for(const id of finding.evidence_ids)body.append(citation(id));
    }
    const section=disclosure(humanLabel(domain)+' analysis',body);
    section.open=el('research-style').value==='research';report.append(section);
  }
  const exact=developerDetails({report:data.report,findings:data.analysts.flatMap(a=>a.findings||[])});exact.querySelector('summary').textContent='Developer details · validated report';report.append(exact);
  const gaps=[...data.warnings,...(data.report?.uncertainties||[]),...(data.report?.conflicting_observations||[]).map(c=>c.text),
    ...data.analysts.flatMap(a=>[...a.warnings,...a.rejected.map(r=>humanLabel(a.domain)+' · rejected finding — '+r)]),
    ...data.evidence.filter(e=>!e.available).map(e=>e.company+' '+humanLabel(e.metric)+' · '+(e.reason||'Unavailable'))];
  researchList('research-gaps',[...new Set(gaps)]);
  for(const [i,e] of data.evidence.entries()){
    const card=disclosure('Source '+(i+1)+' · '+e.company+' · '+humanLabel(e.metric));
    card.id='report-source-'+(i+1);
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
