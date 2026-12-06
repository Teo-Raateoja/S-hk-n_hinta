import pandas as pd


def clean_data(payload: dict) -> pd.DataFrame:
    df = pd.DataFrame(payload.get("rows", []))
    if df.empty:
        return pd.DataFrame(
            columns=[
                "mtu_start",
                "price_eur_mwh",
                "price_c_kwh",
                "interval_minutes",
                "local_time",
                "date",
            ]
        )

    required = {"mtu_start", "price_eur_mwh"}
    missing = required.difference(df.columns)
    if missing:
        raise ValueError(
            f"API-riviltä puuttuvat kentät: {', '.join(sorted(missing))}"
        )

    df = df.copy()
    df["mtu_start"] = pd.to_datetime(
        df["mtu_start"],
        utc=True,
        errors="coerce",
        format="ISO8601",
    )
    df["price_eur_mwh"] = pd.to_numeric(
        df["price_eur_mwh"],
        errors="coerce",
    )
    df = df.dropna(subset=["mtu_start", "price_eur_mwh"])
    df = df.drop_duplicates(subset=["mtu_start"], keep="first")
    df = df.sort_values("mtu_start").reset_index(drop=True)
    df["price_c_kwh"] = df["price_eur_mwh"] / 10

    fallback_minutes = int(payload.get("meta", {}).get("resolution_minutes", 60))
    differences = df["mtu_start"].diff().dt.total_seconds().div(60)
    valid_differences = differences[differences.notna() & differences.gt(0)]
    interval_minutes = (
        int(valid_differences.mode().iloc[0])
        if not valid_differences.empty
        else fallback_minutes
    )
    df["interval_minutes"] = interval_minutes
    df["local_time"] = df["mtu_start"].dt.tz_convert("Europe/Helsinki")
    df["date"] = df["local_time"].dt.date.astype(str)
    return df
