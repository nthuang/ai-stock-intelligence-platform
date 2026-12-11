"""Fictional persisted timeline and fixture labels, separate from real inference."""
from datetime import datetime,timedelta,timezone
from backend import news
from backend.sentiment.observations import record
from backend.sentiment.service import classify,FIXTURE_VERSION


class FixtureClassifier:
    version=FIXTURE_VERSION
    def classify(self,texts):
        result=[]
        for text in texts:
            label='negative' if 'fell' in text else 'positive' if 'increased' in text else 'neutral'
            result.append({'label':label,'scores':{k:1. if k==label else 0. for k in ('negative','neutral','positive')},
                'analyzed_text':text,'truncated':False})
        return result


def seed(engine):
    import os
    if os.getenv('DATA_MODE')!='demo':raise ValueError('Fictional sentiment requires offline demo mode')
    token=news.company_context.set({'DEMO':'DEMO Learning Company'})
    try:
        for index,title in enumerate(['DEMO revenue increased and profit increased','DEMO profit fell after factory disruption',
            'DEMO announces annual meeting','DEMO earnings increased after product launch','DEMO revenue fell and guidance fell']):
            stamp=datetime(2026,6,22,14,tzinfo=timezone.utc)+timedelta(days=index)
            record(engine,'DEMO',[{'title':title,'content':'Fictional educational headline and excerpt, not a real financial report.',
                'url':f'https://example.invalid/fictional/{index}','published_date':stamp.isoformat(),
                'retrieval_provider':'synthetic_fixture'}],observed_at=stamp+timedelta(minutes=10),synthetic=True)
            classify(engine,FixtureClassifier(),now=stamp+timedelta(minutes=11),synthetic=True)
    finally:news.company_context.reset(token)
