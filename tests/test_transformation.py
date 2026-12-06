from src.analytics.calculations import calculate_daily_statistics
from src.transformation.clean_data import clean_data


def test_clean_data_drops_invalid_and_duplicate_rows_and_keeps_negative_price():
    payload = {
        "meta": {"resolution_minutes": 15},
        "rows": [
            {"mtu_start": "invalid", "price_eur_mwh": 20},
            {"mtu_start": "2026-12-05T22:00:00Z", "price_eur_mwh": "bad"},
            {"mtu_start": "2026-12-05T22:15:00Z", "price_eur_mwh": -20},
            {"mtu_start": "2026-12-05T22:15:00Z", "price_eur_mwh": 30},
        ],
    }

    cleaned = clean_data(payload)

    assert len(cleaned) == 1
    assert cleaned.iloc[0]["price_eur_mwh"] == -20
    assert cleaned.iloc[0]["price_c_kwh"] == -2
    assert cleaned.iloc[0]["interval_minutes"] == 15
    assert cleaned.iloc[0]["date"] == "2026-12-06"


def test_daily_statistics_aggregate_by_finland_local_date():
    cleaned = clean_data(
        {
            "meta": {"resolution_minutes": 15},
            "rows": [
                {"mtu_start": "2026-12-05T22:00:00Z", "price_eur_mwh": 20},
                {"mtu_start": "2026-12-05T22:15:00Z", "price_eur_mwh": 40},
            ],
        }
    )

    stats = calculate_daily_statistics(cleaned).iloc[0]

    assert stats["date"] == "2026-12-06"
    assert stats["avg_price"] == 3
    assert stats["min_price"] == 2
    assert stats["max_price"] == 4
    assert stats["median_price"] == 3
    assert stats["interval_count"] == 2
