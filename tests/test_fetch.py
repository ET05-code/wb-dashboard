import pandas as pd
import pytest

import fetch_data

META = {"page": 1, "pages": 1, "per_page": 1000, "total": 3}


def make_item(country, year, value):
    return {
        "indicator": {"id": "X", "value": "Test"},
        "country": {"id": "XX", "value": "Testland"},
        "countryiso3code": country,
        "date": str(year),
        "value": value,
    }


def test_parse_response_builds_tidy_table():
    payload = [META, [make_item("CMR", 2023, 1500.5), make_item("IND", 2023, 2400.0)]]
    table = fetch_data.parse_response(payload, "NY.GDP.PCAP.CD")
    assert list(table.columns) == fetch_data.COLUMNS
    assert table["year"].tolist() == [2023, 2023]
    assert table["indicator_code"].unique().tolist() == ["NY.GDP.PCAP.CD"]
    assert table["value"].tolist() == [1500.5, 2400.0]


def test_parse_response_keeps_missing_values_as_nan():
    payload = [META, [make_item("CMR", 2024, None), make_item("CMR", 2023, 3.2)]]
    table = fetch_data.parse_response(payload, "X")
    assert table["value"].isna().sum() == 1


def test_parse_response_all_missing_is_numeric():
    payload = [META, [make_item("CMR", 2024, None)]]
    table = fetch_data.parse_response(payload, "X")
    assert pd.api.types.is_float_dtype(table["value"])


def test_parse_response_rejects_error_payload():
    error = [{"message": [{"id": "120", "key": "Invalid value"}]}]
    with pytest.raises(ValueError):
        fetch_data.parse_response(error, "BAD.CODE")


def test_parse_response_rejects_multiple_pages():
    payload = [{**META, "pages": 2}, [make_item("CMR", 2023, 1.0)]]
    with pytest.raises(ValueError):
        fetch_data.parse_response(payload, "X")


def test_fetch_all_stacks_every_indicator(monkeypatch):
    def fake_fetch(code):
        return [META, [make_item("CMR", 2023, 1.0)]]

    monkeypatch.setattr(fetch_data, "fetch_indicator", fake_fetch)
    data = fetch_data.fetch_all()
    assert len(data) == len(fetch_data.INDICATORS)
    assert set(data["indicator_code"]) == set(fetch_data.INDICATORS)