"""
dashboard/layout.py
────────────────────
Dashboard layout definition — pure structure, no callbacks.
Separated from callbacks.py for clean maintainability.
"""

from __future__ import annotations
import dash_bootstrap_components as dbc
from dash import dcc, html

from config.pharma_universe import ALL_TICKERS, DEFAULT_WATCHLIST, SUBSECTORS

TICKER_OPTIONS = [
    {"label": f"{ticker} — {name}", "value": ticker}
    for ticker, name in ALL_TICKERS.items()
]

PERIOD_OPTIONS = [
    {"label": "1 Month",   "value": "1mo"},
    {"label": "3 Months",  "value": "3mo"},
    {"label": "6 Months",  "value": "6mo"},
    {"label": "1 Year",    "value": "1y"},
    {"label": "2 Years",   "value": "2y"},
    {"label": "5 Years",   "value": "5y"},
]

SIGNAL_OPTIONS = [
    {"label": "Momentum (RSI + MACD)",    "value": "momentum"},
    {"label": "Mean Reversion (Bollinger)","value": "mean_reversion"},
    {"label": "Event-Driven (FDA/Trial)", "value": "event"},
    {"label": "Composite (All Signals)",  "value": "composite"},
]


def _stat_card(card_id: str, title: str, icon: str) -> dbc.Card:
    return dbc.Card([
        dbc.CardBody([
            html.Div([
                html.Span(icon, className="stat-icon"),
                html.Span(title, className="stat-title"),
            ], className="stat-header"),
            html.Div(id=card_id, className="stat-value", children="—"),
        ])
    ], className="stat-card")


def create_layout() -> html.Div:
    return html.Div([

        # ── Header ────────────────────────────────────────────────────────────
        html.Div([
            html.Div([
                html.Span("⬡", className="logo-hex"),
                html.Div([
                    html.H1("PharmaQuant", className="header-title"),
                    html.P("Hedge Fund Analytics · Pharmaceutical Sector",
                           className="header-subtitle"),
                ]),
            ], className="header-left"),
            html.Div([
                html.Div(id="market-status", className="market-badge"),
                html.Div(id="last-updated", className="timestamp"),
            ], className="header-right"),
        ], className="app-header"),

        # ── Navigation tabs ───────────────────────────────────────────────────
        dcc.Tabs(id="main-tabs", value="dashboard", className="main-tabs", children=[
            dcc.Tab(label="📊 Dashboard",    value="dashboard",   className="tab", selected_className="tab-active"),
            dcc.Tab(label="📈 Price Analysis",value="price",      className="tab", selected_className="tab-active"),
            dcc.Tab(label="⚗️ Backtest",     value="backtest",    className="tab", selected_className="tab-active"),
            dcc.Tab(label="🧬 FDA & Trials", value="pharma",      className="tab", selected_className="tab-active"),
            dcc.Tab(label="📰 News Feed",    value="news",        className="tab", selected_className="tab-active"),
            dcc.Tab(label="⚙️ Settings",     value="settings",    className="tab", selected_className="tab-active"),
        ]),

        # ── Tab content ───────────────────────────────────────────────────────
        html.Div(id="tab-content", className="tab-content"),

        # ── Hidden stores ─────────────────────────────────────────────────────
        dcc.Store(id="store-prices"),
        dcc.Store(id="store-returns"),
        dcc.Store(id="store-backtest"),
        dcc.Interval(id="refresh-interval", interval=4 * 60 * 60 * 1000,  # 4h
                     n_intervals=0),

    ], className="app-wrapper")


# ── Tab content generators (called from callbacks) ────────────────────────────

def dashboard_tab() -> html.Div:
    return html.Div([
        # ── Controls row ──────────────────────────────────────────────────────
        dbc.Card([dbc.CardBody([
            dbc.Row([
                dbc.Col([
                    html.Label("Ticker Universe", className="ctrl-label"),
                    dcc.Dropdown(
                        id="ticker-select",
                        options=TICKER_OPTIONS,
                        value=DEFAULT_WATCHLIST[:8],
                        multi=True,
                        className="dark-dropdown",
                        placeholder="Select tickers…",
                    ),
                ], md=6),
                dbc.Col([
                    html.Label("Period", className="ctrl-label"),
                    dcc.Dropdown(id="period-select", options=PERIOD_OPTIONS,
                                 value="1y", className="dark-dropdown"),
                ], md=3),
                dbc.Col([
                    html.Label("Benchmark", className="ctrl-label"),
                    dcc.Dropdown(
                        id="benchmark-select",
                        options=[{"label": t, "value": t}
                                 for t in ["SPY", "XLV", "IBB", "QQQ"]],
                        value="SPY",
                        className="dark-dropdown",
                    ),
                ], md=2),
                dbc.Col([
                    html.Label("\u00a0", className="ctrl-label"),
                    dbc.Button("↻ Refresh", id="refresh-btn",
                               color="primary", className="refresh-btn w-100"),
                ], md=1),
            ]),
        ])], className="controls-card"),

        # ── KPI stat cards ─────────────────────────────────────────────────────
        dbc.Row([
            dbc.Col(_stat_card("kpi-sharpe",   "Sharpe Ratio",  "◈"), md=3),
            dbc.Col(_stat_card("kpi-return",   "Portfolio Ret", "▲"), md=3),
            dbc.Col(_stat_card("kpi-vol",      "Volatility",    "~"), md=3),
            dbc.Col(_stat_card("kpi-drawdown", "Max Drawdown",  "▼"), md=3),
        ], className="kpi-row"),

        # ── Charts ────────────────────────────────────────────────────────────
        dbc.Row([
            dbc.Col([
                dbc.Card([dbc.CardBody([
                    html.H5("Performance vs Benchmark", className="chart-title"),
                    dcc.Loading(dcc.Graph(id="perf-chart", config={"displayModeBar": False})),
                ])], className="chart-card"),
            ], md=8),
            dbc.Col([
                dbc.Card([dbc.CardBody([
                    html.H5(f"30-Day Sector Returns", className="chart-title"),
                    dcc.Loading(dcc.Graph(id="sector-bar", config={"displayModeBar": False})),
                ])], className="chart-card"),
            ], md=4),
        ], className="chart-row"),

        dbc.Row([
            dbc.Col([
                dbc.Card([dbc.CardBody([
                    html.H5("Correlation Heatmap", className="chart-title"),
                    dcc.Loading(dcc.Graph(id="corr-heatmap", config={"displayModeBar": False})),
                ])], className="chart-card"),
            ], md=6),
            dbc.Col([
                dbc.Card([dbc.CardBody([
                    html.H5("Rolling Volatility (21-day)", className="chart-title"),
                    dcc.Loading(dcc.Graph(id="vol-chart", config={"displayModeBar": False})),
                ])], className="chart-card"),
            ], md=6),
        ], className="chart-row"),

    ], className="tab-inner")


def price_tab() -> html.Div:
    return html.Div([
        dbc.Card([dbc.CardBody([
            dbc.Row([
                dbc.Col([
                    html.Label("Select Ticker", className="ctrl-label"),
                    dcc.Dropdown(id="price-ticker-select",
                                 options=TICKER_OPTIONS, value="PFE",
                                 className="dark-dropdown"),
                ], md=4),
                dbc.Col([
                    html.Label("Period", className="ctrl-label"),
                    dcc.Dropdown(id="price-period-select",
                                 options=PERIOD_OPTIONS, value="1y",
                                 className="dark-dropdown"),
                ], md=3),
                dbc.Col([
                    html.Label("Overlay Events", className="ctrl-label"),
                    dcc.Checklist(
                        id="overlay-events",
                        options=[
                            {"label": " FDA PDUFA dates", "value": "fda"},
                            {"label": " Clinical trial readouts", "value": "trials"},
                        ],
                        value=["fda"],
                        className="event-checklist",
                    ),
                ], md=5),
            ]),
        ])], className="controls-card"),

        dcc.Loading(dcc.Graph(id="price-main-chart", style={"height": "700px"})),
    ], className="tab-inner")


def backtest_tab() -> html.Div:
    return html.Div([
        dbc.Card([dbc.CardBody([
            dbc.Row([
                dbc.Col([
                    html.Label("Tickers to Backtest", className="ctrl-label"),
                    dcc.Dropdown(id="bt-tickers", options=TICKER_OPTIONS,
                                 value=["PFE", "JNJ", "MRNA"],
                                 multi=True, className="dark-dropdown"),
                ], md=5),
                dbc.Col([
                    html.Label("Signal Strategy", className="ctrl-label"),
                    dcc.Dropdown(id="bt-signal", options=SIGNAL_OPTIONS,
                                 value="momentum", className="dark-dropdown"),
                ], md=3),
                dbc.Col([
                    html.Label("Period", className="ctrl-label"),
                    dcc.Dropdown(id="bt-period", options=PERIOD_OPTIONS,
                                 value="2y", className="dark-dropdown"),
                ], md=2),
                dbc.Col([
                    html.Label("Capital ($)", className="ctrl-label"),
                    dcc.Input(id="bt-capital", type="number", value=100000,
                              className="dark-input w-100"),
                ], md=1),
                dbc.Col([
                    html.Label("\u00a0", className="ctrl-label"),
                    dbc.Button("▶ Run Backtest", id="run-backtest-btn",
                               color="success", className="w-100"),
                ], md=1),
            ]),
        ])], className="controls-card"),

        dcc.Loading([
            dbc.Row([
                dbc.Col(dcc.Graph(id="bt-equity-chart"), md=12),
            ], className="chart-row"),
            dbc.Row([
                dbc.Col(dcc.Graph(id="bt-drawdown-chart"), md=12),
            ], className="chart-row"),
            dbc.Row([
                dbc.Col([
                    html.H5("Performance Metrics", className="chart-title"),
                    html.Div(id="bt-metrics-table"),
                ], md=12),
            ], className="chart-row"),
        ]),
    ], className="tab-inner")


def pharma_tab() -> html.Div:
    return html.Div([
        dbc.Row([
            dbc.Col([
                dbc.Card([dbc.CardBody([
                    html.H5("🗓 Upcoming PDUFA Dates", className="chart-title"),
                    html.Div(id="pdufa-table"),
                ])], className="chart-card"),
            ], md=6),
            dbc.Col([
                dbc.Card([dbc.CardBody([
                    html.H5("⚠️ Recent Drug Recalls (FDA)", className="chart-title"),
                    html.Div(id="recalls-table"),
                ])], className="chart-card"),
            ], md=6),
        ], className="chart-row"),
        dbc.Row([
            dbc.Col([
                dbc.Card([dbc.CardBody([
                    html.H5("🔬 Clinical Trials Search", className="chart-title"),
                    dbc.Row([
                        dbc.Col(dcc.Input(id="ct-query", type="text",
                                         placeholder="Drug name or indication…",
                                         className="dark-input w-100"), md=8),
                        dbc.Col(dbc.Button("Search", id="ct-search-btn",
                                           color="primary", className="w-100"), md=4),
                    ], className="mb-3"),
                    dcc.Loading(html.Div(id="ct-results-table")),
                ])], className="chart-card"),
            ], md=12),
        ]),
    ], className="tab-inner")


def news_tab() -> html.Div:
    return html.Div([
        dbc.Card([dbc.CardBody([
            dbc.Row([
                dbc.Col([
                    html.Label("Filter by Ticker (optional)", className="ctrl-label"),
                    dcc.Dropdown(id="news-ticker-filter",
                                 options=[{"label": "All News", "value": ""}] +
                                         [{"label": t, "value": t}
                                          for t in DEFAULT_WATCHLIST],
                                 value="",
                                 className="dark-dropdown"),
                ], md=4),
                dbc.Col([
                    html.Label("Min Sentiment", className="ctrl-label"),
                    dcc.Slider(id="sentiment-filter", min=-1, max=1, step=0.1,
                               value=-1, marks={-1: "Neg", 0: "Neutral", 1: "Pos"},
                               className="sentiment-slider"),
                ], md=8),
            ]),
        ])], className="controls-card"),

        dbc.Row([
            dbc.Col([
                html.H5("Sentiment Trend", className="chart-title"),
                dcc.Loading(dcc.Graph(id="sentiment-chart",
                                      config={"displayModeBar": False})),
            ], md=5),
            dbc.Col([
                html.H5("Latest Articles", className="chart-title"),
                dcc.Loading(html.Div(id="news-feed-list", className="news-list")),
            ], md=7),
        ]),
    ], className="tab-inner")


def settings_tab() -> html.Div:
    return html.Div([
        dbc.Card([dbc.CardBody([
            html.H5("System Configuration", className="chart-title"),
            dbc.Row([
                dbc.Col([
                    html.Label("Cache TTL (hours)", className="ctrl-label"),
                    dcc.Input(id="cfg-cache-ttl", type="number", value=4,
                              className="dark-input"),
                ], md=4),
                dbc.Col([
                    html.Label("Risk-Free Rate (%)", className="ctrl-label"),
                    dcc.Input(id="cfg-rfr", type="number", value=5.0, step=0.1,
                              className="dark-input"),
                ], md=4),
                dbc.Col([
                    html.Label("Max Position Size (%)", className="ctrl-label"),
                    dcc.Input(id="cfg-max-pos", type="number", value=20,
                              className="dark-input"),
                ], md=4),
            ], className="mb-3"),
            dbc.Button("💾 Save Settings", id="save-settings-btn",
                       color="primary", className="me-2"),
            dbc.Button("🗑 Clear Cache", id="clear-cache-btn",
                       color="warning", outline=True),
            html.Div(id="settings-msg", className="mt-2"),
        ])], className="chart-card"),

        dbc.Card([dbc.CardBody([
            html.H5("Interactive Brokers Connection", className="chart-title"),
            html.P("Live trading via IB TWS/Gateway. Activate when backtesting is complete.",
                   className="text-muted"),
            dbc.Row([
                dbc.Col([
                    html.Label("IB Host", className="ctrl-label"),
                    dcc.Input(value="127.0.0.1", className="dark-input w-100", readOnly=True),
                ], md=3),
                dbc.Col([
                    html.Label("Port", className="ctrl-label"),
                    dcc.Input(value="7497", className="dark-input w-100", readOnly=True),
                ], md=2),
                dbc.Col([
                    html.Label("\u00a0", className="ctrl-label"),
                    dbc.Button("🔌 Test Connection", id="ib-connect-btn",
                               color="secondary", outline=True, className="w-100",
                               disabled=True),
                ], md=3),
            ]),
            html.Small("⚠ Uncomment ib_insync in requirements.txt to enable live trading",
                       className="text-warning mt-2 d-block"),
        ])], className="chart-card mt-3"),
    ], className="tab-inner")
