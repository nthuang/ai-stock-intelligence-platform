"""Explicit setup of one pinned ONNX financial text-tone classifier."""
import argparse
from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen
from backend.sentiment.inference import MANIFEST,validate_assets


def download(directory):
    root=Path(directory)
    for name,expected in MANIFEST['artifacts'].items():
        target=root/name;target.parent.mkdir(parents=True,exist_ok=True)
        if target.is_file() and target.stat().st_size==expected['bytes'] and sha256(target.read_bytes()).hexdigest()==expected['sha256']:continue
        temporary=target.with_suffix(target.suffix+'.partial')
        try:
            digest=sha256();length=0
            with urlopen(f"https://huggingface.co/{MANIFEST['model_id']}/resolve/{MANIFEST['revision']}/{name}",timeout=60) as source,temporary.open('wb') as output:
                for block in iter(lambda:source.read(1024*1024),b''):
                    length+=len(block)
                    if length>expected['bytes']:raise ValueError('Model size mismatch')
                    digest.update(block);output.write(block)
            if length!=expected['bytes'] or digest.hexdigest()!=expected['sha256']:raise ValueError('Model hash mismatch')
            temporary.replace(target)
        finally:temporary.unlink(missing_ok=True)
    validate_assets(root)


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--directory',required=True);parser.add_argument('--download',action='store_true');args=parser.parse_args()
    if args.download:download(args.directory)
    else:validate_assets(args.directory)
    print('Pinned sentiment assets verified; no inference server or provider started')


if __name__=='__main__':main()
