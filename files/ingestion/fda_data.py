"""
ingestion/fda_data.py
─────────────────────
Fetches FDA drug approval, recall, and adverse event data via openFDA API.
Docs: https://open.fda.gov/apis/
"""

from __future__ import annotations
import json
import logging
from datetime import datetime
from pathlib import Path

import pandas as pd
import requests

from config.settings import settings

logger = logging.getLogger(__name__)

OPENFDA_BASE = "https://api.fda.gov"


class FDADataFetcher:
    """
    Wraps openFDA endpoints:
      - Drug approvals (drug/nda)
      - Drug recalls
      - Adverse events (FAERS)
    """

    def __init__(self) -> None:
        self.api_key = settings.openfda_key
        self.cache_dir = settings.cache_dir / "fda"
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def _params(self, extra: dict | None = None) -> dict:
        p = {}
        if self.api_key:
            p["api_key"] = self.api_key
        if extra:
            p.update(extra)
        return p

    def _cached_get(self, url: str, params: dict, cache_key: str,
                    ttl_hours: int = 24) -> dict | None:
        path = self.cache_dir / f"{cache_key}.json"
        if path.exists():
            age_h = (datetime.now().timestamp() - path.stat().st_mtime) / 3600
            if age_h < ttl_hours:
                with open(path) as f:
                    return json.load(f)
        try:
            r = requests.get(url, params=params, timeout=15)
            r.raise_for_status()
            data = r.json()
            with open(path, "w") as f:
                json.dump(data, f)
            return data
        except requests.RequestException as e:
            logger.warning("FDA API error: %s", e)
            return None

    # ── Drug Approvals ────────────────────────────────────────────────────────
    def get_drug_approvals(self, company_name: str,
                           limit: int = 100) -> pd.DataFrame:
        """
        Search FDA drug approvals by company name.
        Returns DataFrame with columns: application_number, brand_name,
        generic_name, manufacturer, approval_date, product_type.
        """
        url = f"{OPENFDA_BASE}/drug/nda.json"
        params = self._params({
            "search": f'sponsor_name:"{company_name}"',
            "limit": limit,
        })
        key = f"approvals_{company_name.replace(' ', '_')}_{limit}"
        data = self._cached_get(url, params, key)

        if not data or "results" not in data:
            return pd.DataFrame()

        rows = []
        for r in data["results"]:
            for product in r.get("products", [{}]):
                rows.append({
                    "application_number": r.get("application_number"),
                    "brand_name": product.get("brand_name"),
                    "generic_name": product.get("dosage_form"),
                    "manufacturer": r.get("sponsor_name"),
                    "approval_date": product.get("marketing_status"),
                    "product_type": product.get("product_type"),
                })

        return pd.DataFrame(rows)

    # ── Drug Recalls ──────────────────────────────────────────────────────────
    def get_drug_recalls(self, limit: int = 50) -> pd.DataFrame:
        """
        Fetch recent drug recalls from FDA enforcement endpoint.
        Returns DataFrame sorted by recall_initiation_date descending.
        """
        url = f"{OPENFDA_BASE}/drug/enforcement.json"
        params = self._params({
            "search": "status:Ongoing",
            "limit": limit,
            "sort": "recall_initiation_date:desc",
        })
        data = self._cached_get(url, params, f"recalls_{limit}", ttl_hours=12)

        if not data or "results" not in data:
            return pd.DataFrame()

        records = []
        for r in data["results"]:
            records.append({
                "recall_date":    r.get("recall_initiation_date"),
                "company":        r.get("recalling_firm"),
                "brand_name":     r.get("brand_name"),
                "reason":         r.get("reason_for_recall", "")[:200],
                "classification": r.get("classification"),  # Class I/II/III
                "status":         r.get("status"),
                "voluntary":      r.get("voluntary_mandated"),
            })

        df = pd.DataFrame(records)
        if "recall_date" in df.columns:
            df["recall_date"] = pd.to_datetime(df["recall_date"], errors="coerce")
            df = df.sort_values("recall_date", ascending=False)
        return df

    # ── Adverse Events (FAERS) ────────────────────────────────────────────────
    def get_adverse_events_summary(self, drug_name: str,
                                   limit: int = 10) -> pd.DataFrame:
        """
        Aggregate adverse event counts for a drug from FAERS.
        Returns top reactions with counts.
        """
        url = f"{OPENFDA_BASE}/drug/event.json"
        params = self._params({
            "search": f'patient.drug.medicinalproduct:"{drug_name}"',
            "count": "patient.reaction.reactionmeddrapt.exact",
            "limit": limit,
        })
        key = f"ae_{drug_name.replace(' ', '_')}_{limit}"
        data = self._cached_get(url, params, key)

        if not data or "results" not in data:
            return pd.DataFrame()

        return pd.DataFrame(data["results"]).rename(
            columns={"term": "reaction", "count": "report_count"}
        )

    # ── PDUFA / Action Dates ─────────────────────────────────────────────────
    def get_upcoming_pdufa_dates(self) -> pd.DataFrame:
        """
        Placeholder: In production, scrape FDA's PDUFA calendar or use a
        commercial data provider. Returns a static sample for now.
        
        TO EXPAND: Subscribe to BioPharmCatalyst, Evaluate Pharma, or
        scrape https://www.fda.gov/patients/drug-development-process/
        """
        sample = [
            {"ticker": "MRNA", "drug": "mRNA-1345 RSV vaccine",
             "pdufa_date": "2025-05-12", "indication": "RSV adults 60+"},
            {"ticker": "VRTX", "drug": "Suzetrigine",
             "pdufa_date": "2025-07-30", "indication": "Acute pain"},
            {"ticker": "BIIB", "drug": "Lecanemab",
             "pdufa_date": "2025-09-01", "indication": "Early Alzheimer's"},
        ]
        df = pd.DataFrame(sample)
        df["pdufa_date"] = pd.to_datetime(df["pdufa_date"])
        return df


# Module-level singleton
fda_data = FDADataFetcher()
