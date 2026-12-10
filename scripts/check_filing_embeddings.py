"""Explicit real-model offline acceptance and CPU measurement (no downloads)."""
import argparse
import json
from time import perf_counter
from backend.filings.embeddings import LocalEmbedder, MODEL_VERSION


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory', required=True)
    parser.add_argument('--output')
    args = parser.parse_args()
    started = perf_counter()
    model = LocalEmbedder(args.directory)
    loaded = perf_counter() - started
    documents = ['The fictional issuer manufactures sensors for industrial customers.',
                 'The fictional issuer faces concentration risk from its sole supplier.'] * 8
    started = perf_counter()
    vectors = model.encode(documents)
    document_seconds = perf_counter() - started
    started = perf_counter()
    query = model.encode(['What supplier concentration risks are reported?'], query=True)[0]
    query_seconds = perf_counter() - started
    import numpy as np
    assert len(query) == 384 and np.allclose(np.linalg.norm(vectors, axis=1), 1, atol=1e-5)
    assert np.dot(query, vectors[1]) > np.dot(query, vectors[0])
    from backend.filings.parsing import parse_html,chunk_document,PinnedTokenizer,verify_excerpt
    document = parse_html(('<h1>Item 1. Business</h1><p>'+('Industrial-sensor calibration caf\u00e9 services. '*250)+'</p>').encode())
    chunks = chunk_document(document,'synthetic-acceptance','DEMO',PinnedTokenizer(args.directory))
    assert len(chunks)>1 and all(chunk.token_count<=384 for chunk in chunks)
    assert all(verify_excerpt(document,chunk) for chunk in chunks)
    model.encode([chunk.original_text for chunk in chunks[:32]])
    import resource
    report = {'model_version': MODEL_VERSION, 'dimension': 384, 'documents': len(documents),
              'load_seconds': loaded, 'document_seconds': document_seconds,
              'documents_per_second': len(documents)/document_seconds,
              'query_seconds': query_seconds, 'peak_process_rss_kib_linux': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              'runtime': 'CPU, two inference threads; short synthetic inputs; single run, not a benchmark',
              'offline': True}
    report['real_tokenizer_chunk_checks'] = len(chunks)
    output = json.dumps(report, indent=2) + '\n'
    print(output)
    if args.output:
        from pathlib import Path
        Path(args.output).write_text(output)


if __name__ == '__main__':
    main()
