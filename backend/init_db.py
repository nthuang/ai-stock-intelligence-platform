"""Compatibility entry point: schema migration only, no seeding."""
from backend.db import engine
from backend.migrations import upgrade

if __name__ == '__main__':
    print(f'Database schema verified at revision {upgrade(engine)}. Run scripts.ingest to seed.')
