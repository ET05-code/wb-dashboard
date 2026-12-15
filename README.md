# World Bank Country Dashboard

![tests](https://github.com/ET05-code/wb-dashboard/actions/workflows/tests.yml/badge.svg)

An interactive dashboard comparing Cameroon, India, Germany, Ireland, Canada and the
Netherlands on GDP per capita, population, unemployment, internet use, life expectancy
and inflation, 2000 to 2024. Data comes from the World Bank API.

**Live demo:** https://wb-dashboard-risfcyyatb4usdmpesrjj7.streamlit.app/

![dashboard screenshot](docs/dashboard.png)

## How it works

```
World Bank API  ->  fetch_data.py  ->  load.py  ->  SQLite (data/worldbank.db)
                                                          |
                                           queries.py (SQL)  ->  app.py (Streamlit)
```

- `fetch_data.py` downloads six indicators and parses them into a tidy table.
- `load.py` stores them in SQLite (three tables with foreign keys, repeat-safe upserts).
- `queries.py` holds the analysis SQL: pivot, `LAG` growth, `RANK`, moving averages.
- `app.py` is the Streamlit dashboard. It only reads the database.

## Run it yourself

```bash
py -m venv .venv
source .venv/Scripts/activate
py -m pip install -r requirements-dev.txt
py run_pipeline.py          # fetch the data and build the database
py -m pytest -q             # run the tests
py -m streamlit run app.py  # open the dashboard
```

## Things to know about the data

- GDP per capita is in current US dollars, so exchange-rate moves show up as growth or
  decline. Cameroon, Germany and the Netherlands often move together because the CFA
  franc is tied to the euro.
- Ireland's GDP per capita is inflated by multinational profits.

## What I learned

SQL window functions, designing a small relational schema, testing code that talks to an
outside API, and building and testing a Streamlit app.