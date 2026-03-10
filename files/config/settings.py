"""
config/settings.py
──────────────────
Central configuration using Pydantic Settings.
All values can be overridden via environment variables or .env file.
"""

from __future__ import annotations
from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ── App ───────────────────────────────────────────────────────────────────
    debug: bool = True
    app_title: str = "PharmaQuant — Hedge Fund Analytics"
    dash_host: str = "127.0.0.1"
    dash_port: int = 8050

    # ── Paths ─────────────────────────────────────────────────────────────────
    cache_dir: Path = BASE_DIR / "data" / "cache"
    raw_dir: Path = BASE_DIR / "data" / "raw"
    processed_dir: Path = BASE_DIR / "data" / "processed"

    # ── API Keys ──────────────────────────────────────────────────────────────
    alpha_vantage_key: str = ""
    openfda_key: str = ""
    newsapi_key: str = ""

    # ── Interactive Brokers ───────────────────────────────────────────────────
    ib_host: str = "127.0.0.1"
    ib_port: int = 7497
    ib_client_id: int = 1

    # ── Market Data Defaults ──────────────────────────────────────────────────
    default_period: str = "2y"          # yfinance period for initial load
    default_interval: str = "1d"
    cache_ttl_hours: int = 4            # refresh cache every N hours

    # ── Risk Parameters ───────────────────────────────────────────────────────
    risk_free_rate: float = 0.05        # 5% annualised
    confidence_level: float = 0.95      # for VaR / CVaR
    max_position_size: float = 0.20     # 20% max single position

    def ensure_dirs(self) -> None:
        for d in [self.cache_dir, self.raw_dir, self.processed_dir]:
            d.mkdir(parents=True, exist_ok=True)


# Singleton — import this everywhere
settings = Settings()
settings.ensure_dirs()
