"""Quick health check of the database: row counts and gaps per indicator."""

import sqlite3

import load

CHECK_SQL = """
SELECT i.indicator_name,
       COUNT(*)                                   AS rows_total,
       SUM(o.value IS NULL)                       AS rows_missing,
       MIN(CASE WHEN o.value IS NOT NULL THEN o.year END) AS first_year,
       MAX(CASE WHEN o.value IS NOT NULL THEN o.year END) AS last_year
FROM observations AS o
JOIN indicators AS i ON i.indicator_code = o.indicator_code
GROUP BY i.indicator_name
ORDER BY i.indicator_name
"""


def main():
    conn = sqlite3.connect(load.DB_PATH)
    for table in ("countries", "indicators", "observations"):
        (n,) = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()
        print(f"{table}: {n} rows")
    print()
    print(f"{'indicator':36} {'rows':>5} {'missing':>8} {'first':>6} {'last':>6}")
    for name, total, missing, first, last in conn.execute(CHECK_SQL):
        print(f"{name:36} {total:>5} {missing:>8} {first:>6} {last:>6}")
    conn.close()


if __name__ == "__main__":
    main()