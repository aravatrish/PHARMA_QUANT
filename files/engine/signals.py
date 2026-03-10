"""
engine/signals.py
──────────────────
Signal generation engine. Each strategy subclasses BaseSignal and
implements .generate() returning a pd.Series of {-1, 0, +1}.

Signals:
  - MomentumSignal     — RSI + MACD crossover
  - MeanReversionSignal — Bollinger Band squeeze
  - EventDrivenSignal   — FDA/trial calendar-aware positioning
"""

from __future__ import annotations
from abc import ABC, abstractmethod

import numpy as np
import pandas as pd

from analytics.technical import add_all_indicators, rsi, macd, bollinger_bands


# ── Base ──────────────────────────────────────────────────────────────────────

class BaseSignal(ABC):
    """All signals must implement generate()."""

    def __init__(self, name: str) -> None:
        self.name = name

    @abstractmethod
    def generate(self, df: pd.DataFrame) -> pd.Series:
        """
        Parameters
        ----------
        df : OHLCV DataFrame with at least Close column.

        Returns
        -------
        pd.Series of int  {-1: short, 0: flat, +1: long}
        """


# ── Momentum Signal ───────────────────────────────────────────────────────────

class MomentumSignal(BaseSignal):
    """
    Long when:  RSI < 70 AND MACD line crosses above signal line
    Short when: RSI > 30 AND MACD line crosses below signal line
    Flat otherwise.

    Parameters
    ----------
    rsi_oversold  : RSI threshold to allow longs  (default 40)
    rsi_overbought: RSI threshold to allow shorts (default 60)
    """

    def __init__(self, rsi_oversold: float = 40,
                 rsi_overbought: float = 60) -> None:
        super().__init__("Momentum (RSI+MACD)")
        self.rsi_os = rsi_oversold
        self.rsi_ob = rsi_overbought

    def generate(self, df: pd.DataFrame) -> pd.Series:
        close = df["Close"]
        rsi_s = rsi(close, 14)
        macd_df = macd(close)

        macd_cross_up   = (macd_df["macd"] > macd_df["signal"]) & \
                          (macd_df["macd"].shift(1) <= macd_df["signal"].shift(1))
        macd_cross_down = (macd_df["macd"] < macd_df["signal"]) & \
                          (macd_df["macd"].shift(1) >= macd_df["signal"].shift(1))

        signal = pd.Series(0, index=df.index, name=self.name)
        signal[macd_cross_up   & (rsi_s < self.rsi_ob)] = 1
        signal[macd_cross_down & (rsi_s > self.rsi_os)] = -1
        return signal


# ── Mean Reversion Signal ─────────────────────────────────────────────────────

class MeanReversionSignal(BaseSignal):
    """
    Long when price touches lower Bollinger Band (oversold).
    Short when price touches upper Bollinger Band (overbought).
    Exit (flat) when price returns to middle band.

    Parameters
    ----------
    bb_window  : Bollinger Band lookback (default 20)
    bb_std     : Number of standard deviations (default 2.0)
    """

    def __init__(self, bb_window: int = 20, bb_std: float = 2.0) -> None:
        super().__init__("Mean Reversion (Bollinger)")
        self.bb_window = bb_window
        self.bb_std    = bb_std

    def generate(self, df: pd.DataFrame) -> pd.Series:
        close = df["Close"]
        bb    = bollinger_bands(close, self.bb_window, self.bb_std)

        signal = pd.Series(0, index=df.index, name=self.name)
        signal[close <= bb["bb_lower"]] = 1
        signal[close >= bb["bb_upper"]] = -1
        return signal


# ── Event-Driven Signal ───────────────────────────────────────────────────────

class EventDrivenSignal(BaseSignal):
    """
    Positions ahead of known FDA/clinical catalyst dates.
    
    Strategy:
      - Enter LONG N days before a PDUFA/Phase 3 readout date
      - Exit 1 day after the event (don't hold through binary risk)
      - Size reduced (0.5x) to account for binary outcome uncertainty

    Parameters
    ----------
    events_df  : DataFrame with columns [date, ticker, event_type]
    days_before: Days before event to enter (default 10)
    days_after : Days after event to exit  (default 1)
    """

    def __init__(self, events_df: pd.DataFrame,
                 days_before: int = 10, days_after: int = 1) -> None:
        super().__init__("Event-Driven (FDA/Trial Catalysts)")
        self.events   = events_df
        self.db       = days_before
        self.da       = days_after

    def generate(self, df: pd.DataFrame) -> pd.Series:
        signal = pd.Series(0, index=df.index, name=self.name)
        if self.events.empty:
            return signal

        for _, event in self.events.iterrows():
            event_date = pd.Timestamp(event.get("date") or event.get("pdufa_date"))
            entry_date = event_date - pd.Timedelta(days=self.db)
            exit_date  = event_date + pd.Timedelta(days=self.da)

            mask = (df.index >= entry_date) & (df.index < exit_date)
            signal[mask] = 1  # pre-event drift long bias

        return signal


# ── Combined Signal (ensemble voting) ────────────────────────────────────────

class CompositeSignal(BaseSignal):
    """
    Aggregate multiple BaseSignal instances by weighted vote.
    Final signal is +1 if weighted sum > threshold, -1 if < -threshold.
    """

    def __init__(self, signals: list[tuple[BaseSignal, float]],
                 threshold: float = 0.3) -> None:
        super().__init__("Composite")
        self.signals   = signals   # [(signal_instance, weight), ...]
        self.threshold = threshold

    def generate(self, df: pd.DataFrame) -> pd.Series:
        total_weight = sum(w for _, w in self.signals)
        weighted_sum = pd.Series(0.0, index=df.index)

        for sig, weight in self.signals:
            raw = sig.generate(df).astype(float)
            weighted_sum += raw * (weight / total_weight)

        result = pd.Series(0, index=df.index, name=self.name)
        result[weighted_sum >  self.threshold] = 1
        result[weighted_sum < -self.threshold] = -1
        return result
