import pandas as pd


def calculate_daily_statistics(df: pd.DataFrame) -> pd.DataFrame:
    columns = [
        "date",
        "avg_price",
        "min_price",
        "max_price",
        "median_price",
        "interval_count",
    ]
    if df.empty:
        return pd.DataFrame(columns=columns)

    df = df.copy()
    if "mtu_start" not in df:
        df["mtu_start"] = pd.to_datetime(df["timestamp_utc"], utc=True)
    else:
        df["mtu_start"] = pd.to_datetime(df["mtu_start"], utc=True)
    df["local_time"] = df["mtu_start"].dt.tz_convert("Europe/Helsinki")
    df["date"] = df["local_time"].dt.date.astype(str)
    if "price_c_kwh" not in df:
        df["price_c_kwh"] = pd.to_numeric(df["price_eur_mwh"]) / 10

    return df.groupby("date", as_index=False).agg(
        avg_price=("price_c_kwh", "mean"),
        min_price=("price_c_kwh", "min"),
        max_price=("price_c_kwh", "max"),
        median_price=("price_c_kwh", "median"),
        interval_count=("price_c_kwh", "count"),
    )[columns]
