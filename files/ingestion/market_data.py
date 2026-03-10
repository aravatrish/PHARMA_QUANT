"""
ingestion/market_data.py
────────────────────────
Market data fetcher using yFinance with Parquet-based local caching.
Designed so the backend can be swapped to Polygon/Alpha Vantage later
by implementing a new class that inherits BaseMarketData.
"""

from __future__ import annotations
import logging
from abc import ABC, abstractmethod
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

from config.settings import settings

logger = logging.getLogger(__name__)


# ── Abstract base — swap provider without touching callers ────────────────────
class BaseMarketData(ABC):
    @abstractmethod
    def get_prices(self, tickers: list[str], period: str = "2y",
                   interval: str = "1d") -> pd.DataFrame:
        """Return adjusted close prices as a wide DataFrame (columns = tickers)."""

    @abstractmethod
    def get_ohlcv(self, ticker: str, period: str = "2y",
                  interval: str = "1d") -> pd.DataFrame:
        """Return OHLCV DataFrame for a single ticker."""


# ── yFinance implementation ───────────────────────────────────────────────────
class YFinanceData(BaseMarketData):
    """
    Fetches data from Yahoo Finance with a local Parquet cache.
    Cache files are refreshed if older than settings.cache_ttl_hours.
    """

    def __init__(self) -> None:
        self.cache_dir: Path = settings.cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    # ── Internal helpers ──────────────────────────────────────────────────────
    def _cache_path(self, key: str) -> Path:
        safe = key.replace("/", "_").replace(":", "_")
        return self.cache_dir / f"{safe}.parquet"

    def _is_fresh(self, path: Path) -> bool:
        if not path.exists():
            return False
        age = datetime.now() - datetime.fromtimestamp(path.stat().st_mtime)
        return age < timedelta(hours=settings.cache_ttl_hours)

    def _save(self, df: pd.DataFrame, path: Path) -> None:
        df.to_parquet(path)

    def _load(self, path: Path) -> pd.DataFrame:
        return pd.read_parquet(path)

    # ── Public API ────────────────────────────────────────────────────────────
    def get_prices(self, tickers: list[str], period: str = "2y",
                   interval: str = "1d") -> pd.DataFrame:
        """Return adjusted close prices; columns = tickers, index = date."""
        key = f"prices_{'_'.join(sorted(tickers))}_{period}_{interval}"
        path = self._cache_path(key)

        if self._is_fresh(path):
            logger.debug("Cache hit: %s", path.name)
            return self._load(path)

        logger.info("Fetching prices for %d tickers from yFinance", len(tickers))
        raw = yf.download(
            tickers=tickers,
            period=period,
            interval=interval,
            auto_adjust=True,
            progress=False,
            threads=True,
        )

        if isinstance(raw.columns, pd.MultiIndex):
            df = raw["Close"].copy()
        else:
            df = raw[["Close"]].copy()
            df.columns = tickers

        df.index = pd.to_datetime(df.index)
        df = df.sort_index().dropna(how="all")
        self._save(df, path)
        return df

    def get_ohlcv(self, ticker: str, period: str = "2y",
                  interval: str = "1d") -> pd.DataFrame:
        """Return full OHLCV for a single ticker."""
        key = f"ohlcv_{ticker}_{period}_{interval}"
        path = self._cache_path(key)

        if self._is_fresh(path):
            return self._load(path)

        logger.info("Fetching OHLCV for %s", ticker)
        df = yf.download(
            ticker,
            period=period,
            interval=interval,
            auto_adjust=True,
            progress=False,
        )
        df.index = pd.to_datetime(df.index)
        df = df.sort_index()
        self._save(df, path)
        return df

    def get_info(self, ticker: str) -> dict:
        """Return company metadata dict from yFinance."""
        try:
            return yf.Ticker(ticker).info
        except Exception as e:
            logger.warning("Could not fetch info for %s: %s", ticker, e)
            return {}

    def get_returns(self, tickers: list[str], period: str = "2y") -> pd.DataFrame:
        """Return daily log returns."""
        prices = self.get_prices(tickers, period)
        return np.log(prices / prices.shift(1)).dropna()

    def invalidate_cache(self, pattern: str = "*.parquet") -> int:
        """Delete cached files matching pattern. Returns count deleted."""
        deleted = 0
        for f in self.cache_dir.glob(pattern):
            f.unlink()
            deleted += 1
        logger.info("Invalidated %d cache files", deleted)
        return deleted


# ── Module-level singleton ────────────────────────────────────────────────────
market_data = YFinanceData()
