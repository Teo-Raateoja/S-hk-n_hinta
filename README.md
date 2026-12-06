# Electricity Price Analytics

Suomen sähkön spot-hintojen dataputki Volton Public Data APIsta SQLite-tietokantaan ja Streamlit-dashboardiin.

## Projektin rakenne

```text
data/
src/
  ingestion/
  transformation/
  database/
  analytics/
  pipeline/
dashboard/
tests/
```

## Asennus

```terminal
python -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
pip install -r requirements.txt
```

## Datan lataus ja Dagster

```terminal
dagster dev -f src/pipeline/definitions.py
```

Dagster UI:ssa `spot_prices_refresh_job` suorittaa assetit tässä järjestyksessä:
`raw_prices` → `cleaned_prices` → `stored_prices` → `daily_statistics`.

Asset-jobin voi käynnistää UI:sta käsin. Päivittäinen ajastus on klo 14:15
Suomen aikaa.

## Dashboard

Suorita komennot projektin juurikansiossa, jossa `src`- ja `dashboard`-kansiot sijaitsevat. Jos terminaali on työtilan kansiossa, siirry ensin projektikansioon:

```powershell
Set-Location .\S-hk-n_hinta
.\.venv\Scripts\python.exe -m streamlit run dashboard\app.py
```

## Testit

```terminal
pytest -q
```
