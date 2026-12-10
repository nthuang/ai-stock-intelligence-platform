"""Ordinary tests never download weights or require the optional runtime."""
import json
from hashlib import sha256
import pytest
from backend.filings import embeddings
from backend.filings.infrastructure import schema_name


def test_missing_assets_fail_without_network(tmp_path, monkeypatch):
    import urllib.request
    monkeypatch.setattr(urllib.request, 'urlopen', lambda *a, **k: pytest.fail('Implicit download'))
    with pytest.raises(embeddings.EmbeddingUnavailable, match='explicit setup'):
        embeddings.LocalEmbedder(tmp_path)


def test_corrupted_assets_rejected(tmp_path, monkeypatch):
    path = tmp_path / 'model'
    path.write_bytes(b'bad')
    monkeypatch.setattr(embeddings, 'MANIFEST', {'artifacts': {'model': {'bytes': 3, 'sha256': sha256(b'yes').hexdigest()}}})
    with pytest.raises(embeddings.EmbeddingUnavailable, match='hash mismatch'):
        embeddings.validate_assets(tmp_path)


def test_manifest_pins_complete_methodology():
    manifest = embeddings.MANIFEST
    assert len(manifest['revision']) == 40 and manifest['revision'] == manifest['tokenizer_revision']
    assert manifest['dimension'] == 384 and manifest['pooling'] == 'CLS'
    assert manifest['normalization'] == 'L2' and manifest['document_prefix'] == ''
    assert len(embeddings.MODEL_VERSION) == 64
    assert all(len(asset['sha256']) == 64 for asset in manifest['artifacts'].values())


@pytest.mark.parametrize('value', ['public','pg_catalog','information_schema','bad;drop','a.b','X','x'*64])
def test_feature_schema_rejects_unsafe_identifiers(value):
    with pytest.raises(ValueError):
        schema_name(value)
