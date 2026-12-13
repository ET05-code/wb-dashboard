"""Extract: download World Bank indicator data and turn it into a tidy table."""

import pandas as pd
import requests

API_URL = "https://api.worldbank.org/v2/country/{countries}/indicator/{indicator}"

COUNTRIES = {
    "CMR": "Cameroon",
    "IND": "India",
    "DEU": "Germany",
    "IRL": "Ireland",
    "CAN": "Canada",
    "NLD": "Netherlands",
}

INDICATORS = {
    "NY.GDP.PCAP.CD": "GDP per capita (US$)",
    "SP.POP.TOTL": "Population",
    "SL.UEM.TOTL.ZS": "Unemployment (% of labour force)",
    "IT.NET.USER.ZS": "Internet users (% of population)",
    "SP.DYN.LE00.IN": "Life expectancy at birth (years)",
    "FP.CPI.TOTL.ZG": "Inflation (annual %)",
}

START_YEAR = 2000
END_YEAR = 2024
COLUMNS = ["country_code", "indicator_code", "year", "value"]


def fetch_indicator(code):
    """Call the API for one indicator and return the decoded JSON."""
    url = API_URL.format(countries=";".join(COUNTRIES), indicator=code)
    params = {
        "format": "json",
        "date": f"{START_YEAR}:{END_YEAR}",
        "per_page": 1000,
    }
    response = requests.get(url, params=params, timeout=30)
    response.raise_for_status()
    return response.json()


def parse_response(payload, code):
    """Turn one API response into a DataFrame with COLUMNS."""
    if not isinstance(payload, list) or len(payload) < 2 or payload[1] is None:
        raise ValueError(f"Unexpected response for {code}: {str(payload)[:200]}")
    meta, items = payload
    if meta.get("pages", 1) > 1:
        raise ValueError(f"{code}: the answer has several pages; raise per_page")

    rows = [
        {
            "country_code": item["countryiso3code"],
            "indicator_code": code,
            "year": int(item["date"]),
            "value": item["value"],
        }
        for item in items
    ]
    table = pd.DataFrame(rows, columns=COLUMNS)
    table["value"] = pd.to_numeric(table["value"], errors="coerce")
    return table


def fetch_all():
    """Fetch every indicator and stack the results into one table."""
    tables = [parse_response(fetch_indicator(code), code) for code in INDICATORS]
    return pd.concat(tables, ignore_index=True)


if __name__ == "__main__":
    data = fetch_all()
    print(f"Fetched {len(data)} rows")
    print(data.head())
    print()
    print("Missing values per indicator:")
    print(data.groupby("indicator_code")["value"].apply(lambda s: s.isna().sum()))