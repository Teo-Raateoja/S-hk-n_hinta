import sqlite3
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = PROJECT_ROOT / "data" / "electricity.db"
FINLAND = ZoneInfo("Europe/Helsinki")

VOLTON_SOURCE = {
    "name": "Volton Public Data",
    "url": "https://public-data.volton.energy/v1/day-ahead-spot-fi/",
    "license": "CC-BY-4.0",
}


def create_database(db_path: Path | str = DB_PATH) -> sqlite3.Connection:
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    create_tables(connection)
    insert_data_source(connection)
    return connection


def create_tables(connection: sqlite3.Connection) -> None:
    connection.execute("PRAGMA foreign_keys = ON")
    connection.executescript(
        """
        CREATE TABLE IF NOT EXISTS data_sources (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL UNIQUE,
            url TEXT NOT NULL,
            license TEXT
        );

        CREATE TABLE IF NOT EXISTS spot_prices (
            id INTEGER PRIMARY KEY,
            source_id INTEGER NOT NULL,
            timestamp_utc TEXT NOT NULL,
            price_eur_mwh REAL NOT NULL,
            price_c_kwh REAL NOT NULL,
            interval_minutes INTEGER NOT NULL,
            fetched_at TEXT NOT NULL,
            UNIQUE(source_id, timestamp_utc),
            FOREIGN KEY(source_id) REFERENCES data_sources(id)
        );

        CREATE TABLE IF NOT EXISTS daily_statistics (
            id INTEGER PRIMARY KEY,
            date TEXT NOT NULL UNIQUE,
            avg_price REAL NOT NULL,
            min_price REAL NOT NULL,
            max_price REAL NOT NULL,
            median_price REAL NOT NULL,
            interval_count INTEGER NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_spot_prices_timestamp_utc
        ON spot_prices(timestamp_utc);
        """
    )
    connection.commit()


def insert_data_source(connection: sqlite3.Connection) -> int:
    connection.execute(
        """
        INSERT INTO data_sources (name, url, license)
        VALUES (:name, :url, :license)
        ON CONFLICT(name) DO UPDATE SET
            url = excluded.url,
            license = excluded.license
        """,
        VOLTON_SOURCE,
    )
    connection.commit()
    row = connection.execute(
        "SELECT id FROM data_sources WHERE name = ?",
        (VOLTON_SOURCE["name"],),
    ).fetchone()
    return int(row["id"])


def insert_prices(
    df: pd.DataFrame,
    connection: sqlite3.Connection | None = None,
    source_id: int | None = None,
) -> int:
    if df.empty:
        return 0

    owns_connection = connection is None
    connection = connection or create_database()
    try:
        if source_id is None:
            source_id = insert_data_source(connection)

        required = {"timestamp_utc", "price_eur_mwh", "price_c_kwh"}
        missing = required.difference(df.columns)
        if missing:
            raise ValueError(
                f"Puuttuvat hintasarakkeet: {', '.join(sorted(missing))}"
            )

        records = df.copy()
        records["source_id"] = source_id
        if "interval_minutes" not in records:
            records["interval_minutes"] = 60
        if "fetched_at" not in records:
            records["fetched_at"] = datetime.now().astimezone().isoformat(
                timespec="seconds"
            )

        connection.executemany(
            """
            INSERT INTO spot_prices (
                source_id, timestamp_utc, price_eur_mwh, price_c_kwh,
                interval_minutes, fetched_at
            ) VALUES (
                :source_id, :timestamp_utc, :price_eur_mwh, :price_c_kwh,
                :interval_minutes, :fetched_at
            )
            ON CONFLICT(source_id, timestamp_utc) DO UPDATE SET
                price_eur_mwh = excluded.price_eur_mwh,
                price_c_kwh = excluded.price_c_kwh,
                interval_minutes = excluded.interval_minutes,
                fetched_at = excluded.fetched_at
            """,
            records.to_dict(orient="records"),
        )
        connection.commit()
        return len(records)
    finally:
        if owns_connection:
            connection.close()


def insert_statistics(
    df: pd.DataFrame,
    connection: sqlite3.Connection | None = None,
) -> int:
    if df.empty:
        return 0

    owns_connection = connection is None
    connection = connection or create_database()
    try:
        required = {
            "date",
            "avg_price",
            "min_price",
            "max_price",
            "median_price",
            "interval_count",
        }
        missing = required.difference(df.columns)
        if missing:
            raise ValueError(
                f"Puuttuvat tilastesarakkeet: {', '.join(sorted(missing))}"
            )

        connection.executemany(
            """
            INSERT INTO daily_statistics (
                date, avg_price, min_price, max_price,
                median_price, interval_count
            ) VALUES (
                :date, :avg_price, :min_price, :max_price,
                :median_price, :interval_count
            )
            ON CONFLICT(date) DO UPDATE SET
                avg_price = excluded.avg_price,
                min_price = excluded.min_price,
                max_price = excluded.max_price,
                median_price = excluded.median_price,
                interval_count = excluded.interval_count
            """,
            df.to_dict(orient="records"),
        )
        connection.commit()
        return len(df)
    finally:
        if owns_connection:
            connection.close()


def _utc_date_boundary(day: str) -> str:
    local_midnight = datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=FINLAND)
    return local_midnight.astimezone(ZoneInfo("UTC")).isoformat(timespec="seconds")


def get_prices(
    start: str,
    end: str,
    connection: sqlite3.Connection | None = None,
) -> pd.DataFrame:
    owns_connection = connection is None
    connection = connection or create_database()
    try:
        rows = connection.execute(
            """
            SELECT timestamp_utc, price_eur_mwh, price_c_kwh,
                   interval_minutes, fetched_at
            FROM spot_prices
            WHERE timestamp_utc >= ? AND timestamp_utc < ?
            ORDER BY timestamp_utc
            """,
            (_utc_date_boundary(start), _utc_date_boundary(end)),
        ).fetchall()
        return pd.DataFrame(
            [dict(row) for row in rows],
            columns=[
                "timestamp_utc",
                "price_eur_mwh",
                "price_c_kwh",
                "interval_minutes",
                "fetched_at",
            ],
        )
    finally:
        if owns_connection:
            connection.close()


def get_statistics(
    start: str,
    end: str,
    connection: sqlite3.Connection | None = None,
) -> pd.DataFrame:
    owns_connection = connection is None
    connection = connection or create_database()
    try:
        rows = connection.execute(
            """
            SELECT date, avg_price, min_price, max_price,
                   median_price, interval_count
            FROM daily_statistics
            WHERE date >= date(?) AND date < date(?)
            ORDER BY date
            """,
            (start, end),
        ).fetchall()
        return pd.DataFrame(
            [dict(row) for row in rows],
            columns=[
                "date",
                "avg_price",
                "min_price",
                "max_price",
                "median_price",
                "interval_count",
            ],
        )
    finally:
        if owns_connection:
            connection.close()
