import sys
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.database.database import get_prices


st.set_page_config(
    page_title="Electricity Price Analytics",
    page_icon="⚡",
    layout="wide",
)

st.markdown(
    """
    <style>
    .block-container {padding-top: 2rem; padding-bottom: 3rem;}
    .eyebrow {
        color: #0f766e;
        font-size: .78rem;
        font-weight: 700;
        letter-spacing: .12em;
        text-transform: uppercase;
        margin-bottom: .35rem;
    }
    div[data-testid="stMetric"] {
        background: #f4f8f7;
        border: 1px solid #e1ebe8;
        border-radius: 12px;
        padding: 1rem 1.15rem;
    }
    div[data-testid="stMetricLabel"] p {color: #52615d;}
    div[data-testid="stMetricValue"] {color: #123b35;}
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("Electricity Price Analytics")
st.markdown(
    '<div class="eyebrow">Suomen sähkön spot-hinnat · SQLite-tietokanta</div>',
    unsafe_allow_html=True,
)
st.caption("Pohjoismaisen vuorokausimarkkinan hinta ilman siirtoa ja veroja.")

today = date.today()
with st.sidebar:
    st.header("Hintojen suodatus")
    period = st.selectbox(
        "Aikaväli",
        ["Viimeiset 7 päivää", "Viimeiset 30 päivää", "Valitse päivämäärät"],
    )
    if period == "Viimeiset 7 päivää":
        start_date = today - timedelta(days=6)
        end_date = today
    elif period == "Viimeiset 30 päivää":
        start_date = today - timedelta(days=29)
        end_date = today
    else:
        selected_dates = st.date_input(
            "Päivämääräväli",
            value=(today - timedelta(days=6), today),
            max_value=today,
        )
        if isinstance(selected_dates, tuple):
            start_date, end_date = selected_dates
        else:
            start_date = end_date = selected_dates

    display_resolution = st.selectbox(
        "Näytä hinnat",
        ["Alkuperäinen mittausjakso", "Tunti (keskiarvo)"],
    )

df = get_prices(
    start_date.isoformat(),
    (end_date + timedelta(days=1)).isoformat(),
)
if df.empty:
    st.warning("Tietokannassa ei ole valitulla aikavälillä hintatietoja.")
    st.info("Päivitä hinnat komennolla: `python -m dagster dev -m src.pipeline.definitions`")
    st.stop()

df["timestamp_utc"] = pd.to_datetime(df["timestamp_utc"], utc=True)
df = df.sort_values("timestamp_utc")
df["timestamp_local"] = df["timestamp_utc"].dt.tz_convert("Europe/Helsinki")

if display_resolution == "Tunti (keskiarvo)":
    df["hour_utc"] = df["timestamp_utc"].dt.floor("h")
    df = (
        df.groupby("hour_utc", as_index=False)
        .agg(
            price_eur_mwh=("price_eur_mwh", "mean"),
            price_c_kwh=("price_c_kwh", "mean"),
            interval_minutes=("interval_minutes", "sum"),
        )
        .rename(columns={"hour_utc": "timestamp_utc"})
    )
    df["timestamp_local"] = df["timestamp_utc"].dt.tz_convert("Europe/Helsinki")

average = df["price_c_kwh"].mean()
minimum = df["price_c_kwh"].min()
maximum = df["price_c_kwh"].max()
median = df["price_c_kwh"].median()

metric_columns = st.columns(4)
metric_columns[0].metric(
    "Keskihinta", f"{average:.2f}".replace(".", ","), "snt/kWh", delta_color="off"
)
metric_columns[1].metric(
    "Halvin hinta", f"{minimum:.2f}".replace(".", ","), "snt/kWh", delta_color="off"
)
metric_columns[2].metric(
    "Korkein hinta", f"{maximum:.2f}".replace(".", ","), "snt/kWh", delta_color="off"
)
metric_columns[3].metric(
    "Mediaani", f"{median:.2f}".replace(".", ","), "snt/kWh", delta_color="off"
)

st.subheader("Sähkön hinnan kehitys")
line_fig = px.line(
    df,
    x="timestamp_local",
    y="price_c_kwh",
    labels={
        "timestamp_local": "Suomen aika",
        "price_c_kwh": "Hinta (snt/kWh)",
    },
    template="plotly_white",
)
line_fig.update_traces(
    line={"color": "#0f766e", "width": 2.5},
    fill="tozeroy",
    fillcolor="rgba(15, 118, 110, 0.10)",
    hovertemplate="%{x|%d.%m. klo %H:%M}<br>%{y:.2f} snt/kWh<extra></extra>",
)
line_fig.update_layout(
    hovermode="x unified",
    margin={"l": 10, "r": 10, "t": 20, "b": 10},
    yaxis_title="snt/kWh",
    xaxis_title="",
)
st.plotly_chart(line_fig, use_container_width=True)

st.subheader("Päivien hintavertailu")
df["päivä"] = df["timestamp_local"].dt.date
daily = (
    df.groupby("päivä", as_index=False)
    .agg(keskihinta=("price_c_kwh", "mean"))
)
bar_fig = px.bar(
    daily,
    x="päivä",
    y="keskihinta",
    labels={"päivä": "Päivä", "keskihinta": "Keskihinta (snt/kWh)"},
    template="plotly_white",
    color_discrete_sequence=["#3b82f6"],
)
bar_fig.update_layout(
    margin={"l": 10, "r": 10, "t": 20, "b": 10},
    yaxis_title="snt/kWh",
    xaxis_title="",
)
st.plotly_chart(bar_fig, use_container_width=True)

st.subheader("Hintatiedot")
table = df[
    ["timestamp_local", "price_eur_mwh", "price_c_kwh", "interval_minutes"]
].copy()
table["timestamp_local"] = table["timestamp_local"].dt.strftime("%d.%m.%Y %H:%M")
table.rename(
    columns={
        "timestamp_local": "Suomen aika",
        "price_eur_mwh": "EUR/MWh",
        "price_c_kwh": "snt/kWh",
        "interval_minutes": "Jakso (min)",
    },
    inplace=True,
)
st.dataframe(
    table,
    use_container_width=True,
    hide_index=True,
    column_config={
        "EUR/MWh": st.column_config.NumberColumn(format="%.2f"),
        "snt/kWh": st.column_config.NumberColumn(format="%.2f"),
    },
)
