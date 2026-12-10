"""Explicit pinned-asset setup. Never imported or invoked by API startup/tests."""
import argparse
from hashlib import sha256
import os
from pathlib import Path
from urllib.request import urlopen
from backend.filings.embeddings import MANIFEST, validate_assets


def download(directory):
    root = Path(directory)
    root.mkdir(parents=True, exist_ok=True)
    for name, expected in MANIFEST['artifacts'].items():
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.is_file() and target.stat().st_size == expected['bytes'] and sha256(target.read_bytes()).hexdigest() == expected['sha256']:
            continue
        temporary = target.with_suffix(target.suffix + '.partial')
        url = f"https://huggingface.co/{MANIFEST['model_id']}/resolve/{MANIFEST['revision']}/{name}"
        try:
            digest = sha256()
            length = 0
            with urlopen(url, timeout=60) as response, temporary.open('wb') as output:
                for block in iter(lambda: response.read(1024 * 1024), b''):
                    length += len(block)
                    if length > expected['bytes']:
                        raise ValueError('Artifact size mismatch')
                    digest.update(block)
                    output.write(block)
            if length != expected['bytes'] or digest.hexdigest() != expected['sha256']:
                raise ValueError('Artifact hash mismatch')
            os.replace(temporary, target)
        finally:
            temporary.unlink(missing_ok=True)
    validate_assets(root)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory', required=True)
    parser.add_argument('--download', action='store_true', help='Explicitly permit pinned Hugging Face asset downloads')
    args = parser.parse_args()
    if args.download:
        download(args.directory)
    else:
        validate_assets(args.directory)
    print('Pinned filing embedding assets verified')


if __name__ == '__main__':
    main()
