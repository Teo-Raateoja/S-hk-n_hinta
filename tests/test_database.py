import pandas as pd

from src.database.database import (
    create_database,
    get_prices,
    get_statistics,
    insert_prices,
    insert_statistics,
)


def test_prices_keep_original_and_converted_values_and_are_idempotent(tmp_path):
    connection = create_database(tmp_path / "electricity.db")
    prices = pd.DataFrame(
        [
            {
                "timestamp_utc": "2026-12-05T22:00:00+00:00",
                "price_eur_mwh": 50,
                "price_c_kwh": 5,
                "interval_minutes": 15,
            }
        ]
    )

    assert insert_prices(prices, connection) == 1
    assert insert_prices(prices, connection) == 1
    loaded = get_prices("2026-12-06", "2026-12-07", connection)
    assert len(loaded) == 1
    assert loaded.iloc[0]["price_eur_mwh"] == 50
    assert loaded.iloc[0]["price_c_kwh"] == 5
    assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    connection.close()


def test_daily_statistics_upsert_and_date_filter(tmp_path):
    connection = create_database(tmp_path / "statistics.db")
    stats = pd.DataFrame(
        [
            {
                "date": "2026-12-06",
                "avg_price": 5,
                "min_price": 2,
                "max_price": 8,
                "median_price": 5,
                "interval_count": 4,
            }
        ]
    )

    assert insert_statistics(stats, connection) == 1
    assert insert_statistics(stats, connection) == 1
    assert len(get_statistics("2026-12-06", "2026-12-07", connection)) == 1
    connection.close()
