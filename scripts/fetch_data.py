from pathlib import Path
from datetime import datetime, timezone, timedelta
import os

import pandas as pd
import numpy as np
def require_downloader(*args, **kwargs):
    raise RuntimeError('Use the authenticated metered price refresh or an explicit pilot downloader')

from dotenv import load_dotenv
from sqlalchemy import create_engine, select, text, tuple_
from sqlalchemy.dialects.postgresql import insert
from backend.models import StockPrice, StockObservation, PriceHistoryState


TICKERS = ["AAPL", "MSFT", "NVDA", "TSLA", "AMZN"]
PERIOD = "2y"
INTERVAL = "1d"

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"

env_path = BASE_DIR / ".env"
load_dotenv(dotenv_path=env_path)

DATABASE_URL = os.getenv("DATABASE_URL")
engine = create_engine(DATABASE_URL) if DATABASE_URL else None


def ensure_directories() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)


def fetch_ticker_data(ticker: str, period: str = PERIOD, interval: str = INTERVAL, *, downloader=None) -> pd.DataFrame:
    fetch_started = datetime.now(timezone.utc)
    stored, state = pd.DataFrame(), None
    if engine is not None and period == PERIOD and interval == INTERVAL:
        with engine.connect() as connection:
            state = connection.execute(select(PriceHistoryState.__table__).where(
                PriceHistoryState.ticker == ticker)).mappings().first()
            if state:
                prices, observations = StockPrice.__table__, StockObservation.__table__
                stored = pd.DataFrame(connection.execute(select(prices, observations.c.observed_at).outerjoin(
                    observations, (prices.c.date == observations.c.date) & (prices.c.ticker == observations.c.ticker))
                    .where(prices.c.ticker == ticker, prices.c.date >= state['coverage_start'])
                    .order_by(prices.c.date)).mappings().all())
    backfilled = pd.Timestamp(state['backfilled_at']) if state else None
    if backfilled is not None:
        backfilled = backfilled.tz_localize('UTC') if backfilled.tzinfo is None else backfilled.tz_convert('UTC')
    full = not state or stored.empty or fetch_started - backfilled >= timedelta(days=30)
    def download(full_history):
        window = {'period': period} if full_history else {'start': (pd.Timestamp(stored.date.max()) - timedelta(days=7)).date().isoformat()}
        result = (downloader or require_downloader)(ticker, **window, interval=interval, auto_adjust=False,
                             actions=True, progress=False, threads=False, timeout=10)
        if isinstance(result.columns, pd.MultiIndex):
            result.columns = result.columns.get_level_values(0)
        return result.reset_index()
    df = download(full)
    if not full and not df.empty:
        overlap = stored.merge(df, left_on='date', right_on='Date')
        # A changed historical OHLC/volume basis (including splits) requires
        # a coherent replacement window; never join pre/post split histories.
        prior = overlap[overlap.date < stored.date.max()]
        revised = any(not np.allclose(prior[old], prior[new], rtol=1e-7, atol=1e-7, equal_nan=True)
                      for old, new in [('open', 'Open'), ('high', 'High'), ('low', 'Low'), ('close', 'Close'), ('volume', 'Volume')])
        split = ('Stock Splits' in df and (df['Stock Splits'].fillna(0).ne(0) &
                 (pd.to_datetime(df['Date']).dt.date > backfilled.date())).any())
        if revised or split:
            df, full = download(True), True

    if df.empty:
        raise ValueError(f"No data returned for ticker: {ticker}")


    if isinstance(df.columns, pd.MultiIndex):
        df.columns = [col[0] if isinstance(col, tuple) else col for col in df.columns]

    required_cols = ["Date", "Open", "High", "Low", "Close", "Volume"]
    missing = [col for col in required_cols if col not in df.columns]
    if missing:
        raise ValueError(f"Missing expected columns for {ticker}: {missing}")

    df = df[required_cols].copy()
    df["Ticker"] = ticker
    numeric = df[['Open', 'High', 'Low', 'Close', 'Volume']]
    if (not np.isfinite(numeric.to_numpy(dtype=float)).all() or
        (numeric[['Open', 'High', 'Low', 'Close']] <= 0).any().any() or
        (numeric.Volume < 0).any() or (numeric.High < numeric[['Open', 'Close', 'Low']].max(axis=1)).any() or
        (numeric.Low > numeric[['Open', 'Close']].min(axis=1)).any()):
        raise ValueError(f'Invalid OHLCV returned for {ticker}')
    df = df.dropna(subset=["Date", "Open", "High", "Low", "Close", "Volume"])
    df['Observed At'] = fetch_started
    if full:
        df['Backfill At'] = fetch_started
        df['Coverage Start'] = df.Date.min()
    elif not stored.empty:
        previous = stored.rename(columns={'date': 'Date', 'ticker': 'Ticker', 'open': 'Open', 'high': 'High',
            'low': 'Low', 'close': 'Close', 'volume': 'Volume', 'observed_at': 'Observed At'})
        previous = previous[previous.Date < df.Date.min()]
        previous = previous[df.columns].copy()
        previous['Context Only'] = True
        df['Context Only'] = False
        previous['Observed At'] = pd.to_datetime(previous['Observed At'], utc=True)
        df['Observed At'] = pd.to_datetime(df['Observed At'], utc=True)
        if not previous.empty:
            df = pd.concat([previous, df], ignore_index=True)
    return df


def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    df = df.sort_values(["Ticker", "Date"]).copy()

    df["Daily Return %"] = (
        df.groupby("Ticker", sort=False)["Close"]
        .pct_change(fill_method=None)
        .mul(100)
    )
    df["MA_7"] = df.groupby("Ticker")["Close"].transform(lambda s: s.rolling(7).mean())
    df["MA_30"] = df.groupby("Ticker")["Close"].transform(lambda s: s.rolling(30).mean())
    df["Volatility_7"] = df.groupby("Ticker")["Daily Return %"].transform(lambda s: s.rolling(7).std())

    df["Signal"] = "NORMAL"
    df.loc[df["Daily Return %"] > 3, "Signal"] = "BIG_GAIN"
    df.loc[df["Daily Return %"] < -3, "Signal"] = "BIG_DROP"
    df.loc[df["Daily Return %"].isna(), "Signal"] = None

    return df


def save_raw_data(df: pd.DataFrame) -> Path:
    today = datetime.now().strftime("%Y-%m-%d")
    output_path = RAW_DIR / f"stocks_raw_{today}.csv"
    df.to_csv(output_path, index=False)
    return output_path


def save_processed_data(df: pd.DataFrame) -> Path:
    output_path = PROCESSED_DIR / "stocks_live_processed.csv"
    df.to_csv(output_path, index=False)
    return output_path


def prepare_db_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    db_df = df.rename(
        columns={
            "Date": "date",
            "Ticker": "ticker",
            "Open": "open",
            "High": "high",
            "Low": "low",
            "Close": "close",
            "Volume": "volume",
            "Daily Return %": "daily_return_pct",
            "MA_7": "ma_7",
            "MA_30": "ma_30",
            "Volatility_7": "volatility_7",
            "Signal": "signal",
        }
    ).copy()

    ordered_columns = [
        "date",
        "ticker",
        "open",
        "high",
        "low",
        "close",
        "volume",
        "daily_return_pct",
        "ma_7",
        "ma_30",
        "volatility_7",
        "signal",
    ]

    db_df = db_df[ordered_columns].replace([float("inf"), float("-inf")], pd.NA)
    db_df = db_df.dropna(subset=["date", "ticker", "open", "high", "low", "close", "volume"])
    if db_df.empty:
        raise ValueError("No complete stock rows available for PostgreSQL")
    if db_df.duplicated(["date", "ticker"]).any():
        raise ValueError("Duplicate date/ticker rows in ingestion batch")
    if (db_df[["open", "high", "low", "close"]] <= 0).any().any():
        raise ValueError("Prices must be positive")
    if (db_df["volume"] < 0).any():
        raise ValueError("Volume must be nonnegative")
    return db_df


def upsert_to_postgres(df: pd.DataFrame, *, target_engine=None) -> None:
    database = target_engine if target_engine is not None else engine
    if database is None:
        raise RuntimeError("DATABASE_URL is not set in .env")

    if 'Context Only' in df:
        df = df.loc[~df['Context Only'].fillna(False).astype(bool)].copy()
    db_df = prepare_db_dataframe(df)

    # Serialize writers and reject delayed batches before changing either table.
    records = db_df.astype(object).where(pd.notna(db_df), None).to_dict("records")
    with database.begin() as connection:
        connection.execute(text("SET LOCAL lock_timeout = '10s'"))
        connection.execute(text('SELECT pg_advisory_xact_lock(73190421)'))
        if 'Observed At' in df.columns:
            incoming = {(row['Date'], row['Ticker']): pd.Timestamp(row['Observed At'])
                        for row in df.loc[db_df.index].to_dict('records')}
            if any(pd.isna(value) or value.tzinfo is None for value in incoming.values()):
                raise ValueError('Observation timestamps must be timezone-aware')
            table = StockObservation.__table__
            existing = connection.execute(select(table).where(
                tuple_(table.c.date, table.c.ticker).in_(list(incoming)))).mappings()
            if any(pd.Timestamp(row['observed_at']) > incoming[(row['date'], row['ticker'])]
                   for row in existing):
                raise ValueError('Older ingestion batch cannot overwrite newer observations')
        if 'Backfill At' in df:
            for ticker, group in df.dropna(subset=['Backfill At']).groupby('Ticker'):
                statement = insert(PriceHistoryState.__table__).values(ticker=ticker,
                    backfilled_at=group['Backfill At'].max(), coverage_start=group['Coverage Start'].min())
                connection.execute(statement.on_conflict_do_update(index_elements=['ticker'], set_={
                    'backfilled_at': statement.excluded.backfilled_at, 'coverage_start': statement.excluded.coverage_start}))
        for offset in range(0, len(records), 1000):
            statement = insert(StockPrice.__table__).values(records[offset:offset + 1000])
            statement = statement.on_conflict_do_update(
                index_elements=["date", "ticker"],
                set_={column: getattr(statement.excluded, column)
                      for column in db_df.columns if column not in {"date", "ticker"}},
            )
            connection.execute(statement)
        if 'Observed At' in df.columns:
            observations = [{'date': row['Date'], 'ticker': row['Ticker'], 'observed_at': row['Observed At']}
                            for row in df.loc[db_df.index].to_dict('records')]
            for offset in range(0, len(observations), 1000):
                statement = insert(StockObservation.__table__).values(observations[offset:offset + 1000])
                connection.execute(statement.on_conflict_do_update(
                    index_elements=['date', 'ticker'],
                    set_={'observed_at': statement.excluded.observed_at}))


def main(tickers=None) -> None:
    ensure_directories()
    tickers = TICKERS if tickers is None else tickers

    all_frames = []

    for ticker in tickers:
        try:
            print(f"Fetching {ticker}...")
            ticker_df = fetch_ticker_data(ticker)
            all_frames.append(ticker_df)
        except Exception as exc:
            print(f"Failed to fetch {ticker}: {exc}")

    if len(all_frames) != len(tickers):
        raise RuntimeError("Incomplete ticker batch; database and snapshots were not updated")
    if len({frame['Date'].max() for frame in all_frames}) != 1:
        raise ValueError('Provider returned inconsistent latest sessions')

    raw_df = pd.concat(all_frames, ignore_index=True)
    processed_df = add_indicators(raw_df)

    upsert_to_postgres(processed_df)
    raw_path = save_raw_data(raw_df)
    processed_path = save_processed_data(processed_df)

    print("\nDone.")
    print(f"Raw data saved to: {raw_path}")
    print(f"Processed data saved to: {processed_path}")
    print("Data upserted to PostgreSQL table: stock_prices")
    print("\nPreview:")
    print(processed_df.tail(10))


if __name__ == "__main__":
    from backend.universe import ingestion_tickers
    main(ingestion_tickers(engine))
