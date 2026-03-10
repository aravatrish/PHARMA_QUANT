"""
ingestion/clinical_trials.py
──────────────────────────────
ClinicalTrials.gov v2 API wrapper.
Docs: https://clinicaltrials.gov/data-api/api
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
CT_BASE = "https://clinicaltrials.gov/api/v2"


class ClinicalTrialsFetcher:

    def __init__(self) -> None:
        self.cache_dir = settings.cache_dir / "clinical_trials"
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def _cached_get(self, endpoint: str, params: dict,
                    cache_key: str, ttl_hours: int = 24) -> dict | None:
        path = self.cache_dir / f"{cache_key}.json"
        if path.exists():
            age = (datetime.now().timestamp() - path.stat().st_mtime) / 3600
            if age < ttl_hours:
                with open(path) as f:
                    return json.load(f)
        try:
            r = requests.get(f"{CT_BASE}/{endpoint}", params=params, timeout=20)
            r.raise_for_status()
            data = r.json()
            with open(path, "w") as f:
                json.dump(data, f)
            return data
        except requests.RequestException as e:
            logger.warning("ClinicalTrials API error: %s", e)
            return None

    def search_trials(self, query: str, sponsor: str = "",
                      status: str = "RECRUITING",
                      max_results: int = 50) -> pd.DataFrame:
        """
        Search active or completed trials by keyword and/or sponsor.
        
        Parameters
        ----------
        query : str  — drug name, indication, or keyword
        sponsor : str — company name filter
        status : str — RECRUITING | ACTIVE_NOT_RECRUITING | COMPLETED | ALL
        """
        params: dict = {
            "query.term": query,
            "pageSize": max_results,
            "format": "json",
        }
        if sponsor:
            params["query.spons"] = sponsor
        if status != "ALL":
            params["filter.overallStatus"] = status

        safe = f"{query}_{sponsor}_{status}".replace(" ", "_")[:60]
        data = self._cached_get("studies", params, f"ct_{safe}")

        if not data or "studies" not in data:
            return pd.DataFrame()

        rows = []
        for study in data["studies"]:
            proto = study.get("protocolSection", {})
            id_mod = proto.get("identificationModule", {})
            status_mod = proto.get("statusModule", {})
            design_mod = proto.get("designModule", {})
            sponsor_mod = proto.get("sponsorCollaboratorsModule", {})
            outcomes_mod = proto.get("outcomesModule", {})

            rows.append({
                "nct_id":         id_mod.get("nctId"),
                "title":          id_mod.get("briefTitle", "")[:120],
                "status":         status_mod.get("overallStatus"),
                "start_date":     status_mod.get("startDateStruct", {}).get("date"),
                "completion_date":status_mod.get("completionDateStruct", {}).get("date"),
                "phase":          ", ".join(design_mod.get("phases", [])),
                "enrollment":     design_mod.get("enrollmentInfo", {}).get("count"),
                "sponsor":        sponsor_mod.get("leadSponsor", {}).get("name"),
                "primary_outcome":(outcomes_mod.get("primaryOutcomes") or [{}])[0]
                                   .get("measure", "")[:100],
            })

        df = pd.DataFrame(rows)
        for col in ["start_date", "completion_date"]:
            if col in df.columns:
                df[col] = pd.to_datetime(df[col], errors="coerce")
        return df

    def get_phase3_completions(self, company: str,
                               max_results: int = 30) -> pd.DataFrame:
        """Convenience: fetch recently completed Phase III trials for a company."""
        return self.search_trials(
            query="", sponsor=company,
            status="COMPLETED", max_results=max_results
        )

    def get_trial_detail(self, nct_id: str) -> dict:
        """Fetch full detail for a single trial by NCT ID."""
        data = self._cached_get(
            f"studies/{nct_id}", {}, f"detail_{nct_id}", ttl_hours=72
        )
        return data or {}


# Singleton
clinical_trials = ClinicalTrialsFetcher()
