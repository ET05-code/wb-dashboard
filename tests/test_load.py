import sqlite3

import pandas as pd
import pytest

import fetch_data
import load


def small_table(value=1500.5):
    return pd.DataFrame(
        [
            ("CMR", "NY.GDP.PCAP.CD", 2022, value),
            ("CMR", "NY.GDP.PCAP.CD", 2023, None),
            ("IND", "SP.POP.TOTL", 2023, 1.4e9),
        ],
        columns=fetch_data.COLUMNS,
    )


def query(db_path, sql):
    conn = sqlite3.connect(db_path)
    try:
        return conn.execute(sql).fetchall()
    finally:
        conn.close()


def test_load_creates_three_tables(tmp_path):
    db = tmp_path / "test.db"
    load.load_all(small_table(), db)
    tables = query(db, "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name")
    assert [t[0] for t in tables] == ["countries", "indicators", "observations"]


def test_loading_twice_does_not_duplicate(tmp_path):
    db = tmp_path / "test.db"
    load.load_all(small_table(), db)
    load.load_all(small_table(), db)
    assert query(db, "SELECT COUNT(*) FROM observations") == [(3,)]


def test_reload_updates_changed_value(tmp_path):
    db = tmp_path / "test.db"
    load.load_all(small_table(1500.5), db)
    load.load_all(small_table(1600.0), db)
    rows = query(db, "SELECT value FROM observations WHERE year = 2022")
    assert rows == [(1600.0,)]


def test_missing_value_is_stored_as_null(tmp_path):
    db = tmp_path / "test.db"
    load.load_all(small_table(), db)
    rows = query(db, "SELECT COUNT(*) FROM observations WHERE value IS NULL")
    assert rows == [(1,)]


def test_lookup_tables_are_filled(tmp_path):
    db = tmp_path / "test.db"
    load.load_all(small_table(), db)
    assert query(db, "SELECT COUNT(*) FROM countries") == [(len(fetch_data.COUNTRIES),)]
    assert query(db, "SELECT COUNT(*) FROM indicators") == [(len(fetch_data.INDICATORS),)]


def test_unknown_country_is_rejected(tmp_path):
    db = tmp_path / "test.db"
    bad = pd.DataFrame(
        [("XXX", "NY.GDP.PCAP.CD", 2023, 1.0)], columns=fetch_data.COLUMNS
    )
    with pytest.raises(sqlite3.IntegrityError):
        load.load_all(bad, db)