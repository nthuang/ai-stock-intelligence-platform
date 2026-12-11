"""Explicitly provisioned, pinned CPU classifier; no automatic download or network."""
from hashlib import sha256
import json
from pathlib import Path

MANIFEST=json.loads(Path(__file__).with_name('model_manifest.json').read_text())
MODEL_VERSION=sha256(json.dumps(MANIFEST,sort_keys=True).encode()).hexdigest()


class SentimentUnavailable(RuntimeError):pass


def validate_assets(directory):
    root=Path(directory)
    for name,expected in MANIFEST['artifacts'].items():
        path=root/name
        if not path.is_file() or path.stat().st_size!=expected['bytes']:
            raise SentimentUnavailable('Pinned sentiment assets unavailable; run explicit setup')
        digest=sha256()
        with path.open('rb') as source:
            for block in iter(lambda:source.read(1024*1024),b''):digest.update(block)
        if digest.hexdigest()!=expected['sha256']:raise SentimentUnavailable('Sentiment artifact hash mismatch')
    return root


class LocalSentiment:
    version=MODEL_VERSION
    def __init__(self,directory):
        root=validate_assets(directory)
        try:
            import onnxruntime as ort
            import tokenizers
        except ImportError:raise SentimentUnavailable('Install the optional hash-locked ONNX profile') from None
        if ort.__version__!='1.32.0' or tokenizers.__version__!='0.23.3':
            raise SentimentUnavailable('Sentiment runtime differs from pinned methodology')
        self.tokenizer=tokenizers.Tokenizer.from_file(str(root/'tokenizer.json'))
        self.tokenizer.no_truncation();self.tokenizer.no_padding()
        options=ort.SessionOptions();options.intra_op_num_threads=2;options.inter_op_num_threads=1
        self.session=ort.InferenceSession(str(root/'onnx/model_quantized.onnx'),sess_options=options,providers=['CPUExecutionProvider'])

    def classify(self,texts):
        import numpy as np
        if not 1<=len(texts)<=16 or any(not isinstance(t,str) or not t.strip() or len(t)>1802 for t in texts):
            raise ValueError('Supply one to sixteen nonblank texts of at most 1802 characters')
        encoded=self.tokenizer.encode_batch(texts);ids=[e.ids if len(e.ids)<=256 else e.ids[:255]+[2] for e in encoded]
        width=max(map(len,ids))
        inputs={'input_ids':np.asarray([v+[1]*(width-len(v)) for v in ids],dtype=np.int64),
                'attention_mask':np.asarray([[1]*len(v)+[0]*(width-len(v)) for v in ids],dtype=np.int64)}
        logits=self.session.run(None,{v.name:inputs[v.name] for v in self.session.get_inputs()})[0]
        if logits.shape!=(len(texts),3) or not np.isfinite(logits).all():raise SentimentUnavailable('Invalid classifier output')
        exponent=np.exp(logits-logits.max(axis=1,keepdims=True));scores=exponent/exponent.sum(axis=1,keepdims=True)
        results=[]
        for index,values in enumerate(scores):
            mapped={MANIFEST['labels'][str(i)]:float(v) for i,v in enumerate(values)}
            label=max(mapped,key=mapped.get);truncated=len(encoded[index].ids)>256
            results.append({'label':label if mapped[label]>=.55 else 'abstained','scores':mapped,
                'truncated':truncated,'analyzed_text':self.tokenizer.decode(ids[index],skip_special_tokens=True) if truncated else texts[index],
                'model_version':self.version,'input_tokens':len(ids[index]),'original_tokens':len(encoded[index].ids)})
        return results
