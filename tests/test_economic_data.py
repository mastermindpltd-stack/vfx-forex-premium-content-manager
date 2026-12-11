import httpx
import pytest

from backend.research.economic_data import BEAClient, BLSClient, FREDClient


def test_fred_observations_preserve_observation_and_vintage_dates():
    def handler(request):
        assert request.url.params["series_id"] == "DGS10"
        assert request.url.params["file_type"] == "json"
        return httpx.Response(200, json={"observations": [{
            "date": "2026-12-10", "value": "4.25",
            "realtime_start": "2026-12-11", "realtime_end": "9999-12-31",
        }]})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    try:
        rows = FREDClient("test-key", client=client).fetch_observations("DGS10")
        assert rows[0].observation_period == "2026-12-10"
        assert rows[0].vintage_start == "2026-12-11"
        assert rows[0].retrieved_at.endswith("Z")
    finally:
        client.close()


def test_fred_requires_api_key():
    with pytest.raises(RuntimeError, match="FRED_API_KEY"):
        FREDClient(None).fetch_observations("DGS10")


def test_bls_v1_request_preserves_period_not_fake_release_date():
    def handler(request):
        assert request.url.path.endswith("/v1/timeseries/data/")
        payload = __import__("json").loads(request.content)
        assert payload["seriesid"] == ["LNS14000000"]
        return httpx.Response(200, json={"status": "REQUEST_SUCCEEDED", "Results": {
            "series": [{"seriesID": "LNS14000000", "data": [{
                "year": "2026", "period": "M11", "value": "4.2",
                "footnotes": [{"text": "Preliminary"}],
            }]}]
        }})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    try:
        rows = BLSClient(client=client).fetch_series(["LNS14000000"], start_year=2026, end_year=2026)
        assert rows[0].observation_period == "2026-M11"
        assert rows[0].value == "4.2"
        assert rows[0].footnotes == "Preliminary"
    finally:
        client.close()


def test_bls_registered_client_uses_v2_and_registration_key():
    def handler(request):
        assert request.url.path.endswith("/v2/timeseries/data/")
        assert __import__("json").loads(request.content)["registrationkey"] == "registered"
        return httpx.Response(200, json={"status": "REQUEST_SUCCEEDED", "Results": {"series": []}})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    try:
        assert BLSClient("registered", client=client).fetch_series(
            ["LNS14000000"], start_year=2025, end_year=2026
        ) == []
    finally:
        client.close()


def test_bea_client_parses_data_without_inventing_release_timestamp():
    def handler(request):
        assert request.url.params["method"] == "GetData"
        assert request.url.params["datasetname"] == "NIPA"
        return httpx.Response(200, json={"BEAAPI": {"Results": {"Data": [
            {"TimePeriod": "2026Q3", "DataValue": "123.4", "LineDescription": "GDP"}
        ]}}})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    try:
        rows = BEAClient("test-key", client=client).get_data("NIPA", TableName="T10101", Frequency="Q")
        assert rows[0]["observation_period"] == "2026Q3"
        assert rows[0]["value"] == "123.4"
        assert "published_at" not in rows[0]
    finally:
        client.close()


def test_bea_requires_api_key():
    with pytest.raises(RuntimeError, match="BEA_API_KEY"):
        BEAClient(None).get_data("NIPA", TableName="T10101")

def test_bls_v1_enforces_ten_year_window():
    with pytest.raises(ValueError, match="at most 10 years"):
        BLSClient().fetch_series(["LNS14000000"], start_year=2015, end_year=2025)


def test_bls_v2_enforces_twenty_year_window():
    with pytest.raises(ValueError, match="at most 20 years"):
        BLSClient("registered").fetch_series(["LNS14000000"], start_year=2005, end_year=2025)
