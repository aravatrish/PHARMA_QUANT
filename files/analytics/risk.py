"""
analytics/risk.py
──────────────────
Portfolio risk metrics: VaR, CVaR, Sharpe, Sortino, Beta, Drawdown.
All functions operate on return series (pd.Series or pd.DataFrame).
"""

from __future__ import annotations
import numpy as np
import pandas as pd
from scipy import stats

from config.settings import settings


def annualise(daily_val: float, periods: int = 252) -> float:
    return daily_val * np.sqrt(periods)


# ── Return Metrics ────────────────────────────────────────────────────────────

def sharpe_ratio(returns: pd.Series, risk_free: float | None = None,
                 periods: int = 252) -> float:
    """Annualised Sharpe Ratio."""
    rf = risk_free if risk_free is not None else settings.risk_free_rate / periods
    excess = returns - rf
    if excess.std() == 0:
        return np.nan
    return float(excess.mean() / excess.std() * np.sqrt(periods))


def sortino_ratio(returns: pd.Series, risk_free: float | None = None,
                  periods: int = 252) -> float:
    """Annualised Sortino Ratio (penalises only downside volatility)."""
    rf = risk_free if risk_free is not None else settings.risk_free_rate / periods
    excess = returns - rf
    downside = excess[excess < 0].std()
    if downside == 0:
        return np.nan
    return float(excess.mean() / downside * np.sqrt(periods))


def calmar_ratio(returns: pd.Series, periods: int = 252) -> float:
    """Calmar Ratio = Annualised Return / Max Drawdown."""
    ann_return = returns.mean() * periods
    mdd = max_drawdown(returns)
    if mdd == 0:
        return np.nan
    return float(ann_return / abs(mdd))


# ── Drawdown ──────────────────────────────────────────────────────────────────

def drawdown_series(returns: pd.Series) -> pd.Series:
    """Return time-series of rolling drawdown from peak equity."""
    cum = (1 + returns).cumprod()
    rolling_max = cum.cummax()
    return (cum - rolling_max) / rolling_max


def max_drawdown(returns: pd.Series) -> float:
    """Maximum drawdown as a negative fraction."""
    return float(drawdown_series(returns).min())


# ── Value at Risk ─────────────────────────────────────────────────────────────

def historical_var(returns: pd.Series,
                   confidence: float | None = None) -> float:
    """Historical VaR at given confidence level (positive = loss)."""
    cl = confidence or settings.confidence_level
    return float(-np.percentile(returns.dropna(), (1 - cl) * 100))


def parametric_var(returns: pd.Series,
                   confidence: float | None = None) -> float:
    """Parametric (Gaussian) VaR."""
    cl = confidence or settings.confidence_level
    z = stats.norm.ppf(1 - cl)
    return float(-(returns.mean() + z * returns.std()))


def conditional_var(returns: pd.Series,
                    confidence: float | None = None) -> float:
    """CVaR / Expected Shortfall — average loss beyond VaR threshold."""
    cl = confidence or settings.confidence_level
    var = historical_var(returns, cl)
    tail = returns[returns < -var]
    return float(-tail.mean()) if len(tail) > 0 else var


# ── Market Beta & Correlation ─────────────────────────────────────────────────

def beta(stock_returns: pd.Series, market_returns: pd.Series) -> float:
    """Market beta vs. a benchmark return series."""
    aligned = pd.concat([stock_returns, market_returns], axis=1).dropna()
    if len(aligned) < 5:
        return np.nan
    cov = aligned.cov().iloc[0, 1]
    var = aligned.iloc[:, 1].var()
    return float(cov / var) if var != 0 else np.nan


def alpha(stock_returns: pd.Series, market_returns: pd.Series,
          risk_free: float | None = None, periods: int = 252) -> float:
    """Jensen's alpha (annualised)."""
    rf = risk_free or settings.risk_free_rate / periods
    b = beta(stock_returns, market_returns)
    if np.isnan(b):
        return np.nan
    stock_ann = stock_returns.mean() * periods
    market_ann = market_returns.mean() * periods
    return float(stock_ann - (rf * periods + b * (market_ann - rf * periods)))


# ── Volatility ────────────────────────────────────────────────────────────────

def rolling_volatility(returns: pd.Series, window: int = 21,
                       periods: int = 252) -> pd.Series:
    """Annualised rolling volatility."""
    return returns.rolling(window).std() * np.sqrt(periods)


# ── Portfolio-level summary ───────────────────────────────────────────────────

def portfolio_metrics(returns: pd.Series,
                      benchmark: pd.Series | None = None) -> dict:
    """
    Comprehensive risk/return metrics for a single return series.
    Returns a flat dict suitable for display in a dashboard table.
    """
    metrics: dict[str, float | str] = {
        "Total Return":       f"{(1 + returns).prod() - 1:.2%}",
        "Ann. Return":        f"{returns.mean() * 252:.2%}",
        "Ann. Volatility":    f"{returns.std() * np.sqrt(252):.2%}",
        "Sharpe Ratio":       f"{sharpe_ratio(returns):.2f}",
        "Sortino Ratio":      f"{sortino_ratio(returns):.2f}",
        "Max Drawdown":       f"{max_drawdown(returns):.2%}",
        "Calmar Ratio":       f"{calmar_ratio(returns):.2f}",
        "VaR (95%, 1-day)":   f"{historical_var(returns):.2%}",
        "CVaR (95%, 1-day)":  f"{conditional_var(returns):.2%}",
        "Skewness":           f"{float(returns.skew()):.2f}",
        "Kurtosis":           f"{float(returns.kurt()):.2f}",
    }
    if benchmark is not None:
        metrics["Beta"]  = f"{beta(returns, benchmark):.2f}"
        metrics["Alpha"] = f"{alpha(returns, benchmark):.2%}"
    return metrics
