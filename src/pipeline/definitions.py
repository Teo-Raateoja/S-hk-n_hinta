from datetime import datetime, timedelta, timezone

import pandas as pd
from dagster import Definitions, ScheduleDefinition, asset, define_asset_job

from src.analytics.calculations import calculate_daily_statistics
from src.database.database import create_database, insert_prices, insert_statistics
from src.ingestion.fetch_data import fetch_day, fetch_latest
from src.transformation.clean_data import clean_data

# voiko joku kertoa miks tää paska ei ikinä toimi???? joku helvetin 2h menny et sai tänki pätkän toimimaa
# all my homies hate dagster

@asset(description="Hakee Volton APIsta viimeisten 30 päivän raakadataa.")
def raw_prices() -> list[dict]:
    today = datetime.now(timezone.utc).date()
    payloads = []
    for offset in range(30):
        day = today - timedelta(days=29 - offset)
        payload = fetch_day(day)
        if payload["rows"]:
            payloads.append(payload)
    payloads.append(fetch_latest())
    return payloads


@asset(description="Puhdistaa hinnat ja rikastaa ne yksiköillä sekä paikallisella päivämäärällä.")
def cleaned_prices(raw_prices: list[dict]) -> pd.DataFrame:
    frames = [clean_data(payload) for payload in raw_prices]
    if not frames:
        return clean_data({"rows": []})

    prices = pd.concat(frames, ignore_index=True)
    if prices.empty:
        return prices

    prices = (
        prices.drop_duplicates(subset=["mtu_start"], keep="first")
        .sort_values("mtu_start")
        .reset_index(drop=True)
    )
    prices["timestamp_utc"] = prices["mtu_start"].dt.strftime(
        "%Y-%m-%dT%H:%M:%S+00:00"
    )
    prices["fetched_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    return prices


@asset(description="Tallentaa puhdistetut alkuperäiset ja muunnetut hinnat SQLiteen.")
def stored_prices(cleaned_prices: pd.DataFrame) -> int:
    connection = create_database()
    try:
        return insert_prices(cleaned_prices, connection)
    finally:
        connection.close()


@asset(description="Laskee ja tallentaa Suomen paikallispäivän hintatilastot.")
def daily_statistics(
    stored_prices: int,
    cleaned_prices: pd.DataFrame,
) -> int:
    statistics = calculate_daily_statistics(cleaned_prices)
    connection = create_database()
    try:
        return insert_statistics(statistics, connection)
    finally:
        connection.close()


daily_refresh_job = define_asset_job(
    name="spot_prices_refresh_job",
    selection=[raw_prices, cleaned_prices, stored_prices, daily_statistics],
)

daily_refresh_schedule = ScheduleDefinition(
    job=daily_refresh_job,
    cron_schedule="15 14 * * *",
    execution_timezone="Europe/Helsinki",
)

defs = Definitions(
    assets=[raw_prices, cleaned_prices, stored_prices, daily_statistics],
    jobs=[daily_refresh_job],
    schedules=[daily_refresh_schedule],
)
