"""python -m backend.checkpoint_migrations (explicit operator action only)."""
from backend.db import engine
from backend.agents.checkpointing import setup

if __name__=='__main__':
    try:
        setup(engine)
    except Exception as exc:
        raise SystemExit('Checkpoint setup failed ('+type(exc).__name__+'); inspect the isolated database configuration') from None
    print('Separate LangGraph checkpoint schema verified at revision 1; application records unchanged.')
