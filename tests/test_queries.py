import pandas as pd
import pytest

import fetch_data
import load
import queries


def build_db(tmp_path, rows):
    db = tmp_path / "test.db"
    load.load_all(pd.DataFrame(rows, columns=fetch_data.COLUMNS), db)
    return load.connect(db)


GDP = "NY.GDP.PCAP.CD"


def test_gdp_growth_is_year_on_year_percent(tmp_path):
    conn = build_db(tmp_path, [
        ("CMR", GDP, 2000, 100.0),
        ("CMR", GDP, 2001, 110.0),
        ("CMR", GDP, 2002, 99.0),
    ])
    growth = queries.gdp_growth(conn)
    assert pd.isna(growth.loc[0, "growth_pct"])
    assert growth.loc[1, "growth_pct"] == pytest.approx(10.0)
    assert growth.loc[2, "growth_pct"] == pytest.approx(-10.0)


def test_gdp_growth_skips_gaps_in_years(tmp_path):
    conn = build_db(tmp_path, [
        ("CMR", GDP, 2000, 100.0),
        ("CMR", GDP, 2002, 120.0),
    ])
    growth = queries.gdp_growth(conn)
    assert growth["growth_pct"].isna().all()


def test_growth_is_calculated_per_country(tmp_path):
    conn = build_db(tmp_path, [
        ("CMR", GDP, 2000, 100.0),
        ("IND", GDP, 2000, 500.0),
        ("IND", GDP, 2001, 550.0),
    ])
    growth = queries.gdp_growth(conn)
    india = growth[growth["country"] == "India"]
    assert india["growth_pct"].iloc[1] == pytest.approx(10.0)
    cameroon = growth[growth["country"] == "Cameroon"]
    assert cameroon["growth_pct"].isna().all()


def test_gdp_rank_orders_countries_within_each_year(tmp_path):
    conn = build_db(tmp_path, [
        ("CMR", GDP, 2023, 1500.0),
        ("DEU", GDP, 2023, 52000.0),
        ("IND", GDP, 2023, 2500.0),
    ])
    ranking = queries.gdp_rank(conn)
    assert ranking["country"].tolist() == ["Germany", "India", "Cameroon"]
    assert ranking["rank"].tolist() == [1, 2, 3]


def test_snapshot_pivots_indicators_into_columns(tmp_path):
    conn = build_db(tmp_path, [
        ("CMR", GDP, 2022, 1.0),
        ("CMR", GDP, 2023, 1500.0),
        ("CMR", "SP.POP.TOTL", 2023, 29_000_000.0),
        ("CMR", "SP.DYN.LE00.IN", 2023, 63.0),
    ])
    snap = queries.snapshot(conn)
    assert len(snap) == 1
    row = snap.iloc[0]
    assert row["country"] == "Cameroon"
    assert row["year"] == 2023
    assert row["gdp_per_capita"] == 1500.0
    assert row["life_expectancy"] == 63.0
    assert pd.isna(row["inflation"])


def test_moving_average_needs_five_years(tmp_path):
    rows = [("CMR", "FP.CPI.TOTL.ZG", 2000 + i, float(i + 1)) for i in range(6)]
    conn = build_db(tmp_path, rows)
    trend = queries.inflation_trend(conn)
    assert trend["moving_avg_5y"].iloc[:4].isna().all()
    assert trend["moving_avg_5y"].iloc[4] == pytest.approx(3.0)
    assert trend["moving_avg_5y"].iloc[5] == pytest.approx(4.0)

    

def test_indicator_series_filters_country_and_years(tmp_path):
    conn = build_db(tmp_path, [
        ("CMR", GDP, 2000, 1.0),
        ("CMR", GDP, 2001, 2.0),
        ("CMR", GDP, 2002, 3.0),
        ("IND", GDP, 2001, 9.0),
    ])
    series = queries.indicator_series(conn, GDP, ["Cameroon"], 2001, 2002)
    assert series["country"].unique().tolist() == ["Cameroon"]
    assert series["year"].tolist() == [2001, 2002]
    assert series["value"].tolist() == [2.0, 3.0]


def test_indicator_series_with_no_countries_is_empty(tmp_path):
    conn = build_db(tmp_path, [("CMR", GDP, 2000, 1.0)])
    series = queries.indicator_series(conn, GDP, [], 2000, 2001)
    assert series.empty
    assert list(series.columns) == ["country", "year", "value"]


def test_list_helpers(tmp_path):
    conn = build_db(tmp_path, [("CMR", GDP, 2000, 1.0), ("CMR", GDP, 2004, 2.0)])
    assert queries.list_countries(conn) == sorted(fetch_data.COUNTRIES.values())
    assert (GDP, "GDP per capita (US$)") in queries.list_indicators(conn)
    assert queries.year_range(conn) == (2000, 2004)