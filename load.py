"""Load: store the tidy table in SQLite, with lookup tables for the names."""

import sqlite3
from pathlib import Path

import pandas as pd

import fetch_data

DB_PATH = Path("data/worldbank.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS countries (
    country_code TEXT PRIMARY KEY,
    country_name TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS indicators (
    indicator_code TEXT PRIMARY KEY,
    indicator_name TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS observations (
    country_code   TEXT    NOT NULL REFERENCES countries (country_code),
    indicator_code TEXT    NOT NULL REFERENCES indicators (indicator_code),
    year           INTEGER NOT NULL,
    value          REAL,
    PRIMARY KEY (country_code, indicator_code, year)
);
"""


def connect(db_path=DB_PATH):
    """Open the database, creating its folder, and switch foreign keys on."""
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def create_schema(conn):
    conn.executescript(SCHEMA)


def load_lookups(conn):
    """Insert or update the country and indicator names."""
    conn.executemany(
        "INSERT INTO countries (country_code, country_name) VALUES (?, ?) "
        "ON CONFLICT (country_code) DO UPDATE SET country_name = excluded.country_name",
        list(fetch_data.COUNTRIES.items()),
    )
    conn.executemany(
        "INSERT INTO indicators (indicator_code, indicator_name) VALUES (?, ?) "
        "ON CONFLICT (indicator_code) DO UPDATE SET indicator_name = excluded.indicator_name",
        list(fetch_data.INDICATORS.items()),
    )


def load_observations(conn, table):
    """Upsert every row of the tidy table. Missing values are stored as NULL."""
    rows = [
        (
            row.country_code,
            row.indicator_code,
            int(row.year),
            None if pd.isna(row.value) else float(row.value),
        )
        for row in table.itertuples(index=False)
    ]
    conn.executemany(
        "INSERT INTO observations (country_code, indicator_code, year, value) "
        "VALUES (?, ?, ?, ?) "
        "ON CONFLICT (country_code, indicator_code, year) "
        "DO UPDATE SET value = excluded.value",
        rows,
    )
    return len(rows)


def load_all(table, db_path=DB_PATH):
    """Create the tables if needed, then load everything. Returns rows loaded."""
    conn = connect(db_path)
    try:
        create_schema(conn)
        load_lookups(conn)
        count = load_observations(conn, table)
        conn.commit()
    finally:
        conn.close()
    return count