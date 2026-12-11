"""Load the bundled offline snapshot or refresh live data once or periodically."""
import argparse
import logging
import os
from pathlib import Path
import time

import pandas as pd

from backend.db import engine
from backend.migrations import require_current
from scripts.fetch_data import upsert_to_postgres, add_indicators
from backend.refresh import fetch_and_store as fetch_live
from backend.universe import seed

logger = logging.getLogger(__name__)
DEMO_PATH = Path(__file__).resolve().parent.parent / "data/processed/stocks_processed.csv"


def ingest(mode: str) -> None:
    require_current(engine)
    from backend.public_demo import active,seed as public_seed
    if active():
        if mode!='demo':raise RuntimeError('Public demo cannot load live data')
        public_seed(engine)
        logger.info('Verified independently generated fictional public data')
        return
    seed(engine)
    if mode == "demo":
        frame = pd.read_csv(DEMO_PATH)
        frame["Date"] = pd.to_datetime(frame["Date"])
        upsert_to_postgres(frame)
        benchmark_path = DEMO_PATH.with_name('benchmarks_demo.csv')
        if benchmark_path.exists():
            benchmarks = pd.read_csv(benchmark_path)
            benchmarks['Date'] = pd.to_datetime(benchmarks['Date'])
            upsert_to_postgres(add_indicators(benchmarks))
        from backend.financial_demo import seed as seed_financial_demo
        seed_financial_demo(engine)
        from backend.sentiment.demo import seed as seed_sentiment
        seed_sentiment(engine)
        logger.info("Loaded %d historical demo rows (latest %s)", len(frame), frame["Date"].max())
    else:
        fetch_live()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=["demo", "live"], default=os.getenv("DATA_MODE", "live"))
    parser.add_argument("--interval-seconds", type=int, default=0)
    args = parser.parse_args()
    if args.interval_seconds < 0:
        parser.error("interval-seconds must be nonnegative")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    while True:
        try:
            ingest(args.mode)
        except Exception as exc:
            logger.error("Ingestion failed: %s", type(exc).__name__)
            if not args.interval_seconds:
                raise
        if not args.interval_seconds:
            break
        time.sleep(args.interval_seconds)


if __name__ == "__main__":
    main()
