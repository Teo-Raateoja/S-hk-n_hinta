from datetime import date

from src.ingestion.fetch_data import fetch_day, fetch_latest


class FakeResponse:
    status_code = 200

    def raise_for_status(self):
        return None

    def json(self):
        return {"rows": [{"mtu_start": "2026-12-05T00:00:00Z"}]}


def test_fetch_day_requests_expected_endpoint(monkeypatch):
    seen = {}

    def fake_get(url, timeout):
        seen["url"] = url
        seen["timeout"] = timeout
        return FakeResponse()

    monkeypatch.setattr("src.ingestion.fetch_data.requests.get", fake_get)

    payload = fetch_day(date(2026, 12, 5))

    assert payload["rows"]
    assert seen["url"].endswith("/2026-12-05.json")
    assert seen["timeout"] == 30


def test_fetch_latest_returns_json_rows(monkeypatch):
    monkeypatch.setattr(
        "src.ingestion.fetch_data.requests.get",
        lambda url, timeout: FakeResponse(),
    )
    assert len(fetch_latest()["rows"]) == 1
