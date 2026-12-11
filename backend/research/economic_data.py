"""Structured macroeconomic data clients.

Observation periods are never relabelled as publication dates. Every record carries
retrieval time and source endpoint; release timestamps must come from an official
release feed or a separately documented release calendar.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any

import httpx


FRED_BASE = "https://api.stlouisfed.org/fred"
BLS_BASE = "https://api.bls.gov/publicAPI"
BEA_BASE = "https://apps.bea.gov/api/data"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


@dataclass(frozen=True, slots=True)
class EconomicObservation:
    provider: str
    dataset_or_series: str
    observation_period: str
    value: str
    retrieved_at: str
    source_endpoint: str
    vintage_start: str | None = None
    vintage_end: str | None = None
    unit: str | None = None
    footnotes: str | None = None


def _json_response(response: httpx.Response) -> dict[str, Any]:
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, dict):
        raise ValueError("API response must be a JSON object")
    return payload


class FREDClient:
    def __init__(self, api_key: str | None, *, client: httpx.Client | None = None):
        self.api_key = (api_key or "").strip()
        self.client = client

    def fetch_observations(
        self, series_id: str, *, observation_start: str | None = None,
        observation_end: str | None = None, limit: int = 1000,
    ) -> list[EconomicObservation]:
        if not self.api_key:
            raise RuntimeError("FRED_API_KEY is required; add it as a GitHub Actions Secret or local environment variable")
        if not series_id.strip() or not 1 <= limit <= 100000:
            raise ValueError("A valid series ID and limit from 1 to 100000 are required")
        params: dict[str, Any] = {
            "series_id": series_id,
            "api_key": self.api_key,
            "file_type": "json",
            "limit": limit,
            "sort_order": "desc",
        }
        if observation_start:
            params["observation_start"] = observation_start
        if observation_end:
            params["observation_end"] = observation_end
        own = self.client is None
        client = self.client or httpx.Client(timeout=httpx.Timeout(20.0, connect=5.0))
        try:
            response = client.get(f"{FRED_BASE}/series/observations", params=params)
            payload = _json_response(response)
        finally:
            if own:
                client.close()
        retrieved = utc_now()
        rows = payload.get("observations")
        if not isinstance(rows, list):
            raise ValueError("FRED response did not contain an observations list")
        return [
            EconomicObservation(
                provider="FRED",
                dataset_or_series=series_id,
                observation_period=str(row.get("date", "")),
                value=str(row.get("value", "")),
                retrieved_at=retrieved,
                source_endpoint=f"{FRED_BASE}/series/observations",
                vintage_start=row.get("realtime_start"),
                vintage_end=row.get("realtime_end"),
            )
            for row in rows if row.get("date") and row.get("value") not in (None, "")
        ]


class BLSClient:
    def __init__(self, registration_key: str | None = None, *, client: httpx.Client | None = None):
        self.registration_key = (registration_key or "").strip()
        self.client = client

    def fetch_series(
        self, series_ids: list[str], *, start_year: int, end_year: int,
    ) -> list[EconomicObservation]:
        if not series_ids or len(series_ids) > (50 if self.registration_key else 25):
            raise ValueError("BLS series count exceeds the supported request limit")
        if start_year > end_year:
            raise ValueError("start_year must not exceed end_year")
        version = "v2" if self.registration_key else "v1"
        max_years = 20 if version == "v2" else 10
        if end_year - start_year + 1 > max_years:
            raise ValueError(f"BLS {version} supports at most {max_years} years per request")
        endpoint = f"{BLS_BASE}/{version}/timeseries/data/"
        body: dict[str, Any] = {
            "seriesid": series_ids,
            "startyear": str(start_year),
            "endyear": str(end_year),
        }
        if self.registration_key:
            body["registrationkey"] = self.registration_key
        own = self.client is None
        client = self.client or httpx.Client(timeout=httpx.Timeout(20.0, connect=5.0))
        try:
            response = client.post(endpoint, json=body)
            payload = _json_response(response)
        finally:
            if own:
                client.close()
        if payload.get("status") != "REQUEST_SUCCEEDED":
            raise ValueError(f"BLS API request failed: {payload.get('message', payload.get('status'))}")
        retrieved = utc_now()
        series = payload.get("Results", {}).get("series", [])
        records: list[EconomicObservation] = []
        for group in series:
            sid = str(group.get("seriesID", ""))
            for row in group.get("data", []):
                period = f"{row.get('year', '')}-{row.get('period', '')}"
                if not sid or not row.get("value") or not period.strip("-"):
                    continue
                footnotes = "; ".join(
                    str(note.get("text", "")).strip()
                    for note in row.get("footnotes", [])
                    if isinstance(note, dict) and note.get("text")
                )
                records.append(EconomicObservation(
                    provider="BLS",
                    dataset_or_series=sid,
                    observation_period=period,
                    value=str(row["value"]),
                    retrieved_at=retrieved,
                    source_endpoint=endpoint,
                    unit=None,
                    footnotes=footnotes or None,
                ))
        return records


class BEAClient:
    def __init__(self, api_key: str | None, *, client: httpx.Client | None = None):
        self.api_key = (api_key or "").strip()
        self.client = client

    def get_data(self, dataset_name: str, **parameters: str) -> list[dict[str, Any]]:
        if not self.api_key:
            raise RuntimeError("BEA_API_KEY is required; add it as a GitHub Actions Secret or local environment variable")
        if not dataset_name.strip():
            raise ValueError("dataset_name is required")
        params = {
            "UserID": self.api_key,
            "method": "GetData",
            "datasetname": dataset_name,
            "ResultFormat": "JSON",
            **parameters,
        }
        own = self.client is None
        client = self.client or httpx.Client(timeout=httpx.Timeout(20.0, connect=5.0))
        try:
            response = client.get(BEA_BASE, params=params)
            payload = _json_response(response)
        finally:
            if own:
                client.close()
        root = payload.get("BEAAPI", {}).get("Results", {})
        if root.get("Error"):
            error = root["Error"]
            raise ValueError(f"BEA API error: {error.get('APIErrorDescription', error)}")
        data = root.get("Data", [])
        if isinstance(data, dict):
            data = data.get("Data", [data])
        if not isinstance(data, list):
            raise ValueError("BEA response did not contain a data list")
        return [
            {
                "provider": "BEA",
                "dataset": dataset_name,
                "observation_period": str(row.get("TimePeriod", "")),
                "value": str(row.get("DataValue", "")),
                "line_description": row.get("LineDescription"),
                "retrieved_at": utc_now(),
                "source_endpoint": BEA_BASE,
                "raw_fields": row,
            }
            for row in data if isinstance(row, dict)
        ]


def observations_to_dicts(items: list[EconomicObservation]) -> list[dict[str, Any]]:
    return [asdict(item) for item in items]
