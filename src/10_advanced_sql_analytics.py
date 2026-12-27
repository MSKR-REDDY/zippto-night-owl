
import re
import sqlite3
from pathlib import Path

import pandas as pd


# Project paths
BASE_DIR = Path(__file__).resolve().parents[1]

DATABASE_PATH = BASE_DIR / "database" / "zippto_night_owl.db"
SQL_PATH = BASE_DIR / "sql" / "02_advanced_analytics.sql"
OUTPUT_DIR = BASE_DIR / "outputs"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def load_queries():
    if not SQL_PATH.exists():
        raise FileNotFoundError(f"SQL file not found: {SQL_PATH}")

    sql_text = SQL_PATH.read_text(encoding="utf-8")

    sections = re.split(
        r"(?m)^-- QUERY:\s*(\w+)\s*$",
        sql_text
    )

    queries = {}

    for index in range(1, len(sections), 2):
        query_name = sections[index].strip()
        query_text = sections[index + 1].strip()

        if query_text:
            queries[query_name] = query_text

    return queries


def main():
    print("=" * 65)
    print("ZIPPTO NIGHT OWL - ADVANCED SQL ANALYTICS")
    print("=" * 65)

    if not DATABASE_PATH.exists():
        raise FileNotFoundError(
            f"Database not found: {DATABASE_PATH}"
        )

    queries = load_queries()

    print(f"\nQueries found: {len(queries)}")

    connection = sqlite3.connect(DATABASE_PATH)

    try:
        for query_name, query in queries.items():

            print("\n" + "=" * 65)
            print(f"ANALYSIS: {query_name.upper()}")
            print("=" * 65)

            result = pd.read_sql_query(query, connection)

            output_path = (
                OUTPUT_DIR / f"advanced_{query_name}.csv"
            )

            result.to_csv(output_path, index=False)

            print(result.head(10).to_string(index=False))
            print(f"\nTotal result rows: {len(result)}")
            print(f"Saved: {output_path.relative_to(BASE_DIR)}")

    finally:
        connection.close()

    print("\n" + "=" * 65)
    print("ADVANCED SQL ANALYTICS COMPLETED SUCCESSFULLY!")
    print("=" * 65)


if __name__ == "__main__":
    main()
