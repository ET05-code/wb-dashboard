"""Streamlit dashboard: compare countries using the World Bank database.

Run it with:  py -m streamlit run app.py
"""

import os
import sqlite3
from pathlib import Path

import pandas as pd
import streamlit as st

import queries

DEFAULT_DB = Path(__file__).parent / "data" / "worldbank.db"
DB_PATH = Path(os.environ.get("WB_DB", DEFAULT_DB))

st.set_page_config(page_title="Country comparison dashboard", layout="wide")


@st.cache_resource
def get_connection(path):
    """Open the database once, read-only, and reuse it."""
    uri = Path(path).resolve().as_uri() + "?mode=ro"
    return sqlite3.connect(uri, uri=True, check_same_thread=False)


@st.cache_data
def load_series(_conn, code, countries, start, end):
    return queries.indicator_series(_conn, code, list(countries), start, end)


@st.cache_data
def load_growth(_conn):
    return queries.gdp_growth(_conn)


@st.cache_data
def load_rank(_conn):
    return queries.gdp_rank(_conn)


@st.cache_data
def load_inflation(_conn):
    return queries.inflation_trend(_conn)


SNAPSHOT_LABELS = {
    "country": "Country",
    "year": "Year",
    "gdp_per_capita": "GDP per capita (US$)",
    "population": "Population",
    "unemployment": "Unemployment (%)",
    "internet_users": "Internet (%)",
    "life_expectancy": "Life expectancy (yrs)",
    "inflation": "Inflation (%)",
}


def for_chart(wide):
    """Show years as text so the chart axis reads 2000, not 2,000."""
    wide = wide.copy()
    wide.index = wide.index.astype(str)
    return wide


def pretty(code, value):
    """Format a number for display. Population gets no decimals."""
    if pd.isna(value):
        return "n/a"
    if code == "SP.POP.TOTL":
        return f"{value:,.0f}"
    return f"{value:,.1f}"


if not DB_PATH.exists():
    st.error(f"Database not found at {DB_PATH}. Run `py run_pipeline.py` first.")
    st.stop()

conn = get_connection(str(DB_PATH))
all_countries = queries.list_countries(conn)
indicators = dict(queries.list_indicators(conn))
first_year, last_year = queries.year_range(conn)

st.title("Country comparison dashboard")
st.caption(
    "Cameroon, India, Germany, Ireland, Canada and the Netherlands. "
    "Source: World Bank World Development Indicators."
)

with st.sidebar:
    st.header("Filters")
    chosen = st.multiselect("Countries", all_countries, default=all_countries)
    code = st.selectbox("Indicator", list(indicators), format_func=indicators.get)
    start, end = st.slider("Years", first_year, last_year, (first_year, last_year))

if not chosen:
    st.info("Pick at least one country in the sidebar.")
    st.stop()

tab_trend, tab_latest, tab_gdp, tab_inflation, tab_about = st.tabs(
    ["Trends", "Latest year", "GDP growth and rank", "Inflation", "About the data"]
)

with tab_trend:
    st.subheader(indicators[code])
    series = load_series(conn, code, tuple(chosen), start, end)
    wide = series.pivot(index="year", columns="country", values="value")
    columns = st.columns(len(chosen))
    for column, country in zip(columns, chosen):
        values = wide[country].dropna()
        if values.empty:
            column.metric(country, "n/a")
            continue
        label = f"{country} ({values.index[-1]})"
        delta = None
        if len(values) > 1 and values.iloc[-2] != 0:
            change = (values.iloc[-1] - values.iloc[-2]) * 100 / values.iloc[-2]
            delta = f"{change:+.1f}% vs {values.index[-2]}"
        column.metric(label, pretty(code, values.iloc[-1]), delta, delta_color="off")
    st.line_chart(for_chart(wide))

with tab_latest:
    st.subheader("All indicators, latest year")
    snap = queries.snapshot(conn)
    snap = snap[snap["country"].isin(chosen)].rename(columns=SNAPSHOT_LABELS)
    snap = snap.round({"GDP per capita (US$)": 0, "Population": 0}).round(1)
    st.dataframe(
        snap,
        hide_index=True,
        use_container_width=True,
        column_config={
            "Year": st.column_config.NumberColumn(format="%d"),
            "GDP per capita (US$)": st.column_config.NumberColumn(format="localized"),
            "Population": st.column_config.NumberColumn(format="localized"),
        },
    )

with tab_gdp:
    st.subheader("GDP per capita growth (year on year, current US$)")
    growth = load_growth(conn)
    growth = growth[growth["country"].isin(chosen) & growth["year"].between(start, end)]
    st.line_chart(for_chart(growth.pivot(index="year", columns="country", values="growth_pct")))

    st.subheader("Ranking by GDP per capita")
    rank_year = st.slider("Year", first_year, last_year, last_year, key="rank_year")
    ranking = load_rank(conn)
    st.dataframe(
        ranking[ranking["year"] == rank_year],
        hide_index=True,
        use_container_width=True,
    )
    st.caption("Ranks are among all six countries, whatever is picked in the sidebar.")

with tab_inflation:
    st.subheader("Inflation, 5-year moving average")
    inflation = load_inflation(conn)
    inflation = inflation[inflation["country"].isin(chosen)]
    inflation = inflation[inflation["year"].between(start, end)]
    st.line_chart(for_chart(inflation.pivot(index="year", columns="country", values="moving_avg_5y")))

with tab_about:
    st.markdown(
        """
**Source.** World Bank World Development Indicators, fetched from the public API.

**Read GDP growth with care.** GDP per capita is in *current US dollars*, so a country
can show a fall when its currency weakens against the dollar even if its economy grew.
Cameroon, Germany and the Netherlands often move together for this reason, because the
CFA franc is tied to the euro.

**Ireland's GDP is inflated.** Profits booked by multinational companies raise Ireland's
GDP per capita well above what households experience.

**Pipeline.** `fetch_data.py` extracts, `load.py` loads into SQLite, `queries.py` holds the
SQL, and this app only reads the database.
"""
    )