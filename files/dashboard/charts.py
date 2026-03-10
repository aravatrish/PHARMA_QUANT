"""
dashboard/charts.py
────────────────────
Reusable Plotly chart factory functions.
Each function returns a go.Figure — pure, no Dash imports.
"""

from __future__ import annotations
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots

# ── Colour palette ────────────────────────────────────────────────────────────
COLORS = {
    "primary":    "#00D4FF",
    "secondary":  "#7B61FF",
    "positive":   "#00E676",
    "negative":   "#FF3D57",
    "warning":    "#FFB300",
    "bg":         "#0A0E1A",
    "panel":      "#111827",
    "text":       "#E2E8F0",
    "grid":       "#1E2A3A",
}

LAYOUT_DEFAULTS = dict(
    paper_bgcolor=COLORS["bg"],
    plot_bgcolor=COLORS["panel"],
    font=dict(color=COLORS["text"], family="JetBrains Mono, monospace", size=11),
    margin=dict(l=50, r=20, t=40, b=40),
    legend=dict(bgcolor="rgba(0,0,0,0)", bordercolor=COLORS["grid"]),
    xaxis=dict(gridcolor=COLORS["grid"], zerolinecolor=COLORS["grid"]),
    yaxis=dict(gridcolor=COLORS["grid"], zerolinecolor=COLORS["grid"]),
)


def price_chart(df: pd.DataFrame, ticker: str,
                events: pd.DataFrame | None = None) -> go.Figure:
    """
    Candlestick chart with volume, Bollinger Bands, SMA overlays,
    and optional event markers (FDA/clinical trial dates).
    """
    fig = make_subplots(
        rows=3, cols=1,
        shared_xaxes=True,
        row_heights=[0.6, 0.2, 0.2],
        vertical_spacing=0.03,
        subplot_titles=("", "Volume", "RSI"),
    )

    # ── Candlestick ───────────────────────────────────────────────────────────
    fig.add_trace(go.Candlestick(
        x=df.index, open=df["Open"], high=df["High"],
        low=df["Low"], close=df["Close"],
        name=ticker,
        increasing_line_color=COLORS["positive"],
        decreasing_line_color=COLORS["negative"],
        increasing_fillcolor=COLORS["positive"],
        decreasing_fillcolor=COLORS["negative"],
    ), row=1, col=1)

    # ── Bollinger Bands ───────────────────────────────────────────────────────
    if "bb_upper" in df.columns:
        for col, name, color in [
            ("bb_upper", "BB Upper", COLORS["secondary"]),
            ("bb_middle", "BB Mid",   COLORS["warning"]),
            ("bb_lower", "BB Lower", COLORS["secondary"]),
        ]:
            fig.add_trace(go.Scatter(
                x=df.index, y=df[col], name=name,
                line=dict(color=color, width=1, dash="dot"),
                opacity=0.7,
            ), row=1, col=1)

    # ── SMA 50 & 200 ──────────────────────────────────────────────────────────
    for col, name, color in [
        ("sma_50",  "SMA 50",  "#FF9800"),
        ("sma_200", "SMA 200", "#E91E63"),
    ]:
        if col in df.columns:
            fig.add_trace(go.Scatter(
                x=df.index, y=df[col], name=name,
                line=dict(color=color, width=1.5),
            ), row=1, col=1)

    # ── Event markers ─────────────────────────────────────────────────────────
    if events is not None and not events.empty:
        date_col = "pdufa_date" if "pdufa_date" in events.columns else "date"
        for _, ev in events.iterrows():
            ev_date = ev.get(date_col)
            if pd.isna(ev_date):
                continue
            label = ev.get("drug", ev.get("event_type", "Event"))
            fig.add_vline(
                x=str(ev_date)[:10],
                line=dict(color=COLORS["warning"], width=1.5, dash="dash"),
                annotation_text=f"📋 {label[:20]}",
                annotation_font=dict(color=COLORS["warning"], size=9),
                row=1, col=1,
            )

    # ── Volume ────────────────────────────────────────────────────────────────
    colors_vol = [COLORS["positive"] if c >= o else COLORS["negative"]
                  for c, o in zip(df["Close"], df["Open"])]
    fig.add_trace(go.Bar(
        x=df.index, y=df["Volume"], name="Volume",
        marker_color=colors_vol, opacity=0.7,
    ), row=2, col=1)

    # ── RSI ───────────────────────────────────────────────────────────────────
    if "rsi_14" in df.columns:
        fig.add_trace(go.Scatter(
            x=df.index, y=df["rsi_14"], name="RSI 14",
            line=dict(color=COLORS["primary"], width=1.5),
        ), row=3, col=1)
        for level, color in [(70, COLORS["negative"]), (30, COLORS["positive"])]:
            fig.add_hline(y=level, line=dict(color=color, dash="dot", width=1),
                          row=3, col=1)

    fig.update_layout(
        title=dict(text=f"<b>{ticker}</b> — Price & Indicators",
                   font=dict(size=14, color=COLORS["primary"])),
        xaxis_rangeslider_visible=False,
        height=700,
        **LAYOUT_DEFAULTS,
    )
    return fig


def correlation_heatmap(returns: pd.DataFrame) -> go.Figure:
    """Correlation matrix heatmap."""
    corr = returns.corr()
    fig = go.Figure(go.Heatmap(
        z=corr.values,
        x=corr.columns,
        y=corr.index,
        colorscale=[
            [0.0,  COLORS["negative"]],
            [0.5,  COLORS["panel"]],
            [1.0,  COLORS["positive"]],
        ],
        zmid=0,
        text=corr.round(2).values,
        texttemplate="%{text}",
        textfont=dict(size=9),
        colorbar=dict(thickness=12, len=0.8),
    ))
    fig.update_layout(
        title=dict(text="<b>Correlation Matrix</b>",
                   font=dict(color=COLORS["primary"], size=14)),
        height=500,
        **LAYOUT_DEFAULTS,
    )
    return fig


def equity_curve_chart(results: dict) -> go.Figure:
    """Multi-strategy equity curves on one chart."""
    fig = go.Figure()
    palette = [COLORS["primary"], COLORS["secondary"], COLORS["positive"],
               COLORS["warning"], "#FF6B6B", "#4ECDC4"]

    for i, (name, result) in enumerate(results.items()):
        color = palette[i % len(palette)]
        equity_norm = result.equity_curve / result.equity_curve.iloc[0] * 100
        fig.add_trace(go.Scatter(
            x=equity_norm.index, y=equity_norm,
            name=name, line=dict(color=color, width=2),
            hovertemplate="%{x|%Y-%m-%d}<br>%{y:.1f}<extra></extra>",
        ))

    fig.update_layout(
        title=dict(text="<b>Equity Curves</b> (rebased to 100)",
                   font=dict(color=COLORS["primary"], size=14)),
        height=420,
        yaxis_title="Portfolio Value (rebased)",
        **LAYOUT_DEFAULTS,
    )
    return fig


def drawdown_chart(results: dict) -> go.Figure:
    """Drawdown chart for multiple strategies."""
    fig = go.Figure()
    palette = [COLORS["negative"], "#FF6B6B", COLORS["warning"],
               COLORS["secondary"], COLORS["primary"]]

    for i, (name, result) in enumerate(results.items()):
        color = palette[i % len(palette)]
        dd = result.drawdown * 100
        fig.add_trace(go.Scatter(
            x=dd.index, y=dd, fill="tozeroy",
            name=name, line=dict(color=color, width=1.5),
            fillcolor=color.replace(")", ", 0.15)").replace("rgb", "rgba")
                        if color.startswith("rgb") else color + "26",
        ))

    fig.update_layout(
        title=dict(text="<b>Drawdown</b>",
                   font=dict(color=COLORS["primary"], size=14)),
        height=300,
        yaxis_title="Drawdown %",
        **LAYOUT_DEFAULTS,
    )
    return fig


def sector_performance_bar(prices: pd.DataFrame, period_days: int = 30) -> go.Figure:
    """Horizontal bar chart of N-day returns per ticker."""
    recent = prices.iloc[-period_days:] if len(prices) > period_days else prices
    returns = ((recent.iloc[-1] - recent.iloc[0]) / recent.iloc[0] * 100).dropna()
    returns = returns.sort_values()

    colors_bar = [COLORS["positive"] if v >= 0 else COLORS["negative"]
                  for v in returns]

    fig = go.Figure(go.Bar(
        x=returns.values, y=returns.index,
        orientation="h",
        marker_color=colors_bar,
        text=[f"{v:+.1f}%" for v in returns.values],
        textposition="outside",
    ))
    fig.update_layout(
        title=dict(text=f"<b>{period_days}-Day Performance</b>",
                   font=dict(color=COLORS["primary"], size=14)),
        height=max(300, len(returns) * 28),
        xaxis_title="Return %",
        **LAYOUT_DEFAULTS,
    )
    return fig
