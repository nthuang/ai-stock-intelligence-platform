"""Read-only, escaped HTML review packets; never supplies human judgments."""
import argparse
from hashlib import sha256
from html import escape
import json
from pathlib import Path


def export(directory):
    root=Path('data/evaluation')
    frozen=root/'filings-v2.json'
    assert sha256(frozen.read_bytes()).hexdigest()==(root/'filings-v2.sha256').read_text().strip()
    review=json.loads((root/'filings-v2-review.json').read_text())
    assert review['dataset_sha256']==sha256(frozen.read_bytes()).hexdigest()
    sentiment=json.loads((root/'sentiment-v1.json').read_text())
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
    def packet(name,rows):
        destination=directory/name
        if destination.exists():raise ValueError('Refusing to overwrite existing review packet')
        body=['<!doctype html><meta charset="utf-8"><title>Independent review packet</title>',
            '<style>body{font:17px system-ui;max-width:1000px;margin:2rem auto;padding:1rem}details{padding:1rem;border:1px solid #aaa;margin:1rem 0}dd{white-space:pre-wrap;overflow-wrap:anywhere}dt{font-weight:bold}</style>',
            '<h1>Independent review — pending</h1><p>Read-only packet. Proposed grades are not human approvals. Review in batches of 20. Record decisions only in the designated review JSON; leave uncertain cases pending. No automatic submission.</p>']
        for index,row in enumerate(rows):
            if index%20==0:body.append(f'<h2>Batch {index//20+1}</h2>')
            body.append(f'<details><summary>{index+1}. {escape(str(row["id"]))}</summary><dl>')
            for key,value in row.items():body.append(f'<dt>{escape(key)}</dt><dd>{escape(str(value if value is not None else "PENDING"))}</dd>')
            body.append('</dl></details>')
        destination.write_text('\n'.join(body),encoding='utf-8')
    packet('filings.html',review['judgments'])
    packet('sentiment.html',[{**case,'human_label':None,'review_status':'pending','reviewer':'','reviewer_notes':''} for case in sentiment['cases']])
    return {'filing_judgments':len(review['judgments']),'sentiment_cases':len(sentiment['cases']),'human_approval_written':False}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output-directory',required=True)
    print(json.dumps(export(parser.parse_args().output_directory)))
