/* The overview reads the same stored observations as the detailed workspaces. */
const ObservatoryOverview = (() => {
  let records=[], health={}, ticker='', sessions=63, risks=null;
  const financials=new Map(), technicals=new Map(), news=new Map();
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
    el('price-date').textContent=last?'Closing price · '+last.Date.slice(0,10)+(health.mode==='demo'?' · Offline data':health.stale?' · Stored data is stale':''):'No stored price history';
    const range=sessions?rows.slice(-sessions):rows;
    chart('overview-chart',[{name:ticker+' closing price in USD',color:'#73dbbb',values:range.map(r=>r.Close)}],range.map(r=>r.Date));
    el('overview-period').textContent=financial?.period_end?'Reporting period ended '+financial.period_end:'Reporting period unavailable';
    const list=el('overview-metrics');list.replaceChildren();
    for(const key of ['market_cap','trailing_pe','revenue_growth_yoy','eps_diluted','net_margin','free_cash_flow','roe']){
      const term=uiNode('dt',humanLabel(key)), def=uiNode('dd',read(key));
      const detail=metric(key)?.reason||metric(key)?.definition;
      if(detail){const source=disclosure(humanLabel(key),uiNode('p',detail));term.append(source);term.firstChild.remove();}
      list.append(term,def);
    }
    const lo=tech?.latest?.low_52w,hi=tech?.latest?.high_52w;
    list.append(uiNode('dt','52-week range'),uiNode('dd',lo!=null&&hi!=null?number(lo)+' – '+number(hi):'Unavailable'));
    const ret=range.length>1&&range[0].Close>0&&last?.Close!=null?(last.Close/range[0].Close-1)*100:null;
    list.append(uiNode('dt','Price return · selected range'),uiNode('dd',displayValue(ret,'%')));
    const headlines=news.get(ticker);
    const observations=[
      ['technical','Technical conditions',humanLabel(tech?.analysis?.trend_structure||'Trend unavailable')],
      ['fundamental','Fundamental performance','Revenue growth · '+read('revenue_growth_yoy')],
      ['valuation','Valuation context','Trailing P/E · '+read('trailing_pe')],
      ['news','News and sentiment',headlines||'Inspect stored headline coverage'],
      ['risk','Historical risk','Annualized volatility · '+displayValue(risk?.annualized_volatility_pct,'%')]
    ];
    const glance=el('overview-glance');glance.replaceChildren();
    for (const [route,title,summary] of observations){const a=uiNode('a');a.href='#'+route;a.append(uiNode('strong',title),uiNode('span',summary),uiNode('i','↗'));glance.append(a);}
  }
  return {
    market(data,state){records=data;health=state;ticker=ticker||el('ticker').value;show();document.dispatchEvent(new Event('market-ready'));},
    risk(data){risks=data;show();},
    financial(data,params){if(!params.has('cutoff')&&params.get('period')==='annual'){financials.set(data.ticker,data);show();}},
    technical(data,params){if(!['cutoff','end','start','synthetic'].some(k=>params.has(k))){technicals.set(data.ticker,data);show();}},
    news(ticker,summary){news.set(ticker,summary);show();},
    select(symbol){ticker=symbol;show();},
    range(value){sessions=value;show();},
    get ticker(){return ticker;}
  };
})();
