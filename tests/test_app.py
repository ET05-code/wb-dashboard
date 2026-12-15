from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

import fetch_data
import load

APP = Path(__file__).resolve().parent.parent / "app.py"


def make_database(tmp_path):
    rows = []
    for number, country in enumerate(fetch_data.COUNTRIES):
        for code in fetch_data.INDICATORS:
            for year in range(2000, 2025):
                rows.append((country, code, year, 100.0 * (number + 1) + year - 2000))
    db = tmp_path / "test.db"
    load.load_all(pd.DataFrame(rows, columns=fetch_data.COLUMNS), db)
    return db


def run_app(tmp_path, monkeypatch):
    monkeypatch.setenv("WB_DB", str(make_database(tmp_path)))
    app = AppTest.from_file(str(APP), default_timeout=30)
    app.run()
    return app


def test_app_starts_without_errors(tmp_path, monkeypatch):
    app = run_app(tmp_path, monkeypatch)
    assert not app.exception
    assert app.title[0].value == "Country comparison dashboard"


def test_one_metric_per_chosen_country(tmp_path, monkeypatch):
    app = run_app(tmp_path, monkeypatch)
    assert len(app.metric) == 6
    app.multiselect[0].set_value(["Cameroon", "India"]).run()
    assert not app.exception
    assert len(app.metric) == 2


def test_empty_country_selection_shows_a_hint(tmp_path, monkeypatch):
    app = run_app(tmp_path, monkeypatch)
    app.multiselect[0].set_value([]).run()
    assert not app.exception
    assert "at least one country" in app.info[0].value


def test_every_indicator_can_be_selected(tmp_path, monkeypatch):
    app = run_app(tmp_path, monkeypatch)
    for code in fetch_data.INDICATORS:
        app.selectbox[0].set_value(code).run()
        assert not app.exception


def test_missing_database_shows_an_error(tmp_path, monkeypatch):
    monkeypatch.setenv("WB_DB", str(tmp_path / "nothing.db"))
    app = AppTest.from_file(str(APP), default_timeout=30)
    app.run()
    assert "Database not found" in app.error[0].value