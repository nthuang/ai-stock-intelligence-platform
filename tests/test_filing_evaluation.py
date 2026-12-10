import math
import pytest
from scripts.evaluate_filings import metrics


def test_known_retrieval_metrics_and_duplicate_penalty():
    result = metrics(['irrelevant','a','b'],['a','b'],3)
    assert result['recall']==1 and result['precision']==pytest.approx(2/3)
    assert result['reciprocal_rank']==.5
    assert result['ndcg']==pytest.approx((1/math.log2(3)+1/math.log2(4))/(1+1/math.log2(3)))
    duplicate = metrics(['a','a','b'],['a','b'],3)
    assert duplicate['recall']==1 and duplicate['precision']==pytest.approx(2/3)
    assert metrics([],['a'],5)['recall']==0


def test_synthetic_judgment_provenance_is_explicit():
    import json
    from pathlib import Path
    dataset = json.loads(Path('tests/fixtures/filing_retrieval_v1.json').read_text(encoding='utf-8'))
    assert dataset['judgment_status']=='agent_authored_requires_human_review'
    assert len(dataset['topics'])==14
    assert set(dataset['split'].values())=={'tuning','evaluation'}
    assert 'fictional' in dataset['provenance']
