"""
dashboard/callbacks.py
──────────────────────
All Dash callback registrations.
Import register_callbacks(app) and call it from app.py.
"""

from __future__ import annotations
import logging
from datetime import datetime

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from dash import Input, Output, State, callback_context, html, dash_table
import dash_bootstrap_components as dbc

from analytics.technical import add_all_indicators
from analytics.risk import portfolio_metrics, sharpe_ratio, max_drawdown
from dashboard.charts import (
    price_chart, correlation_heatmap, equity_curve_chart,
    drawdown_chart, sector_performance_bar, COLORS, LAYOUT_DEFAULTS,
)
from dashboard.layout import (
    dashboard_tab, price_tab, backtest_tab,
    pharma_tab, news_tab, settings_tab,
)
from engine.backtest import run_multi_asset_backtest
from engine.signals import MomentumSignal, MeanReversionSignal, CompositeSignal
from ingestion.market_data import market_data
from ingestion.fda_data import fda_data
from ingestion.clinical_trials import clinical_trials
from ingestion.news_feed import news_feed

logger = logging.getLogger(__name__)

SIGNAL_MAP = {
    "momentum":       MomentumSignal,
    "mean_reversion": MeanReversionSignal,
    "composite":      CompositeSignal,
}

# ── Helpers ───────────────────────────────────────────────────────────────────

def _empty_fig(msg: str = "No data") -> go.Figure:
    fig = go.Figure()
    fig.add_annotation(text=msg, showarrow=False,
                       font=dict(color=COLORS["text"], size=14),
                       xref="paper", yref="paper", x=0.5, y=0.5)
    fig.update_layout(**LAYOUT_DEFAULTS, height=300)
    return fig


def _df_table(df: pd.DataFrame, max_rows: int = 20) -> dash_table.DataTable:
    df = df.head(max_rows).copy()
    # Convert dates to strings for display
    for col in df.select_dtypes(include=["datetime64[ns, UTC]", "datetime64[ns]"]).columns:
        df[col] = df[col].dt.strftime("%Y-%m-%d")

    return dash_table.DataTable(
        data=df.to_dict("records"),
        columns=[{"name": c, "id": c} for c in df.columns],
        style_table={"overflowX": "auto"},
        style_header={
            "backgroundColor": COLORS["panel"],
            "color": COLORS["primary"],
            "fontWeight": "600",
            "border": f"1px solid {COLORS['grid']}",
            "fontFamily": "JetBrains Mono, monospace",
            "fontSize": "11px",
        },
        style_cell={
            "backgroundColor": COLORS["bg"],
            "color": COLORS["text"],
            "border": f"1px solid {COLORS['grid']}",
            "fontFamily": "JetBrains Mono, monospace",
            "fontSize": "11px",
            "maxWidth": "200px",
            "overflow": "hidden",
            "textOverflow": "ellipsis",
        },
        style_data_conditional=[
            {"if": {"row_index": "odd"},
             "backgroundColor": COLORS["panel"]},
        ],
        page_size=15,
    )


def rolling_volatility_series(returns: pd.DataFrame,
                               window: int = 21) -> pd.DataFrame:
    return returns.rolling(window).std() * np.sqrt(252) * 100


# ── Register all callbacks ────────────────────────────────────────────────────

def register_callbacks(app) -> None:

    # ── Tab routing ───────────────────────────────────────────────────────────
    @app.callback(Output("tab-content", "children"),
                  Input("main-tabs", "value"))
    def render_tab(tab: str):
        return {
            "dashboard": dashboard_tab,
            "price":     price_tab,
            "backtest":  backtest_tab,
            "pharma":    pharma_tab,
            "news":      news_tab,
            "settings":  settings_tab,
        }.get(tab, dashboard_tab)()

    # ── Market status ─────────────────────────────────────────────────────────
    @app.callback(
        Output("market-status", "children"),
        Output("last-updated", "children"),
        Input("refresh-interval", "n_intervals"),
    )
    def update_header(_):
        now = datetime.now()
        is_weekday = now.weekday() < 5
        hour = now.hour
        is_market_hours = is_weekday and 9 <= hour < 16
        status = "● MARKET OPEN" if is_market_hours else "● MARKET CLOSED"
        color  = COLORS["positive"] if is_market_hours else COLORS["negative"]
        return (
            html.Span(status, style={"color": color, "fontSize": "12px",
                                     "fontFamily": "JetBrains Mono, monospace"}),
            html.Span(f"Updated {now.strftime('%H:%M:%S')}",
                      style={"color": COLORS["text"], "fontSize": "11px",
                             "fontFamily": "JetBrains Mono, monospace", "opacity": "0.6"}),
        )

    # ── Dashboard: load price data ────────────────────────────────────────────
    @app.callback(
        Output("store-prices", "data"),
        Output("store-returns", "data"),
        Input("refresh-btn", "n_clicks"),
        Input("refresh-interval", "n_intervals"),
        State("ticker-select", "value"),
        State("period-select", "value"),
        prevent_initial_call=False,
    )
    def load_prices(_, __, tickers, period):
        tickers = tickers or ["JNJ", "PFE", "MRK", "AMGN", "SPY"]
        period  = period or "1y"
        try:
            prices = market_data.get_prices(tickers, period)
            returns = prices.pct_change().dropna()
            return prices.to_json(), returns.to_json()
        except Exception as e:
            logger.error("load_prices failed: %s", e)
            return None, None

    # ── KPI cards ─────────────────────────────────────────────────────────────
    @app.callback(
        Output("kpi-sharpe",   "children"),
        Output("kpi-return",   "children"),
        Output("kpi-vol",      "children"),
        Output("kpi-drawdown", "children"),
        Input("store-returns", "data"),
        State("benchmark-select", "value"),
    )
    def update_kpis(returns_json, benchmark):
        if not returns_json:
            return "—", "—", "—", "—"
        returns = pd.read_json(returns_json)
        # Equal-weight portfolio of selected tickers (exclude benchmark)
        bench = benchmark or "SPY"
        cols  = [c for c in returns.columns if c != bench]
        if not cols:
            return "—", "—", "—", "—"

        port_returns = returns[cols].mean(axis=1)
        sharpe = sharpe_ratio(port_returns)
        total  = (1 + port_returns).prod() - 1
        vol    = port_returns.std() * np.sqrt(252)
        mdd    = max_drawdown(port_returns)

        def _color(v, good_pos=True):
            color = COLORS["positive"] if (v >= 0) == good_pos else COLORS["negative"]
            return color

        return (
            html.Span(f"{sharpe:.2f}", style={"color": _color(sharpe)}),
            html.Span(f"{total:+.1%}", style={"color": _color(total)}),
            html.Span(f"{vol:.1%}",    style={"color": COLORS["warning"]}),
            html.Span(f"{mdd:.1%}",    style={"color": _color(mdd, good_pos=False)}),
        )

    # ── Performance chart (normalised equity) ──────────────────────────────────
    @app.callback(
        Output("perf-chart", "figure"),
        Input("store-prices", "data"),
        State("benchmark-select", "value"),
    )
    def update_perf_chart(prices_json, benchmark):
        if not prices_json:
            return _empty_fig("Loading price data…")
        prices = pd.read_json(prices_json)
        if prices.empty:
            return _empty_fig("No data")

        fig = go.Figure()
        palette = [COLORS["primary"], COLORS["secondary"], COLORS["positive"],
                   COLORS["warning"], "#FF6B6B", "#4ECDC4", "#A8E6CF", "#FFD3B6"]

        bench = benchmark or "SPY"
        # Benchmark first
        if bench in prices.columns:
            norm = prices[bench] / prices[bench].iloc[0] * 100
            fig.add_trace(go.Scatter(
                x=norm.index, y=norm, name=f"{bench} (benchmark)",
                line=dict(color="white", width=2, dash="dot"),
                hovertemplate="%{x|%Y-%m-%d}<br>%{y:.1f}<extra></extra>",
            ))

        for i, col in enumerate([c for c in prices.columns if c != bench]):
            color = palette[i % len(palette)]
            norm = prices[col] / prices[col].iloc[0] * 100
            fig.add_trace(go.Scatter(
                x=norm.index, y=norm, name=col,
                line=dict(color=color, width=1.5),
                hovertemplate="%{x|%Y-%m-%d}<br>%{y:.1f}<extra></extra>",
            ))

        fig.update_layout(
            title=dict(text="<b>Normalised Performance</b> (rebased to 100)",
                       font=dict(color=COLORS["primary"], size=13)),
            height=380, yaxis_title="Value (rebased to 100)",
            **LAYOUT_DEFAULTS,
        )
        return fig

    # ── Sector bar chart ──────────────────────────────────────────────────────
    @app.callback(
        Output("sector-bar", "figure"),
        Input("store-prices", "data"),
    )
    def update_sector_bar(prices_json):
        if not prices_json:
            return _empty_fig()
        prices = pd.read_json(prices_json)
        return sector_performance_bar(prices, period_days=30)

    # ── Correlation heatmap ───────────────────────────────────────────────────
    @app.callback(
        Output("corr-heatmap", "figure"),
        Input("store-returns", "data"),
    )
    def update_corr(returns_json):
        if not returns_json:
            return _empty_fig()
        returns = pd.read_json(returns_json)
        if len(returns.columns) < 2:
            return _empty_fig("Select at least 2 tickers")
        return correlation_heatmap(returns)

    # ── Rolling volatility chart ───────────────────────────────────────────────
    @app.callback(
        Output("vol-chart", "figure"),
        Input("store-returns", "data"),
    )
    def update_vol_chart(returns_json):
        if not returns_json:
            return _empty_fig()
        returns = pd.read_json(returns_json)
        vol = rolling_volatility_series(returns)

        fig = go.Figure()
        palette = [COLORS["primary"], COLORS["secondary"], COLORS["positive"],
                   COLORS["warning"], "#FF6B6B", "#4ECDC4"]

        for i, col in enumerate(vol.columns):
            fig.add_trace(go.Scatter(
                x=vol.index, y=vol[col], name=col,
                line=dict(color=palette[i % len(palette)], width=1.5),
                hovertemplate="%{x|%Y-%m-%d}<br>%{y:.1f}%<extra></extra>",
            ))

        fig.update_layout(
            title=dict(text="<b>Annualised Volatility</b> (21-day rolling)",
                       font=dict(color=COLORS["primary"], size=13)),
            height=320, yaxis_title="Volatility %",
            **LAYOUT_DEFAULTS,
        )
        return fig

    # ── Price Analysis tab ────────────────────────────────────────────────────
    @app.callback(
        Output("price-main-chart", "figure"),
        Input("price-ticker-select", "value"),
        Input("price-period-select", "value"),
        Input("overlay-events", "value"),
    )
    def update_price_chart(ticker, period, overlays):
        if not ticker:
            return _empty_fig("Select a ticker")
        try:
            df = market_data.get_ohlcv(ticker, period or "1y")
            df = add_all_indicators(df)

            events = None
            if overlays and "fda" in overlays:
                events = fda_data.get_upcoming_pdufa_dates()
                events = events[events["ticker"] == ticker]

            return price_chart(df, ticker, events if (events is not None and not events.empty) else None)
        except Exception as e:
            logger.error("price chart error: %s", e)
            return _empty_fig(f"Error loading {ticker}: {e}")

    # ── Backtest ──────────────────────────────────────────────────────────────
    @app.callback(
        Output("bt-equity-chart",   "figure"),
        Output("bt-drawdown-chart", "figure"),
        Output("bt-metrics-table",  "children"),
        Input("run-backtest-btn",   "n_clicks"),
        State("bt-tickers",  "value"),
        State("bt-signal",   "value"),
        State("bt-period",   "value"),
        State("bt-capital",  "value"),
        prevent_initial_call=True,
    )
    def run_backtest(_, tickers, signal_name, period, capital):
        tickers = tickers or ["PFE"]
        try:
            prices  = market_data.get_prices(tickers, period or "2y")
            sig_cls = SIGNAL_MAP.get(signal_name, MomentumSignal)
            results = run_multi_asset_backtest(
                prices, sig_cls,
                initial_capital=float(capital or 100_000),
            )

            if not results:
                return _empty_fig("No backtest results"), _empty_fig(), html.P("No data")

            eq_fig = equity_curve_chart(results)
            dd_fig = drawdown_chart(results)

            # Metrics table
            rows = []
            for ticker, res in results.items():
                m = res.metrics.copy()
                m["Ticker"] = ticker
                rows.append(m)

            metrics_df = pd.DataFrame(rows)
            cols_order = ["Ticker", "Signal Name", "Total Return", "Ann. Return",
                          "Sharpe Ratio", "Max Drawdown", "Win Rate", "Total Trades"]
            cols_present = [c for c in cols_order if c in metrics_df.columns]
            metrics_df = metrics_df[cols_present]

            return eq_fig, dd_fig, _df_table(metrics_df, max_rows=50)

        except Exception as e:
            logger.exception("Backtest error: %s", e)
            return _empty_fig(str(e)), _empty_fig(), html.P(str(e), style={"color": COLORS["negative"]})

    # ── Pharma tab ────────────────────────────────────────────────────────────
    @app.callback(
        Output("pdufa-table",   "children"),
        Output("recalls-table", "children"),
        Input("main-tabs", "value"),
    )
    def load_pharma_data(tab):
        if tab != "pharma":
            return html.Div(), html.Div()
        try:
            pdufa   = fda_data.get_upcoming_pdufa_dates()
            recalls = fda_data.get_drug_recalls(limit=20)
            return _df_table(pdufa), _df_table(recalls)
        except Exception as e:
            err = html.P(str(e), style={"color": COLORS["negative"]})
            return err, err

    @app.callback(
        Output("ct-results-table", "children"),
        Input("ct-search-btn", "n_clicks"),
        State("ct-query", "value"),
        prevent_initial_call=True,
    )
    def search_trials(_, query):
        if not query:
            return html.P("Enter a drug name or indication to search")
        try:
            df = clinical_trials.search_trials(query, status="ALL", max_results=30)
            if df.empty:
                return html.P(f"No trials found for '{query}'")
            return _df_table(df)
        except Exception as e:
            return html.P(str(e), style={"color": COLORS["negative"]})

    # ── News tab ──────────────────────────────────────────────────────────────
    @app.callback(
        Output("sentiment-chart", "figure"),
        Output("news-feed-list",  "children"),
        Input("main-tabs", "value"),
        Input("news-ticker-filter", "value"),
        Input("sentiment-filter", "value"),
    )
    def load_news(tab, ticker_filter, min_sentiment):
        if tab != "news":
            return _empty_fig("Open News tab to load"), html.Div()
        try:
            if ticker_filter:
                df = news_feed.get_ticker_news(ticker_filter)
            else:
                df = news_feed.get_all_news()

            if df.empty:
                return _empty_fig("No news available"), html.P("No articles found")

            # Filter by sentiment
            df = df[df["sentiment"] >= (min_sentiment or -1)]

            # Sentiment trend chart
            agg = news_feed.aggregate_sentiment(df)
            fig = go.Figure()
            if not agg.empty:
                fig.add_trace(go.Bar(
                    x=agg["date"], y=agg["avg_sentiment"],
                    marker_color=[COLORS["positive"] if v >= 0 else COLORS["negative"]
                                  for v in agg["avg_sentiment"]],
                    name="Avg Sentiment",
                ))
            fig.update_layout(
                title=dict(text="<b>Daily News Sentiment</b>",
                           font=dict(color=COLORS["primary"], size=13)),
                height=300, yaxis_title="Sentiment Score",
                **LAYOUT_DEFAULTS,
            )

            # Article list
            articles = []
            for _, row in df.head(25).iterrows():
                sent_color = COLORS["positive"] if row["sentiment"] > 0 \
                    else (COLORS["negative"] if row["sentiment"] < 0 else COLORS["text"])
                sent_icon  = "▲" if row["sentiment"] > 0 else ("▼" if row["sentiment"] < 0 else "●")
                pub_str    = str(row.get("published", ""))[:10]
                articles.append(html.Div([
                    html.Div([
                        html.Span(f"{sent_icon} {row['sentiment']:+.2f}",
                                  style={"color": sent_color, "fontSize": "11px",
                                         "fontFamily": "monospace", "minWidth": "70px"}),
                        html.Span(f" [{row.get('source', '')}] ",
                                  style={"color": COLORS["primary"], "fontSize": "10px"}),
                        html.Span(pub_str, style={"color": "gray", "fontSize": "10px"}),
                    ]),
                    html.A(row["title"][:120], href=row.get("url", "#"), target="_blank",
                           className="news-title"),
                    html.P(row["summary"][:200], className="news-summary"),
                ], className="news-item"))

            return fig, html.Div(articles)

        except Exception as e:
            logger.error("News load error: %s", e)
            return _empty_fig(str(e)), html.P(str(e))

    # ── Settings ──────────────────────────────────────────────────────────────
    @app.callback(
        Output("settings-msg", "children"),
        Input("clear-cache-btn", "n_clicks"),
        prevent_initial_call=True,
    )
    def clear_cache(_):
        n = market_data.invalidate_cache()
        return html.Span(f"✓ Cleared {n} cache files",
                         style={"color": COLORS["positive"]})
