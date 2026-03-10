"""
config/pharma_universe.py
─────────────────────────
Curated universe of pharmaceutical, biotech, and med-tech stocks.
Organised by sub-sector for sector-rotation analysis.
"""

from __future__ import annotations

# ── Large-Cap Pharma ──────────────────────────────────────────────────────────
LARGE_CAP_PHARMA: dict[str, str] = {
    "JNJ":  "Johnson & Johnson",
    "PFE":  "Pfizer",
    "MRK":  "Merck & Co.",
    "ABBV": "AbbVie",
    "BMY":  "Bristol-Myers Squibb",
    "LLY":  "Eli Lilly",
    "AZN":  "AstraZeneca",
    "NVS":  "Novartis",
    "GSK":  "GSK plc",
    "SNY":  "Sanofi",
}

# ── Mid-Cap Pharma ────────────────────────────────────────────────────────────
MID_CAP_PHARMA: dict[str, str] = {
    "VTRS": "Viatris",
    "JAZZ": "Jazz Pharmaceuticals",
    "PRGO": "Perrigo",
    "ALKS": "Alkermes",
    "PCRX": "Pacira BioSciences",
}

# ── Large-Cap Biotech ─────────────────────────────────────────────────────────
LARGE_CAP_BIOTECH: dict[str, str] = {
    "AMGN": "Amgen",
    "GILD": "Gilead Sciences",
    "BIIB": "Biogen",
    "VRTX": "Vertex Pharmaceuticals",
    "REGN": "Regeneron",
    "MRNA": "Moderna",
    "BNTX": "BioNTech",
}

# ── Small/Mid Biotech (high event risk — FDA catalysts) ───────────────────────
SPECULATIVE_BIOTECH: dict[str, str] = {
    "ARWR": "Arrowhead Pharmaceuticals",
    "RCKT": "Rocket Pharmaceuticals",
    "BEAM": "Beam Therapeutics",
    "CRSP": "CRISPR Therapeutics",
    "NTLA": "Intellia Therapeutics",
    "EDIT": "Editas Medicine",
    "FATE": "Fate Therapeutics",
}

# ── Med-Tech ──────────────────────────────────────────────────────────────────
MED_TECH: dict[str, str] = {
    "MDT":  "Medtronic",
    "ABT":  "Abbott Laboratories",
    "SYK":  "Stryker",
    "BSX":  "Boston Scientific",
    "EW":   "Edwards Lifesciences",
    "ISRG": "Intuitive Surgical",
}

# ── Sector ETFs (benchmarks) ──────────────────────────────────────────────────
SECTOR_ETFS: dict[str, str] = {
    "XLV":  "Health Care Select SPDR",
    "IBB":  "iShares Nasdaq Biotech ETF",
    "XBI":  "SPDR S&P Biotech ETF",
    "PJP":  "Invesco Dynamic Pharma ETF",
    "SPY":  "S&P 500 ETF (benchmark)",
}

# ── Convenience aggregates ────────────────────────────────────────────────────
ALL_TICKERS: dict[str, str] = {
    **LARGE_CAP_PHARMA,
    **MID_CAP_PHARMA,
    **LARGE_CAP_BIOTECH,
    **SPECULATIVE_BIOTECH,
    **MED_TECH,
    **SECTOR_ETFS,
}

DEFAULT_WATCHLIST: list[str] = [
    "JNJ", "PFE", "MRK", "ABBV", "LLY",
    "AMGN", "GILD", "VRTX", "MRNA",
    "XLV", "IBB", "SPY",
]

SUBSECTORS: dict[str, dict[str, str]] = {
    "Large-Cap Pharma":   LARGE_CAP_PHARMA,
    "Mid-Cap Pharma":     MID_CAP_PHARMA,
    "Large-Cap Biotech":  LARGE_CAP_BIOTECH,
    "Speculative Biotech":SPECULATIVE_BIOTECH,
    "Med-Tech":           MED_TECH,
    "Sector ETFs":        SECTOR_ETFS,
}
