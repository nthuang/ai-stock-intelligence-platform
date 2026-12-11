"""Real pinned local inference on original fictional fixtures; no independent-review claim."""
import argparse,json,resource,statistics
from pathlib import Path
from time import perf_counter
from backend.sentiment.inference import LocalSentiment,MODEL_VERSION


def evaluate(directory):
    fixture=json.loads(Path('data/evaluation/sentiment-v1.json').read_text())
    started=perf_counter();model=LocalSentiment(directory);loaded=perf_counter()-started
    predictions=[];latencies=[];labels=['negative','neutral','positive']
    for case in fixture['cases']:
        started=perf_counter();output=model.classify([case['text']])[0];latencies.append(perf_counter()-started)
        predictions.append({'id':case['id'],'output':output})
    confusion={label:{prediction:0 for prediction in [*labels,'abstained']} for label in labels}
    for case,result in zip(fixture['cases'],predictions):confusion[case['label']][result['output']['label']]+=1
    per_class={}
    for label in labels:
        tp=confusion[label][label];actual=sum(confusion[label].values());predicted=sum(row[label] for row in confusion.values())
        precision=tp/predicted if predicted else 0;recall=tp/actual if actual else 0
        per_class[label]={'precision':precision,'recall':recall,'f1':2*precision*recall/(precision+recall) if precision+recall else 0,'support':actual}
    return {'model_version':MODEL_VERSION,'fixture_version':fixture['version'],'review_status':fixture['review_status'],
        'dataset_license':fixture['license'],'samples':len(predictions),'accuracy':sum(confusion[k][k] for k in labels)/len(predictions),
        'macro_precision':statistics.mean(v['precision'] for v in per_class.values()),
        'macro_recall':statistics.mean(v['recall'] for v in per_class.values()),'macro_f1':statistics.mean(v['f1'] for v in per_class.values()),
        'per_class':per_class,'confusion_matrix':confusion,'predictions':predictions,
        'load_seconds':loaded,'mean_single_input_seconds':statistics.mean(latencies),'max_single_input_seconds':max(latencies),
        'peak_process_rss_kib_linux':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        'limitations':['Proposed authored labels, not independent human-reviewed ground truth or production accuracy.',
            'Small challenge set, no calibrated probabilities or trading-profitability evaluation.',
            'General text tone cannot assign opposite target-company implications in multi-company text.']}


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--directory',required=True);parser.add_argument('--output',required=True);args=parser.parse_args()
    report=evaluate(args.directory);Path(args.output).write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k not in ('predictions','confusion_matrix','per_class')},indent=2))


if __name__=='__main__':main()
