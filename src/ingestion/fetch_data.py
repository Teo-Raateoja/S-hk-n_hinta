from datetime import date
from typing import Iterable

import requests


BASE_URL = "https://public-data.volton.energy/v1/day-ahead-spot-fi"
TIMEOUT_SECONDS = 30


def _validate_payload(payload: object) -> dict:
    if not isinstance(payload, dict) or not isinstance(payload.get("rows"), list):
        raise ValueError("Odottamaton Volton API:n JSON-vastaus.")
    return payload


def fetch_day(day: date) -> dict:
    response = requests.get(
        f"{BASE_URL}/{day.isoformat()}.json",
        timeout=TIMEOUT_SECONDS,
    )
    if response.status_code == 404:
        return {"rows": []}
    response.raise_for_status()
    return _validate_payload(response.json())


def fetch_latest() -> dict:
    response = requests.get(f"{BASE_URL}/latest.json", timeout=TIMEOUT_SECONDS)
    response.raise_for_status()
    return _validate_payload(response.json())


def fetch_days(days: Iterable[date]) -> list[dict]:
    payloads = []
    for day in days:
        payload = fetch_day(day)
        if payload["rows"]:
            payloads.append(payload)
    return payloads
