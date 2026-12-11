"""Explicit real-model CPU integrity acceptance; no downloads or remote inference."""
import argparse,json,math,resource
from pathlib import Path
from time import perf_counter
from backend.sentiment.inference import LocalSentiment,MODEL_VERSION


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--directory',required=True);parser.add_argument('--output');args=parser.parse_args()
    started=perf_counter();model=LocalSentiment(args.directory);load=perf_counter()-started
    texts=['Revenue rose and profit increased.','The company reported a sharp decline in earnings.','The company scheduled its annual meeting.']
    started=perf_counter();results=model.classify(texts);elapsed=perf_counter()-started
    assert [r['label'] for r in results]==['positive','negative','neutral']
    assert all(abs(sum(r['scores'].values())-1)<1e-6 and all(math.isfinite(v) for v in r['scores'].values()) for r in results)
    truncated=model.classify(['Revenue rose. '*125])[0]
    assert truncated['truncated'] and truncated['input_tokens']==256 and truncated['original_tokens']>256
    try:model.classify([''])
    except ValueError:pass
    else:raise AssertionError('Blank inference input accepted')
    report={'model_version':MODEL_VERSION,'offline':True,'load_seconds':load,'three_input_seconds':elapsed,
        'label_mapping_checks':3,'truncation_checked':True,'peak_process_rss_kib_linux':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        'limitation':'Integrity examples and resource measurement, not independent production accuracy or calibration.'}
    if args.output:Path(args.output).write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))


if __name__=='__main__':main()
