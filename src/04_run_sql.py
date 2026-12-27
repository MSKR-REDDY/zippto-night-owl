
import sqlite3
import os
import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DB_PATH = os.path.join(
    BASE_DIR,
    "database",
    "zippto_night_owl.db"
)

SQL_PATH = os.path.join(
    BASE_DIR,
    "sql",
    "01_business_questions.sql"
)

OUTPUT_DIR = os.path.join(BASE_DIR, "outputs")
os.makedirs(OUTPUT_DIR, exist_ok=True)

connection = sqlite3.connect(DB_PATH)

with open(SQL_PATH, "r", encoding="utf-8") as file:
    sql_content = file.read()

clean_sql = "\n".join(
    line for line in sql_content.splitlines()
    if not line.strip().startswith("--")
)

queries = [
    q.strip()
    for q in clean_sql.split(";")
    if q.strip()
]

for index, query in enumerate(queries, start=1):

    result = pd.read_sql_query(query, connection)

    print("\n" + "=" * 65)
    print(f"QUESTION {index}")
    print("=" * 65)

    print(result.to_string(index=False))

    result.to_csv(
        os.path.join(
            OUTPUT_DIR,
            f"question_{index}_result.csv"
        ),
        index=False
    )

connection.close()

print("\nSQL ANALYSIS COMPLETED!")
