"""Pinned local CPU inference. There is deliberately no download fallback."""
from hashlib import sha256
import json
from pathlib import Path

MANIFEST = json.loads(Path(__file__).with_name('model_manifest.json').read_text())
MODEL_VERSION = sha256(json.dumps(MANIFEST, sort_keys=True).encode()).hexdigest()


class EmbeddingUnavailable(RuntimeError):
    pass


def validate_assets(directory):
    root = Path(directory)
    for name, expected in MANIFEST['artifacts'].items():
        path = root / name
        if not path.is_file() or path.stat().st_size != expected['bytes']:
            raise EmbeddingUnavailable('Pinned model assets unavailable; run explicit setup')
        digest = sha256()
        with path.open('rb') as source:
            for block in iter(lambda: source.read(1024 * 1024), b''):
                digest.update(block)
        if digest.hexdigest() != expected['sha256']:
            raise EmbeddingUnavailable('Model artifact hash mismatch')
    return root


class LocalEmbedder:
    """At most 32 texts per call; one CPU session, two inference threads.

    Reject overlength inputs instead of silently truncating evidence. The chunker
    uses this same tokenizer and leaves room for special tokens. Queries get the
    model-card instruction; document text gets no prefix.
    """
    version = MODEL_VERSION
    dimension = MANIFEST['dimension']
    manifest = MANIFEST

    def __init__(self, directory):
        root = validate_assets(directory)
        try:
            import onnxruntime as ort
            from tokenizers import Tokenizer
        except ImportError:
            raise EmbeddingUnavailable('Install the optional hash-locked embedding profile') from None
        if ort.__version__ != '1.32.0':
            raise EmbeddingUnavailable('Embedding runtime differs from pinned methodology')
        import tokenizers
        if tokenizers.__version__ != '0.23.3':
            raise EmbeddingUnavailable('Tokenizer runtime differs from pinned methodology')
        self.tokenizer = Tokenizer.from_file(str(root / 'tokenizer.json'))
        self.tokenizer.no_truncation()
        self.tokenizer.no_padding()
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        options.inter_op_num_threads = 1
        self.session = ort.InferenceSession(str(root / 'onnx/model.onnx'),
            sess_options=options, providers=['CPUExecutionProvider'])

    def count_tokens(self, text):
        return len(self.tokenizer.encode(text, add_special_tokens=False).ids)

    def encode(self, texts, *, query=False):
        import numpy as np
        if not 1 <= len(texts) <= 32 or any(not isinstance(t, str) or not t.strip() or len(t) > 20000 for t in texts):
            raise ValueError('Supply 1–32 nonblank bounded texts')
        prefix = MANIFEST['query_prefix'] if query else MANIFEST['document_prefix']
        encoded = self.tokenizer.encode_batch([prefix + text for text in texts])
        if any(len(item.ids) > MANIFEST['max_tokens'] for item in encoded):
            raise ValueError('Text exceeds pinned model token limit')
        width = max(len(item.ids) for item in encoded)
        inputs = {'input_ids': np.asarray([item.ids + [0] * (width-len(item.ids)) for item in encoded], dtype=np.int64),
                  'attention_mask': np.asarray([[1] * len(item.ids) + [0] * (width-len(item.ids)) for item in encoded], dtype=np.int64),
                  'token_type_ids': np.zeros((len(texts), width), dtype=np.int64)}
        inputs = {item.name: inputs[item.name] for item in self.session.get_inputs()}
        vectors = self.session.run(None, inputs)[0][:, 0, :]
        if vectors.shape != (len(texts), self.dimension) or not np.isfinite(vectors).all():
            raise EmbeddingUnavailable('Invalid model output')
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        if (norms <= 0).any():
            raise EmbeddingUnavailable('Invalid zero embedding')
        return (vectors / norms).tolist()
