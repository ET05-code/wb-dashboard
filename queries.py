"""Analysis: SQL queries that answer questions about the data.

Each function takes an open sqlite3 connection and returns a pandas DataFrame,
so the dashboard (and the tests) can call them directly.
"""

import pandas as pd

# Short column names for the "latest snapshot" table: name -> indicator code.
SNAPSHOT_COLUMNS = {
    "gdp_per_capita": "NY.GDP.PCAP.CD",
    "population": "SP.POP.TOTL",
    "unemployment": "SL.UEM.TOTL.ZS",
    "internet_users": "IT.NET.USER.ZS",
    "life_expectancy": "SP.DYN.LE00.IN",
    "inflation": "FP.CPI.TOTL.ZG",
}

GDP = "NY.GDP.PCAP.CD"
INFLATION = "FP.CPI.TOTL.ZG"


def latest_year(conn):
    (year,) = conn.execute("SELECT MAX(year) FROM observations").fetchone()
    return year


def snapshot(conn, year=None):
    """One row per country for one year, with one column per indicator.

    The CASE trick turns the tall table into a wide one ("pivot").
    """
    if year is None:
        year = latest_year(conn)
    pivot_lines = ",\n           ".join(
        f"MAX(CASE WHEN o.indicator_code = ? THEN o.value END) AS {name}"
        for name in SNAPSHOT_COLUMNS
    )
    sql = f"""
    SELECT c.country_name AS country,
           o.year         AS year,
           {pivot_lines}
    FROM observations AS o
    JOIN countries AS c ON c.country_code = o.country_code
    WHERE o.year = ?
    GROUP BY c.country_name, o.year
    ORDER BY c.country_name
    """
    params = [*SNAPSHOT_COLUMNS.values(), year]
    return pd.read_sql_query(sql, conn, params=params)


def gdp_growth(conn):
    """Year-on-year % change in GDP per capita, using LAG().

    LAG looks at the previous row inside the same country. The year check stops
    us from comparing across a gap if a year is ever missing.
    """
    sql = """
    WITH gdp AS (
        SELECT c.country_name AS country,
               o.year,
               o.value,
               LAG(o.value) OVER (PARTITION BY o.country_code ORDER BY o.year) AS prev_value,
               LAG(o.year)  OVER (PARTITION BY o.country_code ORDER BY o.year) AS prev_year
        FROM observations AS o
        JOIN countries AS c ON c.country_code = o.country_code
        WHERE o.indicator_code = ? AND o.value IS NOT NULL
    )
    SELECT country,
           year,
           value AS gdp_per_capita,
           CASE WHEN prev_year = year - 1 AND prev_value <> 0
                THEN ROUND((value - prev_value) * 100.0 / prev_value, 2)
           END AS growth_pct
    FROM gdp
    ORDER BY country, year
    """
    return pd.read_sql_query(sql, conn, params=[GDP])


def gdp_rank(conn):
    """Rank the countries by GDP per capita inside each year (1 = richest)."""
    sql = """
    SELECT o.year,
           c.country_name AS country,
           o.value        AS gdp_per_capita,
           RANK() OVER (PARTITION BY o.year ORDER BY o.value DESC) AS rank
    FROM observations AS o
    JOIN countries AS c ON c.country_code = o.country_code
    WHERE o.indicator_code = ? AND o.value IS NOT NULL
    ORDER BY o.year, rank
    """
    return pd.read_sql_query(sql, conn, params=[GDP])


def inflation_trend(conn):
    """Inflation with a 5-year moving average (only when 5 years are available)."""
    sql = """
    SELECT c.country_name AS country,
           o.year,
           o.value AS inflation,
           CASE WHEN COUNT(o.value) OVER (
                    PARTITION BY o.country_code ORDER BY o.year
                    ROWS BETWEEN 4 PRECEDING AND CURRENT ROW) = 5
                THEN ROUND(AVG(o.value) OVER (
                    PARTITION BY o.country_code ORDER BY o.year
                    ROWS BETWEEN 4 PRECEDING AND CURRENT ROW), 2)
           END AS moving_avg_5y
    FROM observations AS o
    JOIN countries AS c ON c.country_code = o.country_code
    WHERE o.indicator_code = ?
    ORDER BY country, o.year
    """
    return pd.read_sql_query(sql, conn, params=[INFLATION])


def list_countries(conn):
    """Country names, in alphabetical order."""
    rows = conn.execute("SELECT country_name FROM countries ORDER BY country_name")
    return [name for (name,) in rows]


def list_indicators(conn):
    """(code, name) pairs for every indicator, in alphabetical order of name."""
    return conn.execute(
        "SELECT indicator_code, indicator_name FROM indicators ORDER BY indicator_name"
    ).fetchall()


def year_range(conn):
    """(first_year, last_year) found in the observations."""
    return conn.execute("SELECT MIN(year), MAX(year) FROM observations").fetchone()


def indicator_series(conn, indicator_code, countries, start_year, end_year):
    """One indicator over time for the chosen countries (long format)."""
    if not countries:
        return pd.DataFrame(columns=["country", "year", "value"])
    marks = ", ".join("?" for _ in countries)
    sql = f"""
    SELECT c.country_name AS country, o.year, o.value
    FROM observations AS o
    JOIN countries AS c ON c.country_code = o.country_code
    WHERE o.indicator_code = ?
      AND c.country_name IN ({marks})
      AND o.year BETWEEN ? AND ?
    ORDER BY c.country_name, o.year
    """
    params = [indicator_code, *countries, start_year, end_year]
    return pd.read_sql_query(sql, conn, params=params)


if __name__ == "__main__":
    import sqlite3

    import load

    pd.set_option("display.width", 140)
    pd.set_option("display.max_columns", 20)
    conn = sqlite3.connect(load.DB_PATH)
    print("Latest snapshot")
    print(snapshot(conn).round(1).to_string(index=False))
    print("\nGDP per capita growth, last 3 years")
    print(gdp_growth(conn).groupby("country").tail(3).to_string(index=False))
    print("\nGDP per capita ranking, latest year")
    ranking = gdp_rank(conn)
    print(ranking[ranking["year"] == latest_year(conn)].to_string(index=False))
    conn.close()