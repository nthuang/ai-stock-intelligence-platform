/* Presentation helpers. Source records retain their precision and identifiers. */
function uiNode(tag, text, className) {
  const node = document.createElement(tag);
  if (text != null) node.textContent = text;
  if (className) node.className = className;
  return node;
}

const metricNames = {
  groq_selected_server_rendered:'Model-assisted analysis', ttm:'Trailing 12 months',
  rsi_14:'14-session RSI', macd:'MACD', sma_50:'50-session average',
  market_cap: 'Market capitalization', trailing_pe: 'Trailing P/E', roe: 'Return on equity',
  eps_diluted: 'Diluted EPS', net_margin: 'Net profit margin', revenue_growth_yoy: 'Revenue growth',
  higher_highs_higher_lows: 'Higher highs and higher lows', deterministic_fallback: 'Rule-based analysis',
  lower_highs_lower_lows: 'Lower highs and lower lows', ev_ebitda: 'EV / EBITDA'
};

function humanLabel(value) {
  const text = String(value ?? '');
  const label = metricNames[text] || text.replaceAll('_', ' ');
  return label.charAt(0).toUpperCase() + label.slice(1);
}

function displayValue(value, unit = '') {
  if (value == null || value === '') return 'Unavailable';
  if (typeof value === 'object') return 'See source details';
  if (typeof value !== 'number') return humanLabel(value);
  if (!Number.isFinite(value)) return 'Unavailable';
  const currency = /^(USD|EUR|GBP|CAD|JPY)(?:\/share)?$/.exec(unit);
  const format = {maximumFractionDigits:2};
  if (currency) {
    Object.assign(format,{style:'currency', currency:currency[1],minimumFractionDigits:0});
    if(Math.abs(value)>=1e6) Object.assign(format,{notation:'compact',maximumFractionDigits:3});
  }
  const suffix = currency ? '' : unit==='ratio' || unit==='multiple' ? 'x' : unit==='percent' || unit==='%' ? '%' : unit ? ' '+unit : '';
  return new Intl.NumberFormat('en-US',format).format(value)+suffix;
}

function disclosure(title,...children) {
  const details=uiNode('details');
  details.append(uiNode('summary',title),...children);
  return details;
}

function developerDetails(record) {
  return disclosure('Developer details',uiNode('pre',JSON.stringify(record,null,2)));
}

function presentComparison(out,data) {
  const groups = [
    ['Financial performance','fundamental',['revenue','net_income','free_cash_flow','revenue_growth_yoy']],
    ['Profitability','fundamental',['gross_margin','operating_margin','net_margin','roe']],
    ['Valuation','fundamental',['market_cap','trailing_pe','price_to_sales','price_to_book','earnings_yield','price_to_free_cash_flow','free_cash_flow_yield','enterprise_value','ev_ebitda','ev_revenue']],
    ['Technical conditions','technical',['close','rsi_14','macd','sma_50']],
    ['Historical performance','quantitative',['cumulative_return_pct','relative_return_pp']],
    ['Risk','quantitative',['annualized_volatility_pct','beta','max_drawdown_pct']]
  ];
  for (const [title,section,keys] of groups) {
    out.append(uiNode('h3',title));
    if(title==='Valuation'){
      for(const {ticker,fundamental:f} of data.companies){
        if(f?.market_snapshot?.quote_utc) out.append(uiNode('p',[ticker,'Price dated '+f.market_snapshot.quote_utc.slice(0,10),f.earnings_basis].filter(Boolean).join(' · '),'note'));
      }
    }
    valTable(out,['Metric',...data.companies.map(c=>c.ticker)],keys.map(key=>[humanLabel(key),...data.companies.map(c=>{
      const record=c[section];
      const metric=record?.metrics?.[key];
      if(metric){
        const date=key==='market_cap' ? record.market_snapshot?.quote_utc?.slice(0,10) : record.period_end;
        return displayValue(metric.value,metric.unit)+(date?' · '+date:'');
      }
      const value=(record?.latest||record)?.[key];
      const unit=key.endsWith('_pct')?'%':key.endsWith('_pp')?'pp':'';
      return displayValue(value,unit)+(value!=null?' · '+(record?.latest?.date||record?.as_of||data.analysis_cutoff).slice(0,10):'');
    })]));
  }
}
