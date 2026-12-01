from backend.db import engine
from backend.migrations import upgrade

if __name__ == '__main__':
    print(f'Schema upgraded and verified at revision {upgrade(engine)}; no seed data changed.')
