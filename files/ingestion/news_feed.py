"""
ingestion/news_feed.py
──────────────────────
RSS-based pharma news aggregator with basic sentiment scoring.
Uses TextBlob for lightweight sentiment (no GPU required).
Swap for FinBERT in models/sentiment_nlp.py when you want accuracy.
"""

from __future__ import annotations
import hashlib
import json
import logging
from datetime import datetime, timedelta
from pathlib import Path

import feedparser
import pandas as pd

from config.settings import settings

logger = logging.getLogger(__name__)

# Free RSS feeds relevant to pharma/biotech — add or remove as needed
RSS_FEEDS: dict[str, str] = {
    "FDA News":          "https://www.fda.gov/about-fda/contact-fda/stay-informed/rss-feeds/fda-news-releases/rss.xml",
    "BioPharma Dive":    "https://www.biopharmadive.com/feeds/news/",
    "STAT News":         "https://www.statnews.com/feed/",
    "FiercePharma":      "https://www.fiercepharma.com/rss/xml",
    "Endpoints News":    "https://endpts.com/feed/",
    "Reuters Health":    "https://feeds.reuters.com/reuters/healthNews",
}

# Simple keyword → sentiment mapping for pharma-specific terms
POSITIVE_SIGNALS = [
    "approved", "approval", "fda approves", "breakthrough", "success",
    "positive results", "phase 3 success", "statistically significant",
    "met primary endpoint", "accelerated approval", "priority review",
]
NEGATIVE_SIGNALS = [
    "rejected", "complete response letter", "crl", "failed", "failure",
    "safety concern", "recall", "warning letter", "clinical hold",
    "missed endpoint", "discontinued", "adverse event",
]


def _pharma_sentiment(text: str) -> float:
    """
    Rule-based pharma-domain sentiment score in [-1.0, +1.0].
    Positive keywords → +0.15 each, Negative → -0.15 each, capped at ±1.
    Replace this with FinBERT for production-quality NLP.
    """
    text_l = text.lower()
    score = 0.0
    for kw in POSITIVE_SIGNALS:
        if kw in text_l:
            score += 0.15
    for kw in NEGATIVE_SIGNALS:
        if kw in text_l:
            score -= 0.15
    return max(-1.0, min(1.0, score))


class NewsFeedFetcher:

    def __init__(self) -> None:
        self.cache_dir = settings.cache_dir / "news"
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def _cache_key(self, url: str) -> str:
        return hashlib.md5(url.encode()).hexdigest()[:12]

    def _is_fresh(self, path: Path, hours: int = 2) -> bool:
        if not path.exists():
            return False
        age = datetime.now() - datetime.fromtimestamp(path.stat().st_mtime)
        return age < timedelta(hours=hours)

    def fetch_feed(self, source_name: str, url: str,
                   max_articles: int = 20) -> list[dict]:
        path = self.cache_dir / f"{self._cache_key(url)}.json"

        if self._is_fresh(path):
            with open(path) as f:
                return json.load(f)

        try:
            feed = feedparser.parse(url)
        except Exception as e:
            logger.warning("Could not parse feed %s: %s", source_name, e)
            return []

        articles = []
        for entry in feed.entries[:max_articles]:
            title   = entry.get("title", "")
            summary = entry.get("summary", "")
            full_text = f"{title} {summary}"

            articles.append({
                "source":    source_name,
                "title":     title,
                "summary":   summary[:300],
                "url":       entry.get("link", ""),
                "published": entry.get("published", ""),
                "sentiment": _pharma_sentiment(full_text),
            })

        with open(path, "w") as f:
            json.dump(articles, f)
        return articles

    def get_all_news(self, max_per_feed: int = 15) -> pd.DataFrame:
        """
        Pull from all configured RSS feeds, score sentiment, return DataFrame.
        Sorted by published date (most recent first).
        """
        all_articles: list[dict] = []
        for name, url in RSS_FEEDS.items():
            articles = self.fetch_feed(name, url, max_per_feed)
            all_articles.extend(articles)
            logger.debug("Fetched %d articles from %s", len(articles), name)

        if not all_articles:
            return pd.DataFrame()

        df = pd.DataFrame(all_articles)
        df["published"] = pd.to_datetime(df["published"], errors="coerce", utc=True)
        df = df.sort_values("published", ascending=False).reset_index(drop=True)
        return df

    def get_ticker_news(self, ticker: str, company_name: str = "",
                        max_per_feed: int = 15) -> pd.DataFrame:
        """
        Filter news DataFrame for articles mentioning a specific ticker or company.
        """
        df = self.get_all_news(max_per_feed)
        if df.empty:
            return df

        search_terms = [ticker.lower()]
        if company_name:
            search_terms.append(company_name.lower()[:10])

        mask = df["title"].str.lower().apply(
            lambda t: any(term in t for term in search_terms)
        )
        return df[mask].reset_index(drop=True)

    def aggregate_sentiment(self, df: pd.DataFrame,
                             freq: str = "1D") -> pd.DataFrame:
        """
        Resample news DataFrame to daily/weekly average sentiment.
        Returns DataFrame with columns: date, avg_sentiment, article_count.
        """
        if df.empty or "published" not in df.columns:
            return pd.DataFrame()

        df2 = df.set_index("published").sort_index()
        agg = df2["sentiment"].resample(freq).agg(
            avg_sentiment="mean", article_count="count"
        ).reset_index()
        agg.rename(columns={"published": "date"}, inplace=True)
        return agg.dropna(subset=["avg_sentiment"])


# Singleton
news_feed = NewsFeedFetcher()
