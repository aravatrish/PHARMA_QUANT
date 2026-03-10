# PharmaQuant — Hedge Fund Analytics System

A professional quantitative finance system focused on the pharmaceutical sector.

## Quick Start

```bash
# 1. Clone / open the project in VS Code
cd pharma_quant

# 2. Create virtual environment
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment
cp .env.example .env
# Edit .env with your API keys (optional — works without keys)

# 5. Launch dashboard
python main.py
# Open: http://127.0.0.1:8050
```

## Project Structure

```
pharma_quant/
├── config/
│   ├── settings.py          ← All configuration (Pydantic)
│   └── pharma_universe.py   ← 40+ pharma/biotech/ETF tickers
├── ingestion/
│   ├── market_data.py       ← yFinance + Parquet cache
│   ├── fda_data.py          ← openFDA: approvals, recalls, FAERS
│   ├── clinical_trials.py   ← ClinicalTrials.gov v2 API
│   └── news_feed.py         ← RSS + pharma sentiment scoring
├── analytics/
│   ├── technical.py         ← RSI, MACD, Bollinger, ATR, OBV, VWAP
│   └── risk.py              ← Sharpe, Sortino, VaR, CVaR, Beta, Alpha
├── engine/
│   ├── signals.py           ← Momentum, Mean Reversion, Event-Driven
│   └── backtest.py          ← Vectorised backtester with trade log
├── dashboard/
│   ├── app.py               ← Dash app factory
│   ├── layout.py            ← UI layout (6 tabs)
│   ├── callbacks.py         ← Interactive callback logic
│   ├── charts.py            ← Plotly chart factory
│   └── assets/style.css     ← Dark terminal aesthetic
└── main.py                  ← Entry point
```

## Dashboard Tabs

| Tab | Description |
|-----|-------------|
| 📊 Dashboard | KPI cards, normalised performance, correlation heatmap, volatility |
| 📈 Price Analysis | Candlestick + Bollinger + RSI + FDA event overlays |
| ⚗️ Backtest | Run momentum/mean-reversion/event signals, equity curves, metrics |
| 🧬 FDA & Trials | PDUFA dates, drug recalls, clinical trials search |
| 📰 News Feed | RSS sentiment aggregation and trending articles |
| ⚙️ Settings | Cache management, risk parameters, IB connection |

## Adding Features

### New Signal
```python
# engine/signals.py
class MySignal(BaseSignal):
    def __init__(self):
        super().__init__("My Strategy")
    def generate(self, df: pd.DataFrame) -> pd.Series:
        # return pd.Series of {-1, 0, +1}
        ...
```

### New Data Source
```python
# ingestion/my_source.py
class MyDataFetcher(BaseMarketData):  # or standalone class
    def fetch(self) -> pd.DataFrame:
        ...
```

### Sentiment NLP Upgrade
Replace `_pharma_sentiment()` in `ingestion/news_feed.py` with:
```python
from models.sentiment_nlp import FinBERTScorer
scorer = FinBERTScorer()
score = scorer.score(text)
```

### Live Trading (Interactive Brokers)
1. Uncomment `ib_insync` in requirements.txt
2. Start IB TWS or Gateway on port 7497
3. Implement `engine/execution.py` using ib_insync

## API Keys (all optional)
| Key | Purpose | Get it |
|-----|---------|--------|
| `OPENFDA_KEY` | Higher FDA rate limits | api.fda.gov |
| `NEWSAPI_KEY` | NewsAPI headlines | newsapi.org |
| `ALPHA_VANTAGE_KEY` | Alternative price data | alphavantage.co |

## Road Map
- [ ] FinBERT sentiment (`models/sentiment_nlp.py`)
- [ ] Prophet/LSTM price forecasting (`models/price_forecast.py`)
- [ ] Portfolio optimisation (PyPortfolioOpt)
- [ ] Live IB execution (`engine/execution.py`)
- [ ] SEC EDGAR 8-K scraper (`ingestion/sec_filings.py`)
- [ ] VectorBT integration for faster backtests
