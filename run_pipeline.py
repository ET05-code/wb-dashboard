"""Run the whole pipeline: fetch from the API, then load into SQLite."""

import fetch_data
import load


def main():
    table = fetch_data.fetch_all()
    count = load.load_all(table)
    print(f"Loaded {count} rows into {load.DB_PATH}")


if __name__ == "__main__":
    main()