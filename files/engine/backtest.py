"""
engine/backtest.py
──────────────────
Vectorised backtester — no external backtest library required.
Clean enough to swap in VectorBT or Backtrader later.

Usage
-----
from engine.backtest import Backtester
from engine.signals import MomentumSignal

bt = Backtester(initial_capital=100_000)
result = bt.run(ohlcv_df, MomentumSignal())
print(result.metrics)
"""

from __future__ import annotations
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from analytics.risk import portfolio_metrics, drawdown_series


@dataclass
class BacktestResult:
    equity_curve:   pd.Series
    returns:        pd.Series
    signals:        pd.Series
    trades:         pd.DataFrame
    metrics:        dict
    drawdown:       pd.Series


class Backtester:
    """
    Simple vectorised backtester.

    Parameters
    ----------
    initial_capital : float     Starting portfolio value (default $100,000)
    commission      : float     Per-trade commission as fraction (default 0.1%)
    slippage        : float     Slippage per trade as fraction (default 0.05%)
    size_pct        : float     Fraction of capital per trade (default 95%)
    """

    def __init__(
        self,
        initial_capital: float = 100_000,
        commission: float = 0.001,
        slippage: float = 0.0005,
        size_pct: float = 0.95,
    ) -> None:
        self.capital    = initial_capital
        self.commission = commission
        self.slippage   = slippage
        self.size_pct   = size_pct

    def run(self, df: pd.DataFrame, signal_obj) -> BacktestResult:
        """
        Execute backtest.

        Parameters
        ----------
        df          : OHLCV DataFrame with at least a Close column
        signal_obj  : Any BaseSignal instance

        Returns
        -------
        BacktestResult dataclass
        """
        signals = signal_obj.generate(df)
        close   = df["Close"].copy()

        # Shift signals by 1 to avoid look-ahead bias (trade on next open)
        positions = signals.shift(1).fillna(0)

        # Daily returns of the underlying
        asset_returns = close.pct_change().fillna(0)

        # Strategy returns = position × asset_return − costs on position changes
        trade_cost  = self.commission + self.slippage
        pos_changes = positions.diff().abs()
        strategy_returns = (positions * asset_returns) - (pos_changes * trade_cost)

        # Equity curve
        equity = (1 + strategy_returns).cumprod() * self.capital

        # Trade log
        trades = self._extract_trades(close, positions, strategy_returns)

        # Benchmark (buy & hold)
        benchmark_returns = asset_returns

        # Risk metrics
        metrics = portfolio_metrics(strategy_returns, benchmark_returns)
        metrics["Signal Name"]   = signal_obj.name
        metrics["Total Trades"]  = str(len(trades))
        metrics["Win Rate"]      = f"{(trades['pnl'] > 0).mean():.1%}" if len(trades) else "N/A"

        return BacktestResult(
            equity_curve = equity,
            returns      = strategy_returns,
            signals      = signals,
            trades       = trades,
            metrics      = metrics,
            drawdown     = drawdown_series(strategy_returns),
        )

    def _extract_trades(self, close: pd.Series, positions: pd.Series,
                        strategy_returns: pd.Series) -> pd.DataFrame:
        """Build a trade-level log from position changes."""
        changes = positions.diff()
        entries = close[changes != 0].index
        trades  = []

        pos = 0.0
        entry_price = 0.0
        entry_date  = None

        for date, px in close.items():
            new_pos = positions.get(date, pos)
            if new_pos != pos:
                if pos != 0 and entry_date is not None:
                    pnl_pct = (px - entry_price) / entry_price * np.sign(pos)
                    trades.append({
                        "entry_date":  entry_date,
                        "exit_date":   date,
                        "direction":   "LONG" if pos > 0 else "SHORT",
                        "entry_price": round(entry_price, 4),
                        "exit_price":  round(px, 4),
                        "pnl":         round(pnl_pct, 6),
                        "duration":    (date - entry_date).days,
                    })
                pos = new_pos
                entry_price = px
                entry_date  = date

        return pd.DataFrame(trades)


def run_multi_asset_backtest(
    prices: pd.DataFrame,
    signal_class,
    signal_kwargs: dict | None = None,
    initial_capital: float = 100_000,
) -> dict[str, BacktestResult]:
    """
    Convenience: run the same signal over multiple tickers.
    Returns {ticker: BacktestResult}.
    """
    kwargs  = signal_kwargs or {}
    bt      = Backtester(initial_capital)
    results = {}

    for ticker in prices.columns:
        try:
            # Build minimal OHLCV from close prices
            close  = prices[ticker].dropna()
            ohlcv  = pd.DataFrame({
                "Open": close, "High": close, "Low": close,
                "Close": close, "Volume": 1
            })
            signal = signal_class(**kwargs)
            results[ticker] = bt.run(ohlcv, signal)
        except Exception as e:
            import logging
            logging.getLogger(__name__).warning(
                "Backtest failed for %s: %s", ticker, e
            )
    return results
