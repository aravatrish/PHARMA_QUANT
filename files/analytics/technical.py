"""
analytics/technical.py
───────────────────────
Pure-function technical indicators — no side effects, easy to test.
All functions accept a pd.Series (close prices) unless noted otherwise.
"""

from __future__ import annotations
import numpy as np
import pandas as pd


# ── Trend ─────────────────────────────────────────────────────────────────────

def sma(series: pd.Series, window: int) -> pd.Series:
    """Simple Moving Average."""
    return series.rolling(window).mean()


def ema(series: pd.Series, span: int) -> pd.Series:
    """Exponential Moving Average."""
    return series.ewm(span=span, adjust=False).mean()


def macd(series: pd.Series,
         fast: int = 12, slow: int = 26, signal: int = 9
         ) -> pd.DataFrame:
    """
    MACD line, signal line, and histogram.
    Returns DataFrame with columns: macd, signal, histogram.
    """
    fast_ema = ema(series, fast)
    slow_ema = ema(series, slow)
    macd_line = fast_ema - slow_ema
    signal_line = ema(macd_line, signal)
    return pd.DataFrame({
        "macd":      macd_line,
        "signal":    signal_line,
        "histogram": macd_line - signal_line,
    })


# ── Momentum ──────────────────────────────────────────────────────────────────

def rsi(series: pd.Series, window: int = 14) -> pd.Series:
    """Relative Strength Index [0–100]."""
    delta = series.diff()
    gain = delta.clip(lower=0).rolling(window).mean()
    loss = (-delta.clip(upper=0)).rolling(window).mean()
    rs = gain / loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))


def stochastic(high: pd.Series, low: pd.Series, close: pd.Series,
               k_window: int = 14, d_window: int = 3
               ) -> pd.DataFrame:
    """Stochastic Oscillator — %K and %D."""
    lowest_low = low.rolling(k_window).min()
    highest_high = high.rolling(k_window).max()
    k = 100 * (close - lowest_low) / (highest_high - lowest_low)
    d = k.rolling(d_window).mean()
    return pd.DataFrame({"stoch_k": k, "stoch_d": d})


# ── Volatility ────────────────────────────────────────────────────────────────

def bollinger_bands(series: pd.Series, window: int = 20,
                    num_std: float = 2.0) -> pd.DataFrame:
    """Bollinger Bands — upper, middle (SMA), lower."""
    mid = sma(series, window)
    std = series.rolling(window).std()
    return pd.DataFrame({
        "bb_upper":  mid + num_std * std,
        "bb_middle": mid,
        "bb_lower":  mid - num_std * std,
        "bb_pct_b":  (series - (mid - num_std * std)) / (2 * num_std * std),
    })


def atr(high: pd.Series, low: pd.Series, close: pd.Series,
        window: int = 14) -> pd.Series:
    """Average True Range."""
    prev_close = close.shift(1)
    tr = pd.concat([
        high - low,
        (high - prev_close).abs(),
        (low - prev_close).abs(),
    ], axis=1).max(axis=1)
    return tr.rolling(window).mean()


# ── Volume ────────────────────────────────────────────────────────────────────

def obv(close: pd.Series, volume: pd.Series) -> pd.Series:
    """On-Balance Volume."""
    direction = np.sign(close.diff())
    direction.iloc[0] = 0
    return (direction * volume).cumsum()


def vwap(high: pd.Series, low: pd.Series, close: pd.Series,
         volume: pd.Series) -> pd.Series:
    """Volume-Weighted Average Price (rolling daily approximation)."""
    typical_price = (high + low + close) / 3
    cumulative_tp_vol = (typical_price * volume).cumsum()
    cumulative_vol = volume.cumsum()
    return cumulative_tp_vol / cumulative_vol


# ── Convenience: add all indicators to an OHLCV DataFrame ────────────────────

def add_all_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """
    Given an OHLCV DataFrame (columns: Open, High, Low, Close, Volume),
    returns a new DataFrame with all standard indicators appended.
    """
    df = df.copy()
    close = df["Close"]
    high  = df["High"]
    low   = df["Low"]
    vol   = df["Volume"]

    df["sma_20"]   = sma(close, 20)
    df["sma_50"]   = sma(close, 50)
    df["sma_200"]  = sma(close, 200)
    df["ema_12"]   = ema(close, 12)
    df["ema_26"]   = ema(close, 26)
    df["rsi_14"]   = rsi(close, 14)

    macd_df        = macd(close)
    df["macd"]     = macd_df["macd"]
    df["macd_sig"] = macd_df["signal"]
    df["macd_hist"]= macd_df["histogram"]

    bb             = bollinger_bands(close)
    df["bb_upper"] = bb["bb_upper"]
    df["bb_middle"]= bb["bb_middle"]
    df["bb_lower"] = bb["bb_lower"]

    df["atr_14"]   = atr(high, low, close, 14)
    df["obv"]      = obv(close, vol)
    df["vwap"]     = vwap(high, low, close, vol)

    stoch          = stochastic(high, low, close)
    df["stoch_k"]  = stoch["stoch_k"]
    df["stoch_d"]  = stoch["stoch_d"]

    return df
