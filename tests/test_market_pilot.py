import json
from types import SimpleNamespace

import pandas as pd
import pytest
from curl_cffi.requests import Session
from scripts import market_pilot as pilot


def sample():
    return pd.DataFrame({'Adj Close':[100.,101.], 'Dividends':[0.,.25], 'Stock Splits':[0.,0.]},
                        index=pd.DatetimeIndex(['2026-01-02','2026-01-06'],name='Date'))


def test_actions_and_gaps_are_auditable():
    audit = pilot.inspect_download(sample())
    assert audit['missing_sessions'] == ['2026-01-05']
    assert audit['actions']['Dividends'] == {'2026-01-06':.25}
    assert audit['adjusted_close']['2026-01-02'] == 100.
    with pytest.raises(ValueError):
        pilot.inspect_download(pd.concat([sample(),sample()]))
    with pytest.raises(ValueError):
        pilot.inspect_download(sample().assign(Dividends=float('nan')))


@pytest.mark.parametrize('status',[403,429,302])
def test_transport_halts_and_keeps_only_safe_evidence(tmp_path,monkeypatch,status):
    calls = []
    def send(self, method, url, **kwargs):
        calls.append(kwargs)
        return SimpleNamespace(status_code=status)
    monkeypatch.setattr(Session,'request',send)
    def download(symbol, session, **kwargs):
        for _ in range(2):
            with pytest.raises(RuntimeError):
                session.get('https://query1.finance.yahoo.com/v8/finance/chart/AAPL?crumb=secret')
        return sample()
    monkeypatch.setattr(pilot.yf,'download',download)
    monkeypatch.setattr(pilot,'fetch_ticker_data',lambda ticker,downloader:downloader(ticker))
    out = tmp_path/'pilot.json'
    with pytest.raises(RuntimeError):
        pilot.run_market(None,['AAPL','MSFT'],out)
    result = json.loads(out.read_text())
    assert result['physical_attempts'] == result['logical_requests'] == len(calls) == 1
    assert result['attempts'][0]['status'] == status
    assert calls[0]['allow_redirects'] is False and calls[0]['timeout'] == 10
    assert 'secret' not in out.read_text()
    with pytest.raises(FileExistsError):
        pilot.run_market(None,['AAPL'],out)


def test_market_rejects_unapproved_symbol_before_dispatch(monkeypatch):
    monkeypatch.setattr(Session,'request',lambda *a,**kw:pytest.fail('Unexpected dispatch'))
    with pilot.MarketSession() as session:
        session.ticker='MSFT'
        with pytest.raises(RuntimeError):
            session.get('https://query1.finance.yahoo.com/v8/finance/chart/TSLA')
        assert session.attempts == []
