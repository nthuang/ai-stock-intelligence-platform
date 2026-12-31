/* The overview reads the same stored observations as the detailed workspaces. */
function showQuoteArchive(id,data){
  const box=el(id);box.replaceChildren();
  const s=data?.quote_status, old=data?.last_known;
  if(!s)return;
  const phase=s.phase==='open'?'Market open':'Market closed';
  const eligible=s.eligible&&data.market_snapshot;
  box.append(uiNode('p',[phase,'Latest completed session '+(s.expected||'unknown'),
    eligible?'Current eligible quote':s.freshness==='unavailable'?'Quote unavailable':
    s.freshness==='stale'?'Stale quote · Refresh required':'Refresh required',
    s.expired?'24-hour cache expired':'',eligible?data.earnings_basis:''].filter(Boolean).join(' · '),'note'));
  if(!old)return;
  const panel=uiNode('section',null,'snapshot quote-archive');
  const utc=value=>new Date(value).toISOString().slice(0,16).replace('T',' ')+' UTC';
  panel.append(uiNode('h3','Last-known valuation · Historical reference only'),
    uiNode('p',displayValue(old.price,old.currency)+' · Price observed '+utc(s.quote)),
    uiNode('p',old.earnings_basis+' · '+old.period_start+' to '+old.period_end));
  const list=uiNode('dl');
  for(const [key,value] of Object.entries(old.values)){
    list.append(uiNode('dt',key==='trailing_pe'?'P/E':key==='ev_revenue'?'EV / revenue':humanLabel(key)),
                uiNode('dd',displayValue(value,key==='market_cap'?old.currency:'ratio')));
  }
  panel.append(list,uiNode('small','Yahoo Finance · Retrieved '+utc(s.retrieved)+
    ' · '+Number(old.shares).toLocaleString('en-US')+' shares at retrieval. Excluded from current screening and valuation.'));
  box.append(disclosure('Last-known valuation · '+utc(s.quote),panel));
}
const ObservatoryOverview = (() => {
  let records=[], health={}, ticker='', sessions=63, risks=null;
  const financials=new Map(), technicals=new Map(), news=new Map();
  function inspect(range){
    const svg=el('overview-chart').querySelector('svg'), output=el('price-inspector');
    output.textContent='';
    if(!svg)return;
    let index=range.length-1;
    const marker=document.createElementNS(svg.namespaceURI,'line');
    marker.setAttribute('stroke','#d7ece6');marker.setAttribute('y1','15%');marker.setAttribute('y2','80%');
    svg.append(marker);svg.setAttribute('tabindex','0');svg.setAttribute('role','slider');
    svg.setAttribute('aria-valuemin','1');svg.setAttribute('aria-valuemax',range.length);
    const width=svg.viewBox.baseVal.width;
    function move(i){
      index=Math.min(range.length-1,Math.max(0,i));
      const row=range[index],x=45+index*(width-90)/Math.max(1,range.length-1);
      marker.setAttribute('x1',x);marker.setAttribute('x2',x);
      output.textContent=row.Date.slice(0,10)+' · Close '+displayValue(row.Close,'USD');
      svg.setAttribute('aria-valuenow',index+1);svg.setAttribute('aria-valuetext',output.textContent);
    }
    move(index);
    svg.onpointermove=e=>{
      const point=new DOMPoint(e.clientX,e.clientY).matrixTransform(svg.getScreenCTM().inverse());
      move(Math.round((point.x-45)/(width-90)*(range.length-1)));
    };
    svg.onkeydown=e=>{
      const pos={ArrowLeft:index-1,ArrowDown:index-1,ArrowRight:index+1,ArrowUp:index+1,Home:0,End:range.length-1};
      if(Object.hasOwn(pos,e.key)){e.preventDefault();move(pos[e.key]);}
    };
  }
  function show() {
    if(!ticker || !records.length) return;
    const rows=records.filter(row=>row.Ticker===ticker);
    const last=rows.at(-1), financial=financials.get(ticker), tech=technicals.get(ticker);
    const risk=risks?.stocks.find(r=>r.ticker===ticker);
    const metric=key=>financial?.metrics?.[key];
    const read=key=>displayValue(metric(key)?.value,metric(key)?.unit);
    el('overview-symbol').textContent=ticker;
    el('overview-company').textContent=companies[ticker]||ticker;
    el('overview-price').textContent=last?.Close==null?'Unavailable':new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'}).format(last.Close);
    const change=last?.['Daily Return %'];
    el('overview-change').textContent=change==null?'Daily change unavailable':(change>=0?'+':'')+number(change)+'% last session';
    el('overview-change').className=change<0?'negative':'positive';
    el('price-date').textContent=last?'Closing price · '+last.Date.slice(0,10)+(health.stale?' · Stored data is stale':health.mode==='demo'?' · Offline data':''):'No stored price history';
    const range=sessions?rows.slice(-sessions):rows;
    const chartKey=[ticker,sessions,rows.length,last?.Date,last?.Close].join('/');
    if(el('overview-chart').dataset.key!==chartKey){
      el('overview-chart').dataset.key=chartKey;
      el('overview-chart').replaceChildren();
      if(range.length)chart('overview-chart',[{name:ticker+' closing price in USD',color:'#73dbbb',values:range.map(r=>r.Close)}],range.map(r=>r.Date));
      inspect(range);
    }
    el('overview-period').textContent=financial?.period_end?'Fiscal year ended '+financial.period_end+(financial.market_snapshot?.quote_utc?' · Valuation price dated '+financial.market_snapshot.quote_utc.slice(0,10):''):'Reporting period unavailable';
    showQuoteArchive('overview-quote',financial);
    const list=el('overview-metrics');list.replaceChildren();
    for(const key of ['revenue','revenue_growth_yoy','net_margin','eps_diluted','free_cash_flow','roe','market_cap','trailing_pe']){
      if(['market_cap','trailing_pe'].includes(key)&&metric(key)?.value==null){
        const old=financial?.last_known?.values?.[key], stamp=financial?.quote_status?.quote;
        list.append(uiNode('dt',key==='market_cap'?'Market cap':'P/E'),uiNode('dd',old!=null&&stamp?
          displayValue(old,key==='market_cap'?'USD':'ratio')+' · Last known '+stamp.slice(0,10):'Unavailable'));
        continue;
      }
      const term=uiNode('dt',humanLabel(key)), def=uiNode('dd',read(key));
      const detail=metric(key)?.reason||[metric(key)?.definition,key==='trailing_pe'?financial?.earnings_basis:null].filter(Boolean).join(' ');
      if(detail){const source=disclosure(humanLabel(key),uiNode('p',detail));term.append(source);term.firstChild.remove();}
      list.append(term,def);
    }
    const lo=tech?.latest?.low_52w,hi=tech?.latest?.high_52w;
    list.append(uiNode('dt','52-week range'),uiNode('dd',lo!=null&&hi!=null?number(lo)+' – '+number(hi):'Unavailable'));
    const ret=range.length>1&&range[0].Close>0&&last?.Close!=null?(last.Close/range[0].Close-1)*100:null;
    list.append(uiNode('dt','Price return · selected range'),uiNode('dd',displayValue(ret,'%')));
    const headlines=news.get(ticker);
    const observations=[
      ['technical','Technical conditions',humanLabel(tech?.analysis?.trend_structure||'Trend unavailable')+(tech?.latest?.date?' · '+tech.latest.date:'')],
      ['fundamental','Fundamental performance','Revenue growth '+read('revenue_growth_yoy')+' · Net margin '+read('net_margin')],
      ['valuation','Valuation context',metric('trailing_pe')?.value==null?(financial?.last_known?.values?.trailing_pe!=null?'Last-known fiscal-year P/E · '+displayValue(financial.last_known.values.trailing_pe,'ratio')+' · Refresh required':'P/E unavailable · Explore a hypothetical DCF'):'P/E · '+read('trailing_pe')+' · '+(financial.earnings_basis||'Basis unavailable')],
      ['news','News',headlines||'Inspect stored headline coverage'],
      ['risk','Historical risk','Annualized volatility · '+displayValue(risk?.annualized_volatility_pct,'%')+' '+(risks?.data_quality?.find(q=>q.ticker===ticker)?.warning||'')]
    ];
    const glance=el('overview-glance');glance.replaceChildren();
    for (const [route,title,summary] of observations){const a=uiNode('a');a.href='#'+route;a.append(uiNode('strong',title),uiNode('span',summary),uiNode('i','↗'));glance.append(a);}
  }
  return {
    market(data,state){records=data;health=state;el('overview-chart').dataset.key='';ticker=ticker||el('ticker').value;show();document.dispatchEvent(new Event('market-ready'));},
    risk(data){risks=data;show();},
    financial(data,params){if(!params.has('cutoff')&&params.get('period')==='annual'){financials.set(data.ticker,data);show();}},
    technical(data,params){if(params.get('market_mode')!=='strict'&&!['cutoff','end','start','synthetic'].some(k=>params.has(k))){technicals.set(data.ticker,data);show();}},
    news(ticker,summary){news.set(ticker,summary);show();},
    select(symbol){ticker=symbol;show();},
    resize(){el('overview-chart').dataset.key='';show();},
    range(value){sessions=value;show();},
    invalidate(){financials.clear();technicals.clear();news.clear();},
    hasFinancial(symbol){return financials.has(symbol);},
    hasTechnical(symbol){return technicals.has(symbol);},
    get ticker(){return ticker;}
  };
})();
