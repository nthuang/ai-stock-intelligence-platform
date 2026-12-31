"""Offline companion to the December 29 reader. Verify only. Never emit plaintext."""
import base64
import hashlib
import json
from pathlib import Path
import sys

from cryptography.hazmat.primitives.ciphers.aead import AESGCM


PINS = {
    'portable': 'c68352c51030a90821e733f48cbf94efd6640bed3c982437f5eccb4f4a4d241e',
    'equity-reconciled-20261230': 'c1f0233802a968404fd24e43ad61236e2b8691f88f3e3a0cd2ab3de7873638ee',
    'sec-reconciled-20261230': 'c7370ceb0de11fec971ae12dd10c4434c9820017818496d20f021e5d975e1874',
    'market-proposal-20261230': 'ffee6ae9ee5b4d29fca0bba7b19a8ce26309fbd1de7ec85202a69e61889a5cf9',
    'sec-proposal': 'b39fb58cb69f6991ee7f7c621199f9a987bd0f4060858e8d1f2525f92932d5bc',
}


def verify(root, unlock):
    def decrypt(name, cipher, context):
        path = root / (name + '.gcm')
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != PINS[name]:
            raise ValueError
        if (root / (path.name + '.sha256')).read_text().split() != [PINS[name], path.name]:
            raise ValueError
        return cipher.decrypt(data[:12], data[12:], context)

    package = json.loads(decrypt('portable', AESGCM(unlock), b'MO-recovery-v1'))
    archive = AESGCM(base64.b64decode(package['key'], validate=True))
    for name in PINS:
        if name != 'portable':
            decrypt(name, archive, name.encode('ascii'))


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit('Supply the archive directory and path to the separate unlock file.')
    try:
        verify(Path(sys.argv[1]), Path(sys.argv[2]).read_bytes())
    except Exception:
        raise SystemExit('Supplement verification failed. Keep both devices protected.') from None
    print('Authenticated both reconciled archives and both approved manifests.')
